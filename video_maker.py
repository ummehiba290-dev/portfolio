import os
import re
import sys
import json
import time
import random
import urllib.parse
import subprocess
import requests

# Setup webhooks and API Key
DISCORD_WEBHOOK = (
    os.getenv("VIDEO_DISCORD") or 
    os.getenv("VIDEO_TEAM") or 
    os.getenv("BOSS_DISCORD") or 
    os.getenv("DISCORD_BOSS_WEBHOOK") or ""
)
GEMINI_KEY = os.getenv("GEMINI_KEY") or os.getenv("GEMINI_API_KEY") or ""

def send_discord_log(msg):
    print(f"[LOG] {msg}")
    if DISCORD_WEBHOOK and "http" in DISCORD_WEBHOOK:
        try:
            requests.post(DISCORD_WEBHOOK, json={"content": msg}, timeout=10)
        except Exception:
            pass

def send_discord_file(file_path, caption):
    if not DISCORD_WEBHOOK or "http" not in DISCORD_WEBHOOK:
        return
    try:
        with open(file_path, "rb") as f:
            requests.post(
                DISCORD_WEBHOOK,
                data={"content": caption},
                files={"file": (os.path.basename(file_path), f, "video/mp4")},
                timeout=60
            )
        print("[SUCCESS] Video sent to Discord!")
    except Exception as e:
        print(f"[ERROR] Discord upload error: {e}")

def call_gemini_rest(prompt_text):
    """Direct REST API call to Gemini (Zero Google module required)."""
    if not GEMINI_KEY:
        return None
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={GEMINI_KEY}"
    headers = {"Content-Type": "application/json"}
    payload = {
        "contents": [{"parts": [{"text": prompt_text}]}],
        "generationConfig": {"temperature": 0.7}
    }
    try:
        resp = requests.post(url, headers=headers, json=payload, timeout=25)
        if resp.status_code == 200:
            data = resp.json()
            return data["candidates"][0]["content"]["parts"][0]["text"]
        else:
            print(f"[WARN] Gemini HTTP {resp.status_code}: {resp.text}")
    except Exception as e:
        print(f"[WARN] Gemini request failed: {e}")
    return None

def generate_roman_urdu_script(topic):
    fallback_scenes = [
        {
            "visual_prompt": f"Cinematic establishing wide shot of {topic}, National Geographic style, dramatic lighting, 8k uhd photorealistic",
            "narration": f"Kya aap jante hain ke {topic} ki tareekh kitni ajeeb aur hairan kun hai? Aayye iske peechay chupe raaz ko dekhte hain."
        },
        {
            "visual_prompt": f"Close up dramatic architectural details of {topic}, ancient engineering, cinematic volumetric light, 8k photography",
            "narration": f"Iske har hissay mein aisi bemisaal kaarigari chupee hai jo aaj ke daur ke engineers ko bhi hairan kar deti hai."
        },
        {
            "visual_prompt": f"Atmospheric night view of {topic} under starry sky and milky way, cinematic fog, epic mood, 8k",
            "narration": f"Sadiyon purana ye ajeeba aaj bhi apni poori shaan-o-shaukat ke sath zameen par qayam hai."
        },
        {
            "visual_prompt": f"Breathtaking drone aerial shot of {topic} during golden hour sunset, award winning documentary photography",
            "narration": f"Yehi wajah hai ke {topic} ko dunya bhar ke log ek lajwaab shahkaar maante hain."
        }
    ]

    prompt = (
        f"You are a top documentary director creating a viral short video about: '{topic}'.\n"
        "Create exactly 4 sequential scenes.\n"
        "CRITICAL INSTRUCTIONS:\n"
        "1. 'visual_prompt' MUST be in English describing visual aesthetics (lighting, angle, 8k realism, documentary style).\n"
        "2. 'narration' MUST be in engaging ROMAN URDU (Urdu written in English alphabets like 'Taj Mahal dunya ke ajeebon mein se aik hai').\n"
        "Return ONLY a valid JSON array of 4 objects with keys: visual_prompt, narration."
    )

    raw_text = call_gemini_rest(prompt)
    if raw_text:
        try:
            text = raw_text.strip()
            if text.startswith("```"):
                text = re.sub(r"^```[a-zA-Z]*\n", "", text)
                text = re.sub(r"```$", "", text).strip()
            data = json.loads(text)
            if isinstance(data, list) and len(data) >= 4:
                print("[SUCCESS] Gemini generated 4 Roman Urdu scenes successfully.")
                return data[:4]
        except Exception as e:
            print(f"[WARN] JSON parsing failed ({e}), using default scenes.")

    return fallback_scenes

def download_image(prompt, filename, index):
    seed = random.randint(100000, 999999) + (index * 777)
    clean_prompt = prompt + ", masterpiece, 8k uhd, cinematic lighting, national geographic, photorealistic, sharp focus"
    encoded = urllib.parse.quote(clean_prompt)
    url = f"https://image.pollinations.ai/prompt/{encoded}?width=1280&height=720&model=flux&nologo=true&seed={seed}"
    
    print(f"[*] Downloading Scene {index+1} Image...")
    for _ in range(3):
        try:
            r = requests.get(url, timeout=30)
            if r.status_code == 200 and len(r.content) > 10000:
                with open(filename, "wb") as f:
                    f.write(r.content)
                return True
        except Exception:
            time.sleep(2)

    # Fallback dark background
    subprocess.run([
        "ffmpeg", "-y", "-f", "lavfi",
        "-i", "color=c=0x0f172a:s=1280x720:d=1",
        "-vframes", "1", filename
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return True

def generate_voiceover(text, audio_filename, txt_filename):
    """Saves text to a temp file and generates audio safely via edge-tts."""
    with open(txt_filename, "w", encoding="utf-8") as f:
        f.write(text)
        
    cmd = [
        "edge-tts",
        "--voice", "ur-PK-AsadNeural",
        "-f", txt_filename,
        "--write-media", audio_filename
    ]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    
    if not os.path.exists(audio_filename) or os.path.getsize(audio_filename) == 0:
        cmd_fallback = [
            "edge-tts",
            "--voice", "hi-IN-MadhurNeural",
            "-f", txt_filename,
            "--write-media", audio_filename
        ]
        subprocess.run(cmd_fallback, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

def get_audio_duration(filename):
    cmd = [
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", filename
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    try:
        dur = float(res.stdout.strip())
        return max(dur, 2.5)
    except Exception:
        return 4.0

def create_scene_video(img_path, audio_path, output_path, duration, scene_idx):
    """Creates smooth motion for the entire duration so no black frames exist."""
    fps = 25
    zoom_motion = "min(zoom+0.0012,1.25)" if scene_idx % 2 == 0 else "max(1.0,zoom-0.0012)"
    
    vf = (
        f"scale=1280:720:force_original_aspect_ratio=increase,crop=1280:720,"
        f"zoompan=z='{zoom_motion}':d=1:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1280x720:fps={fps},"
        f"format=yuv420p"
    )

    cmd = [
        "ffmpeg", "-y",
        "-loop", "1", "-t", str(duration), "-i", img_path,
        "-i", audio_path,
        "-vf", vf,
        "-c:v", "libx264", "-preset", "ultrafast",
        "-c:a", "aac", "-b:a", "192k",
        "-t", str(duration),
        output_path
    ]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

def generate_srt(scenes, durations, srt_file):
    current_time = 0.0
    with open(srt_file, "w", encoding="utf-8") as f:
        for idx, (scene, dur) in enumerate(zip(scenes, durations)):
            start_s = current_time
            end_s = current_time + dur
            
            def format_time(t):
                hrs = int(t // 3600)
                mins = int((t % 3600) // 60)
                secs = int(t % 60)
                millis = int((t - int(t)) * 1000)
                return f"{hrs:02d}:{mins:02d}:{secs:02d},{millis:03d}"

            f.write(f"{idx + 1}\n")
            f.write(f"{format_time(start_s)} --> {format_time(end_s)}\n")
            f.write(f"{scene['narration']}\n\n")
            current_time = end_s

def burn_subtitles_and_export(input_video, srt_path, final_output):
    sub_filter = (
        f"subtitles={srt_path}:force_style='FontName=Arial,FontSize=22,"
        f"PrimaryColour=&H0000FFFF,OutlineColour=&H00000000,BorderStyle=1,Outline=2,Shadow=1,MarginV=35,Alignment=2'"
    )
    cmd = [
        "ffmpeg", "-y",
        "-i", input_video,
        "-vf", sub_filter,
        "-c:v", "libx264", "-preset", "fast",
        "-c:a", "copy",
        final_output
    ]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

def main():
    topic = sys.argv[1] if len(sys.argv) > 1 else "Ancient Wonders of the World"
    print(f"=== [START] Video Production: {topic} ===")
    send_discord_log(f"🎬 **Video Engine Started:** `{topic}`\n🗣️ **Language:** Roman Urdu (Voice + Yellow Subtitles)")

    scenes = generate_roman_urdu_script(topic)
    os.makedirs("temp_video", exist_ok=True)
    
    scene_videos = []
    durations = []

    for i, scene in enumerate(scenes):
        img_file = f"temp_video/scene_{i}.jpg"
        txt_file = f"temp_video/scene_{i}.txt"
        audio_file = f"temp_video/scene_{i}.mp3"
        video_file = f"temp_video/scene_{i}.mp4"

        # 1. Download Photo
        download_image(scene["visual_prompt"], img_file, i)

        # 2. Voiceover in Roman Urdu (ur-PK-AsadNeural)
        generate_voiceover(scene["narration"], audio_file, txt_file)

        # 3. Exact Duration
        dur = get_audio_duration(audio_file)
        durations.append(dur)

        # 4. Render Ken Burns Scene
        print(f"[*] Rendering Scene {i+1} ({dur:.1f}s)...")
        create_scene_video(img_file, audio_file, video_file, dur, i)
        scene_videos.append(video_file)

    # 5. Join all scenes
    concat_list = "temp_video/concat.txt"
    with open(concat_list, "w") as f:
        for v in scene_videos:
            f.write(f"file '{os.path.abspath(v)}'\n")

    raw_combined = "temp_video/raw_combined.mp4"
    subprocess.run([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0",
        "-i", concat_list, "-c", "copy", raw_combined
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    # 6. Burn Roman Urdu Subtitles
    srt_file = "temp_video/captions.srt"
    generate_srt(scenes, durations, srt_file)

    final_video = "final_documentary.mp4"
    print("[*] Burning Roman Urdu Subtitles onto video...")
    burn_subtitles_and_export(raw_combined, srt_file, final_video)

    # 7. Upload to Discord
    if os.path.exists(final_video) and os.path.getsize(final_video) > 50000:
        caption = f"🎥 **Documentary Ready:** `{topic}`\n✨ **Voice & Subs:** Roman Urdu\n🎞️ **Style:** National Geographic Motion"
        send_discord_file(final_video, caption)
        print("=== [DONE] Video posted to Discord successfully! ===")
    else:
        print("[!] Video creation failed or file was empty.")

if __name__ == "__main__":
    main()
