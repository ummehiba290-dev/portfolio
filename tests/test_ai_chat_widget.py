import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HTML = ROOT / "index.html"
CSS = ROOT / "ai-chat-widget.css"
JS = ROOT / "ai-chat-widget.js"

class AIChatWidgetRegressionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = HTML.read_text(encoding="utf-8")
        cls.css = CSS.read_text(encoding="utf-8")
        cls.js = JS.read_text(encoding="utf-8")

    def test_widget_markup_and_quick_actions_exist(self):
        for value in ("ai-chat-fab", "Talk to AI Architect", "Ummehiba AI Operations Chief",
                      "Online · Enterprise AI", "What services do you offer?",
                      "How much does a Next.js app cost?", "Can you build custom AI agents?",
                      "I want to start a project", 'id="ai-chat-close"'):
            self.assertIn(value, self.html)

    def test_lead_capture_reuses_supabase_contract(self):
        self.assertIn("/rest/v1/portfolio_inquiries", self.js)
        self.assertIn('deal_status:"NEW_LEAD"', self.js)
        self.assertIn('method:"POST"', self.js)
        for field in ("business_name", "client_email", "project_brief", "project_tier"):
            self.assertIn(field, self.js)
        self.assertIn("sb_publishable_", self.js)
        self.assertNotIn("service_role", self.js.lower())

    def test_faq_covers_scope_timeline_contract_and_office(self):
        for phrase in ("$1,000", "$2,500", "$5,000+", "7–21 days", "USDT", "BEP-20",
                       "71-75 Shelton Street"):
            self.assertIn(phrase, self.js)

    def test_mobile_accessibility_and_fallback(self):
        self.assertIn('role="dialog"', self.html)
        self.assertIn('aria-expanded="false"', self.html)
        self.assertIn("min-height:44px", self.css)
        self.assertIn("@media(max-width:600px)", self.css)
        self.assertIn("100dvh", self.css)
        self.assertIn("Escape", self.js)
        self.assertIn("connection or inquiry service is unavailable", self.js)

    def test_no_phone_or_whatsapp_in_widget_assets_and_footer_retained(self):
        combined = (self.html + self.css + self.js).lower()
        self.assertNotRegex(combined, re.compile(re.escape(chr(43) + "92") + "|" + re.escape("wa" + ".me") + "|" + re.escape("api." + "whats" + "app.com") + "|" + re.escape("whatsapp" + ":"), re.I))
        self.assertIn("71-75 Shelton Street, Covent Garden, London, WC2H 9JQ, United Kingdom", self.html)

if __name__ == "__main__":
    unittest.main()
