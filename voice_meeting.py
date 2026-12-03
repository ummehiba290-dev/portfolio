import os
import sys
import time
import asyncio
import discord
from discord.ext import commands
import subprocess

DISCORD_BOT_TOKEN = os.getenv("DISCORD_BOT_TOKEN", "")
BOSS_WEBHOOK = os.getenv("DISCORD_BOSS_WEBHOOK") or os.getenv("BOSS_DISCORD", "")

if not DISCORD_BOT_TOKEN:
    print("[ERROR] DISCORD_BOT_TOKEN secret not found!")
    sys.exit(0)

intents = discord.Intents.default()
intents.message_content = True
intents.voice_states = True
intents.guilds = True

bot = commands.Bot(command_prefix="!", intents=intents)

def generate_voice_clip(text, voice, output_file):
    cmd = [
        "edge-tts",
        "--voice", voice,
        "--text", text,
        "--write-media", output_file
    ]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

@bot.event
async def on_ready():
    print(f"[+] Bot logged in as {bot.user.name} ({bot.user.id})")
    
    # Find Voice Channel (Prefer where human is sitting, else find 'General')
    target_vc = None
    for guild in bot.guilds:
        for vc in guild.voice_channels:
            # Check if user is in this VC
            human_members = [m for m in vc.members if not m.bot]
            if len(human_members) > 0:
                target_vc = vc
                break
            if "general" in vc.name.lower() and target_vc is None:
                target_vc = vc
        if target_vc:
            break

    if not target_vc:
        print("[!] No active voice channel found!")
        await bot.close()
        return

    print(f"[*] Connecting to Voice Channel: {target_vc.name} in {target_vc.guild.name}...")
    
    try:
        vc_client = await target_vc.connect()
    except Exception as e:
        print(f"[!] VC Connect Error: {e}")
        await bot.close()
        return

    # Prepare Agent Meeting Speeches
    meeting_agenda = [
        {
            "agent": "Executive Host (AI OS)",
            "voice": "en-US-ChristopherNeural",
            "text": "Assalam-o-Alaikum Boss. Welcome to UMMEHIBA TECH Executive Boardroom. All department agents are assembled and ready for briefing."
        },
        {
            "agent": "Email Closer Agent",
            "voice": "en-US-GuyNeural",
            "text": "Reporting from the Outreach Desk Boss. Today our primary focus is high ticket aesthetic clinics and real estate brokers in Dubai and London. All cold outbound emails are running with zero spam flag, locked at 349 to 549 dollars."
        },
        {
            "agent": "Lead Hunter Agent",
            "voice": "en-US-EricNeural",
            "text": "Hunter Agent here Boss. Our global scrapers are continuously discovering verified decision makers. We have enriched high value business leads waiting in queue. No duplicate emails are ever sent."
        },
        {
            "agent": "Senior Deal Strategist",
            "voice": "en-US-JennyNeural",
            "text": "Strategy report Boss. When clients reply to your email, we do not require phone calls. We will provide instant closing scripts for text and WhatsApp. For e-commerce we will lock 1200 to 1800 dollars, and enterprise web portals above 2500 dollars."
        },
        {
            "agent": "Executive Host (AI OS)",
            "voice": "en-US-ChristopherNeural",
            "text": "That concludes the live briefing Boss. The floor is open. We are monitoring your text commands in the channel."
        }
    ]

    os.makedirs("temp_meeting", exist_ok=True)

    # Play Each Agent in Voice Channel
    for idx, item in enumerate(meeting_agenda):
        audio_path = f"temp_meeting/agent_{idx}.mp3"
        print(f"[*] Speaking: {item['agent']}...")
        generate_voice_clip(item["text"], item["voice"], audio_path)
        
        if os.path.exists(audio_path):
            audio_source = discord.FFmpegPCMAudio(audio_path)
            vc_client.play(audio_source)
            while vc_client.is_playing():
                await asyncio.sleep(0.5)
            await asyncio.sleep(0.8)

    print("[*] Briefing delivered. Staying in call for 60 seconds...")
    await asyncio.sleep(60)

    await vc_client.disconnect()
    await bot.close()

bot.run(DISCORD_BOT_TOKEN)
