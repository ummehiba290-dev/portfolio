import html
import os
import re
import urllib.parse
import urllib.request
import json
import time
from html.parser import HTMLParser
from typing import List, Dict, Any

from safe_http import safe_urlopen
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
MAX_SEARCH_QUERIES = 1
MAX_DOMAIN_CANDIDATES = 12
EXCLUDED_DIRECTORY_DOMAINS = {"tradeindia.com","f6s.com","educba.com","yelp.com","yellowpages.com","crunchbase.com","clutch.co","goodfirms.co","designrush.com","upcity.com","sortlist.com","g2.com","capterra.com","trustpilot.com","glassdoor.com","indeed.com","linkedin.com","facebook.com","instagram.com","wikipedia.org","zoominfo.com","apollo.io","kompass.com","thomasnet.com","hotfrog.com"}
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
    request = urllib.request.Request(url, headers={"User-Agent": "UmmehibaLeadResearch/1.0 (+https://ummehiba290-dev.github.io/portfolio/)"})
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
    """Recognise public functional inboxes relevant to technical/business outreach."""
    if not isinstance(address, str) or "@" not in address:
        return False
    local = address.rsplit("@", 1)[0].split("+", 1)[0].casefold()
    local = re.sub(r"[._-]+", "", local)
    relevant_mailboxes = {
        "it", "technology", "tech", "digital", "web", "webmaster",
        "security", "cybersecurity", "infosec", "digitalteam", "operations", "business",
        "marketing", "ecommerce", "ecommerce",
    }
    return local in relevant_mailboxes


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
    phone_match = re.search(r"(?<!\w)(?:\+\d{1,3}[\s().-]*)?(?:\(?\d{2,5}\)?[\s().-]*){2,5}\d{2,5}(?!\w)", text)
    phone = phone_match.group(0).strip(" .,-")[:60] if phone_match else ""
    street_pattern = re.compile(
        r"\b\d{1,6}\s+[A-Z0-9][A-Z0-9 .,'’/#-]{2,70}\b"
        r"(?:street|st\.?|road|rd\.?|avenue|ave\.?|boulevard|blvd\.?|lane|ln\.?|drive|dr\.?|way|court|ct\.?|close|crescent|high street|parkway|pkwy|place|pl\.?|square|suite|unit)\b",
        re.I,
    )
    candidate = ""
    match = street_pattern.search(text)
    if match:
        candidate = text[max(0, match.start()-10):match.end()+110]
    return {"address": candidate[:500] if len(candidate) >= 12 else "", "phone": phone}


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

def discover_verified_leads(query: str = "small businesses needing web development", limit: int = 10) -> List[Dict[str, Any]]:
    """Discover real public business websites through SerpAPI; never returns fabricated/demo leads."""
    api_key = os.getenv("SERPAPI_API_KEY", "").strip()
    if not api_key:
        print("[LEAD DISCOVERY] SERPAPI_API_KEY missing; no leads fabricated or returned.")
        return []
    try:
        limit = max(1, min(int(limit), 10))
    except (TypeError, ValueError):
        limit = 10
    queries = [q.strip() for q in (query or "").split("||") if q.strip()] or ["small businesses needing web development"]
    queries = queries[:MAX_SEARCH_QUERIES]
    results, seen_domains, seen_emails = [], set(), set()
    for search_query in queries:
        if len(results) >= limit or len(seen_domains) >= MAX_DOMAIN_CANDIDATES:
            break
        params = urllib.parse.urlencode({"engine": "google", "q": search_query, "api_key": api_key, "num": 20})
        request = urllib.request.Request(f"{SEARCH_ENDPOINT}?{params}", headers={"User-Agent": "UmmehibaLeadResearch/1.0"})
        payload = None
        for attempt in range(3):
            try:
                with safe_urlopen(request, timeout=25) as response:
                    payload = json.loads(response.read().decode("utf-8"))
                break
            except Exception as exc:
                status_code = getattr(exc, "code", None)
                retryable = (
                    isinstance(exc, (TimeoutError, ConnectionError))
                    or type(exc).__name__ in {"URLError", "Timeout"}
                    or status_code in {408, 425, 429, 500, 502, 503, 504}
                )
                if retryable and attempt < 2:
                    delay = attempt + 1
                    print(f"[LEAD DISCOVERY] Temporary search-provider failure ({type(exc).__name__}); retry {attempt + 1}/2 after {delay}s.")
                    time.sleep(delay)
                    continue
                print(f"[LEAD DISCOVERY ERROR] Search provider request failed ({type(exc).__name__}); request URL and provider response are redacted.")
                break
        if payload is None:
            continue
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
            # Plain HTML footer/contact addresses must be verified by Nominatim.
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
            for email_source in _email_sources_from_site(base_url):
                address = email_source["email"]
                if (address in seen_emails
                        or not is_business_email_for_domain(address, domain)
                        or not is_valid_email_and_mx(address, check_dns=True)):
                    continue
                seen_emails.add(address)
                results.append({
                    "business_name": item.get("title", domain).split(" - ")[0][:120],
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
                        subscriber_type == "corporate"
                        and country_evidence["country_verified"]
                        and email_source["source_type"] == "public_contact_page"
                    )
                })
                break
    return results[:limit]


def discover_osm_b2b_leads(limit: int = 10) -> List[Dict[str, Any]]:
    """Discover OSM businesses by country area; verify public website email and MX independently."""
    try:
        limit = max(1, min(int(limit), 20))
    except (TypeError, ValueError):
        limit = 10

    endpoints = []
    configured = os.getenv("OSM_OVERPASS_ENDPOINT", "").strip()
    if configured:
        endpoints.append(configured)
    endpoints.extend([
        "https://overpass-api.de/api/interpreter",
        "https://overpass.kumi.systems/api/interpreter",
        "https://overpass.private.coffee/api/interpreter",
    ])
    endpoints = list(dict.fromkeys(endpoints))
    countries = [
        ("US", "United States"), ("GB", "United Kingdom"),
        ("CA", "Canada"), ("AU", "Australia"),
        ("AE", "United Arab Emirates"),
    ]
    office_values = "^(company|lawyer|estate_agent|it)$"
    healthcare_values = "^(clinic|doctor|dentist)$"
    results, seen_domains, seen_emails = [], set(), set()
    request_failures = 0

    for code, country_name in countries:
        if len(results) >= limit:
            break
        # Search businesses inside the OSM country boundary. Do not depend on
        # the uncommon addr:country tag being present on each individual POI.
        query = (
            f'[out:json][timeout:25];area["ISO3166-1"="{code}"][admin_level=2]->.market;'
            '('
            f'nwr["office"~"{office_values}",i](area.market);'
            f'nwr["healthcare"~"{healthcare_values}",i](area.market);'
            ');out center tags;'
        )
        payload = None
        for endpoint in endpoints:
            request = urllib.request.Request(
                endpoint + "?" + urllib.parse.urlencode({"data": query}),
                headers={
                    "User-Agent": "UmmehibaLeadResearch/1.0 (+https://ummehiba290-dev.github.io/portfolio/)",
                    "Accept": "application/json",
                },
            )
            try:
                with safe_urlopen(request, timeout=45) as response:
                    payload = json.loads(response.read(3_000_000).decode("utf-8", errors="ignore"))
                break
            except Exception as exc:
                request_failures += 1
                print(f"[OSM DISCOVERY] Provider {urllib.parse.urlparse(endpoint).netloc} unavailable ({type(exc).__name__}); trying fallback.")
        if payload is None:
            continue

        for element in payload.get("elements", []):
            if len(results) >= limit:
                break
            tags = element.get("tags") if isinstance(element.get("tags"), dict) else {}
            street = " ".join(x for x in (
                str(tags.get("addr:housenumber", "")).strip(),
                str(tags.get("addr:street", "")).strip()
            ) if x)
            city = str(tags.get("addr:city", "")).strip()
            region = str(tags.get("addr:state", "")).strip()
            postcode = str(tags.get("addr:postcode", "")).strip()
            if not street or not (city or postcode):
                continue
            locality = ", ".join(x for x in (city, region, postcode) if x)
            address = ", ".join(x for x in (street, locality, country_name) if x)
            website = str(tags.get("website") or tags.get("contact:website") or "").strip()
            domain = extract_actual_domain(website)
            if (not address or not website or not domain or domain in seen_domains
                    or _is_excluded_directory_result(domain, str(tags.get("name", "")), "")):
                continue
            seen_domains.add(domain)
            base_url = website if website.startswith(("http://", "https://")) else "https://" + website
            try:
                parsed = urllib.parse.urlparse(base_url)
                if parsed.scheme not in {"http", "https"} or not parsed.netloc:
                    continue
            except Exception:
                continue
            _structured_country, subscriber_type = _country_and_subscriber_type_from_site(base_url)
            evidence = {
                "country": code, "country_name": country_name,
                "source": "openstreetmap_overpass_country_area_and_business_address",
                "verified_at": __import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat(),
                "osm_type": str(element.get("type", "")),
                "osm_id": str(element.get("id", "")),
                "public_address": address[:500],
            }
            for email_source in _email_sources_from_site(base_url):
                email_addr = email_source["email"]
                if (email_addr in seen_emails or not is_business_email_for_domain(email_addr, domain)
                        or not is_valid_email_and_mx(email_addr, check_dns=True)):
                    continue
                seen_emails.add(email_addr)
                results.append({
                    "business_name": str(tags.get("name") or domain)[:120],
                    "domain": domain, "email": email_addr,
                    "source_url": base_url, "source_title": str(tags.get("name") or domain),
                    "email_source_url": email_source["source_url"],
                    "email_source_type": email_source["source_type"],
                    "public_email_evidence": True,
                    "public_contact_page_evidence": email_source["source_type"] == "public_contact_page",
                    "email_mx_verified": True,
                    "email_verification_method": "syntax_and_dns_mx",
                    "mailbox_existence_confirmed": False,
                    "contact_role_relevance": bool(email_source["source_type"] == "public_contact_page" and _is_role_relevant_business_mailbox(email_addr)),
                    "country": code, "country_code": code, "country_name": country_name,
                    "country_verified": True, "country_source": evidence["source"],
                    "country_evidence": evidence, "country_tld_hint": country_hint_from_domain(domain),
                    "country_tld_hint_only": False, "structured_country": code,
                    "public_business_address": address[:500],
                    "public_business_address_source_url": "https://www.openstreetmap.org/" + str(element.get("type", "node")) + "/" + str(element.get("id", "")),
                    "subscriber_type": subscriber_type,
                    "consent_evidence": {},
                    "contact_source_evidence": "PUBLIC_WEBSITE_CONTACT" if email_source["source_type"] == "public_contact_page" else "PUBLIC_WEBSITE",
                    "discovery_source": "openstreetmap_overpass",
                    "is_verified_b2b": bool(subscriber_type == "corporate" and email_source["source_type"] == "public_contact_page"),
                })
                break

    if not results and request_failures:
        print(f"[OSM DISCOVERY] All Overpass fallbacks unavailable; provider failures: {request_failures}.")
    print(f"[OSM DISCOVERY] Website-published MX-verified contacts found: {len(results)}.")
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
