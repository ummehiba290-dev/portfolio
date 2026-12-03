import os
import json
import datetime
import time
import socket
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

# ==========================================
# 🛑 EMERGENCY SAFETY LOCK
# ==========================================
# Jab tak aap khud 'LIVE_SENDING = True' na karein, 
# yeh kisi ko asli email NAHI bhejega, sirf test karega!
LIVE_SENDING = False

# Hardcoded Permanent Blacklist: Inhein ZINDAGI MEIN DOBARA KABHI EMAIL NAHI JAYEGA
PERMANENT_BLACKLIST = {
    "info@precisiondental.ae",
    "info@precisiondentaldubai.com",
    "info@precisiondentalclinic.com",
    "info@biolitedubai.com",
    "info@luciaclinic.com",
    "info@thenovaclinic.com",
    "info@auraclinic.ae",
    "enquiries@thedentalstudio.ae",
    "info@skyviewdubai.com",
    "info@kharz.ae",
    "info@williamsinternationalgroup.com",
    "info@stradauae.com",
    "hello@hudsonsproperty.com",
    "info@districtuae.com"
}

LEADS_FILE = "leads_db.json"
SENT_HISTORY_FILE = "sent_history.json"
GMAIL_USER = os.getenv("GMAIL_USER", "").strip()
GMAIL_APP_PASSWORD = os.getenv("GMAIL_APP_PASSWORD", "").strip()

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

def main():
    print("==================================================")
    print("[*] SALES CLOSER: STRICT ANTI-SPAM LOCK ACTIVE")
    print(f"[*] LIVE_SENDING Mode: {'ON' if LIVE_SENDING else 'OFF (SAFE MODE)'}")
    print("==================================================")

    leads = load_json(LEADS_FILE, [])
    sent_history = load_json(SENT_HISTORY_FILE, {})

    # Mark all blacklisted leads in memory immediately
    for lead in leads:
        em = str(lead.get("email") or "").strip().lower()
        nm = str(lead.get("name") or "").strip().lower()
        if any(b in em for b in PERMANENT_BLACKLIST) or "precision dental" in nm or lead.get("emailed") is True:
            lead["emailed"] = True
            lead["status"] = "contacted_locked"
            if em:
                sent_history[em] = {"count": 1, "locked": True}

    save_json(LEADS_FILE, leads)
    save_json(SENT_HISTORY_FILE, sent_history)

    if not LIVE_SENDING:
        print("[🛑 EMERGENCY BRAKE] Email sending is currently PAUSED to protect your Gmail.")
        print("[✓] All previous clients (including Precision Dental) are PERMANENTLY LOCKED.")
        return

if __name__ == "__main__":
    main()
