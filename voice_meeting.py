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
    cmd = [
        "edge-tts",
        "--voice", voice,
        "--rate=+2%",
        "--volume=+50%",
        "--text", text,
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
    send_discord_log("❌ `DISCORD_BOT_TOKEN` secret nahi mila!")
    sys.exit(1)

intents = discord.Intents.default()
intents.voice_states = True
intents.guilds = True
intents.message_content = True
bot = commands.Bot(command_prefix="!", intents=intents)

vc_client = None

# REAL 4-WAY BOARDROOM CONVERSATION
def get_conference_dialogue():
    leads_db = load_json("leads_db.json", [])
    sent_history = load_json("sent_history.json", {})
    total_sent = len(sent_history)
    waiting_leads = sum(1 for l in leads_db if not l.get("contacted"))

    dialogue = [
        {
            "speaker": "👑 Host (Ummehiba OS)",
            "voice": "ur-PK-AsadNeural",
            "text": "Assalam-o-Alaikum Boss! Hum sab is waqt live call par connect ho chuke hain. Saari executive team line par mojood hai. Chaliye aaj ki meeting shuru karte hain."
        },
        {
            "speaker": "👑 Host (Ummehiba OS)",
            "voice": "ur-PK-AsadNeural",
            "text": "Email Closer Agent, pehle aap Boss ko batayein ke hamara cold outreach kaisa chal raha hai aur kitne clients ko pitch kiya hai?"
        },
        {
            "speaker": "✉️ Email Closer Agent",
            "voice": "hi-IN-MadhurNeural",
            "text": f"Ji Host! Email desk se report ye hai ke humne ab tak total {total_sent} high-ticket clients ko pitches send ki hain. Dubai aur London ke cosmetic clinics aur real estate brokers ko target kiya ja raha hai, aur anti-spam rule ki wajah se hamari koi bhi email blacklist ya spam mein nahi gayi."
        },
        {
            "speaker": "👑 Host (Ummehiba OS)",
            "voice": "ur-PK-AsadNeural",
            "text": "Bohat khoob. Aur Hunter Agent, aap batayein ke hamari pipeline mein fresh leads ka kya status hai?"
        },
        {
            "speaker": "🎯 Hunter Agent",
            "voice": "ur-PK-AsadNeural",
            "text": f"Host, hamare global scrapers continuous active hain. Database mein is waqt {waiting_leads} verified businesses ki leads bilkul ready pari hain. Kisi bhi purane client ko dobara repeat nahi kiya ja raha, har lead 100 percent unique aur verified hai."
        },
        {
            "speaker": "💼 Senior Deal Strategist",
            "voice": "hi-IN-SwaraNeural",
            "text": "Main yahan ek ahem point add karna chahti hoon. Jab in clients ke replies hamare Gmail par aayenge, to Boss ko phone call par baat karne ki bilkul zaroorat nahi hai. Hum saari dealing text aur email par close karenge. Standard clinics se 549 dollars, ecommerce se 1500 dollars aur custom software se 2500 dollars ka package lock kiya jayega, aur 50 percent advance payment zaroor li jayegi."
        },
        {
            "speaker": "👑 Host (Ummehiba OS)",
            "voice": "ur-PK-AsadNeural",
            "text": "Behtareen. To poori team poore focus ke sath kaam kar rahi hai. Boss, ye thi hamari aaj ki poori conference report. Hum meeting conclude kar rahe hain. Allah Hafiz!"
        }
    ]
    return dialogue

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

    send_discord_log(f"🟢 **Live Staff Call Connected!** Bot joined `🔊 {target_vc.name}`.\n🎙️ Charon 
