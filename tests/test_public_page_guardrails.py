import pathlib
import re
import unittest


class TestPublicPageGuardrails(unittest.TestCase):
    def test_public_pages_have_no_pakistan_phone_or_whatsapp_contact(self):
        root = pathlib.Path(__file__).resolve().parents[1]
        for filename in ("index.html", "dashboard.html", "meeting.html"):
            with self.subTest(page=filename):
                content = (root / filename).read_text(encoding="utf-8")
                self.assertNotRegex(content, re.compile(r"(?:\+92|0092)[\s().-]*\d(?:[\s().-]*\d){8,}"))
                self.assertNotRegex(content, re.compile(r"whats?app|wa\.me|api\.whatsapp\.com", re.IGNORECASE))

    def test_public_pages_retain_london_registered_office_footer(self):
        root = pathlib.Path(__file__).resolve().parents[1]
        address = "71-75 Shelton Street, Covent Garden, London, WC2H 9JQ, United Kingdom"
        for filename in ("index.html", "dashboard.html", "meeting.html"):
            with self.subTest(page=filename):
                content = (root / filename).read_text(encoding="utf-8")
                self.assertIn(address, content)


if __name__ == "__main__":
    unittest.main()
