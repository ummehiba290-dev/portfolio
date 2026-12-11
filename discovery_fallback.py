"""Resilient keyless search fallbacks. Search results are hints only; scraper.py verifies
official-site contact evidence, DNS MX, address, country and compliance independently.
"""
from html.parser import HTMLParser
import urllib.parse
import urllib.request

from safe_http import safe_urlopen

_BLOCKED_HOSTS = ("duckduckgo.com", "bing.com", "microsoft.com")


class _SearchResultParser(HTMLParser):
    def __init__(self, provider):
        super().__init__()
        self.provider = provider
        self.results = []
        self._href = ""
        self._text = []
        self._active = False
        self._in_h2 = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        classes = set((attrs.get("class") or "").split())
        if tag.lower() == "h2":
            self._in_h2 = True
        if tag.lower() != "a":
            return
        href = attrs.get("href", "")
        accepted = (
            "result__a" in classes or "result-link" in classes
            or (self.provider == "bing" and self._in_h2)
        )
        if accepted:
            self._href, self._text, self._active = href, [], True

    def handle_data(self, data):
        if self._active:
            self._text.append(data)

    def handle_endtag(self, tag):
        if tag.lower() == "a" and self._active:
            href = self._href
            parsed = urllib.parse.urlparse(href)
            params = urllib.parse.parse_qs(parsed.query)
            target = params.get("uddg", params.get("url", [""]))[0]
            if target:
                href = target
            title = " ".join("".join(self._text).split())
            try:
                host = (urllib.parse.urlparse(href).hostname or "").lower()
            except ValueError:
                host = ""
            if (href.startswith(("http://", "https://")) and title
                    and not any(host == blocked or host.endswith("." + blocked) for blocked in _BLOCKED_HOSTS)):
                self.results.append({"link": href, "title": title, "snippet": ""})
            self._href, self._text, self._active = "", [], False
        if tag.lower() == "h2":
            self._in_h2 = False


def _fetch_results(provider, url, timeout):
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/120 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml",
            "Accept-Language": "en-US,en;q=0.9",
        },
    )
    with safe_urlopen(request, timeout=timeout) as response:
        status = getattr(response, "status", 200)
        final_url = getattr(response, "url", url)
        document = response.read(2_000_000).decode("utf-8", errors="replace")
    lowered = document[:50000].casefold()
    if any(marker in lowered for marker in ("captcha", "unusual traffic", "automated queries", "verify you are human")):
        print(f"[SEARCH FALLBACK] {provider}: challenge page detected (HTTP {status}); rotating provider.")
        return []
    parser = _SearchResultParser(provider)
    parser.feed(document)
    unique, seen = [], set()
    for item in parser.results:
        link = item["link"]
        if link not in seen:
            seen.add(link)
            unique.append(item)
    print(f"[SEARCH FALLBACK] {provider}: HTTP {status}, {len(document)} bytes, {len(unique)} result(s).")
    return unique


def duckduckgo_search_payload(query, timeout=15):
    """Try DDG HTML, DDG Lite, then Bing HTML; never treats snippets as proof."""
    endpoints = (
        ("ddg-html", "https://html.duckduckgo.com/html/?" + urllib.parse.urlencode({"q": query})),
        ("ddg-lite", "https://lite.duckduckgo.com/lite/?" + urllib.parse.urlencode({"q": query})),
        ("bing-html", "https://www.bing.com/search?" + urllib.parse.urlencode({"q": query})),
    )
    failures = []
    for provider, url in endpoints:
        try:
            results = _fetch_results(provider, url, timeout)
            if results:
                return {"organic_results": results, "provider": provider}
        except Exception as exc:
            failures.append(f"{provider}:{type(exc).__name__}")
            print(f"[SEARCH FALLBACK] {provider} unavailable ({type(exc).__name__}); rotating provider.")
    print("[SEARCH FALLBACK] All keyless providers exhausted; " + (", ".join(failures) if failures else "no organic results") + ".")
    return {"organic_results": [], "provider": "none"}
