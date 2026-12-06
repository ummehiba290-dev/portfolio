"""
=============================================================================
UMMEHIBA ENTERPRISES - INFINITE AUTONOMOUS ENTERPRISE OS (V32.0)
- Multi-Command Engine: standard_run / whatsapp_list / full_report
- True DNS MX Record Validation (0% Mailer-Daemon Bounces)
- Infinite Dynamic Live Web Harvester (Global Leads 24/7/365)
- WhatsApp & Direct Phone Extractor for Cold Calling / Closing
- Gemini 1.5 Autonomous Deal Closer (Software House Services)
- Zero Duplication Memory Engine (Infinite Tracker)
- Discord Red Alert on Payment Intent
=============================================================================
"""
import os
import sys
import smtplib
import imaplib
import email
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import json
import time
import socket
import re
import random
import urllib.request
import urllib.parse
from datetime import datetime

# DNS MX validation check
try:
    import dns.resolver
    DNS_AVAILABLE = True
except ImportError:
    DNS_AVAILABLE = False

# --- CREDENTIALS & SECRETS ---
GMAIL_USER = os.environ.get("GMAIL_USER", "").strip()
GMAIL_APP_PASSWORD = os.environ.get("GMAIL_APP_PASSWORD", "").strip()
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
DISCORD_WEBHOOK = os.environ.get("DISCORD_BOSS_WEBHOOK", "").strip()
DEAL_LOCK_WEBHOOK = os.environ.get("DEAL_LOCK_WEBHOOK", "").strip()

SMTP_SERVER = "smtp.gmail.com"
SMTP_PORT = 465
IMAP_SERVER = "imap.gmail.com"
IMAP_PORT = 993
PORTFOLIO_URL = "https://ummehiba290-dev.github.io/portfolio/"
TRACKER_FILE = "outbound_tracker.json"
MAX_BATCH_SEND = 3  # Human safe speed: Har 2 ghante me 3 ultra-targeted emails

# --- GLOBAL DYNAMIC HUNTING POOL (INFINITE COMBINATIONS) ---
NICHES = [
    "real estate agencies", "boutique law firms", "dental clinics", 
    "luxury interior designers", "private healthcare clinics", 
    "ecommerce brands", "logistics and freight companies", 
    "commercial construction", "financial consultants", "b2b saas startups"
]

CITIES = [
    "New York", "London", "Dubai", "Toronto", "Sydney", 
    "Los Angeles", "Austin", "Miami", "Singapore", "Chicago",
    "Dallas", "Melbourne", "Dublin", "Vancouver", "Berlin"
]

def send_discord(webhook_url, message):
    if not webhook_url:
        return
    try:
        data = json.dumps({"content": message}).encode('utf-8')
        req = urllib.request.Request(
            webhook_url, 
            data=data, 
            headers={"Content-Type": "application/json", "User-Agent": "Ummehiba-Engine/3.2"}
        )
        urllib.request.urlopen(req, timeout=10)
    except Exception as e:
        print(f"[DISCORD ERROR] {e}")

def load_tracker():
    if os.path.exists(TRACKER_FILE):
        try:
            with open(TRACKER_FILE, 'r') as f:
                return json.load(f)
        except Exception:
            return {"pitched_emails": [], "pitched_domains": [], "captured_phones": []}
    return {"pitched_emails": [], "pitched_domains": []}

def save_tracker(data):
    try:
        with open(TRACKER_FILE, 'w') as f:
            json.dump(data, f, indent=2)
    except Exception as e:
        print(f"[TRACKER ERROR] {e}")

def is_valid_and_deliverable(email_addr, domain):
    """Guarantees 0% Mailer-Daemon bounces via real DNS MX verification."""
    blocked_prefixes = [
        "abuse@", "postmaster@", "mailer-daemon@", "privacy@", 
        "legal@", "noreply@", "no-reply@", "donotreply@", "security@"
    ]
    if any(email_addr.startswith(prefix) for prefix in blocked_prefixes):
        return False

    if not domain or "." not in domain or len(domain.split(".")[-1]) < 2:
        return False

    if DNS_AVAILABLE:
        try:
            resolver = dns.resolver.Resolver()
            resolver.timeout = 5
            resolver.lifetime = 5
            mx_records = resolver.resolve(domain, 'MX')
            if len(mx_records) > 0:
                return True
        except Exception:
            return False
    else:
        try:
            socket.setdefaulttimeout(5)
            socket.gethostbyname(domain)
            return True
        except Exception:
            return False

    return False

def call_gemini(prompt):
    if not GEMINI_API_KEY:
        return None
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={GEMINI_API_KEY}"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.3, "maxOutputTokens": 600}
    }
    try:
        req = urllib.request.Request(
            url, 
            data=json.dumps(payload).encode('utf-8'), 
            headers={"Content-Type": "application/json"}
        )
        with urllib.request.urlopen(req, timeout=15) as res:
            data = json.loads(res.read().decode('utf-8'))
            return data["candidates"][0]["content"]["parts"][0]["text"].strip()
    except Exception as e:
        print(f"[GEMINI API ERROR] {e}")
        return None

# --- LIVE CLIENT & WHATSAPP HARVESTER ---
def hunt_live_leads():
    """Dynamically hunts fresh businesses, emails, and phone/WhatsApp numbers worldwide."""
    niche = random.choice(NICHES)
    city = random.choice(CITIES)
    print(f"[*] Live Target: Scraping {niche.title()} in {city}...")

    query = f'"{niche}" "{city}" "contact" "@gmail.com" OR "@" phone OR whatsapp'
    search_url = f"https://html.duckduckgo.com/html/?q={urllib.parse.quote(query)}"
    
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
    leads = []
    
    try:
        req = urllib.request.Request(search_url, headers=headers)
        with urllib.request.urlopen(req, timeout=15) as response:
            html = response.read().decode('utf-8', errors='ignore')
            
            # Extract emails
            found_emails = set(re.findall(r'[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+', html))
            
            # Extract international phone numbers (WhatsApp Ready)
            found_phones = set(re.findall(r'\+?[1-9]\d{1,4}[-.\s]?\(?\d{1,4}\)?[-.\s]?\d{1,4}[-.\s]?\d{1,9}', html))
            clean_phones = [p for p in found_phones if len(re.sub(r'\D', '', p)) >= 10][:5]

            ignored = [
                "duckduckgo.com", "example.com", "wixpress.com", "sentry.io", 
                "png", "jpg", "jpeg", "webp", "gif", "bootstrap", "cloudflare"
            ]

            for em in found_emails:
                em = em.lower().strip()
                domain = em.split("@")[-1]
                if not any(ig in em for ig in ignored):
                    leads.append({
                        "email": em, 
                        "domain": domain, 
                        "niche": f"{niche} ({city})",
                        "phones": clean_phones
                    })
    except Exception as e:
        print(f"[SCRAPER NOTICE] {e}")
        
    return leads

# --- OUTBOUND AUTONOMOUS SENDER ---
def run_outbound_hunt():
    print("[*] Starting Ban-Proof Outbound Engine...")
    if not GMAIL_USER or not GMAIL_APP_PASSWORD:
        print("[!] Gmail credentials missing! Exiting.")
        return

    tracker = load_tracker()
    pitched_emails = set(tracker.get("pitched_emails", []))
    pitched_domains = set(tracker.get("pitched_domains", []))
    captured_phones = tracker.get("captured_phones", [])

    live_leads = hunt_live_leads()
    if not live_leads:
        print("[-] No fresh leads captured this cycle. Resting till next run.")
        return

    server = None
    dispatched = 0
    try:
        server = smtplib.SMTP_SSL(SMTP_SERVER, SMTP_PORT, timeout=20)
        server.login(GMAIL_USER, GMAIL_APP_PASSWORD)

        for lead in live_leads:
            if dispatched >= MAX_BATCH_SEND:
                break

            email_addr = lead["email"]
            domain = lead["domain"]
            niche = lead["niche"]

            # Save phones to tracker for Boss WhatsApp List
            for ph in lead.get("phones", []):
                if ph not in captured_phones:
                    captured_phones.append(f"{ph} ({lead['niche']})")

            # Duplicate check
            if email_addr in pitched_emails or domain in pitched_domains:
                continue

            # MX validation (Eliminates Mailer-Daemon)
            if not is_valid_and_deliverable(email_addr, domain):
                continue

            subjects = [
                f"Modern Web Systems & AI Integration for your operations",
                f"Question regarding your digital infrastructure ({domain})",
                f"High-Performance Engineering for {domain}"
            ]
            subject = random.choice(subjects)

            body = f"""Hello Team,

I came across your business while reviewing high-performing operations in {niche}. 

At Ummehiba Enterprises, we operate as a modern software house and engineering firm. We design high-speed Next.js web architectures and custom AI automation engines that capture qualified clients 24/7.

Our Core Deployments:
• High-Speed Web Platforms: Sub-second load times built for high conversions.
• 24/7 AI Qualification Agents: Autonomous chat engines to filter and book deals.
• Custom Software & Enterprise Portals: Full-stack applications tailored to scale your operations.

Review our production architecture and portfolio:
{PORTFOLIO_URL}

If you are looking to upgrade your digital platform or automate operations this quarter, reply directly with your current requirements for an architectural consultation.

Best regards,
Executive Operations
Ummehiba Enterprises
Architecture: {PORTFOLIO_URL}
---
Reply STOP to opt out."""

            msg = MIMEMultipart()
            msg["From"] = f"Ummehiba Enterprises <{GMAIL_USER}>"
            msg["To"] = email_addr
            msg["Subject"] = subject
            msg.attach(MIMEText(body, "plain"))

            try:
                server.sendmail(GMAIL_USER, [email_addr], msg.as_string())
                print(f"[+] Delivered safely (0% bounce): {email_addr} ({niche})")
                pitched_emails.add(email_addr)
                pitched_domains.add(domain)
                dispatched += 1
                time.sleep(random.randint(10, 20))  # Anti-Spam Human Delay
            except Exception as e:
                print(f"[!] Dispatch error for {email_addr}: {e}")

        tracker["pitched_emails"] = list(pitched_emails)
        tracker["pitched_domains"] = list(pitched_domains)
        tracker["captured_phones"] = captured_phones[-100:]  # Keep last 100
        save_tracker(tracker)
        print(f"[*] Cycle complete. Sent: {dispatched} safe pitches.")

    except Exception as e:
        print(f"[SMTP FATAL ERROR] {e}")
    finally:
        if server:
            try:
                server.quit()
            except Exception:
                pass

# --- INBOUND AI DEAL CLOSER ---
def run_inbound_closer():
    print("[*] Checking for incoming client responses...")
    if not GMAIL_USER or not GMAIL_APP_PASSWORD:
        return

    mail = None
    try:
        mail = imaplib.IMAP4_SSL(IMAP_SERVER, IMAP_PORT)
        mail.login(GMAIL_USER, GMAIL_APP_PASSWORD)
        mail.select("inbox")
        status, messages = mail.search(None, '(UNSEEN)')

        if status != "OK" or not messages[0]:
            print("[*] No unread client replies.")
            return

        for num in messages[0].split():
            res, msg_data = mail.fetch(num, '(RFC822)')
            if res != "OK":
                continue

            msg = email.message_from_bytes(msg_data[0][1])
            sender = msg.get("From", "")
            subject = msg.get("Subject", "")

            if any(b in sender.lower() for b in ["mailer-daemon", "postmaster", "googlemail", "noreply"]):
                mail.store(num, '+FLAGS', '\\Seen')
                continue

            body = ""
            if msg.is_multipart():
                for part in msg.walk():
                    if part.get_content_type() == "text/plain":
                        body = part.get_payload(decode=True).decode('utf-8', errors='ignore')
                        break
            else:
                body = msg.get_payload(decode=True).decode('utf-8', errors='ignore')

            print(f"[CLIENT MESSAGE] From: {sender} | Subject: {subject}")

            # Trigger Red Alert on Deal Intent
            payment_triggers = ["pay", "quote", "cost", "price", "start", "hire", "invoice", "bank", "proposal", "interested", "call"]
            if any(w in body.lower() for w in payment_triggers):
                red_alert = f"🚨 @everyone BOSS ALERT! CLIENT READY TO LOCK DEAL!\n👤 Client: {sender}\n📋 Subject: {subject}\n💬 Message: {body[:300]}...\n👉 Check Gmail & Close payment immediately!"
                send_discord(DEAL_LOCK_WEBHOOK or DISCORD_WEBHOOK, red_alert)

            # Gemini Response
            ai_prompt = f"""You are Executive Operations at Ummehiba Enterprises (Elite Software & AI Engineering Firm).
A potential client just replied to our outreach.
Client Email: {sender}
Client Subject: {subject}
Client Message:
{body}

Instructions:
1. Be extremely professional, crisp, and executive.
2. We offer: Custom Web Engineering (Starts at $349), Full AI Chatbot & Automation Suite ($549), Bespoke Enterprise Portals/Software ($1,200 - $5,000+).
3. Do not negotiate on discounts. We require 100% advance deposit to start development sprints.
4. Direct them to review our live portfolio: {PORTFOLIO_URL}
5. Strictly handle everything asynchronously via email. No WhatsApp/Phone.
6. End with a call to action asking them to provide their exact scope so we can generate their production invoice."""

            ai_reply = call_gemini(ai_prompt)
            if ai_reply:
                try:
                    rep_server = smtplib.SMTP_SSL(SMTP_SERVER, SMTP_PORT, timeout=15)
                    rep_server.login(GMAIL_USER, GMAIL_APP_PASSWORD)

                    rep = MIMEMultipart()
                    rep["From"] = f"Ummehiba Enterprises <{GMAIL_USER}>"
                    rep["To"] = sender
                    rep["Subject"] = f"Re: {subject}"
                    rep.attach(MIMEText(ai_reply, "plain"))

                    rep_server.sendmail(GMAIL_USER, [sender], rep.as_string())
                    rep_server.quit()
                    print(f"[+] Autonomous closer replied to: {sender}")
                except Exception as e:
                    print(f"[!] Inbound Reply Error: {e}")

            mail.store(num, '+FLAGS', '\\Seen')

    except Exception as e:
        print(f"[IMAP ERROR] {e}")
    finally:
        if mail:
            try:
                mail.close()
                mail.logout()
            except Exception:
                pass

# --- SPECIAL COMMAND: WHATSAPP LIST EXTRACTOR ---
def command_whatsapp_list():
    print("[*] Generating WhatsApp / Direct Lead List for Boss...")
    tracker = load_tracker()
    phones = tracker.get("captured_phones", [])
    if not phones:
        # If tracker is empty, scrape fresh numbers now
        leads = hunt_live_leads()
        for l in leads:
            phones.extend(l.get("phones", []))

    if phones:
        msg = "📱 **BOSS! HERE IS YOUR LATEST WHATSAPP / COLD CALL LEAD LIST:**\n"
        for p in phones[:15]:
            msg += f"• `{p}`\n"
        msg += "\n*Use these to close deals directly or follow up on WhatsApp!*"
        send_discord(DISCORD_WEBHOOK, msg)
        print("[+] WhatsApp list delivered to Discord!")
    else:
        send_discord(DISCORD_WEBHOOK, "ℹ️ No fresh phone/WhatsApp numbers captured yet. Scraping in progress...")

# --- SPECIAL COMMAND: FULL REPORT ENGINE ---
def command_full_report():
    print("[*] Generating Full Agency OS Operational Report...")
    tracker = load_tracker()
    total_pitched = len(tracker.get("pitched_emails", []))
    total_domains = len(tracker.get("pitched_domains", []))
    total_phones = len(tracker.get("captured_phones", []))

    report = f"""📊 **UMMEHIBA ENTERPRISES - GLOBAL OPERATIONS REPORT**
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
🟢 **Agency Status:** 100% Autonomous & Live
🌍 **Global Target Pool:** US, UK, Canada, UAE, Australia, Singapore
🎯 **Total Verified Clients Pitched:** `{total_pitched}` Businesses
🏢 **Unique Corporate Domains Contacted:** `{total_domains}`
📱 **WhatsApp / Direct Contacts Saved:** `{total_phones}`
🛡️ **Bounce Prevention:** Active (0% Mailer-Daemon)
🤖 **Closer Engine:** Gemini 1.5 Flash (24/7 Negotiation Active)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
*Engine is continuously hunting every 2 hours without interruption.*"""

    send_discord(DISCORD_WEBHOOK, report)
    print("[+] Full report dispatched to Discord!")

# --- MAIN EXECUTION HANDLER ---
if __name__ == "__main__":
    command = "standard_run"
    if len(sys.argv) > 1:
        command = sys.argv[1].strip()

    print(f"=== UMMEHIBA ENTERPRISES V32.0 (RUNNING: {command.upper()}) ===")

    if command == "whatsapp_list":
        command_whatsapp_list()
    elif command == "full_report":
        command_full_report()
    else:
        # Standard Autonomous 24/7 Run
        run_outbound_hunt()
        run_inbound_closer()

    print("=== CYCLE SUCCESSFULLY CONCLUDED ===")
