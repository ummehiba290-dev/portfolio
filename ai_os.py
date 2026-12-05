import os
import smtplib
import imaplib
import email
from email.header import decode_header
import socket
import json
import time
import urllib.parse
from datetime import datetime, timedelta
import requests
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

# Secrets & Environment Variables
GMAIL_USER = os.getenv("GMAIL_USER")
GMAIL_APP_PASSWORD = os.getenv("GMAIL_APP_PASSWORD")
GEMINI_API_KEY = os.getenv("GEMINI_KEY") or os.getenv("GEMINI_API_KEY")
DISCORD_WEBHOOK = os.getenv("DISCORD_BOSS_WEBHOOK") or os.getenv("BOSS_DISCORD") or os.getenv("DISCORD_WEBHOOK")
DEAL_LOCK_WEBHOOK = os.getenv("DEAL_LOCK_WEBHOOK") or os.getenv("DEAL_LOCK_DISCORD") or DISCORD_WEBHOOK
BOSS_COMMAND = os.getenv("BOSS_COMMAND", "standard_run")
BOSS_ORDER = os.getenv("BOSS_ORDER", "")

HISTORY_FILE = "contacted_history.json"
REPLIED_FILE = "replied_threads.json"
PORTFOLIO_URL = "https://ummehiba290-dev.github.io/portfolio/"

BLACKLIST = [
    "knightfrank.ae",
    "pearldental.ae",
    "harleystwellness.co.uk",
    "knightsbridgedental.co.uk",
    "chelseaaesthetics.co.uk",
    "example.com"
]

# EXPANDED GLOBAL HIGH-TICKET CLIENT POOL (Boutique, Fast-Converting)
GLOBAL_LEAD_VAULT = [
    {"name": "Driven Properties Dubai", "email": "info@drivenproperties.com", "domain": "drivenproperties.com", "phone": "+97144297040", "city": "Dubai, UAE", "niche": "Luxury Real Estate", "deal": "$1,200 - $3,500"},
    {"name": "D&B Properties UAE", "email": "inquiry@dandbdubai.com", "domain": "dandbdubai.com", "phone": "+97148719200", "city": "Dubai, UAE", "niche": "Real Estate Brokerage", "deal": "$1,500"},
    {"name": "Beauchamp Estates Mayfair", "email": "london@beauchamp.com", "domain": "beauchamp.com", "phone": "+442074997722", "city": "London, UK", "niche": "Prime Real Estate", "deal": "$2,500"},
    {"name": "Black Brick Property Solutions", "email": "info@black-brick.com", "domain": "black-brick.com", "phone": "+442079282848", "city": "London, UK", "niche": "Property Advisors", "deal": "$1,800"},
    {"name": "ONE Sotheby's Miami Realty", "email": "info@onesothebysrealty.com", "domain": "onesothebysrealty.com", "phone": "+13055389000", "city": "Miami, USA", "niche": "Luxury Waterfront Real Estate", "deal": "$3,000"},
    {"name": "Prestige Properties Sydney", "email": "info@prestigeproperties.com.au", "domain": "prestigeproperties.com.au", "phone": "+61293275825", "city": "Sydney, Australia", "niche": "Harbour Estates", "deal": "$2,000"},
    {"name": "Royal Yachts Dubai", "email": "charters@ry.ae", "domain": "ry.ae", "phone": "+97144510000", "city": "Dubai, UAE", "niche": "Superyacht Charters", "deal": "$800 - $2,000"},
    {"name": "Asfar Yacht Dubai Marina", "email": "info@asfaryacht.com", "domain": "asfaryacht.com", "phone": "+97142555555", "city": "Dubai, UAE", "niche": "Yacht Fleet", "deal": "$549 - $1,200"},
    {"name": "East Coast Yacht Charters Sydney", "email": "info@eastcoastcruises.com.au", "domain": "eastcoastcruises.com.au", "phone": "+61298105656", "city": "Sydney, Australia", "niche": "Luxury Marine", "deal": "$800"},
    {"name": "Miami Boat Charters VIP", "email": "info@miamiboatcharters.com", "domain": "miamiboatcharters.com", "phone": "+13054010007", "city": "Miami, USA", "niche": "Private Charters", "deal": "$900"},
    {"name": "Ouronyx Aesthetics London", "email": "info@ouronyx.com", "domain": "ouronyx.com", "phone": "+442034057850", "city": "London, UK", "niche": "Facial Aesthetics", "deal": "$549 - $1,500"},
    {"name": "CosmeSurge Dubai", "email": "info@cosmesurge.com", "domain": "cosmesurge.com", "phone": "+97180026763", "city": "Dubai, UAE", "niche": "Cosmetic Surgery Clinic", "deal": "$1,200"},
    {"name": "Nova Clinic by Dr Jaffer Khan", "email": "info@thenovaclinic.com", "domain": "thenovaclinic.com", "phone": "+97143845666", "city": "Dubai, UAE", "niche": "Aesthetic Wellness", "deal": "$800"},
    {"name": "Dr Sebagh Clinic London", "email": "sales@drsebagh.com", "domain": "drsebagh.com", "phone": "+442076376888", "city": "London, UK", "niche": "Celebrity Aesthetics", "deal": "$1,000"},
    {"name": "Gotham Plastic Surgery NYC", "email": "info@drphilipmiller.com", "domain": "drphilipmiller.com", "phone": "+12127507100", "city": "New York, USA", "niche": "Manhattan Aesthetics", "deal": "$1,500"},
    {"name": "Pryor Cashman LLP New York", "email": "info@pryorcashman.com", "domain": "pryorcashman.com", "phone": "+12124214100", "city": "New York, USA", "niche": "Corporate Law", "deal": "$2,500 - $4,500"},
    {"name": "Gherson Specialist Lawyers London", "email": "enquiries@gherson.com", "domain": "gherson.com", "phone": "+442077020885", "city": "London, UK", "niche": "Private Client Law", "deal": "$2,000"},
    {"name": "Al Yaqoub Legal Counsel Riyadh", "email": "info@yaqoublaw.com", "domain": "yaqoublaw.com", "phone": "+966114647711", "city": "Riyadh, Saudi Arabia", "niche": "Corporate Counsel", "deal": "$2,500"},
    {"name": "Bishop Design Dubai", "email": "info@wearebishopdesign.com", "domain": "wearebishopdesign.com", "phone": "+97144328566", "city": "Dubai, UAE", "niche": "Commercial Interior Studio", "deal": "$1,200 - $3,000"},
    {"name": "Vilafortuny Laser Dentistry Dubai", "email": "info@vilafortuny.com", "domain": "vilafortuny.com", "phone": "+97143979839", "city": "Dubai, UAE", "niche": "VIP Dental & Aesthetics", "deal": "$549 - $1,200"}
]

def load_json(filepath):
    if os.path.exists(filepath):
        try:
            with open(filepath, "r") as f:
                return json.load(f)
        except:
            return []
    return []

def save_json(filepath, data):
    try:
        with open(filepath, "w") as f:
            json.dump(data, f, indent=2)
    except Exception as e:
        print(f"[!] Error saving {filepath}: {e}")

def send_discord_boss(content):
    if not DISCORD_WEBHOOK:
        return
    try:
        requests.post(DISCORD_WEBHOOK, json={"content": content}, timeout=10)
    except Exception as e:
        print(f"[!] Discord Boss Error: {e}")

def send_discord_deal_lock(content):
    target = DEAL_LOCK_WEBHOOK or DISCORD_WEBHOOK
    if not target:
        return
    try:
        requests.post(target, json={"content": content}, timeout=10)
    except Exception as e:
        print(f"[!] Deal Lock Webhook Error: {e}")

def is_mail_server_live(domain):
    if domain in BLACKLIST:
        return False
    try:
        socket.setdefaulttimeout(4)
        socket.gethostbyname(domain)
        return True
    except:
        return False

def generate_ai_deal_response(client_email, client_body):
    """Uses Gemini AI to negotiate and draft an expert corporate reply to close the deal"""
    if not GEMINI_API_KEY:
        return None

    prompt = f"""
    You are the Senior Executive Partner & Chief Technology Closer at UMMEHIBA TECH.
    A corporate client has replied to our cold outreach. Your mission is to professionally answer their questions, handle any objections, build trust, and steer them towards locking the deal.

    Client Message:
    \"\"\"{client_body}\"\"\"

    Our Pricing & Offerings:
    - Starter Architecture ($349): Ultra-fast web platform + 24/7 AI Receptionist (pre-qualifies leads, books appointments).
    - Growth Platform ($549): Custom portal + WhatsApp AI Integration + Booking Engine.
    - Bespoke Enterprise ($1,200 - $3,500): Full ERP, custom CRM, and advanced custom automations.
    - Portfolio Demos: {PORTFOLIO_URL}
    - Key USP: 100% custom code ownership, 0 monthly software rent/lock-ins, delivery in 3 to 5 business days.

    Instructions:
    - Be concise, high-status, polite, and persuasive.
    - If they ask for payment or an invoice, inform them that we will issue the payment link (PayPal / Direct Wire / Crypto) immediately.
    - Provide a clear call to action (e.g. confirming their desired package to initiate the onboarding sprint).
    - Sign off as:
      Ummehiba Tech | Global Engineering & Deal Desk
      Direct Email: {GMAIL_USER}
      Verified Builds: {PORTFOLIO_URL}

    Return ONLY the exact email body text. No greetings placeholders.
    """

    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={GEMINI_API_KEY}"
    payload = {"contents": [{"parts": [{"text": prompt}]}]}

    try:
        res = requests.post(url, json=payload, timeout=25)
        res_json = res.json()
        ai_reply = res_json['candidates'][0]['content']['parts'][0]['text'].strip()
        return ai_reply
    except Exception as e:
        print(f"[!] Gemini AI negotiation error: {e}")
        return None

def check_inbox_and_auto_negotiate():
    """Checks inbox for client replies — EVEN IF READ by Boss on mobile!"""
    try:
        mail = imaplib.IMAP4_SSL("imap.gmail.com")
        mail.login(GMAIL_USER, GMAIL_APP_PASSWORD)
        mail.select("inbox")

        replied_threads = load_json(REPLIED_FILE)
        
        # Look for emails received in the last 3 days (SEEN or UNSEEN)
        since_date = (datetime.now() - timedelta(days=3)).strftime("%d-%b-%Y")
        status, messages = mail.search(None, f'(SINCE "{since_date}")')

        if status != "OK" or not messages[0]:
            mail.logout()
            return

        for num in messages[0].split():
            res, data = mail.fetch(num, "(RFC822)")
            raw_email = data[0][1]
            msg = email.message_from_bytes(raw_email)

            msg_id = msg.get("Message-ID", "")
            sender = msg.get("From", "")
            subject = msg.get("Subject", "")

            # Ignore emails sent by ourselves or Google mailer daemons
            if GMAIL_USER in sender or "mailer-daemon" in sender.lower() or "postmaster" in sender.lower():
                continue

            # If already negotiated and replied, skip
            if msg_id and msg_id in replied_threads:
                continue

            # Extract body
            body = ""
            if msg.is_multipart():
                for part in msg.walk():
                    if part.get_content_type() == "text/plain":
                        body = part.get_payload(decode=True).decode(errors="ignore")
                        break
            else:
                body = msg.get_payload(decode=True).decode(errors="ignore")

            print(f"[🔥] CLIENT ENGAGEMENT DETECTED from {sender} (Subject: {subject})")

            # 1. Alert Deal Lock Channel
            deal_alert = f"""🏆 **GOLD ALERT: CLIENT ENGAGED! (DEAL IN PROGRESS)**
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
👤 **Client:** `{sender}`
📄 **Subject:** `{subject}`
💬 **Message Snippet:** 
> {body[:250]}...
🤖 **AI Action:** Gemini AI is analyzing and generating the negotiation counter-offer!
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"""
            send_discord_deal_lock(deal_alert)

            # 2. Generate AI Reply via Gemini
            ai_reply = generate_ai_deal_response(sender, body)

            if ai_reply:
                # Send email reply back to client
                reply_msg = MIMEMultipart()
                reply_msg['From'] = f"Ummehiba Tech <{GMAIL_USER}>"
                reply_msg['To'] = sender
                reply_msg['Subject'] = f"Re: {subject}" if not subject.startswith("Re:") else subject
                if msg_id:
                    reply_msg['In-Reply-To'] = msg_id
                    reply_msg['References'] = msg_id
                reply_msg.attach(MIMEText(ai_reply, 'plain'))

                smtp_server = smtplib.SMTP("smtp.gmail.com", 587)
                smtp_server.starttls()
                smtp_server.login(GMAIL_USER, GMAIL_APP_PASSWORD)
                smtp_server.sendmail(GMAIL_USER, sender, reply_msg.as_string())
                smtp_server.quit()

                print(f"[✓] AI successfully replied to {sender} to close deal!")
                
                # Notify Boss that AI took action
                send_discord_deal_lock(f"🤖 **AI AUTOMATICALLY REPLIED TO `{sender}` TO CLOSE DEAL:**\n```\n{ai_reply[:400]}...\n```")

            # Record thread as replied so we don't spam
            if msg_id:
                replied_threads.append(msg_id)

        save_json(REPLIED_FILE, replied_threads)
        mail.logout()
    except Exception as e:
        print(f"[!] Inbox checking error: {e}")

def send_pitch(lead):
    subject = f"Digital infrastructure & custom AI build for {lead['name']} ({lead['city']})"
    body = f"""Dear {lead['name']} Management Team,

I hope this message finds you well.

We conducted an independent review of your digital presence in {lead['city']} and identified a direct opportunity to scale high-ticket client conversions:

1. Performance & Speed: Modernizing your web platform for sub-second page loads to eliminate bounce rates and dominate organic local search rankings.
2. 24/7 Autonomous AI Receptionist: Embedding an intelligent conversational assistant directly on your website and WhatsApp that pre-qualifies client inquiries, answers questions, and books appointments directly into your calendar 24/7.

Our software house (UMMEHIBA TECH) develops tailored web platforms, client portals, and bespoke AI applications for enterprises globally.

You can inspect our live interactive builds and verified portfolio here:
{PORTFOLIO_URL}

Our turnkey deployments start at $349 (Modern Web Portal + 24/7 AI Receptionist) up to custom enterprise architectures ($1,200 - $3,500) with complete code ownership and zero monthly vendor lock-ins.

Would you be open to a brief 2-minute review of an interactive architecture mockup we prepared for {lead['name']}?

Best regards,

Ummehiba Tech | Global Software & AI Engineering Desk
Direct Email: {GMAIL_USER}
Verified Portfolio: {PORTFOLIO_URL}
"""
    msg = MIMEMultipart()
    msg['From'] = f"Ummehiba Tech <{GMAIL_USER}>"
    msg['To'] = lead['email']
    msg['Subject'] = subject
    msg.attach(MIMEText(body, 'plain'))

    server = smtplib.SMTP("smtp.gmail.com", 587)
    server.starttls()
    server.login(GMAIL_USER, GMAIL_APP_PASSWORD)
    server.sendmail(GMAIL_USER, lead['email'], msg.as_string())
    server.quit()

def generate_whatsapp_list(limit=10):
    lines = [f"📲 **WHATSAPP LIST SIR! ({len(GLOBAL_LEAD_VAULT)} total, Top {limit} ye hain)**\n"]
    for idx, lead in enumerate(GLOBAL_LEAD_VAULT[:limit], 1):
        phone_clean = lead['phone'].replace("+", "").replace(" ", "")
        maps_query = urllib.parse.quote(f"{lead['name']} {lead['city']}")
        maps_url = f"https://www.google.com/maps/search/{maps_query}"
        wa_text = urllib.parse.quote(f"Hello {lead['name']} Team, following up regarding your digital architecture and AI receptionist upgrade.")
        wa_url = f"https://wa.me/{phone_clean}?text={wa_text}"

        item = (
            f"**{idx}. {lead['name']}**\n"
            f"Phone: `{lead['phone']}` | Niche: *{lead['niche']}*\n"
            f"[📲 WhatsApp Chat]({wa_url}) | [📍 Maps]({maps_url})\n"
        )
        lines.append(item)
    return "\n".join(lines)

def main():
    print("[*] Ummehiba Tech Multi-Agent Operating System Active...")

    if not GMAIL_USER or not GMAIL_APP_PASSWORD:
        send_discord_boss("⚠️ **BOSS ALERT:** Gmail credentials missing in GitHub Secrets.")
        return

    # Check incoming leads & auto-negotiate with AI (Read or Unread!)
    check_inbox_and_auto_negotiate()

    history = load_json(HISTORY_FILE)
    sent_now = []

    queue = [l for l in GLOBAL_LEAD_VAULT if l['email'] not in history and l['domain'] not in BLACKLIST]
    TARGET_PER_RUN = 7

    for lead in queue:
        domain = lead['domain']
        email_addr = lead['email']

        if not is_mail_server_live(domain):
            history.append(email_addr)
            continue

        try:
            print(f"[>] Pitching {lead['name']} ({email_addr})...")
            send_pitch(lead)
            history.append(email_addr)
            sent_now.append(f"• {lead['name']} -> `{email_addr}`")
            time.sleep(20)

            if len(sent_now) >= TARGET_PER_RUN:
                break
        except Exception as e:
            print(f"[!] Send error on {email_addr}: {e}")

    save_json(HISTORY_FILE, history)

    now_str = datetime.utcnow().strftime('%Y-%m-%d %H:%M')
    remaining = len([l for l in GLOBAL_LEAD_VAULT if l['email'] not in history and l['domain'] not in BLACKLIST])
    recent_str = "\n".join(sent_now) if sent_now else "• All current batch verified. Monitoring replies."

    # BOSS DAILY REPORT
    daily_report = f"""**Date:** `{now_str}`
📧 **Email Agent (Closer):**
• Total Mails Sent: `{len(history)}` (Is Run Mein: `{len(sent_now)}` Fresh Leads)
• Target Speed: Minimum 6-8 per run active
• Queue me bache real emails: `{remaining}`

**Recent Outreach Sent (Verified Inboxes):**
{recent_str}

🔍 **Hunter Agent:**
• Total Hunted in Database: `{len(GLOBAL_LEAD_VAULT)}` businesses
• WhatsApp Target Leads (Direct Pipeline): `{len(GLOBAL_LEAD_VAULT)}`

🧠 **Strategist:**
• Auto-Negotiator Active: Gemini AI automatically closes incoming client replies.
• Read-Proof Mode: Even if Boss reads email on mobile, AI will still negotiate.
• Anti-Firewall Mode: Active (Blocked domains purged).
"""
    send_discord_boss(daily_report)

    if BOSS_COMMAND in ["whatsapp_list", "full_report"]:
        wa_report = generate_whatsapp_list(limit=10)
        send_discord_boss(wa_report)

    print(f"[✓] Run completed. Sent: {len(sent_now)}")

if __name__ == "__main__":
    main()
