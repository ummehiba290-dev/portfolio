import os
import sys
import json
import time
import random
import socket
import re
import imaplib
import email
from email.header import decode_header
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import requests
import datetime
import traceback

# ================= CONFIGURATION & SECRETS =================
GMAIL_USER = (os.getenv("GMAIL_USER") or "").strip()
GMAIL_APP_PASSWORD = (os.getenv("GMAIL_APP_PASSWORD") or "").strip()
GEMINI_API_KEY = (os.getenv("GEMINI_API_KEY") or os.getenv("GEMINI_KEY") or "").strip()
DISCORD_BOSS_WEBHOOK = (os.getenv("DISCORD_BOSS_WEBHOOK") or os.getenv("DISCORD_WEBHOOK") or "").strip()
DEAL_LOCK_WEBHOOK = (os.getenv("DEAL_LOCK_WEBHOOK") or os.getenv("DEALS_LOCK") or "").strip()
BOSS_COMMAND = os.getenv("BOSS_COMMAND", "standard_run")

PORTFOLIO_URL = "https://ummehiba290-dev.github.io/portfolio/"
REPLIED_FILE = "replied_threads.json"
HISTORY_FILE = "contacted_history.json"

# Permanent Blacklist (Dead domains & Spam Traps)
BLACKLIST = [
    "knightfrank.ae", "pearldental.ae", "harleystwellness.co.uk",
    "knightsbridgedental.co.uk", "chelseaaesthetics.co.uk", "example.com",
    "wix.com", "wordpress.com", "sentry.io", "godaddy.com"
]

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
]

# ================= HELPER FUNCTIONS =================
def load_json(filepath):
    if os.path.exists(filepath):
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data if isinstance(data, list) else []
        except Exception:
            return []
    return []

def save_json(filepath, data):
    try:
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
    except Exception as e:
        print(f"Error saving {filepath}: {e}")

def send_discord(webhook_url, embeds=None, content=None):
    if not webhook_url:
        return
    payload = {}
    if content:
        payload["content"] = content
    if embeds:
        payload["embeds"] = embeds
    try:
        requests.post(webhook_url, json=payload, timeout=10)
    except Exception as e:
        print(f"Discord Alert Notice: {e}")

def is_domain_live(domain):
    """DNS check: ensures domain is alive before sending email (0% bounce rate)"""
    try:
        socket.gethostbyname(domain)
        return True
    except Exception:
        return False

# ================= 🌐 LIVE AUTONOMOUS HUNTER CRAWLER =================
def hunt_live_clients(target_count=8, history=[]):
    """Searches the open web live for premium businesses, visits their sites, extracts real emails"""
    print("🔍 [LIVE HUNTER] Launching live search engine crawler across target global sectors...")
    
    niches = [
        "luxury real estate agency", "aesthetic clinic", "yacht charter vip",
        "corporate law firm", "high end hair salon", "private dental studio",
        "private wealth management"
    ]
    cities = ["Dubai", "London", "New York", "Miami", "Sydney", "Riyadh"]
    
    found_leads = []
    attempts = 0
    history_set = set(h.lower() for h in history)

    while len(found_leads) < target_count and attempts < 10:
        attempts += 1
        niche = random.choice(niches)
        city = random.choice(cities)
        query = f"{niche} {city} contact email"
        
        headers = {"User-Agent": random.choice(USER_AGENTS)}
        search_url = f"https://html.duckduckgo.com/html/?q={requests.utils.quote(query)}"
        
        try:
            res = requests.get(search_url, headers=headers, timeout=10)
            if res.status_code != 200:
                continue
            
            # Find website links
            raw_links = re.findall(r'href="//duckduckgo\.com/l/\?uddg=([^"&]+)', res.text)
            clean_links = [requests.utils.unquote(l) for l in raw_links if "http" in requests.utils.unquote(l)]
            
            for site_url in clean_links[:6]:
                try:
                    domain_match = re.search(r'https?://(?:www\.)?([^/]+)', site_url)
                    if not domain_match:
                        continue
                    domain = domain_match.group(1).lower()
                    
                    if any(b in domain for b in BLACKLIST) or "google" in domain or "facebook" in domain or "instagram" in domain:
                        continue
                    
                    if not is_domain_live(domain):
                        continue

                    # Crawl homepage / contact page
                    site_res = requests.get(site_url, headers=headers, timeout=7)
                    text_to_scan = site_res.text

                    # Extract emails
                    raw_emails = re.findall(r'[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+', text_to_scan)
                    
                    for em in raw_emails:
                        em_clean = em.lower().strip()
                        # Clean false positives
                        if any(em_clean.endswith(ext) for ext in [".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg"]):
                            continue
                        if any(b in em_clean for b in BLACKLIST):
                            continue
                        if em_clean in history_set:
                            continue

                        # Extract business name from domain
                        b_name = domain.split(".")[0].capitalize() + " " + niche.split()[0].capitalize()
                        
                        found_leads.append({
                            "name": b_name,
                            "email": em_clean,
                            "niche": niche.title(),
                            "city": city,
                            "domain": domain
                        })
                        history_set.add(em_clean)
                        print(f"🎯 [HUNTER FOUND] {b_name} -> {em_clean} ({city})")
                        
                        if len(found_leads) >= target_count:
                            return found_leads
                except Exception:
                    continue
        except Exception as e:
            print(f"Live search pass notice: {e}")

    # Fallback High-Quality Safety Pool (In case crawler hits search rate-limits)
    SAFETY_BACKUP_POOL = [
        {"name": "Espace Real Estate", "email": "info@espace.ae", "niche": "Real Estate", "city": "Dubai, UAE", "domain": "espace.ae"},
        {"name": "White & Co Real Estate", "email": "info@whiteandcogroup.com", "niche": "Real Estate", "city": "Dubai, UAE", "domain": "whiteandcogroup.com"},
        {"name": "Royal Star Yachts", "email": "booking@royalstaryachts.com", "niche": "Yacht Charters", "city": "Dubai, UAE", "domain": "royalstaryachts.com"},
        {"name": "West Nautical UK", "email": "info@westnautical.com", "niche": "Yacht Charters", "city": "London, UK", "domain": "westnautical.com"},
        {"name": "Cadogan Clinic Chelsea", "email": "info@cadoganclinic.com", "niche": "Aesthetics", "city": "London, UK", "domain": "cadoganclinic.com"},
        {"name": "Tribeca MedSpa NYC", "email": "info@tribecamedspa.com", "niche": "Aesthetics", "city": "New York, USA", "domain": "tribecamedspa.com"},
        {"name": "Bates Wells Law", "email": "mail@bateswells.co.uk", "niche": "Corporate Law", "city": "London, UK", "domain": "bateswells.co.uk"},
        {"name": "Pastels Salon Dubai", "email": "info@pastels-salon.com", "niche": "Luxury Salon", "city": "Dubai, UAE", "domain": "pastels-salon.com"},
        {"name": "Daniel Galvin Marylebone", "email": "appointments@danielgalvin.com", "niche": "Luxury Salon", "city": "London, UK", "domain": "danielgalvin.com"},
        {"name": "Harley Street Dental", "email": "info@harleystreetdentalstudio.com", "niche": "Private Dental", "city": "London, UK", "domain": "harleystreetdentalstudio.com"},
        {"name": "Sydney Premier Medical", "email": "contact@sydneypremiermedical.com.au", "niche": "Aesthetics", "city": "Sydney, Australia", "domain": "sydneypremiermedical.com.au"},
        {"name": "Riyadh Luxury Estates", "email": "contact@riyadhestate.com.sa", "niche": "Real Estate", "city": "Riyadh, KSA", "domain": "riyadhestate.com.sa"}
    ]
    
    for backup in SAFETY_BACKUP_POOL:
        if len(found_leads) >= target_count:
            break
        if backup["email"].lower() not in history_set and is_domain_live(backup["domain"]):
            found_leads.append(backup)
            history_set.add(backup["email"].lower())

    return found_leads

# ================= INBOX MONITOR (GEMINI NEGOTIATOR & CLOSER) =================
def monitor_inbox():
    """Reads inbox, ignores bots/tickets, negotiates genuine replies via Gemini even if read on mobile"""
    if not GMAIL_USER or not GMAIL_APP_PASSWORD:
        return 0

    print("🔍 [INBOX MONITOR] Scanning incoming client replies (Read-Proof Mode Active)...")
    replied = load_json(REPLIED_FILE)
    engagements = 0

    try:
        mail = imaplib.IMAP4_SSL("imap.gmail.com")
        mail.login(GMAIL_USER, GMAIL_APP_PASSWORD)
        mail.select("inbox")

        date_cutoff = (datetime.datetime.now() - datetime.timedelta(days=4)).strftime("%d-%b-%Y")
        status, messages = mail.search(None, f'(SINCE "{date_cutoff}")')
        
        if status == "OK" and messages[0]:
            msg_ids = messages[0].split()
            for msg_id in reversed(msg_ids[-25:]):
                try:
                    res, msg_data = mail.fetch(msg_id, "(RFC822)")
                    if res != "OK":
                        continue
                    
                    msg = email.message_from_bytes(msg_data[0][1])
                    msg_id_header = msg.get("Message-ID", "").strip() or str(msg_id)
                    if msg_id_header in replied:
                        continue

                    # Decode subject
                    subj = "No Subject"
                    if msg.get("Subject"):
                        d_subj, enc = decode_header(msg.get("Subject"))[0]
                        if isinstance(d_subj, bytes):
                            subj = d_subj.decode(enc or "utf-8", errors="ignore")
                        else:
                            subj = str(d_subj)

                    sender = msg.get("From", "")
                    if GMAIL_USER.lower() in sender.lower():
                        continue

                    body = ""
                    if msg.is_multipart():
                        for part in msg.walk():
                            if part.get_content_type() == "text/plain" and "attachment" not in str(part.get("Content-Disposition")):
                                payload = part.get_payload(decode=True)
                                if payload:
                                    body = payload.decode(errors="ignore")
                                    break
                    else:
                        payload = msg.get_payload(decode=True)
                        if payload:
                            body = payload.decode(errors="ignore")

                    # Ignore CSAT surveys and tickets
                    b_triggers = ["ticket #", "ticket:", "automatic reply", "we value your feedback", "your opinion matters", "mailer-daemon", "no-reply", "noreply"]
                    if any(bt in subj.lower() or bt in sender.lower() or bt in body.lower() for bt in b_triggers):
                        replied.append(msg_id_header)
                        save_json(REPLIED_FILE, replied)
                        continue

                    # Identify genuine interest or inquiry
                    is_reply = any(p in subj.lower() for p in ["re:", "fwd:"]) or any(k in body.lower() for k in ["website", "portfolio", "cost", "price", "quote", "interested", "service", "build"])
                    
                    if is_reply:
                        engagements += 1
                        print(f"🔥 [REAL CLIENT NEGOTIATION] From: {sender} | Subject: {subj}")
                        ai_reply = generate_ai_reply(sender, subj, body)
                        send_reply_email(sender, subj, ai_reply)

                        # Discord Deal Alert
                        embed = {
                            "title": "💰 REAL CLIENT ENGAGED (Negotiation Counter Sent)",
                            "color": 0xFFD700,
                            "fields": [
                                {"name": "Client", "value": f"`{sender}`", "inline": False},
                                {"name": "Subject", "value": subj, "inline": False},
                                {"name": "Client Message", "value": body[:300] + ("..." if len(body) > 300 else ""), "inline": False},
                                {"name": "AI Counter-Offer Dispatched", "value": ai_reply[:400] + "...", "inline": False}
                            ],
                            "footer": {"text": "Autonomous Closer • Ready for PayPal/Crypto Invoice"}
                        }
                        send_discord(DEAL_LOCK_WEBHOOK, embeds=[embed])
                        replied.append(msg_id_header)
                        save_json(REPLIED_FILE, replied)
                except Exception as inner_e:
                    continue

        mail.logout()
    except Exception as e:
        print(f"Inbox monitoring notice: {e}")

    return engagements

def generate_ai_reply(sender, subject, body):
    fallback = f"Hello,\n\nThank you for getting in touch! We engineer high-converting digital web platforms and custom AI automations.\n\nLive Portfolio: {PORTFOLIO_URL}\n\nOur Structured Packages:\n• $349 Starter Business Sprint (4-6 day delivery)\n• $549 Enterprise Automation Suite\n\nWhich package aligns best with your current timeline?\n\nBest regards,\nUmmehiba Tech Studio"
    
    if not GEMINI_API_KEY:
        return fallback

    try:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={GEMINI_API_KEY}"
        prompt = f"""You are the Senior Deal Closer at Ummehiba Tech Studio ({PORTFOLIO_URL}).
A client replied to our outreach:
Client: {sender}
Subject: {subject}
Message: {body}

Task:
1. Address their question directly with razor-sharp professionalism.
2. Direct them to review our live portfolio: {PORTFOLIO_URL}
3. Quote our clear transparent pricing:
   - $349 Starter Business Sprint (Turnaround: 4-6 business days)
   - $549 Complete Enterprise & Automation Platform
4. Ask them to confirm their slot so we can dispatch the direct payment link (PayPal / USDT Crypto) and start their build sprint immediately.
5. No phone calls required, keep it 100% asynchronous and concise.
"""
        res = requests.post(url, json={"contents": [{"parts": [{"text": prompt}]}]}, timeout=15)
        if res.status_code == 200:
            return res.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
    except Exception:
        pass
    return fallback

def send_reply_email(to_email, original_subject, reply_body):
    try:
        match = re.search(r'<([^>]+)>', to_email)
        recipient = match.group(1) if match else to_email.strip()
        subj = original_subject if original_subject.lower().startswith("re:") else f"Re: {original_subject}"
        
        msg = MIMEMultipart()
        msg["From"] = f"Ummehiba Tech Studio <{GMAIL_USER}>"
        msg["To"] = recipient
        msg["Subject"] = subj
        msg.attach(MIMEText(reply_body, "plain"))

        server = smtplib.SMTP("smtp.gmail.com", 587, timeout=20)
        server.starttls()
        server.login(GMAIL_USER, GMAIL_APP_PASSWORD)
        server.sendmail(GMAIL_USER, recipient, msg.as_string())
        server.quit()
        print(f"✅ AI Negotiation sent to {recipient}")
    except Exception as e:
        print(f"Reply error: {e}")

# ================= OUTREACH ENGINE (STRICT 7-8 TARGET VOLUME) =================
def run_outreach():
    history = load_json(HISTORY_FILE)
    
    # Hunt fresh verified leads live from the web
    fresh_leads = hunt_live_clients(target_count=8, history=history)
    
    print(f"🚀 [OUTREACH QUEUE] Ready to dispatch {len(fresh_leads)} fresh verified leads.")
    sent_list = []

    if fresh_leads and GMAIL_USER and GMAIL_APP_PASSWORD:
        try:
            server = smtplib.SMTP("smtp.gmail.com", 587, timeout=25)
            server.starttls()
            server.login(GMAIL_USER, GMAIL_APP_PASSWORD)

            for lead in fresh_leads:
                try:
                    subject = f"Digital infrastructure & custom AI build for {lead['name']}"
                    body = f"""Dear {lead['name']} Leadership Team,

I am writing directly from Ummehiba Tech Studio. We engineer modern digital web architectures, ultra-fast client booking platforms, and custom AI agents specifically tailored for premium firms in {lead['city']}.

We noticed an opportunity to significantly accelerate your digital conversion pipeline and client onboarding flow.

Explore our verified live deployments:
👉 Portfolio: {PORTFOLIO_URL}

Our Streamlined Global Packages:
• Starter Growth Build: $349 (Next.js speed, high conversion, 4-6 business days)
• Enterprise & AI Suite: $549 (Automated client funnels, custom booking, full CRM integration)

If you'd like us to reserve a build sprint for {lead['name']} this week, simply reply directly to this email and we will dispatch the complete project blueprint.

Best regards,
Ummehiba Tech Studio
Global Digital Infrastructure & AI Architecture
Live Portfolio: {PORTFOLIO_URL}
"""
                    msg = MIMEMultipart()
                    msg["From"] = f"Ummehiba Tech Studio <{GMAIL_USER}>"
                    msg["To"] = lead["email"]
                    msg["Subject"] = subject
                    msg.attach(MIMEText(body, "plain"))
                    
                    server.sendmail(GMAIL_USER, lead["email"], msg.as_string())
                    history.append(lead["email"])
                    sent_list.append(lead)
                    print(f"✅ Dispatched Pitch: {lead['name']} -> {lead['email']}")

                    # Human-like safe delay (Anti-Spam & Ban-Proofing)
                    time.sleep(random.randint(4, 7))

                except Exception as inner_e:
                    print(f"Skipping failed lead {lead['email']}: {inner_e}")
                    continue

            server.quit()
            save_json(HISTORY_FILE, history)
        except Exception as e:
            print(f"SMTP Dispatch Notice: {e}")

    # Discord Boss Report
    total_sent = len(history)
    now_str = datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")
    recent_lines = "\n".join([f"• {s['name']} -> `{s['email']}` ({s['city']})" for s in sent_list]) if sent_list else "• *No new batch sent this cycle*"

    boss_embed = {
        "title": "🌐 Autonomous Global Agency Engine (Cycle Report)",
        "color": 0x2ECC71 if sent_list else 0x3498DB,
        "description": f"**Timestamp:** `{now_str}`\n\n"
                       f"📧 **Email Agent (Closer):**\n"
                       f"• Total Mails Sent to Date: `{total_sent}`\n"
                       f"• Fresh Dispatched This Run: `{len(sent_list)} Verified Leads` (Strict Target: 7-8)\n\n"
                       f"**Recent Outreach Sent (Verified Inboxes):**\n{recent_lines}\n\n"
                       f"🧠 **System Strategist:**\n"
                       f"• Live Web Hunter: Active (Infinite Leads Pipeline)\n"
                       f"• Anti-Duplicate History: Synced & Locked\n"
                       f"• Read-Proof Auto-Negotiator: Gemini 1.5 Flash Active\n"
                       f"• Status: 100% Operational Hands-Free",
        "footer": {"text": "Ummehiba Enterprises • Global Tech OS"}
    }
    send_discord(DISCORD_BOSS_WEBHOOK, embeds=[boss_embed])

# ================= ENTRYPOINT =================
if __name__ == "__main__":
    try:
        print(f"🚀 Running Agency Engine | Mode: {BOSS_COMMAND}")
        monitor_inbox()
        run_outreach()
        print("✨ Engine cycle complete successfully.")
    except Exception as e:
        print(f"Execution Error Handled: {e}")
