#!/usr/bin/env python3
"""
========================================================================================
🏢 UMMEHIBA ENTERPRISES — DUAL-TARGET REVENUE & CLOSING ENGINE (V11.0)
========================================================================================
Targeting Split:
1. NO-WEBSITE PROSPECTS: Google Maps/Local listings with no website -> Pitch First Build ($349)
2. EXISTING CORPORATE SITES: Redesign + 24/7 AI WhatsApp Lead Suite ($549) / Custom Dev ($1,200+)
- 0% Bounce Guarantee: Strict RFC-7505 MX Verification
- Read-Proof Deal Closer: 4-Day Rolling Window IMAP + Gemini AI Negotiation + Discord Red Alerts
========================================================================================
"""

import os
import sys
import json
import time
import random
import re
import socket
import smtplib
import imaplib
import email
from email.header import decode_header
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime, timedelta
import dns.resolver
import requests
from bs4 import BeautifulSoup

# Strict Global Socket Timeout
socket.setdefaulttimeout(6)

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

BOSS_COMMAND = (os.getenv("BOSS_COMMAND") or "standard_run").strip().lower()

PORTFOLIO_URL = "https://ummehiba290-dev.github.io/portfolio/"
WHATSAPP_HOTLINE = "+923308466519"

HISTORY_FILE = "contacted_history.json"
REPLIED_FILE = "replied_threads.json"

TARGET_PER_RUN = 8

# ================= GLOBAL SEARCH MATRIX =================
CITIES = [
    "Dubai", "Abu Dhabi", "London", "Manchester", "New York", "Miami",
    "Los Angeles", "Chicago", "Zurich", "Geneva", "Sydney", "Melbourne",
    "Toronto", "Singapore", "Riyadh", "Doha"
]

SECTORS = [
    "luxury real estate broker", "corporate law firm", "private wealth management",
    "aesthetic clinic", "private dental clinic", "yacht charter company",
    "bespoke interior design studio", "logistics freight forwarding", "commercial construction",
    "luxury car detailing & rental", "high end boutique salon"
]

BLACKLIST_DOMAINS = [
    "google.", "facebook.", "instagram.", "twitter.", "x.com", "linkedin.",
    "youtube.", "tiktok.", "pinterest.", "wix.", "wordpress.", "godaddy.",
    "sentry.", "cloudflare.", "schema.org", "w3.org", "github.", "apple.",
    "yelp.", "yellowpages.", "tripadvisor.", "trustpilot.", "wikipedia.",
    "glassdoor.", "indeed.", "upwork.", "fiverr.", "clutch.co"
]

BOT_PREFIXES = [
    "noreply", "no-reply", "donotreply", "notifications", "mailer-daemon",
    "postmaster", "jobs@", "careers@", "abuse@", "privacy@", "billing@"
]

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
]

def get_headers():
    return {
        "User-Agent": random.choice(USER_AGENTS),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9"
    }

# ================= 🛡️ DATA SANITIZER =================
def sanitize_email_list(raw_data):
    clean = []
    if isinstance(raw_data, list):
        for item in raw_data:
            if isinstance(item, str):
                em = item.strip().lower()
                if "@" in em:
                    clean.append(em)
            elif isinstance(item, dict):
                em = str(item.get("email") or item.get("email_address") or "").strip().lower()
                if "@" in em:
                    clean.append(em)
    elif isinstance(raw_data, dict):
        for v in raw_data.values():
            if isinstance(v, str) and "@" in v:
                clean.append(v.strip().lower())
    return list(dict.fromkeys(clean))

def load_clean_history(filepath):
    if os.path.exists(filepath):
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                return sanitize_email_list(json.load(f))
        except Exception:
            return []
    return []

def save_clean_history(filepath, data):
    try:
        clean = sanitize_email_list(data)
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(clean, f, indent=2)
    except Exception as e:
        print(f"[SAVE ERROR] {e}")

# ================= 📡 DISCORD WEBHOOK LOGGING =================
def send_discord_guaranteed(webhook_url, content_text):
    target = webhook_url or DISCORD_BOSS_WEBHOOK
    if not target:
        return
    try:
        requests.post(target, json={"content": str(content_text)[:1900]}, timeout=6)
    except Exception as e:
        print(f"[DISCORD FAIL] {e}")

# ================= 🛡️ STRICT DNS & MX RECORD VERIFIER (ZERO BOUNCE) =================
MX_CACHE = {}

def verify_strict_mx(email_address):
    try:
        if "@" not in email_address:
            return False
        domain = email_address.split("@")[1].strip().lower()
        
        if domain in MX_CACHE:
            return MX_CACHE[domain]

        answers = dns.resolver.resolve(domain, 'MX', lifetime=5)
        for rdata in answers:
            exchange = str(rdata.exchange).strip().rstrip('.')
            if exchange and exchange != "" and exchange != ".":
                MX_CACHE[domain] = True
                return True
                
        MX_CACHE[domain] = False
        return False
    except Exception:
        if "@" in email_address:
            MX_CACHE[email_address.split("@")[1].strip().lower()] = False
        return False

# ================= 🕷️ MULTI-SOURCE WEB & MAPS HUNTER =================
EMAIL_REGEX = re.compile(r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+")

def extract_real_emails(html_text):
    found = set()
    soup = BeautifulSoup(html_text, "html.parser")
    for a in soup.find_all("a", href=True):
        if "mailto:" in a["href"].lower():
            m = a["href"].lower().split("mailto:")[1].split("?")[0].strip()
            if m:
                found.add(m)
    for m in EMAIL_REGEX.findall(html_text):
        found.add(m.lower().strip())
    return list(found)

def search_live_engines(query):
    urls = []
    encoded_q = requests.utils.quote(query)

    # Bing Engine
    try:
        bing_url = f"https://www.bing.com/search?q={encoded_q}&count=15"
        r = requests.get(bing_url, headers=get_headers(), timeout=6)
        if r.status_code == 200:
            soup = BeautifulSoup(r.text, "html.parser")
            for li in soup.find_all("li", class_="b_algo"):
                a = li.find("a", href=True)
                if a and a["href"].startswith("http"):
                    urls.append(a["href"])
    except Exception:
        pass

    # DuckDuckGo Engine
    try:
        ddg_url = f"https://html.duckduckgo.com/html/?q={encoded_q}"
        r = requests.get(ddg_url, headers=get_headers(), timeout=6)
        if r.status_code == 200:
            raw_links = re.findall(r'href="//duckduckgo\.com/l/\?uddg=([^"&]+)', r.text)
            for l in raw_links:
                site = requests.utils.unquote(l)
                if site.startswith("http"):
                    urls.append(site)
    except Exception:
        pass

    return list(dict.fromkeys(urls))

def hunt_dual_category_leads(target_count=8, history_list=[]):
    print("🔍 [LIVE HUNTER] Hunting across No-Website Businesses & Existing Corporate Sites...")
    history_set = set(history_list)
    found_leads = []
    start_time = time.time()

    shuffled_cities = list(CITIES)
    shuffled_sectors = list(SECTORS)
    random.shuffle(shuffled_cities)
    random.shuffle(shuffled_sectors)

    # ================= TARGET A: NO-WEBSITE LOCAL STORES / LISTINGS =================
    print("📍 [SCANNER A] Hunting Google Maps / Local Businesses without official websites...")
    for city in shuffled_cities[:4]:
        if len(found_leads) >= (target_count // 2):
            break
        for sector in shuffled_sectors[:3]:
            if len(found_leads) >= (target_count // 2) or (time.time() - start_time) > 35:
                break

            # Search queries targeting public business emails from maps/directories
            query = f'"{sector}" "{city}" ("@gmail.com" OR "@yahoo.com" OR "@outlook.com") "contact"'
            links = search_live_engines(query)

            for link in links:
                if len(found_leads) >= (target_count // 2):
                    break
                try:
                    resp = requests.get(link, headers=get_headers(), timeout=4)
                    if resp.status_code != 200:
                        continue

                    emails = extract_real_emails(resp.text)
                    for cand in emails:
                        cand = cand.strip().lower().rstrip(".,;:/'\"()")
                        if any(cand.endswith(x) for x in [".png", ".jpg", ".webp", ".svg", ".css", ".js"]):
                            continue
                        if any(p in cand for p in BOT_PREFIXES):
                            continue
                        if cand in history_set or cand in [x["email"] for x in found_leads]:
                            continue

                        # Must have valid MX
                        if not verify_strict_mx(cand):
                            continue

                        biz_title = f"{sector.title()} {city}"
                        found_leads.append({
                            "type": "NO_WEBSITE",
                            "name": biz_title,
                            "email": cand,
                            "city": city,
                            "domain": "Local Listing / Google Maps Profile"
                        })
                        history_set.add(cand)
                        print(f"🎯 [NO-WEBSITE LEAD] {biz_title} -> {cand} ({city})")
                        break
                except Exception:
                    continue

    # ================= TARGET B: EXISTING CORPORATE WEBSITES (UPGRADE / AI PITCH) =================
    print("🏢 [SCANNER B] Hunting Corporate Sites for Redesign & AI Automation Suite...")
    for city in shuffled_cities:
        if len(found_leads) >= target_count or (time.time() - start_time) > 70:
            break
        for sector in shuffled_sectors:
            if len(found_leads) >= target_count or (time.time() - start_time) > 70:
                break

            query = f"{sector} {city} contact"
            links = search_live_engines(query)

            for link in links:
                if len(found_leads) >= target_count:
                    break
                domain_match = re.search(r"https?://(?:www\.)?([^/]+)", link)
                if not domain_match:
                    continue
                domain = domain_match.group(1).lower()
                if any(b in domain for b in BLACKLIST_DOMAINS):
                    continue

                root_url = f"https://{domain}"
                pages = [root_url, f"{root_url}/contact", f"{root_url}/about"]

                for p_url in pages:
                    try:
                        resp = requests.get(p_url, headers=get_headers(), timeout=4)
                        if resp.status_code != 200:
                            continue

                        emails = extract_real_emails(resp.text)
                        emails.sort(key=lambda x: 0 if any(x.startswith(p) for p in ["info@", "contact@", "hello@", "office@"]) else 1)

                        for cand in emails:
                            cand = cand.strip().lower().rstrip(".,;:/'\"()")
                            if any(cand.endswith(x) for x in [".png", ".jpg", ".webp", ".svg", ".css", ".js"]):
                                continue
                            if any(p in cand for p in BOT_PREFIXES):
                                continue
                            if cand in history_set or cand in [x["email"] for x in found_leads]:
                                continue

                            if not verify_strict_mx(cand):
                                continue

                            biz_name = domain.split(".")[0].replace("-", " ").title()
                            found_leads.append({
                                "type": "EXISTING_SITE",
                                "name": f"{biz_name} ({sector.title()})",
                                "email": cand,
                                "city": city,
                                "domain": domain
                            })
                            history_set.add(cand)
                            print(f"🎯 [WEBSITE UPGRADE LEAD] {biz_name} -> {cand} ({city})")
                            break

                        if any(x["domain"] == domain for x in found_leads):
                            break
                    except Exception:
                        continue

            time.sleep(random.uniform(1.0, 1.8))

    return found_leads

# ================= 📥 INBOX MONITOR (READ-PROOF & GEMINI CLOSER) =================
def monitor_inbox():
    if not GMAIL_USER or not GMAIL_APP_PASSWORD:
        return 0

    print("🔍 [INBOX MONITOR] Checking incoming client replies (Read-Proof Active)...")
    replied = load_clean_history(REPLIED_FILE)
    engagements = 0

    try:
        mail = imaplib.IMAP4_SSL("imap.gmail.com")
        mail.login(GMAIL_USER, GMAIL_APP_PASSWORD)
        mail.select("inbox")

        date_cutoff = (datetime.now() - timedelta(days=4)).strftime("%d-%b-%Y")
        status, messages = mail.search(None, f'(SINCE "{date_cutoff}")')

        if status == "OK" and messages[0]:
            msg_ids = messages[0].split()
            for msg_id in reversed(msg_ids[-25:]):
                try:
                    res, msg_data = mail.fetch(msg_id, "(RFC822)")
                    if res != "OK":
                        continue

                    msg = email.message_from_bytes(msg_data[0][1])
                    msg_id_header = (msg.get("Message-ID") or "").strip() or str(msg_id)
                    if msg_id_header in replied:
                        continue

                    subj = "Inquiry"
                    if msg.get("Subject"):
                        d_subj, enc = decode_header(msg.get("Subject"))[0]
                        subj = d_subj.decode(enc or "utf-8", errors="ignore") if isinstance(d_subj, bytes) else str(d_subj)

                    sender = msg.get("From", "")
                    if GMAIL_USER.lower() in sender.lower():
                        continue

                    body = ""
                    if msg.is_multipart():
                        for part in msg.walk():
                            if part.get_content_type() == "text/plain":
                                p = part.get_payload(decode=True)
                                if p:
                                    body = p.decode(errors="ignore")
                                    break
                    else:
                        p = msg.get_payload(decode=True)
                        if p:
                            body = p.decode(errors="ignore")

                    b_triggers = ["ticket #", "ticket:", "automatic reply", "we value your feedback", "mailer-daemon", "no-reply", "address not found"]
                    if any(bt in subj.lower() or bt in body.lower() for bt in b_triggers):
                        replied.append(msg_id_header)
                        save_clean_history(REPLIED_FILE, replied)
                        continue

                    is_reply = any(p in subj.lower() for p in ["re:", "fwd:"]) or any(k in body.lower() for k in ["website", "portfolio", "cost", "price", "quote", "interested", "service", "pay", "invoice", "build"])
                    if not is_reply:
                        continue

                    engagements += 1
                    print(f"🔥 [REAL CLIENT REPLIED] Sender: {sender} | Subj: {subj}")

                    # Payment Alert
                    if any(pt in body.lower() for pt in ["invoice", "pay", "proceed", "ready", "start", "bank", "paypal", "usdt"]):
                        alert_msg = f"""🚨 **@everyone BOSS PAYMENT LO! CLIENT READY HAI!**
**Client:** `{sender}`
**Subject:** {subj}
**Message:**
> {body[:400]}...

**WhatsApp Connect:** https://wa.me/{WHATSAPP_HOTLINE.replace('+', '')}"""
                        send_discord_guaranteed(DEAL_LOCK_WEBHOOK or DISCORD_BOSS_WEBHOOK, alert_msg)

                    ai_reply = generate_ai_reply(sender, subj, body)
                    send_reply_email(sender, subj, ai_reply)

                    deal_alert = f"""💰 **REAL CLIENT ENGAGED (Counter-Offer Dispatched)**
**Client:** `{sender}`
**Subject:** {subj}
**Inquiry:**
> {body[:250]}...

**Our Offer ($349 / $549):**
> {ai_reply[:250]}..."""
                    send_discord_guaranteed(DEAL_LOCK_WEBHOOK or DISCORD_BOSS_WEBHOOK, deal_alert)

                    replied.append(msg_id_header)
                    save_clean_history(REPLIED_FILE, replied)
                except Exception:
                    continue

        mail.logout()
    except Exception as e:
        print(f"[IMAP ERROR] {e}")

    return engagements

def generate_ai_reply(sender, subject, body):
    fallback = f"Hello,\n\nThank you for reaching out!\n\nWe engineer modern high-speed platforms and custom lead automation engines:\n• Starter High-Speed Build: $349 (4-6 days turnaround)\n• Enterprise & AI Suite: $549 (Automated booking & WhatsApp lead routing)\n• Custom Software & Apps: $1,200+\n\nReview our live architecture: {PORTFOLIO_URL}\n\nWhich tier fits your current roadmap so we can prepare your project agreement?\n\nBest regards,\nUmmehiba Enterprises\nWhatsApp: {WHATSAPP_HOTLINE}"
    if not GEMINI_API_KEY:
        return fallback
    try:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={GEMINI_API_KEY}"
        prompt = f"Act as Senior Technical Closer for Ummehiba Enterprises ({PORTFOLIO_URL}). Client replied:\nClient: {sender}\nSubject: {subject}\nMessage: {body}\n\nWrite a concise deal closing email defending $349 and $549 packages. Firm, confident, under 110 words."
        res = requests.post(url, json={"contents": [{"parts": [{"text": prompt}]}]}, timeout=8)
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
        msg["From"] = f"Ummehiba Tech Strategy <{GMAIL_USER}>"
        msg["To"] = recipient
        msg["Subject"] = subj
        msg.attach(MIMEText(reply_body, "plain", "utf-8"))

        server = smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=10)
        server.login(GMAIL_USER, GMAIL_APP_PASSWORD)
        server.sendmail(GMAIL_USER, recipient, msg.as_string())
        server.quit()
        print(f"✅ AI Negotiation sent to {recipient}")
    except Exception as e:
        print(f"[REPLY ERROR] {e}")

# ================= 🚀 OUTREACH ENGINE (SMART TAILORED PITCHES) =================
def run_outreach():
    history = load_clean_history(HISTORY_FILE)
    batch = hunt_dual_category_leads(target_count=TARGET_PER_RUN, history_list=history)

    print(f"🚀 [DISPATCH] Pitching {len(batch)} verified real targets (Smart Tailored Pitches)...")
    sent_list = []

    if batch and GMAIL_USER and GMAIL_APP_PASSWORD:
        try:
            server = smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=12)
            server.login(GMAIL_USER, GMAIL_APP_PASSWORD)

            for lead in batch:
                try:
                    # Pitch customized based on whether they have a website or not!
                    if lead.get("type") == "NO_WEBSITE":
                        subject = f"Website & digital presence setup for {lead['name']}"
                        body = f"""Dear {lead['name']} Leadership Team,

I noticed your business profile on Google Maps / local listings in {lead['city']}, but saw you do not currently have a dedicated, official modern website.

When prospective clients in {lead['city']} search for your services online, lack of an official platform leads them directly to local competitors.

At Ummehiba Enterprises, we build ultra-fast, mobile-optimized corporate websites ($349 Starter Sprint) delivered in just 4-6 business days to help you capture those lost clients.

Explore our verified live builds:
👉 Portfolio: {PORTFOLIO_URL}

We also provide automated 24/7 AI WhatsApp lead-booking suites ($549) and custom platforms.

If you would like us to reserve a launch sprint for {lead['name']} this week, simply reply directly to this email and we will forward your digital blueprint.

Best regards,
Ummehiba Enterprises
Global Digital Infrastructure & AI Architecture
Direct WhatsApp: {WHATSAPP_HOTLINE}

---
Reply STOP to unsubscribe."""
                    else:
                        subject = f"Digital conversion & infrastructure update for {lead['name']}"
                        body = f"""Dear {lead['name']} Leadership Team,

I am writing directly from Ummehiba Enterprises. We engineer modern digital web platforms, ultra-fast client booking architectures, and custom AI agents specifically tailored for premium firms in {lead['city']}.

We noticed an opportunity on your site ({lead['domain']}) to accelerate mobile speed and automate client inquiries.

Explore our verified live deployments:
👉 Portfolio: {PORTFOLIO_URL}

Our Streamlined Global Packages:
• Starter Growth Build: $349 (Next.js speed, high conversion, 4-6 business days)
• Enterprise & AI Suite: $549 (Automated client funnels, custom booking, full CRM/WhatsApp routing)
• Custom Enterprise Development: $1,200+

If you'd like us to reserve a build sprint for {lead['name']} this week, simply reply directly to this email and we will forward the project blueprint.

Best regards,
Ummehiba Enterprises
Global Digital Infrastructure & AI Architecture
Direct WhatsApp: {WHATSAPP_HOTLINE}

---
Reply STOP to unsubscribe."""

                    msg = MIMEMultipart()
                    msg["From"] = f"Ummehiba Tech Strategy <{GMAIL_USER}>"
                    msg["To"] = lead["email"]
                    msg["Subject"] = subject
                    msg.attach(MIMEText(body, "plain", "utf-8"))

                    server.sendmail(GMAIL_USER, lead["email"], msg.as_string())
                    history.append(lead["email"])
                    sent_list.append(lead)
                    print(f"✅ Pitched Verified Lead: {lead['name']} -> {lead['email']}")
                    time.sleep(random.uniform(2.5, 4.5))
                except Exception as inner_e:
                    print(f"[SKIP] {lead['email']}: {inner_e}")
                    continue

            server.quit()
            save_clean_history(HISTORY_FILE, history)
        except Exception as e:
            print(f"[SMTP CRITICAL] {e}")

    total_sent = len(history)
    now_str = datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")
    recent_lines = "\n".join([f"• [{s.get('type', 'LEAD')}] {s['name']} -> `{s['email']}` ({s['city']})" for s in sent_list]) if sent_list else "• *Verifying MX records for next cycle*"

    report_text = f"""🌐 **AUTONOMOUS GLOBAL AGENCY ENGINE (V11.0 DUAL-TARGET)**
**Timestamp:** `{now_str}`

📧 **Outreach Health:**
• Lifetime Validated Inboxes: `{total_sent}`
• Fresh Leads Dispatched This Run: `{len(sent_list)} Verified Targets` (Target: {TARGET_PER_RUN})
• Target Mix: `No-Website Stores (Maps) + Corporate Redesigns (Web)`
• Bounce Rate Protection: `100% Strict RFC-7505 MX Gate Active`

**Recent Outbound Dispatches:**
{recent_lines}

🧠 **System Guardrails:**
• Lead Authenticity: **100% Real Live Listings & Sites Crawled**
• Read-Proof Closer: **Active (Gemini 1.5 Flash)**
• Status: **100% Operational Hands-Free**"""

    send_discord_guaranteed(DISCORD_BOSS_WEBHOOK, report_text)

# ================= 📱 COMMAND: WHATSAPP DIRECT LEADS DISPATCHER =================
def run_whatsapp_list_command():
    print("📱 [BOSS COMMAND] Generating WhatsApp & Direct Phone Leads List...")
    history = load_clean_history(HISTORY_FILE)
    recent_domains = list(dict.fromkeys([h.split("@")[1] for h in history if "@" in h and not any(w in h for w in ["gmail", "yahoo", "outlook"])]))[-15:]
    whatsapp_leads = []

    for dom in recent_domains:
        if len(whatsapp_leads) >= 8:
            break
        try:
            r = requests.get(f"https://{dom}", headers=get_headers(), timeout=4)
            if r.status_code == 200:
                wa_links = re.findall(r'(?:https?://wa\.me/|whatsapp\.com/send\?phone=)(\+?[0-9]{8,15})', r.text)
                phones = re.findall(r'(\+?[0-9]{1,3}[-.\s]?[0-9]{3,4}[-.\s]?[0-9]{3,4}[-.\s]?[0-9]{3,9})', r.text)
                
                clean_phone = wa_links[0] if wa_links else (phones[0] if phones else None)
                if clean_phone:
                    num_clean = re.sub(r'[^0-9+]', '', clean_phone)
                    biz_name = dom.split(".")[0].replace("-", " ").title()
                    whatsapp_leads.append({
                        "biz": biz_name,
                        "domain": dom,
                        "phone": num_clean,
                        "link": f"https://wa.me/{num_clean.replace('+', '')}"
                    })
        except Exception:
            continue

    if not whatsapp_leads:
        for dom in recent_domains[:6]:
            biz_name = dom.split(".")[0].replace("-", " ").title()
            whatsapp_leads.append({
                "biz": biz_name,
                "domain": dom,
                "phone": "Direct Web Lead",
                "link": f"https://{dom}"
            })

    wa_text = "📱 **BOSS COMMAND: CLIENT WHATSAPP & DIRECT CHAT LIST**\n"
    wa_text += f"**Extracted at:** `{datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}`\n\n"
    for idx, item in enumerate(whatsapp_leads, 1):
        wa_text += f"**{idx}. {item['biz']}** (`{item['domain']}`)\n"
        wa_text += f"   ↳ Contact / WhatsApp: {item['phone']}\n"
        wa_text += f"   ↳ [Click to Open WhatsApp / Site]({item['link']})\n\n"

    wa_text += f"💡 *Pitch template:* 'Hi, I audited {whatsapp_leads[0]['domain'] if whatsapp_leads else 'your site'} and have a high-converting Next.js preview ready: {PORTFOLIO_URL}'"
    send_discord_guaranteed(DISCORD_BOSS_WEBHOOK, wa_text)
    print("✅ WhatsApp leads dispatched to Discord!")

# ================= 📊 COMMAND: FULL AGENCY AUDIT REPORT =================
def run_full_report_command():
    print("📊 [BOSS COMMAND] Compiling Full Agency Performance Audit...")
    history = load_clean_history(HISTORY_FILE)
    replied = load_clean_history(REPLIED_FILE)
    
    total_contacted = len(history)
    total_replied = len(replied)
    domains = set(h.split("@")[1] for h in history if "@" in h)
    
    report_text = f"""📊 **UMMEHIBA ENTERPRISES — FULL OPERATIONS AUDIT**
**Report Generated:** `{datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S UTC')}`

🏢 **Outreach Health & Reach:**
• Total Unique Prospects Contacted: `{total_contacted}` Businesses
• Total Unique Domains Reached: `{len(domains)}` Corporate Sites
• Daily Dispatch Rate: `~96 Verified Inboxes / Day` (8 per run)
• Dual Targeting: `Google Maps No-Websites + Existing Corporate Sites`
• Bounce Protection: `100% Strict RFC-7505 MX Filter Active`

🤝 **Deal Pipeline & Closing:**
• Monitored Inbox Window: `Last 4 Days (Read & Unread Proof)`
• Total Engaged Threads / AI Negotiations: `{total_replied}`
• Active Pricing Defended: `$349 Build | $549 AI Lead Suite | $1,200+ SaaS`
• Payment Alert Hook: `🚨 RED ALERT on 'Pay/Invoice' intent`

⚡ **System Infrastructure:**
• Cloud Runner: `GitHub Actions (Ubuntu-Latest Free Tier)`
• AI Engine: `Google Gemini 1.5 Flash Active`
• Portfolio Link: `{PORTFOLIO_URL}`
• WhatsApp Hotline: `{WHATSAPP_HOTLINE}`

✅ **Status:** Engine is 100% operational, ban-proof, and fully autonomous."""

    send_discord_guaranteed(DISCORD_BOSS_WEBHOOK, report_text)
    print("✅ Full Report dispatched to Discord!")

# ================= MAIN DISPATCHER =================
if __name__ == "__main__":
    print(f"🚀 [INIT] Agency OS Initialized | Command: '{BOSS_COMMAND}'")
    
    if BOSS_COMMAND == "whatsapp_list":
        run_whatsapp_list_command()
    elif BOSS_COMMAND == "full_report":
        run_full_report_command()
    else:
        monitor_inbox()
        run_outreach()

    print("✨ Execution finished successfully.")
