# -*- coding: utf-8 -*-
import os, json, requests
GEMINI_KEY = os.environ.get("GEMINI_KEY","")
# FIXED: Pehle apne room me bolega, room na mile to main channel par
WEB_DISCORD = os.environ.get("RESEARCH_DISCORD","") or os.environ.get("WEB_DISCORD_WEBHOOK","")
BOSS_ORDER = os.environ.get("BOSS_ORDER","")

def send(msg):
    if WEB_DISCORD.startswith("http"):
        try:
            requests.post(WEB_DISCORD, json={"embeds":[{"title":"🔍 RESEARCHER REPORT - Viral Topics","description":msg[:1800],"color":3447003}]}, timeout=10)
        except Exception as e:
            print(e)

def run():
    prompt = "Give 5 viral YouTube video topics for 'AI Automation Agency, Make Money with AI, Web Design Business' in 2026. For each: Title + Why viral + 1 line script hook. Also give competitor strategy to grow faster without copyright strike. Return in simple text."
    topics = "1. I Built AI Company with $0 (Full Proof)\n2. AI Receptionist vs Human - Live Test\n3. 3 Websites That Pay $500 Daily\n4. How Dubai Clinics Buy $549 Websites\n5. AI Agents Talk To Each Other (Live)"
    if GEMINI_KEY:
        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={GEMINI_KEY}"
            r = requests.post(url, json={"contents":[{"parts":[{"text":prompt}]}]}, timeout=20)
            topics = r.json()["candidates"][0]["content"]["parts"][0]["text"][:1500]
        except Exception as e:
            print(e)
    tasks = {}
    try:
        with open("tasks.json","r",encoding="utf-8") as f: tasks=json.load(f)
    except: pass
    tasks["researcher"] = topics[:300]
    tasks["video"] = "5 topics ready from Researcher. Next order: video_plan to make scripts."
    tasks["strategist"] = "Copy IDEAS not videos. Make original + faster + better thumbnail. No reupload = No strike."
    with open("tasks.json","w",encoding="utf-8") as f: json.dump(tasks,f,ensure_ascii=False,indent=2)
    hukum_txt = f"BOSS ORDER: {BOSS_ORDER}\n\n" if BOSS_ORDER else ""
    send(f"Sir, aaj ke 5 viral topics mil gaye!\n\n{hukum_txt}{topics}\n\n**Hukum karein to Video Agent ko bhej dun scripts banane ke liye? Dashboard par bhi save kar diya.**")

if __name__=="__main__":
    run()
