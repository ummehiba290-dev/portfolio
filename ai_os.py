import os
import json
import datetime
import time
import socket
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

# Socket timeout taake domain check par script freeze na ho
socket.setdefaulttimeout(5)

LEADS_FILE = "leads_db.json"
SENT_HISTORY_FILE = "sent_history.json"

GMAIL_USER = os.getenv("GMAIL_USER", "").strip()
GMAIL_APP_PASSWORD = os.getenv("GMAIL_APP_PASSWORD", "").strip()

MAX_EMAILS_PER_RUN = 2  # Strict: Har run par maximum sirf 2 naye clients

def load_json(filepath, default_val):
    if os.path.exists(filepath):
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return default_val
    return default_val

def save_json(filepath, data):
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

def is_domain_live(email: str) -> bool:
    try:
        domain = email.split("@")[1].strip()
        socket.gethostbyname(domain)
        return True
    except Exception:
        return False

def generate_pitch(client_name: str, niche: str) -> dict:
    subject = f"Quick question regarding {client_name}'s client experience"
    body = f"""Hi {client_name} Team,

I recently came across your practice and was genuinely impressed by your reputation in the {niche} space.

We specialize in developing modern web platforms and 24/7 intelligent booking assistants tailored specifically for luxury clinics and premium brands.

Our systems help automate client inquiries and streamline appointment bookings effortlessly, ensuring you never miss a high-value patient inquiry after hours.

Would you be open to a quick 2-minute overview of how this could enhance your client intake?

Best regards,
Umme Hiba
Lead Technologist | UMMEHIBA TECH
Portfolio: https://ummehiba290-dev.github.io/portfolio/
"""
    return {"subject": subject, "body": body}

def send_email_smtp(to_email: str, subject: str, body: str) -> bool:
    if not GMAIL_USER or not GMAIL_APP_PASSWORD:
        print("[!] Gmail credentials missing in environment.")
        return False

    msg = MIMEMultipart()
    msg["From"] = f"Umme Hiba <{GMAIL_USER}>"
    msg["To"] = to_email
    msg["Subject"] = subject
    msg.attach(MIMEText(body, "plain"))

    try:
        server = smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=15)
        server.login(GMAIL_USER, GMAIL_APP_PASSWORD)
        server.send_message(msg)
        server.quit()
        return True
    except Exception as e:
        print(f"[!] SMTP Error for {to_email}: {e}")
        return False

def main():
    print("==================================================")
    print("[*] SALES CLOSER: ANTI-SPAM PROTECTED OUTREACH")
    print(f"[*] Max limit this run: {MAX_EMAILS_PER_RUN} emails")
    print("==================================================")

    leads = load_json(LEADS_FILE, [])
    sent_history = load_json(SENT_HISTORY_FILE, {})
    
    now = datetime.datetime.utcnow()
    emails_sent = 0

    for lead in leads:
        if emails_sent >= MAX_EMAILS_PER_RUN:
            print(f"[*] Reached safe session limit ({MAX_EMAILS_PER_RUN}). Stopping to protect Gmail.")
            break

        if not isinstance(lead, dict):
            continue

        # Safe extraction: prevents NoneType AttributeError
        raw_email = lead.get("email")
        email = str(raw_email or "").strip().lower()

        if not email or "@" not in email or "." not in email.split("@")[-1]:
            continue

        # RULE 1: Agar pehle se email bheja ja chuka hai toh dobara HAR GIZ nahi bhejna
        if email in sent_history or lead.get("emailed") is True:
            if email not in sent_history:
                sent_history[email] = {
                    "count": 1,
                    "last_sent": str(lead.get("emailed_at") or now.strftime("%Y-%m-%d %H:%M:%S"))
                }
            continue

        # RULE 2: Domain check taake bounce na ho
        if not is_domain_live(email):
            print(f"[!] Domain inactive for {email}, skipping.")
            continue

        client_name = str(lead.get("name") or "Business").split(" - ")[0].split(" | ")[0].strip()
        niche = str(lead.get("niche") or "Clinic").strip()

        print(f"[*] Pitching fresh lead: {client_name} <{email}>...")
        pitch = generate_pitch(client_name, niche)

        success = send_email_smtp(email, pitch["subject"], pitch["body"])
        if success:
            timestamp_str = now.strftime("%Y-%m-%d %H:%M:%S")
            lead["emailed"] = True
            lead["emailed_at"] = timestamp_str
            sent_history[email] = {
                "count": 1,
                "last_sent": timestamp_str,
                "client": client_name
            }
            emails_sent += 1
            print(f"[✓] Email delivered to: {email}")

            save_json(LEADS_FILE, leads)
            save_json(SENT_HISTORY_FILE, sent_history)

            # 15 seconds safe human pause
            time.sleep(15)

    print(f"[✓] Outreach completed. Fresh emails sent this session: {emails_sent}")

if __name__ == "__main__":
    main()
