# -*- coding: utf-8 -*-
import os, json, re, requests, urllib.parse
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
    whats=[x for x in db if not x.get("email") and x.get("status") in ("NO_EMAIL","NEW")]
    if not whats:
        send({"title":"📲 WHATSAPP LIST","description":"No phone-only leads are currently present in the legacy lead database. This does not mean all businesses were emailed.","color":3066993})
        return
    # Phone wale pehle
    whats_sorted=sorted(whats, key=lambda x: 0 if x.get("phone") else 1)
    top=whats_sorted[:10]
    lines=""
    for i,lead in enumerate(top,1):
        name=(lead.get("name") or "?")[:35]
        phone_raw=lead.get("phone") or ""
        city=lead.get("city") or ""
        digits=re.sub(r'\D','',phone_raw)
        wa_link=None
        if len(digits)>=9:
            if "Dubai" in city and digits.startswith("0"):
                digits="971"+digits[1:]
            elif "Dubai" in city and len(digits)==9:
                digits="971"+digits
            wa_link=f"https://wa.me/{digits}"
        maps_q=urllib.parse.quote(f"{lead.get('name','')} {city}")
        maps_link=f"https://www.google.com/maps/search/{maps_q}"
        lines+=f"**{i}. {name}**\nPhone: `{phone_raw or 'Maps se nikalo'}`\n"
        if wa_link:
            lines+=f"[📲 WhatsApp Chat]({wa_link}) | [📍 Maps]({maps_link})\n\n"
        else:
            lines+=f"[📍 Maps Khol Kar Number Nikalo]({maps_link})\n\n"
    pitch="Hello [Clinic Name] team! I saw your Google profile, great reviews but no website for online booking. We build Website + 24/7 AI Receptionist that auto-books patients. Can I send free 30-sec demo? - UMMEHIBA TECH"
    embed={
      "title":f"📲 WHATSAPP LIST SIR! ({len(whats)} total, Top 10 ye hain)",
      "color":3066993,
      "description":lines[:1800],
      "fields":[
        {"name":"📋 Copy-Paste Pitch (Naam change karke bhejo)","value":f"```{pitch}```","inline":False},
        {"name":"⚠️ Ban-Safe Rule","value":"Roz 10-12 se zyada MAT bhejo. Time: Dubai 11am-1pm, 5pm-8pm best hai.","inline":False}
      ]
    }
    send(embed)
    # Save full list file + dashboard update
    try:
        with open("whatsapp_list.md","w",encoding="utf-8") as f:
            f.write(f"# WHATSAPP LEADS ({len(whats)})\n\n")
            for l in whats:
                f.write(f"- {l.get('name')} | {l.get('city')} | {l.get('phone') or 'No phone'} | {l.get('status')}\n")
        tasks={}
        try:
            with open("tasks.json","r",encoding="utf-8") as f: tasks=json.load(f)
        except: pass
        tasks["whatsapp"]=f"{len(whats)} WhatsApp leads ready, Top 10 Discord par bhej diye."
        with open("tasks.json","w",encoding="utf-8") as f: json.dump(tasks,f,ensure_ascii=False,indent=2)
    except: pass
if __name__=="__main__": run()
