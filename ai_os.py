# -*- coding: utf-8 -*-
import os, json, re, smtplib, imaplib, email, time, requests
from email.mime.text import MIMEText
from datetime import datetime

GMAIL_USER = os.environ.get("GMAIL_USER", "")
GMAIL_PASS = os.environ.get("GMAIL_APP_PASSWORD", "")
GEMINI_KEY = os.environ.get("GEMINI_KEY", "")
WEB_DISCORD = os.environ.get("WEB_DISCORD_WEBHOOK", "")
PORTFOLIO_LINK = os.environ.get("PORTFOLIO_LINK", "")
DB_FILE = "leads_db.json"

PRICING = "Business Website: $349 | Website + 24/7 AI Receptionist (Best Seller): $549 | E-Commerce / Custom App: $897"

def load_db():
    if os.path.exists(DB_FILE):
        try:
            with open(DB_FILE, "r", encoding="utf-8") as f: return json.load(f)
        except: return []
    return []

def save_db(data):
    with open(DB_FILE, "w", encoding="utf-8") as f: json.dump(data, f, ensure_ascii=False, indent=2)

def send_discord(embed, ping=False):
    if not WEB_DISCORD.startswith("http"): return
    payload = {"embeds": [embed]}
    if ping: payload["content"] = "@everyone 🚨 **DEAL CLOSED! CLIENT IS READY TO PAY — SEND YOUR ACCOUNT!**"
    try: requests.post(WEB_DISCORD, json=payload, timeout=10)
    except Exception as e: print(e)

def find_email_online(name, city):
    try:
        q = f'"{name}" {city} email'
        r = requests.get(f"https://www.bing.com/search?q={requests.utils.quote(q)}", headers={"User-Agent": "Mozilla/5.0"}, timeout=10)
        found = re.findall(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}', r.text)
        for e in found:
            el = e.lower()
            if not any(bad in el for bad in ["example", "sentry", "bing", "microsoft", "wix", "google", ".png", ".jpg"]):
                return e
    except: pass
    return None

def send_email(to_addr, subj, body):
    msg = MIMEText(body)
    msg["From"] = f"UMMEHIBA TECH <{GMAIL_USER}>"
    msg["To"] = to_addr
    msg["Subject"] = subj
    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as s:
        s.login(GMAIL_USER, GMAIL_PASS)
        s.send_message(msg)

def ai_sales_brain(client_msg):
    fallback = ("QUESTION", "Client ne sawal pucha hai.", f"Thank you for reaching out!\n\nYou can test our Live Interactive AI Receptionist and view our packages right here: {PORTFOLIO_LINK}\n\nOur packages:\n• Modern Business Website: $349\n• Website + 24/7 AI Booking Agent: $549 (Most Popular)\n• Custom E-Commerce/Software: $897\n\nWhich package would you like us to set up for your business? Reply to let me know!")
    if not GEMINI_KEY: return fallback

    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={GEMINI_KEY}"
    prompt = f"""You are the Autonomous AI Sales Executive for UMMEHIBA TECH.
Live Demo & Portfolio: {PORTFOLIO_LINK}
Official Pricing: {PRICING}
Delivery Time: 4 Days.
Client Email: {client_msg[:1200]}

STRICT RULES:
1. We work 100% asynchronously via email for rapid 4-day turnaround (NO phone/video calls). Direct them to test the live working AI demo on our site: {PORTFOLIO_LINK}
2. Answer questions professionally, pitch the $549 Website + AI Agent combo, and ask which package they want to lock in.
3. If client says they are READY TO BUY / PAY / WANT INVOICE / BANK DETAILS, classify intent as READY_TO_PAY. Otherwise QUESTION or NOT_INTERESTED.

Return strictly JSON:
{{"intent": "READY_TO_PAY" or "QUESTION" or "NOT_INTERESTED", "urdu_summary": "1 line Roman Urdu explanation", "auto_reply": "Polite email reply"}}"""
    try:
        res = requests.post(url, json={"contents": [{"parts": [{"text": prompt}]}]}, timeout=15)
        raw = res.json()["candidates"][0]["content"]["parts"][0]["text"].replace("```json", "").replace("```", "").strip()
        data = json.loads(raw)
        return data.get("intent", "QUESTION"), data.get("urdu_summary", ""), data.get("auto_reply", fallback[2])
    except:
        return fallback

def run_os():
    if not GMAIL_USER or not GMAIL_PASS:
        print("Gmail credentials missing in Secrets.")
        return

    db = load_db()
    sent_count = 0
    for lead in db:
        if sent_count >= 8: break
        if lead.get("status") == "NEW":
            if not lead.get("email"):
                lead["email"] = find_email_online(lead["name"], lead["city"])
                if not lead["email"]:
                    lead["status"] = "NO_EMAIL"
                    continue
            subj = f"Quick question for {lead['name']} (24/7 AI Booking + Website)"
            body = (
                f"Hello {lead['name']} Team,\n\n"
                f"I noticed your business in {lead['city']} on Google Maps does not have an automated website with 24/7 online booking attached.\n\n"
                f"At UMMEHIBA TECH, we build sleek websites integrated with a 24/7 AI Receptionist that answers customer questions and books appointments automatically.\n\n"
                f"👉 Test our live interactive AI demo & see pricing here: {PORTFOLIO_LINK}\n\n"
                f"Would you like us to set this up for {lead['name']} this week?\n\n"
                f"Best regards,\nUMMEHIBA TECH\n(Reply STOP to opt out)"
            )
            try:
                send_email(lead["email"], subj, body)
                lead["status"] = "EMAILED"
                lead["emailed_at"] = str(datetime.now())
                sent_count += 1
                time.sleep(4)
            except Exception as e:
                print(f"Send error: {e}")

    try:
        mail = imaplib.IMAP4_SSL("imap.gmail.com")
        mail.login(GMAIL_USER, GMAIL_PASS)
        mail.select("INBOX")
        _, data = mail.search(None, '(UNSEEN)')

        # List of automated bot senders to completely ignore
        ignored_senders = [
            "noreply", "no-reply", "notification", "notifications",
            "mailer-daemon", "postmaster", "google.com", "github.com",
            "vercel.com", "alert", "security", "support@", GMAIL_USER.lower()
        ]

        for num in data[0].split()[:10]:
            _, msg_data = mail.fetch(num, '(RFC822)')
            msg = email.message_from_bytes(msg_data[0][1])
            sender = email.utils.parseaddr(msg.get("From", ""))[1]
            subj = msg.get("Subject", "Re: Your Project")

            # Ignore system, bot, and verification emails
            if any(b in sender.lower() for b in ignored_senders):
                mail.store(num, '+FLAGS', '\\Seen')
                continue

            body = ""
            if msg.is_multipart():
                for part in msg.walk():
                    if part.get_content_type() == "text/plain":
                        body = part.get_payload(decode=True).decode(errors="ignore")
                        break
            else:
                body = msg.get_payload(decode=True).decode(errors="ignore")

            if any(w in body.lower() for w in ["stop", "unsubscribe", "remove me"]):
                mail.store(num, '+FLAGS', '\\Seen')
                continue

            intent, urdu, reply_text = ai_sales_brain(body)
            if intent == "NOT_INTERESTED":
                mail.store(num, '+FLAGS', '\\Seen')
                continue

            if intent == "READY_TO_PAY" or any(k in body.lower() for k in ["ready to pay", "send invoice", "bank details", "how do i pay"]):
                hold_msg = "Fantastic! We are locking in your project slot. Our billing director is sending your official payment details right now so we can begin immediately."
                send_email(sender, f"Re: {subj}", hold_msg)
                embed = {
                    "title": "💰 DEAL CLOSED! CLIENT MAN GAYA — SEND ACCOUNT!",
                    "color": 15158332,
                    "fields": [
                        {"name": "👤 Client Email", "value": sender, "inline": False},
                        {"name": "🇵🇰 Client Ne Kya Kaha?", "value": urdu or body[:250], "inline": False},
                        {"name": "⚡ Aapka Kaam", "value": f"Apne Gmail se `{sender}` ko apna Wise/Bank Account bhej dein!", "inline": False}
                    ]
                }
                send_discord(embed, ping=True)
            else:
                send_email(sender, f"Re: {subj}", reply_text)
                embed = {
                    "title": "🤖 AI AGENT AUTO-REPLIED TO CLIENT!",
                    "color": 3066993,
                    "fields": [
                        {"name": "👤 Client", "value": sender, "inline": False},
                        {"name": "🇵🇰 Client Ka Sawal", "value": urdu or body[:200], "inline": False},
                        {"name": "✅ Agent Ne Khud Jawab Bhej Diya", "value": f"```{reply_text[:500]}```", "inline": False}
                    ]
                }
                send_discord(embed, ping=False)

            mail.store(num, '+FLAGS', '\\Seen')
        mail.logout()
    except Exception as e:
        print(f"Inbox error: {e}")

    save_db(db)

if __name__ == "__main__":
    run_os()
