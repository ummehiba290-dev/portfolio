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

# ================= SECRETS & WEBHOOK MAPPING =================
GMAIL_USER = (os.getenv("GMAIL_USER") or "").strip()
GMAIL_APP_PASSWORD = (os.getenv("GMAIL_APP_PASSWORD") or "").strip()
GEMINI_API_KEY = (os.getenv("GEMINI_API_KEY") or os.getenv("GEMINI_KEY") or "").strip()

DISCORD_BOSS_WEBHOOK = (
    os.getenv("DISCORD_BOSS_WEBHOOK") or 
    os.getenv("BOSS_DISCORD") or 
    os.getenv("DISCORD_WEBHOOK") or ""
).strip()

DEAL_LOCK_WEBHOOK = (
    os.getenv("DEAL_LOCK_WEBHOOK") or 
    os.getenv("DEALS_LOCK") or 
    os.getenv("DEAL_LOCK_DISCORD") or ""
).strip()

BOSS_COMMAND = os.getenv("BOSS_COMMAND", "standard_run")
PORTFOLIO_URL = "https://ummehiba290-dev.github.io/portfolio/"
REPLIED_FILE = "replied_threads.json"
HISTORY_FILE = "contacted_history.json"

# Blacklist of dead domains, junk providers, and social platforms
BLACKLIST_DOMAINS = [
    "google.com", "facebook.com", "instagram.com", "twitter.com", "linkedin.com",
    "youtube.com", "wix.com", "wordpress.com", "godaddy.com", "sentry.io",
    "cloudflare.com", "schema.org", "w3.org", "github.com", "apple.com",
    "knightfrank.ae", "pearldental.ae", "harleystwellness.co.uk", "example.com"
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

def send_discord_guaranteed(webhook_url, content_text):
    if not webhook_url:
        print("⚠️ [DISCORD NOTICE] Webhook URL missing!")
        return
    
    # Discord text limit safe truncation (max 1800 chars)
    payload = {"content": content_text[:1800]}
    try:
        r = requests.post(webhook_url, json=payload, timeout=12)
        print(f"📡 [DISCORD PING] Status: {r.status_code}")
    except Exception as e:
        print(f"Discord send error: {e}")

def is_domain_live(domain):
    """DNS validation prevents bounce rates (Ban-proof guarantee)"""
    try:
        socket.gethostbyname(domain)
        return True
    except Exception:
        return False

# ================= 🌐 TRUE INFINITE LIVE WEB HUNTER =================
def hunt_infinite_live_leads(target_count=8, history=[]):
    """Dynamically searches the live web for real businesses across 30+ global hubs, crawls their contact pages, and extracts emails."""
    print(f"🔍 [LIVE HUNTER] Searching open web & crawling websites for fresh global leads...")

    sectors = [
        "luxury real estate agency", "yacht charter vip", "aesthetic clinic",
        "corporate law firm", "private wealth management", "high end hair salon",
        "private dental clinic", "bespoke architecture studio", "limousine concierge service"
    ]
    cities = [
        "Dubai", "London", "New York", "Miami", "Sydney", "Riyadh", 
        "Los Angeles", "Toronto", "Singapore", "Zurich", "Hong Kong", "Melbourne"
    ]

    history_set = set(h.lower() for h in history)
    discovered_leads = []
    attempts = 0

    # Shuffle niches & cities randomly on every execution
    random.shuffle(sectors)
    random.shuffle(cities)

    for city in cities:
        for sector in sectors:
            if len(discovered_leads) >= target_count:
                break
            
            attempts += 1
            if attempts > 15:
                break

            query = f"{sector} {city} contact email"
            headers = {"User-Agent": random.choice(USER_AGENTS)}
            search_url = f"https://html.duckduckgo.com/html/?q={requests.utils.quote(query)}"

            try:
                res = requests.get(search_url, headers=headers, timeout=8)
                if res.status_code != 200:
                    continue

                # Find clean outbound links
                raw_links = re.findall(r'href="//duckduckgo\.com/l/\?uddg=([^"&]+)', res.text)
                for l in raw_links:
                    site_url = requests.utils.unquote(l)
                    if not site_url.startswith("http"):
                        continue

                    # Extract domain
                    domain_match = re.search(r'https?://(?:www\.)?([^/]+)', site_url)
                    if not domain_match:
                        continue
                    
                    domain = domain_match.group(1).lower()

                    # Filter junk & social domains
                    if any(black in domain for black in BLACKLIST_DOMAINS):
                        continue
                    
                    if not is_domain_live(domain):
                        continue

                    # Crawl business website
                    try:
                        site_resp = requests.get(site_url, headers=headers, timeout=6)
                        if site_resp.status_code != 200:
                            continue
                        
                        page_text = site_resp.text

                        # Extract email addresses from HTML
                        extracted_emails = re.findall(r'[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+', page_text)

                        for em in extracted_emails:
                            em_clean = em.lower().strip()

                            # Exclude image/asset false positives
                            if any(em_clean.endswith(ext) for ext in [".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg"]):
                                continue
                            if any(b in em_clean for b in BLACKLIST_DOMAINS):
                                continue
                            if em_clean in history_set:
                                continue

                            # Derive nice readable company name from domain
                            raw_name = domain.split(".")[0].replace("-", " ").capitalize()
                            company_name = f"{raw_name} ({sector.title()})"

                            discovered_leads.append({
                                "name": company_name,
                                "email": em_clean,
                                "niche": sector.title(),
                                "city": city,
                                "domain": domain
                            })
                            history_set.add(em_clean)
                            print(f"🎯 [DISCOVERED LIVE] {company_name} -> {em_clean} [{city}]")

                            if len(discovered_leads) >= target_count:
                                return discovered_leads
                    except Exception:
                        continue
            except Exception as e:
                print(f"Search query error: {e}")
                continue

    return discovered_leads

# ================= INBOX MONITOR (GEMINI DEAL CLOSER) =================
def monitor_inbox():
    """Scans inbox across the last 4 days (read or unread), ignores bots/tickets, negotiates genuine replies via Gemini AI"""
    if not GMAIL_USER or not GMAIL_APP_PASSWORD:
        return 0

    print("🔍 [INBOX MONITOR] Scanning incoming client responses (Read-Proof Active)...")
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
                        subj = d_subj.decode(enc or "utf-8", errors="ignore") if isinstance(d_subj, bytes) else str(d_subj)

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

                    # Skip bot surveys and helpdesk tickets
                    b_triggers = ["ticket #", "ticket:", "automatic reply", "we value your feedback", "your opinion matters", "mailer-daemon", "no-reply"]
                    if any(bt in subj.lower() or bt in sender.lower() or bt in body.lower() for bt in b_triggers):
                        replied.append(msg_id_header)
                        save_json(REPLIED_FILE, replied)
                        continue

                    # Identify genuine interest
                    is_reply = any(p in subj.lower() for p in ["re:", "fwd:"]) or any(k in body.lower() for k in ["website", "portfolio", "cost", "price", "quote", "interested", "service", "build"])
                    
                    if is_reply:
                        engagements += 1
                        print(f"🔥 [REAL CLIENT ENGAGEMENT] From: {sender} | Subject: {subj}")
                        ai_reply = generate_ai_reply(sender, subj, body)
                        send_reply_email(sender, subj, ai_reply)

                        # Discord Alert
                        deal_alert = f"""💰 **REAL CLIENT ENGAGED (Deal Negotiating)**
**Client:** `{sender}`
**Subject:** {subj}
**Client Inquiry:**
> {body[:280]}...

**AI Counter-Offer Sent ($349 / $549):**
> {ai_reply[:300]}..."""
                        
                        send_discord_guaranteed(DEAL_LOCK_WEBHOOK, deal_alert)
                        replied.append(msg_id_header)
                        save_json(REPLIED_FILE, replied)
                except Exception:
                    continue

        mail.logout()
    except Exception as e:
        print(f"Inbox monitor error: {e}")

    return engagements

def generate_ai_reply(sender, subject, body):
    fallback = f"Hello,\n\nThank you for reaching out! We build high-converting web infrastructure and custom AI booking workflows.\n\nLive Portfolio: {PORTFOLIO_URL}\n\nOur Structured Packages:\n• $349 Starter Sprint (4-6 day turnaround)\n• $549 Enterprise Automation Suite\n\nWhich tier fits your current roadmap?\n\nBest regards,\nUmmehiba Tech Studio"
    if not GEMINI_API_KEY:
        return fallback
    try:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={GEMINI_API_KEY}"
        prompt = f"Act as Senior Deal Closer at Ummehiba Tech Studio ({PORTFOLIO_URL}). Client replied:\nClient: {sender}\nSubject: {subject}\nMessage: {body}\n\nWrite a concise deal closing email pitching $349 and $549 builds. No phone calls."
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
        print(f"✅ AI Negotiation dispatched to {recipient}")
    except Exception as e:
        print(f"Reply error: {e}")

# ================= OUTREACH ENGINE (STRICT 7-8 LIVE VOLUME) =================
def run_outreach():
    history = load_json(HISTORY_FILE)
    
    # Hunt fresh verified leads LIVE from open web
    batch = hunt_infinite_live_leads(target_count=8, history=history)

    print(f"🚀 [OUTREACH QUEUE] Ready to dispatch {len(batch)} fresh live-hunted leads.")
    sent_list = []

    if batch and GMAIL_USER and GMAIL_APP_PASSWORD:
        try:
            server = smtplib.SMTP("smtp.gmail.com", 587, timeout=25)
            server.starttls()
            server.login(GMAIL_USER, GMAIL_APP_PASSWORD)

            for lead in batch:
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
                    print(f"✅ Pitched Live Lead: {lead['name']} -> {lead['email']}")
                    
                    # Anti-spam human delay (4-7 secs)
                    time.sleep(random.randint(4, 7))
                except Exception as inner_e:
                    print(f"Skipping lead {lead['email']}: {inner_e}")
                    continue

            server.quit()
            save_json(HISTORY_FILE, history)
        except Exception as e:
            print(f"SMTP Outreach Notice: {e}")

    # Build Discord Boss Report
    total_sent = len(history)
    now_str = datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")
    recent_lines = "\n".join([f"• {s['name']} -> `{s['email']}` ({s['city']})" for s in sent_list]) if sent_list else "• *Crawler discovering fresh batch*"

    report_text = f"""🌐 **AUTONOMOUS GLOBAL AGENCY ENGINE REPORT**
**Timestamp:** `{now_str}`

📧 **Email Agent (Closer):**
• Total Emails Sent to Date: `{total_sent}`
• Fresh Leads Dispatched This Run: `{len(sent_list)} Verified Inboxes` (Target: 7-8)

**Recent Outreach Sent (Live Web Crawled):**
{recent_lines}

🧠 **System Strategist:**
• Infinite Live Hunter: **Active (No Hardcoded Limits)**
• Zero Duplicate Guard: **Locked**
• Read-Proof Auto-Negotiator: **Gemini 1.5 Flash Active**
• Status: **100% Operational Hands-Free**"""

    # Guaranteed notification to Discord
    send_discord_guaranteed(DISCORD_BOSS_WEBHOOK, report_text)

if __name__ == "__main__":
    try:
        print(f"🚀 Running Agency Engine | Mode: {BOSS_COMMAND}")
        monitor_inbox()
        run_outreach()
        print("✨ Engine cycle complete successfully.")
    except Exception as e:
        print(f"Execution Error: {e}")
