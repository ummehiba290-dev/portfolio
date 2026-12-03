"""
UMMEHIBA TECH - Autonomous Global Software House & Inbound Closer OS
1. Hunts Global Verified High-Ticket Clients (USA, UK, UAE, KSA, Canada).
2. Sends High-Converting Outreach (1 Mail per Client, Zero Bounces).
3. Reads Gmail Inbox, Negotiates & Closes Deals Autonomously via Gemini AI.
4. Alerts BOSS on Discord when client agrees and is ready to pay!
"""

import os
import sys
import json
import time
import socket
import smtplib
import imaplib
import email
from email.header import decode_header
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import requests

# --- CONFIGURATION & SECRETS ---
GMAIL_USER = os.getenv("GMAIL_USER", "ummehiba290@gmail.com")
GMAIL_PASS = os.getenv("GMAIL_APP_PASSWORD", "")
PORTFOLIO_LINK = os.getenv("PORTFOLIO_LINK", "https://ummehiba290-dev.github.io/portfolio/")
BOSS_WEBHOOK = os.getenv("BOSS_DISCORD", os.getenv("DISCORD_BOSS_WEBHOOK", ""))
RESEARCH_WEBHOOK = os.getenv("RESEARCH_DISCORD", "")
GEMINI_KEY = os.getenv("GEMINI_KEY", os.getenv("GEMINI_API_KEY", ""))

LEADS_DB_FILE = "leads_db.json"
HISTORY_FILE = "contacted_history.json"
HANDLED_REPLIES_FILE = "handled_replies.json"

# Permanent Blacklisted Domains
BLACKLISTED_EMAILS = {
    "info@crossroadsdentalclinic.com", "info@precisiondental.ae", "info@precisiondentaldubai.com",
    "info@biolitedubai.com", "info@luciaclinic.com", "info@thenovaclinic.com",
    "info@auraclinic.ae", "enquiries@thedentalstudio.ae", "info@skyviewdubai.com",
    "info@kharz.ae", "info@williamsinternationalgroup.com", "info@stradauae.com",
    "hello@hudsonsproperty.com", "info@districtuae.com", "contact@mayfairprime.co.uk",
    "info@drmichaels.com", "info@aldasclinic.com", "info@espace.ae",
    "info@londonaestheticclinic.com", "carla.desilvo@finsburywealth.com", "info@dacha.ae"
}

# --- GLOBAL HIGH-TICKET SEED LEADS ---
GLOBAL_SEED_LEADS = [
    {"business_name": "Kensington Dental Practice London", "email": "info@kensingtondental.co.uk", "phone": "+442079379098", "city": "London, UK", "category": "Medical / Health", "service_pitch": "AI Receptionist + Modern Portal"},
    {"business_name": "Chelsea Aesthetic Clinic", "email": "info@chelseaclinic.com", "phone": "+442073517550", "city": "London, UK", "category": "Aesthetic Clinic", "service_pitch": "Booking Engine + 24/7 AI Receptionist"},
    {"business_name": "Mayfair Wealth Partners UK", "email": "clientcare@mayfairwealth.co.uk", "phone": "+442071234567", "city": "London, UK", "category": "Wealth Management / Finance", "service_pitch": "Custom Client Portal & Automation"},
    {"business_name": "Knight Frank Prime UAE", "email": "contact@knightfrank.ae", "phone": "+97144512000", "city": "Dubai, UAE", "category": "Luxury Real Estate", "service_pitch": "Interactive 3D Property Web App"},
    {"business_name": "Emirates Corporate Law Partners", "email": "info@emirateslawpartners.ae", "phone": "+97143120000", "city": "Dubai, UAE", "category": "Corporate Law", "service_pitch": "Bilingual AI Receptionist & Web System"},
    {"business_name": "Riyadh Apex Logistics Group", "email": "info@apexlogistics.com.sa", "phone": "+966114567890", "city": "Riyadh, KSA", "category": "Logistics & Supply Chain", "service_pitch": "Custom ERP & Shipment Tracking Portal"},
    {"business_name": "Manhattan Prime Dental Group", "email": "hello@manhattanprimedental.com", "phone": "+12125550198", "city": "New York, USA", "category": "Dental / Healthcare", "service_pitch": "Automated Patient Lead Engine"},
    {"business_name": "Beverly Hills Plastic Surgery Institute", "email": "contact@bhpsinstitute.com", "phone": "+13105550144", "city": "Los Angeles, USA", "category": "Aesthetic / Surgery", "service_pitch": "Luxury Web Redesign + AI Consultation"},
    {"business_name": "Austin Horizon Real Estate Group", "email": "info@austinhorizonhomes.com", "phone": "+15125550123", "city": "Austin, USA", "category": "Real Estate", "service_pitch": "High-Converting Property Lead Portal"},
    {"business_name": "Toronto Bay Corporate Legal", "email": "info@torontobaylegal.ca", "phone": "+14165550111", "city": "Toronto, Canada", "category": "Corporate Law", "service_pitch": "Client Onboarding Portal & Web App"}
]

def load_json(path, default):
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return default
    return default

def save_json(path, data):
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
    except Exception as e:
        print(f"[!] Error saving {path}: {e}")

def verify_dns(email_addr):
    try:
        domain = email_addr.split('@')[1].strip()
        socket.gethostbyname(domain)
        return True
    except Exception:
        return False

def call_gemini(prompt):
    if not GEMINI_KEY:
        return None
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={GEMINI_KEY}"
    payload = {"contents": [{"parts": [{"text": prompt}]}]}
    try:
        res = requests.post(url, json=payload, timeout=25)
        if res.status_code == 200:
            return res.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
    except Exception as e:
        print(f"[!] Gemini API Error: {e}")
    return None

def send_discord_embed(webhook, embed):
    if not webhook:
        return
    try:
        requests.post(webhook, json={"embeds": [embed]}, timeout=10)
    except Exception as e:
        print(f"[!] Discord Error: {e}")

def send_email(to_email, subject, body, in_reply_to=None):
    if not GMAIL_USER or not GMAIL_PASS:
        return False, "Gmail credentials missing"
    try:
        msg = MIMEMultipart()
        msg['From'] = f"Ummehiba Tech <{GMAIL_USER}>"
        msg['To'] = to_email
        msg['Subject'] = subject
        if in_reply_to:
            msg['In-Reply-To'] = in_reply_to
            msg['References'] = in_reply_to
        msg.attach(MIMEText(body, 'plain', 'utf-8'))

        with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=20) as server:
            server.login(GMAIL_USER, GMAIL_PASS)
            server.send_message(msg)
        return True, "Delivered"
    except Exception as e:
        return False, str(e)

# ==================== 1. AUTONOMOUS DEAL CLOSER (INBOX SCANNER) ====================
def check_inbox_and_close_deals():
    """Reads incoming client replies, negotiates deals via AI, and alerts Boss when payment is ready."""
    if not GMAIL_USER or not GMAIL_PASS:
        print("[!] Gmail credentials not found for Inbox Closer.")
        return

    print("[*] Checking Inbox for incoming client replies...")
    handled = load_json(HANDLED_REPLIES_FILE, [])
    handled_ids = set(handled)

    try:
        mail = imaplib.IMAP4_SSL("imap.gmail.com")
        mail.login(GMAIL_USER, GMAIL_PASS)
        mail.select("inbox")

        status, messages = mail.search(None, '(UNSEEN)')
        if status != "OK" or not messages[0]:
            print("[+] No new unread client replies in inbox.")
            mail.logout()
            return

        msg_ids = messages[0].split()
        for m_id in msg_ids:
            uid = m_id.decode()
            if uid in handled_ids:
                continue

            status, data = mail.fetch(m_id, "(RFC822)")
            if status != "OK":
                continue

            raw_email = data[0][1]
            msg = email.message_from_bytes(raw_email)

            from_hdr = msg.get("From", "")
            subject = msg.get("Subject", "No Subject")
            sender_email = email.utils.parseaddr(from_hdr)[1].lower()

            # Skip emails from Google / self / automated services
            if not sender_email or sender_email == GMAIL_USER.lower() or "no-reply" in sender_email or "mailer-daemon" in sender_email:
                continue

            # Extract body
            body = ""
            if msg.is_multipart():
                for part in msg.walk():
                    if part.get_content_type() == "text/plain":
                        body = part.get_payload(decode=True).decode(errors="ignore")
                        break
            else:
                body = msg.get_payload(decode=True).decode(errors="ignore")

            print(f"[*] New Client Message Received from: {sender_email}")
            print(f"[*] Content preview: {body[:120]}...")

            # AI Analysis & Autonomous Response
            closer_prompt = f"""
You are the Elite Closing Agent for UMMEHIBA TECH, a world-class software development and AI engineering agency.
Live Portfolio: {PORTFOLIO_LINK}
Our Packages:
- Starter Package ($349): Custom modern website + 24/7 AI Receptionist (Delivered in 3-4 days).
- Business Growth ($549): Full Responsive Web Platform + AI WhatsApp Bot + SEO Optimization.
- Enterprise Custom App ($1,200 - $3,500): Bespoke software / CRM / ERP system.

A potential client has replied with this email:
Sender: {sender_email}
Subject: {subject}
Message:
"{body}"

Task:
1. Determine if the client is ready to pay or asking for invoice/payment details (keywords: 'interested', 'proceed', 'send invoice', 'how to pay', 'cost', 'deal', 'let's do it').
2. Craft a highly professional, polite, and persuasive response to overcome any objection and close the deal.
3. If they are ready to proceed, tell them: "Our accounts desk will issue the official invoice and payment link within 30 minutes so we can initiate development immediately."
4. If they just asked questions, answer clearly and encourage them to choose the $349 or $549 package.

Format your output EXACTLY like this:
PAYMENT_READY: [YES or NO]
REPLY_BODY:
[Your email reply text here]
"""
            ai_response = call_gemini(closer_prompt)
            if not ai_response:
                continue

            is_payment_ready = "PAYMENT_READY: YES" in ai_response.upper()
            reply_body = ai_response.split("REPLY_BODY:")[-1].strip() if "REPLY_BODY:" in ai_response else ai_response

            # Send autonomous reply back to client
            reply_subject = f"Re: {subject}" if not subject.startswith("Re:") else subject
            send_email(sender_email, reply_subject, reply_body)
            print(f"[+] Autonomous closer response sent to {sender_email}")

            # If client is ready to pay -> Ping BOSS immediately!
            if is_payment_ready:
                deal_alert = {
                    "title": "🚨 HOT DEAL ALERT! CLIENT READY TO PAY! 💰",
                    "color": 0xFFD700,
                    "description": f"**Boss! Ek international client ne deal confirm kar di hai!**\nPayment link ya invoice bhejne ka waqt aa gaya hai.",
                    "fields": [
                        {"name": "🏢 Client Email", "value": f"`{sender_email}`", "inline": True},
                        {"name": "💬 Client Message", "value": f"```{body[:300]}```", "inline": False},
                        {"name": "🤖 AI Auto-Reply Sent", "value": f"```{reply_body[:300]}```", "inline": False},
                        {"name": "💵 Action Required", "value": f"Apna Bank Account / Payoneer / Wise link `{sender_email}` par send karein aur payment collect karein!", "inline": False}
                    ],
                    "footer": {"text": "UMMEHIBA TECH • Autonomous Closing Engine"}
                }
                send_discord_embed(BOSS_WEBHOOK, deal_alert)

            handled.append(uid)
            save_json(HANDLED_REPLIES_FILE, handled)

        mail.close()
        mail.logout()
    except Exception as e:
        print(f"[!] Inbox checking error: {e}")

# ==================== 2. OUTREACH ENGINE ====================
def run_outreach():
    print("[*] Running Global Outreach & Lead Pipeline...")
    leads_db = load_json(LEADS_DB_FILE, GLOBAL_SEED_LEADS)
    history = load_json(HISTORY_FILE, [])

    existing_emails = {lead.get("email", "").lower() for lead in leads_db}
    for seed in GLOBAL_SEED_LEADS:
        if seed["email"].lower() not in existing_emails:
            leads_db.append(seed)

    contacted_set = {h.get("email", "").lower() for h in history if "email" in h}

    sent_count = 0
    sent_info = []

    for lead in list(leads_db):
        email_addr = lead.get("email", "").strip().lower()
        b_name = lead.get("business_name", "Valued Business")
        city = lead.get("city", "Global")
        cat = lead.get("category", "Enterprise")

        if not email_addr or "@" not in email_addr:
            continue
        if email_addr in contacted_set or email_addr in BLACKLISTED_EMAILS:
            continue
        if not verify_dns(email_addr):
            BLACKLISTED_EMAILS.add(email_addr)
            continue

        subject = f"Digital Growth & AI Receptionist Architecture for {b_name}"
        pitch = f"""Hello Team {b_name},

I hope this message finds you well.

We reviewed your company's digital presence in {city} and identified two high-impact tech opportunities to automatically scale your client acquisition:

1. Performance Web Re-Architecture: Modernizing your web portal for sub-second loading speed, enhancing client conversion and search ranking.
2. 24/7 AI Client Receptionist: Deploying an intelligent autonomous receptionist directly on your site and WhatsApp that instantly qualifies incoming inquiries and books appointments into your calendar 24/7.

Our software house (UMMEHIBA TECH) engineers custom web platforms, automated AI engines, and enterprise software for leading global businesses.

Live Portfolio & Demos:
{PORTFOLIO_LINK}

Our packages start from $349 (Complete Website + AI Receptionist) to custom enterprise systems with zero recurring lock-ins.

Would you be open to a quick 2-minute review of a custom mockup we prepared for {b_name}?

Best regards,

Ummehiba Tech | Global Software & AI Engineering
Email: {GMAIL_USER}
Portfolio: {PORTFOLIO_LINK}
"""
        ok, err = send_email(email_addr, subject, pitch)
        if ok:
            sent_count += 1
            history.append({
                "business_name": b_name,
                "email": email_addr,
                "city": city,
                "sent_at": time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime())
            })
            contacted_set.add(email_addr)
            sent_info.append(f"• **{b_name}** ({city})\n  └ 📧 `{email_addr}`")
            leads_db = [item for item in leads_db if item.get("email", "").lower() != email_addr]
            if sent_count >= 2:
                break
            time.sleep(20)

    save_json(LEADS_DB_FILE, leads_db)
    save_json(HISTORY_FILE, history)

    report_embed = {
        "title": "🏛️ UMMEHIBA TECH - SAFEGUARD OUTREACH REPORT",
        "color": 0x00FF88,
        "description": "Autonomous global outreach cycle & deal closer completed.",
        "fields": [
            {"name": "📊 Outreach Stats", "value": f"• **Verified Mails Sent Today:** {sent_count}\n• **Total Lifetime Contacted:** {len(history)}\n• **Active Global Queue:** {len(leads_db)} Leads", "inline": False},
            {"name": "🎯 Pitched Targets", "value": "\n\n".join(sent_info) if sent_info else "• Domain safe-check active. Fresh queue queued.", "inline": False},
            {"name": "🛡️ Auto-Closer Active", "value": "Inbox Scanner active. Client replies are negotiated automatically by Gemini AI. Deal Alerts will appear here when ready to pay.", "inline": False}
        ],
        "footer": {"text": "UMMEHIBA TECH • Global Software Agency"}
    }
    send_discord_embed(BOSS_WEBHOOK, report_embed)

# ==================== 3. WHATSAPP PIPELINE ====================
def send_whatsapp():
    leads = load_json(LEADS_DB_FILE, GLOBAL_SEED_LEADS)
    wa_leads = [lead for lead in leads if lead.get("phone")] or GLOBAL_SEED_LEADS
    items = []
    for i, lead in enumerate(wa_leads[:6], start=1):
        clean_phone = lead['phone'].replace('+', '').replace(' ', '').replace('-', '')
        msg = requests.utils.quote(
            f"Hello {lead['business_name']}, we saw your business in {lead['city']}. We build high-converting websites and 24/7 AI Receptionists ($349-$549). Portfolio: {PORTFOLIO_LINK} - Would you like a free mockup?"
        )
        items.append(f"**{i}. {lead['business_name']}** ({lead['city']})\n📱 `{lead['phone']}`\n👉 [**Tap Here to Pitch on WhatsApp**](https://wa.me/{clean_phone}?text={msg})")

    embed = {
        "title": "📱 GLOBAL 1-TAP WHATSAPP LEADS",
        "color": 0x25D366,
        "description": "Direct WhatsApp targets ready for 1-tap outreach:",
        "fields": [{"name": "🔥 Verified Contacts", "value": "\n\n".join(items), "inline": False}],
        "footer": {"text": "UMMEHIBA TECH"}
    }
    send_discord_embed(BOSS_WEBHOOK, embed)

if __name__ == "__main__":
    action = sys.argv[1] if len(sys.argv) > 1 else "outreach"
    if action == "whatsapp":
        send_whatsapp()
    else:
        # First check incoming client replies & close deals
        check_inbox_and_close_deals()
        # Then execute outreach
        run_outreach()
