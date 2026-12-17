import pathlib
import re
import unittest


class TestPublicPageGuardrails(unittest.TestCase):
    def test_public_pages_have_no_pakistan_phone_or_whatsapp_contact(self):
        root = pathlib.Path(__file__).resolve().parents[1]
        for filename in ("index.html", "dashboard.html", "meeting.html"):
            with self.subTest(page=filename):
                content = (root / filename).read_text(encoding="utf-8")
                self.assertNotRegex(content, re.compile(r"(?:" + re.escape(chr(43) + "92") + "|" + re.escape(chr(48) * 2 + "92") + r")[\s().-]*\d(?:[\s().-]*\d){8,}"))
                self.assertNotRegex(content, re.compile("whats?" + "app|" + "wa" + r"\.me|api\." + "whats" + "app" + r"\.com", re.IGNORECASE))

    def test_public_pages_retain_london_registered_office_footer(self):
        root = pathlib.Path(__file__).resolve().parents[1]
        address = "71-75 Shelton Street, Covent Garden, London, WC2H 9JQ, United Kingdom"
        for filename in ("index.html", "dashboard.html", "meeting.html"):
            with self.subTest(page=filename):
                content = (root / filename).read_text(encoding="utf-8")
                self.assertIn(address, content)


if __name__ == "__main__":
    unittest.main()
