# -*- coding: utf-8 -*-
import os, json, requests
from datetime import datetime
BOSS_DISCORD=os.environ.get("BOSS_DISCORD","")
BOSS_ORDER=os.environ.get("BOSS_ORDER","")
def send(embed):
    if BOSS_DISCORD.startswith("http"):
        requests.post(BOSS_DISCORD, json={"embeds":[embed]}, timeout=10)
def run():
    db=[]
    try:
        with open("leads_db.json","r",encoding="utf-8") as f: db=json.load(f)
    except: pass
    tasks={}
    try:
        with open("tasks.json","r",encoding="utf-8") as f: tasks=json.load(f)
    except: pass
    total=len(db)
    mailed=len([x for x in db if x.get("status") in ("EMAILED","FOLLOWUP1","FOLLOWUP2")])
    noemail=len([x for x in db if x.get("status")=="NO_EMAIL"])
    advice=""
    need_fix=False
    fix_plan=""
    if total>0 and noemail/total>0.7:
        need_fix=True
        fix_plan="Hunter ko Real-Estate + Salons par lagao (inka email asani se milta hai). Approval do to next run se naya niche add kar dunga."
        advice=f"40+ ka email nahi mil raha. Dental email chupate hain. {fix_plan}"
    elif mailed==0:
        advice="Mail 0 hain. Kal email_only order do."
    else:
        advice="Copy IDEAS not videos. Original voice + fast cuts = No strike + viral chance high."
    # APPROVAL LOGIC
    if "YES" in BOSS_ORDER.upper() and need_fix:
        tasks["approved_fix"]="YES - Add real-estate + salons queries"
        advice="SHUKRIYA SIR! Approval mil gaya. Agle run se Hunter naye niches bhi dhoondega."
    tasks["strategist"]=advice[:300]
    with open("tasks.json","w",encoding="utf-8") as f: json.dump(tasks,f,ensure_ascii=False,indent=2)
    if need_fix:
        send({"title":"🧠 STRATEGIST - APPROVAL CHAHIYE SIR!","color":16776960,"description":f"**Masla:** {noemail}/{total} ka email nahi mila.\n**Mera Plan:** {fix_plan}\n\n**Approval ke liye:** Actions -> Run -> BOSS ORDER me likho `YES fix karo` -> Run"})
    print("Strategist done")
if __name__=="__main__": run()
