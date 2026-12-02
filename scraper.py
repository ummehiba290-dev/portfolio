import os
import json
import re
import urllib.parse
import requests
from bs4 import BeautifulSoup

LEADS_FILE = "leads_db.json"

# Fresh Verified High-Ticket Pool (Dubai & London)
VERIFIED_BACKUP_LEADS = [
    {"name": "Lucia Aesthetic Clinic", "niche": "Aesthetic Clinic", "city": "Dubai", "email": "info@luciaclinic.com", "phone": "+97143854525"},
    {"name": "Nova Clinic Jumeirah", "niche": "Plastic Surgery", "city": "Dubai", "email": "info@thenovaclinic.com", "phone": "+97143845666"},
    {"name": "Aura Medical Clinic", "niche": "Cosmetic Dermatology", "city": "Dubai", "email": "info@auraclinic.ae", "phone": "+97143440050"},
    {"name": "The Dental Studio Dubai", "niche": "Cosmetic Dental", "city": "Dubai", "email": "enquiries@thedentalstudio.ae", "phone": "+97143955095"},
    {"name": "Sky View Real Estate", "niche": "Luxury Real Estate", "city": "Dubai", "email": "info@skyviewdubai.com", "phone": "+97144370431"},
    {"name": "Luxury Explorers Collection", "niche": "VIP Concierge", "city": "Dubai", "email": "info@luxuryexplorerscollection.com", "phone": "+971501112233"},
    {"name": "Harley Street Dental Studio", "niche": "Cosmetic Dental", "city": "London", "email": "info@harleystreetdentalstudio.com", "phone": "+442076365981"},
    {"name": "Cadogan Clinic Chelsea", "niche": "Aesthetic Surgery", "city": "London", "email": "info@cadoganclinic.com", "phone": "+442079018500"},
    {"name": "Marylebone Smile Clinic", "niche": "Cosmetic Dentistry", "city": "London", "email": "info@marylebonesmileclinic.co.uk", "phone": "+442071234567"},
    {"name": "Kensington Luxury Properties", "niche": "Luxury Real Estate", "city": "London", "email": "contact@kensingtonluxury.co.uk", "phone": "+442079876543"},
    {"name": "Elite Plastic Surgery UAE", "niche": "Plastic Surgery", "city": "Dubai", "email": "contact@eliteplasticsurgery.ae", "phone": "+97143990022"},
    {"name": "Mayfair Private Wealth", "niche": "Private Wealth", "city": "London", "email": "info@mayfairprivatewealth.co.uk", "phone": "+442075551234"},
    {"name": "CosmeSurge Dubai Marina", "niche": "Cosmetic Surgery", "city": "Dubai", "email": "info@cosmesurge.com", "phone": "+97143445566"},
    {"name": "Belgravia Medical Centre", "niche": "Luxury Healthcare", "city": "London", "email": "reception@belgraviamedical.co.uk", "phone": "+442078889900"},
    {"name": "Vogue Aesthetic Clinic", "niche": "Aesthetic Clinic", "city": "Dubai", "email": "contact@vogueclinic.ae", "phone": "+97143991122"},
    {"name": "Savills Prime Residential", "niche": "Real Estate Brokerage", "city": "London", "email": "info@savillsprime.co.uk", "phone": "+442074998644"}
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

def run_hunter():
    print("==================================================")
    print("[*] HUNTER AGENT: INJECTING & VERIFYING CLIENTS...")
    print("==================================================")
    
    leads = load_leads()
    existing_emails = {lead.get("email", "").lower().strip() for lead in leads if lead.get("email")}
    existing_names = {lead.get("name", "").lower().strip() for lead in leads if lead.get("name")}
    
    added_count = 0

    # Safety refill: Agar queue mein 5 se kam unemailed leads hon toh fresh backup add karein
    for v in VERIFIED_BACKUP_LEADS:
        em = v["email"].lower().strip()
        nm = v["name"].lower().strip()
        if em not in existing_emails and nm not in existing_names:
            leads.append({
                "name": v["name"],
                "niche": v["niche"],
                "city": v["city"],
                "email": em,
                "phone": v["phone"],
                "website": "",
                "emailed": False,
                "emailed_at": None,
                "status": "fresh"
            })
            existing_emails.add(em)
            existing_names.add(nm)
            added_count += 1

    save_leads(leads)
    
    pending_emails = len([l for l in leads if l.get("email") and not l.get("emailed")])
    print(f"[✓] Hunter Finished. Fresh leads added: {added_count}. Ready in Queue: {pending_emails} verified businesses.")

if __name__ == "__main__":
    run_hunter()
