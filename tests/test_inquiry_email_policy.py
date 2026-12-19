import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
MAIN_HTML = (ROOT / "index.html").read_text(encoding="utf-8")
AI_WIDGET = (ROOT / "ai-chat-widget.js").read_text(encoding="utf-8")

EMAIL_PATTERN = re.compile(
    r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?"
    r"(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)+$"
)

def accepts_syntax_only(email):
    if len(email) > 254 or re.search(r"\s", email):
        return False
    parts = email.split("@")
    if len(parts) != 2 or not (1 <= len(parts[0]) <= 64):
        return False
    return bool(EMAIL_PATTERN.fullmatch(parts[1]))

class InquiryEmailPolicyTests(unittest.TestCase):
    def test_personal_email_providers_are_accepted_by_syntax_policy(self):
        for address in (
            "founder@gmail.com",
            "owner@yahoo.com",
            "ceo@outlook.com",
            "studio@icloud.com",
            "consultant@protonmail.com",
        ):
            with self.subTest(address=address):
                self.assertTrue(accepts_syntax_only(address))

    def test_malformed_addresses_are_rejected(self):
        for address in ("not-an-email", "missing-at.example.com", "x@localhost", "x@bad_domain.com", "x @gmail.com"):
            with self.subTest(address=address):
                self.assertFalse(accepts_syntax_only(address))

    def test_main_form_has_no_free_mail_denylist(self):
        self.assertIn("const validEmail = value =>", MAIN_HTML)
        self.assertNotIn("personalDomains", MAIN_HTML)
        self.assertNotIn("personal email providers are not accepted", MAIN_HTML.lower())
        self.assertNotIn("business work email", MAIN_HTML.lower())

    def test_ai_widget_has_no_free_mail_denylist(self):
        self.assertIn("const validEmail=value=>", AI_WIDGET)
        self.assertNotIn("workEmail", AI_WIDGET)
        self.assertNotIn("protonmail.com", AI_WIDGET.lower())

if __name__ == "__main__":
    unittest.main()
