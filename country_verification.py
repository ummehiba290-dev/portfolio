"""Conservative country evidence for public B2B lead research.

A ccTLD is recorded only as a hint. A country is returned as verified only
when a public business postal address can be geocoded by OpenStreetMap.
"""
import json
import os
import re
import time
import urllib.parse
import urllib.request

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


def _load_persistent_cache():
    try:
        with open(CACHE_FILE, "r", encoding="utf-8") as handle:
            data = json.load(handle)
        if isinstance(data, dict):
            for key, value in data.items():
                if isinstance(key, str) and isinstance(value, list) and len(value) == 2:
                    _CACHE[key] = (str(value[0]), str(value[1]))
    except (OSError, ValueError, TypeError):
        pass


def _save_persistent_cache():
    temporary = CACHE_FILE + ".tmp"
    try:
        with open(temporary, "w", encoding="utf-8") as handle:
            json.dump({key: list(value) for key, value in _CACHE.items()}, handle, ensure_ascii=False)
        os.replace(temporary, CACHE_FILE)
    except OSError as exc:
        print(f"[COUNTRY VERIFY] Persistent cache could not be saved ({type(exc).__name__}).")


_load_persistent_cache()
_COUNTRY_NAMES = {
    "US": "United States", "GB": "United Kingdom", "AU": "Australia",
    "CA": "Canada", "AE": "United Arab Emirates", "DE": "Germany",
    "FR": "France", "SG": "Singapore", "SA": "Saudi Arabia",
    "NZ": "New Zealand", "PK": "Pakistan",
}


def country_hint_from_domain(domain: str) -> str:
    """Return a ccTLD hint; this value must never be treated as verification."""
    host = str(domain or "").strip().lower().rstrip(".")
    for suffix, code in sorted(TLD_COUNTRY_HINTS.items(), key=lambda item: -len(item[0])):
        if host.endswith(suffix):
            return code
    return ""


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


def geocode_business_country(address: str) -> tuple[str, str]:
    """Return ISO country code and display name from Nominatim, or empty values."""
    global _LAST_REQUEST_AT
    query = " ".join(str(address or "").split())
    if len(query) < 8:
        return "", ""
    cache_key = query.casefold()
    if cache_key in _CACHE:
        return _CACHE[cache_key]
    # Public Nominatim policy limits regularly scheduled jobs to 4 requests/minute.
    # Enforce one request every 15.1 seconds; workflow concurrency keeps one worker.
    if _LAST_REQUEST_AT is not None:
        wait = 15.1 - (time.monotonic() - _LAST_REQUEST_AT)
        if wait > 0:
            time.sleep(wait)
    params = urllib.parse.urlencode({"q": query, "format": "jsonv2", "addressdetails": 1, "limit": 1})
    request = urllib.request.Request(
        "https://nominatim.openstreetmap.org/search?" + params,
        headers={"User-Agent": "UmmehibaLeadResearch/1.0 (+https://ummehiba290-dev.github.io/portfolio/)"},
    )
    try:
        with safe_urlopen(request, timeout=8) as response:
            payload = json.loads(response.read(200000).decode("utf-8", errors="ignore"))
        _LAST_REQUEST_AT = time.monotonic()
        if isinstance(payload, list) and payload and isinstance(payload[0], dict):
            details = payload[0].get("address") or {}
            code = str(details.get("country_code") or "").strip().upper()
            name = str(details.get("country") or "").strip()
            result = (code, name) if code in _COUNTRY_NAMES else ("", "")
        else:
            result = ("", "")
    except Exception as exc:
        print(f"[COUNTRY VERIFY] OpenStreetMap lookup unavailable ({type(exc).__name__}); country remains unverified.")
        result = ("", "")
    _CACHE[cache_key] = result
    _save_persistent_cache()
    return result


def verify_business_country(domain: str, public_address: str) -> dict:
    """Separate weak TLD hint from address-geocoded country evidence."""
    hint = country_hint_from_domain(domain)
    code, name = geocode_business_country(public_address)
    return {
        "country": code,
        "country_name": name,
        "country_verified": bool(code),
        "country_source": "openstreetmap_nominatim_business_address" if code else "",
        "country_tld_hint": hint,
        "country_tld_hint_only": bool(hint and not code),
    }
