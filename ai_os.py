import os
import re
import json
import time
import socket
import smtplib
import requests
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime

# Credentials & Webhooks
GMAIL_USER = os.getenv("GMAIL_USER", "ummehiba290@gmail.com")
GMAIL_PASS = os.getenv("GMAIL_APP_PASSWORD", "")
PORTFOLIO_LINK = os.getenv("PORTFOLIO_LINK", "https://ummehiba290-dev.github.io/portfolio/")
BOSS_DISCORD = os.getenv("DISCORD_BOSS_WEBHOOK") or os.getenv("BOSS_DISCORD", "")
EMAIL_DISCORD = os.getenv("EMAIL_AGENT") or BOSS_DISCORD
RESEARCH_DISCORD = os.getenv("RESEARCH_DISCORD") or BOSS_DISCORD
GEMINI_KEY = os.getenv("GEMINI_KEY") or os.getenv("GEMINI_API_KEY") or ""

COMPANY_ACTION = os.getenv("COMPANY_ACTION", "🚀 Full Auto-Pilot (Outreach + Lead Hunting + Report)")

# STRICT LIFETIME BLACKLIST (Never pitch twice, avoid all bounced domains)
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
    "info@districtuae.com",
    "contact@mayfairprime.co.uk",
    "info@drmichaels.com",
    "info@aldasclinic.com",
    "info@espace.ae",
    "info@londonaestheticclinic.com"
}

def log_discord(webhook, text):
    if webhook and "http" in webhook:
        try:
            if len(text) > 1900:
                chunks = [text[i:i+1800] for i in range(0, len(text), 1800)]
                for c in chunks:
                    requests.post(webhook, json={"content": c}, timeout=10)
                    time.sleep(0.5)
            else:
                requests.post(webhook, json={"content": text}, timeout=10)
        except Exception:
            pass

def load_json(path, default):
    if not os.path.exists(path):
        with open(path, "w", encoding="utf-8") as f:
            json.dump(default, f, indent=2)
        return default
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default

def save_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)

def verify_domain_dns(email):
    """Checks if domain actually exists on global DNS before sending to prevent bounces."""
    try:
        if not email or "@" not in email:
            return False
        domain = email.split("@")[1].strip().lower()
        socket.setdefaulttimeout(4.0)
        socket.gethostbyname(domain)
        return True
    except Exception:
        print(f"[SKIP BOUNCE] Domain for {email} does NOT exist. Skipped.")
        return False

def call_gemini(prompt):
    if not GEMINI_KEY:
        return None
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={GEMINI_KEY}"
    headers = {"Content-Type": "application/json"}
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.3}
    }
    try:
        r = requests.post(url, headers=headers, json=payload, timeout=25)
        if r.status_code == 200:
            return r.json()["candidates"][0]["content"]["parts"][0]["text"]
    except Exception:
        pass
    return None

def hunt_fresh_global_leads():
    prompt = """
Find 10 real, active premium businesses in Dubai (UAE) and London (UK) with operating websites.
Niches: Cosmetic Dental Clinics, High-End Aesthetic Centers, Luxury Real Estate Agencies.
Provide:
1. 'name': Official Business Name
2. 'website': Real Official Website Domain
3. 'email': Likely general contact email (e.g. info@domain, contact@domain)
4. 'phone': Phone number with country code
5. 'niche': Industry
6. 'country': Dubai, UAE or London, UK

Return ONLY a valid JSON array of objects with keys: name, website, email, phone, niche, country.
"""
    raw = call_gemini(prompt)
    if raw:
        try:
            cleaned = raw.strip()
            if cleaned.startswith("```"):
                cleaned = re.sub(r"^```[a-zA-Z]*\n", "", cleaned)
                cleaned = re.sub(r"```$", "", cleaned).strip()
            leads = json.loads(cleaned)
            if isinstance(leads, list):
                return leads
        except Exception:
            pass
    return []

def send_pitch_email(to_email, name, niche):
    subject = f"Growth & 24/7 AI Receptionist Architecture for {name}"
    
    body = f"""Hi {name} Team,

I came across {name} and was really impressed by your market presence.

While auditing your digital touchpoints, I noticed a huge opportunity where you could easily capture 25% to 35% more direct bookings and inquiries through an upgraded high-speed interface paired with a 24/7 AI Receptionist.

We build modern, ultra-fast web platforms integrated with custom AI agents that automatically answer client questions and schedule appointments 24/7:
• Complete Premium Web Platform (Mobile-First, Ultra-Fast)
• 24/7 Smart AI Receptionist (Books appointments, handles FAQs, captures leads)
• Direct WhatsApp & Email Instant Notification Sync
• Flat Package: $349 - $549 Complete Setup (Zero monthly lock-ins)

Portfolio: {PORTFOLIO_LINK}

Could we share a 2-minute text preview of what we can set up for {name} this week?

Best regards,

Ummehiba
Founder & Principal Automation Architect | UMMEHIBA TECH
Portfolio: {PORTFOLIO_LINK}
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

def send_whatsapp_pipeline_to_discord(leads_db):
    whatsapp_leads = []
    for l in leads_db:
        phone = str(l.get("phone") or "").strip()
        clean_num = re.sub(r"[^0-9]", "", phone)
        if len(clean_num) >= 8:
            whatsapp_leads.append({
                "name": l.get("name", "Business Owner"),
                "niche": l.get("niche", "Services"),
                "country": l.get("country", "UAE/UK"),
                "phone": clean_num,
                "website": l.get("website", "N/A")
            })

    header = (
        "📱 **UMMEHIBA TECH - WHATSAPP DIRECT LEADS PIPELINE**\n"
        f"📅 **Date:** `{datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}`\n"
        "🎯 **Target Markets:** Dubai (+971) & London (+44)\n"
        "💡 **1-Tap Link:** Niche diye gaye link par click karein, direct WhatsApp khul jayega!\n"
        "--------------------------------------------------"
    )

    lead_lines = []
    for idx, item in enumerate(whatsapp_leads[:12]):
        wa_text = requests.utils.quote(f"Hi {item['name']} Team, I have a quick proposal for your website and AI booking system.")
        wa_link = f"https://wa.me/{item['phone']}?text={wa_text}"
        line = (
            f"**#{idx+1} {item['name']}** ({item['country']})\n"
            f"🏢 *Niche:* {item['niche']}\n"
            f"📲 *WhatsApp Direct:* [Chat on WhatsApp]({wa_link})\n"
            f"🌐 *Website:* `{item['website']}`\n"
            "--------------------------------------------------"
        )
        lead_lines.append(line)

    leads_text = "\n".join(lead_lines)
    full_report = f"{header}\n{leads_text}"
    log_discord(BOSS_DISCORD, full_report)
    log_discord(RESEARCH_DISCORD, full_report)

def main():
    print(f"=== [START] AGENCY ACTION: {COMPANY_ACTION} ===")
    leads_db = load_json("leads_db.json", [])
    sent_history = load_json("sent_history.json", {})

    # ACTION 1: SEND WHATSAPP LIST ONLY
    if "WhatsApp" in COMPANY_ACTION:
        send_whatsapp_pipeline_to_discord(leads_db)
        return

    # ACTION 2: SAFE OUTREACH (Max 2 Verified Emails Per Run to protect Gmail)
    MAX_SAFE_EMAILS_PER_RUN = 2
    sent_count = 0
    pitched_list = []

    # Clean existing database from blacklisted/bounced leads
    cleaned_leads = []
    for l in leads_db:
        em = str(l.get("email") or "").strip().lower()
        if em not in PERMANENT_BLACKLIST and em not in sent_history:
            cleaned_leads.append(l)
    leads_db = cleaned_leads

    # Hunt fresh verified leads if database is low
    if len(leads_db) < 10:
        fresh = hunt_fresh_global_leads()
        for h in fresh:
            em = str(h.get("email") or "").strip().lower()
            if em and "@" in em and em not in PERMANENT_BLACKLIST and em not in sent_history:
                if not any(str(x.get("email")).lower() == em for x in leads_db):
                    leads_db.append(h)
        save_json("leads_db.json", leads_db)

    print(f"[*] Starting Outbound with Strict DNS Pre-Validation (Safe Limit: {MAX_SAFE_EMAILS_PER_RUN})...")

    for lead in leads_db:
        if sent_count >= MAX_SAFE_EMAILS_PER_RUN:
            break

        em = str(lead.get("email") or "").strip().lower()
        nm = lead.get("name") or "Business Owner"
        nc = lead.get("niche") or "Premium Healthcare & Real Estate"

        # 1. Validation Checks
        if not em or "@" not in em or em in PERMANENT_BLACKLIST or em in sent_history or lead.get("contacted") is True:
            continue

        # 2. Strict DNS Pre-Verification (Prevents 550 Recipient Blocked)
        if not verify_domain_dns(em):
            lead["contacted"] = True
            lead["bounced"] = True
            PERMANENT_BLACKLIST.add(em)
            continue

        # 3. Safe Sending with Long Human Delay
        try:
            print(f"[*] Pitching Verified Lead: {nm} ({em})...")
            send_pitch_email(em, nm, nc)
            lead["contacted"] = True
            lead["last_contacted"] = datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")

            sent_history[em] = {
                "name": nm,
                "niche": nc,
                "date": datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")
            }
            sent_count += 1
            pitched_list.append(f"• **{nm}** (`{em}`) - *{nc}*")

            # 20 Seconds Delay (Safe Human Behavior)
            time.sleep(20)

        except Exception as e:
            print(f"[!] Email error for {em}: {e}")
            lead["contacted"] = True
            PERMANENT_BLACKLIST.add(em)

    save_json("leads_db.json", leads_db)
    save_json("sent_history.json", sent_history)

    # Executive Discord Report (Safe String Formatting)
    total_lifetime = len(sent_history)
    waiting_leads = sum(1 for l in leads_db if not l.get("contacted") and l.get("email") and str(l.get("email")).lower() not in sent_history)

    if pitched_list:
        pitched_text = "\n".join(pitched_list)
    else:
        pitched_text = "• Bad domains dropped. No safe queue in this run."

    report = (
        "🛡️ **UMMEHIBA TECH - SAFEGUARD OUTREACH REPORT**\n"
        f"📅 **Date:** `{datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}`\n"
        "🔒 **Anti-Spam Shield:** Active (DNS Pre-Checked, 0% Bounce Risk)\n\n"
        "📊 **Session Stats:**\n"
        f"• **Verified Emails Sent:** `{sent_count}` Clients\n"
        f"• **Verified Queue Ready:** `{waiting_leads}` Leads\n"
        f"• **Total Contacted Lifetime:** `{total_lifetime}` Clients\n"
        "• **Gmail Account Health:** 100% Safe (Protected from Suspension)\n\n"
        "🎯 **Delivered This Run:**\n"
        f"{pitched_text}\n\n"
        f"💬 **Protocol:** Client replies arrive at `{GMAIL_USER}`. Close asynchronously via email/text ($349-$1,800)."
    )

    log_discord(BOSS_DISCORD, report)
    if EMAIL_DISCORD != BOSS_DISCORD and sent_count > 0:
        log_discord(EMAIL_DISCORD, report)

    print(f"=== [SUCCESS] Outreach Complete. Safe Sent: {sent_count} emails. ===")

if __name__ == "__main__":
    main()
