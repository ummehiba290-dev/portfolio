from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
PAGES = ("index.html", "dashboard.html", "meeting.html")
ADDRESS = "71-75 Shelton Street, Covent Garden, London, WC2H 9JQ, United Kingdom"


class PublicFrontendAccessibilitySecurityTests(unittest.TestCase):
    def test_all_public_pages_load_shared_accessibility_styles(self):
        for name in PAGES:
            with self.subTest(page=name):
                html = (ROOT / name).read_text(encoding="utf-8")
                self.assertIn('href="./ux-accessibility.css"', html)

    def test_csp_allows_only_required_first_party_and_supabase_origins(self):
        for name in PAGES:
            with self.subTest(page=name):
                html = (ROOT / name).read_text(encoding="utf-8")
                match = re.search(r'<meta http-equiv="Content-Security-Policy" content="([^"]+)"', html)
                self.assertIsNotNone(match)
                policy = match.group(1)
                self.assertIn("default-src 'self'", policy)
                self.assertIn("object-src 'none'", policy)
                self.assertIn("script-src 'self' 'unsafe-inline'", policy)
                self.assertIn("https://miunbukzbfzhjpbtzmxa.supabase.co", policy)
                self.assertIn("frame-src 'none'", policy)

    def test_all_public_pages_have_primary_and_footer_navigation(self):
        for name in PAGES:
            with self.subTest(page=name):
                html = (ROOT / name).read_text(encoding="utf-8")
                self.assertIn('aria-label="Primary navigation"', html)
                self.assertIn('aria-label="Footer navigation"', html)
                self.assertIn('href="./dashboard.html"', html)
                self.assertIn('href="./meeting.html"', html)

    def test_registered_office_is_preserved_on_every_page(self):
        for name in PAGES:
            with self.subTest(page=name):
                self.assertIn(ADDRESS, (ROOT / name).read_text(encoding="utf-8"))

    def test_shared_css_enforces_touch_targets_focus_and_breakpoints(self):
        css = (ROOT / "ux-accessibility.css").read_text(encoding="utf-8")
        self.assertRegex(css, r"min-height:\s*44px")
        self.assertIn(":focus-visible", css)
        self.assertIn("outline: 2px solid", css)
        self.assertIn("@media (max-width: 375px)", css)
        self.assertIn("@media (max-width: 768px)", css)
        self.assertIn("@media (min-width: 1440px)", css)

    def test_via_vercel_response_headers_blocks_cross_site_framing(self):
        import json
        config = json.loads((ROOT / "vercel.json").read_text(encoding="utf-8"))
        headers = config["headers"][0]["headers"]
        values = {item["key"].lower(): item["value"] for item in headers}
        self.assertIn("frame-ancestors 'none'", values["content-security-policy"])
        self.assertEqual(values["x-frame-options"], "DENY")
        self.assertEqual(values["x-content-type-options"], "nosniff")


if __name__ == "__main__":
    unittest.main()
