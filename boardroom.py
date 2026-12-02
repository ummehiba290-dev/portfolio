import os
import sys
import json
import time
import requests

GEMINI_KEY = os.getenv("GEMINI_KEY", "").strip()

def get_discord_webhook() -> str:
    for key in ["DISCORD_BOSS_WEBHOOK", "DISCORD_WEBHOOK_URL", "DISCORD_WEBHOOK"]:
        val = os.getenv(key, "").strip()
        if "discord.com/api/webhooks" in val:
            return val
    for k, v in os.environ.items():
        if isinstance(v, str) and "discord.com/api/webhooks" in v:
            return v.strip()
    return ""

DISCORD_WEBHOOK = get_discord_webhook()

def load_leads():
    if os.path.exists("leads_db.json"):
        try:
            with open("leads_db.json", "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return []
    return []

def send_agent_speech(agent_name: str, avatar_icon: str, speech_text: str):
    if not DISCORD_WEBHOOK:
        print(f"[{agent_name}]: {speech_text}")
        return
    payload = {
        "username": f"{avatar_icon} {agent_name}",
        "content": speech_text
    }
    try:
        requests.post(DISCORD_WEBHOOK, json=payload, timeout=15)
        time.sleep(2)  # Natural meeting pause between speakers
    except Exception as e:
        print(f"[!] Error posting speech for {agent_name}: {e}")

def call_gemini(prompt: str) -> str:
    if not GEMINI_KEY:
        return ""
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={GEMINI_KEY}"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.8, "maxOutputTokens": 600}
    }
    try:
        r = requests.post(url, json=payload, timeout=25)
        data = r.json()
        return data["candidates"][0]["content"]["parts"][0]["text"].strip()
    except Exception:
        return ""

def conduct_boardroom_meeting(boss_talk: str):
    leads = load_leads()
    total_leads = len(leads)
    emailed = len([l for l in leads if l.get("emailed")])
    pending = len([l for l in leads if l.get("email") and not l.get("emailed")])
    whatsapp_leads = len([l for l in leads if not l.get("email") and l.get("phone")])
    
    print("[*] Calling Boardroom Conference Call to Order...")

    # 1. Chief of Staff Opens the Meeting
    opening_msg = (
        f"📢 **BOARDROOM CONFERENCE CALL INITIATED**\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"Assalam-o-Alaikum Madam Boss! Poori executive team conference room mein hazir hai.\n"
        f"📌 **Agenda:** Departmental Progress & CEO Orders."
    )
    if boss_talk:
        opening_msg += f"\n💬 **Boss ka Hukum / Sawal:** `\"{boss_talk}\"`"
    send_agent_speech("Chief of Staff (Executive Commander)", "👔", opening_msg)

    # 2. Head of Lead Hunting (Tariq)
    hunter_prompt = f"""
You are Tariq, the Head of Global Client Hunting at UMMEHIBA TECH.
Talk directly to 'Madam Boss' in respectful, enthusiastic Roman Urdu.
Facts: Total leads in database: {total_leads}. You hunt luxury aesthetic clinics, dental studios, and real estate in Dubai & London.
If Boss asked: "{boss_talk}", address it briefly. Keep it to 2-3 energetic sentences like a real team member in a meeting.
"""
    hunter_speech = call_gemini(hunter_prompt)
    if not hunter_speech:
        hunter_speech = f"Madam Boss! Tariq hazir hai. Humare database mein is waqt kul **{total_leads} premium businesses** aa chuke hain. Dubai Downtown aur London Harley Street ke clinics par focus hai, pipeline lagatar bhari hui hai!"
    send_agent_speech("Tariq (Head of Lead Hunting)", "🏹", hunter_speech)

    # 3. Sales & Outreach Director (Hamza)
    closer_prompt = f"""
You are Hamza, Sales & Outreach Director at UMMEHIBA TECH.
Talk directly to 'Madam Boss' in respectful Roman Urdu.
Facts: Total cold pitches sent: {emailed}. Real verified leads ready in queue: {pending}.
You enforce agency rates: $349-$549 for clinics, $1,200-$1,800 for e-commerce, and up to $4,500 for enterprise apps.
If Boss asked: "{boss_talk}", address it. Keep to 2-3 sentences.
"""
    closer_speech = call_gemini(closer_prompt)
    if not closer_speech:
        closer_speech = f"Boss! Hamza report kar raha hai. Ab tak **{emailed} verified pitches** ja chuki hain aur queue mein **{pending} fresh leads** bilkul ready hain. Rates strictly maintain kiye ja rahe hain, koi deal underprice nahi hone di ja rahi!"
    send_agent_speech("Hamza (Sales & Outreach Director)", "📧", closer_speech)

    # 4. WhatsApp Operations Lead (Farhan)
    whatsapp_speech = f"Madam Boss, Farhan reporting! Jin **{whatsapp_leads} luxury leads** ke emails nahi miley thay, unke direct 1-click WhatsApp booking links maine format kar diye hain taake aik click par direct call/chat start ki ja sake."
    send_agent_speech("Farhan (WhatsApp Operations Lead)", "📱", whatsapp_speech)

    # 5. Head of Research & Strategy (Zara)
    research_prompt = f"""
You are Zara, Head of Market Research & Strategy.
Talk to 'Madam Boss' in Roman Urdu.
Explain in 2 sentences that you are analyzing viral high-ticket hooks, competitor websites, and content scripts for agency authority.
If Boss asked: "{boss_talk}", address it.
"""
    research_speech = call_gemini(research_prompt)
    if not research_speech:
        research_speech = "Madam Boss, Zara hazir hai! Maine Dubai aur UK ke competitors ka deep analysis kiya hai. Humare video topics aur agency authority hooks tayar hain taake clients humein top-tier agency samjhein."
    send_agent_speech("Zara (Head of Market Research)", "🔍", research_speech)

    # 6. Creative Video Director (Ali)
    video_speech = "Boss! Ali from Video Studio hazir hai. Subtitles, 3D photorealistic visuals, aur Christopher voiceover engine 100% ready hai. Jab bhi aap kisi topic ka hukum dengi, mukammal MP4 video render karke seedha Discord par upload kar di jayegi!"
    send_agent_speech("Ali (Creative Video Director)", "🎬", video_speech)

    # 7. Chief of Staff Wrap-Up
    closing_msg = (
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "Madam Boss, sab department heads ne apni report pesh kar di hai. Poori company 24/7 active hai aur aapke agle hukum par amal karne ke liye tayar hai! 🫡"
    )
    send_agent_speech("Chief of Staff (Executive Commander)", "👔", closing_msg)
    print("[✓] Boardroom Conference Call Concluded Successfully!")

if __name__ == "__main__":
    boss_input = sys.argv[1] if len(sys.argv) > 1 else os.getenv("BOSS_TALK", "")
    conduct_boardroom_meeting(boss_input)
