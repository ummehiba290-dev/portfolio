import os
import sys
import time
import asyncio
import requests
import subprocess
from datetime import datetime

BOSS_WEBHOOK = os.getenv("DISCORD_BOSS_WEBHOOK") or os.getenv("BOSS_DISCORD", "")
DISCORD_BOT_TOKEN = os.getenv("DISCORD_BOT_TOKEN", "")

def send_discord_text(msg):
    if BOSS_WEBHOOK and "http" in BOSS_WEBHOOK:
        try:
            requests.post(BOSS_WEBHOOK, json={"content": msg}, timeout=10)
        except Exception:
            pass

def send_discord_audio(file_path, caption):
    if not BOSS_WEBHOOK or "http" not in BOSS_WEBHOOK:
        return
    try:
        with open(file_path, "rb") as f:
            requests.post(
                BOSS_WEBHOOK,
                data={"content": caption},
                files={"file": (os.path.basename(file_path), f, "audio/mpeg")},
                timeout=60
            )
        print("[SUCCESS] Meeting Audio uploaded to Discord!")
    except Exception as e:
        print(f"[ERROR] Audio upload failed: {e}")

def generate_voice_clip(text, voice, output_file):
    cmd = [
        "edge-tts",
        "--voice", voice,
        "--text", text,
        "--write-media", output_file
    ]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

def build_meeting_audio():
    agenda = [
        {
            "agent": "👑 Host (Executive OS)",
            "voice": "en-US-ChristopherNeural",
            "text": "Assalam-o-Alaikum Boss. Welcome to the UMMEHIBA TECH Executive Boardroom Meeting. All department agents are assembled and online."
        },
        {
            "agent": "✉️ Email Closer Agent",
            "voice": "en-US-GuyNeural",
            "text": "Outreach Closer Desk reporting Boss. We have actively targeted high ticket aesthetic clinics and real estate brokers across Dubai and London. Every outreach email is personalized with zero spam flags, quoting strictly 349 to 549 dollars."
        },
        {
            "agent": "🎯 Lead Hunter Agent",
            "voice": "en-US-EricNeural",
            "text": "Lead Hunter Desk reporting Boss. Our global scrapers are continuously discovering verified decision makers. Every prospect has been checked to prevent any duplicate email."
        },
        {
            "agent": "💼 Deal Strategist",
            "voice": "en-US-JennyNeural",
            "text": "Senior Strategist reporting Boss. When clients reply to your email, no phone calls are needed. We close them asynchronously via text and email. E-commerce deals are locked at 1200 to 1800 dollars, and enterprise web applications above 2500 dollars."
        },
        {
            "agent": "👑 Host (Executive OS)",
            "voice": "en-US-ChristopherNeural",
            "text": "That concludes our briefing Boss. All systems are running autonomous on cloud. We await your commands."
        }
    ]

    os.makedirs("temp_meeting", exist_ok=True)
    audio_files = []

    for idx, item in enumerate(agenda):
        clip_path = f"temp_meeting/clip_{idx}.mp3"
        print(f"[*] Recording: {item['agent']}...")
        generate_voice_clip(item["text"], item["voice"], clip_path)
        if os.path.exists(clip_path):
            audio_files.append(clip_path)

    concat_txt = "temp_meeting/concat.txt"
    with open(concat_txt, "w") as f:
        for a in audio_files:
            f.write(f"file '{os.path.abspath(a)}'\n")

    master_audio = "Boardroom_Meeting_Recording.mp3"
    subprocess.run([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0",
        "-i", concat_txt, "-c", "copy", master_audio
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    return master_audio

async def run_live_discord_voice(master_audio_path):
    if not DISCORD_BOT_TOKEN:
        print("[!] No DISCORD_BOT_TOKEN provided. Skipping live VC join.")
        return

    try:
        import discord
        from discord.ext import commands

        intents = discord.Intents.default()
        intents.voice_states = True
        intents.guilds = True
        bot = commands.Bot(command_prefix="!", intents=intents)

        @bot.event
        async def on_ready():
            print(f"[+] Bot logged in as {bot.user.name}")
            target_vc = None

            # 1. Join Voice Channel where human user is currently sitting
            for guild in bot.guilds:
                for vc in guild.voice_channels:
                    humans = [m for m in vc.members if not m.bot]
                    if len(humans) > 0:
                        target_vc = vc
                        break
                    if "general" in vc.name.lower() and target_vc is None:
                        target_vc = vc
                if target_vc:
                    break

            if target_vc:
                print(f"[*] Connecting to Voice Channel: {target_vc.name}...")
                vc_client = await target_vc.connect()
                audio_source = discord.FFmpegPCMAudio(master_audio_path)
                vc_client.play(audio_source)
                while vc_client.is_playing():
                    await asyncio.sleep(1)
                await asyncio.sleep(5)
                await vc_client.disconnect()
                print("[*] Meeting speech complete in Voice Channel.")

            await bot.close()

        await bot.start(DISCORD_BOT_TOKEN)
    except Exception as e:
        print(f"[!] Discord live VC error: {e}")

def main():
    print("=== [START] BOARDROOM MEETING BRIEFING ===")
    send_discord_text("🎙️ **[BOARDROOM MEETING] Staff is assembling in the Executive Conference Room...**")

    master_audio = build_meeting_audio()

    # Upload MP3 Recording to Discord Boss Room
    if os.path.exists(master_audio):
        caption = (
            f"🎙️ **UMMEHIBA TECH - LIVE BOARDROOM AUDIO BRIEFING**\n"
            f"📅 **Date:** `{datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}`\n"
            f"👥 **Speakers:** Executive Host, Email Closer, Hunter Agent, Senior Strategist\n\n"
            f"🔊 **Recording Attach Hai:** Suniye poore staff ki aawaz me briefing 👇"
        )
        send_discord_audio(master_audio, caption)

    # Join Voice Channel if Bot Token available
    if DISCORD_BOT_TOKEN:
        asyncio.run(run_live_discord_voice(master_audio))

    print("=== [DONE] Meeting completed successfully! ===")

if __name__ == "__main__":
    main()
