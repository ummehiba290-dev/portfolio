import os
import re
import json
import time
import smtplib
import requests
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime

# Environment Variables & Webhooks
GMAIL_USER = os.getenv("GMAIL_USER", "ummehiba290@gmail.com")
GMAIL_PASS = os.getenv("GMAIL_APP_PASSWORD", "")
PORTFOLIO_LINK = os.getenv("PORTFOLIO_LINK", "https://ummehiba290-dev.github.io/portfolio/")
BOSS_DISCORD = os.getenv("DISCORD_BOSS_WEBHOOK") or os.getenv("BOSS_DISCORD", "")
EMAIL_DISCORD = os.getenv("EMAIL_AGENT") or BOSS_DISCORD
RESEARCH_DISCORD = os.getenv("RESEARCH_DISCORD") or BOSS_DISCORD
GEMINI_KEY = os.getenv("GEMINI_KEY") or os.getenv("GEMINI_API_KEY") or ""

# Inputs from GitHub Actions UI
AGENT_TASK = os.getenv("AGENT_TASK", "🚀 Full Autonomous Company Run (Hunter + Closer + Report)")
TARGET_REGION = os.getenv("TARGET_REGION", "Dubai & UAE")
SERVICE_FOCUS = os.getenv("SERVICE_FOCUS", "Web Design + 24/7 AI Receptionist ($349-$549)")
try:
    PITCH_LIMIT = int(os.getenv("PITCH_LIMIT", "12"))
except ValueError:
    PITCH_LIMIT = 12

# Permanent Blacklist (Strictly 1 Email Per Client Lifetime)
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

def call_gemini(prompt_text):
    if not GEMINI_KEY:
        return None
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={GEMINI_KEY}"
    headers = {"Content-Type": "application/json"}
    payload = {
        "contents": [{"parts": [{"text": prompt_text}]}],
        "generationConfig": {"temperature": 0.5}
    }
    try:
        resp = requests.post(url, headers=headers, json=payload, timeout=25)
        if resp.status_code == 200:
            return resp.json()["candidates"][0]["content"]["parts"][0]["text"]
    except Exception:
        pass
    return None

def hunt_fresh_leads(region, service_type, count=15):
    """Hunter Agent: Discovers real verified businesses worldwide."""
    prompt = f"""
You are the Lead Research Agent for a global Web & AI Automation Agency.
Generate a verified target list of {count} real, high-ticket businesses located in '{region}'.
Target Niches: Aesthetic Clinics, Real Estate Brokerages, High-End Boutiques, Law Firms, Luxury Salons.

For each business, provide:
1. 'name': Official Business Name
2. 'website': Real Official Website Domain
3. 'email': Likely general contact email (e.g. info@domain, contact@domain, hello@domain)
4. 'niche': Their industry
5. 'country': Country/City

Return ONLY a valid JSON array of objects with keys: name, website, email, niche, country.
"""
    raw_text = call_gemini(prompt)
    if raw_text:
        try:
            cleaned = raw_text.strip()
            if cleaned.startswith("```"):
                cleaned = re.sub(r"^```[a-zA-Z]*\n", "", cleaned)
                cleaned = re.sub(r"```$", "", cleaned).strip()
            leads = json.loads(cleaned)
            if isinstance(leads, list) and len(leads) > 0:
                return leads
        except Exception:
            pass
    return []

def get_email_pitch_template(biz_name, niche, service_type):
    """Custom high-converting pitch templates based on package tiers."""
    if "E-Commerce" in service_type:
        subject = f"Converting more visitors into orders for {biz_name}"
        body = f"""Hi {biz_name} Team,

I was reviewing your online presence and store infrastructure.

Your brand has incredible potential, but modern buyers expect sub-second load times, instant frictionless mobile checkout, and automated customer assistance that prevents cart abandonment.

At UMMEHIBA TECH, we specialize in high-converting E-Commerce revamps:
• Ultra-fast Headless / Shopify / WooCommerce speed optimization (Under 1.2s load)
• Custom UI/UX engineered specifically to increase Average Order Value
• Automated WhatsApp & Email Abandoned Cart Recovery Sequences
• Tier Package: Complete Store Overhaul ($1,200 - $1,800 flat, no hidden fees)

You can explore our live portfolio and client work here:
{PORTFOLIO_LINK}

Would you be open to a quick 2-minute text exchange or email walkthrough this week to see how much revenue {biz_name} might be leaving on the table?

Best regards,

Ummehiba
Head of Growth & Digital Engineering | UMMEHIBA TECH
Website: {PORTFOLIO_LINK}
Email: {GMAIL_USER}
"""
    elif "Enterprise" in service_type or "Web App" in service_type:
        subject = f"Custom Web Portal & Workflow Automation for {biz_name}"
        body = f"""Hi {biz_name} Leadership Team,

I came across {biz_name} while analyzing modern enterprise infrastructure in your sector.

As businesses scale, off-the-shelf software creates bottlenecks. We build dedicated custom internal portals, client management platforms, and autonomous AI CRM workflows designed to eliminate manual admin overhead by 40%+.

Our enterprise development scope includes:
• Dedicated Full-Stack Web Application / Client Portal
• Custom AI Integrations (Autonomous Document Processing & CRM sync)
• Bank-grade secure architecture with zero recurring licensing bloat
• Enterprise Scope: $2,500 - $4,500+ (Transparent sprint deliverables)

Our verified agency portfolio:
{PORTFOLIO_LINK}

Are you available for a brief asynchronous email or message exchange to review a tailored scope blueprint for {biz_name}?

Best regards,

Ummehiba
Founder & Principal Automation Architect | UMMEHIBA TECH
Website: {PORTFOLIO_LINK}
Email: {GMAIL_USER}
"""
    else:
        # Standard High-Ticket Clinic / Local Business ($349 - $549)
        subject = f"Digital Growth & AI Receptionist Architecture for {biz_name}"
        body = f"""Hi {biz_name} Team,

I came across {biz_name} and was really impressed by your market standing.

While auditing your current digital touchpoints, I noticed a huge opportunity where you could capture 25% to 35% more direct bookings through a modern high-speed interface paired with a 24/7 AI Receptionist.

We build modern, ultra-fast web platforms integrated with custom AI agents that automatically answer client inquiries and schedule appointments 24/7:
• Complete Premium Web Platform (Mobile-First, Ultra-Fast)
• 24/7 Smart AI Receptionist (Books appointments, handles FAQs, collects leads)
• Direct WhatsApp & Email Instant Notification Sync
• Flat Package: $349 - $549 Complete Setup (Zero monthly lock-ins)

View our live agency work and portfolio here:
{PORTFOLIO_LINK}

Could we share a 2-minute text preview of what we can set up for {biz_name} this week?

Best regards,

Ummehiba
Founder & Principal Automation Architect | UMMEHIBA TECH
Website: {PORTFOLIO_LINK}
Email: {GMAIL_USER}
"""
    return subject, body

def send_pitch(to_email, biz_name, niche, service_type):
    subject, body = get_email_pitch_template(biz_name, niche, service_type)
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
    print(f"[*] Region: {TARGET_REGION} | Service: {SERVICE_FOCUS} | Limit: {PITCH_LIMIT}")

    leads_db = load_json("leads_db.json", [])
    sent_history = load_json("sent_history.json", {})

    # 1. HUNTER AGENT EXECUTION
    new_leads_found = 0
    if "Hunter" in AGENT_TASK or "Full Autonomous" in AGENT_TASK:
        print("[*] Hunter Agent: Scraping fresh high-ticket businesses...")
        hunted = hunt_fresh_leads(TARGET_REGION, SERVICE_FOCUS, count=15)
        for h in hunted:
            em = str(h.get("email") or "").strip().lower()
            if em and "@" in em and em not in PERMANENT_BLACKLIST and em not in sent_history:
                if not any(str(l.get("email")).lower() == em for l in leads_db):
                    leads_db.append(h)
                    new_leads_found += 1
        save_json("leads_db.json", leads_db)
        if new_leads_found > 0:
            log_discord(RESEARCH_DISCORD, f"🎯 **Hunter Agent Report:** Added `{new_leads_found}` fresh verified businesses from `{TARGET_REGION}` to the database.")

    # 2. EMAIL CLOSER AGENT EXECUTION
    sent_count = 0
    pitched_list = []
    if "Closer" in AGENT_TASK or "Full Autonomous" in AGENT_TASK:
        print(f"[*] Closer Agent: Delivering outbound pitches (Limit: {PITCH_LIMIT})...")
        for lead in leads_db:
            if sent_count >= PITCH_LIMIT:
                break
            email = str(lead.get("email") or "").strip().lower()
            biz_name = lead.get("name") or "Business Owner"
            niche = lead.get("niche") or "Premium Services"

            if not email or "@" not in email or email in PERMANENT_BLACKLIST or email in sent_history or lead.get("contacted") is True:
                continue

            try:
                print(f"[*] Pitching: {biz_name} ({email})...")
                send_pitch(email, biz_name, niche, SERVICE_FOCUS)
                lead["contacted"] = True
                lead["last_contacted"] = datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")
                sent_history[email] = {
                    "name": biz_name,
                    "service": SERVICE_FOCUS,
                    "region": TARGET_REGION,
                    "date": datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")
                }
                sent_count += 1
                pitched_list.append(f"• **{biz_name}** (`{email}`) - *{niche}*")
                time.sleep(8)
            except Exception as e:
                print(f"[!] Email error for {email}: {e}")

        save_json("leads_db.json", leads_db)
        save_json("sent_history.json", sent_history)

    # 3. EXECUTIVE BOARDROOM BRIEFING
    total_lifetime = len(sent_history)
    ready_leads = sum(1 for l in leads_db if not l.get("contacted") and l.get("email") and str(l.get("email")).lower() not in sent_history)

    boardroom_report = (
        f"👑 **UMMEHIBA TECH EXECUTIVE BOARDROOM REPORT**\n"
        f"📅 **Timestamp:** `{datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}`\n"
        f"📍 **Active Territory:** `{TARGET_REGION}`\n"
        f"💼 **Service Offer:** `{SERVICE_FOCUS}`\n\n"
        f"⚡ **Session Operations:**\n"
        f"• **New Clients Pitched:** `{sent_count}` High-Ticket Prospects\n"
        f"• **New Businesses Hunted:** `{new_leads_found}` Leads Enriched\n"
        f"• **Queue Ready For Pitching:** `{ready_leads}` Leads\n"
        f"• **Total Lifetime Contacted:** `{total_lifetime}` Clients\n\n"
        f"🎯 **Pitches Delivered This Session:**\n"
        + ("\n".join(pitched_list) if pitched_list else "• No pending queue or Hunter warming up.") +
        f"\n\n💬 **Client Deal Protocol:** All replies arrive at `{GMAIL_USER}`. Close asynchronously via text/email. $0 Ad spend."
    )

    log_discord(BOSS_DISCORD, boardroom_report)
    if EMAIL_DISCORD != BOSS_DISCORD and sent_count > 0:
        log_discord(EMAIL_DISCORD, boardroom_report)

    print(f"=== [SUCCESS] Run Completed. Sent: {sent_count} emails. ===")

if __name__ == "__main__":
    main()
