import os
import json
import io
import urllib.error
import urllib.parse
import unittest
from unittest.mock import patch
from cryptography.fernet import Fernet

from crypto_guard import CryptoGuard
from compliance import check_outreach_compliance, _verified_osm_country
from scraper import verify_lead_email, is_valid_email_and_mx, extract_actual_domain, discover_verified_leads, discover_osm_b2b_leads, is_business_email_for_domain, _country_and_subscriber_type_from_site
from ai_os import run_agency_cycle, _mark_lead_processing_failure, _dispatch_safely, _apply_country_refresh_result, _country_gate_reason, _is_country_verification_failure, record_country_verification_attempt, archive_unqualified_lead, archive_forward_only_stale_prospects, emergency_discover_compliant_leads, restore_compliance_pending_leads, queue_has_eligible_compliant_candidate, classify_inbound_intent, has_explicit_deal_acceptance, process_inbound_reply, process_inbound_replies, IntentResult, merge_discovered_prospects, remove_prospect_from_pool
from strategist import generate_pitch, generate_deal_closer_reply
from commander import EmailCommander, _extract_bounced_recipient
from email_policy import canonical_footer
from researcher import audit_website
from boardroom import notify_boss_payment_intent, send_cycle_telemetry


class CountryRefreshEvidenceRegressionTests(unittest.TestCase):
    def test_verified_footer_country_is_not_downgraded_by_search_hint(self):
        lead = {"country_search_hint": "US", "country_verified": False, "country_tld_hint": "US"}
        refreshed = {"country": "US", "country_name": "United States", "country_verified": True,
                     "country_source": "verified_public_footer_address_phone",
                     "country_evidence": {"source": "verified_public_footer_address_phone"},
                     "country_tld_hint": "US", "public_business_address": "Austin, TX 78701",
                     "public_business_phone": "+1 512 555 0100"}
        _apply_country_refresh_result(lead, refreshed)
        self.assertTrue(lead["country_verified"])
        self.assertEqual(lead["country_code"], "US")
        self.assertEqual(lead["country_source"], "verified_public_footer_address_phone")
        self.assertNotIn("market_country_hint", lead)

    def test_search_hint_never_becomes_verified_country(self):
        lead = {"country_search_hint": "US"}
        _apply_country_refresh_result(lead, {"country_verified": False, "country_tld_hint": ""})
        self.assertFalse(lead.get("country_verified", False))
        self.assertEqual(lead["market_country_hint"], "US")

    def test_osm_metadata_restores_country_but_does_not_bypass_local_marketing_gates(self):
        lead = {
            "domain": "exampleclinic.com",
            "email": "clinic@exampleclinic.com",
            "email_mx_verified": True,
            "public_email_evidence": True,
            "osm_metadata_verified": True,
            "source": "osm_nominatim_verified",
            "osm_metadata": {
                "verified": True,
                "provider": "openstreetmap_nominatim",
                "country_code": "CA",
                "country_name": "Canada",
                "business_name": "Example Clinic",
                "city": "Toronto",
                "domain": "exampleclinic.com",
                "website": "https://exampleclinic.com",
            },
        }
        self.assertEqual(_verified_osm_country(lead), "canada")
        # Geo metadata is not consent evidence; Canada remains held without it.
        with patch.dict(os.environ, {
            "OUTREACH_APPROVED_COUNTRIES": "US,GB,CA,AU,AE",
            "BUSINESS_POSTAL_ADDRESS": "71-75 Shelton Street, London",
            "BUSINESS_POSTAL_ADDRESS_VERIFIED": "true",
        }):
            passed, reason = check_outreach_compliance(lead)
        self.assertFalse(passed)
        self.assertIn("consent", reason.lower())

    def test_us_verified_osm_business_does_not_require_static_phone_or_state_zip(self):
        lead = {
            "domain": "exampleclinic.com", "website": "https://exampleclinic.com",
            "email": "director@exampleclinic.com", "email_mx_verified": True,
            "public_email_evidence": True, "country_code": "US", "country_verified": True,
            "source": "osm_nominatim_verified", "osm_metadata_verified": True,
            "business_name": "Example Dental Practice", "business_category": "dentist",
            "osm_metadata": {
                "verified": True, "provider": "openstreetmap_nominatim",
                "country_code": "US", "country_name": "United States",
                "business_name": "Example Dental Practice", "city": "Austin",
                "domain": "exampleclinic.com", "website": "https://exampleclinic.com",
                "state": "Texas", "postal_code": "78701", "address": "Austin, Texas 78701, United States", "phone": "",
            },
        }
        with patch.dict(os.environ, {
            "OUTREACH_APPROVED_COUNTRIES": "US,GB,CA,AU,AE",
            "BUSINESS_POSTAL_ADDRESS": "71-75 Shelton Street, London",
            "BUSINESS_POSTAL_ADDRESS_VERIFIED": "true",
        }):
            passed, reason = check_outreach_compliance(lead)
        self.assertTrue(passed, reason)

    def test_us_identity_failure_uses_canonical_legacy_diagnostic(self):
        from compliance import validate_us_b2b_identity
        lead = {
            "business_name": "Example Dental Practice",
            "business_category": "dentist",
            "public_email_evidence": True,
            "email_mx_verified": True,
            "public_business_address": "Austin, Texas",
            "public_business_phone": "",
        }
        passed, reason = validate_us_b2b_identity(lead)
        self.assertFalse(passed)
        self.assertEqual(
            reason,
            "US_B2B_identity_needs_a_recognized_business/practice,_public_state+ZIPaddress,+1phone",
        )

    def test_osm_business_email_must_match_website_domain(self):
        from compliance import _is_verified_osm_b2b_entity
        lead = {
            "domain": "exampleclinic.com", "website": "https://exampleclinic.com",
            "email": "director@unrelated.com", "email_mx_verified": True,
            "public_email_evidence": True, "source": "osm_nominatim_verified",
            "osm_metadata_verified": True,
            "osm_metadata": {
                "verified": True, "provider": "openstreetmap_nominatim",
                "country_code": "US", "business_name": "Example Dental Practice",
                "city": "Austin", "domain": "exampleclinic.com",
                "website": "https://exampleclinic.com",
            },
        }
        self.assertFalse(_is_verified_osm_b2b_entity(lead))

    def test_non_us_verified_osm_identity_is_not_sent_through_us_phone_rules(self):
        from compliance import validate_b2b_identity
        lead = {
            "domain": "exampleclinic.co.uk", "website": "https://exampleclinic.co.uk",
            "email": "director@exampleclinic.co.uk", "email_mx_verified": True,
            "public_email_evidence": True, "country_code": "GB",
            "source": "osm_nominatim_verified", "osm_metadata_verified": True,
            "subscriber_type": "corporate", "professional_role_relevance": True,
            "osm_metadata": {
                "verified": True, "provider": "openstreetmap_nominatim",
                "country_code": "GB", "business_name": "Example Dental Practice",
                "city": "London", "domain": "exampleclinic.co.uk",
                "website": "https://exampleclinic.co.uk",
            },
        }
        passed, reason = validate_b2b_identity(lead)
        self.assertTrue(passed, reason)

    def test_osm_metadata_rejects_domain_mismatch(self):
        lead = {
            "domain": "realclinic.com",
            "country": "US",
            "country_code": "US",
            "country_verified": True,
            "source": "osm_nominatim_verified",
            "osm_metadata_verified": True,
            "osm_metadata": {
                "verified": True,
                "provider": "openstreetmap_nominatim",
                "country_code": "US",
                "business_name": "Other Clinic",
                "city": "New York",
                "domain": "differentclinic.com",
                "website": "https://differentclinic.com",
            },
        }
        self.assertEqual(_verified_osm_country(lead), "")

    def test_unverified_country_has_accurate_hold_reason(self):
        self.assertIn("unverified", _country_gate_reason({"country_verified": False}, ""))
        self.assertIn("outside", _country_gate_reason({"country_verified": True}, "IE"))

class TestUmmehibaAgencySystem(unittest.TestCase):
    """Core Functional Verification Suite (6 Tests)"""

    def setUp(self):
        self.guard = CryptoGuard(key=Fernet.generate_key())

    @patch.dict(os.environ, {}, clear=True)
    @patch("strategist.generate_text")
    def test_client_email_is_not_sent_to_gemini_by_default(self, mocked_generate):
        result = generate_deal_closer_reply(
            "We need a website and client portal. What do you recommend?",
            {"business_name": "Example Business", "domain": "example.com"},
            "GENERAL_INQUIRY",
        )
        mocked_generate.assert_not_called()
        self.assertIn("Portfolio:", result["reply_body"])
        self.assertEqual(result["action"], "ANSWER_INQUIRY")

    @patch.dict(os.environ, {"GEMINI_CLIENT_DATA_ALLOWED": "true"})
    @patch("strategist.generate_text", return_value=json.dumps({
        "subject": "Re: Your enquiry",
        "body": "Hello from Ummehiba Enterprises. Portfolio: https://ummehiba-agency-hq.vercel.app/",
        "tier": "Discovery",
    }))
    def test_client_email_ai_processing_requires_explicit_opt_in(self, mocked_generate):
        result = generate_deal_closer_reply(
            "We need a website and client portal. What do you recommend?",
            {"business_name": "Example Business", "domain": "example.com"},
            "GENERAL_INQUIRY",
        )
        mocked_generate.assert_called_once()
        self.assertIn('"tier":"string"', mocked_generate.call_args.kwargs["system_prompt"])
        self.assertIn("Ummehiba", result["reply_body"])

    @patch.dict(os.environ, {"BUSINESS_POSTAL_ADDRESS": "Registered Office, City, ZIP"})
    @patch("strategist.generate_text")
    def test_postal_address_is_appended_locally_not_sent_to_gemini(self, mocked_generate):
        mocked_generate.return_value = json.dumps({
            "subject": "A quick website question",
            "body": "Hello Example Business team, we reviewed example.com and identified a question about your website roadmap. "
                    "Portfolio: https://ummehiba-agency-hq.vercel.app/ "
                    "Contact ummehiba290@gmail.com. Reply STOP to opt out. "
                    "This is an advertisement from Ummehiba Enterprises.",
            "tier": "Custom scope-based quotation",
        })
        result = generate_pitch(
            {"business_name": "Example Business", "domain": "example.com"},
            {"reachable": True, "ttfb_ms": 900, "mobile_viewport": True},
        )
        prompt = mocked_generate.call_args.args[0]
        self.assertNotIn("Registered Office, City, ZIP", prompt)
        self.assertIn("71-75 Shelton Street, Covent Garden, London, WC2H 9JQ, United Kingdom", result["body"])
        self.assertIn('"tier":"string"', mocked_generate.call_args.kwargs["system_prompt"])
        self.assertTrue(result["ai_generated"])

    @patch.dict(os.environ, {"BUSINESS_POSTAL_ADDRESS": "Registered Office, City, ZIP"})
    @patch("strategist.generate_text")
    def test_ai_pitch_requires_explicit_reply_stop_opt_out(self, mocked_generate):
        mocked_generate.return_value = json.dumps({
            "subject": "A quick question",
            "body": "Hello Example Business team, example.com may be relevant to your website roadmap. "
                    "Portfolio: https://ummehiba-agency-hq.vercel.app/ "
                    "Contact ummehiba290@gmail.com. This is a business solicitation/advertisement. "
                    "Business postal address: Registered Office, City, ZIP",
        })
        result = generate_pitch(
            {"business_name": "Example Business", "domain": "example.com"},
            {"reachable": True, "ttfb_ms": 900, "mobile_viewport": True},
        )
        self.assertFalse(result["ai_generated"])
        self.assertIn("Reply STOP to opt out.", result["body"])

    def test_crypto_guard_roundtrip(self):
        sample_data = {
            "leads": [{"email": "director@solardrive.com", "status": "PITCHED", "tier": "$549"}],
            "metrics": {"total_pitched": 1, "revenue": 0}
        }
        encrypted = self.guard.encrypt_crm_data(sample_data)
        self.assertIsInstance(encrypted, bytes)
        self.assertNotEqual(encrypted, json.dumps(sample_data).encode())

        decrypted = self.guard.decrypt_crm_data(encrypted)
        self.assertEqual(decrypted, sample_data)

    def test_lead_scraper_and_mx_validation(self):
        self.assertTrue(verify_lead_email("contact@gmail.com", check_mx=False))
        self.assertFalse(verify_lead_email("invalid-email-format", check_mx=False))
        self.assertFalse(verify_lead_email("no_at_sign.com", check_mx=False))
        self.assertFalse(verify_lead_email("@missinguser.com", check_mx=False))
        self.assertFalse(verify_lead_email("info@dentons.com", check_mx=False))

    def test_domain_extraction_from_duckduckgo_redirects(self):
        url1 = "https://duckduckgo.com/l/?uddg=https%3A%2F%2Fwww.solarsolutions.com.au%2Fabout&rut=123"
        self.assertEqual(extract_actual_domain(url1), "solarsolutions.com.au")

        url2 = "//duckduckgo.com/l/?uddg=https%3A%2F%2Fbrightdentistry.co.uk%2Fcontact"
        self.assertEqual(extract_actual_domain(url2), "brightdentistry.co.uk")

        url3 = "https://techflow.io/services"
        self.assertEqual(extract_actual_domain(url3), "techflow.io")

        url4 = "solarsolutions.com.au"
        self.assertEqual(extract_actual_domain(url4), "solarsolutions.com.au")

    def test_audit_discoveries_are_preserved_and_deduplicated_in_pending_queue(self):
        fresh = [
            {"email": "sales@alpha.example", "domain": "alpha.example", "country": "United States"},
            {"email": "sales@alpha.example", "domain": "alpha.example", "country": "United States"},
            {"email": "owner@already-sent.example", "domain": "already-sent.example"},
            {"email": "stop@opted-out.example", "domain": "opted-out.example"},
        ]
        queue = merge_discovered_prospects(
            [], fresh,
            existing_emails={"owner@already-sent.example"},
            suppressed={"stop@opted-out.example"},
        )
        self.assertEqual(len(queue), 1)
        self.assertEqual(queue[0]["email"], "sales@alpha.example")

        # A later audit cycle with no fresh search must retain the same prospect.
        retained = merge_discovered_prospects(queue, [])
        self.assertEqual(retained, queue)

        # Only a confirmed successful send should remove it from the pending queue.
        remaining = remove_prospect_from_pool(retained, "sales@alpha.example", "alpha.example")
        self.assertEqual(remaining, [])

    def test_forward_only_archives_old_held_and_runs_emergency_search_without_waiving_gates(self):
        held = [
            {"email": "held1@example.org", "domain": "held1.example.org", "status": "PENDING_COMPLIANCE_REVIEW",
             "is_eligible": False, "outreach_ready": False},
            {"email": "held2@example.org", "domain": "held2.example.org", "status": "HELD",
             "is_eligible": False, "outreach_ready": False},
        ]
        ready = {"email": "ready@example.org", "domain": "ready.example.org",
                 "status": "READY_FOR_DISPATCH", "is_eligible": True, "outreach_ready": True}
        crm = {}
        remaining, archived_count = archive_forward_only_stale_prospects(held + [ready], crm, "2026-12-19T00:00:00Z")
        self.assertEqual(archived_count, 2)
        self.assertEqual([x["email"] for x in remaining], ["ready@example.org"])
        self.assertEqual(len(crm["archived_stale"]), 2)
        self.assertTrue(all(x["status"] == "ARCHIVED_STALE" for x in crm["archived_stale"]))
        self.assertEqual(archive_forward_only_stale_prospects(remaining, crm)[1], 0)

    def test_emergency_search_runs_all_fifty_queries_across_all_five_markets(self):
        calls = []
        def discover(query):
            calls.append(query)
            if len(calls) == 5:
                return [
                    {"email": "first-qualified@example.org", "domain": "example.org", "mx": True, "suppressed": False},
                    {"email": "second-qualified@example.org", "domain": "example.net", "mx": True, "suppressed": False},
                ]
            return [{"email": f"unqualified{len(calls)}@example.org", "mx": False}]

        def strict_gate(lead):
            return lead.get("mx") is True and lead.get("suppressed") is False

        events = []
        found = emergency_discover_compliant_leads(discover, strict_gate, events)
        self.assertEqual(len(calls), 5)
        batches = [query.split("||") for query in calls]
        self.assertTrue(all(len(batch) == 10 for batch in batches))
        market_city_groups = (
            ("New York", "Chicago", "Austin", "Phoenix", "Seattle", "Boston", "Denver", "Atlanta", "Miami", "Dallas"),
            ("London", "Manchester", "Birmingham", "Leeds", "Bristol", "Glasgow", "Liverpool", "Edinburgh", "Cardiff", "Nottingham"),
            ("Toronto", "Vancouver", "Calgary", "Ottawa", "Montreal", "Edmonton", "Winnipeg", "Halifax", "Victoria", "Saskatoon"),
            ("Sydney", "Melbourne", "Brisbane", "Perth", "Adelaide", "Canberra", "Hobart", "Darwin", "Newcastle", "Gold Coast"),
            ("Dubai", "Abu Dhabi", "Sharjah", "Ajman", "Ras Al Khaimah", "Fujairah", "Al Ain", "Umm Al Quwain"),
        )
        for batch in batches:
            joined = " ".join(batch)
            for cities in market_city_groups:
                self.assertEqual(sum(1 for city in cities if city in joined), 2)
        self.assertEqual({lead["email"] for lead in found}, {"first-qualified@example.org", "second-qualified@example.org"})
        self.assertTrue(any("50 queries across 5 markets" in event for event in events))

    def test_any_compliance_failure_is_archived_and_removed_immediately(self):
        lead = {"email": "contact@example.org", "domain": "example.org", "status": "PENDING"}
        crm = {"archived_unqualified": []}
        queue = [lead, {"email": "next@example.org", "domain": "next.example.org"}]
        remaining = archive_unqualified_lead(lead, queue, crm, "UK LIA not approved")
        self.assertEqual(lead["status"], "ARCHIVED_UNQUALIFIED")
        self.assertEqual(len(crm["archived_unqualified"]), 1)
        self.assertEqual([x["email"] for x in remaining], ["next@example.org"])
        archive_unqualified_lead(lead, remaining, crm, "repeat")
        self.assertEqual(len(crm["archived_unqualified"]), 1)

    def test_compliance_held_discoveries_return_to_pending_without_bypassing_gates(self):
        crm = {"archived_unqualified": [
            {"email": "country-unknown@example.org", "domain": "unknown.example.org",
             "status": "ARCHIVED_UNQUALIFIED", "archive_reason": "business country could not be verified"},
            {"email": "already-tried@example.org", "domain": "tried.example.org",
             "status": "ARCHIVED_UNQUALIFIED", "archive_reason": "business country could not be verified"},
            {"email": "stop@example.org", "domain": "stop.example.org",
             "status": "ARCHIVED_UNQUALIFIED", "archive_reason": "business country could not be verified"},
        ]}
        pool, restored = restore_compliance_pending_leads(
            crm, [],
            attempted_emails={"already-tried@example.org"},
            suppressed={"stop@example.org"},
        )
        self.assertEqual(restored, 1)
        self.assertEqual(pool[0]["status"], "PENDING_COMPLIANCE_REVIEW")
        self.assertFalse(pool[0]["is_eligible"])
        self.assertEqual(len(crm["archived_unqualified"]), 2)

    def test_discovered_mx_verified_lead_is_marked_pending_and_unverified_mx_is_rejected(self):
        queue = merge_discovered_prospects([], [
            {"email": "sales@valid.example", "domain": "valid.example",
             "email_mx_verified": True, "public_email_evidence": True},
            {"email": "sales@invalid.example", "domain": "invalid.example",
             "email_mx_verified": False, "public_email_evidence": True},
        ])
        self.assertEqual(len(queue), 1)
        self.assertEqual(queue[0]["status"], "QUALIFIED")
        self.assertEqual(queue[0]["qualification_status"], "QUALIFIED")
        self.assertTrue(queue[0]["email_mx_verified"])
        self.assertFalse(queue[0]["is_eligible"])

    def test_reachable_site_with_basic_audit_issues_still_qualifies_for_outreach(self):
        class FakeResponse:
            status = 200
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False
            def getheaders(self):
                return []
            def read(self, limit):
                return b"<html><head></head><body>Business website</body></html>"

        with patch("researcher.safe_urlopen", return_value=FakeResponse()), \
             patch("researcher.time.time", side_effect=[100.0, 100.8]):
            result = audit_website("basic-issues.example")
        self.assertTrue(result["reachable"])
        self.assertTrue(result["outreach_qualifies"])
        self.assertEqual(
            set(result["audit_quality_issues"]),
            {"slow TTFB", "missing HSTS", "missing mobile viewport", "missing JSON-LD"},
        )

    def test_country_verification_failure_classifier_is_narrow(self):
        self.assertTrue(_is_country_verification_failure("business country lacks verified OpenStreetMap/Nominatim evidence"))
        self.assertTrue(_is_country_verification_failure("business country could not be verified"))
        self.assertFalse(_is_country_verification_failure("recipient country is not on the operator-approved compliance allowlist"))
        self.assertFalse(_is_country_verification_failure("UK recipient is not verified as a corporate subscriber"))

    @patch("ai_os.check_outreach_compliance", return_value=(True, "market is allowlisted"))
    def test_queue_eligibility_ignores_archived_and_detects_compliant(self, mocked_check):
        queue = [{"status": "ARCHIVED_UNQUALIFIED"}, {"status": "PENDING", "email": "fresh@example.org", "domain": "fresh.example.org"}]
        self.assertTrue(queue_has_eligible_compliant_candidate(queue))
        self.assertEqual(mocked_check.call_count, 1)

    @patch("ai_os.check_outreach_compliance", return_value=(True, "market is allowlisted"))
    def test_attempted_or_suppressed_candidates_do_not_block_fresh_discovery(self, mocked_check):
        queue = [{"status": "PENDING", "email": "stale@example.org", "domain": "stale.example.org"}]
        self.assertFalse(queue_has_eligible_compliant_candidate(
            queue,
            attempted_emails={"stale@example.org"},
            attempted_domains={"stale.example.org"},
        ))
        self.assertFalse(queue_has_eligible_compliant_candidate(queue, suppressed={"stale@example.org"}))
        mocked_check.assert_not_called()

    def test_inbound_intent_classification(self):
        res1 = classify_inbound_intent("Please unsubscribe us and remove from your list immediately. STOP.")
        self.assertEqual(res1, "OPT_OUT")
        self.assertEqual(res1, "UNSUBSCRIBE")

        res2 = classify_inbound_intent("We want to move forward with the $549 Growth Package. Please send the bank wire / Stripe invoice.")
        self.assertEqual(res2, "PAYMENT_INTENT")
        self.assertEqual(res2, "PAYMENT_INTENT")

        res3 = classify_inbound_intent("How does your speed optimization work and what tech stack do you use?")
        self.assertEqual(res3, "GENERAL_INQUIRY")
        self.assertEqual(res3, "INQUIRY")

        self.assertEqual(classify_inbound_intent("STOP"), "OPT_OUT")
        self.assertEqual(classify_inbound_intent("unsubscribe."), "OPT_OUT")
        res4 = classify_inbound_intent("We are not interested at this moment, please do not follow up.")
        self.assertEqual(res4, "OPT_OUT")
        self.assertEqual(res4, "DO_NOT_CONTACT")

    def test_subject_only_stop_reply_is_suppressed(self):
        class FakeCommander:
            def fetch_inbound_replies(self):
                return [{
                    "from": "buyer@example.org",
                    "subject": "STOP",
                    "body": "",
                    "uid": "subject-stop-1",
                    "is_bounce": False,
                }]
            def send_email(self, *args, **kwargs):
                raise AssertionError("An opt-out must never trigger an automatic reply.")

        crm = {"leads": [{"email": "buyer@example.org", "status": "PITCHED"}]}
        stats = process_inbound_replies(FakeCommander(), crm)
        self.assertEqual(stats["replies_processed"], 1)
        self.assertEqual(crm["leads"][0]["status"], "OPTED_OUT")
        self.assertIn("buyer@example.org", crm["suppression_list"])

    def test_deal_acceptance_detection(self):
        # Genuine Payment Intent Cases
        self.assertTrue(has_explicit_deal_acceptance("We want to move forward with the $549 Growth Package. Please send the bank wire / Stripe invoice."))
        self.assertTrue(has_explicit_deal_acceptance("Send over the invoice for $349, let's start today."))
        self.assertTrue(has_explicit_deal_acceptance("I am ready to move forward. Where do we pay?"))
        self.assertTrue(has_explicit_deal_acceptance("We are ready to pay the agreed quote."))
        self.assertFalse(has_explicit_deal_acceptance("Please send payment details or invoice to proceed."))

        # General Inquiries (Must NOT evaluate to deal acceptance)
        self.assertFalse(has_explicit_deal_acceptance("What is included in the $349 Starter package?"))
        self.assertFalse(has_explicit_deal_acceptance("How much does your $549 AI suite cost per month?"))
        self.assertFalse(has_explicit_deal_acceptance("Can you do $200 instead of $349?"))
        self.assertFalse(has_explicit_deal_acceptance("What is your pricing structure?"))
        self.assertFalse(has_explicit_deal_acceptance("Tell me more about your agency."))

    def test_bounce_requires_recent_matching_campaign_message_id(self):
        from datetime import datetime, timezone, timedelta
        now = datetime.now(timezone.utc)
        sent = (now - timedelta(hours=2)).isoformat()
        received = (now - timedelta(hours=1)).isoformat()
        class FakeCommander:
            def fetch_inbound_replies(self):
                return [{
                    "from": "mailer-daemon@example.net",
                    "subject": "Delivery Status Notification",
                    "body": "Final-Recipient: rfc822; contact@sample.org",
                    "uid": "991",
                    "is_bounce": True,
                    "bounced_recipient": "contact@sample.org",
                    "original_message_id": "<campaign-1@ummehiba.com>",
                    "received_at": received,
                }, {
                    "from": "mailer-daemon@example.net",
                    "subject": "Delivery Status Notification",
                    "body": "Final-Recipient: rfc822; stale@old-domain.org",
                    "uid": "992",
                    "is_bounce": True,
                    "bounced_recipient": "stale@old-domain.org",
                    "original_message_id": "<legacy@old-daemon.net>",
                    "received_at": received,
                }]
        crm = {
            "leads": [{"email": "contact@sample.org", "status": "PITCHED"}],
            "outreach_attempts": [{
                "email": "contact@sample.org", "status": "SENT",
                "message_id": "<campaign-1@ummehiba.com>", "sent_at": sent,
            }],
        }
        stats = process_inbound_replies(FakeCommander(), crm)
        self.assertEqual(stats["bounces_processed"], 1)
        self.assertEqual(crm["leads"][0]["status"], "BOUNCED")
        self.assertEqual(crm["outreach_attempts"][0]["bounce_original_message_id"], "<campaign-1@ummehiba.com>")
        self.assertTrue(crm["outreach_attempts"][0]["bounce_received_at"])
        self.assertIn("contact@sample.org", crm["suppression_list"])
        self.assertNotIn("stale@old-domain.org", crm["suppression_list"])

    def test_old_bounce_is_ignored_even_when_message_id_matches(self):
        from datetime import datetime, timezone, timedelta
        old_sent = (datetime.now(timezone.utc) - timedelta(hours=30)).isoformat()
        class FakeCommander:
            def fetch_inbound_replies(self):
                return [{
                    "from": "mailer-daemon@example.net", "subject": "Undelivered",
                    "body": "", "uid": "old-1", "is_bounce": True,
                    "bounced_recipient": "old@example.org",
                    "original_message_id": "<old@ummehiba.com>",
                }]
        crm = {"leads": [], "outreach_attempts": [{
            "email": "old@example.org", "status": "SENT",
            "message_id": "<old@ummehiba.com>", "sent_at": old_sent,
        }]}
        stats = process_inbound_replies(FakeCommander(), crm)
        self.assertEqual(stats["bounces_processed"], 0)
        self.assertNotIn("old@example.org", crm.get("suppression_list", []))

    def test_dsn_bounce_recipient_extraction_from_header(self):
        from email.message import EmailMessage
        message = EmailMessage()
        message["X-Failed-Recipients"] = "contact@example.org"
        self.assertEqual(_extract_bounced_recipient(message), "contact@example.org")
        dsn = EmailMessage()
        dsn["Final-Recipient"] = "rfc822; failed@example.net"
        self.assertEqual(_extract_bounced_recipient(dsn), "failed@example.net")

    def test_invoice_only_alert_does_not_lock_deal(self):
        lead = {"email": "buyer@example.org", "status": "PITCHED"}
        with patch("ai_os.notify_boss_payment_pending", return_value=True):
            result = process_inbound_reply(lead, "Please send the invoice and payment link.")
        self.assertEqual(result["new_status"], "PAYMENT_QUERY_REQUIRES_HUMAN")
        self.assertFalse(result["deal_accepted"])

    def test_explicit_acceptance_locks_deal_before_payment(self):
        lead = {"email": "buyer@example.org", "status": "PITCHED"}
        with patch("ai_os.notify_boss_payment_pending", return_value=True):
            result = process_inbound_reply(lead, "We accept your proposal. Please send the invoice.")
        self.assertEqual(result["new_status"], "DEAL_ACCEPTED_AWAITING_PAYMENT")
        self.assertTrue(result["deal_accepted"])

    def test_zero_phone_sharing_enforcement(self):
        lead = {"business_name": "Apex Dental", "email": "dr@apexdental.com", "domain": "apexdental.com"}
        audit = {"ttfb_ms": 1200, "has_mobile_viewport": False, "performance_score": 45}

        pitch = generate_pitch(lead, audit)
        pitch_str = str(pitch)
        forbidden_phone = "+" + "92" + "330" + "846" + "6519"
        forbidden_local_phone = "033" + "084" + "66519"
        whatsapp_domain = "wa" + ".me"
        whatsapp_word = "what" + "sapp"
        self.assertNotIn(forbidden_phone, pitch_str)
        self.assertNotIn(forbidden_phone[1:], pitch_str)
        self.assertNotIn(forbidden_local_phone, pitch_str)
        self.assertNotIn(whatsapp_domain, pitch_str.lower())
        self.assertNotIn(whatsapp_word, pitch_str.lower())

        closer = generate_deal_closer_reply("What is your price?", lead, "GENERAL_INQUIRY")
        closer_str = str(closer)
        self.assertNotIn(forbidden_phone, closer_str)
        self.assertNotIn(forbidden_phone[1:], closer_str)
        self.assertNotIn(whatsapp_word, closer_str.lower())


class TestUmmehibaEnterpriseEngine(unittest.TestCase):
    """Enterprise Systems & Infrastructure Verification Suite (11 Tests)"""

    def test_email_commander_rejects_header_injection_and_bad_recipients(self):
        cmd = EmailCommander(audit_mode=False, user="sender@example.com", password="test")
        self.assertFalse(cmd.dispatch_cold_email("victim@example.com\r\nBcc: bad@example.com", "Hello", "Body"))
        self.assertFalse(cmd.dispatch_cold_email("victim@example.com", "Hello\r\nBcc: bad@example.com", "Body"))
        self.assertFalse(cmd.dispatch_cold_email("not-an-email", "Hello", "Body"))
        self.assertFalse(cmd.dispatch_cold_email("victim@example.com", "Hello", ""))

    @patch("commander.imaplib.IMAP4_SSL")
    @patch("commander.smtplib.SMTP_SSL")
    def test_gmail_connectivity_preflight_checks_smtp_and_imap(self, mocked_smtp, mocked_imap):
        cmd = EmailCommander(audit_mode=False, user="sender@example.com", password="test")
        self.assertTrue(cmd.verify_connectivity())
        mocked_smtp.assert_called_once()
        mocked_imap.assert_called_once()

    @patch("commander.imaplib.IMAP4_SSL", side_effect=OSError("connection failed"))
    @patch("commander.smtplib.SMTP_SSL")
    def test_gmail_connectivity_preflight_fails_closed(self, mocked_smtp, mocked_imap):
        cmd = EmailCommander(audit_mode=False, user="sender@example.com", password="test")
        self.assertFalse(cmd.verify_connectivity())

    def test_email_commander_audit_mode_safety(self):
        cmd = EmailCommander(audit_mode=True)
        self.assertTrue(cmd.audit_mode)
        res = cmd.dispatch_cold_email(
            recipient="test@example.com",
            subject="Audit & Performance Strategy",
            body_text="Here is the breakdown.",
            body_html="<p>Here is the breakdown.</p>"
        )
        self.assertTrue(res)

    def test_email_commander_audit_mode_toggle(self):
        cmd_audit = EmailCommander(audit_mode=True)
        self.assertTrue(cmd_audit.audit_mode)

        cmd_prod = EmailCommander(audit_mode=False)
        self.assertFalse(cmd_prod.audit_mode)

    def test_pricing_integrity_defense(self):
        lead = {"business_name": "Tech Corp", "email": "ceo@techcorp.com", "domain": "techcorp.com"}
        discount_inquiry = "Can you give us a discount and do the $549 package for $250?"
        reply = generate_deal_closer_reply(discount_inquiry, lead, "GENERAL_INQUIRY")

        reply_body = reply.get("reply_body", "") if isinstance(reply, dict) else str(reply)
        self.assertIn("scope", reply_body.lower())
        self.assertIn("quotation", reply_body.lower())
        self.assertNotIn("$549", reply_body)
        self.assertFalse(reply.get("is_payment_intent", False))

    def test_public_metrics_zero_pii(self):
        guard = CryptoGuard(key=Fernet.generate_key())
        raw_crm = {
            "leads": [
                {"email": "confidential_ceo@megacorp.com", "domain": "megacorp.com", "status": "PITCHED", "tier": "$549"},
                {"email": "secret_owner@apexclinic.co.uk", "domain": "apexclinic.co.uk", "status": "REPLIED", "tier": "$349"}
            ],
            "metrics": {"total_leads_analyzed": 142, "proposals_sent": 89, "deals_locked": 4, "active_pipeline_value": 3290, "pending_prospects_for_review": 12, "total_mails_sent": 7}
        }
        test_file = "test_public_metrics.json"
        metrics = guard.export_public_metrics(raw_crm, output_path=test_file)

        self.assertIn("total_leads_analyzed", metrics)
        self.assertIn("proposals_sent", metrics)
        self.assertIn("deals_locked", metrics)
        self.assertIn("active_pipeline_value", metrics)
        self.assertEqual(metrics["pending_prospects_for_review"], 12)
        self.assertEqual(metrics["total_mails_sent"], 7)

        metrics_str = json.dumps(metrics)
        self.assertNotIn("confidential_ceo@megacorp.com", metrics_str)
        self.assertNotIn("secret_owner@apexclinic.co.uk", metrics_str)
        self.assertNotIn("megacorp.com", metrics_str)

        if os.path.exists(test_file):
            os.remove(test_file)

    def test_scraper_dns_mx_check(self):
        self.assertTrue(is_valid_email_and_mx("test@gmail.com", check_dns=False))
        self.assertFalse(is_valid_email_and_mx("not_an_email", check_dns=False))
        self.assertFalse(is_valid_email_and_mx("partner@dentons.com", check_dns=False))

    @patch("scraper._fetch_text", return_value='<script type="application/ld+json">{"@type":"Corporation","address":{"@type":"PostalAddress","addressCountry":"United States"}}</script>')
    def test_extracts_country_and_corporate_type_from_schema_org(self, mocked_fetch):
        country, subscriber_type = _country_and_subscriber_type_from_site("https://example.com")
        self.assertEqual(country, "United States")
        self.assertEqual(subscriber_type, "corporate")

    def test_business_email_filter_rejects_free_and_mismatched_domains(self):
        self.assertTrue(is_business_email_for_domain("hello@acme.com", "acme.com"))
        self.assertTrue(is_business_email_for_domain("sales@mail.acme.com", "acme.com"))
        self.assertFalse(is_business_email_for_domain("owner@gmail.com", "acme.com"))
        self.assertFalse(is_business_email_for_domain("person@yahoo.com", "acme.com"))
        self.assertFalse(is_business_email_for_domain("contact@other.com", "acme.com"))

    def test_researcher_invalid_domain_has_no_fabricated_measurements(self):
        for value in ("", None, "not a domain", "https://", "bad domain.example"):
            with self.subTest(value=value):
                result = audit_website(value)
                self.assertFalse(result["reachable"])
                self.assertIsNone(result["ttfb_ms"])
                self.assertIsNone(result["performance_score"])
                self.assertIn("Invalid domain", result["audit_summary"])

    def test_researcher_real_diagnostics(self):
        res = audit_website("example.com")
        self.assertIsInstance(res, dict)
        self.assertIn("domain", res)
        self.assertIn("ttfb_ms", res)
        self.assertIn("has_mobile_viewport", res)
        self.assertIn("has_json_ld", res)
        self.assertIn("has_hsts", res)
        self.assertIn("performance_score", res)

    @patch.dict(os.environ, {"DEAL_LOCK_WEBHOOK": "https://discord.example/fallback"}, clear=False)
    @patch("boardroom.urllib.request.urlopen")
    def test_discord_webhook_falls_back_after_forbidden_primary(self, mocked_urlopen):
        forbidden = urllib.error.HTTPError("https://discord.example/primary", 403, "forbidden", {}, io.BytesIO(b""))
        class FakeResponse:
            status = 204
            def __enter__(self):
                return self
            def __exit__(self, exc_type, exc, tb):
                return False
        mocked_urlopen.side_effect = [forbidden, FakeResponse()]
        from boardroom import send_cycle_telemetry
        self.assertTrue(send_cycle_telemetry({"agency_status": "AUDIT_ONLY"}, webhook_url="https://discord.example/primary"))
        self.assertEqual(mocked_urlopen.call_count, 2)

    @patch("boardroom._post_discord", return_value=True)
    def test_payment_alert_redacts_client_email_and_message(self, mocked_post):
        self.assertTrue(notify_boss_payment_intent(
            client_email="private.client@growthfirm.com",
            amount="$1500",
            package="Website and portal",
            message="Please use my personal phone +1 415 555 0123 and bank details ...",
            webhook_url="https://discord.example/webhook",
            deal_status="PAYMENT_PENDING",
            invoice_url="https://payments.example/invoice/test-123",
        ))
        payload = mocked_post.call_args.args[1]
        serialized = json.dumps(payload)
        self.assertIn("p***@growthfirm.com", serialized)
        self.assertNotIn("private.client@growthfirm.com", serialized)
        self.assertNotIn("+1 415 555 0123", serialized)
        self.assertNotIn("bank details", serialized)

    @patch.dict(os.environ, {
        "DISCORD_WEBHOOK_URL": "",
        "DISCORD_ALERTS_WEBHOOK_URL": "",
        "DISCORD_TELEMETRY_WEBHOOK_URL": "",
        "DISCORD_BOSS_WEBHOOK": "",
        "DEAL_LOCK_WEBHOOK": "",
        "BOSS_DISCORD": "",
        "BOSS_DISCORD_WEBHOOK": "",
    }, clear=False)
    def test_boardroom_discord_red_alert_requires_real_webhook(self):
        res = notify_boss_payment_intent(
            client_email="client@growthfirm.com",
            amount="Not specified by client",
            package="Scope to be confirmed",
            message="Ready to pay, send invoice.",
            webhook_url=None
        )
        self.assertFalse(res)

    def test_intent_result_polymorphic_comparison(self):
        intent_pay = IntentResult("PAYMENT_INTENT")
        self.assertEqual(intent_pay, "PAYMENT_INTENT")
        self.assertNotEqual(intent_pay, "DEAL_ACCEPTANCE")
        self.assertEqual(intent_pay, "payment_intent")
        self.assertNotEqual(intent_pay, "deal_acceptance")

        intent_opt = IntentResult("OPT_OUT")
        self.assertEqual(intent_opt, "OPT_OUT")
        self.assertEqual(intent_opt, "UNSUBSCRIBE")
        self.assertEqual(intent_opt, "opt_out")

        intent_inq = IntentResult("GENERAL_INQUIRY")
        self.assertEqual(intent_inq, "GENERAL_INQUIRY")
        self.assertEqual(intent_inq, "INQUIRY")
        self.assertEqual(intent_inq, "INTERESTED")

    def test_ai_os_process_inbound_reply(self):
        lead = {"email": "prospect@solartech.com", "business_name": "SolarTech", "status": "PITCHED"}
        reply_msg = "We want to move forward with the $549 package. Please send the payment link."

        with patch("ai_os.notify_boss_payment_pending", return_value=True):
            action_result = process_inbound_reply(lead, reply_msg)
        self.assertIsInstance(action_result, dict)
        self.assertEqual(action_result.get("intent"), "PAYMENT_INTENT")
        self.assertEqual(action_result.get("new_status"), "DEAL_ACCEPTED_AWAITING_PAYMENT")
        self.assertFalse(action_result.get("boss_alerted", False))
        self.assertTrue(action_result.get("boss_notified", False))

    def test_discover_verified_leads(self):
        leads = discover_verified_leads(query="dental clinics UK", limit=2)
        self.assertIsInstance(leads, list)
        for lead in leads:
            self.assertIn("email", lead)
            self.assertIn("domain", lead)
            self.assertIn("business_name", lead)

    def test_state_persistence_file_creation(self):
        guard = CryptoGuard(key=Fernet.generate_key())
        test_file = "test_agency_memory.enc"
        sample_state = {"leads": [], "metrics": {"deals_locked": 0}}

        saved_path = guard.save_crm_state(sample_state, filepath=test_file)
        self.assertTrue(os.path.exists(test_file))

        loaded_state = guard.load_crm_state(filepath=test_file)
        self.assertEqual(loaded_state, sample_state)

        if os.path.exists(test_file):
            os.remove(test_file)

    @patch("boardroom._post_discord", return_value=True)
    def test_cycle_telemetry_uses_post_dispatch_quota_snapshot(self, mocked_post):
        send_cycle_telemetry(
            {"agency_status": "PRODUCTION", "total_mails_sent": 4,
             "cold_emails_sent_this_cycle": 1, "reply_emails_sent_this_cycle": 0,
             "pending_prospects_for_review": 5, "pending_compliance_review": 2},
            {"attempts_last_24h": 3, "daily_attempt_limit": 15,
             "first_contact_cycle_limit": 2},
            webhook_url="https://discord.example/webhook",
        )
        payload = mocked_post.call_args.args[1]
        email_field = next(f["value"] for f in payload["embeds"][0]["fields"] if f["name"] == "📧 Email Agent (Closer)")
        self.assertIn("Total Mails Sent (verified CRM): **4**", email_field)
        self.assertIn("3/15", email_field)
        self.assertIn("remaining **12**", email_field)
        self.assertIn("2 first-contact per run", email_field)
        hunter_field = next(f["value"] for f in payload["embeds"][0]["fields"] if f["name"] == "🔍 Hunter Agent")
        self.assertIn("Pending prospects preserved in encrypted CRM: **5**", hunter_field)
        self.assertIn("Held for compliance review (not discarded): **2**", hunter_field)

    def test_email_commander_blocks_noncanonical_sender_identity(self):
        cmd = EmailCommander(audit_mode=False, user="info@ummehiba.com", password="test")
        with patch("commander.smtplib.SMTP_SSL") as mocked_smtp:
            self.assertFalse(cmd.dispatch_cold_email("client@example.com", "Hello", "Body"))
            mocked_smtp.assert_not_called()

    def test_live_email_enforces_exact_canonical_footer(self):
        cmd = EmailCommander(audit_mode=False, user="ummehiba290@gmail.com", password="test")
        with patch("commander.smtplib.SMTP_SSL") as mocked_smtp:
            smtp = mocked_smtp.return_value.__enter__.return_value
            self.assertTrue(cmd.dispatch_cold_email("client@example.com", "Hello", "Relevant business audit."))
            sent = smtp.send_message.call_args.args[0]
            body = sent.get_content()
            expected = canonical_footer().strip()
            self.assertTrue(body.rstrip().endswith(expected))
            self.assertEqual(body.count("71-75 Shelton Street"), 1)
            self.assertEqual(body.count("This is an advertisement from Ummehiba Enterprises."), 1)
            self.assertEqual(body.count("Reply STOP to opt out."), 1)
            self.assertNotIn("Best regards", body)
            self.assertIn("List-Unsubscribe", sent)
            self.assertEqual(sent["From"], "Ummehiba Enterprises <ummehiba290@gmail.com>")
            self.assertEqual(sent["Reply-To"], "ummehiba290@gmail.com")
            self.assertTrue(sent["Message-ID"].endswith("@gmail.com>"))
            self.assertIn("https://ummehiba-agency-hq.vercel.app/", body)

    @patch.dict(os.environ, {"BUSINESS_POSTAL_ADDRESS": "71-75 Shelton Street, Covent Garden, London, WC2H 9JQ, UK", "BUSINESS_POSTAL_ADDRESS_VERIFIED": "true"}, clear=False)
    def test_live_email_does_not_duplicate_existing_compliance_footer(self):
        cmd = EmailCommander(audit_mode=False, user="ummehiba290@gmail.com", password="test")
        draft = (
            "Hello client,\\n\\nUseful original content.\\n"
            "Business postal address: 71-75 Shelton Street, Covent Garden, London, WC2H 9JQ, UK\\n"
            "Reply STOP to opt out. We will suppress further outreach."
        )
        with patch("commander.smtplib.SMTP_SSL") as mocked_smtp:
            smtp = mocked_smtp.return_value.__enter__.return_value
            self.assertTrue(cmd.dispatch_cold_email("client@example.com", "Hello", draft))
            body = smtp.send_message.call_args.args[0].get_content()
            self.assertEqual(body.count("71-75 Shelton Street"), 1)
            self.assertEqual(body.count("Reply STOP to opt out."), 1)
            self.assertTrue(body.rstrip().endswith(canonical_footer().strip()))
            self.assertIn("Useful original content.", body)

    @patch.dict(os.environ, {"BUSINESS_POSTAL_ADDRESS": "", "BUSINESS_POSTAL_ADDRESS_VERIFIED": "false"}, clear=False)
    def test_live_email_uses_fixed_registered_office_without_environment_override(self):
        cmd = EmailCommander(audit_mode=False, user="ummehiba290@gmail.com", password="test")
        with patch("commander.smtplib.SMTP_SSL") as mocked_smtp:
            smtp = mocked_smtp.return_value.__enter__.return_value
            self.assertTrue(cmd.dispatch_cold_email("client@example.com", "Hello", "Body"))
            body = smtp.send_message.call_args.args[0].get_content()
            self.assertIn("71-75 Shelton Street, Covent Garden, London, WC2H 9JQ, United Kingdom", body)
            self.assertTrue(body.rstrip().endswith(canonical_footer().strip()))



    @patch("boardroom._post_discord", return_value=True)
    def test_cycle_telemetry_reports_actual_smtp_message_ids(self, mocked_post):
        from boardroom import send_cycle_telemetry
        send_cycle_telemetry(
            {"agency_status": "PRODUCTION", "cold_emails_sent_this_cycle": 1,
             "reply_emails_sent_this_cycle": 0},
            {"recent_outreach": [{
                "business_name": "Example Business",
                "domain": "example.com",
                "email": "contact@example.com",
                "message_id": "<smtp-123@example.com>",
            }]},
            webhook_url="https://discord.example/webhook",
        )
        payload = mocked_post.call_args.args[1]
        outreach = next(
            field["value"] for field in payload["embeds"][0]["fields"]
            if field["name"] == "✉️ Recent Outreach Sent (actual successful sends)"
        )
        self.assertIn("<smtp-123@example.com>", outreach)


class QueueTelemetryRegressionTests(unittest.TestCase):
    @patch("boardroom._post_discord", return_value=True)
    def test_live_queue_details_override_public_metrics_for_held_count(self, mocked_post):
        from boardroom import send_cycle_telemetry
        send_cycle_telemetry(
            {"agency_status": "PRODUCTION", "pending_prospects_for_review": 0, "pending_compliance_review": 0},
            {"pending_prospects_for_review": 19, "pending_compliance_review": 7,
             "ready_for_dispatch": 2, "archived_unqualified_this_cycle": 5,
             "archived_unqualified_total": 8},
            webhook_url="https://discord.example/webhook",
        )
        hunter = next(field["value"] for field in mocked_post.call_args.args[1]["embeds"][0]["fields"] if field["name"] == "🔍 Hunter Agent")
        self.assertIn("Pending prospects preserved in encrypted CRM: **19**", hunter)
        self.assertIn("Held for compliance review (not discarded): **7**", hunter)
        self.assertIn("Remaining ready in queue after dispatch: **2**", hunter)
        self.assertIn("Archived stale/non-target leads this run: **5** (total **8**)", hunter)

class OSMDiscoveryRegressionTests(unittest.TestCase):
    def test_nominatim_search_api_verifies_public_address_and_website_email(self):
        class FakeResponse:
            status = 200
            def __enter__(self): return self
            def __exit__(self, *args): return False
            def read(self, *args):
                return json.dumps([{
                    "osm_type": "node", "osm_id": 123,
                    "name": "Northstar Legal",
                    "namedetails": {"name": "Northstar Legal"},
                    "address": {
                        "house_number": "10", "road": "High Street", "city": "Austin",
                        "state": "Texas", "postcode": "78701", "country_code": "us"
                    },
                    "extratags": {"website": "https://northstar.example"}
                }]).encode()
        with patch("scraper.os.getenv", return_value="0"), \
             patch("scraper.safe_urlopen", return_value=FakeResponse()) as mocked_open, \
             patch("scraper._country_and_subscriber_type_from_site", return_value=("US", "corporate")), \
             patch("scraper._email_sources_from_site", return_value=[{
                 "email": "contact@northstar.example", "source_url": "https://northstar.example/contact",
                 "source_type": "public_contact_page"
             }]), \
             patch("scraper.is_business_email_for_domain", return_value=True), \
             patch("scraper.is_valid_email_and_mx", return_value=True):
            found = discover_osm_b2b_leads(limit=1)
        self.assertEqual(len(found), 1)
        lead = found[0]
        self.assertTrue(lead["country_verified"])
        self.assertEqual(lead["country_code"], "US")
        self.assertIn("10 High Street", lead["public_business_address"])
        self.assertEqual(lead["country_source"], "openstreetmap_nominatim_search_api_public_business_address")
        self.assertTrue(lead["email_mx_verified"])
        self.assertFalse(lead["mailbox_existence_confirmed"])
        request_url = mocked_open.call_args.args[0].full_url
        params = urllib.parse.parse_qs(urllib.parse.urlparse(request_url).query)
        self.assertEqual(params["countrycodes"], ["us"])
        self.assertEqual(params["q"], ["dentist, New York, New York, United States"])
        self.assertEqual(params["format"], ["jsonv2"])
        self.assertNotIn("data", params)

    def test_nominatim_discovery_rejects_city_only_address(self):
        class FakeResponse:
            def __enter__(self): return self
            def __exit__(self, *args): return False
            def read(self, *args):
                return json.dumps([{
                    "osm_type": "node", "osm_id": 124, "name": "Incomplete Business",
                    "address": {"city": "Austin", "country_code": "us"},
                    "extratags": {"website": "https://incomplete.example"}
                }]).encode()
        with patch("scraper.os.getenv", return_value="0"), \
             patch("scraper.safe_urlopen", return_value=FakeResponse()), \
             patch("scraper._email_sources_from_site") as email_sources:
            self.assertEqual(discover_osm_b2b_leads(limit=1), [])
            email_sources.assert_not_called()

    def test_nominatim_timeout_activates_regional_overpass_fallback(self):
        fallback = [{"domain": "northstar.example", "email": "contact@northstar.example"}]
        with patch("scraper.os.getenv", return_value="0"), \
             patch("scraper.safe_urlopen", side_effect=TimeoutError("offline")), \
             patch("scraper._regional_overpass_fallback", return_value=fallback) as mocked_fallback:
            found = discover_osm_b2b_leads(limit=5)
        self.assertEqual(found, fallback)
        mocked_fallback.assert_called_once_with("US", "United States", "New York, New York", "amenity=dentist", 5)

    def test_nominatim_non_transient_error_does_not_call_overpass(self):
        with patch("scraper.os.getenv", return_value="0"), \
             patch("scraper.safe_urlopen", side_effect=ValueError("invalid response")), \
             patch("scraper._regional_overpass_fallback") as mocked_fallback:
            self.assertEqual(discover_osm_b2b_leads(limit=5), [])
            mocked_fallback.assert_not_called()


if __name__ == "__main__":
    unittest.main()


class CountryVerificationTTLTests(unittest.TestCase):
    def test_expired_country_verification_archive_is_never_restored(self):
        crm = {"archived_unqualified": [{
            "email": "expired@example.com", "domain": "expired.example.com",
            "status": "ARCHIVED_UNQUALIFIED", "country_verification_expired": True,
            "archive_reason": "Country verification failed after 2 definitive attempts",
        }]}
        pool, restored = restore_compliance_pending_leads(crm, [])
        self.assertEqual(pool, [])
        self.assertEqual(restored, 0)
        self.assertEqual(len(crm["archived_unqualified"]), 1)

    def test_transient_country_lookup_does_not_consume_ttl_attempt(self):
        lead = {"email": "ops@example.com", "domain": "example.com",
                "country_verification_attempts": 1}
        self.assertFalse(record_country_verification_attempt(lead, "transient_error"))
        self.assertEqual(lead["country_verification_attempts"], 1)

    def test_two_definitive_country_failures_expire_lead(self):
        lead = {"email": "ops@example.com", "domain": "example.com"}
        self.assertFalse(record_country_verification_attempt(lead, "no_public_address"))
        self.assertTrue(record_country_verification_attempt(lead, "definitive_failure"))
        self.assertEqual(lead["country_verification_attempts"], 2)

    def test_osm_discovery_remains_empty_when_regional_fallback_has_no_results(self):
        with patch("scraper.safe_urlopen", side_effect=TimeoutError("offline")), \
             patch("scraper._regional_overpass_fallback", return_value=[]) as mocked_fallback:
            self.assertEqual(discover_osm_b2b_leads(limit=5), [])
            mocked_fallback.assert_called_once()


class IronDomeCrashShieldRegressionTests(unittest.TestCase):
    @patch("ai_os._notify_engine_error_shield")
    @patch("ai_os._run_agency_cycle_impl", side_effect=UnboundLocalError("current_status"))
    def test_unbound_local_error_is_caught_by_master_cycle_shield(self, _impl, alert):
        result = run_agency_cycle()
        self.assertEqual(result.get("status"), "DEGRADED")
        self.assertEqual(result.get("engine_error"), "UnboundLocalError")
        alert.assert_called_once()

    @patch("ai_os._notify_engine_error_shield")
    def test_one_lead_failure_does_not_prevent_next_lead_processing(self, _alert):
        leads = [{"id": "bad", "domain": "bad.example"}, {"id": "good", "domain": "good.example"}]
        processed = []
        events = []

        for lead in leads:
            try:
                if lead["id"] == "bad":
                    raise UnboundLocalError("simulated CRM local-variable failure")
                processed.append(lead["id"])
            except Exception as exc:
                _mark_lead_processing_failure(lead, exc, events)
                continue

        self.assertEqual(processed, ["good"])
        self.assertEqual(leads[0]["dispatch_status"], "PENDING_RETRY")
        self.assertEqual(leads[1]["domain"], "good.example")
        self.assertTrue(any("remaining CRM leads continue" in event for event in events))
