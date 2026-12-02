import os
import re
import json
import time
import socket
import email
from email.header import decode_header
import imaplib
import smtplib
from email.mime.text import MIMEText
import requests

GMAIL_USER = os.getenv("GMAIL_USER")
GMAIL_APP_PASSWORD = os.getenv("GMAIL_APP_PASSWORD")
WEB_DISCORD = os.getenv("WEB_DISCORD_WEBHOOK")
GEMINI_KEY = os.getenv("GEMINI_KEY")
PORTFOLIO_LINK = os.getenv("PORTFOLIO_LINK", "https://ummehiba290-dev.github.io/portfolio/")

DB_FILE = "leads_db.json"

BANNED_EMAIL_DOMAINS = [
    "domain.com", "example.com", "test.com", "email.com", "yoursite.com",
    "yourdomain.com", "company.com", "sample.com", "wixpress.com", "sentry.io",
    "github.com", "google.com", "apple.com", "wordpress.org", "w3.org", "schema.org",
    "cloudflare.com", "gravatar.com", "newfold.com", "outlook.com"
]

BANNED_EMAIL_PREFIXES = [
    "user@", "name@", "test@", "admin@domain", "info@domain", "sample@", "example@"
]

def load_db():
    if os.path.exists(DB_FILE):
        try:
            with open(DB_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return []
    return []

def save_db(data):
    with open(DB_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def send_discord_log(title, desc, color=3066993):
    if not WEB_DISCORD:
        return
    embed = {
        "title": title,
        "description": desc,
        "color": color
    }
    try:
        requests.post(WEB_DISCORD, json={"embeds": [embed]}, timeout=10)
    except Exception:
        pass

def is_domain_live(domain):
    try:
        socket.setdefaulttimeout(3)
        socket.gethostbyname(domain)
        return True
    except Exception:
        return False

def is_valid_business_email(target_email):
    if not target_email or "@" not in target_email:
        return False
    target = target_email.lower().strip()
    
    for pre in BANNED_EMAIL_PREFIXES:
        if target.startswith(pre):
            return False
            
    for dom in BANNED_EMAIL_DOMAINS:
        if target.endswith(f"@{dom}") or f"@{dom}" in target:
            return False
            
    if any(target.endswith(ext) for ext in [".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg"]):
        return False

    try:
        domain_part = target.split("@")[1].strip()
        if not is_domain_live(domain_part):
            return False
    except Exception:
        return False
        
    return True

def send_cold_email(to_email, business_name, city):
    if not GMAIL_USER or not GMAIL_APP_PASSWORD:
        return False
    
    subject = f"Quick question for {business_name} (24/7 AI Booking + Website)"
    body = f"""Hello {business_name} Team,

I noticed your business in {city} on Google Maps does not have an automated website with 24/7 online booking attached.

At UMMEHIBA TECH, we build sleek websites integrated with a 24/7 AI Receptionist that answers customer questions and books appointments automatically.

🔗 Test our live interactive AI demo & see pricing here: {PORTFOLIO_LINK}

Would you like us to set this up for {business_name} this week?

Best regards,
UMMEHIBA TECH
(Reply STOP to opt out)
"""
    msg = MIMEText(body, "plain", "utf-8")
    msg["Subject"] = subject
    msg["From"] = f"UMMEHIBA TECH <{GMAIL_USER}>"
    msg["To"] = to_email

    try:
        server = smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=15)
        server.login(GMAIL_USER, GMAIL_APP_PASSWORD)
        server.send_message(msg)
        server.quit()
        return True
    except Exception as e:
        print(f"SMTP Error: {e}")
        return False

def check_inbox_and_reply(leads):
    if not GMAIL_USER or not GMAIL_APP_PASSWORD:
        return
    try:
        mail = imaplib.IMAP4_SSL("imap.gmail.com")
        mail.login(GMAIL_USER, GMAIL_APP_PASSWORD)
        mail.select("inbox")

        status, messages = mail.search(None, "UNSEEN")
        if status != "OK":
            return

        ignored_senders = [
            "noreply", "no-reply", "notification", "notifications", "mailer-daemon",
            "postmaster", "google.com", "github.com", "vercel.com", "alert", "security", "newfold.com"
        ]

        for num in messages[0].split():
            res, msg_data = mail.fetch(num, "(RFC822)")
            for response in msg_data:
                if isinstance(response, tuple):
                    msg = email.message_from_bytes(response[1])
                    sender = msg.get("From", "")
                    subject, encoding = decode_header(msg.get("Subject", ""))[0]
                    if isinstance(subject, bytes):
                        subject = subject.decode(encoding if encoding else "utf-8", errors="ignore")

                    sender_lower = sender.lower()
                    if any(x in sender_lower for x in ignored_senders):
                        continue

                    body = ""
                    if msg.is_multipart():
                        for part in msg.walk():
                            if part.get_content_type() == "text/plain":
                                body = part.get_payload(decode=True).decode(errors="ignore")
                                break
                    else:
                        body = msg.get_payload(decode=True).decode(errors="ignore")

                    raw_from = email.utils.parseaddr(sender)[1]
                    if not raw_from:
                        continue

                    # STRICT PRICING RULES (KAAM KE LEHAZ SE RATES)
                    if GEMINI_KEY:
                        prompt = f"""
                        You are the Senior Executive Closer at UMMEHIBA TECH.
                        Client Email: "{raw_from}"
                        Client Message: "{body}"
                        
                        CRITICAL PRICING & SCOPE RULES:
                        1. STANDARD CLINIC/BUSINESS WEBSITE (5 Pages + AI Booking): $549.
                        2. FULL E-COMMERCE / SELLING PRODUCTS / SHOPPING CART: $1,200 to $1,800.
                        3. CUSTOM ENTERPRISE SOFTWARE / PORTAL / APP: $2,500 to $4,500+.
                        NEVER quote cheap $549 if the client wants an e-commerce store or custom database!
                        
                        4. NO CALLS/MEETINGS: We close 100% via written scope & live demo link: {PORTFOLIO_LINK}
                        5. If client is ready to pay standard scope, set is_ready_to_pay to true.
                        6. If client wants high-ticket custom/ecommerce work, set is_high_ticket to true.

                        Respond in STRICT JSON:
                        {{
                            "reply_text": "Polite, authoritative 3-line email response tailored exactly to the scope above",
                            "is_ready_to_pay": true/false,
                            "is_high_ticket": true/false
                        }}
                        """
                        try:
                            url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={GEMINI_KEY}"
                            resp = requests.post(url, json={"contents": [{"parts": [{"text": prompt}]}]}, timeout=12)
                            if resp.status_code == 200:
                                raw_ai = resp.json()['candidates'][0]['content']['parts'][0]['text']
                                clean = re.sub(r'```json\s*|\s*```', '', raw_ai).strip()
                                ai_res = json.loads(clean)
                                
                                reply_msg = MIMEText(ai_res.get("reply_text", ""), "plain", "utf-8")
                                reply_msg["Subject"] = f"Re: {subject}"
                                reply_msg["From"] = f"UMMEHIBA TECH <{GMAIL_USER}>"
                                reply_msg["To"] = raw_from

                                srv = smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=15)
                                srv.login(GMAIL_USER, GMAIL_APP_PASSWORD)
                                srv.send_message(reply_msg)
                                srv.quit()

                                if ai_res.get("is_high_ticket"):
                                    send_discord_log(
                                        "💎 HIGH-TICKET CUSTOM INQUIRY DETECTED!",
                                        f"**Client:** {raw_from}\n**Message:** {body}\n\n**Action:** Client wants custom/e-commerce. Rate is high-ticket ($1,200 - $3,500+). Consult developer before final invoice.",
                                        color=15844367
                                    )
                                elif ai_res.get("is_ready_to_pay"):
                                    send_discord_log(
                                        "🚨 @everyone CLIENT READY TO PAY!",
                                        f"**Client:** {raw_from}\n**Message:** {body}\n\n**Action:** Send Payment Details / Wise Link Now!",
                                        color=15158332
                                    )
                                else:
                                    send_discord_log(
                                        "💬 Auto-Replied to Client Inquiry",
                                        f"**To:** {raw_from}\n**Replied:** {ai_res.get('reply_text')}",
                                        color=3447003
                                    )
                        except Exception as e:
                            print(f"Closer error: {e}")
        mail.close()
        mail.logout()
    except Exception as e:
        print(f"IMAP Error: {e}")

def main():
    print("🚀 Running AI OS (Email Marketer & Auto Closer)...")
    leads = load_db()
    
    sent_in_this_round = 0
    for lead in leads:
        if sent_in_this_round >= 8:
            break
        
        status = lead.get("status", "NEW")
        target_email = lead.get("email", "")
        
        if status == "NEW" and is_valid_business_email(target_email):
            b_name = lead.get("name", "Business Owner")
            city = lead.get("city", "Dubai")
            
            if send_cold_email(target_email, b_name, city):
                lead["status"] = "EMAILED"
                lead["last_contact"] = time.strftime("%Y-%m-%d %H:%M")
                sent_in_this_round += 1
                time.sleep(2)
        elif status == "NEW" and not is_valid_business_email(target_email):
            lead["status"] = "INVALID_EMAIL"

    save_db(leads)
    check_inbox_and_reply(leads)
    print("AI OS cycle complete.")

if __name__ == "__main__":
    main()
