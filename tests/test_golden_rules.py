from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
CANONICAL_ADDRESS = "71-75 Shelton Street, Covent Garden, London, WC2H 9JQ, United Kingdom"
PROHIBITED_PHONE = "+" + "9233" + "08466519"


class GoldenRulesAssetTests(unittest.TestCase):
    def public_html(self):
        return [p for p in ROOT.rglob("*.html") if ".git" not in p.parts]

    def test_no_prohibited_phone_in_rendered_html_assets(self):
        for path in self.public_html():
            with self.subTest(path=str(path.relative_to(ROOT))):
                self.assertNotIn(PROHIBITED_PHONE, path.read_text(encoding="utf-8", errors="replace"))

    def test_no_wa_me_or_whatsapp_protocol_links_in_public_assets(self):
        public_suffixes = {".html", ".js", ".css", ".md"}
        for path in ROOT.rglob("*"):
            if not path.is_file() or path.suffix.lower() not in public_suffixes:
                continue
            content = path.read_text(encoding="utf-8", errors="replace").lower()
            with self.subTest(path=str(path.relative_to(ROOT))):
                self.assertNotIn("https://" + bytes.fromhex("77612e6d652f").decode(), content)
                self.assertNotIn("whatsapp:", content)

    def test_canonical_production_domain_is_locked_across_email_and_public_assets(self):
        from email_policy import canonical_footer
        canonical = "https://ummehiba-agency-hq.vercel.app/"
        self.assertEqual(canonical_footer().splitlines(), [
            "Ummehiba Enterprises", CANONICAL_ADDRESS,
            "This is an advertisement from Ummehiba Enterprises.",
            "Reply STOP to opt out.",
        ])
        required = (
            "strategist.py", "email_policy.py", "commander.py", "boardroom.py",
            "payment_service.py", "index.html", "meeting.html", "dashboard.html",
            "robots.txt", "sitemap.xml", "crypto_checkout.py", ".github/workflows/run.yml",
        )
        for relative in required:
            content = (ROOT / relative).read_text(encoding="utf-8", errors="replace")
            with self.subTest(path=relative):
                self.assertIn(canonical, content)
                self.assertNotIn("ummehiba290-dev.github.io", content)
                self.assertNotIn("agency-client-preview.vercel.app", content)

    def test_all_public_html_footers_use_canonical_postal_address(self):
        html_files = self.public_html()
        self.assertTrue(html_files, "Expected public HTML assets to be present")
        for path in html_files:
            content = path.read_text(encoding="utf-8", errors="replace")
            if "<footer" in content.lower() or "business postal address" in content.lower():
                with self.subTest(path=str(path.relative_to(ROOT))):
                    self.assertIn(CANONICAL_ADDRESS, content)


if __name__ == "__main__":
    unittest.main()
