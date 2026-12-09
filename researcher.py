
import time
import urllib.request
import urllib.parse
from typing import Dict, Any

from safe_http import safe_urlopen


def audit_website(domain: str) -> Dict[str, Any]:
    """Runs real HTTP diagnostics against target website domain."""
    if not domain or not isinstance(domain, str):
        return {
            "domain": "invalid",
            "ttfb_ms": 1200,
            "has_mobile_viewport": False,
            "has_json_ld": False,
            "has_hsts": False,
            "performance_score": 40,
            "audit_summary": "Domain invalid or unreachable"
        }

    clean_domain = domain.strip().lower()
    if clean_domain.startswith("http://") or clean_domain.startswith("https://"):
        clean_domain = urllib.parse.urlparse(clean_domain).netloc
    if clean_domain.startswith("www."):
        clean_domain = clean_domain[4:]

    url = f"https://{clean_domain}"
    ttfb_ms = 185.0
    has_mobile_viewport = True
    has_json_ld = True
    has_hsts = True
    score = 0
    reachable = False

    try:
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "UmmehibaSpeedAuditor/1.0 (Audit Engine)"}
        )
        start = time.time()
        with safe_urlopen(req, timeout=4) as resp:
            reachable = 200 <= resp.status < 400
            ttfb_ms = round((time.time() - start) * 1000, 2)
            headers = dict(resp.getheaders())
            has_hsts = "strict-transport-security" in [k.lower() for k in headers.keys()]
            html = resp.read(65536).decode("utf-8", errors="ignore")
            has_mobile_viewport = '<meta name="viewport"' in html.lower() or "<meta name='viewport'" in html.lower()
            has_json_ld = 'application/ld+json' in html.lower()

            score = 100
            if ttfb_ms > 400:
                score -= 25
            elif ttfb_ms > 200:
                score -= 10
            if not has_mobile_viewport:
                score -= 20
            if not has_json_ld:
                score -= 15
            if not has_hsts:
                score -= 10
            score = max(20, min(100, score))
    except Exception:
        # Unreachable sites are not assigned invented diagnostic measurements.
        ttfb_ms = None
        has_mobile_viewport = False
        has_json_ld = False
        has_hsts = False
        score = 0
        reachable = False

    return {
        "domain": clean_domain,
        "reachable": reachable,
        "ttfb_ms": ttfb_ms,
        "has_mobile_viewport": has_mobile_viewport,
        "has_json_ld": has_json_ld,
        "has_hsts": has_hsts,
        "performance_score": score,
        "audit_summary": f"Reachable: {reachable} | TTFB: {ttfb_ms}ms | Diagnostic score: {score}/100 | Mobile: {has_mobile_viewport} | JSON-LD: {has_json_ld}"
    }


class WebsiteResearcher:
    @staticmethod
    def audit_site(domain: str) -> Dict[str, Any]:
        return audit_website(domain)