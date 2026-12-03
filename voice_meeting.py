import os
import sys
import time
import asyncio
import requests
import subprocess
import discord
from discord.ext import commands

BOSS_WEBHOOK = os.getenv("DISCORD_BOSS_WEBHOOK") or os.getenv("BOSS_DISCORD", "")
DISCORD_BOT_TOKEN = os.getenv("DISCORD_BOT_TOKEN", "").strip()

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
        "--text", text,
        "--write-media", output_file
    ]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

if not DISCORD_BOT_TOKEN:
    send_discord_log("❌ **ERROR:** `DISCORD_BOT_TOKEN` secret GitHub me nahi mila! Bot live call par nahi aa sakta.")
    print("[ERROR] No bot token.")
    sys.exit(1)

intents = discord.Intents.all()
bot = commands.Bot(command_prefix="!", intents=intents)

agenda = [
    {
        "agent": "👑 Host (Executive OS)",
        "voice": "en-US-ChristopherNeural",
        "text": "Assalam-o-Alaikum Boss. We are live in the conference room. All department agents have joined the call and are ready to report."
    },
    {
        "agent": "✉️ Email Closer Agent",
        "voice": "en-US-GuyNeural",
        "text": "Email Closer Agent here Boss. Our global outbound pipeline is fully active. We are targeting high-ticket clinics and luxury real estate in Dubai and London. Every email is verified with zero spam flags, locked strictly at 349 to 549 dollars."
    },
    {
        "agent": "🎯 Lead Hunter Agent",
        "voice": "en-US-EricNeural",
        "text": "Lead Hunter Agent reporting Boss. We are continuously scraping verified decision makers and business owners. No duplicate emails are ever contacted. The database is loaded with fresh prospects."
    },
    {
        "agent": "💼 Senior Deal Strategist",
        "voice": "en-US-JennyNeural",
        "text": "Senior Deal Strategist here Boss. Remember, you never need to speak on client phone calls. We handle everything through email and text. For e-commerce stores we lock 1200 to 1800 dollars, and enterprise web applications above 2500 dollars. 50 percent deposit is required upfront."
    },
    {
        "agent": "👑 Host (Executive OS)",
        "voice": "en-US-ChristopherNeural",
        "text": "That concludes our live verbal briefing Boss. The floor is open. All agents will remain on standby."
    }
]

@bot.event
async def on_ready():
    print(f"[+] Bot logged in as: {bot.user.name} ({bot.user.id})")
    send_discord_log(f"🤖 **Bot Online:** `{bot.user.name}` is connecting to your Voice Channel...")

    if len(bot.guilds) == 0:
        send_discord_log("❌ **ERROR:** Bot aapke Discord server me mojood nahi hai! Pehle bot ko server me invite karein.")
        await bot.close()
        return

    # Find Voice Channel
    target_vc = None
    target_guild = bot.guilds[0]

    # Priority 1: Channel where human is currently sitting
    for vc in target_guild.voice_channels:
        human_members = [m for m in vc.members if not m.bot]
        if len(human_members) > 0:
            target_vc = vc
            print(f"[*] Found active user in VC: {vc.name}")
            break

    # Priority 2: General Voice Channel
    if not target_vc:
        for vc in target_guild.voice_channels:
            if "general" in vc.name.lower():
                target_vc = vc
                break

    # Priority 3: First available Voice Channel
    if not target_vc and len(target_guild.voice_channels) > 0:
        target_vc = target_guild.voice_channels[0]

    if not target_vc:
        send_discord_log("❌ **ERROR:** Server me koi Voice Channel nahi mila! Ek voice channel (e.g. General) banayein.")
        await bot.close()
        return

    send_discord_log(f"🟢 **Live Call Connected!** Bot has entered `🔊 {target_vc.name}`. Suniye, staff aawaz me bol raha hai!")

    try:
        vc_client = await target_vc.connect(timeout=25.0, reconnect=True)
    except Exception as e:
        send_discord_log(f"❌ **Voice Connect Error:** `{e}`")
        await bot.close()
        return

    os.makedirs("live_meeting_temp", exist_ok=True)

    # Speak each agent sequentially into the live call
    for idx, item in enumerate(agenda):
        clip = f"live_meeting_temp/speech_{idx}.mp3"
        print(f"[*] Live Speaking: {item['agent']}...")
        generate_voice_clip(item["text"], item["voice"], clip)

        if os.path.exists(clip):
            audio_source = discord.FFmpegPCMAudio(clip)
            vc_client.play(audio_source)
            while vc_client.is_playing():
                await asyncio.sleep(0.5)
            await asyncio.sleep(0.8)

    print("[*] All agents finished speaking live.")
    send_discord_log("✅ **Meeting Finished:** All agents have delivered their verbal reports in the Voice Channel.")
    
    # Stay in call for 30 seconds before disconnecting
    await asyncio.sleep(30)
    await vc_client.disconnect()
    await bot.close()

def main():
    print("=== [START] CONNECTING TO DISCORD LIVE VOICE ===")
    try:
        bot.run(DISCORD_BOT_TOKEN)
    except Exception as e:
        send_discord_log(f"❌ **Bot Login Failed:** `{e}`. Check your `DISCORD_BOT_TOKEN` in GitHub Secrets.")

if __name__ == "__main__":
    main()
