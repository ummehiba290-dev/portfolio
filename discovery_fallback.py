"""Keyless provider rotation. Search results are hints only; scraper.py verifies all evidence."""
from html.parser import HTMLParser
import urllib.parse
import urllib.request
from safe_http import safe_urlopen

_BLOCKED=("duckduckgo.com","bing.com","microsoft.com")
class _Parser(HTMLParser):
    def __init__(self, provider):
        super().__init__(); self.provider=provider; self.results=[]; self.href=""; self.text=[]; self.active=False; self.h2=False
    def handle_starttag(self, tag, attrs):
        attrs=dict(attrs); classes=set((attrs.get("class") or "").split())
        if tag.lower()=="h2": self.h2=True
        if tag.lower()=="a" and ("result__a" in classes or "result-link" in classes or (self.provider=="bing" and self.h2)):
            self.href=attrs.get("href",""); self.text=[]; self.active=True
    def handle_data(self,data):
        if self.active: self.text.append(data)
    def handle_endtag(self,tag):
        if tag.lower()=="a" and self.active:
            href=self.href; parsed=urllib.parse.urlparse(href); params=urllib.parse.parse_qs(parsed.query)
            href=params.get("uddg",params.get("url",[""]))[0] or href
            title=" ".join("".join(self.text).split()); host=(urllib.parse.urlparse(href).hostname or "").lower()
            if href.startswith(("http://","https://")) and title and not any(host==x or host.endswith("."+x) for x in _BLOCKED):
                self.results.append({"link":href,"title":title,"snippet":""})
            self.href=""; self.text=[]; self.active=False
        if tag.lower()=="h2": self.h2=False

def _fetch(provider,url,timeout):
    request=urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/120 Safari/537.36","Accept":"text/html,application/xhtml+xml","Accept-Language":"en-US,en;q=0.9"})
    with safe_urlopen(request,timeout=timeout) as response:
        status=getattr(response,"status",200); document=response.read(2_000_000).decode("utf-8",errors="replace")
    lower=document[:50000].casefold()
    if any(x in lower for x in ("captcha","unusual traffic","automated queries","verify you are human")):
        print(f"[SEARCH FALLBACK] {provider}: challenge page detected (HTTP {status}); rotating."); return []
    parser=_Parser(provider); parser.feed(document); unique=[]; seen=set()
    for item in parser.results:
        if item["link"] not in seen: seen.add(item["link"]); unique.append(item)
    print(f"[SEARCH FALLBACK] {provider}: HTTP {status}, {len(document)} bytes, {len(unique)} result(s).")
    return unique

def duckduckgo_search_payload(query, timeout=15):
    """Try DDG HTML, DDG Lite, then Bing HTML. Snippets never prove eligibility."""
    endpoints=[
        ("ddg-html","https://html.duckduckgo.com/html/?"+urllib.parse.urlencode({"q":query})),
        ("ddg-lite","https://lite.duckduckgo.com/lite/?"+urllib.parse.urlencode({"q":query})),
        ("bing-html","https://www.bing.com/search?"+urllib.parse.urlencode({"q":query})),
    ]
    failures=[]
    for provider,url in endpoints:
        try:
            results=_fetch(provider,url,timeout)
            if results: return {"organic_results":results,"provider":provider}
        except Exception as exc:
            failures.append(f"{provider}:{type(exc).__name__}")
            print(f"[SEARCH FALLBACK] {provider} unavailable ({type(exc).__name__}); rotating.")
    print("[SEARCH FALLBACK] All keyless providers exhausted; "+(", ".join(failures) if failures else "no organic results")+".")
    return {"organic_results":[],"provider":"none"}
