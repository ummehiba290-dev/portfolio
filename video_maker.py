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
BOSS_ORDER = os.getenv("BOSS_ORDER", "Taj Mahal mysterious facts and secrets")

def send_discord_msg(title, desc, color=3066993):
    if not VIDEO_DISCORD:
        return
    embed = {
        "title": title,
        "description": desc,
        "color": color,
        "footer": {"text": "UMMEHIBA TECH • AI Video Studio"}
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
                    "content": f"🎉 **Sir, aapki 3D Cinematic Documentary Video Ready hai!**\n📌 **Topic:** `{topic}`\n\nNeeche direct play ya download karke YouTube/Reels par upload karein:"
                }
                files = {
                    "file": (file_path, f, "video/mp4")
                }
                requests.post(VIDEO_DISCORD, data=payload, files=files, timeout=90)
                print("Direct video uploaded to Discord!")
        else:
            send_discord_msg(
                "🎉 Video Generation Complete!",
                f"Video ready hai (Size: {file_size_mb:.1f}MB). GitHub Actions ke Artifacts se download karein."
            )
    except Exception as e:
        print(f"Error uploading video to Discord: {e}")

def generate_video_plan(topic):
    prompt = f"""
    You are a viral YouTube documentary video director. Create a 4-scene thrilling documentary script about: "{topic}".
    
    Respond in STRICT JSON format (no markdown, no extra explanation):
    {{
      "scenes": [
        {{
          "scene_num": 1,
          "image_prompt": "Ultra realistic 3d cinematic scene, dark moody lighting, 8k masterpiece",
          "voiceover": "Thrilling 1-2 sentence narration hooking the viewer immediately."
        }},
        {{
          "scene_num": 2,
          "image_prompt": "Cinematic visual details, high definition, mysterious atmosphere",
          "voiceover": "Revealing the secret fact or fascinating detail."
        }},
        {{
          "scene_num": 3,
          "image_prompt": "Dramatic wide shot, photorealistic volumetric lighting",
          "voiceover": "The climax or shocking insight."
        }},
        {{
          "scene_num": 4,
          "image_prompt": "Epic grand final scene, hyper-detailed cinematic render",
          "voiceover": "Strong conclusion asking viewers to follow for more."
        }}
      ]
    }}
    """
    if GEMINI_KEY:
        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={GEMINI_KEY}"
            resp = requests.post(url, json={"contents": [{"parts": [{"text": prompt}]}]}, timeout=15)
            if resp.status_code == 200:
                raw = resp.json()['candidates'][0]['content']['parts'][0]['text']
                clean = re.sub(r'```json\s*|\s*```', '', raw).strip()
                return json.loads(clean)
        except Exception as e:
            print(f"Gemini error: {e}")

    # Fallback
    return {
        "scenes": [
            {"scene_num": 1, "image_prompt": f"Cinematic 3D dark mysterious {topic}, ultra detailed 8k", "voiceover": f"What if everything you knew about {topic} was only half the truth?"},
            {"scene_num": 2, "image_prompt": f"Photorealistic interior details of {topic}, dramatic lighting", "voiceover": "Deep beneath the surface lies a mystery that historians still debate today."},
            {"scene_num": 3, "image_prompt": f"Volumetric lighting aerial view of {topic}, majestic render", "voiceover": "Architectural marvels and hidden chambers that defy modern explanation."},
            {"scene_num": 4, "image_prompt": f"Epic sunrise over {topic}, cinematic 8k wallpaper quality", "voiceover": "Subscribe and follow for more untold secrets of the world."}
        ]
    }

def download_images(scenes):
    image_files = []
    for i, sc in enumerate(scenes):
        fn = f"scene_{i}.jpg"
        prompt = sc.get("image_prompt", "cinematic landscape")
        seed = random.randint(1000, 999999)
        url = f"https://image.pollinations.ai/prompt/{urllib.parse.quote(prompt)}?width=1280&height=720&nologo=true&seed={seed}"
        print(f"Downloading Image {i+1}...")
        try:
            r = requests.get(url, timeout=30)
            if r.status_code == 200:
                with open(fn, "wb") as f:
                    f.write(r.content)
                image_files.append(fn)
        except Exception as e:
            print(f"Image {i} download error: {e}")
    return image_files

async def create_voiceover(full_text, audio_output="voiceover.mp3"):
    try:
        import edge_tts
        voice = "en-US-ChristopherNeural" # Deep documentary narrator voice
        comm = edge_tts.Communicate(full_text, voice, rate="+2%")
        await comm.save(audio_output)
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
        return 20.0

def render_final_video(image_files, audio_file, output_file="final_video.mp4"):
    total_duration = get_audio_duration(audio_file)
    per_scene_dur = max(4.0, total_duration / max(1, len(image_files)))
    
    # 1. Convert each image to a smooth cinematic zooming clip
    clip_files = []
    for i, img in enumerate(image_files):
        clip_name = f"clip_{i}.mp4"
        # Cinematic Ken-Burns Pan & Zoom
        cmd = [
            "ffmpeg", "-y",
            "-loop", "1",
            "-i", img,
            "-vf", f"scale=1920:1080,zoompan=z='min(zoom+0.0015,1.15)':d={int(per_scene_dur*30)}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1280x720:fps=30",
            "-t", str(per_scene_dur),
            "-c:v", "libx264",
            "-preset", "veryfast",
            "-pix_fmt", "yuv420p",
            clip_name
        ]
        subprocess.run(cmd, capture_output=True)
        if os.path.exists(clip_name):
            clip_files.append(clip_name)

    if not clip_files:
        return False

    # 2. Concat all clips together
    concat_txt = "concat_list.txt"
    with open(concat_txt, "w") as f:
        for c in clip_files:
            f.write(f"file '{c}'\n")

    # 3. Merge video with audio voiceover + dynamic master polish
    final_cmd = [
        "ffmpeg", "-y",
        "-f", "concat",
        "-safe", "0",
        "-i", concat_txt,
        "-i", audio_file,
        "-c:v", "libx264",
        "-preset", "veryfast",
        "-c:a", "aac",
        "-b:a", "192k",
        "-shortest",
        output_file
    ]
    res = subprocess.run(final_cmd, capture_output=True, text=True)
    return res.returncode == 0 and os.path.exists(output_file)

def main():
    topic = BOSS_ORDER if BOSS_ORDER else "Mysteries of the World"
    print(f"🎬 Starting AI Video Production for topic: {topic}")
    
    send_discord_msg(
        "🎥 Video Studio: Production Shuru!",
        f"**Topic:** `{topic}`\n• 4-Scene AI Script generate ho raha hai...\n• Photorealistic 3D visuals download ho rahe hain...\n• Neural voiceover render ho raha hai...",
        color=3447003
    )

    # 1. Script Generation
    plan = generate_video_plan(topic)
    scenes = plan.get("scenes", [])
    print(f"Generated {len(scenes)} scenes.")

    # 2. Download Images
    images = download_images(scenes)

    # 3. Create Voiceover
    full_voice_text = " ".join([sc.get("voiceover", "") for sc in scenes])
    asyncio.run(create_voiceover(full_voice_text, "voiceover.mp3"))

    # 4. Render Video
    output_mp4 = "final_video.mp4"
    success = render_final_video(images, "voiceover.mp3", output_mp4)

    if success:
        print("Rendering complete! Uploading to Discord...")
        upload_video_to_discord(output_mp4, topic)
    else:
        send_discord_msg("❌ Rendering Failed", "Video compile karne me issue aya, log check karein.", color=15158332)

if __name__ == "__main__":
    main()
