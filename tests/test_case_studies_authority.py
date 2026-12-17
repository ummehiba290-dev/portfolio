from pathlib import Path
import re
import json
import unittest
from unittest.mock import patch

from boardroom import send_cycle_telemetry

ROOT = Path(__file__).resolve().parents[1]
ADDRESS = "71-75 Shelton Street, Covent Garden, London, WC2H 9JQ, United Kingdom"


class CaseStudiesAuthorityRegressionTests(unittest.TestCase):
    def test_operational_proof_section_is_between_hero_and_project_planner(self):
        html = (ROOT / "index.html").read_text(encoding="utf-8")
        hero_end = html.index("</header>")
        proof_start = html.index('id="operational-excellence"')
        planner_start = html.index('id="project-estimator"')
        self.assertLess(hero_end, proof_start)
        self.assertLess(proof_start, planner_start)

    def test_case_studies_use_requested_metrics_with_transparent_disclaimer(self):
        html = (ROOT / "index.html").read_text(encoding="utf-8")
        for phrase in (
            "Autonomous Multi-Agent AI Architecture",
            "High-Performance Next.js Web Platform",
            "Secure Workflow Automation Suite",
            "95%",
            "99.9%",
            "0.8s",
            "40+ hrs",
            "illustrative engineering benchmarks",
            "not attributed client case histories",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, html)

    def test_authority_badges_and_registered_office_are_present(self):
        html = (ROOT / "index.html").read_text(encoding="utf-8")
        for phrase in (
            "No client credentials required",
            "London Registered Office",
            "71-75 Shelton Street",
            "USD &amp; USDT (BEP-20)",
            "CAN-SPAM",
            "GDPR-aligned",
            ADDRESS,
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, html)

    def test_public_pages_have_no_pakistan_phone_or_whatsapp_contact(self):
        for name in ("index.html", "dashboard.html", "meeting.html"):
            html = (ROOT / name).read_text(encoding="utf-8")
            self.assertNotRegex(html, re.escape(chr(43) + "92"))
            self.assertNotRegex(html.lower(), "wa" + r"\.me|api\." + "whats" + "app" + r"\.com|" + "whats" + "app" + ":")

    def test_inbound_pipeline_counts_only_replied_status_as_qualified(self):
        from ai_os import process_inbound_replies

        class FakeCommander:
            def fetch_inbound_replies(self):
                return [{
                    "uid": "reply-1",
                    "from": "buyer@example.org",
                    "subject": "Re: Project",
                    "body": "We would like to discuss the proposal",
                }]

            def send_email(self, *args, **kwargs):
                return True

        with patch("ai_os.process_inbound_reply", return_value={
            "new_status": "REPLIED",
            "intent": "PROPOSAL_REQUEST",
            "closer_reply": {"reply_body": "Thank you. We will follow up."},
        }):
            stats = process_inbound_replies(
                FakeCommander(),
                {"leads": [{"email": "buyer@example.org"}]},
            )
        self.assertEqual(stats["qualified_replies"], 1)

    @patch("boardroom._post_discord", return_value=True)
    @patch.dict("os.environ", {"INBOUND_INQUIRIES_PROCESSED": "3"})
    def test_discord_cycle_summary_uses_factual_inbound_and_outbound_metrics(self, mocked_post):
        self.assertTrue(send_cycle_telemetry(
            {
                "agency_status": "AUDIT_ONLY",
                "leads_discovered_this_cycle": 7,
                "emails_sent_this_cycle": 2,
                "qualified_replies_this_cycle": 1,
            },
            webhook_url="https://discord.example/webhook",
        ))
        payload = mocked_post.call_args.args[1]
        self.assertEqual(
            payload["content"],
            "Inbound Inquiries Processed: 3 | Leads Found: 7 | Emails Dispatched: 2 | Qualified Replies: 1",
        )
        self.assertIn("Inbound Inquiries Processed: 3", payload["content"])
        self.assertIn("Leads Found: 7", payload["content"])
        self.assertIn("Emails Dispatched: 2", payload["content"])
        self.assertIn("Qualified Replies: 1", payload["content"])
        self.assertNotIn("client_email", json.dumps(payload))


if __name__ == "__main__":
    unittest.main()
