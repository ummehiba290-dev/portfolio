"""
UMMEHIBA TECH - Autonomous Discord Voice Boardroom Meeting
4 Software House Executives conducting a live briefing inside Discord Voice Channel 'General'
100% Focused on Software Sales, Web Development, Custom AI Agents, and Client Deals.
"""

import os
import sys
import time
import asyncio
import subprocess
import ctypes
import ctypes.util
import discord
from discord.ext import commands

# Load Opus
try:
    if not discord.opus.is_loaded():
        libopus_path = ctypes.util.find_library("opus") or "libopus.so.0"
        discord.opus.load_opus(libopus_path)
except Exception as e:
    print(f"[!] Opus Warning: {e}")

BOT_TOKEN = os.getenv("DISCORD_BOT_TOKEN", "")
TARGET_CHANNEL_NAME = "General"

VOICES = {
    "Zeeshan": ("hi-IN-MadhurNeural", "Global Sales & Business Head"),
    "Sarah": ("ur-PK-UzmaNeural", "Chief Technology Officer / AI Lead"),
    "Hamza": ("ur-PK-AsadNeural", "Lead Hunter & Growth Architect"),
    "Ayesha": ("hi-IN-SwaraNeural", "Inbound Closing & Client Relations")
}

MEETING_SCRIPT = [
    ("Zeeshan", "Assalam-o-Alaikum Boss aur Team! Ummehiba Tech Software House ki Global Boardroom Meeting shuru karte hain. Aaj humne Dubai, London, New York aur Riyadh ke top tier corporate clients par comprehensive tech outreach run kiya hai."),
    ("Sarah", "Bilkul Zeeshan bhai! Technology side se hamara Web Development stack, Custom AI Receptionist engine aur Enterprise CRM systems 100% ready hain. Clients ko ultra-fast loading aur secure AI-assisted client support provide ki ja rahi hai."),
    ("Hamza", "Lead Hunting update ye hai Boss: Hamari pipeline mein USA, UK aur Middle East ke high-ticket Real Estate, Healthcare, Law Firms aur E-Commerce businesses active hain. Tamam email domains live DNS verification ke sath 0% bounce rate par execute ho rahe hain."),
    ("Ayesha", "Aur Inbound desk se main ensure kar rahi hoon ke jaise hi client ka reply ummehiba290@gmail.com par aaye, usko within 15 minutes custom portfolio link aur 349 dollar se 1800 dollar ka asynchronous pitch deliver ho jaye bina kisi phone call ke."),
    ("Zeeshan", "Excellent work team! Boss, aapka software house full auto-pilot par worldwide revenue generate karne ke liye ready hai. Verified business-domain email evidence Discord boss-room mein reported hai. Meeting concluded!")
]

intents = discord.Intents.default()
intents.voice_states = True
intents.guilds = True
bot = commands.Bot(command_prefix="!", intents=intents)

def generate_loud_audio(text, voice_id, output_path):
    txt_file = f"{output_path}.txt"
    raw_mp3 = f"{output_path}_raw.mp3"
    with open(txt_file, "w", encoding="utf-8") as f:
        f.write(text)
    
    cmd_tts = f'edge-tts --voice "{voice_id}" --file "{txt_file}" --write-media "{raw_mp3}"'
    subprocess.run(cmd_tts, shell=True, check=True)

    cmd_ffmpeg = f'ffmpeg -y -i "{raw_mp3}" -af "volume=2.8" -ar 48000 -ac 2 "{output_path}"'
    subprocess.run(cmd_ffmpeg, shell=True, check=True)

    for tmp in [txt_file, raw_mp3]:
        if os.path.exists(tmp):
            os.remove(tmp)

async def play_audio_file(vc, file_path):
    if not os.path.exists(file_path):
        return
    source = discord.FFmpegPCMAudio(file_path)
    vc.play(source)
    while vc.is_playing():
        await asyncio.sleep(0.4)

@bot.event
async def on_ready():
    print(f"[*] Voice Bot Logged in as: {bot.user}")
    target_vc = None
    for guild in bot.guilds:
        for channel in guild.voice_channels:
            if TARGET_CHANNEL_NAME.lower() in channel.name.lower():
                target_vc = channel
                break
        if target_vc:
            break

    if not target_vc:
        print(f"[!] Voice Channel '{TARGET_CHANNEL_NAME}' not found.")
        await bot.close()
        return

    print(f"[*] Connecting to Voice Channel: {target_vc.name} in {target_vc.guild.name}...")
    vc = await target_vc.connect()

    await asyncio.sleep(2)
    os.makedirs("meeting_audio", exist_ok=True)

    print("[*] Commencing Software House Boardroom Dialogue...")
    for idx, (speaker, speech) in enumerate(MEETING_SCRIPT, start=1):
        voice_id, role = VOICES[speaker]
        audio_file = f"meeting_audio/part_{idx}_{speaker}.mp3"
        print(f"[{speaker} - {role}]: {speech}")
        generate_loud_audio(speech, voice_id, audio_file)
        await play_audio_file(vc, audio_file)
        await asyncio.sleep(1)

    print("[+] Meeting complete. Disconnecting...")
    await asyncio.sleep(2)
    await vc.disconnect()
    await bot.close()

if __name__ == "__main__":
    if not BOT_TOKEN:
        print("[!] DISCORD_BOT_TOKEN is missing!")
        sys.exit(1)
    bot.run(BOT_TOKEN)
