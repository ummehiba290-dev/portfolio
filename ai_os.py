"""
================================================================================
UMMEHIBA ENTERPRISES - AUTONOMOUS GLOBAL AGENCY OS (V19.0 BULLETPROOF)
================================================================================
100% Pure Asynchronous Email & Portfolio Communications (Zero Phone / WhatsApp Exposure)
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
                "User-Agent": "Ummehiba-AgencyOS/19.0"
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
            if isinstance(data, list):
                return data
            return []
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
                
