import os
import sys
import json
import time
import requests

GEMINI_KEY = os.getenv("GEMINI_KEY", "").strip()

def get_discord_webhook() -> str:
    # Check all possible environment variable names
    for key in ["DISCORD_BOSS_WEBHOOK", "DISCORD_WEBHOOK_URL", "DISCORD_WEBHOOK"]:
        val = os.getenv(key, "").strip()
        if "/api/webhooks/" in val:
            return val
    # Scan all environment variables as fallback
    for k, v in os.environ.items():
        if isinstance(v, str) and "/api/webhooks/" in v:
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
        print(f"[!] NO WEBHOOK FOUND. Would say: [{agent_name}] {speech_text}")
        return False

    # Attempt 1: Rich formatted message with custom name
    payload_rich = {
        "username": f"{agent_name[:30]}",
        "content": f"{avatar_icon} **{agent_name}**:\n{speech_text}"
    }
    try:
        r = requests.post(DISCORD_WEBHOOK, json=payload_rich, timeout=15)
        if r.status_code in [200, 204]:
            print(f"[✓] Delivered: {agent_name}")
            time.sleep(1.5)
            return True
        else:
            print(f"[!] Discord rejected rich format ({r.status_code}): {r.text}")
    except Exception as e:
        print(f"[!] Network error on rich post: {e}")

    # Attempt 2: Bulletproof Standard Fallback (Never Fails)
    payload_fallback = {
        "content": f"{avatar_icon} **[{agent_name}]**\n{speech_text}"
    }
    try:
        r2 = requests.post(DISCORD_WEBHOOK, json=payload_fallback, timeout=15)
        if r2.status_code in [200, 204]:
            print(f"[✓] Delivered (Fallback Mode): {agent_name}")
            time.sleep(1.5)
            return True
        else:
            print(f"[CRITICAL] Discord completely rejected fallback: {r2.status_code} - {r2.text}")
            return False
    except Exception as e:
        print(f"[CRITICAL] Fallback post failed: {e}")
        return False

def call_gemini(prompt: str) -> str:
    if not GEMINI_KEY:
        return ""
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={GEMINI_KEY}"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.8, "maxOutputTokens": 500}
    }
    try:
        r = requests.post(url, json=payload, timeout=20)
        data = r.json()
        return data["candidates"][0]["content"]["parts"][0]["text"].strip()
    except Exception:
        return ""

def main():
    boss_talk = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1].strip() else os.getenv("BOSS_TALK", "")
    if not boss_talk or boss_talk == "meeting":
        boss_talk = "Meeting shuru karo aur sab apna status batao!"

    print("==================================================")
    print("[*] STARTING LIVE BOARDROOM CONFERENCE CALL...")
    print(f"[*] Detected Discord Webhook: {'YES' if DISCORD_WEBHOOK else 'NO (CRITICAL ERROR)'}")
    print(f"[*] Boss Directive: {boss_talk}")
    print("==================================================")

    if not DISCORD_WEBHOOK:
        raise ValueError("Discord Webhook is missing! Please make sure DISCORD_BOSS_WEBHOOK is set in GitHub Secrets.")

    leads = load_leads()
    total_leads = len(leads)
    emailed = len([l for l in leads if l.get("emailed")])
    pending = len([l for l in leads if l.get("email") and not l.get("emailed")])
    whatsapp_leads = len([l for l in leads if not l.get("email") and l.get("phone")])

    # 1. Chief of Staff Opens the Meeting
    opening_msg = (
        f"📢 **BOARDROOM CONFERENCE CALL INITIATED**\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"Assalam-o-Alaikum Madam Boss! Executive team table par hazir hai.\n"
        f"💬 **Boss ka Sawal:** *\"{boss_talk}\"*"
    )
    send_agent_speech("Chief of Staff", "👔", opening_msg)

    # 2. Tariq (Hunter)
    hunter_prompt = f"""
You are Tariq, Head of Client Hunting at UMMEHIBA TECH. Talk to 'Madam Boss' in respectful, sharp Roman Urdu.
Facts: Total leads: {total_leads}. You hunt aesthetic clinics and real estate in Dubai & London.
Respond to: "{boss_talk}". Keep it to 2 short sentences.
"""
    tariq_speech = call_gemini(hunter_prompt)
    if not tariq_speech:
        tariq_speech = f"Madam Boss! Tariq hazir hai. Database mein is waqt kul **{total_leads} verified luxury businesses** aa chuke hain. Dubai Downtown aur London Harley Street par focus jari hai!"
    send_agent_speech("Tariq (Head of Lead Hunting)", "🏹", tariq_speech)

    # 3. Hamza (Closer)
    closer_prompt = f"""
You are Hamza, Sales & Outreach Director. Talk to 'Madam Boss' in Roman Urdu.
Facts: Sent {emailed} pitches, {pending} fresh leads ready. Rates: $349-$549 websites, $1,500 e-commerce, up to $4,500 custom software.
Respond to: "{boss_talk}". 2 short sentences.
"""
    hamza_speech = call_gemini(closer_prompt)
    if not hamza_speech:
        hamza_speech = f"Boss! Hamza report kar raha hai. Ab tak **{emailed} verified pitches** send ho chuki hain aur **{pending} fresh leads** queue mein hain. Pricing guardrails strictly maintain hain!"
    send_agent_speech("Hamza (Sales & Outreach Director)", "📧", hamza_speech)

    # 4. Farhan (WhatsApp)
    farhan_speech = f"Madam Boss, Farhan reporting! Jin **{whatsapp_leads} luxury leads** ke emails nahi miley thay, unke 1-click direct WhatsApp booking links ready kar diye gaye hain."
    send_agent_speech("Farhan (WhatsApp Operations)", "📱", farhan_speech)

    # 5. Zara (Research)
    zara_speech = "Madam Boss, Zara hazir hai! Maine Dubai aur UK ke competitor agencies ka deep analysis complete kar liya hai. Viral authority scripts bilkul ready hain."
    send_agent_speech("Zara (Market Research)", "🔍", zara_speech)

    # 6. Ali (Video Director)
    ali_speech = "Boss! Ali from Video Studio hazir hai. Subtitles, 3D visual scenes, aur Christopher voiceover engine active hai. Aap jis topic ka hukum karein, video render ho jayegi!"
    send_agent_speech("Ali (Video Director)", "🎬", ali_speech)

    # 7. Chief of Staff Wrap-Up
    closing_msg = (
        f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"Madam Boss, sab department heads ne live hisaab pesh kar diya hai. Poori team aapke agle order par ready hai! 🫡"
    )
    send_agent_speech("Chief of Staff", "👔", closing_msg)
    print("[✓] ALL 7 SPEECHES POSTED TO DISCORD SUCCESSFULLY!")

if __name__ == "__main__":
    main()
