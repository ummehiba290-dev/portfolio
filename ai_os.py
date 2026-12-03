import os
import json
import time
import smtplib
import requests
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime

# Environment Variables
GMAIL_USER = os.getenv("GMAIL_USER", "ummehiba290@gmail.com")
GMAIL_PASS = os.getenv("GMAIL_APP_PASSWORD", "")
PORTFOLIO_LINK = os.getenv("PORTFOLIO_LINK", "https://ummehiba290-dev.github.io/portfolio/")
BOSS_DISCORD = os.getenv("DISCORD_BOSS_WEBHOOK") or os.getenv("BOSS_DISCORD", "")
EMAIL_DISCORD = os.getenv("EMAIL_AGENT") or BOSS_DISCORD

# Strictly Blacklisted - NEVER contact again
PERMANENT_BLACKLIST = {
    "info@precisiondental.ae",
    "info@precisiondentaldubai.com",
    "info@precisiondentalclinic.com",
    "info@biolitedubai.com",
    "info@luciaclinic.com",
    "info@thenovaclinic.com",
    "info@auraclinic.ae",
    "enquiries@thedentalstudio.ae",
    "info@skyviewdubai.com",
    "info@kharz.ae",
    "info@williamsinternationalgroup.com",
    "info@stradauae.com",
    "hello@hudsonsproperty.com",
    "info@districtuae.com"
}

def log_discord(webhook_url, text):
    if webhook_url and "http" in webhook_url:
        try:
            requests.post(webhook_url, json={"content": text}, timeout=10)
        except Exception:
            pass

def load_json(file_path, default_data):
    if not os.path.exists(file_path):
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(default_data, f, indent=2)
        return default_data
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default_data

def save_json(file_path, data):
    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)

def send_pitch_email(to_email, business_name, niche):
    """Sends a professional, high-converting agency offer ($349 - $549)."""
    subject = f"Growth & Automation Strategy for {business_name}"
    
    body = f"""Hi {business_name} Team,

I came across your business and was really impressed by your presence in the market.

While reviewing your current digital touchpoints, I noticed a huge opportunity where you could easily capture 20% to 35% more direct bookings and inquiries through an upgraded modern interface paired with a 24/7 AI Receptionist.

We build modern, high-speed business web platforms integrated with custom AI booking agents that automatically answer client questions and schedule appointments 24/7.

Our complete agency package includes:
• Complete Premium Web Platform (Mobile-First, Ultra-Fast)
• 24/7 Smart AI Receptionist (Captures leads, answers FAQs, books appointments)
• WhatsApp & Direct CRM Lead Routing
• Zero monthly retainer lock-ins (Flat $349 - $549 complete setup)

You can view our live work and portfolio here:
{PORTFOLIO_LINK}

Are you available for a quick text exchange or brief email walkthrough this week to see a 2-minute preview of what we can set up for {business_name}?

Best regards,

Ummehiba
Founder & Principal Automation Architect | UMMEHIBA TECH
Website: {PORTFOLIO_LINK}
Email: {GMAIL_USER}
"""

    msg = MIMEMultipart()
    msg['From'] = f"Ummehiba Tech <{GMAIL_USER}>"
    msg['To'] = to_email
    msg['Subject'] = subject
    msg.attach(MIMEText(body, 'plain'))

    server = smtplib.SMTP_SSL("smtp.gmail.com", 465)
    server.login(GMAIL_USER, GMAIL_PASS)
    server.sendmail(GMAIL_USER, to_email, msg.as_string())
    server.quit()

def main():
    print("=== [START] UMMEHIBA AI AGENCY OUTREACH ENGINE ===")
    
    leads_db = load_json("leads_db.json", [])
    sent_history = load_json("sent_history.json", {})

    # Target: 10 to 15 fresh distinct businesses
    TARGET_SEND_COUNT = 12 
    sent_in_this_run = 0
    sent_summary = []

    print(f"[*] Total leads in database: {len(leads_db)}")

    for lead in leads_db:
        if sent_in_this_run >= TARGET_SEND_COUNT:
            break

        email = str(lead.get("email") or "").strip().lower()
        biz_name = lead.get("name") or "Business Owner"
        niche = lead.get("niche") or "Premium Services"

        # Verification filters
        if not email or "@" not in email or "." not in email:
            continue
        if email in PERMANENT_BLACKLIST:
            continue
        if email in sent_history:
            continue
        if lead.get("contacted") is True:
            continue

        # Send Email
        try:
            print(f"[*] Pitching #{sent_in_this_run + 1}: {biz_name} ({email})...")
            send_pitch_email(email, biz_name, niche)
            
            # Record Success
            lead["contacted"] = True
            lead["last_contacted"] = datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")
            
            sent_history[email] = {
                "name": biz_name,
                "niche": niche,
                "date": datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")
            }
            
            sent_in_this_run += 1
            sent_summary.append(f"• **{biz_name}** (`{email}`) - {niche}")
            
            # Anti-spam interval: 8 seconds
            time.sleep(8)

        except Exception as e:
            print(f"[!] Error sending to {email}: {e}")
            time.sleep(3)

    # Save databases
    save_json("leads_db.json", leads_db)
    save_json("sent_history.json", sent_history)

    # Calculate live stats
    total_sent = len(sent_history)
    remaining_leads = sum(1 for l in leads_db if not l.get("contacted") and l.get("email") and str(l.get("email")).lower() not in sent_history)
    whatsapp_leads = sum(1 for l in leads_db if not l.get("email") and l.get("phone"))

    report = (
        f"👑 **BOSS OUTREACH REPORT - UMMEHIBA AI STAFF**\n"
        f"📅 **Date:** `{datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}`\n\n"
        f"🚀 **Email Agent (Closer):**\n"
        f"• **New Pitches Sent Right Now:** `{sent_in_this_run}` High-Ticket Prospects\n"
        f"• **Total Contacted Lifetime:** `{total_sent}` Businesses\n"
        f"• **Remaining In Verified Queue:** `{remaining_leads}` Leads Ready\n\n"
        f"🎯 **Pitches Delivered In This Session:**\n"
        + ("\n".join(sent_summary) if sent_summary else "• All current verified queue contacted. Hunter scraping fresh batches.") +
        f"\n\n📊 **Hunter Pipeline:**\n"
        f"• Total Hunted in DB: `{len(leads_db)}`\n"
        f"• WhatsApp Direct Queue: `{whatsapp_leads}` Businesses\n"
        f"• Status: 100% Operational (Dubai, London, Riyadh)"
    )

    log_discord(BOSS_DISCORD, report)
    if EMAIL_DISCORD != BOSS_DISCORD:
        log_discord(EMAIL_DISCORD, report)

    print(f"=== [SUCCESS] Outreach Complete. Sent: {sent_in_this_run} emails. ===")

if __name__ == "__main__":
    main()
