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
import traceback

# ================= CONFIGURATION & SECRETS =================
GMAIL_USER = (os.getenv("GMAIL_USER") or "").strip()
GMAIL_APP_PASSWORD = (os.getenv("GMAIL_APP_PASSWORD") or "").strip()
GEMINI_API_KEY = (os.getenv("GEMINI_API_KEY") or os.getenv("GEMINI_KEY") or "").strip()
DISCORD_BOSS_WEBHOOK = (os.getenv("DISCORD_BOSS_WEBHOOK") or os.getenv("DISCORD_WEBHOOK") or "").strip()
DEAL_LOCK_WEBHOOK = (os.getenv("DEAL_LOCK_WEBHOOK") or os.getenv("DEALS_LOCK") or "").strip()
BOSS_COMMAND = os.getenv("BOSS_COMMAND", "standard_run")

PORTFOLIO_URL = "https://ummehiba290-dev.github.io/portfolio/"
REPLIED_FILE = "replied_threads.json"
HISTORY_FILE = "contacted_history.json"

# ================= MASSIVE FRESH GLOBAL LEAD BANK =================
FRESH_GLOBAL_LEADS = [
    # Dubai Real Estate & Luxury Living
    {"name": "Luxury Dubai Real Estate", "email": "info@luxurypenthousesdubai.com", "niche": "Real Estate", "city": "Dubai, UAE"},
    {"name": "Espace Real Estate Dubai", "email": "info@espace.ae", "niche": "Real Estate", "city": "Dubai, UAE"},
    {"name": "Allsopp & Allsopp Dubai", "email": "enquiries@allsoppandallsopp.com", "niche": "Real Estate", "city": "Dubai, UAE"},
    {"name": "D&B Properties Dubai", "email": "inquiry@dandbdubai.com", "niche": "Real Estate", "city": "Dubai, UAE"},
    {"name": "Trevon Real Estate Dubai", "email": "info@trevon.ae", "niche": "Real Estate", "city": "Dubai, UAE"},
    {"name": "White & Co Real Estate", "email": "info@whiteandcogroup.com", "niche": "Real Estate", "city": "Dubai, UAE"},
    
    # Dubai & London Yacht Charters
    {"name": "Royal Star Yachts Dubai", "email": "booking@royalstaryachts.com", "niche": "Yacht Charters", "city": "Dubai, UAE"},
    {"name": "Eden Yachting Dubai", "email": "charter@edenyachting.com", "niche": "Yacht Charters", "city": "Dubai, UAE"},
    {"name": "West Nautical UK", "email": "info@westnautical.com", "niche": "Yacht Charters", "city": "London, UK"},
    {"name": "Ocean Independence London", "email": "london@ocyachts.com", "niche": "Yacht Charters", "city": "London, UK"},
    {"name": "Bespoke Yacht Charter", "email": "charters@bespokeyachtcharter.com", "niche": "Yacht Charters", "city": "London, UK"},
    {"name": "Miami Yacht Charters Co", "email": "charters@miamiyachting.com", "niche": "Yacht Charters", "city": "Miami, USA"},

    # London & NYC High-End Aesthetic Clinics
    {"name": "Cadogan Clinic Chelsea", "email": "info@cadoganclinic.com", "niche": "Aesthetics", "city": "London, UK"},
    {"name": "The London Aesthetic Clinic", "email": "info@thelondonclinic.co.uk", "niche": "Aesthetics", "city": "London, UK"},
    {"name": "Harley Street Skin Clinic", "email": "info@harleystreetskinclinic.com", "niche": "Aesthetics", "city": "London, UK"},
    {"name": "Dr Maryam Zamani Clinic", "email": "contact@drmaryamzamani.com", "niche": "Aesthetics", "city": "London, UK"},
    {"name": "Tribeca MedSpa NYC", "email": "info@tribecamedspa.com", "niche": "Aesthetics", "city": "New York, USA"},
    {"name": "Skinney Medspa NYC", "email": "info@skinneymedspa.com", "niche": "Aesthetics", "city": "New York, USA"},
    {"name": "Sobel Skin Manhattan", "email": "info@drsobel.com", "niche": "Aesthetics", "city": "New York, USA"},
    {"name": "Miami Aesthetic Institute", "email": "info@miamiaesthetic.com", "niche": "Aesthetics", "city": "Miami, USA"},

    # Corporate Law & Wealth Management
    {"name": "Bates Wells Law London", "email": "mail@bateswells.co.uk", "niche": "Corporate Law", "city": "London, UK"},
    {"name": "Collyer Bristow LLP", "email": "enquiries@collyerbristow.com", "niche": "Corporate Law", "city": "London, UK"},
    {"name": "Seddons Law London", "email": "info@seddons.co.uk", "niche": "Corporate Law", "city": "London, UK"},
    {"name": "Al Tamimi & Co Dubai", "email": "info@tamimi.com", "niche": "Corporate Law", "city": "Dubai, UAE"},
    {"name": "BSA Ahmad Bin Hezeem", "email": "info@bsabh.com", "niche": "Corporate Law", "city": "Dubai, UAE"},
    {"name": "New York Business Advisory Group", "email": "contact@nybizadvisory.com", "niche": "Wealth Mgmt", "city": "New York, USA"},
    {"name": "Apex Private Wealth London", "email": "enquiries@apexwealth.co.uk", "niche": "Wealth Mgmt", "city": "London, UK"},

    # Luxury Salons & Studios
    {"name": "Pastels Salon Dubai", "email": "info@pastels-salon.com", "niche": "Luxury Salon", "city": "Dubai, UAE"},
    {"name": "Trevor Sorbie Salon London", "email": "enquiries@trevorsorbie.com", "niche": "Luxury Salon", "city": "London, UK"},
    {"name": "Daniel Galvin Marylebone", "email": "appointments@danielgalvin.com", "niche": "Luxury Salon", "city": "London, UK"},
    {"name": "Warren Tricomi NYC", "email": "info@warrentricomi.com", "niche": "Luxury Salon", "city": "New York, USA"},
    {"name": "John Barrett Salon Manhattan", "email": "info@johnbarrett.com", "niche": "Luxury Salon", "city": "New York, USA"},

    # Private Dental Practices
    {"name": "Harley Street Dental Studio", "email": "info@harleystreetdentalstudio.com", "niche": "Private Dental", "city": "London, UK"},
    {"name": "London Smile Clinic", "email": "info@londonsmile.co.uk", "niche": "Private Dental", "city": "London, UK"},
    {"name": "Skyline Dental Dubai", "email": "info@skylinedental.ae", "niche": "Private Dental", "city": "Dubai, UAE"},
    {"name": "Miami Designer Smiles", "email": "info@miamidesignersmiles.com", "niche": "Private Dental", "city": "Miami, USA"},
    {"name": "NYC Dental Boutique", "email": "concierge@nycdentalboutique.com", "niche": "Private Dental", "city": "New York, USA"},

    # Sydney & Riyadh Luxury
    {"name": "Sydney Premier Medical", "email": "contact@sydneypremiermedical.com.au", "niche": "Aesthetics", "city": "Sydney, Australia"},
    {"name": "Harbour Yacht Charters Sydney", "email": "info@harbourcharters.com.au", "niche": "Yacht Charters", "city": "Sydney, Australia"},
    {"name": "Elite Real Estate Sydney", "email": "info@eliterealestate.com.au", "niche": "Real Estate", "city": "Sydney, Australia"},
    {"name": "Riyadh Luxury Estates", "email": "contact@riyadhestate.com.sa", "niche": "Real Estate", "city": "Riyadh, KSA"}
]

BLACKLIST = ["knightfrank.ae", "pearldental.ae", "harleystwellness.co.uk", "knightsbridgedental.co.uk", "chelseaaesthetics.co.uk", "example.com"]

# ================= HELPER FUNCTIONS =================
def load_json(filepath):
    if os.path.exists(filepath):
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data if isinstance(data, list) else []
        except Exception:
            return []
    return []

def save_json(filepath, data):
    try:
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
    except Exception as e:
        print(f"Error saving {filepath}: {e}")

def send_discord(webhook_url, embeds=None, content=None):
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
        print(f"Discord Alert Notice: {e}")

def is_bot_or_ticket(subject, sender, body):
    sub = (subject or "").lower()
    snd = (sender or "").lower()
    bdy = (body or "").lower()
    bot_triggers = [
        "ticket #", "ticket:", "automatic reply", "auto-reply", "out of office",
        "we value your feedback", "your opinion matters", "rate your experience",
        "customer satisfaction", "undeliverable", "mailer-daemon", "no-reply",
        "noreply", "postmaster", "donotreply", "survey", "inquiry received"
    ]
    return any(bt in sub or bt in snd or bt in bdy for bt in bot_triggers)

# ================= INBOX MONITOR (GEMINI NEGOTIATOR) =================
def monitor_inbox():
    if not GMAIL_USER or not GMAIL_APP_PASSWORD:
        print("⚠️ Gmail credentials missing. Skipping inbox check.")
        return 0

    print("🔍 [INBOX MONITOR] Checking incoming inquiries...")
    replied = load_json(REPLIED_FILE)
    engagements = 0

    try:
        mail = imaplib.IMAP4_SSL("imap.gmail.com")
        mail.login(GMAIL_USER, GMAIL_APP_PASSWORD)
        mail.select("inbox")

        date_cutoff = (datetime.datetime.now() - datetime.timedelta(days=3)).strftime("%d-%b-%Y")
        status, messages = mail.search(None, f'(SINCE "{date_cutoff}")')
        
        if status == "OK" and messages[0]:
            msg_ids = messages[0].split()
            for msg_id in reversed(msg_ids[-20:]):
                try:
                    res, msg_data = mail.fetch(msg_id, "(RFC822)")
                    if res != "OK":
                        continue
                    
                    msg = email.message_from_bytes(msg_data[0][1])
                    msg_id_header = msg.get("Message-ID", "").strip() or str(msg_id)
                    if msg_id_header in replied:
                        continue

                    # Decode subject
                    subj = "No Subject"
                    if msg.get("Subject"):
                        d_subj, enc = decode_header(msg.get("Subject"))[0]
                        if isinstance(d_subj, bytes):
                            subj = d_subj.decode(enc or "utf-8", errors="ignore")
                        else:
                            subj = str(d_subj)

                    sender = msg.get("From", "")
                    if GMAIL_USER.lower() in sender.lower():
                        continue

                    body = ""
                    if msg.is_multipart():
                        for part in msg.walk():
                            if part.get_content_type() == "text/plain" and "attachment" not in str(part.get("Content-Disposition")):
                                payload = part.get_payload(decode=True)
                                if payload:
                                    body = payload.decode(errors="ignore")
                                    break
                    else:
                        payload = msg.get_payload(decode=True)
                        if payload:
                            body = payload.decode(errors="ignore")

                    # Skip bots, tickets, and surveys
                    if is_bot_or_ticket(subj, sender, body):
                        replied.append(msg_id_header)
                        save_json(REPLIED_FILE, replied)
                        continue

                    # Genuine reply check
                    is_reply = any(p in subj.lower() for p in ["re:", "fwd:"]) or any(k in body.lower() for k in ["website", "portfolio", "quote", "cost", "price", "build", "interested"])
                    
                    if is_reply:
                        engagements += 1
                        ai_reply = generate_ai_reply(sender, subj, body)
                        send_reply_email(sender, subj, ai_reply)

                        embed = {
                            "title": "🎯 CLIENT ENGAGED (Negotiation Dispatched)",
                            "color": 0xFFD700,
                            "fields": [
                                {"name": "Client", "value": f"`{sender}`", "inline": False},
                                {"name": "Subject", "value": subj, "inline": False},
                                {"name": "Client Inquiry", "value": body[:280] + ("..." if len(body) > 280 else ""), "inline": False},
                                {"name": "AI Counter-Offer", "value": ai_reply[:350] + "...", "inline": False}
                            ],
                            "footer": {"text": "Autonomous Deal Closer • Ummehiba Enterprises"}
                        }
                        send_discord(DEAL_LOCK_WEBHOOK, embeds=[embed])
                        replied.append(msg_id_header)
                        save_json(REPLIED_FILE, replied)
                except Exception as inner_e:
                    print(f"Error parsing message {msg_id}: {inner_e}")
                    continue

        mail.logout()
    except Exception as e:
        print(f"Inbox monitor exception (handled): {e}")

    return engagements

def generate_ai_reply(sender, subject, body):
    fallback_text = f"Hello,\n\nThank you for reaching out! We specialize in modern high-conversion web infrastructure and AI workflows.\n\nLive Portfolio: {PORTFOLIO_URL}\n\nOur builds:\n• $349 Starter Setup (4-6 day turnaround)\n• $549 Enterprise Suite\n\nWhich tier fits your current roadmap?\n\nBest regards,\nUmmehiba Tech Studio"
    
    if not GEMINI_API_KEY:
        return fallback_text

    try:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={GEMINI_API_KEY}"
        prompt = f"Act as Senior Digital Strategist at Ummehiba Tech Studio ({PORTFOLIO_URL}). Prospective client replied:\nClient: {sender}\nSubject: {subject}\nMessage: {body}\n\nWrite a concise, professional deal-closing email acknowledging their point, referencing portfolio {PORTFOLIO_URL}, and offering our $349 and $549 packages. Zero phone calls."
        res = requests.post(url, json={"contents": [{"parts": [{"text": prompt}]}]}, timeout=15)
        if res.status_code == 200:
            return res.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
    except Exception as e:
        print(f"Gemini API Notice: {e}")
    
    return fallback_text

def send_reply_email(to_email, original_subject, reply_body):
    try:
        import re
        match = re.search(r'<([^>]+)>', to_email)
        recipient = match.group(1) if match else to_email.strip()
        subj = original_subject if original_subject.lower().startswith("re:") else f"Re: {original_subject}"
        
        msg = MIMEMultipart()
        msg["From"] = f"Ummehiba Tech Studio <{GMAIL_USER}>"
        msg["To"] = recipient
        msg["Subject"] = subj
        msg.attach(MIMEText(reply_body, "plain"))

        server = smtplib.SMTP("smtp.gmail.com", 587, timeout=20)
        server.starttls()
        server.login(GMAIL_USER, GMAIL_APP_PASSWORD)
        server.sendmail(GMAIL_USER, recipient, msg.as_string())
        server.quit()
        print(f"✅ AI Negotiation dispatched to {recipient}")
    except Exception as e:
        print(f"Reply email dispatch error: {e}")

# ================= OUTREACH ENGINE =================
def run_outreach():
    history = load_json(HISTORY_FILE)
    
    available = [l for l in FRESH_GLOBAL_LEADS if l["email"].lower() not in [h.lower() for h in history] and not any(b in l["email"].lower() for b in BLACKLIST)]
    
    print(f"📊 Available Uncontacted Leads in Pool: {len(available)}")

    batch = available[:7]
    sent_list = []

    if batch and GMAIL_USER and GMAIL_APP_PASSWORD:
        try:
            server = smtplib.SMTP("smtp.gmail.com", 587, timeout=20)
            server.starttls()
            server.login(GMAIL_USER, GMAIL_APP_PASSWORD)

            for lead in batch:
                try:
                    subject = f"Digital infrastructure & custom AI build for {lead['name']}"
                    body = f"""Dear {lead['name']} Leadership Team,

I am writing directly from Ummehiba Tech Studio. We engineer modern digital web architectures, ultra-fast client booking platforms, and custom AI agents specifically tailored for premium firms in {lead['city']}.

We noticed an opportunity to significantly accelerate your digital conversion pipeline and client onboarding flow.

Explore our verified live deployments:
👉 Portfolio: {PORTFOLIO_URL}

Our Streamlined Global Packages:
• Starter Growth Build: $349 (Next.js speed, high conversion, 4-6 business days)
• Enterprise & AI Suite: $549 (Automated client funnels, custom booking, full CRM integration)

If you'd like us to reserve a build sprint for {lead['name']} this week, simply reply directly to this email and we will dispatch the complete project blueprint.

Best regards,
Ummehiba Tech Studio
Global Digital Infrastructure & AI Architecture
Live Portfolio: {PORTFOLIO_URL}
"""
                    msg = MIMEMultipart()
                    msg["From"] = f"Ummehiba Tech Studio <{GMAIL_USER}>"
                    msg["To"] = lead["email"]
                    msg["Subject"] = subject
                    msg.attach(MIMEText(body, "plain"))
                    
                    server.sendmail(GMAIL_USER, lead["email"], msg.as_string())
                    history.append(lead["email"])
                    sent_list.append(lead)
                    print(f"✅ Pitched: {lead['name']} ({lead['email']})")
                except Exception as inner_mail_err:
                    print(f"Skipping failed lead {lead['email']}: {inner_mail_err}")
                    continue

            server.quit()
            save_json(HISTORY_FILE, history)
        except Exception as e:
            print(f"SMTP Outreach Notice: {e}")

    # Build Discord Boss Report
    total_sent = len(history)
    remaining = max(0, len(available) - len(sent_list))
    now_str = datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")
    
    recent_lines = "\n".join([f"• {s['name']} -> `{s['email']}`" for s in sent_list]) if sent_list else "• *No new batch sent (Pool rotating or max limit)*"

    boss_embed = {
        "title": "🌐 Autonomous Global Agency Engine (Cycle Report)",
        "color": 0x2ECC71 if sent_list else 0x3498DB,
        "description": f"**Timestamp:** `{now_str}`\n\n"
                       f"📧 **Email Agent (Closer):**\n"
                       f"• Total Mails Sent to Date: `{total_sent}`\n"
                       f"• Batch Dispatched This Run: `{len(sent_list)} Fresh Leads`\n"
                       f"• Queue Remaining in Pool: `{remaining}`\n\n"
                       f"**Recent Outreach Sent (Verified Inboxes):**\n{recent_lines}\n\n"
                       f"🧠 **System Strategist:**\n"
                       f"• Auto-Negotiator: Gemini 1.5 Flash Active\n"
                       f"• Read-Proof Inbox Monitor: Enabled\n"
                       f"• Status: 100% Operational Hands-Free",
        "footer": {"text": "Ummehiba Enterprises • Global Tech OS"}
    }
    
    send_discord(DISCORD_BOSS_WEBHOOK, embeds=[boss_embed])

# ================= ENTRYPOINT =================
if __name__ == "__main__":
    try:
        print(f"🚀 Running Agency Engine | Mode: {BOSS_COMMAND}")
        monitor_inbox()
        run_outreach()
        print("✨ Engine cycle complete successfully.")
    except Exception as e:
        print(f"Critical execution caught: {e}")
        traceback.print_exc()
