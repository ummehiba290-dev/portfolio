import os
import re
import json
import base64
import subprocess
import urllib.parse
import requests

GEMINI_KEY = os.getenv("GEMINI_KEY")
VIDEO_DISCORD = os.getenv("VIDEO_DISCORD")

def send_discord(title, desc, color=3066993):
    if not VIDEO_DISCORD:
        return
    embed = {"title": title, "description": desc, "color": color, "footer": {"text": "Viral AI Video Editor"}}
    try:
        requests.post(VIDEO_DISCORD, json={"embeds": [embed]}, timeout=10)
    except:
        pass

def format_ass_time(seconds):
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = seconds % 60
    return f"{h:d}:{m:02d}:{s:05.2f}"

def extract_audio(video_file, audio_file):
    cmd = ["ffmpeg", "-y", "-i", video_file, "-vn", "-ac", "1", "-ar", "16000", "-b:a", "48k", audio_file]
    subprocess.run(cmd, capture_output=True)

def analyze_speech_with_gemini(audio_file):
    """Sends audio to Gemini 1.5 Flash to get timestamps for captions and visual popups"""
    if not GEMINI_KEY or not os.path.exists(audio_file):
        return None
    try:
        with open(audio_file, "rb") as f:
            audio_b64 = base64.b64encode(f.read()).decode("utf-8")

        prompt = """
        Listen to this spoken audio carefully (Urdu/Hindi/English). 
        I need to edit this into a viral YouTube Short / Instagram Reel.
        
        Provide a STRICT JSON response (no markdown, no extra text):
        {
          "captions": [
            {"start": 0.0, "end": 1.5, "text": "SHORT PUNCHY TEXT (2-4 words)"}
          ],
          "popups": [
            {"time": 2.5, "keyword": "ai glowing futuristic brain 3d icon graphic"}
          ]
        }
        Rules:
        - Keep each caption text short (2 to 4 words max) in Roman Urdu or English so it looks like modern Hormozi-style trending subtitles.
        - For 'popups', suggest 2-3 visual 3D sticker/graphic moments based on the main keywords spoken.
        """

        url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent"
        payload = {
            "contents": [{
                "parts": [
                    {"inline_data": {"mime_type": "audio/mp3", "data": audio_b64}},
                    {"text": prompt}
                ]
            }]
        }

        resp = requests.post(url, headers={"Content-Type": "application/json", "x-goog-api-key": GEMINI_KEY}, json=payload, timeout=40)
        if resp.status_code == 200:
            raw = resp.json()['candidates'][0]['content']['parts'][0]['text']
            clean = re.sub(r'```json\s*|\s*```', '', raw).strip()
            return json.loads(clean)
    except Exception as e:
        print(f"Gemini speech analysis error: {e}")
    return None

def create_ass_subtitle_file(captions, ass_file="captions.ass"):
    header = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: ViralYellow,DejaVu Sans,68,&H0000FFFF,&H000000FF,&H00000000,&H80000000,-1,0,0,0,100,100,2,0,1,5,1,2,50,50,420,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    events = []
    for c in captions:
        st = format_ass_time(float(c.get("start", 0)))
        et = format_ass_time(float(c.get("end", 1)))
        txt = str(c.get("text", "")).strip().upper().replace("\n", " ")
        if txt:
            events.append(f"Dialogue: 0,{st},{et},ViralYellow,,0,0,0,,{txt}")

    with open(ass_file, "w", encoding="utf-8") as f:
        f.write(header + "\n".join(events))

def download_popup_images(popups):
    downloaded = []
    for i, p in enumerate(popups[:2]):
        kw = p.get("keyword", "technology")
        url = f"https://image.pollinations.ai/prompt/{urllib.parse.quote(kw)}?width=450&height=450&nologo=true"
        try:
            r = requests.get(url, timeout=25)
            if r.status_code == 200 and len(r.content) > 10000:
                fn = f"popup_{i}.png"
                with open(fn, "wb") as f:
                    f.write(r.content)
                downloaded.append({"file": fn, "time": float(p.get("time", 2))})
        except:
            pass
    return downloaded

def main():
    print("🚀 Starting Smart Pro Video Editor...")
    raw_video = os.getenv("RAW_VIDEO_PATH", "raw_video.mp4")
    output_video = "final_edited.mp4"

    if not os.path.exists(raw_video):
        send_discord("⚠️ Raw Video Missing", "Provide RAW_VIDEO_PATH or raw_video.mp4 in the runtime working directory.")
        return

    send_discord("🎬 Smart Editing Shuru!", "Aapki video sun kar auto-captions, context images aur voice polish tayyar ki ja rahi hai...")

    # 1. Audio Extraction
    audio_file = "temp_audio.mp3"
    extract_audio(raw_video, audio_file)

    # 2. Gemini Multimodal Analysis (Voice to Captions + Popups)
    analysis = analyze_speech_with_gemini(audio_file)
    has_captions = False

    if analysis and "captions" in analysis and analysis["captions"]:
        print(f"Generated {len(analysis['captions'])} auto-captions from speech!")
        create_ass_subtitle_file(analysis["captions"])
        has_captions = True

    # 3. Download Context Images
    popups = []
    if analysis and "popups" in analysis:
        popups = download_popup_images(analysis["popups"])

    # 4. Build FFmpeg Filter Pipeline (Pure 9:16 Fullscreen Vertical)
    filter_chains = [
        # Fullscreen crop & scale to 1080x1920 (no black borders)
        "[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,eq=contrast=1.05:saturation=1.12[vbase]"
    ]
    last_v = "[vbase]"

    # Overlay Popups
    inputs = ["-i", raw_video]
    for idx, pop in enumerate(popups):
        inputs.extend(["-loop", "1", "-i", pop["file"]])
        t_start = pop["time"]
        t_end = t_start + 2.5
        input_idx = idx + 1
        filter_chains.append(f"[{input_idx}:v]scale=360:360[pop{idx}]")
        filter_chains.append(f"{last_v}[pop{idx}]overlay=W-w-50:200:enable='between(t,{t_start},{t_end})'[vpop{idx}]")
        last_v = f"[vpop{idx}]"

    # Burn Subtitles
    if has_captions:
        filter_chains.append(f"{last_v}ass=captions.ass[vfinal]")
    else:
        filter_chains.append(f"{last_v}null[vfinal]")

    # Audio Polish (Clean Fan Noise + Loudnorm Vocal Boost)
    audio_filter = "[0:a]highpass=f=75,afftdn=nf=-20,acompressor=threshold=-16dB:ratio=3:attack=10:release=120,loudnorm=I=-16:TP=-1.5:LRA=10[afinal]"

    full_filter = ";".join(filter_chains) + ";" + audio_filter

    cmd = [
        "ffmpeg", "-y"
    ] + inputs + [
        "-filter_complex", full_filter,
        "-map", "[vfinal]",
        "-map", "[afinal]",
        "-c:v", "libx264",
        "-preset", "veryfast",
        "-crf", "22",
        "-c:a", "aac",
        "-b:a", "192k",
        "-shortest",
        output_video
    ]

    print("Rendering video...")
    res = subprocess.run(cmd, capture_output=True, text=True)

    if res.returncode == 0 and os.path.exists(output_video):
        print("Success!")
        size_mb = os.path.getsize(output_video) / (1024 * 1024)
        if size_mb < 25 and VIDEO_DISCORD:
            with open(output_video, "rb") as f:
                requests.post(
                    VIDEO_DISCORD,
                    data={"content": "🎉 **Sir, aapki Viral Reel ready hai!** (Auto-Captions + 3D Popups + Audio Boost. No Watermark)"},
                    files={"file": (output_video, f, "video/mp4")},
                    timeout=90
                )
        else:
            send_discord("🎉 Viral Video Ready!", f"Video render ho chuki hai ({size_mb:.1f}MB). GitHub Actions ke Artifacts se download karein.")
    else:
        print("FFmpeg Error:", res.stderr[-500:])
        send_discord("❌ Editing Error", f"```{res.stderr[-300:]}```", color=15158332)

if __name__ == "__main__":
    main()
