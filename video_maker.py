import os
import re
import json
import time
import random
import subprocess
import urllib.parse
import requests
import asyncio

GEMINI_KEY = os.getenv("GEMINI_KEY")
VIDEO_DISCORD = os.getenv("VIDEO_DISCORD")
BOSS_ORDER = os.getenv("BOSS_ORDER", "Mysterious Facts and Secrets")

def send_discord_msg(title, desc, color=3066993):
    if not VIDEO_DISCORD:
        return
    embed = {
        "title": title,
        "description": desc,
        "color": color,
        "footer": {"text": "UMMEHIBA TECH • Universal Video Studio"}
    }
    try:
        requests.post(VIDEO_DISCORD, json={"embeds": [embed]}, timeout=10)
    except Exception as e:
        print(f"Discord error: {e}")

def upload_video_to_discord(file_path, topic):
    if not VIDEO_DISCORD or not os.path.exists(file_path):
        return
    try:
        file_size_mb = os.path.getsize(file_path) / (1024 * 1024)
        print(f"Generated video size: {file_size_mb:.2f} MB")
        
        if file_size_mb < 25:
            with open(file_path, "rb") as f:
                payload = {
                    "content": f"🎉 **Sir, aapki Subtitled Documentary Video Ready hai!**\n📌 **Topic:** `{topic}`\n• Dynamic On-Screen Subtitles: Active\n• Zero Watermark, 100% Monetization Ready\n\nNeeche direct play ya download karein:"
                }
                files = {"file": (file_path, f, "video/mp4")}
                requests.post(VIDEO_DISCORD, data=payload, files=files, timeout=90)
                print("Direct video uploaded to Discord!")
        else:
            send_discord_msg(
                "🎉 Video Ready (High Quality)!",
                f"Video ready ho gayi hai ({file_size_mb:.1f}MB). GitHub Actions ke Artifacts se download karein."
            )
    except Exception as e:
        print(f"Error uploading video to Discord: {e}")

def get_font_path():
    font_candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    ]
    for f in font_candidates:
        if os.path.exists(f):
            return f
    return None

def generate_video_plan(topic):
    prompt = f"""
    You are an elite YouTube documentary director. Create a 5-scene viral documentary about: "{topic}".
    
    Respond in STRICT JSON format (no markdown, no extra explanation):
    {{
      "scenes": [
        {{
          "scene_num": 1,
          "image_prompt": "Cinematic visual establishing shot of {topic}, dark moody atmosphere, volumetric lighting, 8k",
          "voiceover": "Did you know the dark truth behind this mystery that was hidden from the world for centuries?",
          "subtitle": "THE UNTOLD MYSTERY"
        }},
        {{
          "scene_num": 2,
          "image_prompt": "Mysterious close-up historical details of {topic}, cinematic 3d render, dramatic shadows",
          "voiceover": "Historians and modern researchers have spent decades trying to decode what really happened here.",
          "subtitle": "SECRETS LOCKED AWAY"
        }},
        {{
          "scene_num": 3,
          "image_prompt": "Epic grand perspective of {topic}, dramatic lighting, photorealistic masterpiece",
          "voiceover": "Strange occurrences and architectural wonders that modern science still cannot fully explain.",
          "subtitle": "BEYOND SCIENTIFIC EXPLANATION"
        }},
        {{
          "scene_num": 4,
          "image_prompt": "Intricate structural and hidden elements of {topic}, ancient hyper-detailed render",
          "voiceover": "Beneath the surface lies a startling discovery that continues to puzzle investigators.",
          "subtitle": "THE TRUTH BENEATH"
        }},
        {{
          "scene_num": 5,
          "image_prompt": "Majestic starlit sky over {topic}, epic cinematic wide shot, ultra hd wallpaper",
          "voiceover": "One of the greatest wonders on earth. Subscribe and follow for more untold stories.",
          "subtitle": "FOLLOW FOR MORE MYSTERIES"
        }}
      ]
    }}
    """
    if GEMINI_KEY:
        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={GEMINI_KEY}"
            resp = requests.post(url, json={"contents": [{"parts": [{"text": prompt}]}]}, timeout=18)
            if 
