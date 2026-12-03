import os
import sys
import time
import asyncio
import subprocess
import requests
import discord
from discord.ext import commands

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

def generate_voice_clip(text, voice, output_mp3):
    """Generates MP3 using Edge-TTS with natural Urdu/Hindi voices."""
    cmd = [
        "edge-tts",
        "--voice", voice,
        "--rate=+3%",
        "--volume=+50%",
        "--text", text,
        "--write-media", output_mp3
    ]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return os.path.exists(output_mp3) and os.path.getsize(output_mp3) > 1000

if not DISCORD_BOT_TOKEN:
    send_discord_log("❌ `DISCORD_BOT_TOKEN` secret nahi mila!")
    sys.exit(1)

intents = discord.Intents.default()
intents.voice_states = True
intents.guilds = True
intents.message_content = True
bot = commands.Bot(command_prefix="!", intents=intents)

# 4 DISTINCT HIGH QUALITY VOICES
STAFF_MEETING = [
    {
        "agent": "👑 Host (Executive OS)",
        "voice": "ur-PK-AsadNeural",
        "text": "Assalam-o-Alaikum Boss! Hum sab live conference call mein online hain. Saari team meeting ke liye haazir hai."
    },
    {
        "agent": "✉️ Email Closer Agent",
        "voice": "hi-IN-MadhurNeural",
        "text": "Email Closer Agent hazir hai Boss! Hamara cold email system bilkul safe chal raha hai. Dubai aur London ke clinics ko 349 se 549 dollars ke packages pitch ho rahe hain, baghair kisi spam ke."
    },
    {
        "agent": "🎯 Lead Hunter Agent",
        "voice": "ur-PK-AsadNeural",
        "text": "Lead Hunter hazir hai Boss! Hamara worldwide scraper rozana verified business owners dhoond raha hai. Kisi bhi client ko dobara email nahi jaati."
    },
    {
        "agent": "💼 Senior Deal Strategist",
        "voice": "hi-IN-SwaraNeural",
        "text": "Senior Deal Strategist hazir hai Boss! Agar koi client reply kare to aapko call lene ki zaroorat nahi. Hum text aur email par deal lock karenge. E-commerce 1200 se 1800 dollars aur custom enterprise portals 2500 dollars se upar close karenge."
    },
    {
        "agent": "👑 Host (Executive OS)",
        "voice": "ur-PK-AsadNeural",
        "text": "Boss, hum call par live online hain. All systems operational hain!"
    }
]

@bot.event
async def on_ready():
    print(f"[+] Bot Online: {bot.user.name}")
    if len(bot.guilds) == 0:
        return

    guild = bot.guilds[0]
    target_vc = None

    # Priority 1: User is sitting in VC
    for vc in guild.voice_channels:
        if len([m for m in vc.members if not m.bot]) > 0:
            target_vc = vc
            break
        if "general" in vc.name.lower() and target_vc is None:
            target_vc = vc

    if not target_vc and len(guild.voice_channels) > 0:
        target_vc = guild.voice_channels[0]

    send_discord_log(f"🟢 **Live Staff Call Connected!** Bot joined `🔊 {target_vc.name}`.\nHeadphones pehniye, staff live Urdu me bol raha hai!")

    try:
        vc_client = await target_vc.connect(timeout=25.0, reconnect=True)
    except Exception as e:
        send_discord_log(f"❌ Voice connect failed: {e}")
        await bot.close()
        return

    os.makedirs("meeting_audio_clips", exist_ok=True)

    # Play Each Agent in Live Call with Opus Audio
    for idx, item in enumerate(STAFF_MEETING):
        mp3_file = f"meeting_audio_clips/speech_{idx}.mp3"
        print(f"[*] Pre-generating audio: {item['agent']}...")
        success = generate_voice_clip(item["text"], item["voice"], mp3_file)

        if success:
            send_discord_log(f"🗣️ **Speaking in Call:** {item['agent']}")
            # Direct Opus streaming - guaranteed audible on Discord mobile & desktop
            audio_source = discord.FFmpegOpusAudio(
                mp3_file,
                options="-filter:a volume=1.8"
            )
            vc_client.play(audio_source)
            while vc_client.is_playing():
                await asyncio.sleep(0.5)
            await asyncio.sleep(1.0)
        else:
            print(f"[!] Failed to generate speech for {item['agent']}")

    send_discord_log("✅ **All 4 Agents Have Delivered Their Briefing in the Call!**")
    
    # Keep bot alive in call for 2 minutes
    await asyncio.sleep(120)
    await vc_client.disconnect()
    await bot.close()

def main():
    try:
        bot.run(DISCORD_BOT_TOKEN)
    except Exception as e:
        send_discord_log(f"❌ Bot Error: {e}")

if __name__ == "__main__":
    main()
