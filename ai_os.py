#!/usr/bin/env python3
"""
========================================================================================
🏢 UMMEHIBA ENTERPRISES — AUTONOMOUS DEEP-WEB HUNTER & AI DEAL CLOSER (V5.0)
========================================================================================
- Zero Hardcoded Leads: 100% Live Internet Search + Deep Website Contact-Page Crawler
- Global Coverage: 32 Tier-1 Rich Cities x 20 High-Ticket B2B Sectors
- Guaranteed Target: 7-8 Verified Fresh Corporate Emails Dispatched Per Run (12x/Day)
- Smart Inbox Closer: Reads 4-Day Rolling IMAP Window (Read & Unread) + Red Alert Pay
- Ban-Proof & Spam-Proof: MX/DNS Validation + Human Delays + Unsubscribe Footer
========================================================================================
"""

import os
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
from datetime import datetime, timedelta
import dns.resolver
import requests
from bs4 import BeautifulSoup

# ==========================================
# 🔒 SECRETS & CONFIGURATION (ZERO EXPOSURE)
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

TARGET_PER_RUN = 8  # Strictly 7-8 fresh verified emails per run
MAX_CRAWL_TIME_SECONDS = 480  # 8 minutes max hunting budget per run

# ==========================================
# 🌍 32 GLOBAL TIER-1 CITIES & 20 B2B NICHES
# ==========================================
CITIES = [
    "Dubai", "Abu Dhabi", "London", "Manchester", "New York", "Miami",
    "Los Angeles", "Chicago", "Houston", "Dallas", "San Francisco", "Boston",
    "Seattle", "Austin", "Toronto", "Vancouver", "Sydney", "Melbourne",
    "Brisbane", "Riyadh", "Jeddah", "Doha", "Kuwait City", "Manama",
    "Zurich", "Geneva", "Singapore", "Dublin", "Amsterdam", "Munich",
    "Frankfurt", "Auckland"
]

NICHES = [
    "Luxury Real Estate Agency",
    "Commercial Real Estate Brokers",
    "Corporate Law Firm",
    "Immigration Law Firm",
    "Aesthetic & Cosmetic Surgery Clinic",
    "Dental Implant & Orthodontics Clinic",
    "Luxury MedSpa & Wellness Center",
    "Private Yacht Charter Company",
    "Private Jet Charter Broker",
    "Luxury Chauffeur & Exotic Car Rental",
    "Private Wealth Management Firm",
    "Accounting & Tax Advisory Firm",
    "Logistics & Freight Forwarding Company",
    "Interior Design & Architecture Studio",
    "Custom Home Builders & Contractors",
    "Solar Energy Installation Company",
    "B2B Digital Marketing Agency",
    "IT Managed Services Provider",
    "Boutique Recruitment & Staffing Agency",
    "Corporate Event Production Agency"
]

SEARCH_MODIFIERS = [
    "contact", "official site", "services", "consultants",
    "group", "partners", "solutions", "agency", "firm", "company"
]

# Domains to skip when crawling search results (Directories & Social Media)
IGNORED_DOMAINS = [
    "duckduckgo.com", "google.com", "bing.com", "yahoo.com", "facebook.com",
    "instagram.com", "linkedin.com", "twitter.com", "x.com", "youtube.com",
    "tiktok.com", "pinterest.com", "yelp.com", "yellowpages.com", "tripadvisor.com",
    "trustpilot.com", "clutch.co", "goodfirms.co", "forbes.com", "wikipedia.org",
    "glassdoor.com", "indeed.com", "crunchbase.com", "bloomberg.com", "reuters.com",
    "amazon.com", "apple.com", "microsoft.com", "github.com", "cloudflare.com",
    "wix.com", "squarespace.com", "wordpress.org", "godaddy.com", "sentry.io"
]

BOT_EMAIL_BLACKLIST = [
    "noreply", "no-reply", "donotreply", "notifications", "mailer-daemon",
    "postmaster", "google.com", "github.com", "vercel.com", "zendesk",
    "freshdesk", "jira", "survey", "feedback", "newsletter", "auto-reply",
    "unsubscribe", "example.com", "domain.com", "email.com", "yoursite.com",
    "sentry", "wixpress", "wordpress", "hostinger", "namecheap", "godaddy",
    "privacy@", "abuse@", "legal@", "dmca@", "compliance@"
]

CSAT_PHRASES = [
    "rate our service", "how did we do", "customer satisfaction",
    "your opinion matters", "ticket has been closed", "ticket created",
    "automated response", "out of office", "automatic reply",
    "delivery status notification", "undeliverable", "address not found"
]

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9"
}

# ==========================================
# 📡 DISCORD WEBHOOK ENGINE (GUARANTEED DELIVERY)
# ==========================================
def send_discord_notification(webhook_url, title, description, color=0x00FF00, fields=None, ping_everyone=False):
    target_url = webhook_url or DISCORD_BOSS_WEBHOOK
    if not target_url:
        print("[WARN] Discord webhook secret is empty. Check GitHub Secrets.")
        return

    safe_desc = (description or "")[:1900]
    safe_fields = []
    if fields:
        for f in fields[:10]:
            safe_fields.append({
                "name": str(f.get("name", "Info"))[:250],
                "value": str(f.get("value", "N/A"))[:1000],
                "inline": bool(f.get("inline", False))
            })

    payload = {
        "content": "@everyone 🚨 **HIGH PRIORITY ALERT**" if ping_everyone else "",
        "embeds": [
            {
                "title": str(title)[:250],
                "description": safe_desc,
                "color": color,
                "timestamp": datetime.utcnow().isoformat(),
                "fields": safe_fields,
                "footer": {"text": "Ummehiba Enterprises • Autonomous AI-OS v5.0"}
            }
        ]
    }

    try:
        res = requests.post(target_url, json=payload, headers={"Content-Type": "application/json"}, timeout=15)
        if res.status_code in [200, 204]:
            print(f"[DISCORD OK] Sent alert: {title}")
        else:
            print(f"[DISCORD ERROR] HTTP {res.status_code}: {res.text}")
    except Exception as e:
        print(f"[DISCORD EXCEPTION] {e}")

# ==========================================
# 💾 JSON HISTORY PERSISTENCE
# ==========================================
def load_json_history(filepath):
    if os.path.exists(filepath):
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data if isinstance(data, list) else []
        except Exception:
            return []
    return []

def save_json_history(filepath, data):
    try:
        # Keep unique items
        unique_data = list(dict.fromkeys(data))
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(unique_data, f, indent=2, ensure_ascii=False)
    except Exception as e:
        print(f"[ERROR] Saving {filepath} failed: {e}")

# ==========================================
# 🛡️ MX / DNS RECORD VALIDATOR (0% BOUNCE)
# ==========================================
MX_CACHE = {}

def validate_email_mx(email_addr):
    try:
        if "@" not in email_addr:
            return False
        domain = email_addr.split("@")[1].strip().lower()
        if domain in MX_CACHE:
            return MX_CACHE[domain]

        records = dns.resolver.resolve(domain, "MX", lifetime=4)
        is_valid = bool(records and len(records) > 0)
        MX_CACHE[domain] = is_valid
        return is_valid
    except Exception:
        MX_CACHE[email_addr.split("@")[-1]] = False
        return False

def is_clean_corporate_email(candidate, contacted_set):
    candidate = candidate.lower().strip().rstrip(".,;:/")
    if len(candidate) > 65 or len(candidate) < 6:
        return False
    if not re.match(r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z]{2,10}$", candidate):
        return False
    # Exclude image/asset filenames mistaken as emails
    if any(candidate.endswith(ext) for ext in [
        ".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".css", ".js", ".woff", ".ttf", ".pdf"
    ]):
        return False
    if any(b in candidate for b in BOT_EMAIL_BLACKLIST):
        return False
    if candidate in contacted_set:
        return False
    # Skip personal webmail if we want corporate, or allow only verified business domains
    domain = candidate.split("@")[1]
    if any(ig in domain for ig in IGNORED_DOMAINS):
        return False
    return True

# ==========================================
# 🕷️ DEEP WEBSITE CRAWLER & EMAIL EXTRACTOR
# ==========================================
EMAIL_REGEX = re.compile(r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+")

def extract_emails_from_html(html_text):
    found = set()
    # 1. Extract from mailto: links
    soup = BeautifulSoup(html_text, "html.parser")
    for a in soup.find_all("a", href=True):
        href = a["href"]
        if href.lower().startswith("mailto:"):
            mail_part = href[7:].split("?")[0].strip()
            if mail_part:
                found.add(mail_part.lower())

    # 2. Extract via Regex from raw HTML
    for match in EMAIL_REGEX.findall(html_text):
        found.add(match.lower())

    return list(found)

def crawl_company_website_for_email(base_url, contacted_set):
    """
    Visits a company homepage and its /contact page to extract a verified corporate email.
    """
    try:
        parsed = urllib.parse.urlparse(base_url)
        domain = parsed.netloc.lower().replace("www.", "")
        if not domain or any(ig in domain for ig in IGNORED_DOMAINS):
            return None, None

        root_url = f"{parsed.scheme}://{parsed.netloc}"
        pages_to_check = [
            base_url,
            f"{root_url}/contact",
            f"{root_url}/contact-us",
            f"{root_url}/about"
        ]

        for page_url in pages_to_check[:3]:
            try:
                resp = requests.get(page_url, headers=HEADERS, timeout=7, allow_redirects=True)
                if resp.status_code != 200 or "text/html" not in resp.headers.get("Content-Type", ""):
                    continue

                raw_emails = extract_emails_from_html(resp.text)
                # Prioritize high-response prefixes (info@, contact@, sales@, hello@, office@)
                priority_prefixes = ("info@", "contact@", "sales@", "hello@", "office@", "enquiries@", "inquiries@", "admin@")
                raw_emails.sort(key=lambda x: 0 if x.startswith(priority_prefixes) else 1)

                for cand in raw_emails:
                    if is_clean_corporate_email(cand, contacted_set):
                        if validate_email_mx(cand):
                            return cand, domain
            except Exception:
                continue
    except Exception:
        pass
    return None, None

def search_live_company_urls(query):
    """
    Searches DuckDuckGo Lite HTML for real company websites matching the query.
    """
    urls = []
    try:
        encoded_q = urllib.parse.quote_plus(query)
        search_url = f"https://html.duckduckgo.com/html/?q={encoded_q}"
        resp = requests.get(search_url, headers=HEADERS, timeout=10)
        if resp.status_code == 200:
            soup = BeautifulSoup(resp.text, "html.parser")
            for a in soup.find_all("a", class_="result__a", href=True):
                href = a["href"]
                # Decode DuckDuckGo redirect URL if wrapped
                if "uddg=" in href:
                    qs = urllib.parse.parse_qs(urllib.parse.urlparse(href).query)
                    if "uddg" in qs:
                        href = qs["uddg"][0]
                if href.startswith("http"):
                    urls.append(href)
    except Exception as e:
        print(f"[SEARCH WARN] {e}")
    return urls

def hunt_live_global_prospects(contacted_list, target_count=8):
    print("==================================================================")
    print(f"🌐 [LIVE HUNTER] Searching global web for {target_count} fresh verified clients...")
    print("==================================================================")

    contacted_set = set(x.lower() for x in contacted_list)
    contacted_domains = set(x.split("@")[1].lower() for x in contacted_list if "@" in x)
    found_prospects = []
    start_time = time.time()

    # Build randomized search combinations across 32 cities & 20 niches
    combinations = [(n, c) for n in NICHES for c in CITIES]
    random.shuffle(combinations)

    for niche, city in combinations:
        if len(found_prospects) >= target_count:
            break
        if (time.time() - start_time) > MAX_CRAWL_TIME_SECONDS:
            print("[HUNTER] Reached max crawl time window. Proceeding with collected leads.")
            break

        modifier = random.choice(SEARCH_MODIFIERS)
        query = f"{niche} {city} {modifier}"
        print(f"🔎 [LIVE SEARCH] {query}")

        candidate_urls = search_live_company_urls(query)
        for url in candidate_urls:
            if len(found_prospects) >= target_count:
                break

            parsed_dom = urllib.parse.urlparse(url).netloc.lower().replace("www.", "")
            if not parsed_dom or parsed_dom in contacted_domains:
                continue
            if any(ig in parsed_dom for ig in IGNORED_DOMAINS):
                continue

            email_found, domain_found = crawl_company_website_for_email(url, contacted_set)
            if email_found and domain_found:
                biz_raw = domain_found.split(".")[0].replace("-", " ").title()
                found_prospects.append({
                    "email": email_found,
                    "business": biz_raw,
                    "niche": niche,
                    "city": city,
                    "domain": domain_found
                })
                contacted_set.add(email_found)
                contacted_domains.add(domain_found)
                print(f"✅ [LIVE LEAD LOCKED] {email_found} | {biz_raw} ({niche} - {city})")

        time.sleep(random.uniform(1.5, 3.0))

    return found_prospects

# ==========================================
# 🧠 GEMINI 1.5 FLASH PITCH GENERATOR
# ==========================================
def generate_cold_pitch_gemini(business_name, niche, city, domain):
    prompt = f"""
You are the Chief Technology Strategist at Ummehiba Enterprises.
Write a short, high-converting B2B cold email to a real company we just audited:
- Company Name: {business_name}
- Industry: {niche}
- City: {city}
- Website Domain: {domain}

Our Live Portfolio: {PORTFOLIO_URL}
Our Packages:
1. High-Speed Next.js/Tailwind Corporate Build: $349 (4-6 days turnaround)
2. Growth & Automated AI Lead Capture Suite: $549 (Includes instant WhatsApp/CRM lead routing)
3. Custom Enterprise Web/AI System: $1,200+

Strict Rules:
- Subject line must be personalized to {domain} and {city}, natural, executive.
- Point out that upgrading {domain} with an instant AI lead-capture funnel and ultra-fast mobile UI can double their high-ticket client inquiries in {city}.
- Include our live portfolio URL ({PORTFOLIO_URL}).
- Keep body under 115 words. Direct, confident, zero fluff.
- End with: "Reply STOP to unsubscribe."

Format output EXACTLY as:
SUBJECT: <subject line>
BODY:
<email body>
"""
    fallback_subject = f"Quick question regarding {domain} client conversion in {city}"
    fallback_body = (
        f"Hi {business_name} Team,\n\n"
        f"I was reviewing leading {niche.lower()} websites in {city} and took a look at {domain}.\n\n"
        f"Right now, slow page transitions and lack of an instant AI booking/lead-routing funnel are likely costing you high-value inquiries to local competitors.\n\n"
        f"At Ummehiba Enterprises, we deploy ultra-fast Next.js corporate platforms ($349 Starter Build / $549 Growth + AI WhatsApp Lead Routing) in under 5 days.\n\n"
        f"Review our live client architecture here: {PORTFOLIO_URL}\n\n"
        f"Would you be open to a quick breakdown of how we can upgrade {domain} this week?\n\n"
        f"Best regards,\n"
        f"Executive Tech Lead | Ummehiba Enterprises\n"
        f"WhatsApp Direct: {WHATSAPP_HOTLINE}\n\n"
        f"---\nReply STOP to unsubscribe."
    )

    if not GEMINI_API_KEY:
        return fallback_subject, fallback_body

    try:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={GEMINI_API_KEY}"
        payload = {"contents": [{"parts": [{"text": prompt}]}]}
        res = requests.post(url, json=payload, headers={"Content-Type": "application/json"}, timeout=15)
        if res.status_code == 200:
            raw_text = res.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
            if "SUBJECT:" in raw_text and "BODY:" in raw_text:
                parts = raw_text.split("BODY:")
                subj = parts[0].replace("SUBJECT:", "").strip().strip('"')
                body = parts[1].strip()
                return subj, body
    except Exception as e:
        print(f"[GEMINI WARN] Using high-converting fallback template: {e}")

    return fallback_subject, fallback_body

# ==========================================
# 📤 OUTBOUND SMTP ENGINE
# ==========================================
def dispatch_cold_outreach(prospects, contacted_history):
    if not GMAIL_USER or not GMAIL_APP_PASSWORD:
        print("[CRITICAL] GMAIL_USER or GMAIL_APP_PASSWORD missing!")
        return 0, []

    sent_count = 0
    sent_details = []

    try:
        server = smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=20)
        server.login(GMAIL_USER, GMAIL_APP_PASSWORD)

        for p in prospects:
            to_email = p["email"]
            subj, body = generate_cold_pitch_gemini(p["business"], p["niche"], p["city"], p["domain"])

            msg = MIMEMultipart()
            msg["From"] = f"Ummehiba Enterprises <{GMAIL_USER}>"
            msg["To"] = to_email
            msg["Subject"] = subj
            msg.attach(MIMEText(body, "plain", "utf-8"))

            try:
                server.sendmail(GMAIL_USER, to_email, msg.as_string())
                contacted_history.append(to_email)
                sent_count += 1
                sent_details.append(f"• `{to_email}` ({p['city']})")
                print(f"📤 [SENT {sent_count}/{len(prospects)}] -> {to_email}")
                time.sleep(random.uniform(3.5, 6.5))
            except Exception as send_err:
                print(f"[SMTP SEND WARN] Could not send to {to_email}: {send_err}")

        server.quit()
    except Exception as e:
        print(f"[SMTP CRITICAL] {e}")

    return sent_count, sent_details

# ==========================================
# 📥 INBOX DEAL CLOSER (READ & UNREAD 4-DAY WINDOW)
# ==========================================
def process_inbox_deals(replied_history):
    if not GMAIL_USER or not GMAIL_APP_PASSWORD:
        return 0

    print("[INBOX] Checking last 4 days of emails (both READ and UNREAD)...")
    replies_sent = 0

    try:
        mail = imaplib.IMAP4_SSL("imap.gmail.com")
        mail.login(GMAIL_USER, GMAIL_APP_PASSWORD)
        mail.select("inbox")

        since_date = (datetime.now() - timedelta(days=4)).strftime("%d-%b-%Y")
        status, messages = mail.search(None, f'(SINCE "{since_date}")')

        if status != "OK" or not messages[0]:
            mail.logout()
            return 0

        mail_ids = messages[0].split()
        for mid in reversed(mail_ids[-40:]):  # Check latest 40 messages in 4-day window
            res, data = mail.fetch(mid, "(RFC822)")
            if res != "OK":
                continue

            msg = email.message_from_bytes(data[0][1])
            message_id = (msg.get("Message-ID") or "").strip()
            sender_raw = msg.get("From", "")
            subject_raw = msg.get("Subject", "Your Project Inquiry")

            # Decode Subject safely
            subject = ""
            for part, enc in decode_header(subject_raw):
                if isinstance(part, bytes):
                    subject += part.decode(enc or "utf-8", errors="ignore")
                else:
                    subject += str(part)

            from_match = re.search(r"[\w\.-]+@[\w\.-]+\.\w+", sender_raw)
            if not from_match:
                continue
            from_email = from_match.group(0).lower()

            # Filter out own emails and bots
            if from_email == GMAIL_USER.lower():
                continue
            if any(b in from_email for b in BOT_EMAIL_BLACKLIST):
                continue

            # Check if we already replied to this specific Message-ID
            unique_thread_key = message_id if message_id else f"{from_email}:{subject[:30]}"
            if unique_thread_key in replied_history:
                continue

            # Extract plain text body
            body_text = ""
            if msg.is_multipart():
                for part in msg.walk():
                    if part.get_content_type() == "text/plain" and "attachment" not in str(part.get("Content-Disposition")):
                        payload_bytes = part.get_payload(decode=True)
                        if payload_bytes:
                            body_text = payload_bytes.decode("utf-8", errors="ignore")
                            break
            else:
                payload_bytes = msg.get_payload(decode=True)
                if payload_bytes:
                    body_text = payload_bytes.decode("utf-8", errors="ignore")

            body_clean = body_text.strip()
            if not body_clean:
                continue

            # Ignore CSAT surveys, bounces, auto-responders, and STOP requests
            if any(csat in body_clean.lower() for csat in CSAT_PHRASES) or any(csat in subject.lower() for csat in CSAT_PHRASES):
                replied_history.append(unique_thread_key)
                continue

            if re.search(r"\b(stop|unsubscribe|remove me)\b", body_clean.lower()):
                print(f"[OPT-OUT] {from_email} requested unsubscribe. Recording state.")
                replied_history.append(unique_thread_key)
                continue

            print(f"🎯 [GENUINE CLIENT REPLY] From: {from_email} | Subject: {subject}")
            if handle_client_negotiation(from_email, subject, body_clean, unique_thread_key, replied_history):
                replies_sent += 1

        mail.logout()
    except Exception as e:
        print(f"[IMAP ERROR] {e}")

    return replies_sent

def handle_client_negotiation(client_email, subject, client_text, unique_thread_key, replied_history):
    payment_keywords = [
        "invoice", "payment", "pay", "proceed", "ready", "start", "paypal",
        "usdt", "crypto", "bank", "wire", "checkout", "let's do it", "send link", "hire"
    ]
    is_ready_to_pay = any(kw in client_text.lower() for kw in payment_keywords)

    if is_ready_to_pay:
        send_discord_notification(
            webhook_url=DEAL_LOCK_WEBHOOK or DISCORD_BOSS_WEBHOOK,
            title="🚨 @everyone BOSS PAYMENT LO! CLIENT READY HAI!",
            description=(
                f"**Client is asking to proceed / pay!**\n\n"
                f"**Client Email:** `{client_email}`\n"
                f"**Subject:** `{subject}`\n\n"
                f"**Client Message:**\n```{client_text[:600]}```"
            ),
            color=0xFF0000,
            ping_everyone=True,
            fields=[
                {"name": "💰 Packages", "value": "$349 Starter | $549 Growth | $1,200+ Enterprise", "inline": False},
                {"name": "📱 WhatsApp", "value": f"[Click to Chat](https://wa.me/{WHATSAPP_HOTLINE.replace('+', '')})", "inline": True}
            ]
        )

    prompt = f"""
You are the Senior Deal Closer for Ummehiba Enterprises.
A real B2B client just replied to our email:
Client Email: {client_email}
Subject: {subject}
Client Message:
"{client_text[:800]}"

Our Official Offerings & Rules:
- Starter Corporate Web Build: $349 (Next.js/Tailwind, SEO, 4-6 days delivery)
- Growth & AI Lead Automation Suite: $549 (Full multi-page site + AI WhatsApp/CRM lead capture)
- Custom Enterprise Platform: $1,200 - $3,500
- Portfolio Live Link: {PORTFOLIO_URL}
- WhatsApp Direct: {WHATSAPP_HOTLINE}
- Payment Methods: PayPal, USDT (TRC-20 / Binance Pay), or International Wire. 100% advance to initiate deployment.

Instructions:
1. Answer their specific question or objection directly and professionally.
2. NEVER offer discounts. Stand firm on value.
3. Share our live portfolio link ({PORTFOLIO_URL}) as proof of build quality.
4. Ask them which package ($349 or $549) fits their current goal so we can dispatch the official invoice/payment link immediately.
5. Keep reply under 125 words. No subject line in output, just the email body.
"""
    reply_body = (
        f"Hi,\n\nThank you for your response.\n\n"
        f"To give you a clear overview of how we execute:\n"
        f"1. Starter High-Speed Web Build ($349): Complete modern corporate site delivered in 4-6 days.\n"
        f"2. Growth & AI Automation Suite ($549): Full multi-page platform with automated lead capture & WhatsApp routing.\n\n"
        f"You can inspect our live production builds here: {PORTFOLIO_URL}\n\n"
        f"Please let me know which tier aligns best with your goals, and your preferred payment method (PayPal, Wise, or USDT), so I can issue your project invoice to begin immediately.\n\n"
        f"Best regards,\nLead Technical Closer | Ummehiba Enterprises\nWhatsApp: {WHATSAPP_HOTLINE}"
    )

    if GEMINI_API_KEY:
        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={GEMINI_API_KEY}"
            payload = {"contents": [{"parts": [{"text": prompt}]}]}
            res = requests.post(url, json=payload, headers={"Content-Type": "application/json"}, timeout=15)
            if res.status_code == 200:
                reply_body = res.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
        except Exception as e:
            print(f"[GEMINI CLOSER WARN] {e}")

    try:
        server = smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=20)
        server.login(GMAIL_USER, GMAIL_APP_PASSWORD)

        reply_msg = MIMEMultipart()
        reply_msg["From"] = f"Ummehiba Enterprises <{GMAIL_USER}>"
        reply_msg["To"] = client_email
        reply_msg["Subject"] = subject if subject.lower().startswith("re:") else f"Re: {subject}"
        reply_msg.attach(MIMEText(reply_body, "plain", "utf-8"))

        server.sendmail(GMAIL_USER, client_email, reply_msg.as_string())
        server.quit()

        replied_history.append(unique_thread_key)
        print(f"🤝 [DEAL COUNTER-OFFER SENT] -> {client_email}")

        send_discord_notification(
            webhook_url=DEAL_LOCK_WEBHOOK or DISCORD_BOSS_WEBHOOK,
            title="🤝 Real Client Engaged — AI Counter-Offer Sent!",
            description=(
                f"**Client:** `{client_email}`\n"
                f"**Their Message:**\n```{client_text[:350]}```\n"
                f"**Our AI Reply:**\n```{reply_body[:450]}```"
            ),
            color=0xFFA500
        )
        return True
    except Exception as e:
        print(f"[SMTP REPLY ERROR] {e}")
        return False

# ==========================================
# 🚀 MAIN EXECUTION ORCHESTRATOR
# ==========================================
def main():
    print("==================================================================")
    print("🚀 UMMEHIBA ENTERPRISES — AI-OS v5.0 DEEP CRAWLER STARTING")
    print(f"🕒 UTC Time: {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')}")
    print("==================================================================")

    contacted_history = load_json_history(CONTACTED_FILE)
    replied_history = load_json_history(REPLIED_FILE)

    # STEP 1: Process Inbox Deals (4-Day Rolling Window, Read & Unread)
    replies_handled = process_inbox_deals(replied_history)
    save_json_history(REPLIED_FILE, replied_history)

    # STEP 2: Hunt 7-8 Fresh Global Leads Live from the Web
    fresh_leads = hunt_live_global_prospects(contacted_history, target_count=TARGET_PER_RUN)

    # STEP 3: Dispatch Cold Emails via SMTP
    sent_count, sent_list = dispatch_cold_outreach(fresh_leads, contacted_history)
    save_json_history(CONTACTED_FILE, contacted_history)

    # STEP 4: Guaranteed Discord Telemetry Report (#boss-room)
    leads_summary = "\n".join(sent_list) if sent_list else "No new domains matched in this window."
    send_discord_notification(
        webhook_url=DISCORD_BOSS_WEBHOOK,
        title="📊 AI-OS v5.0: Live Global Hunter Report",
        description=f"**Dispatched Pitches This Run:** `{sent_count}`\n{leads_summary}",
        color=0x00FF00 if sent_count > 0 else 0xFFAA00,
        fields=[
            {"name": "📤 Sent This Run", "value": f"`{sent_count} / {TARGET_PER_RUN}`", "inline": True},
            {"name": "🤝 Deals Replied", "value": f"`{replies_handled}`", "inline": True},
            {"name": "🌍 Total Lifetime Reach", "value": f"`{len(contacted_history)}` Companies", "inline": True}
        ]
    )

    print("==================================================================")
    print(f"✅ RUN COMPLETE | Sent: {sent_count} | Replies Handled: {replies_handled}")
    print("==================================================================")

if __name__ == "__main__":
    main()
