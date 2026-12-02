import os
import sys
import json
import re
import time
import random
import urllib.parse
import subprocess
import requests
import asyncio
import edge_tts

GEMINI_KEY = os.getenv("GEMINI_KEY", "").strip()

def get_discord_webhook() -> str:
    # Safely find the valid Discord webhook URL from environment
    for key in ["DISCORD_BOSS_WEBHOOK", "DISCORD_WEBHOOK_URL", "DISCORD_WEBHOOK"]:
        val = os.getenv(key, "").strip()
        if val.startswith("https://discord.com/api/webhooks/"):
            return val
    # Search all environment variables in case of alternate naming
    for k, v in os.environ.items():
        if isinstance(v, str) and v.startswith("https://discord.com/api/webhooks/"):
            return v.strip()
    return ""

DISCORD_WEBHOOK = get_discord_webhook()

def get_target_topic() -> str:
    if len(sys.argv) > 1 and sys.argv[1].strip():
        return sys.argv[1].strip()
    env_order = os.getenv("BOSS_ORDER", "").strip()
    if env_order and env_order.lower() != "make_video":
        return env_order
    return "Pyramids of Egypt alien secrets"

def send_instant_discord_alert(topic: str):
    if not DISCORD_WEBHOOK:
        print("[!] Discord Webhook URL is missing or not starting with https://discord.com/api/webhooks/")
        return
    msg = {
        "content": (
            f"🎬 **VIDEO ENGINE ACTIVATED!**\n"
            f"📌 **Topic:** `{topic}`\n"
            f"⏳ **Status:** 3D Photorealistic scenes & narration render ho rahi hain... Agle 2 se 3 minute mein mukammal MP4 file yahan deliver ho jayegi!"
        )
    }
    try:
        requests.post(DISCORD_WEBHOOK, json=msg, timeout=15)
        print("[+] Instant Discord start alert sent!")
    except Exception as e:
        print(f"[!] Discord start alert error (ignored): {e}")

def call_gemini(prompt: str) -> str:
    if not GEMINI_KEY:
        print("[!] GEMINI_KEY not found.")
        return ""
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={GEMINI_KEY}"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.7, "maxOutputTokens": 1000}
    }
    try:
        r = requests.post(url, json=payload, timeout=30)
        data = r.json()
        return data["candidates"][0]["content"]["parts"][0]["text"].strip()
    except Exception as e:
        print(f"[!] Gemini Error: {e}")
        return ""

def generate_documentary_script(topic: str):
    prompt = f"""
You are an award-winning documentary filmmaker.
Create a short, captivating 4-scene documentary script about: "{topic}".

Return ONLY a valid JSON array of 4 scenes with this EXACT schema:
[
  {{
    "scene_num": 1,
    "narration": "Captivating voiceover sentence for scene 1 (approx 15 words).",
    "image_prompt": "Cinematic 3D hyperrealistic render of {topic}, dramatic lighting, 8k octane render, no text, no watermark"
  }},
  ...
]
Do not wrap in markdown or conversational text. Raw JSON array only.
"""
    raw_response = call_gemini(prompt)
    if raw_response:
        try:
            cleaned = re.sub(r'```json\s*', '', raw_response)
            cleaned = re.sub(r'```', '', cleaned).strip()
            scenes = json.loads(cleaned)
            if isinstance(scenes, list) and len(scenes) > 0:
                return scenes
        except Exception as e:
            print(f"[!] Script parse fallback: {e}")
    
    # Safe fallback script
    return [
        {
            "scene_num": 1,
            "narration": f"For centuries, the mystery behind {topic} has baffled modern science and historians.",
            "image_prompt": f"Ancient Egypt Great Pyramids at sunset, extraterrestrial constellations in sky, cinematic 8k photorealistic, no text"
        },
        {
            "scene_num": 2,
            "narration": "Massive stone blocks carved with pinpoint laser precision that defies our best contemporary machinery.",
            "image_prompt": "Futuristic technology building Egyptian pyramids, glowing hieroglyphics, hyperrealistic 8k render, no text"
        },
        {
            "scene_num": 3,
            "narration": "Perfect mathematical alignment with distant star systems suggests connections beyond our world.",
            "image_prompt": "Pyramids aligning with Orion constellation, beam of light pointing to cosmos, 8k octane render, no text"
        },
        {
            "scene_num": 4,
            "narration": "Are they mere tombs, or monuments left by an advanced ancient intelligence? The truth awaits.",
            "image_prompt": "Mysterious golden glow emerging from inside pyramid chamber, cinematic lighting, photorealistic 8k, no text"
        }
    ]

async def generate_voiceover(text: str, output_path: str):
    try:
        communicate = edge_tts.Communicate(text, voice="en-US-ChristopherNeural", rate="+0%", pitch="+0Hz")
        await communicate.save(output_path)
    except Exception as e:
        print(f"[!] Edge-TTS error, generating silent fallback: {e}")
        subprocess.run(["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-t", "5", output_path], check=False)

def get_audio_duration(file_path: str) -> float:
    try:
        cmd = [
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", file_path
        ]
        res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=True)
        return float(res.stdout.strip())
    except Exception:
        return 5.0

def download_pollinations_image(prompt: str, output_path: str):
    clean_prompt = f"{prompt}, cinematic lighting, photorealistic, 8k resolution, no watermark, no text"
    encoded = urllib.parse.quote(clean_prompt)
    seed = random.randint(1000, 999999)
    url = f"https://image.pollinations.ai/prompt/{encoded}?width=1280&height=720&nologo=true&seed={seed}"
    
    for _ in range(2):
        try:
            r = requests.get(url, timeout=20)
            if r.status_code == 200 and len(r.content) > 5000:
                with open(output_path, "wb") as f:
                    f.write(r.content)
                return True
        except Exception:
            time.sleep(1)
            
    # Fallback solid cinematic background
    subprocess.run([
        "ffmpeg", "-y", "-f", "lavfi", "-i", "color=c=0x0a0a14:s=1280x720:d=1",
        "-vframes", "1", output_path
    ], check=False)
    return True

def create_srt_file(text: str, duration: float, srt_path: str):
    def fmt_time(sec):
        h = int(sec // 3600)
        m = int((sec % 3600) // 60)
        s = int(sec % 60)
        ms = int((sec - int(sec)) * 1000)
        return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"

    words = text.split()
    chunks = []
    chunk_size = 5
    for i in range(0, len(words), chunk_size):
        chunks.append(" ".join(words[i:i + chunk_size]))
    if not chunks:
        chunks = [text]
        
    time_per_chunk = duration / len(chunks)
    with open(srt_path, "w", encoding="utf-8") as f:
        for idx, chunk in enumerate(chunks):
            start = idx * time_per_chunk
            end = (idx + 1) * time_per_chunk
            f.write(f"{idx + 1}\n{fmt_time(start)} --> {fmt_time(end)}\n{chunk}\n\n")

def render_scene(img_path: str, audio_path: str, srt_path: str, out_clip: str):
    vf_filter = (
        f"scale=1360:768,crop=1280:720:40:24,"
        f"subtitles={srt_path}:force_style='FontSize=22,Bold=1,PrimaryColour=&H0000FFFF,OutlineColour=&H00000000,BorderStyle=1,Outline=2,Shadow=1,Alignment=2,MarginV=35'"
    )
    cmd = [
        "ffmpeg", "-y",
        "-loop", "1", "-i", img_path,
        "-i", audio_path,
        "-vf", vf_filter,
        "-c:v", "libx264", "-tune", "stillimage", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k",
        "-shortest",
        out_clip
    ]
    try:
        subprocess.run(cmd, check=True)
    except Exception as e:
        print(f"[!] Subtitle render failed ({e}), rendering clean video without subtitles...")
        fallback_vf = "scale=1360:768,crop=1280:720:40:24"
        cmd_fallback = [
            "ffmpeg", "-y",
            "-loop", "1", "-i", img_path,
            "-i", audio_path,
            "-vf", fallback_vf,
            "-c:v", "libx264", "-tune", "stillimage", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k",
            "-shortest",
            out_clip
        ]
        subprocess.run(cmd_fallback, check=True)

def send_video_to_discord(video_path: str, topic: str, total_duration: float, scenes_count: int):
    if not DISCORD_WEBHOOK:
        print("[!] No valid DISCORD_WEBHOOK found to deliver video.")
        return
        
    file_size_mb = os.path.getsize(video_path) / (1024 * 1024)
    print(f"[*] Delivering video to Discord ({file_size_mb:.2f} MB)...")
    
    content_msg = (
        f"🎬 **AI Documentary Video Rendered & Delivered!**\n"
        f"📌 **Topic:** `{topic}`\n"
        f"⏱️ **Duration:** `{total_duration:.1f}s` | 🎞️ **Scenes:** `{scenes_count}`\n"
        f"✨ **Specs:** 3D Photorealistic Visuals, Christopher Voiceover, Dynamic Yellow Captions, 100% Watermark Free."
    )
    
    if file_size_mb < 24.5:
        try:
            with open(video_path, "rb") as f:
                files = {"file": (f"documentary_{int(time.time())}.mp4", f, "video/mp4")}
                data = {"content": content_msg}
                r = requests.post(DISCORD_WEBHOOK, data=data, files=files, timeout=60)
                if r.status_code in [200, 204]:
                    print("[✓] Video posted directly into Discord chat!")
                    return
        except Exception as e:
            print(f"[!] Direct upload exception: {e}")
                
    # Fallback notification
    try:
        payload = {"content": content_msg + f"\n📦 File size is {file_size_mb:.1f}MB (Saved in GitHub Artifacts)."}
        requests.post(DISCORD_WEBHOOK, json=payload, timeout=15)
    except Exception:
        pass

def main():
    topic = get_target_topic()
    print("=" * 50)
    print(f"[*] Starting Video Maker Engine for: {topic}")
    print(f"[*] Detected Discord Webhook: {'YES' if DISCORD_WEBHOOK else 'NO'}")
    print("=" * 50)
    
    send_instant_discord_alert(topic)
    
    scenes = generate_documentary_script(topic)
    print(f"[+] Loaded {len(scenes)} scenes.")
    
    rendered_clips = []
    total_duration = 0.0
    
    for idx, sc in enumerate(scenes):
        scene_num = idx + 1
        narration = sc.get("narration", "")
        img_prompt = sc.get("image_prompt", topic)
        
        print(f"\n--- Scene {scene_num}/{len(scenes)} ---")
        audio_file = f"temp_audio_{scene_num}.mp3"
        img_file = f"temp_img_{scene_num}.jpg"
        srt_file = f"temp_sub_{scene_num}.srt"
        clip_file = f"temp_clip_{scene_num}.mp4"
        
        asyncio.run(generate_voiceover(narration, audio_file))
        duration = get_audio_duration(audio_file)
        total_duration += duration
        
        download_pollinations_image(img_prompt, img_file)
        create_srt_file(narration, duration, srt_file)
        render_scene(img_file, audio_file, srt_file, clip_file)
        rendered_clips.append(clip_file)

    concat_txt = "concat_list.txt"
    with open(concat_txt, "w") as f:
        for clip in rendered_clips:
            f.write(f"file '{clip}'\n")
            
    final_output = "final_documentary.mp4"
    cmd = [
        "ffmpeg", "-y", "-f", "concat", "-safe", "0",
        "-i", concat_txt, "-c", "copy", final_output
    ]
    subprocess.run(cmd, check=True)
    
    send_video_to_discord(final_output, topic, total_duration, len(scenes))
    
    # Cleanup
    for i in range(1, len(scenes) + 1):
        for f in [f"temp_audio_{i}.mp3", f"temp_img_{i}.jpg", f"temp_sub_{i}.srt", f"temp_clip_{i}.mp4"]:
            if os.path.exists(f):
                try:
                    os.remove(f)
                except Exception:
                    pass

if __name__ == "__main__":
    main()
