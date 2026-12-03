import os
import sys
import time
import asyncio
import requests
import subprocess
from datetime import datetime

# Discord Webhooks & Bot Token
BOSS_WEBHOOK = os.getenv("DISCORD_BOSS_WEBHOOK") or os.getenv("BOSS_DISCORD", "")
DISCORD_BOT_TOKEN = os.getenv("DISCORD_BOT_TOKEN", "")

def send_discord_text(msg):
    print(f"[LOG] {msg}")
    if BOSS_WEBHOOK and "http" in BOSS_WEBHOOK:
        try:
            requests.post(BOSS_WEBHOOK, json={"content": msg}, timeout=10)
        except Exception as e:
            print(f"[!] Webhook error: {e}")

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

def main():
    print("=== [START] EXECUTIVE BOARDROOM MEETING ===")
    send_discord_text("🎙️ **[BOARDROOM MEETING] Staff is assembling in the Executive Conference Room...**")

    agenda = [
        {
            "agent": "👑 Host (Executive OS)",
            "voice": "en-US-ChristopherNeural",
            "text": "Assalam-o-Alaikum Boss. Welcome to the UMMEHIBA TECH Executive Boardroom Meeting. All department agents are assembled and online."
        },
        {
            "agent": "✉️ Email Closer Agent",
            "voice": "en-US-GuyNeural",
            "text": "Outreach Closer Desk reporting Boss. We have actively targeted high ticket clinics and real estate brokers across Dubai and London. Every outreach email is personalized with zero spam flags, quoting strictly 349 to 549 dollars."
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

    # 1. Generate Voice Audio Clips for all agents
    for idx, item in enumerate(agenda):
        clip_path = f"temp_meeting/clip_{idx}.mp3"
        print(f"[*] Recording {item['agent']}...")
        generate_voice_clip(item["text"], item["voice"], clip_path)
        if os.path.exists(clip_path):
            audio_files.append(clip_path)

    # 2. Combine all voices into one Master Meeting Audio
    concat_txt = "temp_meeting/concat.txt"
    with open(concat_txt, "w") as f:
        for a in audio_files:
            f.write(f"file '{os.path.abspath(a)}'\n")

    master_audio = "Boardroom_Meeting_Recording.mp3"
    subprocess.run([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0",
        
