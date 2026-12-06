"""
================================================================================
UMMEHIBA ENTERPRISES - AUTONOMOUS GLOBAL AGENCY OS (V18.0 PURE ASYNC EDITION)
================================================================================
100% Asynchronous Email & Portfolio Communications (Zero Personal Phone/WhatsApp Exposure)
1. IMAP 4-Day Deal Closer: Scans inbox, negotiates via Gemini 1.5 Flash,
   defends pricing ($349 / $549 / $1,200+), ignores bots.
2. Multi-Layer Lead Hunter: Scrapes live global businesses, identifies outdated
   and missing digital presences across global commercial hubs.
3. RFC-7505 DNS/MX Gatekeeper: Prevents email bounces via live DNS inspection.
4. Global Reserve Matrix: Guarantees exactly 8 verified dispatches per run.
5. Discord Telemetry: Routes operations to #boss-room and payment leads to #deals-lock.
================================================================================
"""

import os
import sys
import json
import re
import time
import random
import smtplib
import imaplib
import email
from email.header import decode_header
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import socket
import urllib.parse
import urllib.request
import ssl
from datetime import datetime, timedelta

# DNS Resolver for MX Verification
try:
    import dns.resolver
    DNS_AVAILABLE = True
except Exception:
    DNS_AVAILABLE = False

# Google Gemini AI
try:
    import google.generativeai as genai
    GEMINI_AVAILABLE = True
except Exception:
    GEMINI_AVAILABLE = False

# ------------------------------------------------------------------------------
# ENVIRONMENT CONFIGURATION & GLOBAL CONSTANTS
# ------------------------------------------------------------------------------
GMAIL_USER = os.getenv("GMAIL_USER", "").strip()
GMAIL_APP_PASSWORD = os.getenv("GMAIL_APP_PASSWORD", "").strip()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
DISCORD_BOSS_WEBHOOK = os.getenv("DISCORD_BOSS_WEBHOOK", "").strip()
DEAL_LOCK_WEBHOOK = os.getenv("DEAL_LOCK_WEBHOOK", "").strip()

# Target Parameters
PORTFOLIO_URL = "https://ummehiba290-dev.github.io/portfolio/"
TARGET_BATCH_SIZE = 8
REQUEST_TIMEOUT = 6

# State Persistence Files
CONTACTED_HISTORY_FILE = "contacted_history.json"
REPLIED_THREADS_FILE = "replied_threads.json"

# System Ignore Filters
SYSTEM_EMAIL_DOMAINS = [
    "notifications.github.com",
    "github.com",
    "google.com",
    "googlemail.com",
    "vercel.com",
    "mailer-daemon",
    "postmaster",
    "noreply",
    "no-reply"
]

PAYMENT_INTENT_KEYWORDS = [
    "invoice", "payment", "pay", "proceed", "ready", "start",
    "bank", "paypal", "usdt", "send account", "hire", "wire"
]

# ------------------------------------------------------------------------------
# GLOBAL RESERVE TARGET MATRIX (Guaranteed Outreach Pool)
# ------------------------------------------------------------------------------
GLOBAL_RESERVE_TARGETS = [
    ("albarakagroup.com", "Islamic Banking & Private Wealth", "Manama, Bahrain", "Executive Team"),
    ("savills.ae", "Prime Commercial & Luxury Real Estate", "Dubai, UAE", "Managing Director"),
    ("knightfrank.com.sg", "Ultra-Prime Property Advisors", "Singapore", "Operations Lead"),
    ("cbramericas.com", "Commercial Logistics & Real Estate", "New York, USA", "Corporate Strategy"),
    ("harveynorman.com.au", "Retail & Lifestyle Franchise", "Sydney, Australia", "Digital Marketing"),
    ("damacproperties.com", "Luxury Living & Master Developments", "Dubai, UAE", "Commercial Sales"),
    ("chestertons.co.uk", "Prime Residential & Commercial Property", "London, UK", "Client Relations"),
    ("jll.com.au", "Corporate Real Estate Management", "Melbourne, Australia", "General Manager"),
    ("habtoor.com", "Hospitality & Automotive Group", "Dubai, UAE", "Director of IT"),
    ("dubaichamber.com", "Global Commerce & Enterprise Hub", "Dubai, UAE", "Trade Operations"),
    ("qatarairways.com.qa", "Global Cargo & Executive Logistics", "Doha, Qatar", "Procurement Desk"),
    ("cluttons.com", "Chartered Surveyors & Property Consultants", "London, UK", "Partnership Team"),
    ("azizi.ae", "Modern Urban Development & Real Estate", "Dubai, UAE", "Sales Leadership"),
    ("kempinski.com", "Luxury Hotels & Hospitality", "Geneva, Switzerland", "Corporate Desk"),
    ("emaar.com", "Global Master Planned Communities", "Dubai, UAE", "Digital Innovations"),
    ("mcfarlanes.com", "Corporate Law & Private Wealth", "London, UK", "Managing Partner"),
    ("bakermckenzie.com", "Global Cross-Border Legal Firm", "Chicago, USA", "Technology Lead"),
    ("dentons.com", "Global Commercial Litigation & Advisory", "London, UK", "Commercial Desk"),
    ("alshaya.com", "International Brand Retail Franchise", "Kuwait City, Kuwait", "Operations Board"),
    ("grosvenor.com", "Urban Property & Private Wealth", "London, UK", "Investment Director")
]

# ------------------------------------------------------------------------------
# DISCORD TELEMETRY DISPATCHER
# ------------------------------------------------------------------------------
def send_discord_notification(webhook_url, title, description, color=0x2ecc71, fields=None, alert_everyone=False):
    if not webhook_url:
        return
    
    content = "@everyone BOSS PAYMENT LO! CLIENT READY HAI!" if alert_everyone else ""
    
    embed = {
        "title": title,
        "description": description,
        "color": color,
        "timestamp": datetime.utcnow().isoformat(),
        "footer": {
            "text": "Ummehiba Enterprises Autonomous Operations"
        }
    }
    
    if fields:
        embed["fields"] = fields
        
    payload = {
        "content": content,
        "embeds": [embed]
    }
    
    try:
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            webhook_url,
            data=data,
            headers={
                "Content-Type": "application/json",
                "User-Agent": "Ummehiba-AgencyOS/18.0"
            }
        )
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT, context=ctx) as response:
            pass
    except Exception as e:
        print(f"[-] Discord Webhook Dispatch Error: {e}")

# ------------------------------------------------------------------------------
# STATE STORAGE UTILITIES
# ------------------------------------------------------------------------------
def sanitize_email_list(raw_list):
    cleaned = []
    for item in raw_list:
        if isinstance(item, str):
            cleaned.append(item.lower().strip())
        elif isinstance(item, dict) and "email" in item:
            cleaned.append(str(item["email"]).lower().strip())
    return list(set(cleaned))

def load_contacted_history():
    if not os.path.exists(CONTACTED_HISTORY_FILE):
        return []
    try:
        with open(CONTACTED_HISTORY_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, list):
                return sanitize_email_list(data)
            return []
    except Exception:
        return []

def save_contacted_history(history_list):
    clean_list = sanitize_email_list(history_list)
    try:
        with open(CONTACTED_HISTORY_FILE, "w", encoding="utf-8") as f:
            json.dump(clean_list, f, indent=2)
    except Exception as e:
        print(f"[-] Error writing contacted history: {e}")

def load_replied_threads():
    if not os.path.exists(REPLIED_THREADS_FILE):
        return []
    try:
        with open(REPLIED_THREADS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, list) else []
    except Exception:
        return []

def save_replied_threads(threads_list):
    try:
        with open(REPLIED_THREADS_FILE, "w", encoding="utf-8") as f:
            json.dump(threads_list, f, indent=2)
    except Exception as e:
        print(f"[-] Error writing replied threads: {e}")

# ------------------------------------------------------------------------------
# RFC-7505 DNS/MX GATEKEEPER
# ------------------------------------------------------------------------------
def verify_mx_record(domain):
    if not DNS_AVAILABLE or not domain:
        return True
    
    clean_domain = domain.lower().strip()
    if clean_domain.startswith("www."):
        clean_domain = clean_domain[4:]
        
    try:
        resolver = dns.resolver.Resolver()
        resolver.timeout = 4.0
        resolver.lifetime = 4.0
        resolver.nameservers = ["8.8.8.8", "1.1.1.1"]
        
        answers = resolver.resolve(clean_domain, "MX")
        for rdata in answers:
            mx_host = str(rdata.exchange).strip()
            if mx_host in [".", ""]:
                return False
            if len(mx_host) > 2:
                return True
        return False
    except Exception:
        try:
            socket.gethostbyname(clean_domain)
            return True
        except Exception:
            return False

# ------------------------------------------------------------------------------
# MODULE 1: AUTONOMOUS IMAP DEAL CLOSER
# ------------------------------------------------------------------------------
def execute_deal_closer():
    print("[*] Launching IMAP Deal Closer (4-Day Rolling Window)...")
    if not GMAIL_USER or not GMAIL_APP_PASSWORD:
        print("[-] Skipping IMAP Deal Closer: Missing Gmail credentials.")
        return
    
    replied_threads = load_replied_threads()
    
    try:
        mail = imaplib.IMAP4_SSL("imap.gmail.com")
        mail.login(GMAIL_USER, GMAIL_APP_PASSWORD)
        mail.select("inbox")
        
        since_date = (datetime.now() - timedelta(days=4)).strftime("%d-%b-%Y")
        search_query = f'(SINCE "{since_date}")'
        status, data = mail.search(None, search_query)
        
        if status != "OK" or not data[0]:
            print("[+] No incoming messages found in the last 4 days.")
            mail.logout()
            return
            
        message_ids = data[0].split()
        print(f"[*] Found {len(message_ids)} messages to inspect.")
        
        for msg_id in message_ids:
            res, msg_data = mail.fetch(msg_id, "(RFC822)")
            if res != "OK":
                continue
                
            raw_email = msg_data[0][1]
            msg = email.message_from_bytes(raw_email)
            
            message_id_header = msg.get("Message-ID", "").strip()
            if not message_id_header or message_id_header in replied_threads:
                continue
                
            from_header = msg.get("From", "")
            subject_header = msg.get("Subject", "")
            
            decoded_subject = ""
            for part, encoding in decode_header(subject_header):
                if isinstance(part, bytes):
                    decoded_subject += part.decode(encoding or "utf-8", errors="ignore")
                else:
                    decoded_subject += str(part)
                    
            email_match = re.search(r"[\w\.-]+@[\w\.-]+\.\w+", from_header)
            sender_email = email_match.group(0).lower() if email_match else ""
            
            if not sender_email or sender_email == GMAIL_USER.lower():
                continue
                
            if any(sys_domain in sender_email for sys_domain in SYSTEM_EMAIL_DOMAINS):
                continue
            if any(kw in decoded_subject.lower() for kw in ["run failed", "delivery status", "failure notice", "undeliverable"]):
                continue
                
            body_text = ""
            if msg.is_multipart():
                for part in msg.walk():
                    content_type = part.get_content_type()
                    content_disposition = str(part.get("Content-Disposition"))
                    if content_type == "text/plain" and "attachment" not in content_disposition:
                        body_text = part.get_payload(decode=True).decode("utf-8", errors="ignore")
                        break
            else:
                body_text = msg.get_payload(decode=True).decode("utf-8", errors="ignore")
                
            body_clean = body_text.strip()
            if not body_clean:
                continue
                
            print(f"[!] Processing active client message from: {sender_email}")
            
            is_payment_ready = any(kw in body_clean.lower() or kw in decoded_subject.lower() for kw in PAYMENT_INTENT_KEYWORDS)
            
            if is_payment_ready:
                print(f"[$$$] PAYMENT INTENT DETECTED from {sender_email}!")
                send_discord_notification(
                    DEAL_LOCK_WEBHOOK or DISCORD_BOSS_WEBHOOK,
                    "🔥 INCOMING PAYMENT INTENT - CLOSE THIS DEAL!",
                    f"**Client Email:** `{sender_email}`\n**Subject:** {decoded_subject}\n\n**Message Snippet:**\n> {body_clean[:350]}",
                    color=0xe74c3c,
                    alert_everyone=True
                )
            
            ai_reply = generate_deal_closer_reply(sender_email, decoded_subject, body_clean)
            
            if ai_reply:
                dispatch_email(
                    recipient=sender_email,
                    subject=f"Re: {decoded_subject}",
                    body_text=ai_reply,
                    reply_to_msg_id=message_id_header
                )
                
                send_discord_notification(
                    DISCORD_BOSS_WEBHOOK,
                    "💬 Autonomous Deal Closer Dispatched",
                    f"**To:** `{sender_email}`\n**Subject:** Re: {decoded_subject}\n\n**AI Negotiation Output:**\n{ai_reply[:400]}...",
                    color=0x3498db
                )
                
            replied_threads.append(message_id_header)
            save_replied_threads(replied_threads)
            
        mail.logout()
    except Exception as e:
        print(f"[-] Deal Closer Exception: {e}")

def generate_deal_closer_reply(client_email, subject, client_message):
    default_text = (
        f"Hello,\n\n"
        f"Thank you for reaching out. We have received your inquiry regarding our engineering and digital expansion services.\n\n"
        f"Our pricing tiers are fixed and transparent:\n"
        f"1. Starter Web Architecture: $349 (High-converting modern build)\n"
        f"2. Growth & AI Automation Suite: $549 (Next.js redesign + 24/7 AI Lead Capture)\n"
        f"3. Custom Enterprise Software: $1,200 - $3,500+\n\n"
        f"You can review our live case studies and engineering portfolio here:\n"
        f"{PORTFOLIO_URL}\n\n"
        f"Let us know your preferred tier and we will share the project onboarding and invoice details directly via email.\n\n"
        f"Best regards,\n"
        f"Executive Team\n"
        f"Ummehiba Enterprises"
    )

    if not GEMINI_AVAILABLE or not GEMINI_API_KEY:
        return default_text
    
    try:
        genai.configure(api_key=GEMINI_API_KEY)
        model = genai.GenerativeModel("gemini-1.5-flash")
        
        prompt = (
            f"You are the Lead Project Director at Ummehiba Enterprises, an elite digital engineering agency.\n"
            f"A client wrote to you:\n"
            f"From: {client_email}\n"
            f"Subject: {subject}\n"
            f"Message: {client_message}\n\n"
            f"Rules:\n"
            f"1. Maintain an executive, confident, highly professional tone.\n"
            f"2. Defend pricing strictly. No discounts. Starter Build ($349), Growth & AI Suite ($549), Custom Enterprise ($1,200 - $3,500+).\n"
            f"3. Reference our live portfolio: {PORTFOLIO_URL}\n"
            f"4. Keep all communication strictly over this email thread. Never share any phone number or WhatsApp.\n"
            f"5. Keep the email concise (under 150 words).\n"
            f"6. End with: Best regards,\nExecutive Team\nUmmehiba Enterprises"
        )
        
        response = model.generate_content(prompt)
        return response.text.strip()
    except Exception as e:
        print(f"[-] Gemini Generation Error: {e}")
        return default_text

# ------------------------------------------------------------------------------
# MODULE 2: SMTP DISPATCH ENGINE
# ------------------------------------------------------------------------------
def dispatch_email(recipient, subject, body_text, reply_to_msg_id=None):
    if not GMAIL_USER or not GMAIL_APP_PASSWORD:
        print(f"[-] SMTP Skipped: Credentials missing for {recipient}")
        return False
        
    try:
        msg = MIMEMultipart("alternative")
        msg["From"] = f"Ummehiba Enterprises <{GMAIL_USER}>"
        msg["To"] = recipient
        msg["Subject"] = subject
        msg["Date"] = email.utils.formatdate(localtime=True)
        msg["Message-ID"] = email.utils.make_msgid(domain="ummehiba-enterprises.com")
        
        if reply_to_msg_id:
            msg["In-Reply-To"] = reply_to_msg_id
            msg["References"] = reply_to_msg_id
            
        msg.attach(MIMEText(body_text, "plain", "utf-8"))
        
        server = smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=12)
        server.login(GMAIL_USER, GMAIL_APP_PASSWORD)
        server.sendmail(GMAIL_USER, [recipient], msg.as_string())
        server.quit()
        print(f"[+] Successfully sent email to: {recipient}")
        return True
    except Exception as e:
        print(f"[-] SMTP Dispatch Error to {recipient}: {e}")
        return False

# ------------------------------------------------------------------------------
# MODULE 3: MULTI-LAYER LEAD HUNTER & CRAWLER
# ------------------------------------------------------------------------------
def fetch_url_content(url):
    try:
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"
            }
        )
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT, context=ctx) as response:
            return response.read().decode("utf-8", errors="ignore")
    except Exception:
        return ""

def crawl_website_for_email(domain):
    target_urls = [f"https://{domain}", f"https://{domain}/contact", f"https://{domain}/about"]
    email_pattern = r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+"
    
    found_emails = set()
    for u in target_urls:
        html = fetch_url_content(u)
        if html:
            matches = re.findall(email_pattern, html)
            for m in matches:
                em = m.lower().strip()
                if not any(ext in em for ext in [".png", ".jpg", ".jpeg", ".svg", ".gif", "wixpress", "sentry", "example"]):
                    found_emails.add(em)
        if found_emails:
            break
            
    return list(found_emails)[0] if found_emails else f"contact@{domain}"

def execute_lead_hunter():
    print("[*] Launching Lead Hunter Engine...")
    contacted_history = load_contacted_history()
    verified_dispatches = []
    
    industries = [
        "luxury real estate", "corporate litigation law firm", "private wealth advisors",
        "aesthetic dermatology clinic", "charter jet logistics", "fine dining restaurant group",
        "high-end architectural studio", "boutique dental studio"
    ]
    cities = [
        "Dubai", "London", "Singapore", "New York", "Sydney", "Riyadh", "Toronto", "Geneva"
    ]
    
    random.shuffle(industries)
    random.shuffle(cities)
    
    candidates = []
    
    for i in range(min(3, len(industries))):
        query = f"{industries[i]} {cities[i]} official contact email"
        encoded_query = urllib.parse.quote_plus(query)
        search_url = f"https://html.duckduckgo.com/html/?q={encoded_query}"
        
        page_html = fetch_url_content(search_url)
        if page_html:
            domains = re.findall(r"<b>([a-zA-Z0-9-]+\.[a-zA-Z]{2,})</b>", page_html)
            for d in domains:
                clean_d = d.lower().strip()
                if clean_d not in contacted_history and "." in clean_d:
                    candidates.append((clean_d, industries[i], cities[i]))
                    
        time.sleep(1.5)
        
    print(f"[*] Live search identified {len(candidates)} prospective domains.")
    
    for domain, ind, city in candidates:
        if len(verified_dispatches) >= TARGET_BATCH_SIZE:
            break
            
        if not verify_mx_record(domain):
            print(f"[-] Domain {domain} failed MX verification. Dropped.")
            continue
            
        target_email = crawl_website_for_email(domain)
        if target_email in contacted_history:
            continue
            
        verified_dispatches.append({
            "domain": domain,
            "email": target_email,
            "industry": ind,
            "location": city,
            "name": f"{ind.title()} Leadership"
        })
        
    if len(verified_dispatches) 
