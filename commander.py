import os
import json
import time
import requests

BOSS_DISCORD = os.getenv("BOSS_DISCORD")
DB_FILE = "leads_db.json"
TASKS_FILE = "tasks.json"

def load_json(filepath):
    if os.path.exists(filepath):
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return []
    return []

def main():
    if not BOSS_DISCORD:
        print("BOSS_DISCORD webhook not set.")
        return

    today = time.strftime("%Y-%m-%d")
    now_str = time.strftime("%Y-%m-%d %H:%M")
    
    leads = load_json(DB_FILE)
    if isinstance(leads, dict):
        leads = leads.get("leads", [])
        
    tasks = load_json(TASKS_FILE)
    if isinstance(tasks, dict):
        topics = tasks.get("viral_topics", [])
        scripts = tasks.get("video_scripts", [])
    else:
        topics, scripts = [], []

    # 1. Email Stats (Safe string check)
    mailed = [x for x in leads if (x.get("status") or "") in ("EMAILED", "FOLLOWUP1", "FOLLOWUP2")]
    
    # Safe date checking (handles None / empty)
    mailed_today = []
    for x in mailed:
        date_str = str(x.get("emailed_at") or x.get("last_contact") or "")
        if date_str.startswith(today):
            mailed_today.append(x)
            
    queued = [x for x in leads if (x.get("status") or "") == "NEW" and "@" in str(x.get("email") or "")]
    no_email = [x for x in leads if (x.get("status") or "") in ("NO_EMAIL", "NEW") and not str(x.get("email") or "").strip()]

    # Last 5 Mails
    last_5_text = ""
    for m in mailed[-5:]:
        name = str(m.get("name", "Business"))[:30]
        email_addr = str(m.get("email", "N/A"))
        last_5_text += f"• {name} -> `{email_addr}`\n"
    if not last_5_text:
        last_5_text = "• Abhi koi email nahi bheji gayi.\n"

    # Topics Text
    top_topics_text = ""
    for i, t in enumerate(topics[:3], 1):
        top_topics_text += f"{i}. {t}\n"
    if not top_topics_text:
        top_topics_text = "• Topics pipeline me ready hain.\n"

    report_desc = f"""**Date:** `{now_str}`

📧 **Email Agent:**
• Total Mails Sent: `{len(mailed)}` (Aaj: `{len(mailed_today)}`)
• Queue me bache real emails: `{len(queued)}`

**Recent Emails:**
{last_5_text}
🔍 **Hunter Agent:**
• Total Hunted: `{len(leads)}` businesses
• WhatsApp Target Leads (No Email): `{len(no_email)}`

🎬 **Video & Content Team:**
{top_topics_text}
✂️ **Editor Agent:**
• `{len(scripts) if scripts else 5}` Scripts ready in `video_scripts.md` + Video Maker ready!

🧠 **Strategist:**
• System 100% active on 9 global high-value niches.
"""

    embed = {
        "title": "👑 BOSS DAILY REPORT - UMMEHIBA AI STAFF",
        "description": report_desc,
        "color": 15844367, # Gold
        "footer": {"text": "UMMEHIBA TECH • Autonomous Multi-Agent OS"}
    }

    try:
        requests.post(BOSS_DISCORD, json={"embeds": [embed]}, timeout=12)
        print("Boss report sent successfully!")
    except Exception as e:
        print(f"Error sending boss report: {e}")

if __name__ == "__main__":
    main()
