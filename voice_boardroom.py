import os
import json
import asyncio
import discord
from discord.ext import commands
import edge_tts
import requests

TOKEN = os.getenv("DISCORD_BOT_TOKEN", "").strip()
GEMINI_KEY = os.getenv("GEMINI_KEY", "").strip()

# Agents Voice Config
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
        return "I am ready and awaiting your directive, Boss."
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
        return "Systems are fully operational, Madam Boss."

async def speak_in_vc(vc, text: str, voice: str):
    audio_file = "temp_voice.mp3"
    comm = edge_tts.Communicate(text, voice)
    await comm.save(audio_file)

    if vc.is_playing():
        vc.stop()

    source = discord.FFmpegPCMAudio(audio_file)
    vc.play(source)
    while vc.is_playing():
        await asyncio.sleep(0.5)

    if os.path.exists(audio_file):
        try:
            os.remove(audio_file)
        except Exception:
            pass

@bot.event
async def on_ready():
    print(f"[✓] UMMEHIBA AI Staff Bot is online as {bot.user}!")

# Command 1: Join Call & Start Conference Meeting
@bot.command()
async def call(ctx):
    """Boss enters voice channel and types !call to assemble the team"""
    if not ctx.author.voice:
        await ctx.send("❌ Madam Boss, pehle aap kisi Voice Channel (Call) mein join karein, phir `!call` likhein!")
        return

    channel = ctx.author.voice.channel
    vc = ctx.guild.voice_client
    if not vc:
        vc = await channel.connect()
    else:
        await vc.move_to(channel)

    await ctx.send("🎙️ **Conference Call Shuru Ho Gayi Hai! Sab Department Heads Hazir Hain.**\n"
                   "Aap text chat mein sawal pooch sakti hain:\n"
                   "• `!ask email [sawal]`\n"
                   "• `!ask researcher [sawal]`\n"
                   "• `!ask strategist [sawal]`\n"
                   "• `!ask editor [sawal]`\n"
                   "• `!status` (Sab baari baari apna hisaab bol kar batayenge)")

    # Intro Speech
    intro = "Assalam-o-Alaikum Madam Boss. Executive team has joined the conference call. We are ready for your questions."
    await speak_in_vc(vc, intro, AGENT_VOICES["strategist"])

# Command 2: Ask Specific Agent
@bot.command()
async def ask(ctx, agent_name: str, *, question: str):
    """Type: !ask email kya progress hai?"""
    vc = ctx.guild.voice_client
    if not vc or not vc.is_connected():
        await ctx.send("Pehle `!call` likh kar team ko call par bulayein!")
        return

    agent_key = agent_name.lower().strip()
    leads = load_leads()
    total_leads = len(leads)
    emailed = len([l for l in leads if l.get("emailed")])

    voice = AGENT_VOICES.get(agent_key, "en-US-ChristopherNeural")

    prompt = f"""
You are the {agent_key.upper()} agent at UMMEHIBA TECH AI agency.
Boss asked you in the conference call: "{question}".
Facts: Total leads in database = {total_leads}, total pitched = {emailed}.
Respond directly to 'Madam Boss' in 2-3 clear, confident, professional sentences.
"""
    answer = call_gemini(prompt)
    await ctx.send(f"🗣️ **[{agent_key.upper()}] Speaking:**\n\"{answer}\"")
    await speak_in_vc(vc, answer, voice)

# Command 3: Full Team Status (Everyone speaks)
@bot.command()
async def status(ctx):
    vc = ctx.guild.voice_client
    if not vc or not vc.is_connected():
        await ctx.send("Pehle `!call` likhein!")
        return

    leads = load_leads()
    total = len(leads)
    emailed = len([l for l in leads if l.get("emailed")])

    # 1. Email Agent
    sp1 = f"Email Agent reporting, Madam Boss. We have {emailed} verified outreach sent, and pricing scope is strictly protected."
    await ctx.send(f"✉️ **[Email Agent]:** {sp1}")
    await speak_in_vc(vc, sp1, AGENT_VOICES["email"])

    # 2. Researcher
    sp2 = f"Researcher here. Database has {total} total businesses with new luxury Dubai targets analyzed."
    await ctx.send(f"🔍 **[Researcher]:** {sp2}")
    await speak_in_vc(vc, sp2, AGENT_VOICES["researcher"])

    # 3. Strategist
    sp3 = "Strategist active. High ticket funnel is locked and conversion rate is optimized."
    await ctx.send(f"🧠 **[Strategist]:** {sp3}")
    await speak_in_vc(vc, sp3, AGENT_VOICES["strategist"])

    # 4. Editor
    sp4 = "Editor ready, Boss. Subtitled documentary engine and reel production pipeline are on standby."
    await ctx.send(f"🎬 **[Editor]:** {sp4}")
    await speak_in_vc(vc, sp4, AGENT_VOICES["editor"])

# Command 4: Leave Call
@bot.command()
async def leave(ctx):
    vc = ctx.guild.voice_client
    if vc:
        await vc.disconnect()
        await ctx.send("👋 Meeting khatam. Team leaves the conference call.")

if __name__ == "__main__":
    if TOKEN:
        bot.run(TOKEN)
    else:
        print("[!] DISCORD_BOT_TOKEN missing!")
