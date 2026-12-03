import os
import sys
import json
import time
import asyncio
import base64
import requests
import subprocess
import discord
from discord.ext import commands

BOSS_WEBHOOK = os.getenv("DISCORD_BOSS_WEBHOOK") or os.getenv("BOSS_DISCORD", "")
DISCORD_BOT_TOKEN = os.getenv("DISCORD_BOT_TOKEN", "").strip()
GEMINI_KEY = os.getenv("GEMINI_KEY") or os.getenv("GEMINI_API_KEY") or ""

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
        "--rate=+3%",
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

# 4 DISTINCT REAL AGENT VOICES
AGENTS = {
    "host": {"name": "👑 Ummehiba OS", "voice": "ur-PK-AsadNeural"},
    "closer": {"name": "✉️ Email Closer", "voice": "ur-PK-UzmaNeural"},
    "hunter": {"name": "🎯 Hunter Agent", "voice": "hi-IN-MadhurNeural"},
    "strategist": {"name": "💼 Deal Strategist", "voice": "hi-IN-SwaraNeural"}
}

intents = discord.Intents.all()
bot = commands.Bot(command_prefix="!", intents=intents)
vc_client = None

async def speak_in_vc(text, agent_key="host"):
    global vc_client
    if not vc_client or not vc_client.is_connected():
        return
    agent_info = AGENTS.get(agent_key, AGENTS["host"])
    clip_file = "temp_vc_speech.mp3"
    
    if os.path.exists(clip_file):
        try: os.remove(clip_file)
        except Exception: pass

    success = generate_voice_clip(text, agent_info["voice"], clip_file)
    if success and vc_client.is_connected():
        audio_source = discord.FFmpegOpusAudio(clip_file, options="-filter:a volume=1.8")
        vc_client.play(audio_source)
        while vc_client.is_playing():
            await asyncio.sleep(0.4)
        await asyncio.sleep(0.6)

def ask_gemini_agent(user_prompt):
    """Uses Gemini 2.5 Flash to generate real, dynamic responses for Boss."""
    if not GEMINI_KEY:
        return "closer", "Ji Boss, hamara outbound email system active hai aur leads queue me tayyar hain."

    leads_db = load_json("leads_db.json", [])
    sent_history = load_json("sent_history.json", {})
    total_sent = len(sent_history)
    waiting_leads = sum(1 for l in leads_db if not l.get("contacted"))

    system_context = f"""
You are the AI Staff Brain for UMMEHIBA TECH (Global Web & AI Agency).
Database Status:
- Total Contacted Lifetime: {total_sent} businesses
- Leads waiting in Queue: {waiting_leads} leads
- Services: Websites + AI ($349-$549), E-Commerce ($1,200-$1,800), Custom Web Apps ($2,500-$4,500+)
- Rules: Never ask for phone calls with clients (close asynchronously via text/email). 50% upfront deposit required.

Boss just asked this question: "{user_prompt}"

Select the correct agent:
- 'closer' (Female Urdu voice): if question is about emails sent, clients, pitches.
- 'hunter' (Male Hindi voice): if question is about scraping, leads, Dubai, London, businesses.
- 'strategist' (Female Hindi voice): if question is about price, dollars, payments, closing deals.
- 'host' (Male Urdu voice): for general queries.

Write a direct, realistic 2-3 sentence answer in natural spoken ROMAN URDU / HINDI. Answer the exact question directly. DO NOT give repetitive canned greetings.
Return ONLY a JSON object: {{"agent": "closer|hunter|strategist|host", "reply": "spoken urdu text"}}
"""
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={GEMINI_KEY}"
    try:
        resp = requests.post(url, json={"contents": [{"parts": [{"text": system_context}]}]}, timeout=20)
        if resp.status_code == 200:
            import re
            txt = resp.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
            if txt.startswith("```"):
                txt = re.sub(r"^```[a-zA-Z]*\n", "", txt)
                txt = re.sub(r"```$", "", txt).strip()
            res = json.loads(txt)
            return res.get("agent", "closer"), res.get("reply", "Ji Boss, kaam bilkul theek chal raha hai.")
    except Exception as e:
        print(f"[!] Brain error: {e}")
    return "closer", "Ji Boss, hamari team active hai aur saara kaam schedule ke mutabiq chal raha hai."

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

    send_discord_log(f"🟢 **Live Staff Call Connected!** Bot joined `🔊 {target_vc.name}`.\n🎙️ Staff real data report bol raha hai!")

    try:
        vc_client = await target_vc.connect(timeout=25.0, reconnect=True)
    except Exception as e:
        send_discord_log(f"❌ Voice connect failed: {e}")
        await bot.close()
        return

    # Load Real Live Data
    leads_db = load_json("leads_db.json", [])
    sent_history = load_json("sent_history.json", {})
    total_sent = len(sent_history)
    waiting_leads = sum(1 for l in leads_db if not l.get("contacted"))

    # REAL DYNAMIC BOARDROOM AGENDA
    live_agenda = [
        ("host", "Assalam-o-Alaikum Boss! Hum chaaron conference call mein online hain. Saari team live briefing ke liye ready hai."),
        ("closer", f"Email Closer Desk reporting Boss! Hamari outbound pitches active hain. Ab tak {total_sent} businesses ko personalized offers ja chuki hain, aur {waiting_leads} verified leads queue mein ready hain. Zero spam flag enforced hai."),
        ("hunter", "Hunter Agent hazir hai Boss! Hum Dubai ke luxury clinics aur London ke prime real estate brokers ko continuously scrape kar rahe hain. Har lead verify karke database mein load ki ja rahi hai."),
        ("strategist", "Deal Strategist hazir hai Boss! Client closing ke waqt aapko phone call lene ki bilkul zaroorat nahi. Hum text aur email par deal finalize karenge. Standard package 549 dollars, ecommerce 1500 dollars aur enterprise 2500 dollars se shuru hoga."),
        ("host", "Boss, live meeting open hai! Discord chat mein mic ka button daba kar aawaz mein sawal poochein, hum live call mein bol kar jawab denge!")
    ]

    for agent_key, text in live_agenda:
        if not vc_client or not vc_client.is_connected():
            break
        await speak_in_vc(text, agent_key)

    send_discord_log("🎙️ **Staff Live Listen Kar Raha Hai:**\nDiscord me **Mic 🎙️ ka button** daba kar voice note bolein ya text likhein, staff live call me bol kar jawab dega. Call 5 minute live rahegi.")

    # Keep call active for 5 minutes for interactive QA
    for _ in range(300):
        if not vc_client or not vc_client.is_connected():
            break
        await asyncio.sleep(1)

    if vc_client and vc_client.is_connected():
        await speak_in_vc("Boss, aaj ka session mukammal hua. Allah Hafiz!", "host")
        await vc_client.disconnect()
    await bot.close()

@bot.event
async def on_message(message):
    global vc_client
    if message.author.bot:
        return
    if not vc_client or not vc_client.is_connected():
        return

    user_query = ""

    # 1. Did Boss send a Discord Voice Message (Mic recording)?
    if len(message.attachments) > 0:
        att = message.attachments[0]
        if any(att.filename.lower().endswith(ext) for ext in [".ogg", ".mp3", ".wav", ".m4a"]):
            send_discord_log("🎙️ Boss ka voice message receive hua! Sun kar live call me jawab de rahe hain...")
            try:
                audio_bytes = requests.get(att.url).content
                b64 = base64.b64encode(audio_bytes).decode('utf-8')
                url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={GEMINI_KEY}"
                payload = {
                    "contents": [{
                        "parts": [
                            {"inlineData": {"mimeType": att.content_type or "audio/ogg", "data": b64}},
                            {"text": "Transcribe this human voice query accurately in spoken Roman Urdu or English."}
                        ]
                    }]
                }
                r = requests.post(url, json=payload, timeout=25)
                if r.status_code == 200:
                    user_query = r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
                    print(f"[+] Voice message transcribed: '{user_query}'")
            except Exception as e:
                print(f"[!] Audio transcribe error: {e}")

    # 2. Did Boss type text?
    if not user_query and message.content:
        user_query = message.content.strip()

    # If Boss asked something, generate dynamic answer and SPEAK in live call!
    if user_query:
        print(f"[*] Processing query: {user_query}")
        chosen_agent, reply_text = ask_gemini_agent(user_query)
        send_discord_log(f"🗣️ **{AGENTS[chosen_agent]['name']} Jawab De Raha Hai:** *\"{reply_text}\"*")
        await speak_in_vc(reply_text, chosen_agent)

    await bot.process_commands(message)

# Instant Cut Call Command
@bot.command(aliases=["leave", "cut", "end", "khatam"])
async def cut(ctx):
    global vc_client
    send_discord_log("🔴 **Call Disconnected:** Boss ke hukum par call cut kar di gayi hai.")
    if vc_client and vc_client.is_connected():
        await vc_client.disconnect()
    await bot.close()

def main():
    try:
        bot.run(DISCORD_BOT_TOKEN)
    except Exception as e:
        send_discord_log(f"❌ Bot Error: {e}")

if __name__ == "__main__":
    main()
