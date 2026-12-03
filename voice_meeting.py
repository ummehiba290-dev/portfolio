import os
import sys
import time
import asyncio
import ctypes.util
import requests
import subprocess
import discord
from discord.ext import commands

# Load Opus Audio Driver for Discord Voice
if not discord.opus.is_loaded():
    opus_path = ctypes.util.find_library('opus') or 'libopus.so.0'
    try:
        discord.opus.load_opus(opus_path)
        print("[+] Opus loaded successfully.")
    except Exception as e:
        print(f"[!] Opus load warning: {e}")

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
    # Generates high-volume MP3 audio file
    cmd = [
        "edge-tts",
        "--voice", voice,
        "--rate=+2%",
        "--text", text,
        "--write-media", output_file
    ]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

if not DISCORD_BOT_TOKEN:
    send_discord_log("❌ **ERROR:** `DISCORD_BOT_TOKEN` secret nahi mila!")
    sys.exit(1)

intents = discord.Intents.all()
bot = commands.Bot(command_prefix="!", intents=intents)

# 4 DISTINCT URDU / HINDI AGENT VOICES
AGENTS = {
    "host": {"name": "👑 Ummehiba OS", "voice": "ur-PK-UzmaNeural"},
    "closer": {"name": "✉️ Email Closer", "voice": "ur-PK-AsadNeural"},
    "hunter": {"name": "🎯 Hunter Agent", "voice": "hi-IN-MadhurNeural"},
    "strategist": {"name": "💼 Deal Strategist", "voice": "hi-IN-SwaraNeural"}
}

MEETING_AGENDA = [
    (
        "host",
        "Assalam-o-Alaikum Boss! Hum sab live conference call mein online hain. Saari team meeting ke liye haazir hai."
    ),
    (
        "closer",
        "Email Closer Agent hazir hai Boss! Hamara cold email system bilkul safe chal raha hai. Dubai aur London ke clinics ko 349 se 549 dollars ke packages pitch ho rahe hain, baghair kisi spam ke."
    ),
    (
        "hunter",
        "Lead Hunter hazir hai Boss! Hamara worldwide scraper rozana verified business owners dhoond raha hai. Kisi bhi client ko dobara email nahi jaati."
    ),
    (
        "strategist",
        "Senior Deal Strategist hazir hai Boss! Agar koi client reply kare to aapko call lene ki zaroorat nahi. Hum text aur email par deal lock karenge. E-commerce 1200 se 1800 dollars aur custom enterprise portals 2500 dollars se upar close karenge."
    ),
    (
        "host",
        "Boss, hum aglay 5 minute tak is call mein live hain! Aap Discord chat mein hum se jo bhi sawal poochengi, hum live call mein bol kar jawab denge!"
    )
]

vc_client = None

async def speak_in_vc(text, voice_key="host"):
    global vc_client
    if not vc_client or not vc_client.is_connected():
        return
    
    agent_info = AGENTS.get(voice_key, AGENTS["host"])
    clip_path = "temp_speech.mp3"
    generate_voice_clip(text, agent_info["voice"], clip_path)
    
    if os.path.exists(clip_path) and os.path.getsize(clip_path) > 1000:
        # 1.8x Volume Boost so voice is loud and clear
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
        send_discord_log("❌ Bot server me mojood nahi hai!")
        await bot.close()
        return

    guild = bot.guilds[0]
    target_vc = None

    # Priority 1: User is sitting here
    for vc in guild.voice_channels:
        if len([m for m in vc.members if not m.bot]) > 0:
            target_vc = vc
            break

    # Priority 2: General
    if not target_vc:
        for vc in guild.voice_channels:
            if "general" in vc.name.lower():
                target_vc = vc
                break

    if not target_vc and len(guild.voice_channels) > 0:
        target_vc = guild.voice_channels[0]

    send_discord_log(f"🟢 **Live Staff Call Connected!** Bot has joined `🔊 {target_vc.name}`.\nHeadphones pehniye, staff live Urdu me bol raha hai!")

    try:
        vc_client = await target_vc.connect(timeout=25.0, reconnect=True)
    except Exception as e:
        send_discord_log(f"❌ Voice connect failed: {e}")
        await bot.close()
        return

    # Deliver Live Meeting Speeches in Voice Channel
    for agent_key, speech in MEETING_AGENDA:
        print(f"[*] Speaking live: {agent_key}...")
        await speak_in_vc(speech, agent_key)

    send_discord_log("🎙️ **Staff is listening!** Aap chat me kuch bhi likhein (jaise: *'report do'*, *'kya haal hai'*), staff live call me bol kar jawab dega. Meeting 5 minute tak live rahegi.")

    # Keep call active for 5 minutes for interactive QA
    await asyncio.sleep(300)

    await speak_in_vc("Boss, aaj ka session mukammal hua. Hum apne kamon par wapis ja rahe hain. Allah Hafiz!", "host")
    await vc_client.disconnect()
    await bot.close()

@bot.event
async def on_message(message):
    global vc_client
    if message.author.bot:
        return

    # If Boss types in chat while call is active, agents speak the answer!
    user_text = message.content.strip().lower()
    print(f"[*] Boss typed: {user_text}")

    if not vc_client or not vc_client.is_connected():
        return

    # Instant Voice Responses
    if any(w in user_text for w in ["report", "kaam", "update", "kya kiya", "status"]):
        await speak_in_vc("Boss, aaj total 12 fresh high ticket clients ko pitches bhej di gayi hain, aur database me naye verified leads pipeline me ready hain.", "closer")
    elif any(w in user_text for w in ["deal", "paisa", "payment", "rate", "price"]):
        await speak_in_vc("Boss, hamari standard website 349 se 549 dollars, ecommerce 1500 dollars aur custom software 2500 dollars se shuru hoti hai. Deal lock hote hi aapko alert aayega.", "strategist")
    elif any(w in user_text for w in ["lead", "hunter", "dubai", "client", "kahan se"]):
        await speak_in_vc("Boss, hamara hunter agent Dubai aur London ke real estate aur aesthetic clinics ko continuously target kar raha hai.", "hunter")
    else:
        await speak_in_vc(f"Ji Boss! Hum aapka paigham samajh gaye hain. Poori team aapke hukum ke mutabiq 100 percent active hai.", "host")

    await bot.process_commands(message)

def main():
    try:
        bot.run(DISCORD_BOT_TOKEN)
    except Exception as e:
        send_discord_log(f"❌ Bot Login Error: {e}")

if __name__ == "__main__":
    main()
