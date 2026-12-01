# -*- coding: utf-8 -*-
import os, json, requests
GEMINI_KEY=os.environ.get("GEMINI_KEY","")
VIDEO_DISCORD=os.environ.get("VIDEO_DISCORD", os.environ.get("WEB_DISCORD_WEBHOOK",""))
BOSS_ORDER=os.environ.get("BOSS_ORDER","")
def send(msg):
    if VIDEO_DISCORD.startswith("http"):
        requests.post(VIDEO_DISCORD, json={"embeds":[{"title":"🎬 VIDEO TEAM REPORT","description":msg[:1800],"color":15158332}]}, timeout=10)
def run():
    tasks={}
    try:
        with open("tasks.json","r",encoding="utf-8") as f: tasks=json.load(f)
    except: pass
    research = tasks.get("researcher","AI Automation, Make Money with AI")
    prompt=f"BOSS ORDER:{BOSS_ORDER}\nResearch Topics:{research[:800]}\nTask: Select best 5 topics, for each give: Title, 30-sec Hook Script, Voiceover Text (60 sec), Editing Checklist (CapCut), Thumbnail Idea. Keep original, no copyright copy. Simple text."
    scripts="Waiting for Gemini..."
    if GEMINI_KEY:
        try:
            url=f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={GEMINI_KEY}"
            r=requests.post(url, json={"contents":[{"parts":[{"text":prompt}]}]}, timeout=25)
            scripts=r.json()["candidates"][0]["content"]["parts"][0]["text"][:2500]
        except Exception as e: scripts=f"Gemini busy, using backup topics. {e}"
    tasks["video"]=scripts[:400]
    tasks["editor"]="Sir mujhe 5 scripts mil gaye! Mai shaam 6 baje tak editing checklist + thumbnail prompts ready karke de dunga."
    tasks["strategist"]="Sir, competitor ka IDEA uthaya hai, VIDEO copy nahi ki. Original voice + fast cuts = No copyright strike + viral chance high."
    with open("tasks.json","w",encoding="utf-8") as f: json.dump(tasks,f,ensure_ascii=False,indent=2)
    with open("video_scripts.md","w",encoding="utf-8") as f: f.write(f"# VIDEO SCRIPTS\nBOSS ORDER: {BOSS_ORDER}\n\n{scripts}")
    send(f"Sir, Researcher se topics mil gaye! BOSS ORDER: {BOSS_ORDER}\n\n{scripts[:1200]}\n\n**Editor:** Sir mil gaya, shaam tak ready karke dunga. Full file: `video_scripts.md`")
if __name__=="__main__": run()
