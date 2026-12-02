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
    except Exception:
        pass

def upload_video_to_discord(file_path, topic):
    if not VIDEO_DISCORD or not os.path.exists(file_path):
        return
    try:
        file_size_mb = os.path.getsize(file_path) / (1024 * 1024)
        print(f"Generated video size: {file_size_mb:.2f} MB")
        
        if file_size_mb < 25:
            with open(file_path, "rb") as f:
                payload = {
                    "content": f"🎉 **Sir, aapki Subtitled Documentary Video Ready hai!**\n📌 **Topic:** `{topic}`\n• Dynamic Subtitles: Active on screen\n• Zero Watermark, 100% Monetization Ready\n\nNeeche direct play ya download karein:"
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
    fonts = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    ]
    for f in fonts:
        if os.path.exists(f):
            return f
    return None

def escape_text(text):
    safe = text.replace("\\", "").replace("'", "").replace('"', "").replace(":", "\\:").replace("%", "\\%")
    return safe.strip()

def generate_video_plan(topic):
    prompt = f"""
    You are an elite YouTube documentary director. Create a 5-scene viral documentary about: "{topic}".
    
    Respond in STRICT JSON format (no markdown, no extra explanation):
    {{
      "scenes": [
        {{
          "scene_num": 1,
          "image_prompt": "Cinematic visual establishing shot of {topic}, dark moody atmosphere, volumetric lighting, 8k",
          "voiceover": "Did you know the dark truth behind this mystery that was hidden from the world?",
          "subtitle": "THE UNTOLD MYSTERY"
        }},
        {{
          "scene_num": 2,
          "image_prompt": "Mysterious close-up historical details of {topic}, cinematic 3d render, dramatic shadows",
          "voiceover": "Historians and experts have spent decades trying to explain what actually happened here.",
          "subtitle": "HIDDEN SECRETS DEEP INSIDE"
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
          "voiceover": "Beneath the surface lies a secret that continues to puzzle researchers worldwide.",
          "subtitle": "THE TRUTH BENEATH THE SURFACE"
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
            if resp.status_code == 200:
                raw = resp.json()['candidates'][0]['content']['parts'][0]['text']
                clean = re.sub(r'```json\s*|\s*```', '', raw).strip()
                return json.loads(clean)
        except Exception as e:
            print(f"Gemini error: {e}")

    # Fallback plan
    return {
        "scenes": [
            {"scene_num": 1, "image_prompt": f"Cinematic 3d dark mysterious {topic} 8k", "voiceover": f"What if everything you knew about {topic} was only half the truth?", "subtitle": "THE SHOCKING TRUTH"},
            {"scene_num": 2, "image_prompt": f"Photorealistic interior details of {topic} dramatic lighting", "voiceover": "Deep beneath the surface lies a mystery that historians still debate today.", "subtitle": "SECRETS LOCKED AWAY"},
            {"scene_num": 3, "image_prompt": f"Volumetric lighting aerial view of {topic} majestic render", "voiceover": "Architectural marvels and hidden chambers that defy modern explanation.", "subtitle": "ANCIENT MARVELS"},
            {"scene_num": 4, "image_prompt": f"Dark moody atmosphere of {topic} hyper realistic", "voiceover": "Strange events that have left investigators completely speechless.", "subtitle": "UNEXPLAINED PHENOMENON"},
            {"scene_num": 5, "image_prompt": f"Epic grand final scene of {topic} cinematic 8k", "voiceover": "Subscribe and follow for more untold secrets of the world.", "subtitle": "SUBSCRIBE FOR MORE"}
        ]
    }

def download_image(prompt, filename):
    headers = {"User-Agent": "Mozilla/5.0"}
    seed = random.randint(1000, 999999)
    url = f"https://image.pollinations.ai/prompt/{urllib.parse.quote(prompt)}?width=1344&height=756&nologo=true&seed={seed}"
    for attempt in range(3):
        try:
            r = requests.get(url, headers=headers, timeout=30)
            if r.status_code == 200 and len(r.content) > 15000:
                with open(filename, "wb") as f:
                    f.write(r.content)
                return True
        except:
            time.sleep(2)
    # Fallback
    try:
        r = requests.get(f"https://picsum.photos/1280/720?random={seed}", timeout=15)
        with open(filename, "wb") as f:
            f.write(r.content)
        return True
    except:
        return False

async def create_scene_voice(text, filename):
    try:
        import edge_tts
        voice = "en-US-ChristopherNeural"
        comm = edge_tts.Communicate(text, voice, rate="+2%")
        await comm.save(filename)
        return True
    except Exception as e:
        print(f"TTS error: {e}")
        return False

def get_audio_duration(audio_file):
    cmd = ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", audio_file]
    res = subprocess.run(cmd, capture_output=True, text=True)
    try:
        return float(res.stdout.strip())
    except:
        return 6.0

def make_scene_clip(image_file, audio_file, subtitle_text, output_clip):
    dur = get_audio_duration(audio_file)
    dur = max(4.0, dur + 0.3)
    font_path = get_font_path()
    safe_sub = escape_text(subtitle_text)
    
    # 1. Watermark-free crop + 3D Pan-Zoom
    base_filter = (
        f"scale=1380:780,"
        f"crop=1280:720:50:30,"
        f"zoompan=z='min(zoom+0.0012,1.15)':d={int(dur*30)}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1280x720:fps=30,"
        f"eq=contrast=1.05:saturation=1.12"
    )
    
    # 2. Add Subtitles (Yellow text with dark box at bottom)
    if font_path and safe_sub:
        draw_sub = 
