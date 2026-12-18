import json
import unittest
from unittest.mock import patch

from strategist import generate_pitch, scope_price_quote
from email_policy import canonical_footer


class TestGeminiDraftNormalization(unittest.TestCase):
    @patch.dict("os.environ", {"BUSINESS_POSTAL_ADDRESS": "Registered Office, London, SW1A 1AA"})
    @patch("strategist.generate_text")
    def test_accepts_backup_style_fenced_json_and_appends_required_footer(self, mocked):
        mocked.return_value = 'Backup model response:\n```json\n' + json.dumps({
            "subject": "Website support for example.com",
            "body": "Hello Example team, we noticed example.com and wanted to ask whether a new business portal or workflow automation is on your roadmap. Contact ummehiba290@gmail.com. This is an advertisement from Ummehiba Enterprises. Reply STOP to opt out.",
            "tier": "Custom scope"
        }) + '\n```'
        result = generate_pitch({"business_name": "Example", "domain": "example.com"}, {"reachable": True})
        self.assertTrue(result["ai_generated"])
        self.assertIn("ummehiba290@gmail.com", result["body"])
        self.assertIn("https://ummehiba-agency-hq.vercel.app/", result["body"])
        self.assertIn("71-75 Shelton Street, Covent Garden, London, WC2H 9JQ, United Kingdom", result["body"])
        self.assertEqual(result["body"].count("This is an advertisement from Ummehiba Enterprises."), 1)
        self.assertNotIn("business solicitation/advertisement", result["body"].casefold())
        self.assertIn("Reply STOP to opt out.", result["body"])
        self.assertNotIn("\\n", result["body"])
        self.assertTrue(result["body"].endswith(canonical_footer()))

    @patch.dict("os.environ", {"BUSINESS_POSTAL_ADDRESS": "Registered Office, London, SW1A 1AA"})
    @patch("strategist.generate_text")
    def test_rejects_valid_json_that_is_not_personalized(self, mocked):
        mocked.return_value = json.dumps({
            "subject": "Software services",
            "body": "Hello, we provide software services. Would you like to talk?",
            "tier": "Custom scope"
        })
        result = generate_pitch({"business_name": "Example", "domain": "example.com"}, {"reachable": True})
        self.assertFalse(result["ai_generated"])
        self.assertIn("Example", result["body"])
        self.assertIn("example.com", result["body"])
        self.assertIn("ummehiba290@gmail.com", result["body"])
        self.assertIn("Reply STOP to opt out.", result["body"])  # rejected generic model draft falls back to lead-specific compliant copy

    @patch("strategist.generate_text")
    def test_rejects_unapproved_brand_domains_and_emails(self, mocked):
        mocked.return_value = json.dumps({
            "subject": "Website question for example.com",
            "body": "Hello Example team, example.com may need a new portal. Visit https://ummehiba.com or contact info@ummehiba.com.",
            "tier": "Custom scope"
        })
        result = generate_pitch({"business_name": "Example", "domain": "example.com"}, {"reachable": True})
        self.assertFalse(result["ai_generated"])
        self.assertNotIn("ummehiba.com", result["body"])
        self.assertNotIn("info@ummehiba.com", result["body"])
        self.assertIn("https://ummehiba-agency-hq.vercel.app/", result["body"])

    @patch("strategist.generate_text")
    def test_allows_only_canonical_brand_identity_and_lead_domain(self, mocked):
        mocked.return_value = json.dumps({
            "subject": "Website question for example.com",
            "body": "Hello Example team, I noticed example.com and wanted to ask about your website roadmap. Portfolio: https://ummehiba-agency-hq.vercel.app/ Contact: ummehiba290@gmail.com. This is an advertisement from Ummehiba Enterprises. Reply STOP to opt out.",
            "tier": "Custom scope"
        })
        result = generate_pitch({"business_name": "Example", "domain": "example.com"}, {"reachable": True})
        self.assertTrue(result["ai_generated"])
        self.assertEqual(result["body"].count("ummehiba290@gmail.com"), 1)
        self.assertEqual(result["body"].count("https://ummehiba-agency-hq.vercel.app/"), 1)



    @patch.dict("os.environ", {"BUSINESS_POSTAL_ADDRESS": "Verified Business Address"})
    @patch("strategist.generate_text", side_effect=RuntimeError("HTTP 429 quota exhausted"))
    def test_gemini_429_uses_sendable_deterministic_audit_pitch(self, mocked):
        audit = {
            "reachable": True, "ttfb_ms": 187, "has_hsts": True,
            "has_mobile_viewport": True, "has_json_ld": False,
        }
        result = generate_pitch({"business_name": "Example Dental", "domain": "example.com"}, audit)
        self.assertFalse(result["ai_generated"])
        self.assertTrue(result["sendable"])
        self.assertEqual(result["pitch_source"], "deterministic_fallback")
        self.assertIn("187 ms", result["body"])
        self.assertIn("HSTS: enabled", result["body"])
        self.assertIn("Mobile viewport: detected", result["body"])
        self.assertIn("Structured data: not detected", result["body"])
        self.assertIn("$349", result["body"])
        self.assertIn("$549", result["body"])
        self.assertIn("https://ummehiba-agency-hq.vercel.app/", result["body"])
        self.assertIn("Reply STOP to opt out.", result["body"])
        self.assertTrue(result["body"].endswith(canonical_footer()))
        self.assertIn("ummehiba290@gmail.com", result["body"])
        self.assertIn("Ummehiba Enterprises", result["body"])

    @patch("strategist.generate_text", side_effect=RuntimeError("Gemini HTTP 429 quota exhausted"))
    def test_gemini_429_fallback_is_canonical_personalized_and_sendable(self, mocked):
        # A quota failure must select deterministic copy and return normally;
        # the test runner therefore exits cleanly rather than propagating ValueError.
        result = generate_pitch(
            {"business_name": "Northstar Dental Group", "domain": "northstardental.example"},
            {"reachable": False},
        )
        self.assertFalse(result["ai_generated"])
        self.assertTrue(result["sendable"])
        self.assertEqual(result["pitch_source"], "deterministic_fallback")
        self.assertIn("Northstar Dental Group", result["body"])
        self.assertIn("northstardental.example", result["body"])
        self.assertIn("Ummehiba Enterprises (ummehiba290@gmail.com)", result["body"])
        self.assertTrue(result["body"].endswith(canonical_footer()))
        self.assertEqual(result["body"].count("This is an advertisement from Ummehiba Enterprises."), 1)
        self.assertIn("Reply STOP to opt out.", result["body"])

    @patch("strategist.generate_text", return_value=None)
    def test_missing_gemini_response_uses_deterministic_pitch(self, mocked):
        result = generate_pitch({"business_name": "Example HVAC", "domain": "example.com"}, {"reachable": True})
        self.assertTrue(result["sendable"])
        self.assertEqual(result["pitch_source"], "deterministic_fallback")
        self.assertIn("TTFB", result["body"])


    @patch("strategist.generate_text", return_value=None)
    def test_missing_business_or_domain_fails_closed_without_crashing(self, mocked):
        result = generate_pitch({"business_name": "Example HVAC"}, {"reachable": True})
        self.assertFalse(result["ai_generated"])
        self.assertFalse(result["sendable"])
        self.assertEqual(result["pitch_source"], "deterministic_fallback")



class TestDynamicPricingNegotiation(unittest.TestCase):
    def test_scope_to_price_mapping_covers_all_five_tiers(self):
        cases = [
            ("simple landing page speed fix", "LANDING_PAGE_SPEED_FIX", 1000, 1500),
            ("full-stack Next.js web app with authentication", "FULL_STACK_NEXTJS", 2000, 3000),
            ("AI agent chatbot integration", "AI_AGENT_CHATBOT", 1800, 2500),
            ("enterprise workflow automation and CRM integration", "ENTERPRISE_AUTOMATION", 2500, 3500),
            ("custom multi-agent AI orchestration", "MULTI_AGENT_AI", 3500, 5500),
        ]
        for brief, tier, minimum, maximum in cases:
            with self.subTest(tier=tier):
                quote = scope_price_quote(brief)
                self.assertEqual(quote["tier"], tier)
                self.assertGreaterEqual(quote["amount"], minimum)
                self.assertLessEqual(quote["amount"], maximum)

    @patch("ai_os.notify_boss_payment_pending", return_value=True)
    def test_payment_intent_sets_pending_and_sends_non_pinging_notice(self, alert):
        from ai_os import process_inbound_reply
        lead = {
            "business_name": "Northstar Dental",
            "domain": "northstar.example",
            "email": "owner@northstar.example",
            "project_brief": "Full-stack Next.js client portal with CRM integration",
        }
        result = process_inbound_reply(lead, "We are ready to pay. Please send the invoice.")
        self.assertEqual(result["deal_status"], "PAYMENT_PENDING")
        self.assertEqual(lead["deal_status"], "PAYMENT_PENDING")
        self.assertFalse(result["invoice_issued"])
        self.assertFalse(result["boss_alerted"])
        self.assertTrue(result["boss_notified"])
        self.assertEqual(result["action"], "BOSS_MANUAL_APPROVAL_NOTICE")
        alert.assert_called_once()
        self.assertIn("owner@northstar.example", alert.call_args.kwargs["client_email"])

    @patch("ai_os.notify_opt_out", return_value=True)
    def test_stop_reply_permanently_suppresses_and_cancels_followups(self, alert):
        from ai_os import process_inbound_replies
        class FakeCommander:
            def fetch_inbound_replies(self):
                return [{
                    "from": "owner@northstar.example", "subject": "Re: Project",
                    "body": "STOP", "uid": "dynamic-stop-1", "is_bounce": False,
                }]
            def send_email(self, *args, **kwargs):
                raise AssertionError("Opt-out must not trigger an automatic reply.")
        crm = {
            "leads": [{
                "business_name": "Northstar Dental", "domain": "northstar.example",
                "email": "owner@northstar.example", "status": "PITCHED",
            }],
            "scheduled_followups": [{"email": "owner@northstar.example", "status": "SCHEDULED"}],
        }
        stats = process_inbound_replies(FakeCommander(), crm)
        self.assertEqual(stats["replies_processed"], 1)
        self.assertEqual(crm["leads"][0]["status"], "OPTED_OUT")
        self.assertIn("owner@northstar.example", crm["suppression_list"])
        self.assertEqual(crm["scheduled_followups"][0]["status"], "CANCELLED")
        self.assertFalse(crm["leads"][0]["outreach_ready"])
        alert.assert_called_once_with("northstar.example")


if __name__ == "__main__":
    unittest.main()
