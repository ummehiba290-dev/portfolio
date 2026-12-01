# -*- coding: utf-8 -*-
import os, json, time, urllib.parse
from playwright.sync_api import sync_playwright

SEARCH_QUERIES = [
    {"city": "Dubai UAE", "query": "dental clinic in dubai"},
    {"city": "Dubai UAE", "query": "aesthetic clinic in dubai"},
    {"city": "London UK", "query": "private dental clinic london"},
    {"city": "New York USA", "query": "med spa new york"},
    {"city": "Toronto Canada", "query": "chiropractor clinic toronto"}
]

DB_FILE = "leads_db.json"

def load_db():
    if os.path.exists(DB_FILE):
        try:
            with open(DB_FILE, "r", encoding="utf-8") as f: return json.load(f)
        except: return []
    return []

def save_db(data):
    with open(DB_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def run_scraper():
    db = load_db()
    existing_names = {item.get("name") for item in db}

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, args=["--no-sandbox", "--disable-setuid-sandbox"])
        page = browser.new_page(locale="en-US")

        for target in SEARCH_QUERIES:
            city, q = target["city"], target["query"]
            try:
                page.goto(f"https://www.google.com/maps/search/{urllib.parse.quote(q)}", timeout=25000)
                time.sleep(3)
                cards = page.locator('div[role="article"]').all()
                for card in cards[:8]:
                    raw = card.inner_text()
                    lines = [l.strip() for l in raw.split("\n") if l.strip()]
                    if not lines: continue
                    name = lines[0]
                    if name in existing_names: continue

                    if card.locator('a[aria-label*="website"], a[data-value="Website"]').count() == 0:
                        existing_names.add(name)
                        db.append({
                            "name": name,
                            "city": city,
                            "email": None,
                            "status": "NEW",
                            "emailed_at": None
                        })
            except Exception as e:
                print(f"Error: {e}")
        browser.close()
    save_db(db)

if __name__ == "__main__":
    run_scraper()
