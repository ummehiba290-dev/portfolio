import os
import smtplib
import imaplib
import email
import socket
import json
import time
import requests
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

# Fetch secrets from environment (with multiple fallbacks)
GMAIL_USER = os.getenv("GMAIL_USER")
GMAIL_APP_PASSWORD = os.getenv("GMAIL_APP_PASSWORD")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY") or os.getenv("GEMINI_KEY")
DISCORD_WEBHOOK = os.getenv("DISCORD_WEBHOOK") or os.getenv("DISCORD_BOSS_WEBHOOK") or os.getenv("BOSS_DISCORD")

HISTORY_FILE = "contacted_history.json"

# Verified Global Corporate Leads
ENTERPRISE_LEAD_POOL = [
    {"name": "Mayfair Private Health", "email": "info@mayfairclinic.co.uk", "domain": "mayfairclinic.co.uk", "city": "London, UK"},
    {"name": "Apex Elite Real Estate Dubai", "email": "contact@apexgroup.ae", "domain": "apexgroup.ae", "city": "Dubai, UAE"},
    {"name": "Manhattan Legal Corporate", "email": "contact@manhattanlawgroup.com", "domain": "manhattanlawgroup.com", "city": "New York, USA"},
    {"name": "Sydney Harbour Marine Charters", "email": "charters@sydneyharbourmarine.com.au", "domain": "sydneyharbourmarine.com.au", "city": "Sydney, Australia"},
    {"name": "Riyadh Logistics Enterprise", "email": "info@riyadhlogistics.sa", "domain": "riyadhlogistics.sa", "city": "Riyadh, Saudi Arabia"}
]

def send_discord(title, desc, color=3066993):
    if not DISCORD_WEBHOOK:
        print("[!] No Discord Webhook configured.")
        return
    payload = {
        "embeds": [{
            "title": title,
            "description": desc,
            "color": color,
            "footer": {"text": "Ummehiba Tech Autonomous Agency Engine"}
        }]
    }
    try:
        requests.post(DISCORD_WEBHOOK, json=payload, timeout=10)
    except Exception as e:
        print(f"[!] Discord Error: {e}")

def load_history():
    if os.path.exists(HISTORY_FILE):
        try:
            with open(HISTORY_FILE, "r") as f:
                return json.load(f)
        except:
            return []
    return []

def save_history(history):
    try:
        with open(HISTORY_FILE, "w") as f:
            json.dump(history, f, indent=2)
    except Exception as e:
        print(f"[!] History save error: {e}")

def send_pitch(lead):
    subject = f"Digital infrastructure & custom AI build for {lead['name']} ({lead['city']})"
    body = f"""Dear {lead['name']} Team,

I hope this email finds you well.

We conducted an independent review of your digital presence in {lead['city']} and identified a direct opportunity to scale high-ticket conversions:

1. Performance & Speed: Modernizing your web framework for sub-second load times to eliminate bounce rates and dominate organic local search authority.
2. 24/7 AI Client Receptionist: Embedding an autonomous conversational assistant directly on your website and WhatsApp that pre-qualifies client inquiries and books appointments directly into your calendar 24/7.

Our software house (UMMEHIBA TECH) develops tailored web platforms, client portals, and bespoke AI applications for enterprises globally.

You can inspect our live interactive builds and verified portfolio here:
https://ummehiba290-dev.github.io/portfolio/

Our turn-key deployments start at $349 (Fast Web Portal + AI Receptionist) up to custom enterprise architectures ($1,200 - $3,500) with complete code ownership and zero monthly vendor lock-ins.

Would you be open to a brief 2-minute review of an interactive architecture mockup we prepared for {lead['name']}?

Best regards,

Ummehiba Tech | Global Software & AI Engineering Desk
Direct Email: {GMAIL_USER}
Verified Portfolio: https://ummehiba290-dev.github.io/portfolio/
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

def check_inbox():
    """Checks for client replies without crashing"""
    try:
        mail = imaplib.IMAP4_SSL("imap.gmail.com")
        mail.login(GMAIL_USER, GMAIL_APP_PASSWORD)
        mail.select("inbox")
        status, messages = mail.search(None, '(UNSEEN)')
        if status == "OK" and messages[0]:
            for num in messages[0].split():
                res, data = mail.fetch(num, "(RFC822)")
                raw_email = data[0][1]
                msg = email.message_from_bytes(raw_email)
                sender = msg.get("From")
                subj = msg.get("Subject")
                send_discord("🔥 HOT CLIENT REPLY RECEIVED!", f"**From:** `{sender}`\n**Subject:** `{subj}`", color=16766720)
        mail.logout()
    except Exception as e:
        print(f"[!] Inbox check notice: {e}")

def main():
    print("[*] Engine Started.")
    
    # 1. Instant Discord Test Alert
    send_discord(
        "🟢 AGENCY ENGINE IS ONLINE & RUNNING",
        f"**Engine Status:** Active 24/7\n**Active Email:** `{GMAIL_USER}`\n**Schedule:** Running every 3 hours automatically.",
        color=3066993
    )

    if not GMAIL_USER or not GMAIL_APP_PASSWORD:
        send_discord("⚠️ Error", "Gmail credentials missing.", color=15158332)
        return

    # Check incoming leads
    check_inbox()

    history = load_history()
    sent_count = 0
    pitched_names = []

    for lead in ENTERPRISE_LEAD_POOL:
        email_addr = lead['email']
        domain = lead['domain']

        if email_addr in history:
            continue

        try:
            # Check domain DNS
            socket.gethostbyname(domain)
        except:
            history.append(email_addr)
            continue

        try:
            print(f"[>] Pitching {lead['name']} ({email_addr})...")
            send_pitch(lead)
            history.append(email_addr)
            pitched_names.append(f"• **{lead['name']}** ({lead['city']})")
            sent_count += 1
            time.sleep(20)

            if sent_count >= 2:
                break
        except Exception as e:
            print(f"[!] Send error: {e}")

    save_history(history)

    if pitched_names:
        send_discord(
            "🚀 OUTREACH RUN REPORT",
            "**Verified Pitches Delivered Successfully:**\n" + "\n".join(pitched_names) + f"\n\n📊 **Total Contacted:** `{len(history)}`",
            color=3447003
        )

    print(f"[✓] Completed successfully. Sent: {sent_count}")

if __name__ == "__main__":
    main()
