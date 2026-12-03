import os
import re
import json
import time
import smtplib
import requests
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime

# Configurations
GMAIL_USER = os.getenv("GMAIL_USER", "ummehiba290@gmail.com")
GMAIL_PASS = os.getenv("GMAIL_APP_PASSWORD", "")
PORTFOLIO_LINK = os.getenv("PORTFOLIO_LINK", "https://ummehiba290-dev.github.io/portfolio/")
BOSS_DISCORD = os.getenv("DISCORD_BOSS_WEBHOOK") or os.getenv("BOSS_DISCORD", "")
EMAIL_DISCORD = os.getenv("EMAIL_AGENT") or BOSS_DISCORD
RESEARCH_DISCORD = os.getenv("RESEARCH_DISCORD") or BOSS_DISCORD
GEMINI_KEY = os.getenv("GEMINI_KEY") or os.getenv("GEMINI_API_KEY") or ""

AGENT_TASK = os.getenv("AGENT_TASK", "🚀 Full Autonomous Company Run")
TARGET_REGION = os.getenv("TARGET_REGION", "Dubai & UAE")
SERVICE_FOCUS = os.getenv("SERVICE_FOCUS", "Web Design + 24/7 AI Receptionist ($349-$549)")
try:
    PITCH_LIMIT = int(os.getenv("PITCH_LIMIT", "12"))
except ValueError:
    PITCH_LIMIT = 12

# Strict Anti-Spam Blacklist (Never Contact Twice)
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

def log_discord(webhook, text):
    if webhook and "http" in webhook:
        try:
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

def call_gemini(prompt):
    if not GEMINI_KEY:
        return None
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={GEMINI_KEY}"
    headers = {"Content-Type": "application/json"}
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.4}
    }
    try:
        r = requests.post(url, headers=headers, json=payload, timeout=25)
        if r.status_code == 200:
            return r.json()["candidates"][0]["content"]["parts"][0]["text"]
    except Exception:
        pass
    return None

def hunt_leads(region, count=15):
    """Scrapes verified businesses worldwide without third party fees."""
    prompt = f"""
You are the Lead Research Agent for a global Web & AI Agency.
Find {count} real, active high-ticket businesses in '{region}'.
Target: Aesthetic Clinics, Real Estate Firms, Law Offices, Luxury Salons.
Return a valid JSON array of objects with keys: name, website, email, niche, country.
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

def send_pitch_email(to_email, name, niche, service_type):
    """Dispatches high-converting asynchronous sales offers."""
    if "E-Commerce" in service_type:
        subject = f"Optimizing conversion rates & store speed for {name}"
        body = f"""Hi {name} Team,

I was reviewing your online presence and store infrastructure.

Your brand has incredible potential, but modern buyers expect sub-second load times, instant frictionless mobile checkout, and automated customer assistance that prevents cart abandonment.

At UMMEHIBA TECH, we build high-converting web stores:
• Ultra-fast Headless / Shopify / WooCommerce speed optimization (Under 1.2s load)
• Custom UI/UX engineered specifically to increase Average Order Value
• Automated WhatsApp & Email Abandoned Cart Recovery Sequences
• Tier Package: Complete Store Overhaul ($1,200 - $1,800 flat, zero recurring bloat)

Portfolio: {PORTFOLIO_LINK}

Are you available for a brief text exchange or email walkthrough this week?

Best regards,

Ummehiba
Head of Growth | UMMEHIBA TECH
Portfolio: {PORTFOLIO_LINK}
Email: {GMAIL_USER}
"""
    elif "Enterprise" in service_type or "Web App" in service_type:
        subject = f"Custom Client Portal & AI Workflow Architecture for {name}"
        body = f"""Hi {name} Leadership Team,

I came across {name} while analyzing enterprise digital efficiency in your market.

We engineer dedicated internal client management portals and autonomous AI CRM workflows designed to eliminate manual admin overhead by 40%+:
• Dedicated Full-Stack Web Application / Client Portal
• Custom AI Integrations (Autonomous Document Processing & CRM sync)
• Bank-grade secure architecture with zero licensing bloat
• Enterprise Scope: $2,500 - $4,500+ (Transparent sprint deliverables)

Agency Portfolio: {PORTFOLIO_LINK}

Could we share a 2-minute text blueprint for {name} this week?

Best regards,

Ummehiba
Founder & Principal Automation Architect | UMMEHIBA TECH
Portfolio: {PORTFOLIO_LINK}
Email: {GMAIL_USER}
"""
    else:
        # Standard High-Ticket Clinic / Local Business ($349 - $549)
        subject = f"Growth & 24/7 AI Receptionist Architecture for {name}"
        body = f"""Hi {name} Team,

I came across {name} and was really impressed by your presence in the market.

While reviewing your digital touchpoints, I noticed a huge opportunity where you could easily capture 25% to 35% more direct bookings through a modern high-speed interface paired with a 24/7 AI Receptionist.

We build modern, ultra-fast web platforms integrated with custom AI agents that automatically answer client questions and schedule appointments 24/7:
• Complete Premium Web Platform (Mobile-First, Ultra-Fast)
• 24/7 Smart AI Receptionist (Books appointments, handles FAQs, collects leads)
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

def main():
    print(f"=== [START] AGENCY OS: {AGENT_TASK} ===")
    leads_db = load_json("leads_db.json", [])
    sent_history = load_json("sent_history.json", {})

    new_hunted = 0
    if "Hunter" in AGENT_TASK or "Full Autonomous" in AGENT_TASK:
        print("[*] Hunter Agent: Searching fresh prospects...")
        leads = hunt_leads(TARGET_REGION, count=15)
        for l in leads:
            em = str(l.get("email") or "").strip().lower()
            if em and "@" in em and em not in PERMANENT_BLACKLIST and em not in sent_history:
                if not any(str(x.get("email")).lower() == em for x in leads_db):
                    leads_db.append(l)
                    new_hunted += 1
        save_json("leads_db.json", leads_db)
        if new_hunted > 0:
            log_discord(RESEARCH_DISCORD, f"🎯 **Hunter Agent:** Added `{new_hunted}` new verified businesses from `{TARGET_REGION}`.")

    sent_count = 0
    pitched_list = []
    if "Closer" in AGENT_TASK or "Full Autonomous" in AGENT_TASK:
        print(f"[*] Email Closer: Dispatching offers (Limit: {PITCH_LIMIT})...")
        for lead in leads_db:
            if sent_count >= PITCH_LIMIT:
                break
            em = str(lead.get("email") or "").strip().lower()
            nm = lead.get("name") or "Business Owner"
            nc = lead.get("niche") or "Premium Services"

            if not em or "@" not in em or em in PERMANENT_BLACKLIST or em in sent_history or lead.get("contacted") is True:
                continue

            try:
                print(f"[*] Pitching: {nm} ({em})...")
                send_pitch_email(em, nm, nc, SERVICE_FOCUS)
                lead["contacted"] = True
                lead["last_contacted"] = datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")
                sent_history[em] = {
                    "name": nm,
                    "service": SERVICE_FOCUS,
                    "region": TARGET_REGION,
                    "date": datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")
                }
                sent_count += 1
                pitched_list.append(f"• **{nm}** (`{em}`) - *{nc}*")
                time.sleep(8)
            except Exception as e:
                print(f"[!] Email error for {em}: {e}")

        save_json("leads_db.json", leads_db)
        save_json("sent_history.json", sent_history)

    # Executive Briefing
    total_contacted = len(sent_history)
    ready_leads = sum(1 for l in leads_db if not l.get("contacted") and l.get("email") and str(l.get("email")).lower() not in sent_history)

    report = (
        f"👑 **UMMEHIBA TECH EXECUTIVE BOARDROOM REPORT**\n"
        f"📅 **Date:** `{datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}`\n"
        f"📍 **Target Territory:** `{TARGET_REGION}`\n"
        f"💼 **Service Offer:** `{SERVICE_FOCUS}`\n\n"
        f"🚀 **Session Stats:**\n"
        f"• **Pitches Sent:** `{sent_count}` High-Ticket Prospects\n"
        f"• **Fresh Leads Hunted:** `{new_hunted}` Businesses\n"
        f"• **Queue Waiting:** `{ready_leads}` Leads Ready\n"
        f"• **Total Contacted Lifetime:** `{total_contacted}` Clients\n\n"
        f"🎯 **Pitched In This Run:**\n"
        + ("\n".join(pitched_list) if pitched_list else "• Hunter warming up / Queue cleared.") +
        f"\n\n💬 **Closing Protocol:** Asynchronous email/text only. Client replies route to `{GMAIL_USER}`."
    )

    log_discord(BOSS_DISCORD, report)
    if EMAIL_DISCORD != BOSS_DISCORD and sent_count > 0:
        log_discord(EMAIL_DISCORD, report)

    print(f"=== [SUCCESS] Outreach Complete. Sent: {sent_count} emails. ===")

if __name__ == "__main__":
    main()
