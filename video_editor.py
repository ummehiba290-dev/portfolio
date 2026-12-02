import os
import subprocess
import requests

VIDEO_DISCORD = os.getenv("VIDEO_DISCORD")
BOSS_ORDER = os.getenv("BOSS_ORDER", "reels format me edit karo")

def send_discord(title, desc, color=3066993):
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

def main():
    print("🎬 Running AI Video Editor Agent...")
    raw_video = "raw_video.mp4"
    output_video = "final_edited.mp4"
    
    # 1. Check if raw video exists
    if not os.path.exists(raw_video):
        msg = "⚠️ Sir, repository me `raw_video.mp4` nahi mili! Pehle GitHub par apni video upload karein phir order dein."
        print(msg)
        send_discord("⚠️ Raw Video Not Found", msg, color=15158332)
        return

    send_discord("✂️ Editor Agent: Editing Shuru!", f"**Order:** `{BOSS_ORDER}`\nVideo ko Reels (9:16 HD) format aur sound boost ke sath edit kiya ja raha hai...", color=3447003)

    # 2. FFmpeg Smart Filter (Converts any video into 9:16 Viral Reel with blurred background + boosted audio)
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
        "-preset", "fast",
        "-crf", "22",
        "-c:a", "aac",
        "-b:a", "192k",
        "-af", "volume=1.5",
        output_video
    ]

    try:
        res = subprocess.run(ffmpeg_cmd, capture_output=True, text=True)
        if res.returncode == 0 and os.path.exists(output_video):
            view_url = "https://github.com/ummehiba290-dev/portfolio/blob/main/final_edited.mp4"
            success_msg = f"""**Sir, aapki video successfully edit ho gayi hai!** 🚀

✨ **Applied Edits:**
• Converted to **9:16 HD Reels/Shorts** Format.
• Added **Smart Blurred Backdrop**.
• Boosted Vocal Audio Clarity (+50%).
• No watermark, 100% Monetization Ready.

🔗 **Watch & Download Edited Video:**
[Click Here to Open & Download final_edited.mp4]({view_url})
*(Note: Workflow finish hone par link foran live ho jata hai)*
"""
            print("Video edit complete!")
            send_discord("🎉 Video Editing Complete (Reels Ready)!", success_msg, color=3066993)
        else:
            print(f"FFmpeg error: {res.stderr}")
            send_discord("❌ Editing Failed", f"FFmpeg Error:\n```{res.stderr[-400:]}```", color=15158332)
    except Exception as e:
        print(f"Execution error: {e}")
        send_discord("❌ Execution Error", str(e), color=15158332)

if __name__ == "__main__":
    main()
