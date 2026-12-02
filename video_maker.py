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

GEMINI_KEY = os.getenv("GEMINI_KEY", "")
DISCORD_WEBHOOK = os.getenv("DISCORD_BOSS_WEBHOOK") or os.getenv("DISCORD_WEBHOOK_URL") or os.getenv("DISCORD_WEBHOOK")

def get_target_topic():
    # Priority: CLI argument -> BOSS_ORDER env -> default topic
    if len(sys.argv) > 1 and sys.argv[1].strip():
        return sys.argv[1].strip()
    env_topic = os.getenv("BOSS_ORDER", "").strip()
    if env_topic and env_topic.lower() != "make_video":
        return env_topic
    return "The Future of AI Automation in 2025"

def call_gemini(prompt: str) -> str:
    if not GEMINI_KEY:
        print("[!] GEMINI_KEY not found in environment.")
        return ""
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={GEMINI_KEY}"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.7, "maxOutputTokens": 1000}
    }
    try:
        r = requests.post(url, json=payload, timeout=40)
        data = r.json()
        return data["candidates"][0]["content"]["parts"][0]["text"].strip()
    except Exception as e:
        print(f"[!] Gemini Error: {e}")
        return ""

def generate_documentary_script(topic: str):
    prompt = f"""
You are an award-winning documentary filmmaker and scriptwriter.
Create a short, captivating 4-scene documentary script about the topic: "{topic}".

Return ONLY a valid JSON array of 4 scenes with this EXACT schema:
[
  {{
    "scene_num": 1,
    "narration": "Clear, engaging voiceover sentence for scene 1 (approx 15-20 words).",
    "image_prompt": "Cinematic 3D hyperrealistic render, highly detailed, octane render, 8k, dramatic lighting, no text, no watermark, concept art"
  }},
  ...
]
Do not wrap in markdown or any other explanation. Just raw JSON array.
"""
    raw_response = call_gemini(prompt)
    try:
        cleaned = re.sub(r'```json\s*', '', raw_response)
        cleaned = re.sub(r'```', '', cleaned).strip()
        scenes = json.loads(cleaned)
        if isinstance(scenes, list) and len(scenes) > 0:
            return scenes
    except Exception as e:
        print(f"[!] JSON parsing failed: {e}. Falling back to default script.")
    
    # Fallback scenes
    return [
        {
            "scene_num": 1,
            "narration": f"Welcome to the deep dive into {topic}, where cutting edge technology meets modern innovation.",
            "image_prompt": f"Cinematic 3D render of {topic}, futuristic glowing elements, hyperrealistic 8k octane render, no text"
        },
        {
            "scene_num": 2,
            "narration": "Traditional workflows are rapidly evolving as intelligent automated systems take over repetitive tasks.",
            "image_prompt": "Futuristic high-tech command center, glowing holographic displays, cinematic blue and gold lighting, 8k, no text"
        },
        {
            "scene_num": 3,
            "narration": "Those who adapt today are capturing unprecedented market share and scaling effortlessly worldwide.",
            "image_prompt": "Global digital network connecting continents, golden data streams, photorealistic 8k, no text"
        },
        {
            "scene_num": 4,
            "narration": "The transformation is here. Stay ahead of the curve and master the future today.",
            "image_prompt": "Inspiring sunrise over futuristic smart city skyline, ultra-detailed architectural concept, 8k, no text"
        }
    ]

async def generate_voiceover(text: str, output_path: str):
    communicate = edge_tts.Communicate(text, voice="en-US-ChristopherNeural", rate="+0%", pitch="+0Hz")
    await communicate.save(output_path)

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

def download_pollinations_image(prompt: str, output_path: str) -> bool:
    clean_prompt = f"{prompt}, cinematic lighting, photorealistic, 8k resolution, masterpiece, no text, no logo, no watermark"
    encoded = urllib.parse.quote(clean_prompt)
    seed = random.randint(1000, 999999)
    url = f"https://image.pollinations.ai/prompt/{encoded}?width=1280&height=720&nologo=true&seed={seed}"
    
    for attempt in range(3):
        try:
            r = requests.get(url, timeout=30)
            if r.status_code == 200 and len(r.content) > 5000:
                with open(output_path, "wb") as f:
                    f.write(r.content)
                return True
        except Exception as e:
            time.sleep(2)
            
    # Fallback solid dark cinematic background if network fails
    subprocess.run([
        "ffmpeg", "-y", "-f", "lavfi", "-i", "color=c=0x0f172a:s=1280x720:d=1",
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
    # Split text into bite-sized subtitle lines (4 to 6 words each)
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
            f.write(f"{idx + 1}\n")
            f.write(f"{fmt_time(start)} --> {fmt_time(end)}\n")
            f.write(f"{chunk}\n\n")

def render_scene(img_path: str, audio_path: str, srt_path: str, out_clip: str):
    # Crop watermark at bottom corners by 1.08x scale and center crop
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
    subprocess.run(cmd, check=True)

def send_video_to_discord(video_path: str, topic: str, total_duration: float, scenes_count: int):
    if not DISCORD_WEBHOOK:
        print("[!] No DISCORD_WEBHOOK found to upload video.")
        return
        
    file_size_mb = os.path.getsize(video_path) / (1024 * 1024)
    print(f"[*] Uploading video to Discord ({file_size_mb:.2f} MB)...")
    
    content_msg = (
        f"🎬 **AI Documentary Video Rendered Successfully!**\n"
        f"📌 **Topic:** `{topic}`\n"
        f"⏱️ **Duration:** `{total_duration:.1f} seconds` | 🎞️ **Scenes:** `{scenes_count}`\n"
        f"✨ **Features:** 3D Photorealistic Scenes, Edge-TTS Narration, Dynamic Yellow Subtitles, Zero Watermarks."
    )
    
    if file_size_mb < 24.5:
        with open(video_path, "rb") as f:
            files = {"file": (f"documentary_{int(time.time())}.mp4", f, "video/mp4")}
            data = {"content": content_msg}
            r = requests.post(DISCORD_WEBHOOK, data=data, files=files)
            if r.status_code in [200, 204]:
                print("[+] Video uploaded directly to Discord successfully!")
            else:
                print(f"[!] Discord upload failed: {r.status_code} - {r.text}")
    else:
        # Fallback message if file is too large
        payload = {
            "content": content_msg + f"\n⚠️ File size is {file_size_mb:.1f}MB (Artifact saved in GitHub Actions)."
        }
        requests.post(DISCORD_WEBHOOK, json=payload)

def main():
    topic = get_target_topic()
    print(f"==================================================")
    print(f"[*] Starting Video Maker Engine for Topic: {topic}")
    print(f"==================================================")
    
    scenes = generate_documentary_script(topic)
    print(f"[+] Generated {len(scenes)} scenes from Gemini.")
    
    rendered_clips = []
    total_duration = 0.0
    
    for idx, sc in enumerate(scenes):
        scene_num = idx + 1
        narration = sc.get("narration", "")
        img_prompt = sc.get("image_prompt", topic)
        
        print(f"\n--- Processing Scene {scene_num}/{len(scenes)} ---")
        print(f"Narrator: {narration}")
        
        audio_file = f"temp_audio_{scene_num}.mp3"
        img_file = f"temp_img_{scene_num}.jpg"
        srt_file = f"temp_sub_{scene_num}.srt"
        clip_file = f"temp_clip_{scene_num}.mp4"
        
        # 1. Generate Voiceover
        asyncio.run(generate_voiceover(narration, audio_file))
        duration = get_audio_duration(audio_file)
        total_duration += duration
        print(f"[+] Audio ready: {duration:.2f}s")
        
        # 2. Generate Image
        download_pollinations_image(img_prompt, img_file)
        print(f"[+] Visual generated.")
        
        # 3. Generate Subtitles
        create_srt_file(narration, duration, srt_file)
        
        # 4. Render Scene Video
        render_scene(img_file, audio_file, srt_file, clip_file)
        rendered_clips.append(clip_file)
        print(f"[+] Scene {scene_num} rendered.")

    # 5. Concatenate All Scenes into Final MP4
    print("\n[*] Merging all scenes into final video...")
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
    print(f"[✓] Final Video Ready: {final_output} ({total_duration:.1f}s)")
    
    # 6. Upload directly to Discord
    send_video_to_discord(final_output, topic, total_duration, len(scenes))
    
    # 7. Cleanup temp files
    temp_files = [concat_txt]
    for i in range(1, len(scenes) + 1):
        temp_files.extend([
            f"temp_audio_{i}.mp3",
            f"temp_img_{i}.jpg",
            f"temp_sub_{i}.srt",
            f"temp_clip_{i}.mp4"
        ])
    for tf in temp_files:
        try:
            if os.path.exists(tf):
                os.remove(tf)
        except Exception:
            pass

if __name__ == "__main__":
    main()
