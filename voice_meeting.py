import os
import sys
import json
import time
import asyncio
import subprocess
import requests
import discord
from discord.ext import commands

BOSS_WEBHOOK = os.getenv("DISCORD_BOSS_WEBHOOK") or os.getenv("BOSS_DISCORD", "")
DISCORD_BOT_TOKEN = os.getenv("DISCORD_BOT_TOKEN", "").strip()

def send_discord_log(msg):
    print(f"[LOG] {msg}")
    if BOSS_WEBHOOK and "http" in BOSS_WEBHOOK:
        try:
            requests.post(BOSS_WEBHOOK, json={"content": msg}, timeout=10)
        except Exception:
            pass

def generate_voice_clip(text, voice, output_mp3):
    txt_path = output_mp3 + ".txt"
    with open(txt_path, "w", encoding="utf-8") as f:
        f.write(text)
    cmd = [
        "edge-tts",
        "--voice", voice,
        "--rate=+2%",
        "--volume=+50%",
        "-f", txt_path,
        "--write-media", output_mp3
    ]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return os.path.exists(output_mp3) and os.path.getsize(output_mp3) > 1000

def load_json(file_path, default_data):
    if not os.path.exists(file_path):
        return default_data
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default_data

if not DISCORD_BOT_TOKEN:
    send_discord_log("ERROR: DISCORD_BOT_TOKEN secret nahi mila!")
    sys.exit(1)

intents = discord.Intents.default()
intents.voice_states = True
intents.guilds = True
intents.message_content = True
bot = commands.Bot(command_prefix="!", intents=intents)

vc_client = None

def get_conference_dialogue():
    leads_db = load_json("leads_db.json", [])
    sent_history = load_json("sent_history.json", {})
    total_sent = len(sent_history)
    waiting_leads = sum(1 for l in leads_db if not l.get("contacted"))

    return [
        {
            "speaker": "Host (Ummehiba OS)",
            "voice": "ur-PK-AsadNeural",
            "text": "Assalam-o-Alaikum Boss! Hum sab is waqt live call par connect ho chuke hain. Saari team line par mojood hai. Aaj ki meeting shuru karte hain."
        },
        {
            "speaker": "Host (Ummehiba OS)",
            "voice": "ur-PK-AsadNeural",
            "text": "Email Closer Agent, pehle aap Boss ko batayein ke hamara cold outreach kaisa chal raha hai?"
        },
        {
            "speaker": "Email Closer Agent",
            "voice": "hi-IN-MadhurNeural",
            "text": f"Ji Host! Email desk se report ye hai ke humne ab tak total {total_sent} high-ticket clients ko pitches send ki hain. Dubai aur London ke clinics aur real estate brokers ko target kiya ja raha hai, aur anti-spam rule active hai."
        },
        {
            "speaker": "Host (Ummehiba OS)",
            "voice": "ur-PK-AsadNeural",
            "text": "Bohat khoob. Aur Hunter Agent, aap batayein ke pipeline mein fresh leads ka kya status hai?"
        },
        {
            "speaker": "Hunter Agent",
            "voice": "ur-PK-AsadNeural",
            "text": f"Host, hamare scrapers continuous active hain. Database mein is waqt {waiting_leads} verified businesses ki leads bilkul ready hain. Har lead 100 percent verified hai."
        },
        {
            "speaker": "Deal Strategist",
            "voice": "hi-IN-SwaraNeural",
            "text": "Deal strategy report Boss. Jab clients ke replies aayenge, to aapko call lene ki bilkul zaroorat nahi hai. Hum text aur email par deals close karenge. Website 549 dollars, ecommerce 1500 dollars aur custom software 2500 dollars se lock karenge."
        },
        {
            "speaker": "Host (Ummehiba OS)",
            "voice": "ur-PK-AsadNeural",
            "text": "Behtareen. To poori team full focus ke sath kaam kar rahi hai. Boss, meeting conclude hoti hai. Allah Hafiz!"
        }
    ]

@bot.event
async def on_ready():
    global vc_client
    print(f"[+] Bot Online: {bot.user.name}")
    if len(bot.guilds) == 0:
        return

    guild = bot.guilds[0]
    target_vc = None

    for vc in guild.voice_channels:
        if len([m for m in vc.members if not m.bot]) > 0:
            target_vc = vc
            break
        if "general" in vc.name.lower() and target_vc is None:
            target_vc = vc

    if not target_vc and len(guild.voice_channels) > 0:
        target_vc = guild.voice_channels[0]

    send_discord_log(f"🟢 **Live Staff Call Connected!** Bot joined `🔊 {target_vc.name}`. Suniye staff aawaz me bol raha hai!")

    try:
        vc_client = await target_vc.connect(timeout=25.0, reconnect=True)
    except Exception as e:
        send_discord_log(f"Voice connect failed: {e}")
        await bot.close()
        return

    os.makedirs("meeting_clips", exist_ok=True)
    dialogue = get_conference_dialogue()

    for idx, item in enumerate(dialogue):
        if not vc_client or not vc_client.is_connected():
            break
        mp3_file = f"meeting_clips/speech_{idx}.mp3"
        success = generate_voice_clip(item["text"], item["voice"], mp3_file)
        if success and vc_client.is_connected():
            print(f"[*] Speaking: {item['speaker']}...")
            audio_source = discord.FFmpegOpusAudio(mp3_file, options="-filter:a volume=1.8")
            vc_client.play(audio_source)
            while vc_client.is_playing():
                await asyncio.sleep(0.4)
            await asyncio.sleep(0.8)

    send_discord_log("✅ **Meeting Concluded:** Chaaron agents ne meeting mukammal kar li hai.")
    await asyncio.sleep(5)

    if vc_client and vc_client.is_connected():
        await vc_client.disconnect()
    await bot.close()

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
        send_discord_log(f"Bot Error: {e}")

if __name__ == "__main__":
    main()
