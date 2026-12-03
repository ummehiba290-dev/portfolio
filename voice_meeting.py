import os
import sys
import time
import asyncio
import ctypes.util
import requests
import subprocess
import discord
from discord.ext import commands

# Ensure Audio Driver is active
if not discord.opus.is_loaded():
    try:
        opus_path = ctypes.util.find_library('opus') or 'libopus.so.0'
        discord.opus.load_opus(opus_path)
    except Exception:
        pass

BOSS_WEBHOOK = os.getenv("DISCORD_BOSS_WEBHOOK") or os.getenv("BOSS_DISCORD", "")
DISCORD_BOT_TOKEN = os.getenv("DISCORD_BOT_TOKEN", "").strip()
GEMINI_KEY = os.getenv("GEMINI_KEY") or os.getenv("GEMINI_API_KEY") or ""

def send_discord_log(msg):
    print(f"[LOG] {msg}")
    if BOSS_WEBHOOK and "http" in BOSS_WEBHOOK:
        try:
            requests.post(BOSS_WEBHOOK, json={"content": msg}, timeout=10)
        except Exception:
            pass

def generate_voice_clip(text, voice, output_file):
    cmd = [
        "edge-tts",
        "--voice", voice,
        "--rate=+2%",
        "--text", text,
        "--write-media", output_file
    ]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

def ask_gemini_brain(user_query):
    """Processes Boss's audio/text query and picks which agent should respond."""
    if not GEMINI_KEY:
        return "closer", "Ji Boss, hamari team active hai aur saara kaam scheduled chal raha hai."
    
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={GEMINI_KEY}"
    headers = {"Content-Type": "application/json"}
    prompt = f"""
You are the central brain for UMMEHIBA TECH (High-ticket Web & AI agency).
The Boss just spoke this to the staff during a live meeting: "{user_query}"

Choose the correct agent to answer:
- 'closer': for questions about emails sent, clients pitched, responses.
- 'hunter': for questions about finding leads, Dubai/London scraping, databases.
- 'strategist': for pricing ($349-$549 websites, $1500 e-com, $2500 enterprise), deal closing, payments.
- 'host': for general greetings, status, or praise.

Write a natural, respectful, professional 2-3 sentence answer in natural URDU / HINDI (Roman Urdu).
Return ONLY a valid JSON object with keys: "agent", "speech".
"""
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.4}
    }
    try:
        r = requests.post(url, headers=headers, json=payload, timeout=20)
        if r.status_code == 200:
            import json, re
            txt = r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
            if txt.startswith("```"):
                txt = re.sub(r"^```[a-zA-Z]*\n", "", txt)
                txt = re.sub(r"```$", "", txt).strip()
            res = json.loads(txt)
            return res.get("agent", "host"), res.get("speech", "Ji Boss, bilkul theek hai.")
    except Exception as e:
        print(f"[!] Brain error: {e}")
    return "host", "Ji Boss! Poori team aapke orders par 100 percent active hai."

intents = discord.Intents.all()
bot = commands.Bot(command_prefix="!", intents=intents)

AGENTS = {
    "host": {"name": "👑 Ummehiba OS", "voice": "ur-PK-UzmaNeural"},
    "closer": {"name": "✉️ Email Closer", "voice": "ur-PK-AsadNeural"},
    "hunter": {"name": "🎯 Hunter Agent", "voice": "hi-IN-MadhurNeural"},
    "strategist": {"name": "💼 Deal Strategist", "voice": "hi-IN-SwaraNeural"}
}

MEETING_AGENDA = [
    ("host", "Assalam-o-Alaikum Boss! Hum live call mein haazir hain. Poori team line par mojood hai."),
    ("closer", "Email Closer Desk reporting Boss! Dubai aur London ke businesses ko 349 se 549 dollars ke packages successfully pitch kiye ja rahe hain."),
    ("hunter", "Hunter Agent hazir hai Boss! Verified decision makers ka fresh data rozana hunt ho raha hai."),
    ("strategist", "Deal Strategist hazir hai Boss! Client se phone call ki zaroorat nahi, hum text par deal close kar ke advance payment maangen ge."),
    ("host", "Boss, meeting open hai! Ab aap mic par voice note bhej kar hum se aawaz mein sawal poochein, hum live jawab denge.")
]

vc_client = None

async def speak_in_vc(text, agent_key="host"):
    global vc_client
    if not vc_client or not vc_client.is_connected():
        return
    agent_info = AGENTS.get(agent_key, AGENTS["host"])
    clip_path = "temp_agent_reply.mp3"
    generate_voice_clip(text, agent_info["voice"], clip_path)
    
    if os.path.exists(clip_path) and os.path.getsize(clip_path) > 1000:
        source = discord.PCMVolumeTransformer(
            discord.FFmpegPCMAudio(clip_path, options="-vn"),
            volume=1.8
        )
        vc_client.play(source)
        while vc_client.is_playing():
            await asyncio.sleep(0.4)
        await asyncio.sleep(0.5)

@bot.event
async def on_ready():
    global vc_client
    print(f"[+] Bot Online: {bot.user.name}")
    if len(bot.guilds) == 0:
        return

    guild = bot.guilds[0]
    target_vc = None

    for vc in guild.voice_channels:
        if len([m for m in vc.members if not m.bot]) > 0:
            target_vc = vc
            break
        if "general" in vc.name.lower() and target_vc is None:
            target_vc = vc

    if not target_vc and len(guild.voice_channels) > 0:
        target_vc = guild.voice_channels[0]

    send_discord_log(f"🟢 **Meeting Connected:** Bot joined `🔊 {target_vc.name}`.\n🎙️ **Staff Live:** Suniye, staff bol raha hai!")

    try:
        vc_client = await target_vc.connect(timeout=25.0, reconnect=True)
    except Exception as e:
        send_discord_log(f"❌ Voice connect failed: {e}")
        await bot.close()
        return

    # Deliver Opening Speeches Live in Voice Channel
    for agent_key, speech in MEETING_AGENDA:
        await speak_in_vc(speech, agent_key)

    send_discord_log("🎙️ **Floor is Open Boss!**\nAap mic ka button daba kar **Voice Note** bolein, staff live call mein bol kar jawab dega! (Meeting 5 minute open hai).")

    # Stay in call for 5 minutes listening to Boss
    await asyncio.sleep(300)

    await speak_in_vc("Boss, meeting ka waqt mukammal hua. Hum apne kaam par lag rahe hain. Allah Hafiz!", "host")
    await vc_client.disconnect()
    await bot.close()

@bot.event
async def on_message(message):
    global vc_client
    if message.author.bot:
        return
    if not vc_client or not vc_client.is_connected():
        return

    user_query = ""

    # Check 1: Did Boss send a Voice Note / Audio clip?
    if len(message.attachments) > 0:
        att = message.attachments[0]
        if any(att.filename.lower().endswith(ext) for ext in [".ogg", ".mp3", ".wav", ".m4a"]):
            print(f"[*] Voice Note received from Boss: {att.filename}")
            # Transcribe audio using Gemini multimodal
            try:
                audio_data = requests.get(att.url).content
                url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={GEMINI_KEY}"
                import base64
                encoded_audio = base64.b64encode(audio_data).decode('utf-8')
                payload = {
                    "contents": [{
                        "parts": [
                            {"inlineData": {"mimeType": att.content_type or "audio/mp3", "data": encoded_audio}},
                            {"text": "Transcribe what the human said in this voice recording accurately in Urdu/English."}
                        ]
                    }]
                }
                r = requests.post(url, json=payload, timeout=20)
                if r.status_code == 200:
                    user_query = r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
                    print(f"[+] Boss Voice Transcribed: '{user_query}'")
            except Exception as e:
                print(f"[!] Audio transcribe error: {e}")

    # Check 2: Did Boss type text?
    if not user_query and message.content:
        user_query = message.content.strip()

    if user_query:
        print(f"[*] Processing Boss Query: {user_query}")
        chosen_agent, reply_speech = ask_gemini_brain(user_query)
        # Speak back into the Live Voice Channel!
        await speak_in_vc(reply_speech, chosen_agent)

    await bot.process_commands(message)

def main():
    try:
        bot.run(DISCORD_BOT_TOKEN)
    except Exception as e:
        send_discord_log(f"❌ Bot Error: {e}")

if __name__ == "__main__":
    main()
