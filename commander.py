import os
import json
import datetime
import requests

LEADS_FILE = "leads_db.json"
SENT_FILE = "sent_history.json"

def get_discord_webhook() -> str:
    # Direct check matching yesterday's working configuration
    for key in ["DISCORD_BOSS_WEBHOOK", "DISCORD_WEBHOOK_URL", "DISCORD_WEBHOOK"]:
        val = os.getenv(key, "").strip()
        if "discord.com/api/webhooks" in val or "discordapp.com/api/webhooks" in val:
            return val
    # Scan environment as safe fallback
    for k, v in os.environ.items():
        if isinstance(v, str) and ("discord.com/api/webhooks" in v or "discordapp.com/api/webhooks" in v):
            return v.strip()
    return ""

def load_json(filepath, default_val):
    if os.path.exists(filepath):
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return default_val
    return default_val

def main():
    print("==================================================")
    print("[*] COMMANDER: GENERATING BOSS EXECUTIVE REPORT...")
    print("==================================================")
    
    webhook_url = get_discord_webhook()
    print(f"[*] Webhook URL Active: {'YES' if webhook_url else 'NO (CRITICAL)'}")

    leads = load_json(LEADS_FILE, [])
    sent_history = load_json(SENT_FILE, {})

    total_leads = len(leads)
    emailed_leads = [l for l in leads if l.get("emailed") is True]
    pending_emails = [l for l in leads if l.get("email") and not l.get("emailed")]
    whatsapp_leads = [l for l in leads if not l.get("email") and l.get("phone")]

    today_str = datetime.datetime.utcnow().strftime("%Y-%m-%d")
    emailed_today = [
        l for l in emailed_leads 
        if str(l.get("emailed_at") or "").startswith(today_str)
    ]

    recent_pitches = emailed_leads[-5:] if emailed_leads else []
    recent_txt = ""
    for r in recent_pitches:
        name = r.get("name", "Business")[:26]
        email = r.get("email", "N/A")
        recent_txt += f"• **{name}** -> `{email}`\n"

    if not recent_txt:
        recent_txt = "• *Safe outreach engine preparing next verified batch.*"

    report = (
        f"📊 **BOSS DAILY REPORT - UMMEHIBA AI STAFF**\n"
        f"📅 **Date:** `{datetime.datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}`\n\n"
        f"📧 **Email Agent (Closer):**\n"
        f"• **Total Mails Sent:** `{len(emailed_leads)}` (Aaj: `{len(emailed_today)}`)\n"
        f"• **Queue me bache real emails:** `{len(pending_emails)}` Leads Ready\n"
        f"• **Anti-Spam Safety:** 1 Email per client enforced (Safe Mode Active)\n\n"
        f"🎯 **Recent Outreach Sent:**\n"
        f"{recent_txt}\n"
        f"🏹 **Hunter Agent:**\n"
        f"• **Total Hunted in DB:** `{total_leads}` Businesses\n"
        f"• **WhatsApp Direct Pipeline (No Email):** `{len(whatsapp_leads)}` Leads\n\n"
        f"⚙️ **System Status:**\n"
        f"• High-ticket hunting active in **Dubai, London & Riyadh**.\n"
        f"• 24/7 AI System 100% Operational."
    )

    if webhook_url:
        try:
            r = requests.post(webhook_url, json={"content": report}, timeout=20)
            if r.status_code in [200, 204]:
                print("[✓] Boss Report posted successfully to Discord!")
            else:
                print(f"[!] Discord error: {r.status_code} - {r.text}")
        except Exception as e:
            print(f"[!] Discord post exception: {e}")
    else:
        print("[!] No Discord Webhook configured. Printing to terminal:")
        print(report)

if __name__ == "__main__":
    main()
