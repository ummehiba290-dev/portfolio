import unittest
from pathlib import Path

from ai_os import classify_inbound_intent, has_explicit_deal_acceptance, extract_actual_domain, merge_discovered_prospects, archive_stale_non_target_leads, restore_cycle_archived_prospects


class SalesIntentTests(unittest.TestCase):
    def test_pricing_request_is_not_a_closed_deal(self):
        self.assertEqual(
            classify_inbound_intent("buyer@example.com", "Pricing", "Please share your pricing and scope."),
            "PROPOSAL_REQUEST",
        )
        self.assertFalse(has_explicit_deal_acceptance("Pricing", "Please share your pricing and scope."))

    def test_explicit_acceptance_locks_deal(self):
        self.assertTrue(
            has_explicit_deal_acceptance("Re: Proposal", "We accept your proposal. Please start the project.")
        )

    def test_invoice_request_is_payment_attention_not_acceptance(self):
        self.assertEqual(
            classify_inbound_intent("buyer@example.com", "Next step", "Please send the invoice and payment link."),
            "PAYMENT_INTENT",
        )
        self.assertFalse(has_explicit_deal_acceptance("Next step", "Please send the invoice and payment link."))

    def test_search_redirect_domain_is_extracted(self):
        self.assertEqual(
            extract_actual_domain("https://duckduckgo.com/l/?uddg=https%3A%2F%2Fexample.com%2Fcontact"),
            "example.com",
        )
        self.assertEqual(extract_actual_domain("https://www.example.org/contact"), "example.org")
        self.assertEqual(
            extract_actual_domain("https://www.google.com/url?q=https%3A%2F%2Fexample.net%2Fcontact"),
            "example.net",
        )

    def test_opt_out_is_detected(self):
        self.assertEqual(
            classify_inbound_intent("buyer@example.com", "Re:", "Please stop emailing me."),
            "OPT_OUT",
        )


class LeadQualificationTests(unittest.TestCase):
    def test_valid_mx_and_public_email_are_marked_qualified_in_crm(self):
        lead = {
            "email": "contact@example.com",
            "domain": "example.com",
            "email_mx_verified": True,
            "public_email_evidence": True,
        }
        pool = merge_discovered_prospects([], [lead])
        self.assertEqual(len(pool), 1)
        self.assertEqual(pool[0]["qualification_status"], "QUALIFIED")
        self.assertEqual(pool[0]["status"], "QUALIFIED")
        self.assertFalse(pool[0]["outreach_ready"])

    def test_unverified_email_evidence_is_not_marked_qualified(self):
        lead = {
            "email": "contact@example.com",
            "domain": "example.com",
            "email_mx_verified": True,
            "public_email_evidence": False,
        }
        pool = merge_discovered_prospects([], [lead])
        self.assertEqual(pool[0]["qualification_status"], "PENDING_EVIDENCE")

    def test_archives_directories_and_non_target_country_code_domains(self):
        pool = [
            {"email": "sales@tradeindia.com", "domain": "tradeindia.com"},
            {"email": "team@startup.ie", "domain": "startup.ie"},
            {"email": "contact@vendor.in", "domain": "vendor.in"},
            {"email": "hello@legit.co.uk", "domain": "legit.co.uk"},
            {"email": "contact@legit.com", "domain": "legit.com"},
        ]
        state = {}
        kept, stats = archive_stale_non_target_leads(pool, state)
        self.assertEqual({item["domain"] for item in kept}, {"legit.co.uk", "legit.com"})
        self.assertEqual(stats["archived_this_cycle"], 3)
        self.assertEqual(len(state["archived_unqualified"]), 3)
        self.assertTrue(all(item["status"] == "ARCHIVED_UNQUALIFIED" for item in state["archived_unqualified"]))
        self.assertTrue(all(item["outreach_ready"] is False for item in state["archived_unqualified"]))

    def test_cycle_archived_undispatched_leads_are_restored_pending_not_approved(self):
        archived = {
            "email": "news@example.com",
            "domain": "example.com",
            "email_mx_verified": True,
            "public_email_evidence": True,
            "country_verified": False,
            "run_cycle_archived": True,
            "rediscovery_allowed": True,
            "status": "ARCHIVED_UNQUALIFIED",
            "outreach_ready": False,
        }
        pool, restored = restore_cycle_archived_prospects(
            {"archived_unqualified": [archived]}, [], set(), set(), set()
        )
        self.assertEqual(restored, 1)
        self.assertEqual(pool[0]["status"], "PENDING_COUNTRY_VERIFICATION")
        self.assertEqual(pool[0]["qualification_status"], "QUALIFIED")
        self.assertFalse(pool[0]["is_eligible"])
        self.assertFalse(pool[0]["outreach_ready"])
        self.assertNotIn("archived_at", pool[0])

    def test_cycle_archive_restore_respects_suppression_and_attempted_domains(self):
        archived = {
            "email": "stop@example.com", "domain": "example.com",
            "run_cycle_archived": True, "rediscovery_allowed": True,
        }
        pool, restored = restore_cycle_archived_prospects(
            {"archived_unqualified": [archived]}, [], set(), set(), {"stop@example.com"}
        )
        self.assertEqual(pool, [])
        self.assertEqual(restored, 0)


class FrontendSecurityTests(unittest.TestCase):
    def test_public_inquiry_form_uses_safe_text_nodes_and_bounded_fields(self):
        html = Path("index.html").read_text(encoding="utf-8")
        self.assertNotIn("innerHTML", html)
        self.assertIn("createTextNode", html)
        self.assertIn('name="business_name"', html)
        self.assertIn('name="business_name" type="text" maxlength="120"', html)
        self.assertIn('name="client_email" type="email" maxlength="254"', html)
        self.assertIn('name="project_brief" minlength="20" maxlength="3000"', html)
        self.assertIn('name="bot_check"', html)
        self.assertIn("portfolio_inquiries", html)
        self.assertIn('deal_status: "NEW_LEAD"', html)
        self.assertNotIn("mailto:", html)


if __name__ == "__main__":
    unittest.main()
