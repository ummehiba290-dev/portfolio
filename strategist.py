# -*- coding: utf-8 -*-
import os, json, requests
BOSS_DISCORD=os.environ.get("BOSS_DISCORD","") or os.environ.get("WEB_DISCORD_WEBHOOK","")
BOSS_ORDER=os.environ.get("BOSS_ORDER","")
def send(embed):
    if BOSS_DISCORD.startswith("http"):
        try: requests.post(BOSS_DISCORD, json={"embeds":[embed]}, timeout=10)
        except: pass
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
    noemail=len([x for x in db if x.get("status")=="NO_EMAIL"])
    already="YES" in tasks.get("approved_fix","").upper()
    need_fix=total>0 and (noemail/total>0.7)
    # 1. BOSS NE YES BOLA
    if "YES" in BOSS_ORDER.upper() and not already:
        tasks["approved_fix"]="YES - Add real-estate + salons queries"
        msg="SHUKRIYA SIR! Approval mil gaya. Agle run se Hunter 9 niches par jayega (Dental + Real-Estate + Salons). Email rate badhega."
        tasks["strategist"]=msg
        with open("tasks.json","w",encoding="utf-8") as f: json.dump(tasks,f,ensure_ascii=False,indent=2)
        send({"title":"✅ APPROVED! FIX APPLIED SIR!","color":3066993,"description":msg})
        print("Approved")
        return
    # 2. PEHLE SE APPROVED HAI
    if already:
        msg="Fix applied! Hunter ab 9 niches hunt kar raha hai. Naye emails ayenge."
        tasks["strategist"]=msg
        with open("tasks.json","w",encoding="utf-8") as f: json.dump(tasks,f,ensure_ascii=False,indent=2)
        print("Already approved")
        return
    # 3. APPROVAL MAANGO
    if need_fix:
        plan="Hunter ko Real-Estate + Salons par lagao (inka email asani se milta hai). Approval do to next run se naya niche add kar dunga."
        tasks["strategist"]=f"{noemail}/{total} ka email nahi mila. {plan}"
        with open("tasks.json","w",encoding="utf-8") as f: json.dump(tasks,f,ensure_ascii=False,indent=2)
        send({"title":"🧠 STRATEGIST - APPROVAL CHAHIYE SIR!","color":16776960,"description":f"**Masla:** {noemail}/{total} ka email nahi mila.\n**Mera Plan:** {plan}\n\n**Approval ke liye:** Actions -> Run -> Dropdown: full_report + BOSS ORDER me likho `YES fix karo` -> Run"})
    else:
        tasks["strategist"]="sab normal hai, copy ideas not videos. No strike."
        with open("tasks.json","w",encoding="utf-8") as f: json.dump(tasks,f,ensure_ascii=False,indent=2)
if __name__=="__main__": run()
