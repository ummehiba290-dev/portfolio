"""Conservative country evidence for public B2B lead research.

A ccTLD is only a hint. Verification requires a public business postal address
successfully geocoded by Nominatim. Transient failures are never cached as facts.
"""
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

from safe_http import safe_urlopen

TLD_COUNTRY_HINTS = {
    ".co.uk": "GB", ".org.uk": "GB", ".ac.uk": "GB", ".uk": "GB",
    ".com.au": "AU", ".net.au": "AU", ".org.au": "AU", ".au": "AU",
    ".ca": "CA", ".ae": "AE", ".de": "DE", ".fr": "FR",
    ".sg": "SG", ".sa": "SA", ".nz": "NZ", ".us": "US",
}
CACHE_FILE = os.getenv("OSM_COUNTRY_CACHE_FILE", "country_cache.json")
_CACHE = {}
_LAST_REQUEST_AT = None
_LAST_GEOCODE_OUTCOME = "not_attempted"
MIN_REQUEST_INTERVAL_SECONDS = 15.1
REQUEST_TIMEOUT_SECONDS = 12
MAX_LOOKUP_ATTEMPTS = 2
_RETRYABLE_HTTP = {429, 500, 502, 503, 504}
_COUNTRY_NAMES = {
    "US": "United States", "GB": "United Kingdom", "AU": "Australia",
    "CA": "Canada", "AE": "United Arab Emirates", "DE": "Germany",
    "FR": "France", "SG": "Singapore", "SA": "Saudi Arabia",
    "NZ": "New Zealand", "PK": "Pakistan",
}


def _load_persistent_cache():
    try:
        with open(CACHE_FILE, "r", encoding="utf-8") as handle:
            data = json.load(handle)
        if isinstance(data, dict):
            for key, value in data.items():
                if not isinstance(key, str):
                    continue
                # Backward compatibility with the former [ISO, country name] cache.
                if isinstance(value, list) and len(value) == 2:
                    code, name = str(value[0]).upper(), str(value[1])
                    if code in _COUNTRY_NAMES and name:
                        _CACHE[key] = {"country": code, "country_name": name,
                                       "source": "openstreetmap_nominatim_business_address",
                                       "verified_at": ""}
                elif isinstance(value, dict):
                    code = str(value.get("country", "")).upper()
                    name = str(value.get("country_name", ""))
                    if code in _COUNTRY_NAMES and name and value.get("source") == "openstreetmap_nominatim_business_address":
                        _CACHE[key] = dict(value)
    except (OSError, ValueError, TypeError):
        pass


def _save_persistent_cache():
    temporary = CACHE_FILE + ".tmp"
    try:
        with open(temporary, "w", encoding="utf-8") as handle:
            json.dump(_CACHE, handle, ensure_ascii=False)
        os.replace(temporary, CACHE_FILE)
    except OSError as exc:
        print(f"[COUNTRY VERIFY] Persistent cache could not be saved ({type(exc).__name__}).")


_load_persistent_cache()


def country_hint_from_domain(domain: str) -> str:
    """Return a ccTLD hint; never treat it as verification."""
    host = str(domain or "").strip().lower().rstrip(".")
    for suffix, code in sorted(TLD_COUNTRY_HINTS.items(), key=lambda item: -len(item[0])):
        if host.endswith(suffix):
            return code
    return ""


def country_hint_from_search_query(query: str) -> str:
    """Return a market hint from an explicit search phrase; never verification."""
    value = " ".join(str(query or "").casefold().replace(",", " ").split())
    hints = (
        (("united states", " usa ", " us businesses", " us companies"), "US"),
        (("united kingdom", " uk businesses", " uk companies", " britain"), "GB"),
        (("canada", "canadian"), "CA"),
        (("australia", " australian businesses"), "AU"),
        (("united arab emirates", " uae ", " dubai ", " abu dhabi "), "AE"),
    )
    padded = f" {value} "
    for phrases, code in hints:
        if any(phrase in padded for phrase in phrases):
            return code
    tokens = set(re.findall(r"[a-z0-9]+", value))
    code_aliases = {"us": "US", "gb": "GB", "uk": "GB", "ca": "CA", "au": "AU", "ae": "AE"}
    return next((code_aliases[token] for token in ("us", "gb", "uk", "ca", "au", "ae") if token in tokens), "")


def public_postal_address_from_jsonld(page: str) -> str:
    """Extract a public Organization/LocalBusiness PostalAddress from JSON-LD."""
    scripts = re.findall(
        r"<script\b[^>]*type=[\"']application/ld\+json[\"'][^>]*>(.*?)</script\s*>",
        str(page or ""), flags=re.I | re.S,
    )
    found = []

    def walk(value):
        if isinstance(value, dict):
            address = value.get("address")
            if isinstance(address, dict):
                fields = []
                for key in ("streetAddress", "addressLocality", "addressRegion", "postalCode", "addressCountry"):
                    item = address.get(key)
                    if isinstance(item, dict):
                        item = item.get("name") or item.get("@id") or ""
                    if isinstance(item, str) and item.strip():
                        fields.append(item.strip())
                if len(fields) >= 2:
                    found.append(", ".join(fields))
            for child in value.values():
                walk(child)
        elif isinstance(value, list):
            for child in value:
                walk(child)

    for script in scripts:
        try:
            walk(json.loads(script))
        except (ValueError, TypeError):
            continue
    return found[0][:500] if found else ""



_US_STATE_CODES = {
    "AL","AK","AZ","AR","CA","CO","CT","DE","FL","GA","HI","ID","IL","IN","IA",
    "KS","KY","LA","ME","MD","MA","MI","MN","MS","MO","MT","NE","NV","NH","NJ",
    "NM","NY","NC","ND","OH","OK","OR","PA","RI","SC","SD","TN","TX","UT","VT",
    "VA","WA","WV","WI","WY","DC",
}
_US_STATE_NAMES = {
    "alabama":"AL","alaska":"AK","arizona":"AZ","arkansas":"AR","california":"CA",
    "colorado":"CO","connecticut":"CT","delaware":"DE","florida":"FL","georgia":"GA",
    "hawaii":"HI","idaho":"ID","illinois":"IL","indiana":"IN","iowa":"IA","kansas":"KS",
    "kentucky":"KY","louisiana":"LA","maine":"ME","maryland":"MD","massachusetts":"MA",
    "michigan":"MI","minnesota":"MN","mississippi":"MS","missouri":"MO","montana":"MT",
    "nebraska":"NE","nevada":"NV","new hampshire":"NH","new jersey":"NJ","new mexico":"NM",
    "new york":"NY","north carolina":"NC","north dakota":"ND","ohio":"OH","oklahoma":"OK",
    "oregon":"OR","pennsylvania":"PA","rhode island":"RI","south carolina":"SC",
    "south dakota":"SD","tennessee":"TN","texas":"TX","utah":"UT","vermont":"VT",
    "virginia":"VA","washington":"WA","west virginia":"WV","wisconsin":"WI",
    "wyoming":"WY","district of columbia":"DC",
}


def infer_country_from_verified_public_footer(address: str, phone: str = "") -> tuple[str, str]:
    """Infer country only from correlated public postal and phone signals."""
    address_text = " ".join(str(address or "").split())
    phone_text = " ".join(str(phone or "").split())
    folded = address_text.casefold()
    explicit = {
        "united states": ("US", "United States"),
        "united states of america": ("US", "United States"),
        "usa": ("US", "United States"),
        "united kingdom": ("GB", "United Kingdom"),
        "great britain": ("GB", "United Kingdom"),
        "uk": ("GB", "United Kingdom"),
    }
    for marker, result in explicit.items():
        if re.search(rf"(?<![a-z]){re.escape(marker)}(?![a-z])", folded):
            return result
    uk_postcode = re.search(
        r"\b(?:GIR\s?0AA|(?:[A-Z]{1,2}\d[A-Z\d]?\s?\d[ABD-HJLNP-UW-Z]{2}))\b",
        address_text, re.I,
    )
    if phone_text.startswith("+44") and uk_postcode:
        return "GB", "United Kingdom"
    phone_digits = re.sub(r"\D", "", phone_text)
    state_pattern = r"\b(" + "|".join(sorted(_US_STATE_CODES)) + r")\s+\d{5}(?:-\d{4})?\b"
    has_state_zip = bool(re.search(state_pattern, address_text, re.I))
    if not has_state_zip:
        for state_name in _US_STATE_NAMES:
            if re.search(rf"\b{re.escape(state_name)}\s+\d{{5}}(?:-\d{{4}})?\b", folded):
                has_state_zip = True
                break
    has_valid_national_number = (
        len(phone_digits) == 11 and phone_digits.startswith("1")
        and phone_digits[1] in "23456789" and phone_digits[4] in "23456789"
    ) or (
        len(phone_digits) == 10
        and phone_digits[0] in "23456789" and phone_digits[3] in "23456789"
        and has_state_zip
    )
    has_us_phone = (phone_text.startswith("+1") and has_valid_national_number) or has_valid_national_number
    if has_us_phone and has_state_zip:
        return "US", "United States"
    return "", ""

def geocode_business_country(address: str) -> tuple[str, str]:
    """Return verified ISO country/name; retry transient errors and cache only facts."""
    global _LAST_REQUEST_AT, _LAST_GEOCODE_OUTCOME
    _LAST_GEOCODE_OUTCOME = "not_attempted"
    query = " ".join(str(address or "").split())
    if len(query) < 8:
        _LAST_GEOCODE_OUTCOME = "no_public_address"
        return "", ""
    cache_key = query.casefold()
    cached = _CACHE.get(cache_key)
    if isinstance(cached, dict):
        return str(cached.get("country", "")), str(cached.get("country_name", ""))

    params = urllib.parse.urlencode({"q": query, "format": "jsonv2", "addressdetails": 1, "limit": 1})
    request = urllib.request.Request(
        "https://nominatim.openstreetmap.org/search?" + params,
        headers={"User-Agent": "UmmehibaLeadResearch/1.0 (+https://ummehiba290-dev.github.io/portfolio/)"},
    )
    for attempt in range(MAX_LOOKUP_ATTEMPTS):
        if _LAST_REQUEST_AT is not None:
            wait = MIN_REQUEST_INTERVAL_SECONDS - (time.monotonic() - _LAST_REQUEST_AT)
            if wait > 0:
                time.sleep(wait)
        _LAST_REQUEST_AT = time.monotonic()
        try:
            with safe_urlopen(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
                payload = json.loads(response.read(200000).decode("utf-8", errors="ignore"))
            details = payload[0].get("address") if isinstance(payload, list) and payload and isinstance(payload[0], dict) else {}
            details = details if isinstance(details, dict) else {}
            code = str(details.get("country_code") or "").strip().upper()
            name = str(details.get("country") or "").strip()
            if code in _COUNTRY_NAMES and name:
                _LAST_GEOCODE_OUTCOME = "verified"
                evidence = {
                    "country": code,
                    "country_name": name,
                    "source": "openstreetmap_nominatim_business_address",
                    "verified_at": datetime.now(timezone.utc).isoformat(),
                    "address_query": query[:500],
                }
                _CACHE[cache_key] = evidence
                _save_persistent_cache()
                return code, name
            # A valid empty response is not proof; retry next cycle rather than
            # persisting a negative result that could conceal a transient miss.
            _LAST_GEOCODE_OUTCOME = "definitive_failure"
            print("[COUNTRY VERIFY] Nominatim returned no verifiable country; lead remains pending.")
            return "", ""
        except urllib.error.HTTPError as exc:
            retryable = exc.code in _RETRYABLE_HTTP
            print(f"[COUNTRY VERIFY] Nominatim HTTP {exc.code} (attempt {attempt + 1}/{MAX_LOOKUP_ATTEMPTS}).")
            if not retryable or attempt + 1 >= MAX_LOOKUP_ATTEMPTS:
                _LAST_GEOCODE_OUTCOME = "transient_error" if retryable else "definitive_failure"
                return "", ""
        except (TimeoutError, urllib.error.URLError, OSError, ValueError) as exc:
            print(f"[COUNTRY VERIFY] Nominatim transient failure ({type(exc).__name__}, attempt {attempt + 1}/{MAX_LOOKUP_ATTEMPTS}).")
            if attempt + 1 >= MAX_LOOKUP_ATTEMPTS:
                _LAST_GEOCODE_OUTCOME = "transient_error"
                return "", ""
    return "", ""


def verify_business_country(domain: str, public_address: str, structured_country: str = "", public_phone: str = "", public_footer: bool = False) -> dict:
    """Use an explicit country in the site's public Schema.org address, then geocode as fallback.

    ccTLD and search-query hints remain hints only and are never promoted to verified facts.
    """
    hint = country_hint_from_domain(domain)
    code, name, evidence, source = "", "", {}, ""
    if public_address and structured_country:
        raw = " ".join(str(structured_country).strip().casefold().replace("_", " ").split())
        aliases = {
            "us": "US", "usa": "US", "united states": "US", "united states of america": "US",
            "gb": "GB", "uk": "GB", "united kingdom": "GB", "great britain": "GB",
            "ca": "CA", "canada": "CA", "au": "AU", "australia": "AU",
            "ae": "AE", "uae": "AE", "united arab emirates": "AE",
            "de": "DE", "germany": "DE", "fr": "FR", "france": "FR",
            "sg": "SG", "singapore": "SG", "sa": "SA", "saudi arabia": "SA",
            "nz": "NZ", "new zealand": "NZ", "pk": "PK", "pakistan": "PK",
        }
        code = aliases.get(raw, "")
        name = _COUNTRY_NAMES.get(code, "")
        if code and name:
            source = "schema_org_public_business_address"
            evidence = {
                "country": code,
                "country_name": name,
                "source": source,
                "verified_at": datetime.now(timezone.utc).isoformat(),
                "public_address": " ".join(str(public_address).split())[:500],
            }
    if not code:
        code, name = geocode_business_country(public_address)
        evidence = _CACHE.get(" ".join(str(public_address or "").split()).casefold(), {})
        source = "openstreetmap_nominatim_business_address" if code else ""
    if not code and public_address and public_phone:
        # Local fallback avoids another network call after a Nominatim timeout.
        # It requires a US state+ZIP and a correlated +1 business phone.
        code, name = infer_country_from_verified_public_footer(public_address, public_phone)
        if code:
            source = "verified_us_state_zip_phone" if code == "US" else "verified_public_footer_address_phone"
            evidence = {
                "country": code,
                "country_name": name,
                "source": source,
                "verified_at": datetime.now(timezone.utc).isoformat(),
                "public_address": " ".join(str(public_address).split())[:500],
                "public_phone": " ".join(str(public_phone).split())[:60],
            }
    return {
        "country": code,
        "country_name": name,
        "verification_outcome": "verified" if code else (_LAST_GEOCODE_OUTCOME if public_address else "no_public_address"),
        "country_verified": bool(code),
        "country_source": source,
        "country_tld_hint": hint,
        "country_tld_hint_only": bool(hint and not code),
        "country_evidence": dict(evidence) if code and isinstance(evidence, dict) else {},
    }
