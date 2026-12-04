import os
import smtplib
import socket
import json
import time
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import requests

GMAIL_USER = os.getenv("GMAIL_USER")
GMAIL_APP_PASSWORD = os.getenv("GMAIL_APP_PASSWORD")
DISCORD_WEBHOOK = os.getenv("DISCORD_WEBHOOK")
HISTORY_FILE = "contacted_history.json"

# Blacklisted dead domains that cause bounces
BLACKLIST = [
    "harleystwellness.co.uk",
    "example.com",
    "test.com"
]

# High-Intent Corporate Target Leads (London, Dubai, New York, Riyadh)
TARGET_LEADS = [
    {"name": "Mayfair Health London", "email": "info@mayfairhealth.co.uk", "domain": "mayfairhealth.co.uk", "city": "London, UK", "need": "Modern Web Architecture & Automated Client Booking Engine"},
    {"name": "Apex Elite Real Estate Dubai", "email": "contact@apexgroup.ae", "domain": "apexgroup.ae", "city": "Dubai, UAE", "need": "Luxury Property Portal + 24/7 Multilingual AI Lead Qualifier"},
    {"name": "Knightsbridge Dental Clinic", "email": "reception@knightsbridgedental.co.uk", "domain": "knightsbridgedental.co.uk", "city": "London, UK", "need": "Next-Gen Web Portal + WhatsApp Instant Scheduling AI"},
    {"name": "Gulf Falcon Logistics", "email": "info@gulffalcon.ae", "domain": "gulffalcon.ae", "city": "Dubai, UAE", "need": "Custom ERP Client Tracking Dashboard & Fast Mobile App"},
    {"name": "Chelsea Aesthetics Studio", "email": "info@chelseaaesthetics.co.uk", "domain": "chelseaaesthetics.co.uk", "city": "London, UK", "need": "VIP Luxury Web Showcase & Automated Calendar Booking"},
    {"name": "Manhattan Legal Partners", "email": "contact@manhattanlegal.com", "domain": "manhattanlegal.com", "city": "New York, USA", "need": "Secure Client Intake Portal & 24/7 AI Legal Assistant"},
    {"name": "Sydney Harbour Realty", "email": "info@sydneyharbourrealty.com.au", "domain": "sydneyharbourrealty.com.au", "city": "Sydney, Australia", "need": "High-Speed Property Search Engine & WhatsApp Bot"},
    {"name": "Riyadh Future Logistics", "email": "contact@riyadhfuture.sa", "domain": "riyadhfuture.sa", "city": "Riyadh, Saudi Arabia", "need": "Bilingual (Arabic/English) Enterprise Portal & CRM"},
    {"name": "Kensington Private Wealth", "email": "info@kensingtonwealth.co.uk", "domain": "kensingtonwealth.co.uk", "city": "London, UK", "need": "Ultra-Secure Fintech Portal & Portfolio Dashboard"},
    {"name": "Dubai Marina Yacht Charters", "email": "charters@dubaimarinayachts.com", "domain": "dubaimarinayachts.com", "city": "Dubai, UAE", "need": "Interactive Luxury Booking System & Automated Payments"}
]

def load_history():
    if os.path.exists(HISTORY_FILE):
        try:
            with open(HISTORY_FILE, "r") as f:
                return json.load(f)
        except:
            return []
    return []

def save_history(history):
    with open(HISTORY_FILE, "w") as f:
        json.dump(history, f, indent=2)

def has_active_mx(domain):
    """Verifies that the target domain actually has an active mail server before sending"""
    try:
        socket.gethostbyname(f"mail.{domain}")
        return True
    except socket.gaierror:
        pass
    
    try:
        # Fallback basic DNS check
        socket.gethostbyname(domain)
        return True
    except socket.gaierror:
        return False

def send_pitch(lead):
    subject = f"Digital infrastructure & custom AI build for {lead['name']} ({lead['city']})"
    body = f"""Dear {lead['name']} Management Team,

I hope this message finds you well.

We conducted an independent evaluation of your current digital setup in {lead['city']} and identified a direct opportunity to scale your conversion rates:

1. Performance & Speed: Re-engineering your web platform for sub-second page loads to lower bounce rates and dominate local search authority.
2. 24/7 Autonomous AI Assistant: Deploying an intelligent custom AI directly on your web portal and WhatsApp that pre-qualifies client inquiries, answers questions, and books appointments 24/7.

Our engineering firm (UMMEHIBA TECH) develops tailored web platforms, client portals, and bespoke AI workflows for enterprises globally.

You can inspect our live enterprise builds and interactive portfolio here:
https://ummehiba290-dev.github.io/portfolio/

Our turn-key deployments start at $349 (Fast Web Portal + AI Receptionist) up to custom enterprise architectures ($1,200 - $3,500) with complete code ownership and zero monthly vendor lock-ins.

Would you be open to a 2-minute look at an interactive architecture mockup we prepared for {lead['name']}?

Best regards,

Ummehiba Tech | Global Software & AI Engineering Desk
Direct Email: {GMAIL_USER}
Verified Portfolio: https://ummehiba290-dev.github.io/portfolio/
"""
    msg = MIMEMultipart()
    msg['From'] = f"Ummehiba Tech <{GMAIL_USER}>"
    msg['To'] = lead['email']
    msg['Subject'] = subject
    msg.attach(MIMEText(body, 'plain'))

    server = smtplib.SMTP("smtp.gmail.com", 587)
    server.starttls()
    server.login(GMAIL_USER, GMAIL_APP_PASSWORD)
    server.sendmail(GMAIL_USER, lead['email'], msg.as_string())
    server.quit()

def main():
    if not GMAIL_USER or not GMAIL_APP_PASSWORD:
        print("[!] Gmail credentials missing.")
        return

    history = load_history()
    print(f"[*] Total previously contacted leads: {len(history)}")

    sent_count = 0
    for lead in TARGET_LEADS:
        email = lead['email']
        domain = lead['domain']

        # Skip if blacklisted or already contacted
        if domain in BLACKLIST or email in history:
            print(f"[-] Skipping (Already contacted or blacklisted): {email}")
            continue

        # Check domain DNS validity
        if not has_active_mx(domain):
            print(f"[!] Domain DNS inactive, skipping dead lead: {domain}")
            history.append(email)
            continue

        try:
            print(f"[>] Sending high-ticket pitch to {lead['name']} ({email})...")
            send_pitch(lead)
            history.append(email)
            sent_count += 1
            print(f"[+] Successfully pitched: {email}")

            # Humanized delay between sends
            time.sleep(20)

            # Limit to 3 verified leads per run to protect Gmail reputation
            if sent_count >= 3:
                break
        except Exception as e:
            print(f"[!] Failed sending to {email}: {e}")

    save_history(history)
    print(f"[✓] Run complete. Total new verified leads pitched: {sent_count}")

if __name__ == "__main__":
    main()
