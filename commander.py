# -*- coding: utf-8 -*-
import os, json, requests
from datetime import datetime
WEB_DISCORD=os.environ.get("WEB_DISCORD_WEBHOOK","")
BOSS_DISCORD=os.environ.get("BOSS_DISCORD", WEB_DISCORD)
BOSS_ORDER=os.environ.get("BOSS_ORDER","")
def send(url, embed):
    if not url.startswith("http"): return
    try: requests.post(url, json={"embeds":[embed]}, timeout=10)
    except: pass
def clean(s):
    s=(s or "").strip()
    for _ in range(2):
        low=s.lower()
        if low.startswith("sir,"): s=s[4:].strip()
        elif low.startswith("sir "): s=s[3:].strip()
    return s
def run():
    db=[]
    try:
        with open("leads_db.json","r",encoding="utf-8") as f: db=json.load(f)
    except: pass
    mailed=[x for x in db if x.get("status") in ("EMAILED","FOLLOWUP1","FOLLOWUP2")]
    new=[x for x in db if x.get("status")=="NEW"]
    noemail=[x for x in db if x.get("status")=="NO_EMAIL"]
    today=str(datetime.now().date())
    mailed_today=[x for x in mailed if x.get("emailed_at","").startswith(today)]
    last5=mailed[-5:] if mailed else []
    mail_list="\n".join([f"• {m.get('name','?')[:30]} -> {m.get('email','?')}" for m in last5]) if last5 else "Abhi tak 0 mail gaye"
    tasks={}
    try:
        with open("tasks.json","r",encoding="utf-8") as f: tasks=json.load(f)
    except: pass
    hukum=f"\n📢 **Apka Hukum Mila:** `{BOSS_ORDER}` -> Aage team ko bhej diya\n" if BOSS_ORDER else ""
    video_txt=clean(tasks.get('video','khali hun. Order dein: 5 topics video ko bhejo'))[:250]
    editor_txt=clean(tasks.get('editor','script ka intezar hai'))[:200]
    strat_txt=clean(tasks.get('strategist','copy ideas, not video. No strike.'))[:250]
    embed={
      "title":"👑 BOSS DAILY REPORT - UMMEHIBA AI STAFF",
      "color":15844367,
      "description":f"**Date:** {str(datetime.now())[:16]}{hukum}\n\n📧 **Email Agent:** Sir, TOTAL {len(mailed)} ko mail kiya (Aaj: {len(mailed_today)}). {len(new)} naye queue me hain.\n**Last Mails:**\n{mail_list}\n\n🔍 **Hunter:** Sir, total {len(db)} mile, {len(noemail)} ka email nahi mila. Inko WhatsApp se karo.\n🎬 **Video Team:** Sir, {video_txt}\n✂️ **Editor:** Sir, {editor_txt}\n🧠 **Strategist:** Sir, {strat_txt}",
      "footer":{"text":"Full list: GitHub leads_db.json + Dashboard"}
    }
    send(BOSS_DISCORD, embed)
if __name__=="__main__": run()
