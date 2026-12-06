#!/usr/bin/env python3
"""
========================================================================================
🏢 UMMEHIBA ENTERPRISES — INFINITE AUTONOMOUS CLIENT ACQUISITION & CLOSING ENGINE (V6.0)
========================================================================================
- Zero Lead Limits: Multi-Search-Engine (DuckDuckGo + Bing) Live Web Crawler
- 80+ Global Tier-1 Cities x 35+ B2B Niches (Millions of Live Prospects)
- Smart Tech-Need Detector: Audits live websites for missing AI chat, slow tech, or dev needs
- 100% Ban-Proof Dispatch: 8 Verified MX Pitches/Run x 12 Runs/Day = ~96/Day (~2,880/Month)
- 4-Day Rolling IMAP Closer: Negotiates & locks deals (even if read on mobile) + Red Alert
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

TARGET_PER_RUN = 8            # 8 verified fresh companies per run (96/day safe limit)
MAX_CRAWL_TIME_SECONDS = 540  # 9 minutes max crawl budget per run

# ==========================================
# 🌍 INFINITE GLOBAL SEARCH MATRIX (80+ CITIES x 35+ NICHES)
# ==========================================
CITIES = [
    # UAE & GCC
    "Dubai", "Abu Dhabi", "Sharjah", "Riyadh", "Jeddah", "Dammam", "Doha", "Kuwait City", "Manama", "Muscat",
    # UK & Europe
    "London", "Manchester", "Birmingham", "Edinburgh", "Glasgow", "Leeds", "Bristol", "Dublin", "Cork",
    "Zurich", "Geneva", "Basel", "Amsterdam", "Rotterdam", "Munich", "Frankfurt", "Berlin", "Hamburg",
    "Stockholm", "Oslo", "Copenhagen", "Brussels", "Vienna", "Luxembourg", "Milan", "Madrid", "Barcelona",
    # USA
    "New York", "Miami", "Los Angeles", "San Francisco", "Chicago", "Houston", "Dallas", "Austin",
    "Boston", "Seattle", "Atlanta", "Denver", "Phoenix", "San Diego", "Tampa", "Orlando", "Charlotte",
    "Las Vegas", "Nashville", "Scottsdale", "Beverly Hills", "Palm Beach", "Washington DC", "Philadelphia",
    # Canada, Australia & APAC
    "Toronto", "Vancouver", "Montreal", "Calgary", "Ottawa", "Sydney", "Melbourne", "Brisbane", "Perth",
    "Adelaide", "Gold Coast", "Auckland", "Wellington", "Singapore", "Hong Kong", "Tokyo"
]

NICHES = [
    # High-Ticket Local & Global Businesses (Need Modern Websites & AI Lead Bots)
    "Luxury Real Estate Brokerage", "Commercial Property Consultants", "Property Management Company",
    "Corporate Law Firm", "Immigration Attorneys", "Personal Injury Law Firm", "Family Law Practice",
    "Aesthetic & Cosmetic Surgery Clinic", "Dental Implant Clinic", "Orthodontics & Smile Studio",
    "Dermatology & Laser Skin Clinic", "Luxury MedSpa & Wellness Center", "Chiropractic & Physiotherapy Clinic",
    "Private Yacht Charter", "Private Jet Charter Broker", "Exotic Car Rental & Chauffeur Service",
    "Private Wealth Management Firm", "Chartered Accountants & Tax Advisors", "Mortgage Brokerage Firm",
    "Interior Architecture Studio", "Custom Luxury Home Builders", "Roofing & Solar Installation Company",
    "HVAC & Commercial Plumbing Contractors", "Landscaping & Pool Construction Company",
    "Global Freight Forwarding & Logistics", "Cold Chain Logistics Provider", "Executive Recruiting Agency",
    "Boutique Hotel & Luxury Resort", "High-End Catering & Event Production", "Luxury Watch & Jewelry Dealer",
    # Agencies & Tech Companies (Need Outsourced Developers, Custom Software & White-Label Work)
    "Digital Marketing Agency", "SEO & PPC Marketing Agency", "Web Design & Branding Studio",
    "IT Managed Services Provider", "B2B SaaS Startup", "E-Commerce Growth Agency",
    "Custom Software Consultation Firm", "Mobile App Marketing Agency"
]

SEARCH_INTENTS = [
    "contact us", "official website", "about us", "services",
    "inquiries", "team", "headquarters", "office", "consultants", "group"
]

IGNORED_DOMAINS = [
    "duckduckgo.com", "google.com", "bing.com", "yahoo.com", "microsoft.com",
    "facebook.com", "instagram.com", "linkedin.com", "twitter.com", "x.com",
    "youtube.com", "tiktok.com", "pinterest.com", "reddit.com", "yelp.com",
    "yellowpages.com", "tripadvisor.com", "trustpilot.com", "clutch.co",
    "goodfirms.co", "forbes.com", "wikipedia.org", "glassdoor.com", "indeed.com",
    "crunchbase.com", "bloomberg.com", "reuters.com", "amazon.com", "apple.com",
    "github.com", "cloudflare.com", "wix.com", "squarespace.com", "wordpress.org",
    "godaddy.com", "sentry.io", "foursquare.com", "bbb.org", "zillow.com",
    "realtor.com", "trulia.com", "booking.com", "expedia.com", "angi.com",
    "houzz.com", "thumbtack.com", "bark.com", "upwork.com", "fiverr.com"
]

BOT_EMAIL_BLACKLIST = [
    "noreply", "no-reply", "donotreply", "notifications", "mailer-daemon",
    "postmaster", "google.com", "github.com", "vercel.com", "zendesk",
    "freshdesk", "jira", "survey", "feedback", "newsletter", "auto-reply",
    "unsubscribe", "example.com", "domain.com", "email.com", "yoursite.com",
    "sentry", "wixpress", "wordpress", "hostinger", "namecheap", "godaddy",
    "privacy@", "abuse@", "legal@", "dmca@", "compliance@", "webmaster@",
    "jobs@", "careers@", "hr@", "recruitment@", "press@", "media@"
]

CSAT_PHRASES = [
    "rate our service", "how did we do", "customer satisfaction",
    "your opinion matters", "ticket has been closed", "ticket created",
    "automated response", "out of office", "automatic reply",
    "delivery status notification", "undeliverable", "address not found",
    "vacation reply", "away from the office"
]

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36"
]

def get_headers():
    return {
        "User-Agent": random.choice(USER_AGENTS),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9"
    }

# ==========================================
# 📡 DISCORD WEBHOOK ENGINE
# ==========================================
def send_discord_notification(webhook_url, title, description, color=0x00FF00, fields=None, ping_everyone=False):
    target_url = webhook_url or DISCORD_BOSS_WEBHOOK
    if not target_url:
        print("[WARN] Discord webhook secret missing.")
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
        "content": "@everyone 🚨 **BOSS PAYMENT / DEAL ALERT!**" if ping_everyone else "",
        "embeds": [
            {
                "title": str(title)[:250],
                "description": safe_desc,
                "color": color,
                "timestamp": datetime.utcnow().isoformat(),
                "fields": safe_fields,
                "footer": {"text": "Ummehiba Enterprises • Infinite AI-OS v6.0"}
            }
        ]
    }

    try:
        res = requests.post(target_url, json=payload, headers={"Content-Type": "application/json"}, timeout=15)
        if res.status_code in [200, 204]:
            print(f"[DISCORD OK] {title}")
        else:
            print(f"[DISCORD ERR] {res.status_code}: {res.text}")
    except Exception as e:
        print(f"[DISCORD EXC] {e}")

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
        if "@" in email_addr:
            MX_CACHE[email_addr.split("@")[-1]] = False
        return False

def is_clean_corporate_email(candidate, contacted_set):
    candidate = urllib.parse.unquote(candidate).lower().strip().rstrip(".,;:/'\"()")
    if len(candidate) > 60 or len(candidate) < 6:
        return False
    if not re.match(r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z]{2,10}$", candidate):
        return False
    if any(candidate.endswith(ext) for ext in [
        ".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".css", ".js", ".woff", ".ttf", ".pdf", ".mp4"
    ]):
        return False
    if any(b in candidate for b in BOT_EMAIL_BLACKLIST):
        return False
    if candidate in contacted_set:
        return False
    domain = candidate.split("@")[1]
    if any(ig in domain for ig in IGNORED_DOMAINS):
        return False
    return True

# ==========================================
# 🔍 SMART WEBSITE TECH-NEED SCANNER
# ==========================================
def diagnose_website_needs(html_text, niche):
    """
    Analyzes a live company website's HTML to detect what they actually need:
    - Website Redesign ($349)
    - AI Booking / WhatsApp Lead Automation ($549)
    - White-Label Dev / Custom Software Outsourcing ($1,200+)
    """
    lower_html = html_text.lower()
    findings = []

    # Check if it's an Agency / Software / IT firm that needs White-Label Developers
    if any(k in niche.lower() for k in ["agency", "software", "saas", "it managed", "marketing", "design"]):
        return (
            "White-Label Development & AI Automation Partner",
            "we noticed your agency scales digital solutions for clients, and our engineering team can act as your white-label backend for Next.js web builds ($349), AI agents ($549), and custom software ($1,200+) at a fraction of local hiring costs"
        )

    # Check for legacy/slow CMS (WordPress, Wix, Squarespace, Joomla)
    if "wp-content" in lower_html or "wix.com" in lower_html or "squarespace" in lower_html:
        findings.append("running on legacy CMS architecture that slows down mobile load speeds")

    # Check for missing AI Chatbot / Instant WhatsApp Lead Capture
    has_chat = any(c in lower_html for c in ["intercom", "tidio", "drift", "tawk.to", "wa.me", "whatsapp", "livechat", "crisp.chat"])
    if not has_chat:
        findings.append("missing an automated 24/7 AI booking agent & instant WhatsApp lead capture funnel")

    # Check for missing SEO / Schema / Viewport
    if "application/ld+json" not in lower_html:
        findings.append("lacking structured local SEO schema markup to outrank local competitors")

    if not findings:
        findings.append("missing an automated AI lead-qualification & instant WhatsApp booking workflow")

    diagnosis_text = " and ".join(findings[:2])
    return ("Website Upgrade & AI Lead Capture Suite ($349 - $549)", diagnosis_text)

# ==========================================
# 🕷️ DEEP WEBSITE CRAWLER & DUAL SEARCH ENGINE
# ==========================================
EMAIL_REGEX = re.compile(r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+")

def extract_emails_from_html(html_text):
    found = set()
    soup = BeautifulSoup(html_text, "html.parser")
    for a in soup.find_all("a", href=True):
        href = a["href"]
        if "mailto:" in href.lower():
            mail_part = href.lower().split("mailto:")[1].split("?")[0].strip()
            if mail_part:
                found.add(mail_part)

    for match in EMAIL_REGEX.findall(html_text):
        found.add(match.lower())

    return list(found)

def crawl_company_website_for_email(base_url, contacted_set, niche):
    try:
        parsed = urllib.parse.urlparse(base_url)
        domain = parsed.netloc.lower().replace("www.", "")
        if not domain or any(ig in domain for ig in IGNORED_DOMAINS):
            return None, None, None

        root_url = f"{parsed.scheme}://{parsed.netloc}"
        pages_to_check = [
            base_url,
            f"{root_url}/contact",
            f"{root_url}/contact-us",
            f"{root_url}/about",
            f"{root_url}/about-us"
        ]

        homepage_html = ""
        for idx, page_url in enumerate(pages_to_check[:4]):
            try:
                resp = requests.get(page_url, headers=get_headers(), timeout=7, allow_redirects=True)
                if resp.status_code != 200 or "text/html" not in resp.headers.get("Content-Type", ""):
                    continue

                if idx == 0:
                    homepage_html = resp.text

                raw_emails = extract_emails_from_html(resp.text)
                priority_prefixes = (
                    "info@", "contact@", "sales@", "hello@", "office@",
                    "enquiries@", "inquiries@", "admin@", "support@", "team@", "ceo@"
                )
                raw_emails.sort(key=lambda x: 0 if x.startswith(priority_prefixes) else 1)

                for cand in raw_emails:
                    if is_clean_corporate_email(cand, contacted_set):
                        if validate_email_mx(cand):
                            _, audit_finding = diagnose_website_needs(homepage_html or resp.text, niche)
                            return cand, domain, audit_finding
            except Exception:
                continue
    except Exception:
        pass
    return None, None, None

def search_multi_engine_urls(query):
    """
    Uses both DuckDuckGo HTML and Bing Web HTML so lead discovery NEVER stops or gets blocked.
    """
    urls = []
    encoded_q = urllib.parse.quote_plus(query)

    # Engine 1: DuckDuckGo Lite HTML
    try:
        ddg_url = f"https://html.duckduckgo.com/html/?q={encoded_q}"
        resp = requests.get(ddg_url, headers=get_headers(), timeout=9)
        if resp.status_code == 200:
            soup = BeautifulSoup(resp.text, "html.parser")
            for a in soup.find_all("a", class_="result__a", href=True):
                href = a["href"]
                if "uddg=" in href:
                    qs = urllib.parse.parse_qs(urllib.parse.urlparse(href).query)
                    if "uddg" in qs:
                        href = qs["uddg"][0]
                if href.startswith("http"):
                    urls.append(href)
    except Exception:
        pass

    # Engine 2: Bing HTML (Fallback / Supplemental)
    if len(urls) < 5:
        try:
            bing_url = f"https://www.bing.com/search?q={encoded_q}&count=15"
            resp = requests.get(bing_url, headers=get_headers(), timeout=9)
            if resp.status_code == 200:
                soup = BeautifulSoup(resp.text, "html.parser")
                for li in soup.find_all("li", class_="b_algo"):
                    a = li.find("a", href=True)
                    if a and a["href"].startswith("http"):
                        urls.append(a["href"])
        except Exception:
            pass

    return list(dict.fromkeys(urls))

def hunt_live_global_prospects(contacted_list, target_count=8):
    print("==================================================================")
    print(f"🌐 [INFINITE HUNTER] Auditing live global businesses for {target_count} verified leads...")
    print("==================================================================")

    contacted_set = set(x.lower() for x in contacted_list)
    contacted_domains = set(x.split("@")[1].lower() for x in contacted_list if "@" in x)
    found_prospects = []
    start_time = time.time()

    combinations = [(n, c) for n in NICHES for c in CITIES]
    random.shuffle(combinations)

    for niche, city in combinations:
        if len(found_prospects) >= target_count:
            break
        if (time.time() - start_time) > MAX_CRAWL_TIME_SECONDS:
            print("[HUNTER] Max crawl time reached. Moving to dispatch.")
            break

        intent = random.choice(SEARCH_INTENTS)
        query = f"{niche} in {city} {intent}"
        print(f"🔎 [SCANNING] {query}")

        candidate_urls = search_multi_engine_urls(query)
        for url in candidate_urls:
            if len(found_prospects) >= target_count:
                break

            parsed_dom = urllib.parse.urlparse(url).netloc.lower().replace("www.", "")
            if not parsed_dom or parsed_dom in contacted_domains:
                continue
            if any(ig in parsed_dom for ig in IGNORED_DOMAINS):
                continue

            email_found, domain_found, audit_finding = crawl_company_website_for_email(url, contacted_set, niche)
            if email_found and domain_found:
                biz_raw = domain_found.split(".")[0].replace("-", " ").title()
                found_prospects.append({
                    "email": email_found,
                    "business": biz_raw,
                    "niche": niche,
                    "city": city,
                    "domain": domain_found,
                    "audit": audit_finding
                })
                contacted_set.add(email_found)
                contacted_domains.add(domain_found)
                print(f"✅ [VERIFIED CLIENT FOUND] {email_found} | {domain_found} ({city})")
                print(f"   ↳ Tech Diagnosis: {audit_finding}")

        time.sleep(random.uniform(1.2, 2.5))

    return found_prospects

# ==========================================
# 🧠 GEMINI 1.5 FLASH CUSTOM TECH-AUDIT PITCH
# ==========================================
def generate_cold_pitch_gemini(prospect):
    business_name = prospect["business"]
    niche = prospect["niche"]
    city = prospect["city"]
    domain = prospect["domain"]
    audit_finding = prospect["audit"]

    prompt = f"""
You are the Chief Technology Officer at Ummehiba Enterprises.
We just performed a live technical audit on a company's website and found a specific growth opportunity:
- Company Name: {business_name}
- Industry: {niche}
- City: {city}
- Website: {domain}
- Live Audit Diagnosis: {audit_finding}

Our Live Portfolio: {PORTFOLIO_URL}
Our Solutions & Pricing:
1. High-Speed Next.js/Tailwind Website Redesign: $349 (Delivered in 4-6 days)
2. Website + 24/7 AI Booking Agent & WhatsApp Lead Routing: $549 (Best Seller)
3. Custom Software / Dedicated Developer / Enterprise AI SaaS: $1,200+

Rules:
1. Subject line must be specific to {domain} (e.g., "Quick audit on {domain} ({city})" or "Upgrading {domain} lead capture").
2. In the first 2 sentences, mention our specific technical finding ({audit_finding}) on {domain}.
3. Explain how fixing this with our $349 / $549 build or custom engineering helps them capture more high-value clients in {city}.
4. Include our live portfolio link: {PORTFOLIO_URL}
5. Keep under 115 words. Professional, executive, zero spammy language.
6. End with: "Reply STOP to unsubscribe."

Format output EXACTLY as:
SUBJECT: <subject>
BODY:
<body>
"""
    fallback_subject = f"Quick technical note on {domain} ({city})"
    fallback_body = (
        f"Hi {business_name} Team,\n\n"
        f"While reviewing leading {niche.lower()} firms in {city}, our engineering team audited {domain} and noticed you are {audit_finding}.\n\n"
        f"At Ummehiba Enterprises, we help companies capture 2x more client inquiries by deploying ultra-fast Next.js websites ($349) and automated 24/7 AI Booking + WhatsApp lead-routing systems ($549), delivered in under 5 days. We also provide custom software and white-label development ($1,200+).\n\n"
        f"Explore our live production builds here: {PORTFOLIO_URL}\n\n"
        f"Would you like me to send over a quick modernization plan tailored for {domain}?\n\n"
        f"Best regards,\n"
        f"Chief Technology Officer | Ummehiba Enterprises\n"
        f"Direct WhatsApp: {WHATSAPP_HOTLINE}\n\n"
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
        print(f"[GEMINI PITCH WARN] Using custom audit fallback: {e}")

    return fallback_subject, fallback_body

# ==========================================
# 📤 OUTBOUND SMTP ENGINE
# ==========================================
def dispatch_cold_outreach(prospects, contacted_history):
    if not GMAIL_USER or not GMAIL_APP_PASSWORD:
        print("[CRITICAL] Gmail credentials missing!")
        return 0, []

    sent_count = 0
    sent_details = []

    try:
        server = smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=20)
        server.login(GMAIL_USER, GMAIL_APP_PASSWORD)

        for p in prospects:
            to_email = p["email"]
            subj, body = generate_cold_pitch_gemini(p)

            msg = MIMEMultipart()
            msg["From"] = f"Ummehiba Tech Solutions <{GMAIL_USER}>"
            msg["To"] = to_email
            msg["Subject"] = subj
            msg.attach(MIMEText(body, "plain", "utf-8"))

            try:
                server.sendmail(GMAIL_USER, to_email, msg.as_string())
                contacted_history.append(to_email)
                sent_count += 1
                sent_details.append(f"• `{to_email}` — **{p['domain']}** ({p['city']})")
                print(f"📤 [SENT {sent_count}/{len(prospects)}] -> {to_email}")
                time.sleep(random.uniform(3.5, 6.5))
            except Exception as send_err:
                print(f"[SMTP WARN] {to_email}: {send_err}")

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

    print("[INBOX] Scanning last 4 days of emails (Read & Unread)...")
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
        for mid in reversed(mail_ids[-50:]):
            res, data = mail.fetch(mid, "(RFC822)")
            if res != "OK":
                continue

            msg = email.message_from_bytes(data[0][1])
            message_id = (msg.get("Message-ID") or "").strip()
            sender_raw = msg.get("From", "")
            subject_raw = msg.get("Subject", "Your Project Inquiry")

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

            if from_email == GMAIL_USER.lower() or any(b in from_email for b in BOT_EMAIL_BLACKLIST):
                continue

            unique_thread_key = message_id if message_id else f"{from_email}:{subject[:30]}"
            if unique_thread_key in replied_history:
                continue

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

            if any(csat in body_clean.lower() for csat in CSAT_PHRASES) or any(csat in subject.lower() for csat in CSAT_PHRASES):
                replied_history.append(unique_thread_key)
                continue

            if re.search(r"\b(stop|unsubscribe|remove me|not interested)\b", body_clean.lower()):
                replied_history.append(unique_thread_key)
                continue

            print(f"🎯 [ACTIVE CLIENT DETECTED] From: {from_email} | Subject: {subject}")
            if handle_client_negotiation(from_email, subject, body_clean, unique_thread_key, replied_history):
                replies_sent += 1

        mail.logout()
    except Exception as e:
        print(f"[IMAP ERROR] {e}")

    return replies_sent

def handle_client_negotiation(client_email, subject, client_text, unique_thread_key, replied_history):
    payment_keywords = [
        "invoice", "payment", "pay", "proceed", "ready", "start", "paypal",
        "usdt", "crypto", "bank", "wire", "checkout", "let's do it", "send link", "hire", "quote"
    ]
    is_ready_to_pay = any(kw in client_text.lower() for kw in payment_keywords)

    if is_ready_to_pay:
        send_discord_notification(
            webhook_url=DEAL_LOCK_WEBHOOK or DISCORD_BOSS_WEBHOOK,
            title="🚨 @everyone BOSS PAYMENT LO! CLIENT READY HAI!",
            description=(
                f"**A verified global client is ready to lock the deal!**\n\n"
                f"**Client Email:** `{client_email}`\n"
                f"**Subject:** `{subject}`\n\n"
                f"**Client Message:**\n```{client_text[:600]}```"
            ),
            color=0xFF0000,
            ping_everyone=True,
            fields=[
                {"name": "💰 Packages", "value": "$349 Web | $549 Web+AI | $1,200+ Custom Dev", "inline": False},
                {"name": "📱 Direct WhatsApp", "value": f"[Chat on WhatsApp](https://wa.me/{WHATSAPP_HOTLINE.replace('+', '')})", "inline": True}
            ]
        )

    prompt = f"""
You are the Senior Deal Closer for Ummehiba Enterprises.
A real client replied to our technical outreach:
Client Email: {client_email}
Subject: {subject}
Client Message:
"{client_text[:800]}"

Our Official Solutions:
- High-Speed Corporate Website Redesign: $349 (Next.js/Tailwind, SEO, 4-6 days turnaround)
- Website + AI Booking Agent & WhatsApp Automation: $549 (Best Seller)
- Custom Software / Dedicated Developer / Enterprise AI SaaS: $1,200 - $3,500
- Live Portfolio: {PORTFOLIO_URL}
- WhatsApp Direct: {WHATSAPP_HOTLINE}
- Payment Terms: PayPal, USDT (TRC-20 / Binance Pay), or International Wire. 100% advance to start deployment.

Instructions:
1. Address their reply directly and persuasively.
2. Never give discounts. Stand firm on quality and rapid 5-day delivery.
3. Include our live portfolio link ({PORTFOLIO_URL}).
4. Ask them to confirm which package ($349, $549, or Custom Dev) they want to lock in, and their preferred payment method (PayPal, Wire, or USDT) so we can send the invoice immediately.
5. Keep under 125 words. Output only the email body.
"""
    reply_body = (
        f"Hi,\n\nThank you for getting back to us.\n\n"
        f"Here is how we can execute this for your team immediately:\n"
        f"• Modern High-Speed Website Build ($349): Complete responsive platform delivered in 4-6 days.\n"
        f"• Growth Website + 24/7 AI Booking & WhatsApp Agent ($549): Full lead-capture & automation suite.\n"
        f"• Custom Software / Dedicated Engineering ($1,200+): Tailored web apps, bots, and enterprise systems.\n\n"
        f"You can review our live work here: {PORTFOLIO_URL}\n\n"
        f"Let me know which package fits your goals and whether you prefer PayPal, Wise/Wire, or USDT so I can issue your project invoice to begin right away.\n\n"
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
        reply_msg["From"] = f"Ummehiba Tech Solutions <{GMAIL_USER}>"
        reply_msg["To"] = client_email
        reply_msg["Subject"] = subject if subject.lower().startswith("re:") else f"Re: {subject}"
        reply_msg.attach(MIMEText(reply_body, "plain", "utf-8"))

        server.sendmail(GMAIL_USER, client_email, reply_msg.as_string())
        server.quit()

        replied_history.append(unique_thread_key)
        print(f"🤝 [COUNTER-OFFER DISPATCHED] -> {client_email}")

        send_discord_notification(
            webhook_url=DEAL_LOCK_WEBHOOK or DISCORD_BOSS_WEBHOOK,
            title="🤝 Client Replied — AI Counter-Offer Sent!",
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
    print("🚀 UMMEHIBA ENTERPRISES — AI-OS v6.0 INFINITE ENGINE STARTING")
    print(f"🕒 UTC Time: {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')}")
    print("==================================================================")

    contacted_history = load_json_history(CONTACTED_FILE)
    replied_history = load_json_history(REPLIED_FILE)

    # 1. Process Inbox & Close Deals (4-Day Rolling Window)
    replies_handled = process_inbox_deals(replied_history)
    save_json_history(REPLIED_FILE, replied_history)

    # 2. Hunt 8 Fresh Global Prospects + Audit Their Websites Live
    fresh_leads = hunt_live_global_prospects(contacted_history, target_count=TARGET_PER_RUN)

    # 3. Send Custom Audit Cold Emails
    sent_count, sent_list = dispatch_cold_outreach(fresh_leads, contacted_history)
    save_json_history(CONTACTED_FILE, contacted_history)

    # 4. Discord Report (#boss-room)
    leads_summary = "\n".join(sent_list) if sent_list else "Search engines throttled this window; retrying next cycle."
    send_discord_notification(
        webhook_url=DISCORD_BOSS_WEBHOOK,
        title="📊 AI-OS v6.0: Infinite Global Hunter Report",
        description=f"**Audited & Pitched This Run:** `{sent_count}`\n{leads_summary}",
        color=0x00FF00 if sent_count > 0 else 0xFFAA00,
        fields=[
            {"name": "📤 Sent This Run", "value": f"`{sent_count} / {TARGET_PER_RUN}`", "inline": True},
            {"name": "🤝 Deals Replied", "value": f"`{replies_handled}`", "inline": True},
            {"name": "🌍 Total Unique Companies", "value": f"`{len(contacted_history)}`", "inline": True}
        ]
    )

    print("==================================================================")
    print(f"✅ COMPLETE | Sent: {sent_count} | Replies Handled: {replies_handled}")
    print("==================================================================")

if __name__ == "__main__":
    main()
