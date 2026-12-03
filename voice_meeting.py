import os
import sys
import json
import time
import asyncio
import ctypes.util
import subprocess
import requests
import discord
from discord.ext import commands

# 1. Force Load Opus Audio Driver (Essential for Discord Voice)
if not discord.opus.is_loaded():
    for lib_name in ['libopus.so.0', 'libopus.so', 'opus', ctypes.util.find_library('opus')]:
        if lib_name:
            try:
                discord.opus.load_opus(lib_name)
                print(f"[+] Loaded Opus Driver: {lib_name}")
                break
            except Exception:
                pass

print(f"[*] Discord Opus Status: {'READY' if discord.opus.is_loaded() else 'FAILED'}")

BOSS_WEBHOOK = os.getenv("DISCORD_BOSS_WEBHOOK") or os.getenv("BOSS_DISCORD", "")
DISCORD_BOT_TOKEN = os.getenv("DISCORD_BOT_TOKEN", "").strip()

def send_discord_log(msg):
    print(f"[LOG] {msg}")
    if BOSS_WEBHOOK and "http" in BOSS_WEBHOOK:
        try:
            requests.post(BOSS_WEBHOOK, json={"content": msg}, timeout=10)
        except Exception:
            pass

def generate_loud_wav(text, voice, out_wav):
    """Generates speech and converts it to Discord's native 48kHz 16-bit Stereo format with 2.5x volume."""
    temp_txt = out_wav + ".txt"
    temp_mp3 = out_wav + ".mp3"

    with open(temp_txt, "w", encoding="utf-8") as f:
        f.write(text)

    # 1. Edge-TTS speech generation
    cmd_tts = [
        "edge-tts",
        "--voice", voice,
        "-f", temp_txt,
        "--write-media", temp_mp3
    ]
    subprocess.run(cmd_tts, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    # 2. Convert to Discord 48000Hz Stereo WAV with Loud Volume Boost
    if os.path.exists(temp_mp3) and os.path.getsize(temp_mp3) > 1000:
        cmd_convert = [
            "ffmpeg", "-y",
            "-i", temp_mp3,
            "-af", "volume=2.5",
            "-ar", "48000",
            "-ac", "2",
            out_wav
        ]
        subprocess.run(cmd_convert, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return os.path.exists(out_wav) and os.path.getsize(out_wav) > 5000
    return False

def load_json(file_path, default_data):
    if not os.path.exists(file_path):
        return default_data
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default_data

if not DISCORD_BOT_TOKEN:
    send_discord_log("❌ `DISCORD_BOT_TOKEN` secret nahi mila!")
    sys.exit(1)

intents = discord.Intents.default()
intents.voice_states = True
intents.guilds = True
intents.message_content = True
bot = commands.Bot(command_prefix="!", intents=intents)

vc_client = None

def get_dialogue():
    leads_db = load_json("leads_db.json", [])
    sent_history = load_json("sent_history.json", {})
    total_sent = len(sent_history)
    waiting_leads = sum(1 for l in leads_db if not l.get("contacted"))

    return [
        {
            "speaker": "👑 Host (Ummehiba OS)",
            "voice": "ur-PK-AsadNeural",
            "text": "Assalam-o-Alaikum Boss! Hum sab live conference call par mojood hain. Team ki aawaz bilkul clear aa rahi hai. Aaj ki meeting shuru karte hain."
        },
        {
            "speaker": "👑 Host (Ummehiba OS)",
            "voice": "ur-PK-AsadNeural",
            "text": "Email Closer Agent, pehle aap Boss ko batayein ke hamara cold email outreach kaisa chal raha hai?"
        },
        {
            "speaker": "✉️ Email Closer Agent",
            "voice": "hi-IN-MadhurNeural",
            "text": f"Ji Host! Email desk se report ye hai ke humne ab tak total {total_sent} high-ticket clients ko pitches bhej di hain. Dubai aur London ke cosmetic clinics ko target kiya ja raha hai, aur zero spam complaint aayi hai."
        },
        {
            "speaker": "👑 Host (Ummehiba OS)",
            "voice": "ur-PK-AsadNeural",
            "text": "Bohat zabardast. Aur Hunter Agent, hamari pipeline mein fresh leads ka kya status hai?"
        },
        {
            "speaker": "🎯 Hunter Agent",
            "voice": "ur-PK-AsadNeural",
            "text": f"Host, hamare scrapers continuous active hain. Database mein is waqt {waiting_leads} verified businesses bilkul tayyar khare hain. Kisi bhi purane client ko dobara repeat nahi kiya ja raha."
        },
        {
            "speaker": "💼 Senior Deal Strategist",
            "voice": "hi-IN-SwaraNeural",
            "text": "Main strategy point clear kar doon. Jab client ka reply aayega to Boss ko phone call par aane ki zaroorat nahi. Hum text aur email par deal close karenge. Website 549 dollars, ecommerce 1500 dollars aur custom enterprise 2500 dollars se lock karenge, 50 percent advance deposit lazmi hoga."
        },
        {
            "speaker": "👑 Host (Ummehiba OS)",
            "voice": "ur-PK-AsadNeural",
            "text": "Behtareen. To poora staff poori taqat se kaam kar raha hai. Boss, aaj ki meeting conclude hoti hai. Allah Hafiz!"
        }
    ]

@bot.event
async def on_ready():
    global vc_client
    print(f"[+] Bot Logged In: {bot.user.name}")

    if len(bot.guilds) == 0:
        send_discord_log("❌ Bot server me mojood nahi hai!")
        await bot.close()
        return

    guild = bot.guilds[0]
    target_vc = None

    # Find Voice Channel where Boss is sitting
    for vc in guild.voice_channels:
        if len([m for m in vc.members if not m.bot]) > 0:
            target_vc = vc
            break
        if "general" in vc.name.lower() and target_vc is None:
            target_vc = vc

    if not target_vc and len(guild.voice_channels) > 0:
        target_vc = guild.voice_channels[0]

    send_discord_log(f"🟢 **Live Staff Call Connected!** Bot joined `🔊 {target_vc.name}`.\n🎙️ Suniye, staff bohot buland aawaz me bol raha hai!")

    try:
        vc_client = await target_vc.connect(timeout=30.0, reconnect=True)
    except Exception as e:
        send_discord_log(f"❌ Voice connect failed: {e}")
        await bot.close()
        return

    os.makedirs("audio_cache", exist_ok=True)
    dialogue = get_dialogue()

    # Pre-generate and play native 48kHz WAV files
    for idx, item in enumerate(dialogue):
        if not vc_client or not vc_client.is_connected():
            break

        wav_file = f"audio_cache/line_{idx}.wav"
        print(f"[*] Rendering audio for: {item['speaker']}...")
        success = generate_loud_wav(item["text"], item["voice"], wav_file)

        if success and vc_client.is_connected():
            print(f"[+] Playing in Voice: {item['speaker']}")
            source = discord.FFmpegPCMAudio(wav_file)
            vc_client.play(source)

            # Wait while audio is actually playing in the channel
            while vc_client.is_playing():
                await asyncio.sleep(0.3)
            await asyncio.sleep(0.6)
        else:
            print(f"[!] Audio generation failed for line {idx}")

    send_discord_log("✅ **Meeting Concluded:** Chaaron agents ne poori meeting live aawaz me deliver kar di hai.")
    await asyncio.sleep(3)

    if vc_client and vc_client.is_connected():
        await vc_client.disconnect()
    await bot.close()

# Instant Cut Command
@bot.command(name="cut_call")
async def cut_call(ctx):
    global vc_client
    send_discord_log("🔴 **Call Cut:** Call band kar di gayi hai.")
    if vc_client and vc_client.is_connected():
        await vc_client.disconnect()
    await bot.close()

def main():
    try:
        bot.run(DISCORD_BOT_TOKEN)
    except Exception as e:
        send_discord_log(f"❌ Bot Crash: {e}")

if __name__ == "__main__":
    main()
