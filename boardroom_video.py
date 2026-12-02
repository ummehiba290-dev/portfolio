import os
import sys
import math
import time
import subprocess
import asyncio
import requests
import edge_tts
from PIL import Image, ImageDraw, ImageFont

DISCORD_WEBHOOK = (
    os.getenv("DISCORD_BOSS_WEBHOOK")
    or os.getenv("DISCORD_WEBHOOK_URL")
    or os.getenv("DISCORD_WEBHOOK")
    or ""
).strip()

# Exact 4 agents from your screenshot
AGENTS = [
    {
        "id": "email_agent",
        "name": "Email Agent",
        "voice": "en-US-ChristopherNeural",
        "speech": "Madam Boss, Email Agent reporting. High-ticket aesthetic clinics and dental studios in Dubai have been pitched. Conversion rates and pricing guardrails are strictly maintained.",
        "pos": (20, 440, 350, 780)   # Row 1 Left
    },
    {
        "id": "researcher",
        "name": "Researcher",
        "voice": "en-US-JennyNeural",
        "speech": "Researcher active! I have gathered the latest luxury competitor data and high-retention marketing hooks for our outreach campaigns.",
        "pos": (370, 440, 700, 780)  # Row 1 Right
    },
    {
        "id": "strategist",
        "name": "Strategist",
        "voice": "en-US-GuyNeural",
        "speech": "Strategist here. Our multi-agent pipeline is 100 percent optimized. Client inquiries are being categorized for maximum profit margins.",
        "pos": (20, 800, 350, 1140)  # Row 2 Left
    },
    {
        "id": "editor",
        "name": "Editor",
        "voice": "en-US-EricNeural",
        "speech": "Editor ready, Boss! Video scripts, 9:16 fullscreen reels, and 3D visual assets are prepared for instant deployment.",
        "pos": (370, 800, 700, 1140) # Row 2 Right
    }
]

def draw_claude_starburst(draw, cx, cy, radius=32, color=(217, 119, 87)):
    # Exact Anthropic/Claude sunburst logo with 12 distinct spokes
    for i in range(12):
        angle = i * (math.pi / 6)
        x_end = cx + math.cos(angle) * radius
        y_end = cy + math.sin(angle) * radius
        draw.line([(cx, cy), (x_end, y_end)], fill=color, width=6)

def create_conference_frame(active_agent_id=None, pulse_frame=0):
    # 720 x 1180 Vertical Mobile Conference Layout
    img = Image.new("RGB", (720, 1180), color=(18, 18, 20))
    draw = ImageDraw.Draw(img)

    # 1. TOP TILE: "You" (CEO / Madam Boss)
    top_box = (20, 20, 700, 420)
    draw.rounded_rectangle(top_box, radius=18, fill=(38, 40, 45), outline=(50, 52, 58), width=2)
    
    # CEO Silhouette Avatar
    draw.ellipse([310, 110, 410, 210], fill=(65, 68, 76))
    draw.chord([250, 190, 470, 350], start=0, end=180, fill=(65, 68, 76))
    
    # "You" Label with rounded pill
    draw.rounded_rectangle([35, 365, 105, 405], radius=8, fill=(24, 24, 28))
    draw.text((48, 375), "You", fill=(255, 255, 255))

    # 2. FOUR AGENT TILES (2x2 Grid)
    for ag in AGENTS:
        box = ag["pos"]
        is_active = (ag["id"] == active_agent_id)
        
        # Border & Background
        border_color = (96, 165, 250) if is_active else (48, 50, 56) # Blue highlight if speaking
        border_width = 4 if is_active else 2
        bg_color = (42, 44, 49) if is_active else (38, 40, 44)
        draw.rounded_rectangle(box, radius=18, fill=bg_color, outline=border_color, width=border_width)

        cx = (box[0] + box[2]) // 2
        cy = (box[1] + box[3]) // 2 - 25

        # Sound ripple waves when speaking
        if is_active:
            for ring in range(1, 4):
                r_offset = ring * 12 + (pulse_frame * 5)
                wave_color = (70 + ring * 25, 120 + ring * 30, 210)
                draw.ellipse([cx - (52 + r_offset), cy - (52 + r_offset), cx + (52 + r_offset), cy + (52 + r_offset)], outline=wave_color, width=2)

        # Cream Avatar Circle
        draw.ellipse([cx - 50, cy - 50, cx + 50, cy + 50], fill=(245, 238, 230))
        # Terracotta Claude Starburst
        draw_claude_starburst(draw, cx, cy, radius=32)

        # Label Pill at Bottom-Left of Tile
        label_text = ag["name"]
        label_width = len(label_text) * 10 + 20
        draw.rounded_rectangle([box[0] + 15, box[3] - 50, box[0] + 15 + label_width, box[3] - 15], radius=8, fill=(24, 24, 28))
        draw.text((box[0] + 25, box[3] - 40), label_text, fill=(255, 255, 255))

        # Audio Wave Icon on Active Speaker
        if is_active:
            bx = box[2] - 45
            by = box[1] + 25
            draw.rounded_rectangle([bx - 8, by - 5, bx + 28, by + 28], radius=8, fill=(59, 130, 246))
            draw.line([(bx, by + 12), (bx, by + 12)], fill=(255, 255, 255), width=3)
            draw.line([(bx + 7, by + 5), (bx + 7, by + 19)], fill=(255, 255, 255), width=3)
            draw.line([(bx + 14, by + 9), (bx + 14, by + 15)], fill=(255, 255, 255), width=3)

    return img

async def generate_speech(text, voice, out_file):
    communicate = edge_tts.Communicate(text, voice)
    await communicate.save(out_file)

def get_duration(audio_file):
    cmd = ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", audio_file]
    res = subprocess.run(cmd, stdout=subprocess.PIPE, text=True)
    try:
        return float(res.stdout.strip())
    except:
        return 4.0

def build_meeting_video():
    print("==================================================")
    print("[*] GENERATING EXACT AI CONFERENCE CALL VIDEO...")
    print("==================================================")

    clips = []
    
    for ag in AGENTS:
        print(f"[*] Recording speech for {ag['name']}...")
        audio_file = f"speech_{ag['id']}.mp3"
        asyncio.run(generate_speech(ag["speech"], ag["voice"], audio_file))
        duration = get_duration(audio_file)

        # Generate 4 animated pulse frames
        frame_files = []
        for f in range(4):
            frame_img = create_conference_frame(active_agent_id=ag["id"], pulse_frame=f)
            fname = f"frame_{ag['id']}_{f}.png"
            frame_img.save(fname)
            frame_files.append(fname)

        clip_file = f"clip_{ag['id']}.mp4"
        cmd = [
            "ffmpeg", "-y",
            "-loop", "1", "-framerate", "4",
            "-i", f"frame_{ag['id']}_%d.png",
            "-i", audio_file,
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-t", str(duration),
            "-c:a", "aac", "-b:a", "192k", "-shortest",
            clip_file
        ]
        subprocess.run(cmd, check=True)
        clips.append(clip_file)

        for f in frame_files:
            if os.path.exists(f): os.remove(f)

    # Merge all speaking clips into final video
    concat_txt = "meeting_clips.txt"
    with open(concat_txt, "w") as f:
        for c in clips:
            f.write(f"file '{c}'\n")

    final_video = "ai_conference_call.mp4"
    subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", concat_txt, "-c", "copy", final_video], check=True)
    print(f"[✓] Final Video Generated: {final_video}")

    # Deliver directly to Discord
    if DISCORD_WEBHOOK:
        print("[*] Uploading Conference Video to Discord...")
        content_msg = (
            f"📹 **AI TEAM CONFERENCE CALL RECORDING**\n"
            f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
            f"Madam Boss! Conference table par 4 agents ne live report pesh ki:\n"
            f"• ✉️ **Email Agent:** Dubai clinic pitches & conversion rates\n"
            f"• 🔍 **Researcher:** Competitor data & viral angles\n"
            f"• 🧠 **Strategist:** High-ticket arbitrage & pipelines\n"
            f"• 🎬 **Editor:** Video production & 9:16 reels ready\n\n"
            f"👇 **Video play karke meeting suniye:**"
        )
        with open(final_video, "rb") as f:
            files = {"file": ("ai_conference_call.mp4", f, "video/mp4")}
            requests.post(DISCORD_WEBHOOK, data={"content": content_msg}, files=files, timeout=60)
        print("[✓] Video uploaded to Discord successfully!")

    # Cleanup temp
    for c in clips:
        if os.path.exists(c): os.remove(c)
    for ag in AGENTS:
        af = f"speech_{ag['id']}.mp3"
        if os.path.exists(af): os.remove(af)
    if os.path.exists(concat_txt): os.remove(concat_txt)

if __name__ == "__main__":
    build_meeting_video()
