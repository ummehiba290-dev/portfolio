import html
import os
import re
import urllib.parse
import urllib.request
import urllib.error
import json
from html.parser import HTMLParser
from typing import List, Dict, Any

from safe_http import safe_urlopen
from discovery_fallback import duckduckgo_search_payload
from country_verification import country_hint_from_domain, country_hint_from_search_query, public_postal_address_from_jsonld, verify_business_country

FREE_EMAIL_DOMAINS = {
    "gmail.com", "googlemail.com", "yahoo.com", "yahoo.co.uk", "outlook.com",
    "hotmail.com", "live.com", "icloud.com", "me.com", "aol.com", "proton.me",
    "protonmail.com", "gmx.com", "mail.com", "yandex.com", "zoho.com",
}
FIREWALLED_DOMAINS = {
    "dentons.com", "whitecase.com", "cliffordchance.com", "freshfields.com",
    "linklaters.com", "allenandover.com", "lw.com", "skadden.com", "bakerbotts.com"
}
EMAIL_RE = re.compile(r"[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}", re.I)
MAX_SEARCH_QUERIES = 5
MAX_DOMAIN_CANDIDATES = 12
EXCLUDED_DIRECTORY_DOMAINS = {"tradeindia.com","f6s.com","educba.com","yelp.com","yellowpages.com","crunchbase.com","clutch.co","goodfirms.co","designrush.com","upcity.com","sortlist.com","g2.com","capterra.com","trustpilot.com","glassdoor.com","indeed.com","linkedin.com","facebook.com","instagram.com","wikipedia.org","zoominfo.com","apollo.io","kompass.com","thomasnet.com","hotfrog.com","clearlyrated.com","yelp.ca","yelp.co.uk","yelp.com.au","yellowpages.ca","yellowpages.co.uk","yellowpages.com.au","clutch.io","avvo.com","findlaw.com","lawyers.com","thumbtack.com","bbb.org","superlawyers.com","expertise.com"}
EXCLUDED_RESULT_TERMS = ("directory","directories","marketplace","listing","listings","business portal","company database","job board","jobs portal","training portal","course directory","review site")


def is_business_email_for_domain(email: str, website_domain: str) -> bool:
    """Accept company-domain mailboxes; reject free webmail and unrelated domains."""
    if not email or "@" not in email or not website_domain:
        return False
    mailbox_domain = email.rsplit("@", 1)[1].strip().lower().rstrip(".")
    website_domain = website_domain.strip().lower().removeprefix("www.").rstrip(".")
    if mailbox_domain in FREE_EMAIL_DOMAINS:
        return False
    return mailbox_domain == website_domain or mailbox_domain.endswith("." + website_domain)


SEARCH_ENDPOINT = "https://serpapi.com/search.json"

OSM_MARKET_ROTATION = [
    ("US", "United States", "New York, New York", "amenity=dentist"),
    ("US", "United States", "Los Angeles, California", "office=lawyer"),
    ("US", "United States", "Chicago, Illinois", "amenity=clinic"),
    ("US", "United States", "Houston, Texas", "craft=hvac"),
    ("US", "United States", "Phoenix, Arizona", "craft=roofer"),
    ("US", "United States", "Dallas, Texas", "amenity=dentist"),
    ("US", "United States", "Miami, Florida", "office=lawyer"),
    ("US", "United States", "Atlanta, Georgia", "amenity=clinic"),
    ("GB", "United Kingdom", "London, England", "amenity=dentist"),
    ("GB", "United Kingdom", "Birmingham, England", "office=lawyer"),
    ("GB", "United Kingdom", "Manchester, England", "amenity=clinic"),
    ("GB", "United Kingdom", "Leeds, England", "craft=hvac"),
    ("GB", "United Kingdom", "Glasgow, Scotland", "craft=roofer"),
    ("GB", "United Kingdom", "Bristol, England", "amenity=dentist"),
    ("CA", "Canada", "Toronto, Ontario", "amenity=dentist"),
    ("CA", "Canada", "Vancouver, British Columbia", "office=lawyer"),
    ("CA", "Canada", "Montreal, Quebec", "amenity=clinic"),
    ("CA", "Canada", "Calgary, Alberta", "craft=hvac"),
    ("CA", "Canada", "Ottawa, Ontario", "craft=roofer"),
    ("AU", "Australia", "Sydney, New South Wales", "amenity=dentist"),
    ("AU", "Australia", "Melbourne, Victoria", "office=lawyer"),
    ("AU", "Australia", "Brisbane, Queensland", "amenity=clinic"),
    ("AU", "Australia", "Perth, Western Australia", "craft=hvac"),
    ("AE", "United Arab Emirates", "Dubai", "amenity=dentist"),
    ("AE", "United Arab Emirates", "Abu Dhabi", "office=lawyer"),
]


def extract_actual_domain(url_or_redirect: str) -> str:
    if not url_or_redirect or not isinstance(url_or_redirect, str):
        return ""
    text = url_or_redirect.strip()
    try:
        parsed = urllib.parse.urlparse(text if "://" in text else "https://" + text)
        params = urllib.parse.parse_qs(parsed.query)
        for key in ("uddg", "q", "url"):
            if params.get(key):
                return extract_actual_domain(params[key][0])
        if parsed.netloc.endswith(("google.com", "bing.com")) and parsed.path.startswith("/url"):
            for key in ("q", "url"):
                if params.get(key):
                    return extract_actual_domain(params[key][0])
        host = (parsed.hostname or "").lower()
        return host[4:] if host.startswith("www.") else host
    except Exception:
        return ""


def is_valid_email_and_mx(email: str, check_dns: bool = True) -> bool:
    if not email or not isinstance(email, str):
        return False
    address = email.strip().lower()
    if not EMAIL_RE.fullmatch(address) or ".." in address:
        return False
    domain = address.rsplit("@", 1)[1]
    if domain in FIREWALLED_DOMAINS or domain.startswith("example.") or domain.endswith(".invalid"):
        return False
    if not check_dns:
        return True
    try:
        import dns.resolver
        answers = dns.resolver.resolve(domain, "MX", lifetime=4)
        return len(answers) > 0
    except Exception:
        return False


def verify_lead_email(email: str, check_mx: bool = True) -> bool:
    return is_valid_email_and_mx(email, check_dns=check_mx)


def _fetch_text(url: str, timeout: int = 5) -> str:
    request = urllib.request.Request(url, headers={"User-Agent": "UmmehibaLeadResearch/1.0 (+https://ummehiba-agency-hq.vercel.app/)"})
    with safe_urlopen(request, timeout=timeout) as response:
        if response.status >= 400:
            return ""
        return response.read(500000).decode("utf-8", errors="ignore")


def _email_sources_from_site(base_url: str) -> list:
    """Return public business emails with the exact page where each was published."""
    found = {}
    candidates = [
        base_url,
        urllib.parse.urljoin(base_url, "/contact"),
        urllib.parse.urljoin(base_url, "/contact-us"),
    ]
    for url in candidates:
        try:
            body = html.unescape(_fetch_text(url, timeout=5))
            for address in EMAIL_RE.findall(body):
                address = address.lower().strip(".,;:()[]{}<>")
                if not any(x in address for x in ("example.com", "yourdomain", "sentry", "wixpress", "wordpress")):
                    found.setdefault(address, url)
        except Exception:
            continue
    return [{"email": address, "source_url": url,
             "source_type": "public_contact_page" if "contact" in urllib.parse.urlparse(url).path.casefold() else "public_website"}
            for address, url in sorted(found.items())]


def _is_role_relevant_business_mailbox(address: str) -> bool:
    """Return True only for a specific functional or professional role mailbox.

    Generic triage/switchboard inboxes (info@, hello@, contact@, admin@,
    support@, etc.) are deliberately not role-relevance evidence. UK corporate
    subscriber status and a documented campaign LIA remain separate mandatory
    checks in compliance.check_outreach_compliance().
    """
    if not isinstance(address, str) or address.count("@") != 1:
        return False
    local = address.rsplit("@", 1)[0].split("+", 1)[0].casefold()
    local = re.sub(r"[._-]+", "", local)

    generic_triage_prefixes = (
        "info", "hello", "contact", "admin", "support", "enquir",
        "reception", "general", "customerservice", "help", "sales",
    )
    if local.startswith(generic_triage_prefixes):
        return False

    role_prefixes = (
        "director", "owner", "cto", "ceo", "founder", "partner",
        "marketing", "dr", "clinic", "office", "practice", "law",
        "it", "technology", "tech", "digital", "web", "webmaster",
        "security", "cybersecurity", "infosec", "operations", "business",
        "ecommerce",
    )
    return local.startswith(role_prefixes)


def _emails_from_site(base_url: str) -> list:
    """Backward-compatible list of public email addresses."""
    return [item["email"] for item in _email_sources_from_site(base_url)]


def _public_postal_address_from_site(base_url: str) -> str:
    """Read a public structured business address from common official-site pages."""
    candidates = [
        base_url,
        urllib.parse.urljoin(base_url, "/contact"),
        urllib.parse.urljoin(base_url, "/contact-us"),
        urllib.parse.urljoin(base_url, "/about"),
        urllib.parse.urljoin(base_url, "/about-us"),
    ]
    for url in candidates:
        try:
            page = html.unescape(_fetch_text(url, timeout=5))
            address = public_postal_address_from_jsonld(page)
            if address:
                return address
        except Exception:
            continue
    return ""




def _looks_like_us_commercial_entity(name: str, category: str = "", schema_type: str = "") -> bool:
    """Recognise common US legal entities and commercial professional practices."""
    text = " ".join(str(value or "") for value in (name, category, schema_type)).casefold()
    return bool(re.search(
        r"\b(?:llc|l\.?l\.?c\.?|incorporated|inc\.?|corp(?:oration)?\.?|company|co\.?|limited|ltd\.?|pllc|pc|dental|dentist|medical|physician|clinic|healthcare|contractors?|contracting|roofing|roofer|hvac|electric|electrician|electrical|plumbing|plumber|lawyer|law|law firm|attorney|professionalservice|medicalbusiness|localbusiness)\b",
        text,
    ))



def _country_and_subscriber_type_from_site(base_url: str) -> tuple[str, str]:
    """Read explicit organization country/type from public Schema.org JSON-LD pages."""
    candidates = [
        base_url,
        urllib.parse.urljoin(base_url, "/contact"),
        urllib.parse.urljoin(base_url, "/contact-us"),
        urllib.parse.urljoin(base_url, "/about"),
        urllib.parse.urljoin(base_url, "/about-us"),
    ]
    countries = []
    subscriber_type = ""

    def walk(value):
        nonlocal subscriber_type
        if isinstance(value, dict):
            type_value = value.get("@type", "")
            type_values = type_value if isinstance(type_value, list) else [type_value]
            if any(str(item).casefold() == "corporation" for item in type_values):
                subscriber_type = "corporate"
            for key, child in value.items():
                if key == "addressCountry":
                    if isinstance(child, dict):
                        child = child.get("name") or child.get("@id") or ""
                    if isinstance(child, str) and child.strip():
                        countries.append(child.strip())
                walk(child)
        elif isinstance(value, list):
            for child in value:
                walk(child)

    for url in candidates:
        try:
            page = html.unescape(_fetch_text(url, timeout=5))
        except Exception:
            continue
        scripts = re.findall(
            r"<script\b[^>]*type=[\"']application/ld\+json[\"'][^>]*>(.*?)</script\s*>",
            page,
            flags=re.I | re.S,
        )
        for script in scripts:
            try:
                walk(json.loads(script))
            except (ValueError, TypeError):
                continue
        if countries and subscriber_type:
            break
    return (countries[0] if countries else ""), subscriber_type



class _ContactTextParser(HTMLParser):
    """Collect visible text from address elements and footer/contact containers."""
    def __init__(self, collect_all=False):
        super().__init__(convert_charrefs=True)
        self.collect_all = collect_all
        self._active = []
        self._depth = 0
        self.parts = []

    def handle_starttag(self, tag, attrs):
        self._depth += 1
        attrs = {str(k).lower(): str(v or "").lower() for k, v in attrs}
        marker = " ".join((attrs.get("class", ""), attrs.get("id", "")))
        if tag.lower() in {"address", "footer"} or any(x in marker for x in ("address","contact","footer","location")):
            self._active.append(self._depth)

    def handle_endtag(self, tag):
        self._active = [depth for depth in self._active if depth < self._depth]
        self._depth = max(0, self._depth - 1)

    def handle_data(self, data):
        if (self._active or self.collect_all) and data and data.strip():
            self.parts.append(" ".join(data.split()))


def _extract_plain_html_contact_evidence(page: str, include_body: bool = False) -> dict:
    """Extract a conservative postal-address candidate and public phone from HTML footer/contact text."""
    parser = _ContactTextParser(collect_all=include_body)
    try:
        parser.feed(str(page or ""))
    except Exception:
        return {"address": "", "phone": ""}
    text = html.unescape(" ".join(parser.parts))
    text = re.sub(r"\s+", " ", text).strip()
    tel_match = re.search(r"""href\s*=\s*["']tel:([^"']+)""", str(page or ""), re.I)
    phone_match = re.search(r"(?<!\w)(?:\+\d{1,3}[\s().-]*)?(?:\(?\d{2,5}\)?[\s().-]*){2,5}\d{2,5}(?!\w)", text)
    phone = (urllib.parse.unquote(tel_match.group(1)).strip() if tel_match else (phone_match.group(0).strip(" .,-") if phone_match else ""))[:60]
    street_pattern = re.compile(
        r"\b\d{1,6}\s+[A-Z0-9][A-Z0-9 .,'’/#-]{2,70}\b"
        r"(?:street|st\.?|road|rd\.?|avenue|ave\.?|boulevard|blvd\.?|lane|ln\.?|drive|dr\.?|way|court|ct\.?|close|crescent|high street|parkway|pkwy|place|pl\.?|square|suite|unit)\b",
        re.I,
    )
    candidate = ""
    match = street_pattern.search(text)
    state_zip = re.search(
        r"\b(?:AL|AK|AZ|AR|CA|CO|CT|DE|FL|GA|HI|ID|IL|IN|IA|KS|KY|LA|ME|MD|MA|MI|MN|MS|MO|MT|NE|NV|NH|NJ|NM|NY|NC|ND|OH|OK|OR|PA|RI|SC|SD|TN|TX|UT|VT|VA|WA|WV|WI|WY|DC|Alabama|Alaska|Arizona|Arkansas|California|Colorado|Connecticut|Delaware|Florida|Georgia|Hawaii|Idaho|Illinois|Indiana|Iowa|Kansas|Kentucky|Louisiana|Maine|Maryland|Massachusetts|Michigan|Minnesota|Mississippi|Missouri|Montana|Nebraska|Nevada|New Hampshire|New Jersey|New Mexico|New York|North Carolina|North Dakota|Ohio|Oklahoma|Oregon|Pennsylvania|Rhode Island|South Carolina|South Dakota|Tennessee|Texas|Utah|Vermont|Virginia|Washington|West Virginia|Wisconsin|Wyoming|District of Columbia)\s+\d{5}(?:-\d{4})?\b",
        text,
        re.I,
    )
    if match:
        end = min(
            len(text),
            max(match.end() + 110,
                state_zip.end() if state_zip and state_zip.start() - match.end() < 350 else match.end()),
        )
        candidate = text[max(0, match.start()-10):end]
    elif state_zip:
        candidate = text[max(0, state_zip.start()-100):min(len(text), state_zip.end()+40)]
    city = ""
    state = ""
    postal_code = ""
    if state_zip:
        state_parts = state_zip.group(0).split()
        state = " ".join(state_parts[:-1]).upper()
        postal_code = state_parts[-1]
        prefix = text[max(0, state_zip.start()-100):state_zip.start()].rstrip(" ,")
        city = prefix.split(",")[-1].strip() if "," in prefix else ""
    return {
        "address": candidate[:500] if len(candidate) >= 12 else "",
        "phone": phone,
        "city": city[:100],
        "state": state,
        "postal_code": postal_code,
    }


def _public_contact_evidence_from_site(base_url: str) -> dict:
    """Read public contact/footer address and phone from homepage and common contact pages."""
    for url in [base_url, *[urllib.parse.urljoin(base_url, path) for path in ("/contact","/contact-us","/about","/about-us")]]:
        try:
            is_contact_page = urllib.parse.urlparse(url).path.rstrip("/").casefold() in {"/contact", "/contact-us"}
            evidence = _extract_plain_html_contact_evidence(
                _fetch_text(url, timeout=5), include_body=is_contact_page
            )
            if evidence.get("address") or evidence.get("phone"):
                evidence["source_url"] = url
                return evidence
        except Exception:
            continue
    return {"address":"","phone":"","source_url":""}


def enrich_lead_public_profile(lead: Dict[str, Any]) -> Dict[str, Any]:
    """Enrich a held lead only with evidence fetched from its own public website.

    This function never changes eligibility/status and never relaxes compliance.
    Each extracted field is accompanied by the source URL for later audit.
    """
    if not isinstance(lead, dict):
        return {}
    domain = str(lead.get("domain") or "").strip().lower()
    if not domain or not re.fullmatch(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}", domain):
        return {}
    base_url = str(lead.get("website") or ("https://" + domain)).strip()
    parsed = urllib.parse.urlparse(base_url)
    if parsed.scheme not in {"http", "https"} or (parsed.hostname or "").lower().removeprefix("www.") != domain:
        base_url = "https://" + domain
    paths = ("", "/contact", "/contact-us", "/about", "/about-us", "/team")
    evidence = {"pages_checked": [], "business_name": "", "address": "", "phone": "",
                "city": "", "state": "", "postal_code": "", "source_urls": []}
    for path in paths:
        url = urllib.parse.urljoin(base_url.rstrip("/") + "/", path.lstrip("/"))
        try:
            page = html.unescape(_fetch_text(url, timeout=6))
        except Exception:
            continue
        if not page:
            continue
        evidence["pages_checked"].append(url)
        # Prefer explicit organization names from JSON-LD and page metadata.
        title_match = re.search(r"<title[^>]*>(.*?)</title\s*>", page, re.I | re.S)
        meta_match = re.search(
            r'<meta[^>]+(?:property|name)=["\'](?:og:site_name|application-name)["\'][^>]+content=["\']([^"\']{2,160})',
            page, re.I
        )
        json_name = re.search(r'"(?:legalName|name)"\s*:\s*"([^"]{2,160})"', page, re.I)
        candidate_name = (json_name.group(1) if json_name else
                          meta_match.group(1) if meta_match else
                          title_match.group(1) if title_match else "")
        if candidate_name and not evidence["business_name"]:
            evidence["business_name"] = html.unescape(re.sub(r"\s+", " ", candidate_name)).strip()
        structured = public_postal_address_from_jsonld(page)
        is_contact = path in {"/contact", "/contact-us"}
        plain = _extract_plain_html_contact_evidence(page, include_body=is_contact)
        if structured and not evidence["address"]:
            evidence["address"] = structured
            evidence["source_urls"].append(url)
        if plain.get("address") and not evidence["address"]:
            evidence["address"] = plain["address"]
            evidence["source_urls"].append(url)
        for key in ("city", "state", "postal_code", "phone"):
            if plain.get(key) and not evidence.get(key):
                evidence[key] = plain[key]
                if url not in evidence["source_urls"]:
                    evidence["source_urls"].append(url)
    evidence["business_name"] = evidence["business_name"] or str(lead.get("business_name") or "")
    try:
        structured_country, subscriber_type = _country_and_subscriber_type_from_site(base_url)
        if structured_country and not lead.get("structured_country"):
            lead["structured_country"] = structured_country
        if subscriber_type and not lead.get("subscriber_type"):
            lead["subscriber_type"] = subscriber_type
        if lead.get("email") and not lead.get("contact_role_relevance"):
            lead["contact_role_relevance"] = _is_role_relevant_business_mailbox(str(lead.get("email")))
    except Exception:
        # Structured-data extraction is enrichment only; the compliance gate remains authoritative.
        pass
    if evidence["business_name"]:
        lead["business_name"] = evidence["business_name"][:160]
    if evidence["address"]:
        lead["public_business_address"] = evidence["address"][:500]
        lead["public_business_address_source_url"] = evidence["source_urls"][0] if evidence["source_urls"] else ""
    if evidence["phone"]:
        lead["public_business_phone"] = evidence["phone"][:60]
    if evidence["city"]:
        lead["city"] = evidence["city"][:100]
    if evidence["state"]:
        lead["state"] = evidence["state"][:100]
    if evidence["postal_code"]:
        lead["postal_code"] = evidence["postal_code"][:20]
    lead["public_profile_enrichment"] = {
        "checked_at": __import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat(),
        "pages_checked": evidence["pages_checked"],
        "source_urls": evidence["source_urls"],
        "fields_found": [key for key in ("business_name", "address", "phone", "city", "state", "postal_code") if evidence.get(key)],
    }
    return evidence


def _is_excluded_directory_result(domain: str, title: str = "", snippet: str = "") -> bool:
    host = str(domain or "").lower().removeprefix("www.").rstrip(".")
    if any(host == item or host.endswith("." + item) for item in EXCLUDED_DIRECTORY_DOMAINS):
        return True
    if any(token in host for token in ("directory","directories","marketplace","listing","jobboard")):
        return True
    combined = f"{title} {snippet}".casefold()
    return any(term in combined for term in EXCLUDED_RESULT_TERMS)


def get_serpapi_account_info() -> Dict[str, Any]:
    """Read plan and remaining-search metadata; this account endpoint uses no search credits."""
    api_key = os.getenv("SERPAPI_API_KEY", "").strip()
    if not api_key:
        return {}
    endpoint = "https://serpapi.com/account.json"
    params = urllib.parse.urlencode({"api_key": api_key})
    request = urllib.request.Request(
        f"{endpoint}?{params}",
        headers={"User-Agent": "UmmehibaLeadResearch/1.0"},
    )
    try:
        with safe_urlopen(request, timeout=10) as response:
            payload = json.loads(response.read().decode("utf-8"))
        if not isinstance(payload, dict) or not payload.get("plan_name"):
            print("[SERPAPI ACCOUNT] Account information unavailable; search discovery will pause safely.")
            return {}
        return {
            "plan_name": str(payload.get("plan_name", ""))[:80],
            "searches_per_month": max(0, int(payload.get("searches_per_month", 0) or 0)),
            "this_month_usage": max(0, int(payload.get("this_month_usage", 0) or 0)),
            "plan_searches_left": max(0, int(payload.get("plan_searches_left", 0) or 0)),
            "total_searches_left": max(0, int(payload.get("total_searches_left", 0) or 0)),
        }
    except Exception as exc:
        print(f"[SERPAPI ACCOUNT] Account check failed ({type(exc).__name__}); search discovery will pause safely.")
        return {}

def serpapi_remaining_searches(account: Dict[str, Any]) -> Any:
    """Return the most conservative verified remaining-search count, preserving zero."""
    if not isinstance(account, dict):
        return None
    values = []
    for key in ("plan_searches_left", "total_searches_left"):
        value = account.get(key)
        if value is None:
            continue
        try:
            parsed = int(value)
        except (TypeError, ValueError):
            continue
        if parsed >= 0:
            values.append(parsed)
    return min(values) if values else None


def serpapi_paid_search_allowed(account: Dict[str, Any], safety_reserve: int = 20) -> bool:
    """Fail closed on unknown quota and retain a configurable provider safety reserve."""
    try:
        reserve = max(0, int(safety_reserve))
    except (TypeError, ValueError):
        reserve = 20
    remaining = serpapi_remaining_searches(account)
    return remaining is not None and remaining > reserve


def discover_verified_leads(
    query: str = "small businesses needing web development",
    limit: int = 10,
    use_serpapi: bool = True,
    include_osm: bool = True,
) -> List[Dict[str, Any]]:
    """Discover real public business websites using only keyless OSM/Overpass/DDG providers."""
    # SerpApi is permanently disabled: discovery must remain keyless and quota-independent.
    api_key = ""
    try:
        limit = max(1, min(int(limit), 10))
    except (TypeError, ValueError):
        limit = 10
    overpass_results = []
    if include_osm:
        try:
            # Primary keyless discovery: one policy-compliant Nominatim request,
            # with bounded regional Overpass fallback inside discover_osm_b2b_leads.
            overpass_results = discover_osm_b2b_leads(limit=limit)
            print(f"[KEYLESS CASCADE] OSM/Nominatim+Overpass returned {len(overpass_results)} candidate(s).")
        except Exception as exc:
            print(f"[KEYLESS CASCADE] OSM tier failed safely ({type(exc).__name__}); continuing to DuckDuckGo.")
    else:
        print("[KEYLESS CASCADE] OSM lookup intentionally skipped for bounded DDG-only emergency queries.")
    if api_key:
        account = get_serpapi_account_info()
        remaining = serpapi_remaining_searches(account)
        if not serpapi_paid_search_allowed(account, safety_reserve=20):
            print("[SerpApi Guard] Quota <= 20 remaining. Routed to zero-cost Overpass engine.")
            api_key = ""
            try:
                run_number = int(os.getenv("GITHUB_RUN_NUMBER", "0") or 0)
            except (TypeError, ValueError):
                run_number = 0
            code, country_name, city, category = OSM_MARKET_ROTATION[run_number % len(OSM_MARKET_ROTATION)]
            try:
                # Use the same country- and city-bounded Overpass route as the
                # Nominatim recovery path. Never fall back to the old SF-only box.
                overpass_results = _regional_overpass_fallback(code, country_name, city, category, limit)
            except Exception as exc:
                print(f"[OVERPASS] Regional quota fallback failed safely ({type(exc).__name__})." )
    if not api_key:
        print("[LEAD DISCOVERY] SerpAPI disabled; using zero-cost/keyless discovery.")
    queries = [q.strip() for q in (query or "").split("||") if q.strip()] or ["small businesses needing web development"]
    # Add profile-rich, service-specific variants when a city/state hint is present.
    location_match = re.search(r"\b(?:in|near)\s+([A-Z][A-Za-z .'-]{1,40},\s*(?:[A-Z]{2}|[A-Z][A-Za-z .'-]{1,30}))", " ".join(queries))
    if location_match:
        location = location_match.group(1)
    else:
        try:
            query_run = int(os.getenv("GITHUB_RUN_NUMBER", "0") or 0)
        except (TypeError, ValueError):
            query_run = 0
        location = OSM_MARKET_ROTATION[query_run % len(OSM_MARKET_ROTATION)][2]
    if location:
        queries.extend([
            f"dental clinic contact address {location}",
            f"law firm office phone {location}",
            f"HVAC company about us {location}",
        ])
    queries = list(dict.fromkeys(queries))[:MAX_SEARCH_QUERIES]
    results = list(overpass_results[:limit])
    seen_domains = {str(x.get("domain", "")).lower() for x in results if x.get("domain")}
    seen_emails = {str(x.get("email", "")).lower() for x in results if x.get("email")}
    for search_query in queries:
        if len(results) >= limit or len(seen_domains) >= MAX_DOMAIN_CANDIDATES:
            break
        payload = {}
        if api_key:
            params = urllib.parse.urlencode({"engine": "google", "q": search_query, "api_key": api_key, "num": 20})
            request = urllib.request.Request(f"{SEARCH_ENDPOINT}?{params}", headers={"User-Agent": "UmmehibaLeadResearch/1.0"})
            for attempt_no in range(1, 4):
                try:
                    with safe_urlopen(request, timeout=15) as response:
                        payload = json.loads(response.read().decode("utf-8"))
                    break
                except Exception as exc:
                    print(f"[LEAD DISCOVERY ERROR] SerpAPI attempt {attempt_no}/3 failed ({type(exc).__name__}); details redacted.")
                    if attempt_no < 3:
                        import time
                        time.sleep(attempt_no)
            if not payload.get("organic_results"):
                print("[LEAD DISCOVERY] SerpAPI unavailable or empty; falling back to keyless DuckDuckGo HTML.")
                payload = duckduckgo_search_payload(search_query)
        else:
            payload = duckduckgo_search_payload(search_query)
        for item in payload.get("organic_results", []):
            if len(results) >= limit or len(seen_domains) >= MAX_DOMAIN_CANDIDATES:
                break
            link = item.get("link", "")
            domain = extract_actual_domain(link)
            title = str(item.get("title", "") or "")
            snippet = str(item.get("snippet", "") or "")
            if (not domain or domain in seen_domains
                    or _is_excluded_directory_result(domain, title, snippet)
                    or any(domain == x or domain.endswith("." + x) for x in ("google.com", "bing.com"))):
                continue
            seen_domains.add(domain)
            base_url = "https://" + domain
            structured_address = _public_postal_address_from_site(base_url)
            html_contact = _public_contact_evidence_from_site(base_url)
            public_address = structured_address or html_contact.get("address", "")
            country, subscriber_type = _country_and_subscriber_type_from_site(base_url)
            # Plain HTML footer/contact addresses must be verified by public evidence.
            country_evidence = verify_business_country(
                domain, public_address,
                structured_country=country if structured_address else "",
                public_phone=html_contact.get("phone", ""),
                public_footer=bool(html_contact.get("source_url") and not structured_address),
            ) if public_address else {
                "country": "", "country_name": "", "country_verified": False,
                "country_source": "", "country_tld_hint": country_hint_from_domain(domain),
                "country_tld_hint_only": bool(country_hint_from_domain(domain)),
                "country_evidence": {},
            }
            # Fill internal B2B type only when US public location evidence and
            # a published phone corroborate a recognizable commercial practice.
            if (country_evidence.get("country") == "US" and not subscriber_type
                    and public_address and html_contact.get("phone")
                    and _looks_like_us_commercial_entity(item.get("title", ""), item.get("category", ""))):
                subscriber_type = "corporate"
            public_phone = str(html_contact.get("phone") or "").strip()
            for email_source in _email_sources_from_site(base_url):
                address = email_source["email"]
                if (address in seen_emails
                        or not is_business_email_for_domain(address, domain)
                        or not is_valid_email_and_mx(address, check_dns=True)):
                    continue
                seen_emails.add(address)
                results.append({
                    "business_name": item.get("title", domain).split(" - ")[0][:120],
                    "legal_name": item.get("legal_name", ""),
                    "business_category": item.get("category", "") or subscriber_type,
                    "category": item.get("category", "") or subscriber_type,
                    "domain": domain,
                    "email": address,
                    "source_url": link,
                    "source_title": item.get("title", domain),
                    "email_source_url": email_source["source_url"],
                    "email_source_type": email_source["source_type"],
                    "public_email_evidence": bool(email_source.get("source_url")),
                    "public_contact_page_evidence": email_source["source_type"] == "public_contact_page",
                    "email_mx_verified": True,
                    "email_verification_method": "syntax_and_dns_mx",
                    "mailbox_existence_confirmed": False,
                    "contact_role_relevance": bool(
                        email_source["source_type"] == "public_contact_page"
                        and _is_role_relevant_business_mailbox(address)
                    ),
                    "city": "",
                    "country": country_evidence["country"],
                    "country_code": country_evidence["country"],
                    "country_name": country_evidence["country_name"],
                    "country_verified": country_evidence["country_verified"],
                    "country_source": country_evidence["country_source"],
                    "country_tld_hint": country_evidence["country_tld_hint"],
                    "country_search_hint": country_hint_from_search_query(search_query),
                    "country_tld_hint_only": country_evidence["country_tld_hint_only"],
                    "country_inference_source": (
                        "public_schema_org_address" if country_evidence["country_source"] == "schema_org_public_business_address"
                        else "ccTLD_hint" if country_evidence["country_tld_hint_only"]
                        else "search_query_hint" if country_hint_from_search_query(search_query)
                        else ""
                    ),
                    "structured_country": country,
                    "public_business_address": public_address,
                    "public_business_phone": html_contact.get("phone", ""),
                    "public_business_address_source_url": html_contact.get("source_url", "") if not structured_address else "",
                    "subscriber_type": subscriber_type,
                    "legitimate_interest_assessed": False,
                    "consent_evidence": "",
                    "contact_source_evidence": "PUBLIC_WEBSITE_CONTACT" if email_source["source_type"] == "public_contact_page" else "PUBLIC_WEBSITE",
                    "is_verified_b2b": bool(
                        country_evidence.get("country") == "US"
                        and country_evidence.get("country_verified") is True
                        and _looks_like_us_commercial_entity(
                            item.get("title", ""), item.get("category", ""), ""
                        )
                        and bool(public_address and html_contact.get("phone"))
                        and email_source["source_type"] == "public_contact_page"
                    )
                })
                break
    return results[:limit]


def _regional_overpass_fallback(code: str, country_name: str, city: str, category: str, limit: int) -> List[Dict[str, Any]]:
    """Fallback to a city-bounded OSM Overpass amenity query after empty Nominatim search."""
    bounds = {
        "New York, New York": (40.55, -74.10, 40.92, -73.70),
        "Los Angeles, California": (33.70, -118.70, 34.35, -118.10),
        "Chicago, Illinois": (41.60, -87.95, 42.05, -87.50),
        "Houston, Texas": (29.50, -95.70, 30.10, -95.00),
        "Phoenix, Arizona": (33.25, -112.35, 33.80, -111.80),
        "Dallas, Texas": (32.55, -97.00, 33.05, -96.50),
        "Miami, Florida": (25.65, -80.45, 25.95, -80.10),
        "Atlanta, Georgia": (33.55, -84.60, 33.95, -84.20),
        "London, England": (51.25, -0.55, 51.75, 0.35),
        "Birmingham, England": (52.35, -2.05, 52.65, -1.65),
        "Manchester, England": (53.30, -2.40, 53.60, -2.00),
        "Leeds, England": (53.70, -1.75, 53.95, -1.35),
        "Glasgow, Scotland": (55.75, -4.45, 55.95, -4.10),
        "Bristol, England": (51.35, -2.75, 51.55, -2.45),
        "Toronto, Ontario": (43.55, -79.65, 43.85, -79.20),
        "Vancouver, British Columbia": (49.15, -123.30, 49.35, -123.00),
        "Montreal, Quebec": (45.40, -73.75, 45.70, -73.40),
        "Calgary, Alberta": (50.85, -114.30, 51.20, -113.80),
        "Ottawa, Ontario": (45.25, -75.85, 45.50, -75.55),
        "Sydney, New South Wales": (-34.05, 150.50, -33.55, 151.35),
        "Melbourne, Victoria": (-38.10, 144.70, -37.55, 145.35),
        "Brisbane, Queensland": (-27.65, 152.85, -27.25, 153.20),
        "Perth, Western Australia": (-32.15, 115.65, -31.75, 116.10),
        "Dubai": (24.90, 54.90, 25.40, 55.55),
        "Abu Dhabi": (24.25, 54.25, 24.65, 54.75),
    }
    bbox = bounds.get(city)
    if not bbox:
        return []
    try:
        from overpass_discovery import fetch_overpass_elements, parse_overpass_elements, enrich_overpass_candidates
        key, value = (category.split("=", 1) + [""])[:2]
        south, west, north, east = bbox
        query = (
            '[out:json][timeout:25];('
            f'node["{key}"="{value}"]["website"]({south},{west},{north},{east});'
            f'way["{key}"="{value}"]["website"]({south},{west},{north},{east});'
            f'relation["{key}"="{value}"]["website"]({south},{west},{north},{east});'
            ');out tags center 60;'
        )
        elements = fetch_overpass_elements(query=query)
        candidates = parse_overpass_elements(elements)
        enriched = enrich_overpass_candidates(candidates, limit=limit)
    except Exception as exc:
        print(f"[OVERPASS FALLBACK] {city} failed safely ({type(exc).__name__}).")
        return []
    output = []
    for item in enriched:
        meta = item.get("postal_address") if isinstance(item.get("postal_address"), dict) else {}
        locality = str(meta.get("city") or city.split(",")[0]).strip()
        name = str(item.get("business_name") or "").strip()
        domain = str(item.get("domain") or "").strip().lower()
        email = str(item.get("email") or "").strip().lower()
        if not (name and locality and domain and email and item.get("email_mx_verified") is True):
            continue
        address = str(item.get("public_business_address") or "").strip()
        osm_metadata = {
            "verified": True, "provider": "openstreetmap_overpass",
            "osm_type": str(item.get("osm_type") or ""), "osm_id": str(item.get("osm_id") or ""),
            "country_code": code, "country_name": country_name, "business_name": name,
            "city": locality, "state": str(meta.get("state") or ""),
            "postal_code": str(meta.get("postcode") or ""), "street": str(meta.get("street") or ""),
            "address": address, "website": item.get("website", ""), "domain": domain,
            "category": category, "source_url": "https://www.openstreetmap.org/",
        }
        output.append({
            **item, "business_name": name, "business_category": category, "category": category,
            "country": code, "country_code": code, "country_name": country_name,
            "country_verified": True, "country_source": "openstreetmap_overpass_regional_bbox",
            "country_evidence": {"verified": True, "country": code, "country_code": code,
                                 "country_name": country_name, "source": "openstreetmap_overpass_regional_bbox"},
            "city": locality, "state": osm_metadata["state"], "postal_code": osm_metadata["postal_code"],
            "source": "osm_nominatim_verified", "discovery_source": "openstreetmap_overpass_regional_bbox",
            "osm_metadata_verified": True, "osm_metadata": osm_metadata,
            "website": item.get("website", ""), "public_business_address": address,
            "public_email_evidence": True, "email_mx_verified": True,
            "public_business_phone": "", "public_contact_page_evidence": "contact" in str(item.get("email_source_url", "")).lower(),
            "subscriber_type": "", "consent_evidence": {},
        })
    print(f"[OVERPASS FALLBACK] {code} {city} {category}: {len(output)} official-site MX-verified candidate(s); legal gates remain active.")
    return output[:limit]


def discover_osm_b2b_leads(limit: int = 10) -> List[Dict[str, Any]]:
    """Discover real POIs with one policy-compliant Nominatim Search API request per cycle.

    Search rotates real POI categories and cities across approved markets. Nominatim
    verifies only the mapped place/address; official-site contact, MX, subscriber
    type, consent/legitimate-interest and all outreach gates remain independent.
    """
    from datetime import datetime, timezone
    try:
        limit = max(1, min(int(limit), 20))
    except (TypeError, ValueError):
        limit = 10

    # Use ordinary POI search phrases, not search-engine-style keyword strings.
    # One request per workflow cycle respects the public Nominatim usage policy.
    # Five-country B2B niche rotation. One Nominatim request per cycle respects
    # the public service rate limit; workflow run number advances the rotation.
    markets = OSM_MARKET_ROTATION
    try:
        run_number = int(os.getenv("GITHUB_RUN_NUMBER", "0") or 0)
    except (TypeError, ValueError):
        run_number = 0
    code, country_name, city, category = markets[run_number % len(markets)]
    category_terms = {
        "amenity=dentist": "dentist",
        "office=lawyer": "law firm",
        "amenity=clinic": "medical clinic",
        "craft=hvac": "HVAC contractor",
        "craft=roofer": "roofing contractor",
    }
    search_term = category_terms.get(category, category.replace("=", " "))
    # Nominatim free-form search expects human-readable place/category phrases,
    # not raw OSM tag syntax such as "amenity=dentist".
    query = f"{search_term}, {city}, {country_name}"
    params = urllib.parse.urlencode({
        "q": query, "countrycodes": code.lower(), "format": "jsonv2",
        "addressdetails": 1, "extratags": 1, "namedetails": 1,
        "limit": min(50, max(10, limit * 5)),
    })
    request = urllib.request.Request(
        "https://nominatim.openstreetmap.org/search?" + params,
        headers={
            "User-Agent": "UmmehibaLeadResearch/1.0 (business discovery; https://ummehiba-agency-hq.vercel.app/)",
            "Accept": "application/json",
            "Accept-Language": "en",
            "From": "ummehiba290@gmail.com",
        },
    )
    try:
        with safe_urlopen(request, timeout=25) as response:
            status = getattr(response, "status", 200)
            payload = json.loads(response.read(2_000_000).decode("utf-8", errors="replace"))
        print(f"[NOMINATIM DISCOVERY] {code} {city} category={category!r}: HTTP {status}, "
              f"{len(payload) if isinstance(payload, list) else 'non-list'} mapped result(s).")
    except Exception as exc:
        print(f"[NOMINATIM DISCOVERY] {code} {city} category={category!r} failed "
              f"({type(exc).__name__}); checking the bounded regional Overpass fallback.")
        # A transient Nominatim outage must not erase this cycle's research work.
        # Retry through the separate regional provider; do not repeat Nominatim
        # or weaken any official-site, MX, country, consent, or outreach checks.
        transient = isinstance(exc, (TimeoutError, ConnectionError, OSError, urllib.error.URLError))
        if isinstance(exc, urllib.error.HTTPError):
            transient = exc.code in {408, 425, 429, 500, 502, 503, 504}
        if transient:
            return _regional_overpass_fallback(code, country_name, city, category, limit)
        return []
    if not isinstance(payload, list):
        print("[NOMINATIM DISCOVERY] Unexpected response shape; no candidates accepted.")
        return []
    if not payload:
        print(f"[NOMINATIM DISCOVERY] Empty city result; trying bounded regional Overpass fallback for {city}.")
        return _regional_overpass_fallback(code, country_name, city, category, limit)

    results, seen_domains, seen_emails = [], set(), set()
    for place in payload:
        if len(results) >= limit or not isinstance(place, dict):
            break
        addr = place.get("address") if isinstance(place.get("address"), dict) else {}
        tags = place.get("extratags") if isinstance(place.get("extratags"), dict) else {}
        names = place.get("namedetails") if isinstance(place.get("namedetails"), dict) else {}
        name = str(names.get("name") or place.get("name") or "").strip()
        road = str(addr.get("road") or addr.get("pedestrian") or tags.get("addr:street") or "").strip()
        house = str(addr.get("house_number") or tags.get("addr:housenumber") or "").strip()
        locality = str(addr.get("city") or addr.get("town") or addr.get("village")
                       or addr.get("municipality") or tags.get("addr:city") or "").strip()
        region = str(addr.get("state") or addr.get("region") or tags.get("addr:state") or "").strip()
        postcode = str(addr.get("postcode") or tags.get("addr:postcode") or "").strip()
        osm_phone = str(tags.get("phone") or tags.get("contact:phone") or place.get("phone") or "").strip()
        country_names_to_iso2 = {
            "united states": "US", "united states of america": "US", "usa": "US",
            "united kingdom": "GB", "great britain": "GB", "uk": "GB",
            "canada": "CA", "australia": "AU",
            "united arab emirates": "AE", "uae": "AE",
        }
        raw_country_code = str(addr.get("country_code") or "").strip().upper()
        raw_country_name = str(addr.get("country") or "").strip().casefold()
        mapped_country_code = raw_country_code or country_names_to_iso2.get(raw_country_name, "")
        if mapped_country_code != code or not road or not locality:
            continue
        address = ", ".join(x for x in (
            " ".join(x for x in (house, road) if x), locality, region, postcode, country_name
        ) if x)
        public_address = address
        public_phone = osm_phone
        website = str(tags.get("website") or tags.get("contact:website") or "").strip()
        domain = extract_actual_domain(website)
        if (not name or not website or not domain or domain in seen_domains
                or _is_excluded_directory_result(domain, name, "")):
            continue
        base_url = website if website.startswith(("http://", "https://")) else "https://" + website
        parsed = urllib.parse.urlparse(base_url)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            continue
        seen_domains.add(domain)
        _structured_country, subscriber_type = _country_and_subscriber_type_from_site(base_url)
        evidence = {
            "country": code, "country_name": country_name,
            "source": "openstreetmap_nominatim_search_api_public_business_address",
            "verified_at": datetime.now(timezone.utc).isoformat(),
            "osm_type": str(place.get("osm_type", "")),
            "osm_id": str(place.get("osm_id", "")),
            "public_address": address[:500],
            "query_category": category, "query_city": city,
        }
        for email_source in _email_sources_from_site(base_url):
            email_addr = email_source["email"]
            if (email_addr in seen_emails
                    or not is_business_email_for_domain(email_addr, domain)
                    or not is_valid_email_and_mx(email_addr, check_dns=True)):
                continue
            seen_emails.add(email_addr)
            osm_metadata = {
                "verified": True,
                "provider": "openstreetmap_nominatim",
                "osm_type": str(place.get("osm_type", "")),
                "osm_id": str(place.get("osm_id", "")),
                "country_code": code,
                "country_name": country_name,
                "city": locality,
                "state": region or str(tags.get("addr:state") or "").strip(),
                "postal_code": postcode or str(tags.get("addr:postcode") or "").strip(),
                "street": road or str(tags.get("addr:street") or "").strip(),
                "phone": osm_phone,
                "contact_phone": str(tags.get("contact:phone") or "").strip(),
                "business_name": name[:120],
                "category": str(tags.get("amenity") or tags.get("office") or tags.get("shop") or tags.get("craft") or category or "commercial_business"),
                "website": base_url,
                "domain": domain,
                "address": public_address[:500],
                "phone": public_phone[:60],
                "source_url": "https://www.openstreetmap.org/" + str(place.get("osm_type", "node")) + "/" + str(place.get("osm_id", "")),
            }
            results.append({
                "business_name": name[:120], "source_title": name,
                "business_category": osm_metadata["category"], "category": osm_metadata["category"],
                "domain": domain, "email": email_addr,
                "website": base_url, "country": code, "city": locality,
                "state": region, "postal_code": postcode,
                "source": "osm_nominatim_verified", "discovery_source": "osm_nominatim_verified",
                "osm_metadata_verified": True, "osm_metadata": osm_metadata,
                "source_url": base_url, "source_title": name,
                "email_source_url": email_source["source_url"],
                "email_source_type": email_source["source_type"],
                "public_email_evidence": True,
                "public_contact_page_evidence": email_source["source_type"] == "public_contact_page",
                "email_mx_verified": True, "email_verification_method": "syntax_and_dns_mx",
                "mailbox_existence_confirmed": False,
                "contact_role_relevance": bool(
                    email_source["source_type"] == "public_contact_page"
                    and _is_role_relevant_business_mailbox(email_addr)
                ),
                "country": code, "country_code": code, "country_name": country_name,
                "country_verified": True, "country_source": evidence["source"],
                "country_evidence": {**evidence, "verified": True, "country_code": code}, "country_tld_hint": country_hint_from_domain(domain),
                "country_tld_hint_only": False, "structured_country": code,
                "public_business_address": public_address[:500],
                "postal_address": public_address[:500],
                "public_business_phone": public_phone[:60],
                "phone": public_phone[:60],
                "public_business_address_source_url": (
                    "https://www.openstreetmap.org/" + str(place.get("osm_type", "node"))
                    + "/" + str(place.get("osm_id", ""))
                ),
                "subscriber_type": subscriber_type, "consent_evidence": {},
                "contact_source_evidence": (
                    "PUBLIC_WEBSITE_CONTACT" if email_source["source_type"] == "public_contact_page"
                    else "PUBLIC_WEBSITE"
                ),
                "discovery_source": "openstreetmap_nominatim_search_api",
                "is_verified_b2b": bool(
                    code in {"US", "GB", "CA", "AU", "AE"}
                    and _looks_like_us_commercial_entity(name, category or subscriber_type, "")
                    and email_source["source_type"] == "public_contact_page"
                ),
            })
            break
    print(f"[NOMINATIM DISCOVERY] {code} {city} {category}: official-site public contacts "
          f"with valid MX={len(results)}; compliance gates still apply.")
    return results[:limit]

def refresh_public_country_evidence(
    domain: str,
    known_public_address: str = "",
    known_structured_country: str = "",
) -> Dict[str, Any]:
    """Refresh country evidence from public official-site metadata and/or Nominatim.

    A real public postal address is required. A structured country is accepted only
    when it accompanies that address; otherwise the address is geocoded by Nominatim.
    Search-query and ccTLD hints are never promoted to verified facts.
    """
    host = str(domain or "").strip().lower()
    if not host or any(ch in host for ch in "/\\\\@?#"):
        return {}
    base_url = "https://" + host
    structured_address = _public_postal_address_from_site(base_url)
    html_contact = _public_contact_evidence_from_site(base_url)
    public_address = structured_address or html_contact.get("address", "") or " ".join(str(known_public_address or "").split())
    structured_country, _subscriber_type = _country_and_subscriber_type_from_site(base_url)
    if not structured_address:
        structured_country = ""
    else:
        structured_country = structured_country or str(known_structured_country or "").strip()
    hint = country_hint_from_domain(host)
    if not public_address:
        return {
            "country": "", "country_name": "", "country_verified": False,
            "country_source": "", "country_tld_hint": hint,
            "country_tld_hint_only": bool(hint),
            "country_evidence": {},
            "verification_outcome": "no_public_address",
            "public_business_address": "",
            "public_business_phone": html_contact.get("phone", ""),
            "public_business_address_source_url": html_contact.get("source_url", ""),
            "structured_country": structured_country,
        }
    # Use explicit public structured country when available; otherwise geocode
    # the full public business address through Nominatim.
    result = verify_business_country(
        host, public_address, structured_country=structured_country,
        public_phone=html_contact.get("phone", ""),
        public_footer=bool(html_contact.get("source_url") and not structured_address),
    )
    result["public_business_address"] = public_address[:500]
    result["public_business_phone"] = html_contact.get("phone", "")
    result["public_business_address_source_url"] = html_contact.get("source_url", "")
    result["structured_country"] = structured_country
    return result
