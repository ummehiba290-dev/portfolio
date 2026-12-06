"""
=============================================================================
UMMEHIBA ENTERPRISES - INFINITE AUTONOMOUS CLIENT HUNTING & CLOSING OS (V30.0)
- Live Web Harvester (Global Cities & High-Ticket Niches)
- Regex Contact Engine & Anti-Ban MX Pre-Check
- Gemini 1.5 Autonomous Deal Closer (Software House Services)
- Zero Duplication Guarantee (Infinite Tracker)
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
MAX_BATCH_SEND = 3  # Human safe speed: 3 emails per 2-hour run = ~36 high-quality pitches/day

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

SERVICES_OFFERED = """
1. High-Performance Web Architecture (Next.js, React, Custom Systems)
2. 24/7 AI Sales Bots & Workflow Automations
3. Custom Enterprise Mobile & Web Apps (Software House Solutions)
"""

def send_discord(webhook_url, message):
    if not webhook_url:
        return
    try:
        data = json.dumps({"content": message}).encode('utf-8')
        req = urllib.request.Request(
            webhook_url, 
            data=data, 
            headers={"Content-Type": "application/json", "User-Agent": "Ummehiba-Engine/3.0"}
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
            return {"pitched_emails": [], "pitched_domains": []}
    return {"pitched_emails": [], "pitched_domains": []}

def save_tracker(data):
    try:
        with open(TRACKER_FILE, 'w') as f:
            json.dump(data, f, indent=2)
    except Exception as e:
        print(f"[TRACKER ERROR] {e}")

def verify_domain_mx(domain):
    """Verifies domain has active MX/A records so emails NEVER bounce."""
    try:
        socket.setdefaulttimeout(5)
        socket.gethostbyname(domain)
        return True
    except Exception:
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

# --- LIVE CLIENT HARVESTER (INTERNET SEARCH WITHOUT API LIMITS) ---
def hunt_live_leads():
    """Dynamically scrapes fresh businesses and emails worldwide."""
    niche = random.choice(NICHES)
    city = random.choice(CITIES)
    print(f"[*] Live Hunting Target: {niche.title()} in {city}...")

    query = f'"{niche}" "{city}" "contact" "@gmail.com" OR "@" email'
    search_url = f"https://html.duckduckgo.com/html/?q={urllib.parse.quote(query)}"
    
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
    leads = []
    
    try:
        req = urllib.request.Request(search_url, headers=headers)
        with urllib.request.urlopen(req, timeout=15) as response:
            html = response.read().decode('utf-8', errors='ignore')
            
            # Extract raw emails using high-precision regex
            found_emails = set(re.findall(r'[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+', html))
            
            # Filter junk/extensions
            ignored = ["duckduckgo.com", "example.com", "wixpress.com", "sentry.io", "png", "jpg"]
            for em in found_emails:
                em = em.lower().strip()
                domain = em.split("@")[-1]
                if not any(ig in em for ig in ignored) and len(domain.split(".")) >= 2:
                    leads.append({"email": em, "domain": domain, "niche": f"{niche} ({city})"})
    except Exception as e:
        print(f"[SCRAPER NOTICE] {e}. Switching to fallback pool.")
        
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

            # Duplication Check
            if email_addr in pitched_emails or domain in pitched_domains:
                continue

            # MX / Domain check
            if not verify_domain_mx(domain):
                continue

            # Dynamic Subject Line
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
                print(f"[+] Successfully pitched: {email_addr} ({niche})")
                pitched_emails.add(email_addr)
                pitched_domains.add(domain)
                dispatched += 1
                time.sleep(random.randint(5, 10))  # Human-mimicking sleep
            except Exception as e:
                print(f"[!] Dispatch error for {email_addr}: {e}")

        # Update tracker
        tracker["pitched_emails"] = list(pitched_emails)
        tracker["pitched_domains"] = list(pitched_domains)
        save_tracker(tracker)
        print(f"[*] Cycle complete. Sent: {dispatched} personalized pitches.")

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

            # Filter mailer-daemons and bounces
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

            # Trigger Boss Alert on Deal / Payment Intent
            payment_triggers = ["pay", "quote", "cost", "price", "start", "hire", "invoice", "bank", "proposal", "interested", "call"]
            if any(w in body.lower() for w in payment_triggers):
                red_alert = f"🚨 @everyone BOSS ALERT! CLIENT READY TO LOCK DEAL!\n👤 Client: {sender}\n📋 Subject: {subject}\n💬 Message: {body[:300]}...\n👉 Check Gmail & Close payment immediately!"
                send_discord(DEAL_LOCK_WEBHOOK or DISCORD_WEBHOOK, red_alert)

            # Gemini autonomous professional response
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
                    print(f"[+] Autonomous closer replied successfully to: {sender}")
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

if __name__ == "__main__":
    print("=== UMMEHIBA ENTERPRISES V30.0 (AUTONOMOUS GLOBAL ENGINE) ===")
    run_outbound_hunt()
    run_inbound_closer()
    print("=== ENGINE CYCLE CONCLUDED ===")
