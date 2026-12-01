# -*- coding: utf-8 -*-
import os, json, requests
from datetime import datetime
WEB_DISCORD=os.environ.get("WEB_DISCORD_WEBHOOK","")
BOSS_DISCORD=os.environ.get("BOSS_DISCORD", WEB_DISCORD)

def send(url, embed):
    if not url.startswith("http"): return
    try: requests.post(url, json={"embeds":[embed]}, timeout=10)
    except: pass

def run():
    db=[]
    try:
        with open("leads_db.json","r",encoding="utf-8") as f: db=json.load(f)
    except: pass
    total=len(db)
    mailed=len([x for x in db if "EMAIL" in x.get("status","") or "FOLLOW" in x.get("status","")])
    new=len([x for x in db if x.get("status")=="NEW"])
    noemail=len([x for x in db if x.get("status")=="NO_EMAIL"])
    tasks={}
    try:
        with open("tasks.json","r",encoding="utf-8") as f: tasks=json.load(f)
    except: tasks={}
    # BOSS REPORT CARD
    embed={
      "title":"👑 BOSS DAILY REPORT - UMMEHIBA AI STAFF",
      "color":15844367,
      "description":f"**Date:** {str(datetime.now())[:16]}\n\n📧 **Email Agent:** Sir, aaj tak {mailed} clients ko mail kar diya. {new} naye mile hain, kal follow-up karunga.\n🔍 **Hunter:** Sir, total {total} businesses mile, {noemail} ka email nahi mila (WhatsApp se karo).\n🎬 **Video Team:** Sir, {tasks.get('video','koi order nahi mila, khali hun. Order dein: video_plan')}\n🧠 **Strategist:** Sir, {tasks.get('strategist','sab normal hai, limit safe hai.')}",
      "footer":{"text":"Dashboard: /dashboard.html | Next shift 2hr"}
    }
    send(BOSS_DISCORD, embed)
    print("Boss report sent")
if __name__=="__main__": run()
