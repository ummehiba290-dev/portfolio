import os
import json
import datetime
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

LEADS_FILE = "leads_db.json"
GMAIL_USER = os.getenv("GMAIL_USER", "").strip()
GMAIL_APP_PASSWORD = os.getenv("GMAIL_APP_PASSWORD", "").strip()

def load_leads():
    if os.path.exists(LEADS_FILE):
        try:
            with open(LEADS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return []
    return []

def main():
    print("==================================================")
    print("[*] AI SALES OS - SAFETY PAUSE ACTIVE")
    print("==================================================")
    
    leads = load_leads()
    print(f"[*] Total leads safely stored in database: {len(leads)}")
    
    # Check if credentials exist and are safe
    if not GMAIL_USER or not GMAIL_APP_PASSWORD:
        print("[!] Gmail credentials not active. Email sending safely paused.")
        return

    # Safety Test Connection without crashing
    try:
        server = smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=10)
        server.login(GMAIL_USER, GMAIL_APP_PASSWORD)
        server.quit()
        print("[✓] Gmail connection is LIVE and safe.")
    except Exception as e:
        print(f"[⚠️ SAFETY LOCK] Gmail account is currently disabled/restricted by Google: {e}")
        print("[*] Email sending is PAUSED to protect the system. Database & Hunter remain active.")
        return

if __name__ == "__main__":
    main()
