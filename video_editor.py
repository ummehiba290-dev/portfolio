import os
import subprocess
import requests
import urllib.parse
import random

VIDEO_DISCORD = os.getenv("VIDEO_DISCORD")
BOSS_ORDER = os.getenv("BOSS_ORDER", "")

def send_discord_msg(title, desc, color=3066993):
    if not VIDEO_DISCORD:
        return
    embed = {
        "title": title,
        "description": desc,
        "color": color,
        "footer": {"text": "UMMEHIBA TECH • Pro Video Editor"}
    }
    try:
        requests.post(VIDEO_DISCORD, json={"embeds": [embed]}, timeout=10)
    except Exception as e:
        print(f"Discord error: {e}")

def escape_drawtext(s):
    # FFmpeg drawtext ke liye safe text
    s = s.replace("\\", "").replace("'", "").replace('"', "").replace(":", "\\:").replace("%", "\\%").replace("[", "").replace("]", "").replace(";", "")
    return s.strip()[:60]

def get_title():
    boss = BOSS_ORDER.strip()
    lower = boss.lower()
    if "|" in boss:
        t = boss.split("|")[0].strip()
        if len(t) > 2:
            return t
    # Agar boss ne sirf title likha ho (bina edit/reels words ke)
    if boss and len(boss) > 3 and not any(x in lower for x in ["edit", "reel", "youtube", "video", "banao", "karo", "format", "short"]):
        return boss[:60]
    return "UMMEHIBA TECH • AI Automation"

def get_font():
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    ]
    for f in candidates:
        if os.path.exists(f):
            return f
    return None

def download_broll(title):
    try:
        prompts = [
            f"{title} cinematic professional background, ultra detailed",
            f"{title} futuristic technology concept, high quality"
        ]
        ok = 0
        for i, p in enumerate(prompts, 1):
            url = f"https://image.pollinations.ai/prompt/{urllib.parse.quote(p)}?width=800&height=450&nologo=true&seed={random.randint(1,999999)}"
            print(f"Downloading B-roll {i}...")
            r = requests.get(url, timeout=40)
            if r.status_code == 200 and len(r.content) > 15000:
                with open(f"broll{i}.jpg", "wb") as f:
                    f.write(r.content)
                ok += 1
        return ok == 2
    except Exception as e:
        print(f"Broll fail: {e}")
        return False

def upload_video_to_discord(file_path):
    if not VIDEO_DISCORD or not os.path.exists(file_path):
        return
    try:
        size_mb = os.path.getsize(file_path) / (1024*1024)
        print(f"Final size: {size_mb:.2f} MB")
        if size_mb < 25:
            with open(file_path, "rb") as f:
                payload = {"content": "🎉 **Sir, Pro YouTube Edit Ready hai! Neeche direct play/download karein:**"}
                files = {"file": (file_path, f, "video/mp4")}
                requests.post(VIDEO_DISCORD, data=payload, files=files, timeout=90)
        else:
            send_discord_msg("🎉 Pro Edit Complete (Large File)!", f"Video size `{size_mb:.1f}MB` hai (Discord limit 25MB).\n\n📥 **Download kaise karein:**\n1. GitHub repo > **Actions** tab kholein\n2. Latest run par click karein\n3. Neeche **Artifacts > final-edited-video** se download karein\n\nVideo 100% YouTube-ready 1080p hai!")
    except Exception as e:
        print(f"Upload error: {e}")

def main():
    print("🎬 Running PRO YouTube Editor...")
    raw_video = "raw_video.mp4"
    output_video = "final_edited.mp4"
    if not os.path.exists(raw_video):
        send_discord_msg("⚠️ Raw Video Not Found", "Pehle repo me `raw_video.mp4` upload karein!", color=15158332)
        return

    boss_lower = BOSS_ORDER.lower()
    is_reels = any(x in boss_lower for x in ["reel", "short", "9:16", "tiktok", "insta"])
    mode_txt = "9:16 Reels/Shorts" if is_reels else "16:9 YouTube 1080p HD"

    title_raw = get_title()
    title_safe = escape_drawtext(title_raw)
    font_path = get_font()
    print(f"Title: {title_raw} | Mode: {mode_txt} | Font: {font_path}")

    send_discord_msg("✂️ Pro Editor: Kaam Shuru!", f"**Title:** `{title_raw}`\n**Mode:** `{mode_txt}`\n\n• Noise removal + voice fix\n• Title + watermark\n• Auto B-roll images\n• Color enhance + 1080p...", color=3447003)

    has_broll = False
    if not is_reels:
        has_broll = download_broll(title_raw)

    # VIDEO FILTER
    if is_reels:
        # Vertical Reels Base
        base_parts = [
            "[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=20:5[bg]",
            "[0:v]scale=1080:1350:force_original_aspect_ratio=decrease,eq=contrast=1.06:saturation=1.18,unsharp=5:5:0.6:5:5:0.0[fg]",
            "[bg][fg]overlay=(W-w)/2:(H-h)/2[base]"
        ]
        last_label = "[base]"
        if font_path and title_safe:
            video_filter = ";".join(base_parts) + f";{last_label}drawtext=fontfile={font_path}:text='{title_safe}':fontcolor=white:fontsize=48:box=1:boxcolor=black@0.65:boxborderw=18:x=(w-text_w)/2:y=h-300:enable='between(t,0,7)'[vtitle];[vtitle]drawtext=fontfile={font_path}:text='UMMEHIBA TECH':fontcolor=white@0.85:fontsize=24:box=1:boxcolor=black@0.5:boxborderw=10:x=w-tw-25:y=40[v]"
        else:
            video_filter = ";".join(base_parts) + f";{last_label}null[v]"
        inputs = ["-i", raw_video]
    else:
        # YouTube Horizontal 1080p Base
        base = "[0:v]scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1,eq=contrast=1.06:saturation=1.18:brightness=0.02,unsharp=5:5:0.6:5:5:0.0[base]"
        if has_broll:
            parts = [
                base,
                "[1:v]scale=520:-1:force_original_aspect_ratio=decrease,format=yuv420p[b1]",
                "[2:v]scale=520:-1:force_original_aspect_ratio=decrease,format=yuv420p[b2]",
                "[base][b1]overlay=W-w-40:120:enable='between(t,4,12)'[tmp1]",
                "[tmp1][b2]overlay=W-w-40:120:enable='between(t,14,22)'[vtmp]"
            ]
            last_label = "[vtmp]"
            if font_path and title_safe:
                video_filter = ";".join(parts) + f";{last_label}drawtext=fontfile={font_path}:text='{title_safe}':fontcolor=white:fontsize=54:box=1:boxcolor=black@0.65:boxborderw=20:x=(w-text_w)/2:y=h-170:enable='between(t,0,8)'[vtitle];[vtitle]drawtext=fontfile={font_path}:text='UMMEHIBA TECH':fontcolor=white@0.85:fontsize=26:box=1:boxcolor=black@0.5:boxborderw=12:x=w-tw-30:y=30[v]"
            else:
                video_filter = ";".join(parts) + f";{last_label}null[v]"
            inputs = ["-i", raw_video, "-loop", "1", "-i", "broll1.jpg", "-loop", "1", "-i", "broll2.jpg"]
        else:
            if font_path and title_safe:
                video_filter = base + f";[base]drawtext=fontfile={font_path}:text='{title_safe}':fontcolor=white:fontsize=54:box=1:boxcolor=black@0.65:boxborderw=20:x=(w-text_w)/2:y=h-170:enable='between(t,0,8)'[vtitle];[vtitle]drawtext=fontfile={font_path}:text='UMMEHIBA TECH':fontcolor=white@0.85:fontsize=26:box=1:boxcolor=black@0.5:boxborderw=12:x=w-tw-30:y=30[v]"
            else:
                video_filter = base + ";[base]null[v]"
            inputs = ["-i", raw_video]

    audio_filter = "[0:a]highpass=f=80,afftdn=nf=-20:nr=12,acompressor=threshold=-20dB:ratio=4:attack=10:release=150,loudnorm=I=-16:TP=-1.5:LRA=11,volume=1.2,aformat=sample_fmts=fltp:sample_rates=44100:channel_layouts=stereo[a]"
    full_filter = video_filter + ";" + audio_filter

    # Try 1: With pro audio
    cmd = ["ffmpeg", "-y"] + inputs + ["-filter_complex", full_filter, "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-shortest", output_video]
    print("Running FFmpeg Pro...")
    res = subprocess.run(cmd, capture_output=True, text=True)
    
    # Try 2: Video only (agar raw me audio na ho)
    if res.returncode != 0 or not os.path.exists(output_video):
        print("Audio failed, retrying video-only...")
        cmd2 = ["ffmpeg", "-y"] + inputs + ["-filter_complex", video_filter, "-map", "[v]", "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-shortest", output_video]
        res = subprocess.run(cmd2, capture_output=True, text=True)

    if res.returncode == 0 and os.path.exists(output_video):
        print("Pro edit done!")
        upload_video_to_discord(output_video)
        # Cleanup broll
        for f in ["broll1.jpg", "broll2.jpg"]:
            try:
                if os.path.exists(f):
                    os.remove(f)
            except:
                pass
    else:
        print(res.stderr[-1000:])
        send_discord_msg("❌ Editing Failed", f"```{res.stderr[-400:]}```", color=15158332)

if __name__ == "__main__":
    main()
