import os
import json
import re
import random
import time
import urllib.parse
import requests
from bs4 import BeautifulSoup

LEADS_FILE = "leads_db.json"

GLOBAL_SEARCH_QUERIES = [
    # Dubai & UAE High Ticket
    "Aesthetic Clinic Downtown Dubai info email",
    "Dental Clinic Business Bay Dubai contact email",
    "Luxury Real Estate Brokerage Palm Jumeirah email",
    "Plastic Surgery Clinic Jumeirah Dubai email",
    "Cosmetic Dermatologist Dubai Marina contact email",
    "High End Interior Design Studio Dubai email",
    "Luxury Car Rental Dubai info email",
    "Private Wealth Management DIFC Dubai email",
    "Wellness & Longevity Clinic Abu Dhabi email",
    
    # London & UK High Ticket
    "Private Aesthetic Clinic Harley Street London email",
    "Cosmetic Dental Practice Mayfair London contact email",
    "Luxury Real Estate Agency Kensington Chelsea London email",
    "High End Architecture Firm Marylebone London email",
    "Private Medical Clinic Westminster London info email",
    "Dermatology Clinic Knightsbridge London contact email",
    "Luxury Medspa Manchester info email",
    
    # Saudi Arabia & Qatar (High Budget)
    "Aesthetic Clinic Riyadh contact info email",
    "Dental Polyclinic Riyadh Saudi Arabia email",
    "Luxury Real Estate Agency Doha Qatar email",
    
    # USA / Global High Ticket
    "Cosmetic Plastic Surgery Clinic Beverly Hills contact email",
    "Medical Spa Manhattan New York info email",
    "Luxury Dermatology Clinic Brickell Miami email",
    "Private Concierge Medicine Zurich Switzerland email"
]

def load_leads():
    if os.path.exists(LEADS_FILE):
        try:
            with open(LEADS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return []
    return []

def save_leads(leads):
    with open(LEADS_FILE, "w", encoding="utf-8") as f:
        json.dump(leads, f, indent=2, ensure_ascii=False)

def extract_emails_from_text(text: str) -> list:
    pattern = r'[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+'
    found = re.findall(pattern, text)
    cleaned = []
    banned_terms = ["example.com", "domain.com", "sentry.io", "wixpress", "wordpress", ".png", ".jpg", ".jpeg", "github", "user@", "test@"]
    for email in found:
        email_clean = email.strip(".,;:()<>[]\"'").lower()
        if not any(b in email_clean for b in banned_terms) and "." in email_clean.split("@")[-1]:
            if len(email_clean) > 5 and email_clean not in cleaned:
                cleaned.append(email_clean)
    return cleaned

def extract_phone_numbers(text: str) -> list:
    pattern = r'(\+?[0-9]{1,3}[-.\s]?)?(\(?\d{2,4}\)?[-.\s]?)?\d{3,4}[-.\s]?\d{3,4}'
    matches = re.finditer(pattern, text)
    phones = []
    for m in matches:
        ph = m.group(0).strip()
        digits = re.sub(r'\D', '', ph)
        if 8 <= len(digits) <= 15 and digits not in phones:
            phones.append(ph)
    return phones

def search_duckduckgo(query: str):
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }
    url = f"https://html.duckduckgo.com/html/?q={urllib.parse.quote(query)}"
    try:
        r = requests.get(url, headers=headers, timeout=20)
        if r.status_code == 200:
            soup = BeautifulSoup(r.text, "html.parser")
            results = []
            for a in soup.find_all("a", class_="result__snippet"):
                parent = a.find_parent("div", class_="result__body")
                title_elem = parent.find("a", class_="result__url") if parent else None
                title = title_elem.get_text(strip=True) if title_elem else "Business Lead"
                snippet = a.get_text(strip=True)
                results.append({"title": title, "snippet": snippet, "url": a.get("href", "")})
            return results
    except Exception as e:
        print(f"[!] DuckDuckGo error on query '{query}': {e}")
    return []

def run_hunter():
    print("==================================================")
    print("[*] STARTING HIGH-TICKET GLOBAL LEAD HUNTER...")
    print("==================================================")
    
    leads = load_leads()
    existing_emails = {lead.get("email", "").lower() for lead in leads if lead.get("email")}
    existing_names = {lead.get("name", "").lower() for lead in leads if lead.get("name")}
    
    # Select 6 random high-ticket queries each run
    selected_queries = random.sample(GLOBAL_SEARCH_QUERIES, min(6, len(GLOBAL_SEARCH_QUERIES)))
    new_leads_count = 0
    
    for q in selected_queries:
        print(f"[*] Hunting: {q}")
        results = search_duckduckgo(q)
        time.sleep(2)
        
        for res in results:
            snippet = res.get("snippet", "")
            title = res.get("title", "Luxury Business")
            
            emails = extract_emails_from_text(snippet)
            phones = extract_phone_numbers(snippet)
            
            email = emails[0] if emails else ""
            phone = phones[0] if phones else ""
            
            # Clean Business Name
            name_clean = title.split(" - ")[0].split(" | ")[0].split("...")[0].strip()
            if len(name_clean) < 3 or name_clean.lower() in existing_names:
                continue
                
            if email and email in existing_emails:
                continue
                
            lead_obj = {
                "name": name_clean,
                "niche": q.split()[0] + " " + q.split()[1],
                "city": "Dubai / Global",
                "email": email,
                "phone": phone,
                "website": res.get("url", ""),
                "notes": snippet[:200],
                "emailed": False,
                "emailed_at": None,
                "status": "fresh"
            }
            
            leads.append(lead_obj)
            existing_names.add(name_clean.lower())
            if email:
                existing_emails.add(email)
            new_leads_count += 1
            
    save_leads(leads)
    print(f"[✓] Hunter Completed! Added {new_leads_count} fresh high-value leads. Total in DB: {len(leads)}")

if __name__ == "__main__":
    run_hunter()
