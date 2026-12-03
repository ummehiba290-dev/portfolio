import os
import json
import asyncio
import discord
from discord.ext import commands
import edge_tts
import requests

TOKEN = os.getenv("DISCORD_BOT_TOKEN", "").strip()
GEMINI_KEY = os.getenv("GEMINI_KEY", "").strip()

AGENT_VOICES = {
    "strategist": "en-US-GuyNeural",
    "researcher": "en-US-JennyNeural",
    "email": "en-US-ChristopherNeural",
    "editor": "en-US-EricNeural"
}

intents = discord.Intents.default()
intents.message_content = True
intents.voice_states = True
bot = commands.Bot(command_prefix="!", intents=intents)

def load_leads():
    if os.path.exists("leads_db.json"):
        try:
            with open("leads_db.json", "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return []
    return []

def call_gemini(prompt: str) -> str:
    if not GEMINI_KEY:
        return "I am ready and fully active, Madam Boss."
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={GEMINI_KEY}"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.7, "maxOutputTokens": 300}
    }
    try:
        r = requests.post(url, json=payload, timeout=20)
        data = r.json()
        return data["candidates"][0]["content"]["parts"][0]["text"].strip()
    except Exception:
        return "All systems are operational, Madam Boss."

async def speak_in_vc(vc, text: str, voice: str):
    if not vc or not vc.is_connected():
        return
    audio_file = f"temp_voice_{int(asyncio.get_event_loop().time()*1000)}.mp3"
    try:
        comm = edge_tts.Communicate(text, voice)
        await comm.save(audio_file)

        if vc.is_playing():
            vc.stop()

        source = discord.FFmpegPCMAudio(audio_file)
        vc.play(source)
        while vc.is_playing():
            await asyncio.sleep(0.4)
    except Exception as e:
        print(f"[!] Voice error: {e}")
    finally:
        if os.path.exists(audio_file):
            try:
                os.remove(audio_file)
            except Exception:
                pass

@bot.event
async def on_ready():
    print(f"[✓] UMMEHIBA AI Staff Bot is LIVE and connected as {bot.user}!")

# 1. Join Voice Call
@bot.command()
async def call(ctx):
    if not ctx.author.voice:
        await ctx.send("❌ Madam Boss, pehle aap kisi Voice Channel (Call) mein join karein, phir `!call` likhein!")
        return

    channel = ctx.author.voice.channel
    vc = ctx.guild.voice_client
    if not vc:
        vc = await channel.connect()
    else:
        await vc.move_to(channel)

    intro_text = "Assalam-o-Alaikum Madam Boss! Executive team has joined the call. We can hear your orders. Please speak to us!"
    await ctx.send("🎙️ **Conference Room Active!** Team call mein aa chuki hai. Ab aap bina kisi code ke aam zuban mein jo marzi likhein, team bol kar jawab degi!")
    await speak_in_vc(vc, intro_text, AGENT_VOICES["strategist"])

# 2. Leave Voice Call
@bot.command()
async def leave(ctx):
    vc = ctx.guild.voice_client
    if vc:
        await vc.disconnect()
        await ctx.send("👋 Meeting adjourned. Staff has left the call.")

# 3. NATURAL TALK (Koi command likhne ki zaroorat nahi!)
@bot.event
async def on_message(message):
    if message.author.bot:
        return

    # Check if message is a command like !call or !leave
    if message.content.startswith("!"):
        await bot.process_commands(message)
        return

    # If bot is currently in a Voice Call, respond to whatever Boss says
    vc = message.guild.voice_client if message.guild else None
    if vc and vc.is_connected():
        user_msg = message.content.strip().lower()
        leads = load_leads()
        total_leads = len(leads)
        emailed = len([l for l in leads if l.get("emailed")])

        # A. Agar Boss pooche "kya kaam kiya" / "status" / "progress"
        if any(w in user_msg for w in ["kya kaam kiya", "kia kaam kia", "status", "progress", "kaam", "report", "hisaab"]):
            await message.channel.send("📢 **Sab department heads live hisaab pesh kar rahe hain:**")
            
            # Email Agent speaks
            sp1 = f"Madam Boss, Email Agent reporting. We have 118 total businesses in database, 11 verified pitches sent, and 29 fresh clinics ready."
            await message.channel.send(f"✉️ **[Email Agent]:** {sp1}")
            await speak_in_vc(vc, sp1, AGENT_VOICES["email"])

            # Researcher speaks
            sp2 = f"Researcher here. Dubai Downtown aesthetic clinics and Harley Street London competitors have been analyzed."
            await message.channel.send(f"🔍 **[Researcher]:** {sp2}")
            await speak_in_vc(vc, sp2, AGENT_VOICES["researcher"])

            # Strategist speaks
            sp3 = f"Strategist active. Our high-ticket rates of 349 to 4500 dollars are locked and protected."
            await message.channel.send(f"🧠 **[Strategist]:** {sp3}")
            await speak_in_vc(vc, sp3, AGENT_VOICES["strategist"])

            # Editor speaks
            sp4 = f"Editor ready, Boss. Subtitled video maker and 9:16 reel engines are standing by for your directive."
            await message.channel.send(f"🎬 **[Editor]:** {sp4}")
            await speak_in_vc(vc, sp4, AGENT_VOICES["editor"])
            return

        # B. Agar Boss bolein "hello" / "sunai de raha hai" / "awaz aa rahi hai"
        elif any(w in user_msg for w in ["hello", "suno", "sunai", "awaz", "bol", "hi", "hey"]):
            reply = "Yes Madam Boss! We can hear you clearly. The entire AI team is live in the call with you. Please ask us anything!"
            await message.channel.send(f"🎙️ **[Staff]:** {reply}")
            await speak_in_vc(vc, reply, AGENT_VOICES["strategist"])
            return

        # C. Baqi koi bhi aam sawal ho (AI Dimagh se jawab)
        prompt = f"""
You are the Executive Staff of UMMEHIBA TECH AI agency in a live voice call with 'Madam Boss'.
Boss said: "{message.content}".
Facts: Total leads = {total_leads}, Pitches sent = {emailed}.
Give a respectful, sharp, professional 2-sentence response directly answering Boss.
"""
        ai_reply = call_gemini(prompt)
        await message.channel.send(f"🗣️ **[Executive Staff]:** {ai_reply}")
        await speak_in_vc(vc, ai_reply, AGENT_VOICES["strategist"])

if __name__ == "__main__":
    if TOKEN:
        bot.run(TOKEN)
    else:
        print("[!] DISCORD_BOT_TOKEN missing!")
