import os
import sys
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

# Meeting Participants matching your exact photo
AGENTS = [
    {
        "id": "strategist",
        "name": "Strategist",
        "voice": "en-US-GuyNeural",
        "speech": "Madam Boss, Strategist reporting. High-ticket clinic and luxury niches are locked. Agency conversion strategy is at 100 percent.",
        "pos": (20, 440, 350, 780)
    },
    {
        "id": "researcher",
        "name": "Researcher",
        "voice": "en-US-JennyNeural",
        "speech": "Researcher here! Fresh competitor intelligence and high-converting marketing hooks have been updated for our outreach team.",
        "pos": (370, 440, 700, 780)
    },
    {
        "id": "developer",
        "name": "Developer",
        "voice": "en-US-ChristopherNeural",
        "speech": "Developer active. Backend AI scrapers, Gmail closers, and pricing scope guardrails are fully operational with zero errors.",
        "pos": (20, 800, 350, 1140)
    },
    {
        "id": "video_team",
        "name": "Video Team",
        "voice": "en-US-EricNeural",
        "speech": "Video Team ready, Boss! The 3D photorealistic render engine, Christopher voiceover, and dynamic subtitle pipeline are on your command.",
        "pos": (370, 800, 700, 1140)
    }
]

def draw_starburst_logo(draw, center_x, center_y, radius=38, color=(242, 120, 75)):
    # Draws the exact orange/peach asterisk starburst logo from the screenshot
    import math
    for i in range(8):
        angle = i * (math.pi / 4)
        x_end = center_x + math.cos(angle) * radius
        y_end = center_y + math.sin(angle) * radius
        draw.line([(center_x, center_y), (x_end, y_end)], fill=color, width=7)

def create_conference_frame(active_agent_id=None, pulse_frame=0, caption_text=""):
    # 720 x 1180 Vertical Phone Layout matching the photo
    img = Image.new("RGB", (720, 1180), color=(14, 14, 16))
    draw = ImageDraw.Draw(img)

    # 1. TOP TILE: "You" (CEO / Madam Boss)
    top_box = (20, 20, 700, 420)
    draw.rounded_rectangle(top_box, radius=18, fill=(28, 28, 34), outline=(42, 42, 50), width=2)
    
    # Elegant CEO silhouette avatar
    draw.ellipse([310, 120, 410, 220], fill=(50, 50, 62)) # Head
    draw.chord([260, 210, 460, 340], start=0, end=180, fill=(50, 50, 62)) # Shoulders
    draw.text((40, 380), "You", fill=(255, 255, 255))

    # 2. FOUR AGENT TILES (2x2 Grid)
    for ag in AGENTS:
        box = ag["pos"]
        is_active = (ag["id"] == active_agent_id)
        
        # Tile background & border
        border_color = (59, 130, 246) if is_active else (42, 42, 50) # Blue glowing border if speaking
        border_width = 4 if is_active else 2
        bg_color = (24, 25, 30) if is_active else (20, 20, 24)
        draw.rounded_rectangle(box, radius=18, fill=bg_color, outline=border_color, width=border_width)

        # Center of the agent tile
        cx = (box[0] + box[2]) // 2
        cy = (box[1] + box[3]) // 2 - 20

        # Pulsing Sound Wave Ripple Rings if active
        if is_active:
            for ring in range(1, 4):
                r_offset = ring * 14 + (pulse_frame * 6)
                alpha_color = (40 + ring * 25, 90 + ring * 35, 180 + ring * 20)
                draw.ellipse([cx - (55 + r_offset), cy - (55 + r_offset), cx + (55 + r_offset), cy + (55 + r_offset)], outline=alpha_color, width=2)

        # Cream circular avatar background
        draw.ellipse([cx - 52, cy - 52, cx + 52, cy + 52], fill=(245, 238, 230))
        # Orange Starburst logo
        draw_starburst_logo(draw, cx, cy, radius=34)

        # Agent Label
        name_color = (255, 255, 255) if is_active else (180, 180, 190)
        draw.text((box[0] + 20, box[3] - 45), ag["name"], fill=name_color)

        # Audio Wave indicator badge on active speaker
        if is_active:
            bx = box[2] - 45
            by = box[1] + 25
            draw.rounded_rectangle([bx - 10, by - 5, bx + 25, by + 25], radius=6, fill=(59, 130, 246))
            # Sound wave lines
            draw.line([(bx - 2, by + 10), (bx - 2, by + 10)], fill=(255, 255, 255), width=3)
            draw.line([(bx + 5, by + 3), (bx + 5, by + 17)], fill=(255, 255, 255), width=3)
            draw.line([(bx + 12, by + 7), (bx + 12, by + 13)], fill=(255, 255, 255), width=3)

            # Subtitle at bottom of speaking card
            if caption_text:
                draw.text((box[0] + 20, box[3] - 24), caption_text[:35] + "...", fill=(250, 204, 21))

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
    print("[*] RENDERING AI BOARDROOM CONFERENCE VIDEO...")
    print("==================================================")

    clips = []
    
    for idx, ag in enumerate(AGENTS):
        print(f"[*] Recording speech for: {ag['name']}...")
        audio_file = f"speech_{ag['id']}.mp3"
        asyncio.run(generate_speech(ag["speech"], ag["voice"], audio_file))
        duration = get_duration(audio_file)

        # Generate 4 animated pulse frames for the audio ripple waves
        frame_files = []
        for f in range(4):
            frame_img = create_conference_frame(active_agent_id=ag["id"], pulse_frame=f, caption_text=ag["speech"])
            fname = f"frame_{ag['id']}_{f}.png"
            frame_img.save(fname)
            frame_files.append(fname)

        # Render clip with looping ripple wave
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

        # Cleanup frame images
        for f in frame_files:
            if os.path.exists(f): os.remove(f)

    # Concatenate all speaking clips into final conference video
    concat_txt = "meeting_clips.txt"
    with open(concat_txt, "w") as f:
        for c in clips:
            f.write(f"file '{c}'\n")

    final_video = "ai_boardroom_meeting.mp4"
    subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", concat_txt, "-c", "copy", final_video], check=True)
    print(f"[✓] Final Video Generated: {final_video}")

    # Deliver to Discord
    if DISCORD_WEBHOOK:
        print("[*] Uploading Conference Video to Discord...")
        content_msg = (
            f"📹 **AI BOARDROOM CONFERENCE CALL RECORDING**\n"
            f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
            f"Madam Boss! Aapki poori executive team meeting room mein hazir hui:\n"
            f"• 🧠 **Strategist:** Niche & conversion rates locked.\n"
            f"• 🔍 **Researcher:** Competitor hooks & viral angles ready.\n"
            f"• 💻 **Developer:** Scrapers & autonomous systems active.\n"
            f"• 🎬 **Video Team:** 3D Subtitled production ready.\n\n"
            f"👇 **Neeche video play karke apni team ki meeting dekhein:**"
        )
        with open(final_video, "rb") as f:
            files = {"file": ("ai_boardroom_meeting.mp4", f, "video/mp4")}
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
