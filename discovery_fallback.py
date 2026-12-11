"""Keyless DuckDuckGo HTML fallback. Results are hints only; scraper.py performs
official-site, public email, DNS MX, address, country and compliance verification.
"""
from html.parser import HTMLParser
import urllib.parse
import urllib.request

from safe_http import safe_urlopen


class _DDGResultParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.results = []
        self._href = ""
        self._text = []
        self._active = False

    def handle_starttag(self, tag, attrs):
        if tag.lower() != "a":
            return
        attrs = dict(attrs)
        classes = set((attrs.get("class") or "").split())
        href = attrs.get("href", "")
        if "result__a" in classes or ("duckduckgo.com/l/" in href and "uddg=" in href):
            self._href = href
            self._text = []
            self._active = True

    def handle_data(self, data):
        if self._active:
            self._text.append(data)

    def handle_endtag(self, tag):
        if tag.lower() == "a" and self._active:
            href = self._href
            parsed = urllib.parse.urlparse(href)
            target = urllib.parse.parse_qs(parsed.query).get("uddg", [""])[0]
            if target:
                href = target
            title = " ".join("".join(self._text).split())
            if href.startswith(("http://", "https://")) and title:
                self.results.append({"link": href, "title": title, "snippet": ""})
            self._href, self._text, self._active = "", [], False


def duckduckgo_search_payload(query, timeout=15):
    """Return normalized organic-style results; snippets are never verification."""
    url = "https://html.duckduckgo.com/html/?" + urllib.parse.urlencode({"q": query})
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (compatible; UmmehibaLeadResearch/1.0)",
            "Accept": "text/html,application/xhtml+xml",
        },
    )
    try:
        with safe_urlopen(request, timeout=timeout) as response:
            document = response.read(2_000_000).decode("utf-8", errors="replace")
        parser = _DDGResultParser()
        parser.feed(document)
        print(f"[DDG FALLBACK] Parsed {len(parser.results)} public search result(s).")
        return {"organic_results": parser.results}
    except Exception as exc:
        print(f"[DDG FALLBACK] HTML search unavailable ({type(exc).__name__}); no unverified leads returned.")
        return {"organic_results": []}
