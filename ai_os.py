import os
import sys
import json
import imaplib
import email
from email.header import decode_header
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import requests
import datetime

# ================= CONFIGURATION & SECRETS =================
GMAIL_USER = os.getenv("GMAIL_USER", "").strip()
GMAIL_APP_PASSWORD = os.getenv("GMAIL_APP_PASSWORD", "").strip()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY") or os.getenv("GEMINI_KEY", "").strip()
DISCORD_BOSS_WEBHOOK = os.getenv("DISCORD_WEBHOOK") or os.getenv("DISCORD_BOSS_WEBHOOK", "").strip()
DEAL_LOCK_WEBHOOK = os.getenv("DEAL_LOCK_WEBHOOK") or os.getenv("DEALS_LOCK", "").strip()
BOSS_COMMAND = os.getenv("BOSS_COMMAND", "standard_run")
BOSS_ORDER = os.getenv("BOSS_ORDER", "")

PORTFOLIO_URL = "https://ummehiba290-dev.github.io/portfolio/"
REPLIED_FILE = "replied_threads.json"
HISTORY_FILE = "contacted_history.json"

# ================= HELPER FUNCTIONS =================
def load_json(filepath):
    if os.path.exists(filepath):
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return []
    return []

def save_json(filepath, data):
    try:
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
    except Exception as e:
        print(f"Error saving {filepath}: {e}")

def send_discord(webhook_url, content=None, embeds=None):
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
        print(f"Discord Webhook Error: {e}")

# ================= BOT & SURVEY FILTER =================
def is_automated_or_bot(subject, sender, body):
    """Detects Zendesk tickets, surveys, out-of-office, bounce notifications, and autoresponders."""
    subject_lower = subject.lower()
    sender_lower = sender.lower()
    body_lower = body.lower()

    # 1. Bot & System Senders
    bot_senders = [
        "mailer-daemon", "postmaster", "no-reply", "noreply", "donotreply", 
        "survey", "feedback", "notification", "cx@", "customercare", "helpdesk"
    ]
    if any(bot in sender_lower for bot in bot_senders):
        return True

    # 2. Automated Subjects (Tickets, Surveys, Out of office, CSAT)
    bot_subjects = [
        "ticket #", "ticket:", "automatic reply", "auto-reply", "out of office",
        "we value your feedback", "your opinion matters", "rate your experience",
        "customer satisfaction", "undeliverable", "delivery status notification",
        "thank you for contacting", "inquiry received", "acknowledgment", "vendor registration",
        "survey", "review your experience"
    ]
    if any(bs in subject_lower for bs in bot_subjects):
        return True

    # 3. System Body Phrases
    bot_phrases = [
        "this is an automated message", "do not reply to this email",
        "ticket has been created", "forwarded to the relevant department",
        "rate our service", "take our survey", "click here to leave feedback",
        "your ticket #", "auto-submitted", "we have received your request",
        "vendor inquiry has been forwarded"
    ]
    if any(bp in body_lower for bp in bot_phrases):
        return True

    return False

# ================= AI NEGOTIATOR & INBOX MONITOR =================
def monitor_inbox_and_negotiate():
    if not GMAIL_USER or not GMAIL_APP_PASSWORD:
        print("[!] Gmail credentials missing. Skipping inbox scan.")
        return

    print("🔍 [INBOX MONITOR] Scanning for client replies...")
    replied_threads = load_json(REPLIED_FILE)
    if not isinstance(replied_threads, list):
        replied_threads = []

    try:
        mail = imaplib.IMAP4_SSL("imap.gmail.com")
        mail.login(GMAIL_USER, GMAIL_APP_PASSWORD)
        mail.select("inbox")

        # Search for messages received in the last 4 days (covers read & unread)
        date_cutoff = (datetime.datetime.now() - datetime.timedelta(days=4)).strftime("%d-%b-%Y")
        status, messages = mail.search(None, f'(SINCE "{date_cutoff}")')
        
        if status != "OK" or not messages[0]:
            print("No recent messages found.")
            mail.logout()
            return

        msg_ids = messages[0].split()
        for msg_id in reversed(msg_ids[-25:]):  # Inspect last 25 recent emails
            res, msg_data = mail.fetch(msg_id, "(RFC822)")
            if res != "OK":
                continue

            raw_email = msg_data[0][1]
            msg = email.message_from_bytes(raw_email)

            # Get Message-ID header
            message_id_header = msg.get("Message-ID", "").strip() or str(msg_id)
            if message_id_header in replied_threads:
                continue

            # Decode Subject
            subject, encoding = decode_header(msg.get("Subject", "No Subject"))[0]
            if isinstance(subject, bytes):
                subject = subject.decode(encoding or "utf-8", errors="ignore")

            sender = msg.get("From", "")

            # Don't reply to self
            if GMAIL_USER.lower() in sender.lower():
                continue

            # Extract Plaintext Body
            body = ""
            if msg.is_multipart():
                for part in msg.walk():
                    content_type = part.get_content_type()
                    content_disposition = str(part.get("Content-Disposition"))
                    if content_type == "text/plain" and "attachment" not in content_disposition:
                        payload = part.get_payload(decode=True)
                        if payload:
                            body = payload.decode(errors="ignore")
                            break
            else:
                payload = msg.get_payload(decode=True)
                if payload:
                    body = payload.decode(errors="ignore")

            # Check if this email is a BOT / TICKET / SURVEY
            if is_automated_or_bot(subject, sender, body):
                print(f"🤖 [BOT/SURVEY SKIPPED] Ignored auto-reply/ticket: {subject} ({sender})")
                replied_threads.append(message_id_header)
                save_json(REPLIED_FILE, replied_threads)
                continue

            # Check if this is a genuine reply to our pitch
            is_reply = any(prefix in subject.lower() for prefix in ["re:", "fwd:"]) or "driven" in body.lower() or "portfolio" in body.lower() or "website" in body.lower()

            if is_reply:
                print(f"🔥 [REAL HUMAN LEAD DETECTED] From: {sender} | Subject: {subject}")
                
                # Generate AI Negotiation via Gemini
                ai_reply = generate_ai_negotiation(sender, subject, body)
                
                if ai_reply:
                    # Send Email Back
                    send_negotiation_email(sender, subject, ai_reply)
                    
                    # Alert Discord Deals Lock
                    discord_embed = {
                        "title": "🎯 REAL CLIENT ENGAGED (Deal Negotiating)",
                        "color": 0xFFD700,
                        "fields": [
                            {"name": "Client", "value": f"`{sender}`", "inline": False},
                            {"name": "Subject", "value": subject, "inline": False},
                            {"name": "Client Inquiry Snippet", "value": body[:300] + ("..." if len(body) > 300 else ""), "inline": False},
                            {"name": "AI Counter-Offer Sent", "value": ai_reply[:400] + "...", "inline": False}
                        ],
                        "footer": {"text": "Autonomous Deal Closer • Ummehiba Tech Studio"}
                    }
                    send_discord(DEAL_LOCK_WEBHOOK, embeds=[discord_embed])

                # Mark as handled
                replied_threads.append(message_id_header)
                save_json(REPLIED_FILE, replied_threads)

        mail.logout()
    except Exception as e:
        print(f"Inbox monitoring error: {e}")

def generate_ai_negotiation(sender, subject, body):
    if not GEMINI_API_KEY:
        return "Hi,\n\nThank you for reaching out! We can design and deploy a high-converting web and AI infrastructure for your brand within 4-6 business days.\n\nOur full portfolio: " + PORTFOLIO_URL + "\n\nWould you prefer our $349 Starter Growth setup or the $549 Full Enterprise Suite?\n\nBest regards,\nUmmehiba Tech Studio"

    prompt = f"""
You are the Lead Digital Strategist at Ummehiba Tech Studio ({PORTFOLIO_URL}).
A prospective client responded to our pitch.

Client: {sender}
Subject: {subject}
Message:
{body}

Task:
Write a high-converting, professional, razor-sharp response:
1. Acknowledge their specific questions or needs.
2. Present our fast turnaround (4-6 business days) and modern stack (AI agents, Next.js speed, high-conversion UI).
3. Mention our pricing:
   - Starter Business Build: $349
   - Complete Enterprise & Automation Build: $549
4. Give a direct link to our live portfolio: {PORTFOLIO_URL}
5. Close with a clear call to action to lock in their build slot.
6. Zero fluff, professional tone, no phone calls required.
"""
    try:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={GEMINI_API_KEY}"
        payload = {"contents": [{"parts": [{"text": prompt}]}]}
        res = requests.post(url, json=payload, timeout=20)
        data = res.json()
        return data["candidates"][0]["content"]["parts"][0]["text"].strip()
    except Exception as e:
        print(f"Gemini API Error: {e}")
        return None

def send_negotiation_email(to_email, original_subject, reply_body):
    try:
        # Extract clean email address if format is "Name <email@domain.com>"
        import re
        match = re.search(r'<([^>]+)>', to_email)
        recipient = match.group(1) if match else to_email.strip()

        subject = original_subject if original_subject.lower().startswith("re:") else f"Re: {original_subject}"

        msg = MIMEMultipart()
        msg["From"] = f"Ummehiba Tech Studio <{GMAIL_USER}>"
        msg["To"] = recipient
        msg["Subject"] = subject
        msg.attach(MIMEText(reply_body, "plain"))

        server = smtplib.SMTP("smtp.gmail.com", 587)
        server.starttls()
        server.login(GMAIL_USER, GMAIL_APP_PASSWORD)
        server.sendmail(GMAIL_USER, recipient, msg.as_string())
        server.quit()
        print(f"✅ AI Negotiation response delivered to {recipient}")
    except Exception as e:
        print(f"Error sending email to {to_email}: {e}")

# ================= REST OF THE HUNTER & STRATEGIST OS =================
# (Your standard lead generation, verified DNS check & outreach logic continues here)
if __name__ == "__main__":
    print(f"🚀 Starting Agency Engine (Command: {BOSS_COMMAND})...")
    monitor_inbox_and_negotiate()
    # Execute hunter outreach if boss_command is standard_run or full_report
    # ...
