#!/usr/bin/env python3
"""
========================================================================================
🏢 UMMEHIBA ENTERPRISES — AUTONOMOUS REVENUE & LEAD CLOSING ENGINE (AI-OS)
========================================================================================
Version: 4.0.0 (Global Enterprise Edition)
Stack: GitHub Actions Cloud + Google Gemini 1.5 Flash + DNS Resolver + IMAP/SMTP SSL
Target Output: 7-8 Verified Fresh B2B Pitches per Run (12x/day = 84-96 daily)
Auto-Negotiator: 4-Day Rolling Window IMAP Tracker with Instant Deal Closing Logic
========================================================================================
"""

import os
import sys
import re
import json
import time
import random
import smtplib
import imaplib
import email
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.header import decode_header
import urllib.parse
import urllib.request
from datetime import datetime, timedelta
import dns.resolver
import requests

# ==========================================
# 🔒 ENVIRONMENT & SECRETS CONFIGURATION
# ==========================================
GMAIL_USER = os.getenv("GMAIL_USER")
GMAIL_APP_PASSWORD = os.getenv("GMAIL_APP_PASSWORD")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
DISCORD_BOSS_WEBHOOK = os.getenv("DISCORD_BOSS_WEBHOOK")
DEAL_LOCK_WEBHOOK = os.getenv("DEAL_LOCK_WEBHOOK")

PORTFOLIO_URL = "https://ummehiba290-dev.github.io/portfolio/"
WHATSAPP_HOTLINE = "+923308466519"

CONTACTED_FILE = "contacted_history.json"
REPLIED_FILE = "replied_threads.json"

TARGET_PER_RUN = 8  # 7-8 emails per run

# ==========================================
# 🌍 GLOBAL LIVE PROSPECTING MATRIX
# ==========================================
NICHES = [
    "Luxury Real Estate Brokerage",
    "Corporate Law Firm",
    "High-End Aesthetic & Dental Clinic",
    "Private Yacht Charter & Marine",
    "Private Wealth Management & Family Office",
    "Logistics & Global Freight Forwarding",
    "High-Ticket Digital SaaS Startup",
    "Bespoke Interior Architecture Studio"
]

CITIES = [
    "Dubai UAE",
    "Abu Dhabi UAE",
    "London UK",
    "New York USA",
    "Miami Florida USA",
    "Sydney Australia",
    "Riyadh Saudi Arabia",
    "Toronto Canada"
]

BOT_BLACKLIST = [
    "noreply", "no-reply", "notifications", "mailer-daemon", "postmaster",
    "google.com", "github.com", "vercel.com", "zendesk.com", "freshdesk.com",
    "jira", "survey", "feedback", "newsletter", "auto-reply", "unsubscribe"
]

CSAT_PHRASES = [
    "rate our service", "how did we do", "customer satisfaction",
    "your opinion matters", "ticket has been closed", "ticket created",
    "automated response", "out of office", "re: automated"
]

# ==========================================
# 📡 DISCORD WEBHOOK LOGGING
# ==========================================
def send_discord_notification(webhook_url, title, description, color=0x00FF00, fields=None):
    if not webhook_url:
        print("[WARN] Discord webhook URL missing. Skipping notification.")
        return
    
    payload = {
        "embeds": [
            {
                "title": title,
                "description": description,
                "color": color,
                "timestamp": datetime.utcnow().isoformat(),
                "footer": {"text": "Ummehiba Enterprises Autonomous AI-OS Engine"}
            }
        ]
    }
    
    if fields:
        payload["embeds"][0]["fields"] = fields
        
    try:
        res = requests.post(webhook_url, json=payload, headers={"Content-Type": "application/json"}, timeout=10)
        if res.status_code not in [200, 204]:
            print(f"[ERROR] Discord Webhook Failed: Status {res.status_code} - {res.text}")
        else:
            print(f"[SUCCESS] Discord Notification Sent: {title}")
    except Exception as e:
        print(f"[ERROR] Discord dispatch error: {e}")

# ==========================================
# 💾 PERSISTENCE MANAGEMENT (NO DUPLICATES)
# ==========================================
def load_json_history(filepath):
    if os.path.exists(filepath):
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return []
    return []

def save_json_history(filepath, data):
    try:
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
    except Exception as e:
        print(f"[ERROR] Failed to save {filepath}: {e}")

# ==========================================
# 🛡️ DNS & MX VALIDATION (ZERO BOUNCE)
# ==========================================
def validate_email_mx(email_address):
    try:
        domain = email_address.split("@")[1].strip().lower()
        records = dns.resolver.resolve(domain, 'MX', lifetime=5)
        if records and len(records) > 0:
            return True
    except Exception:
        return False
    return False

# ==========================================
# 🧠 GEMINI 1.5 FLASH COLD EMAIL GENERATOR
# ==========================================
def generate_cold_pitch_gemini(business_name, niche, city, domain):
    prompt = f"""
You are the Executive Tech Strategist for Ummehiba Enterprises (Agency).
Write a high-converting, ultra-personalized B2B cold email to:
- Business: {business_name}
- Niche: {niche}
- Location: {city}
- Domain: {domain}

Portfolio Link: {PORTFOLIO_URL}
Pricing Context:
- High-Speed Custom Website Build: $349 (Delivered in 4-6 days)
- Growth & AI Lead Capture Platform: $549 (Includes WhatsApp/CRM Routing)
- Custom Enterprise Platform: $1,200+

Rules:
1. Subject line must be high-converting, professional, no spam words (e.g. "Quick question regarding {domain} conversion rate").
2. Tone: Confident, direct, executive, zero desperation. Focus on how their competitors in {city} are capturing online leads faster.
3. Mention our live portfolio link naturally.
4. Keep body under 120 words.
5. Must include opt-out text at the very bottom: "Reply STOP to unsubscribe."

Output format EXACTLY:
SUBJECT: [Your Subject Line]
BODY:
[Your Email Body]
"""
    if not GEMINI_API_KEY:
        # Fallback Template if API key not present
        return (
            f"Question regarding {business_name} website infrastructure in {city}",
            f"Hi {business_name} Team,\n\nI was analyzing luxury service providers in {city} and noticed your site ({domain}) is leaking potential high-ticket clients due to slow mobile conversion elements.\n\nWe build high-speed, modern Next.js/Tailwind corporate platforms ($349 Starter / $549 with automated AI lead booking) delivered in under 6 days.\n\nYou can review our live architecture here: {PORTFOLIO_URL}\n\nWould you be open to seeing a 2-minute live demo customized for {business_name}?\n\nBest regards,\nLead Tech Architect | Ummehiba Enterprises\nWhatsApp: {WHATSAPP_HOTLINE}\n\n---\nReply STOP to unsubscribe."
        )

    try:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={GEMINI_API_KEY}"
        payload = {"contents": [{"parts": [{"text": prompt}]}]}
        res = requests.post(url, json=payload, headers={"Content-Type": "application/json"}, timeout=15)
        res_data = res.json()
        raw_text = res_data["candidates"][0]["content"]["parts"][0]["text"].strip()
        
        subject = f"Infrastructure optimization for {domain}"
        body = raw_text
        if "SUBJECT:" in raw_text and "BODY:" in raw_text:
            parts = raw_text.split("BODY:")
            subject = parts[0].replace("SUBJECT:", "").strip()
            body = parts[1].strip()
            
        return subject, body
    except Exception as e:
        print(f"[WARN] Gemini cold email fallback triggered: {e}")
        return (
            f"Question regarding {domain} conversion funnel in {city}",
            f"Hi {business_name} Team,\n\nI was analyzing market leaders in {city} and reviewed {domain}. Your current digital infrastructure can be significantly sped up to capture 2x more inquiries.\n\nWe build custom high-converting web portals ($349 - $549) with built-in instant lead automation, delivered in 5 days.\n\nLive Client Work: {PORTFOLIO_URL}\n\nLet me know if you would like to see a custom prototype for {business_name}.\n\nBest regards,\nChief Operations Officer\nUmmehiba Enterprises\nDirect WhatsApp: {WHATSAPP_HOTLINE}\n\n---\nReply STOP to unsubscribe."
        )

# ==========================================
# 🌐 INFINITE LIVE LEAD HUNTER & CRAWLER
# ==========================================
def hunt_live_global_prospects(contacted_list, target_count=8):
    print("[HUNTER] Initializing live search across global cities...")
    found_prospects = []
    
    # Shuffle for infinite freshness
    random.shuffle(NICHES)
    random.shuffle(CITIES)
    
    email_regex = re.compile(r'[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+')
    
    for niche in NICHES:
        if len(found_prospects) >= target_count:
            break
            
        for city in CITIES:
            if len(found_prospects) >= target_count:
                break
                
            query = f"{niche} in {city} contact email"
            print(f"[SEARCH] Query: {query}")
            
            try:
                # DuckDuckGo HTML Lite scraping (Zero cost, no API key needed, ban-proof)
                encoded_q = urllib.parse.quote_plus(query)
                req_url = f"https://html.duckduckgo.com/html/?q={encoded_q}"
                req = urllib.request.Request(
                    req_url, 
                    headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/115.0.0.0 Safari/537.36'}
                )
                
                with urllib.request.urlopen(req, timeout=10) as response:
                    html_content = response.read().decode('utf-8', errors='ignore')
                    
                # Extract all emails found in search results
                raw_emails = email_regex.findall(html_content)
                
                for candidate in raw_emails:
                    candidate = candidate.lower().strip().rstrip('.')
                    
                    # Filtering extensions and bots
                    if any(candidate.endswith(ext) for ext in ['.png', '.jpg', '.jpeg', '.gif', '.webp', '.svg']):
                        continue
                    if any(bot in candidate for bot in BOT_BLACKLIST):
                        continue
                    if candidate in contacted_list or any(p['email'] == candidate for p in found_prospects):
                        continue
                    
                    # Validate MX Record
                    if validate_email_mx(candidate):
                        domain = candidate.split('@')[1]
                        biz_name = domain.split('.')[0].capitalize()
                        
                        found_prospects.append({
                            "email": candidate,
                            "business": biz_name,
                            "niche": niche,
                            "city": city,
                            "domain": domain
                        })
                        print(f"[FOUND & VERIFIED] {candidate} ({biz_name} - {city})")
                        
                        if len(found_prospects) >= target_count:
                            break
                            
            except Exception as e:
                print(f"[WARN] Search query failed for '{query}': {e}")
                
            time.sleep(random.uniform(2.0, 4.0))

    return found_prospects

# ==========================================
# 📤 OUTBOUND EMAIL DISPATCHER (SMTP SSL)
# ==========================================
def dispatch_cold_outreach(prospects, contacted_history):
    if not GMAIL_USER or not GMAIL_APP_PASSWORD:
        print("[ERROR] Gmail credentials missing from environment.")
        return 0
        
    dispatched_count = 0
    
    try:
        server = smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=15)
        server.login(GMAIL_USER, GMAIL_APP_PASSWORD)
        
        for p in prospects:
            to_email = p["email"]
            biz_name = p["business"]
            niche = p["niche"]
            city = p["city"]
            domain = p["domain"]
            
            subject, body = generate_cold_pitch_gemini(biz_name, niche, city, domain)
            
            msg = MIMEMultipart()
            msg['From'] = f"Ummehiba Tech Strategy <{GMAIL_USER}>"
            msg['To'] = to_email
            msg['Subject'] = subject
            msg.attach(MIMEText(body, 'plain', 'utf-8'))
            
            server.sendmail(GMAIL_USER, to_email, msg.as_string())
            print(f"[DISPATCHED] Outbound pitch sent to -> {to_email}")
            
            contacted_history.append(to_email)
            dispatched_count += 1
            
            # Anti-Spam Human Random Delay (3 to 6 seconds)
            time.sleep(random.uniform(3.0, 6.0))
            
        server.quit()
    except Exception as e:
        print(f"[ERROR] SMTP Outbound Failure: {e}")
        
    return dispatched_count

# ==========================================
# 📥 INBOX NEGOTIATOR & CLOSER (IMAP ROLLING 4-DAYS)
# ==========================================
def process_inbox_deals(replied_history):
    if not GMAIL_USER or not GMAIL_APP_PASSWORD:
        return
        
    print("[INBOX] Connecting to IMAP to monitor incoming client deals...")
    
    try:
        mail = imaplib.IMAP4_SSL("imap.gmail.com")
        mail.login(GMAIL_USER, GMAIL_APP_PASSWORD)
        mail.select("inbox")
        
        # Search all emails from last 4 days (covers both READ and UNREAD)
        since_date = (datetime.now() - timedelta(days=4)).strftime("%d-%b-%Y")
        status, messages = mail.search(None, f'(SINCE "{since_date}")')
        
        if status != "OK" or not messages[0]:
            print("[INBOX] No active threads in the 4-day window.")
            mail.logout()
            return
            
        mail_ids = messages[0].split()
        print(f"[INBOX] Analyzing {len(mail_ids)} email threads...")
        
        for mid in reversed(mail_ids):
            res, data = mail.fetch(mid, "(RFC822)")
            if res != "OK":
                continue
                
            raw_email = data[0][1]
            msg = email.message_from_bytes(raw_email)
            
            # Extract Headers
            message_id = msg.get("Message-ID", "").strip()
            sender = msg.get("From", "")
            subject = msg.get("Subject", "")
            
            # Decode Subject
            decoded_subj, encoding = decode_header(subject)[0]
            if isinstance(decoded_subj, bytes):
                subject = decoded_subj.decode(encoding or "utf-8", errors="ignore")
                
            from_email_match = re.search(r'[\w\.-]+@[\w\.-]+', sender)
            if not from_email_match:
                continue
            from_email = from_email_match.group(0).lower()
            
            # Ignore self & bots
            if from_email == GMAIL_USER.lower() or any(bot in from_email for bot in BOT_BLACKLIST):
                continue
                
            # Extract Body
            body_text = ""
            if msg.is_multipart():
                for part in msg.walk():
                    if part.get_content_type() == "text/plain":
                        body_text = part.get_payload(decode=True).decode("utf-8", errors="ignore")
                        break
            else:
                body_text = msg.get_payload(decode=True).decode("utf-8", errors="ignore")
                
            # Filter CSAT / Automated survey replies
            if any(phrase in body_text.lower() for phrase in CSAT_PHRASES):
                continue
                
            # Check duplicate reply prevention via Message-ID
            if message_id in replied_history or from_email in replied_history:
                continue
                
            print(f"[REAL CLIENT DETECTED] From: {from_email} | Subject: {subject}")
            
            # Determine Client Intent using Gemini
            handle_client_negotiation(from_email, subject, body_text, message_id, replied_history)
            
        mail.logout()
    except Exception as e:
        print(f"[ERROR] IMAP Engine Failure: {e}")

def handle_client_negotiation(client_email, subject, client_text, message_id, replied_history):
    print(f"[AGENT HUNTER] Analyzing client response from {client_email}...")
    
    payment_intent_keywords = [
        "invoice", "payment", "pay", "proceed", "send account", "bank details",
        "paypal", "crypto", "usdt", "start project", "ready to move forward", "hire you"
    ]
    
    is_payment_ready = any(kw in client_text.lower() for kw in payment_intent_keywords)
    
    # 🚨 RED ALERT IF CLIENT IS READY TO PAY
    if is_payment_ready:
        print("[🚨 RED ALERT] Client is asking for payment details/invoice!")
        send_discord_notification(
            webhook_url=DEAL_LOCK_WEBHOOK or DISCORD_BOSS_WEBHOOK,
            title="🚨 @everyone BOSS PAYMENT LO! CLIENT READY HAI!",
            description=f"**A real client is ready to lock the deal and transfer funds!**\n\n**Client Email:** `{client_email}`\n**Subject:** {subject}\n\n**Client Message:**\n```{client_text[:500]}```",
            color=0xFF0000,
            fields=[
                {"name": "Action Required", "value": "Send Invoice / PayPal / USDT Address manually.", "inline": False},
                {"name": "WhatsApp Connect", "value": f"[Open WhatsApp](https://wa.me/{WHATSAPP_HOTLINE.replace('+', '')})", "inline": True},
                {"name": "Client Direct Reply", "value": f"mailto:{client_email}", "inline": True}
            ]
        )
    
    # Generate Counter-Offer & Negotiation Reply via Gemini
    prompt = f"""
You are the Senior Technical Closer for Ummehiba Enterprises.
A client replied to our cold pitch:
Client Email: {client_email}
Subject: {subject}
Client Message:
"{client_text}"

Our Standard Offer:
- High-Speed Custom Website Build: $349 (Delivered in 4-6 days)
- Growth & AI Lead Automation Suite: $549 (Best Seller)
- Custom Enterprise Platform: $1,200+
Portfolio Live URL: {PORTFOLIO_URL}
WhatsApp Hotline: {WHATSAPP_HOTLINE}

Instructions:
1. Acknowledge their message professionally.
2. Defend pricing firmly (NEVER offer discounts or act desperate).
3. Direct them to review exact matching builds on our portfolio ({PORTFOLIO_URL}).
4. If they want to proceed, state that we require 100% upfront milestone to start, payable via PayPal, Wise, or USDT.
5. Offer instant WhatsApp consultation: {WHATSAPP_HOTLINE}.
6. Keep response under 130 words.
"""
    reply_body = ""
    try:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={GEMINI_API_KEY}"
        payload = {"contents": [{"parts": [{"text": prompt}]}]}
        res = requests.post(url, json=payload, headers={"Content-Type": "application/json"}, timeout=15)
        res_data = res.json()
        reply_body = res_data["candidates"][0]["content"]["parts"][0]["text"].strip()
    except Exception as e:
        print(f"[WARN] Gemini closer fallback: {e}")
        reply_body = f"Hi,\n\nThank you for getting back to us.\n\nTo ensure maximum speed and conversion for your platform, our packages are structured as:\n- High-Speed Next.js Build: $349 (4-6 day turnaround)\n- Growth & AI Lead Booking System: $549 (Includes WhatsApp routing)\n\nYou can review our live architecture directly here: {PORTFOLIO_URL}\n\nIf you are ready to proceed with deployment, let us know and we will forward the project agreement and payment details.\n\nDirect WhatsApp: {WHATSAPP_HOTLINE}\n\nBest regards,\nLead Architect | Ummehiba Enterprises"

    # Send Reply via SMTP
    try:
        server = smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=15)
        server.login(GMAIL_USER, GMAIL_APP_PASSWORD)
        
        reply_msg = MIMEMultipart()
        reply_msg['From'] = f"Ummehiba Tech Strategy <{GMAIL_USER}>"
        reply_msg['To'] = client_email
        reply_msg['Subject'] = f"Re: {subject}" if not subject.startswith("Re:") else subject
        reply_msg.attach(MIMEText(reply_body, 'plain', 'utf-8'))
        
        server.sendmail(GMAIL_USER, client_email, reply_msg.as_string())
        server.quit()
        print(f"[NEGOTIATION SENT] Counter-offer sent to {client_email}")
        
        # Record into Replied History
        if message_id:
            replied_history.append(message_id)
        replied_history.append(client_email)
        
        # Log to Discord #deals-lock
        send_discord_notification(
            webhook_url=DEAL_LOCK_WEBHOOK or DISCORD_BOSS_WEBHOOK,
            title="🎯 AI Hunter Dispatched Counter-Offer",
            description=f"**AI Negotiator engaged with active prospect:** `{client_email}`\n\n**Counter-Offer Sent:**\n```{reply_body[:400]}...```",
            color=0xFFA500,
            fields=[
                {"name": "Client Message", "value": f"{client_text[:250]}", "inline": False},
                {"name": "Direct WhatsApp", "value": f"[Chat Now](https://wa.me/{WHATSAPP_HOTLINE.replace('+', '')})", "inline": True}
            ]
        )
    except Exception as e:
        print(f"[ERROR] Failed to send negotiation email: {e}")

# ==========================================
# 🚀 MAIN RUNNER & LIFECYCLE
# ==========================================
def main():
    print("==================================================================")
    print("⚡ [START] Ummehiba Enterprises Autonomous AI-OS Execution")
    print(f"⏰ Timestamp: {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S UTC')}")
    print("==================================================================")
    
    contacted_history = load_json_history(CONTACTED_FILE)
    replied_history = load_json_history(REPLIED_FILE)
    
    print(f"[DATABASE] Total Contacted Lifetime: {len(contacted_history)}")
    print(f"[DATABASE] Total Replied Threads: {len(replied_history)}")
    
    # 1. Check Inbox & Negotiate with Active Leads (4-Day Window)
    process_inbox_deals(replied_history)
    save_json_history(REPLIED_FILE, replied_history)
    
    # 2. Hunt Fresh Global Prospects (Target: 7-8 Verified Leads)
    fresh_prospects = hunt_live_global_prospects(contacted_history, target_count=TARGET_PER_RUN)
    
    # 3. Dispatch Outbound Cold Outreach
    dispatched_count = 0
    if fresh_prospects:
        dispatched_count = dispatch_cold_outreach(fresh_prospects, contacted_history)
        save_json_history(CONTACTED_FILE, contacted_history)
    else:
        print("[WARN] No new verified MX domains found in this cycle.")
        
    # 4. Report Telemetry to Discord #boss-room
    send_discord_notification(
        webhook_url=DISCORD_BOSS_WEBHOOK,
        title="📊 Agency AI-OS: Run Execution Report",
        description="Autonomous 2-hour lifecycle executed successfully on GitHub Actions.",
        color=0x00FF00 if dispatched_count > 0 else 0xFFFF00,
        fields=[
            {"name": "Verified Dispatches", "value": f"`{dispatched_count}` Fresh Pitches", "inline": True},
            {"name": "Lifetime Contacts", "value": f"`{len(contacted_history)}` Businesses", "inline": True},
            {"name": "Active Deal Pipeline", "value": f"`{len(replied_history)}` Threads", "inline": True},
            {"name": "Portfolio Status", "value": f"[Live View]({PORTFOLIO_URL})", "inline": False}
        ]
    )
    
    print("==================================================================")
    print("✅ [COMPLETE] Lifecycle Finished. State persisted.")
    print("==================================================================")

if __name__ == "__main__":
    main()
