import os
import subprocess
import requests

VIDEO_DISCORD = os.getenv("VIDEO_DISCORD")
BOSS_ORDER = os.getenv("BOSS_ORDER", "reels format me edit karo")

def send_discord_msg(title, desc, color=3066993):
    if not VIDEO_DISCORD:
        return
    embed = {
        "title": title,
        "description": desc,
        "color": color,
        "footer": {"text": "UMMEHIBA TECH • AI Video Editor Agent"}
    }
    try:
        requests.post(VIDEO_DISCORD, json={"embeds": [embed]}, timeout=10)
    except Exception as e:
        print(f"Discord error: {e}")

def upload_video_to_discord(file_path):
    """Directly uploads MP4 file into Discord chat so boss can play it instantly"""
    if not VIDEO_DISCORD or not os.path.exists(file_path):
        return
    try:
        file_size_mb = os.path.getsize(file_path) / (1024 * 1024)
        print(f"Video size: {file_size_mb:.2f} MB")
        
        # If file is within Discord upload limit (under 25MB)
        if file_size_mb < 25:
            with open(file_path, "rb") as f:
                payload = {
                    "content": "🎉 **Sir, aapki 9:16 Reels Video ready hai! Neeche direct play ya download karein:**"
                }
                files = {
                    "file": (file_path, f, "video/mp4")
                }
                requests.post(VIDEO_DISCORD, data=payload, files=files, timeout=60)
                print("Direct video uploaded to Discord!")
        else:
            send_discord_msg(
                "🎉 Video Editing Complete!",
                f"Video size is {file_size_mb:.1f}MB (Repository me save kar di gayi hai: `final_edited.mp4`)."
            )
    except Exception as e:
        print(f"Error uploading video to Discord: {e}")

def main():
    print("🎬 Running AI Video Editor Agent...")
    raw_video = "raw_video.mp4"
    output_video = "final_edited.mp4"
    
    if not os.path.exists(raw_video):
        msg = "⚠️ Sir, repository me `raw_video.mp4` nahi mili! Pehle GitHub par video upload karein."
        print(msg)
        send_discord_msg("⚠️ Raw Video Not Found", msg, color=15158332)
        return

    send_discord_msg(
        "✂️ Editor Agent: Editing Shuru!",
        f"**Order:** `{BOSS_ORDER}`\nVideo ko Reels (9:16 HD) format, blurred backdrop aur audio boost ke sath edit kiya ja raha hai...",
        color=3447003
    )

    # FFmpeg Smart Filter
    ffmpeg_cmd = [
        "ffmpeg", "-y",
        "-i", raw_video,
        "-filter_complex",
        "[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=25:5[bg];"
        "[0:v]scale=1080:1920:force_original_aspect_ratio=decrease[fg];"
        "[bg][fg]overlay=(W-w)/2:(H-h)/2[v]",
        "-map", "[v]",
        "-map", "0:a?",
        "-c:v", "libx264",
        "-preset", "veryfast",
        "-crf", "24",
        "-c:a", "aac",
        "-b:a", "128k",
        "-af", "volume=1.5",
        output_video
    ]

    try:
        res = subprocess.run(ffmpeg_cmd, capture_output=True, text=True)
        if res.returncode == 0 and os.path.exists(output_video):
            print("Editing successful, uploading to Discord...")
            upload_video_to_discord(output_video)
        else:
            print(f"FFmpeg error: {res.stderr}")
            send_discord_msg("❌ Editing Failed", f"FFmpeg Error:\n```{res.stderr[-400:]}```", color=15158332)
    except Exception as e:
        print(f"Execution error: {e}")
        send_discord_msg("❌ Execution Error", str(e), color=15158332)

if __name__ == "__main__":
    main()
