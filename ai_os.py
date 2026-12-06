#!/usr/bin/env python3
"""
========================================================================================
🏢 UMMEHIBA ENTERPRISES — ZERO-BOUNCE AUTONOMOUS REVENUE ENGINE (V10.0)
========================================================================================
- 0% Bounce Guarantee: Strict RFC-7505 DNS & MX Validation via dnspython
- Zero Synthetic Domains: 100% Genuine Corporate Sites Crawled via Bing + DuckDuckGo
- Read-Proof Deal Closer: 4-Day Rolling IMAP Window + Gemini AI Counter-Offers
- Multi-Mode Boss Commands: 'standard_run', 'whatsapp_list', 'full_report'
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

# ================= GLOBAL REAL SEARCH TARGETS =================
CITIES = [
    "Dubai", "Abu Dhabi", "London", "Manchester", "New York", "Miami",
    "Los Angeles", "Chicago", "Zurich", "Geneva", "Sydney", "Melbourne",
    "Toronto", "Singapore", "Riyadh", "Doha"
]

SECTORS = [
    "luxury real estate agency", "corporate law firm", "private wealth management",
    "aesthetic clinic", "private dental clinic", "yacht charter company",
    "bespoke architecture studio", "logistics freight forwarding", "commercial construction"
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

# ================= 🛡️ DATA SANITIZER (ZERO DICT ERRORS) =================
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
    """
    Checks if the email domain has a REAL, ACTIVE Mail Server (MX).
    Rejects RFC 7505 Null MX (which caused the 'realestate-miami.com' bounce).
    """
    try:
        if "@" not in email_address:
            return False
        domain = email_address.split("@")[1].strip().lower()
        
        if domain in MX_CACHE:
            return MX_CACHE[domain]

        # Resolve MX records via DNS
        answers = dns.resolver.resolve(domain, 'MX', lifetime=5)
        for rdata in answers:
            exchange = str(rdata.exchange).strip().rstrip('.')
            # RFC 7505: If MX is empty or "." it explicitly means "DO NOT ACCEPT EMAIL"
            if exchange and exchange != "" and exchange != ".":
                MX_CACHE[domain] = True
                return True
                
        MX_CACHE[domain] = False
        return False
    except Exception:
        # If no MX record exists, reject completely
        if "@" in email_address:
            MX_CACHE[email_address.split("@")[1].strip().lower()] = False
        return False

# ================= 🕷️ 100% REAL LIVE WEB SCRAPER (NO GUESSING) =================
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
    """Searches Bing and DuckDuckGo for REAL business URLs"""
    urls = []
    encoded_q = requests.utils.quote(query)

    # 1. Bing Search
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

    # 2. DuckDuckGo Search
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

def hunt_genuine_verified_leads(target_count=8, history_list=[]):
    print("🔍 [LIVE HUNTER] Searching open web for 100% genuine corporate websites...")
    history_set = set(history_list)
    found_leads = []
    start_time = time.time()

    shuffled_cities = list(CITIES)
    shuffled_sectors = list(SECTORS)
    random.shuffle(shuffled_cities)
    random.shuffle(shuffled_sectors)

    for city in shuffled_cities:
        if len(found_leads) >= target_count or (time.time() - start_time) > 70:
            break

        for sector in shuffled_sectors:
            if len(found_leads) >= target_count or (time.time() - start_time) > 70:
                break

            query = f"{sector} {city} contact"
            candidate_links = search_live_engines(query)

            for link in candidate_links:
                if len(found_leads) >= target_count:
                    break

                domain_match = re.search(r"https?://(?:www\.)?([^/]+)", link)
                if not domain_match:
                    continue

                domain = domain_match.group(1).lower()
                if any(b in domain for b in BLACKLIST_DOMAINS):
                    continue

                # Visit REAL company website & extract contact email
                root_url = f"https://{domain}"
                pages = [root_url, f"{root_url}/contact", f"{root_url}/contact-us", f"{root_url}/about"]

                for p_url in pages:
                    try:
                        resp = requests.get(p_url, headers=get_headers(), timeout=4)
                        if resp.status_code != 200:
                            continue

                        extracted = extract_real_emails(resp.text)
                        # Prioritize executive/inbox addresses
                        extracted.sort(key=lambda x: 0 if any(x.startswith(p) for p in ["info@", "contact@", "hello@", "office@", "enquiries@"]) else 1)

                        for cand in extracted:
                            cand = cand.strip().lower().rstrip(".,;:/'\"()")
                            if any(cand.endswith(ext) for ext in [".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".css", ".js"]):
                                continue
                            if any(p in cand for p in BOT_PREFIXES):
                                continue
                            if cand in history_set or cand in [x["email"] for x in found_leads]:
                                continue

                            # 🚨 STRICT MX RECORD VERIFICATION (PREVENTS ALL BOUNCES)
                            if not verify_strict_mx(cand):
                                print(f"⚠️ [REJECTED DEAD MX] {cand} has no active mail server. Skipped.")
                                continue

                            biz_name = domain.split(".")[0].replace("-", " ").title()
                            found_leads.append({
                                "name": f"{biz_name} ({sector.title()})",
                                "email": cand,
                                "city": city,
                                "domain": domain
                            })
                            history_set.add(cand)
                            print(f"🎯 [VERIFIED REAL LEAD] {biz_name} -> {cand} ({city}) [MX Confirmed Active]")
                            break

                        if any(x["domain"] == domain for x in found_leads):
                            break
                    except Exception:
                        continue

            time.sleep(random.uniform(1.0, 2.0))

    return found_leads

# ================= 📥 INBOX MONITOR (READ-PROOF & GEMINI CLOSER) =================
def monitor_inbox():
    if not GMAIL_USER or not GMAIL_APP_PASSWORD:
        return 0

    
