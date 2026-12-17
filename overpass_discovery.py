"""Zero-cost OpenStreetMap Overpass discovery with independent website/MX checks."""
import json
import re
import urllib.parse
import urllib.request
from html.parser import HTMLParser
from safe_http import safe_urlopen

OVERPASS_MIRRORS = (
    "https://overpass-api.de/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
)
EMAIL_RE = re.compile(r"[A-Z0-9._%+-]+@[A-Z0-9.-]+\\.[A-Z]{2,}", re.I)


def build_overpass_query(bbox=(37.0, -122.5, 38.0, -121.5)):
    south, west, north, east = bbox
    return ('[out:json][timeout:25];('
            f'node["office"~"it|consulting|company|financial|lawyer"]["website"]({south},{west},{north},{east});'
            f'way["office"~"it|consulting|company|financial|lawyer"]["website"]({south},{west},{north},{east});'
            ');out tags center 40;')


def _request_json(url, query, timeout=30):
    data = urllib.parse.urlencode({"data": query}).encode()
    req = urllib.request.Request(url, data=data, headers={
        "User-Agent": "UmmehibaLeadResearch/1.0 (+https://ummehiba290-dev.github.io/portfolio/; contact: ummehiba290@gmail.com)",
        "Accept": "application/json",
        "Content-Type": "application/x-www-form-urlencoded",
    })
    with safe_urlopen(req, timeout=timeout) as response:
        payload = json.loads(response.read(4_000_000).decode("utf-8", "replace"))
    if not isinstance(payload, dict) or not isinstance(payload.get("elements"), list):
        raise ValueError("invalid Overpass response")
    return payload["elements"]


def fetch_overpass_elements(query=None, mirrors=OVERPASS_MIRRORS, timeout=30):
    """Try mirrors in order; return [] after all network, timeout, or parse failures."""
    query = query or build_overpass_query()
    for mirror in mirrors:
        try:
            elements = _request_json(mirror, query, timeout=timeout)
            print(f"[OVERPASS] {mirror}: {len(elements)} element(s).")
            return elements
        except Exception as exc:
            print(f"[OVERPASS] Mirror unavailable ({type(exc).__name__}); rotating.")
    return []


def parse_overpass_elements(elements):
    """Map OSM website and address tags; postal_verified requires street and postcode/city."""
    results, seen = [], set()
    for element in elements or []:
        if not isinstance(element, dict):
            continue
        tags = element.get("tags") if isinstance(element.get("tags"), dict) else {}
        website = str(tags.get("website") or tags.get("contact:website") or "").strip()
        if not website:
            continue
        if not website.startswith(("https://", "http://")):
            website = "https://" + website
        parsed = urllib.parse.urlparse(website)
        domain = (parsed.hostname or "").lower().removeprefix("www.")
        if not domain or domain in seen:
            continue
        seen.add(domain)
        street = str(tags.get("addr:street") or "").strip()
        city = str(tags.get("addr:city") or "").strip()
        state = str(tags.get("addr:state") or "").strip()
        postcode = str(tags.get("addr:postcode") or "").strip()
        address = ", ".join(v for v in (street, city, state, postcode) if v)
        results.append({
            "domain": domain, "website": website,
            "postal_address": {"street": street, "city": city, "state": state, "postcode": postcode},
            "public_business_address": address,
            "postal_verified": bool(street and (postcode or city)),
            "source": "openstreetmap_overpass_website_tag",
            "osm_type": element.get("type", ""),
            "osm_id": str(element.get("id", "")),
            "business_name": str(tags.get("name") or domain)[:120],
            "business_category": str(tags.get("office") or ""),
        })
    return results


class _EmailParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
    def handle_data(self, data):
        self.parts.append(data)


def enrich_overpass_candidates(candidates, limit=10, timeout=8):
    """Fetch only listed official sites; accept same-domain public emails with DNS MX."""
    output, seen = [], set()
    for item in candidates:
        if len(output) >= limit:
            break
        domain = item["domain"]
        for path in ("", "/contact", "/contact-us"):
            url = urllib.parse.urljoin(item["website"].rstrip("/") + "/", path.lstrip("/"))
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "UmmehibaLeadResearch/1.0"})
                with safe_urlopen(req, timeout=timeout) as response:
                    page = response.read(500_000).decode("utf-8", "ignore")
                parser = _EmailParser()
                parser.feed(page)
                text = " ".join(parser.parts) + " " + page
                for email in EMAIL_RE.findall(text):
                    email = email.lower().strip(".,;:()[]{}<>")
                    mailbox_domain = email.rsplit("@", 1)[-1]
                    if mailbox_domain != domain or email in seen:
                        continue
                    try:
                        import dns.resolver
                        answers = dns.resolver.resolve(mailbox_domain, "MX", lifetime=4)
                        if not answers:
                            continue
                    except Exception:
                        continue
                    seen.add(email)
                    record = dict(item)
                    record.update({
                        "email": email, "email_mx_verified": True, "mx_verified": True,
                        "email_verification_method": "syntax_and_dns_mx",
                        "public_email_evidence": True, "email_source_url": url,
                        "email_source_type": "public_contact_page" if "contact" in path else "public_website",
                        "contact_source_evidence": "PUBLIC_WEBSITE_CONTACT" if "contact" in path else "PUBLIC_WEBSITE",
                        "mailbox_existence_confirmed": False,
                        "is_verified_b2b": False,
                    })
                    output.append(record)
                    break
                if len(output) >= limit or any(x["domain"] == domain for x in output):
                    break
            except Exception:
                continue
    return output


def discover_overpass_b2b_leads(limit=10, bbox=(37.0, -122.5, 38.0, -121.5)):
    candidates = parse_overpass_elements(fetch_overpass_elements(build_overpass_query(bbox)))
    return enrich_overpass_candidates(candidates, limit=limit)
