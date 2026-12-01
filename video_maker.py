# -*- coding: utf-8 -*-
import os, json, subprocess, urllib.parse, requests

GEMINI_KEY = os.environ.get("GEMINI_KEY", "")
BOSS_DISCORD = os.environ.get("BOSS_DISCORD", "") or os.environ.get("WEB_DISCORD_WEBHOOK", "")
BOSS_ORDER = os.environ.get("BOSS_ORDER", "AI Agents and Future of Finance")
REPO = os.environ.get("GITHUB_REPOSITORY", "ummehiba290-dev/portfolio")

def generate_script(topic):
    default_scenes = [
        {"narration": "In a world driven by technology, artificial intelligence is changing how money is made.", "prompt": "cinematic futuristic city dark neon finance hologram 8k"},
        {"narration": "Smart autonomous agents now hunt leads, close deals, and run entire companies while you sleep.", "prompt": "cinematic glowing AI robot brain controlling digital screens 8k"},
        {"narration": "Those who build AI systems today will dominate the financial markets of tomorrow.", "prompt": "cinematic businessman looking at glowing financial charts cyberpunk 8k"},
        {"narration": "Start automating your workflow now, and let AI scale your empire to the next level.", "prompt": "cinematic luxury office view over Dubai skyline night 8k"}
    ]
    if not GEMINI_KEY: return default_scenes
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={GEMINI_KEY}"
    prompt = f"""Create a cinematic 4-scene video script about: {topic}
Return strictly JSON list of 4 objects:
[
  {{"narration": "15 second powerful voiceover sentence in English", "prompt": "detailed cinematic 8k image prompt, dark moody lighting, no text"}}
]"""
    try:
        r = requests.post(url, json={"contents": [{"parts": [{"text": prompt}]}]}, timeout=20)
        raw = r.json()["candidates"][0]["content"]["parts"][0]["text"].replace("```json", "").replace("```", "").strip()
        return json.loads(raw)[:4]
    except:
        return default_scenes

def build_video():
    topic = BOSS_ORDER if len(BOSS_ORDER) > 3 else "How AI Agents Build Wealth in Finance"
    scenes = generate_script(topic)
    seg_files = []

    for i, s in enumerate(scenes):
        img_file = f"scene_{i}.jpg"
        aud_file = f"voice_{i}.mp3"
        seg_file = f"seg_{i}.mp4"

        # 1. Download No-Watermark Cinematic AI Visual
        p_enc = urllib.parse.quote(s["prompt"] + ", cinematic animation style, 8k, hyper detailed")
        img_url = f"https://image.pollinations.ai/prompt/{p_enc}?width=1280&height=720&nologo=true&seed={i+42}"
        r = requests.get(img_url, timeout=30)
        with open(img_file, "wb") as f: f.write(r.content)

        # 2. Generate Studio Voiceover (Edge-TTS)
        subprocess.run(["edge-tts", "--voice", "en-US-ChristopherNeural", "--text", s["narration"], "--write-media", aud_file], check=True)

        # 3. Render Scene MP4 with FFmpeg
        subprocess.run([
            "ffmpeg", "-y", "-loop", "1", "-i", img_file, "-i", aud_file,
            "-c:v", "libx264", "-tune", "stillimage", "-c:a", "aac", "-b:a", "192k",
            "-pix_fmt", "yuv420p", "-shortest", seg_file
        ], check=True)
        seg_files.append(seg_file)

    # 4. Combine all scenes into final_video.mp4
    with open("concat.txt", "w") as f:
        for seg in seg_files: f.write(f"file '{seg}'\n")
    subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", "concat.txt", "-c", "copy", "final_video.mp4"], check=True)

    video_link = f"https://github.com/{REPO}/raw/main/final_video.mp4"
    if BOSS_DISCORD.startswith("http"):
        embed = {
            "title": "🎬 SIR, AAPKI NO-WATERMARK VIDEO READY HAI!",
            "color": 3066993,
            "description": f"**Topic:** `{topic}`\n✅ **Status:** Voiceover + Cinematic Scenes + Editing Complete (0% Watermark!)\n\n👉 **[CLICK HERE TO DOWNLOAD MP4 VIDEO]({video_link})**"
        }
        requests.post(BOSS_DISCORD, json={"embeds": [embed]}, timeout=10)

if __name__ == "__main__":
    build_video()
