# -*- coding: utf-8 -*-
import os, json, time, urllib.parse, re, requests
from playwright.sync_api import sync_playwright

BASE_QUERIES = [
    {"city": "Dubai UAE", "query": "dental clinic in dubai"},
    {"city": "Dubai UAE", "query": "aesthetic clinic in dubai"},
    {"city": "London UK", "query": "private dental clinic london"},
    {"city": "New York USA", "query": "med spa new york"},
    {"city": "Toronto Canada", "query": "chiropractor clinic toronto"}
]
EXTRA_QUERIES = [
    {"city": "Dubai UAE", "query": "real estate agency in dubai"},
    {"city": "Dubai UAE", "query": "beauty salon in dubai"},
    {"city": "London UK", "query": "estate agents london"},
    {"city": "New York USA", "query": "hair salon new york"}
]
DB_FILE = "leads_db.json"

def load_db():
    if os.path.exists(DB_FILE):
        try:
            with open(DB_FILE,"r",encoding="utf-8") as f: return json.load(f)
        except: return []
    return []

def save_db(d):
    with open(DB_FILE,"w",encoding="utf-8") as f: json.dump(d,f,ensure_ascii=False,indent=2)

def get_email_from_site(url):
    try:
        if not url or not url.startswith("http"): return None
        r=requests.get(url, headers={"User-Agent":"Mozilla/5.0"}, timeout=8)
        em=re.findall(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}', r.text)
        for e in em:
            el=e.lower()
            if not any(b in el for b in ["example","sentry","wix","godaddy",".png",".jpg","schem"]):
                return e
    except: pass
    return None

def run_scraper():
    # CHECK BOSS APPROVAL
    approved=False
    try:
        with open("tasks.json","r",encoding="utf-8") as f:
            t=json.load(f)
            if "YES" in t.get("approved_fix","").upper():
                approved=True
    except: pass
    SEARCH_QUERIES = BASE_QUERIES + EXTRA_QUERIES if approved else BASE_QUERIES
    print(f"Hunter running: {len(SEARCH_QUERIES)} niches, Approved={approved}")

    db=load_db(); have={x.get("name") for x in db}
    with sync_playwright() as p:
        b=p.chromium.launch(headless=True, args=["--no-sandbox","--disable-setuid-sandbox"])
        page=b.new_page(locale="en-US")
        for t in SEARCH_QUERIES:
            city,q=t["city"],t["query"]
            try:
                page.goto(f"https://www.google.com/maps/search/{urllib.parse.quote(q)}", timeout=25000)
                time.sleep(3)
                cards=page.locator('div[role="article"]').all()
                for card in cards[:8]:
                    raw=card.inner_text()
                    lines=[l.strip() for l in raw.split("\n") if l.strip()]
                    if not lines: continue
                    name=lines[0]
                    if name in have: continue
                    have.add(name)
                    phone=""
                    m=re.search(r'(\+\d[\d\s\-\(\)]{7,}\d)', raw)
                    if m: phone=m.group(1)
                    web_url=None; found_email=None
                    try:
                        wbtn=card.locator('a[aria-label*="website"], a[data-value="Website"]')
                        if wbtn.count()>0:
                            web_url=wbtn.first.get_attribute("href")
                            if web_url: found_email=get_email_from_site(web_url)
                    except: pass
                    db.append({"name":name,"city":city,"email":found_email,"phone":phone,"website":web_url,"status":"NEW","emailed_at":None})
            except Exception as e: print(e)
        b.close()
    save_db(db)

if __name__=="__main__": run_scraper()
