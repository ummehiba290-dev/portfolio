import os
import re
import sys
import json
import time
import random
import urllib.parse
import subprocess
import requests
import google.generativeai as genai

# Configuration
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
        print(f"[ERROR] Failed to upload video to Discord: {e}")

def generate_roman_urdu_script(topic):
    """Generates 4 distinct scenes with English image prompts and Roman Urdu narration."""
    fallback_scenes = [
        {
            "visual_prompt": f"Cinematic wide establishing shot of {topic}, National Geographic documentary style, ultra realistic 8k, dramatic golden hour lighting, hyper detailed",
            "narration": f"Kya aap jante hain ke {topic} ki tareekh kitni purani aur hairat-angez hai? Aayye iske peechay chupe raaz ko dekhte hain."
        },
        {
            "visual_prompt": f"Extreme close up macro shot showing ancient intricate architectural details of {topic}, dramatic shadows, award winning photography, 8k",
            "narration": f"Iske har hissay mein aisi bemisaal kaarigari chupee hai jo aaj ke daur ke engineers ko bhi hairan kar deti hai."
        },
        {
            "visual_prompt": f"Dramatic low angle majestic view of {topic} under night starry sky and milky way, cinematic fog, epic historical atmosphere, 8k octane render",
            "narration": f"Sadiyon purana ye ajeeba aaj bhi apni poori shaan-o-shaukat ke sath zameen par qayam hai."
        },
        {
            "visual_prompt": f"Breathtaking birds eye drone view of {topic} with sunset clouds, cinematic lens flare, masterclass documentary photography",
            "narration": f"Yehi wajah hai ke {topic} ko dunya bhar ke log ek lajwaab shahkaar maante hain."
        }
    ]

    if not GEMINI_KEY:
        print("[WARN] No Gemini Key found, using fallback Roman Urdu script.")
        return fallback_scenes

    try:
        genai.configure(api_key=GEMINI_KEY)
        model = genai.GenerativeModel("gemini-2.5-flash")
        
        prompt = (
            f"You are a top documentary director for National Geographic creating a viral short video about: '{topic}'.\n"
            "Create exactly 4 sequential scenes.\n"
            "CRITICAL INSTRUCTIONS:\n"
            "1. 'visual_prompt' MUST be in rich English detailing visual aesthetics (lighting, angle, 8k realism, documentary style).\n"
            "2. 'narration' MUST be in clear, engaging, dramatic ROMAN URDU (Urdu written in English alphabets like 'Taj Mahal dunya ke ajeebon mein se aik hai').\n"
            "Return ONLY a valid JSON array of 4 objects with keys: visual_prompt, narration."
        )

        response = model.generate_content(prompt)
        text = response.text.strip()
        
        # Clean markdown codeblocks
        if text.startswith("```"):
            text = re.sub(r"^```[a-zA-Z]*\n", "", text)
            text = re.sub(r"```$", "", text).strip()
            
        data = json.loads(text)
        if isinstance(data, list) and len(data) >= 4:
            print("[SUCCESS] Gemini generated 4 Roman Urdu scenes successfully.")
            return data[:4]
    except Exception as e:
        print(f"[WARN] Gemini error ({e}), using safe fallback scenes.")

    return fallback_scenes

def download_image(prompt, filename, index):
    """Downloads high-res image from Pollinations without watermarks."""
    seed = random.randint(100000, 999999) + (index * 777)
    clean_prompt = prompt + ", masterpiece, 8k uhd, cinematic lighting, national geographic, photorealistic, sharp focus"
    encoded = urllib.parse.quote(clean_prompt)
    url = f"https://image.pollinations.ai/prompt/{encoded}?width=1280&height=720&model=flux&nologo=true&seed={seed}"
    
    print(f"[*] Downloading Image {index+1} from Pollinations...")
    for attempt in range(3):
        try:
            r = requests.get(url, timeout=30)
            if r.status_code == 200 and len(r.content) > 10000:
                with open(filename, "wb") as f:
                    f.write(r.content)
                print(f"[+] Scene {index+1} image saved ({len(r.content)} bytes)")
                return True
        except Exception as e:
            print(f"[!] Retry {attempt+1} failed: {e}")
            time.sleep(2)

    # Fallback to canvas generation if network fails
    subprocess.run([
        "ffmpeg", "-y", "-f", "lavfi",
        "-i", f"color=c=0x111827:s=1280x720:d=1",
        "-vframes", "1", filename
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return True

def generate_voiceover(text, filename):
    """Generates clear Urdu/Roman Urdu voiceover using Edge-TTS AsadNeural."""
    # ur-PK-AsadNeural handles Roman Urdu & Urdu phonetics accurately
    cmd = f'edge-tts --voice ur-PK-AsadNeural --text "{text}" --write-media {filename}'
    res = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    if res.returncode != 0 or not os.path.exists(filename):
        # Fallback voice
        cmd_fallback = f'edge-tts --voice hi-IN-MadhurNeural --text "{text}" --write-media {filename}'
        subprocess.run(cmd_fallback, shell=True, capture_output=True)

def get_audio_duration(filename):
    """Returns exact audio duration in seconds."""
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
    """Creates animated scene with smooth motion for the FULL audio duration."""
    fps = 25
    total_frames = int((duration + 0.5) * fps)
    
    # Alternating Zoom-In and Zoom-Out per scene to create documentary flow
    if scene_idx % 2 == 0:
        zoom_expr = f"zoompan=z='min(zoom+0.0012,1.25)':d={total_frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1280x720:fps={fps}"
    else:
        zoom_expr = f"zoompan=z='if(lte(zoom,1.0),1.25,max(1.001,zoom-0.0012))':d={total_frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1280x720:fps={fps}"

    # Filter chain: Scale -> Zoompan -> Format -> Pad/Sync
    vf = f"scale=1280:720:force_original_aspect_ratio=increase,crop=1280:720,{zoom_expr},format=yuv420p"

    cmd = [
        "ffmpeg", "-y",
        "-loop", "1", "-i", img_path,
        "-i", audio_path,
        "-vf", vf,
        "-c:v", "libx264", "-preset", "ultrafast", "-tune", "stillimage",
        "-c:a", "aac", "-b:a", "192k",
        "-t", str(duration),
        output_path
    ]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

def generate_srt(scenes, durations, srt_file):
    """Generates Roman Urdu synchronized subtitle file."""
    current_time = 0.0
    with open(srt_file, "w", encoding="utf-8") as f:
        for idx, (scene, dur) in enumerate(zip(scenes, durations)):
            start_s = current_time
            end_s = current_time + dur
            
            def format_time(t):
                hrs = int(t // 3600)
                mins = int((t % 3600) // 60)
                secs 
