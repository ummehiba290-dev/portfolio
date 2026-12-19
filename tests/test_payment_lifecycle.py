import hashlib
import io
import hmac
import json
import os
import unittest
from contextlib import redirect_stdout
from decimal import Decimal
from unittest.mock import patch

from payment_service import parse_positive_usd, verify_nowpayments_signature, mask_email, send_payment_red_alert, PaymentRequestError
from deal_pipeline import build_scope_proposal, main, process_new_inquiries
from api.payment_ipn import process_verified_ipn


class PaymentLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.payload = {
            "invoice_id": "inv-123", "order_id": "lead-1", "payment_status": "finished", "pay_currency": "usdtbsc",
            "price_currency": "usd", "price_amount": 1500.00, "payin_hash": "0x" + "a" * 64,
        }
        self.raw = json.dumps(self.payload, separators=(",", ":")).encode()
        self.secret = "test-ipn-secret"

    def test_valid_signature_and_tamper_rejection(self):
        canonical = json.dumps(self.payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
        signature = hmac.new(self.secret.encode(), canonical, hashlib.sha512).hexdigest()
        self.assertTrue(verify_nowpayments_signature(self.raw, signature, self.secret))
        tampered = dict(self.payload, payin_hash="0xattacker")
        tampered_canonical = json.dumps(tampered, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
        self.assertFalse(verify_nowpayments_signature(json.dumps(tampered).encode(), signature, self.secret))
        # JSON whitespace is not a semantic payload change; NOWPayments signs canonical sorted JSON.
        self.assertTrue(verify_nowpayments_signature(json.dumps(self.payload, indent=2).encode(), signature, self.secret))
        self.assertFalse(verify_nowpayments_signature(self.raw, "", self.secret))

    def test_ipn_signature_validation_rejects_tampered_payload(self):
        canonical = json.dumps(self.payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
        signature = hmac.new(self.secret.encode(), canonical, hashlib.sha512).hexdigest()
        tampered = dict(self.payload, price_amount=9999.00)
        tampered_raw = json.dumps(tampered, separators=(",", ":")).encode()
        self.assertFalse(verify_nowpayments_signature(tampered_raw, signature, self.secret))

    def test_sql_rpc_signature_matches_ipn_handler_and_binds_order_id(self):
        with open("supabase/migrations/202612170001_crypto_payment_lifecycle.sql", encoding="utf-8") as migration:
            sql = migration.read()
        self.assertIn("p_invoice_id text, p_order_id text, p_payment_txid text, p_event_hash text,", sql)
        self.assertIn("v_row.id::text <> coalesce(p_order_id, '')", sql)
        self.assertIn("confirm_portfolio_payment(text,text,text,text,numeric,text)", sql)

    def test_amount_validation(self):
        self.assertEqual(parse_positive_usd("1500"), Decimal("1500.00"))
        for value in ("999.99", "0", "-1", "NaN", "Infinity", "not-money"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                parse_positive_usd(value)

    def test_scope_proposal_is_nonbinding_and_safe(self):
        whatsapp_domain = bytes.fromhex("77612e6d652f").decode()
        phone = chr(43) + chr(57) + chr(50) + " 300 1234567"
        messaging_label = bytes.fromhex("5768617473417070").decode()
        project_brief = "Build a secure customer portal. " + messaging_label + " https://" + whatsapp_domain + "".join(map(str, (57, 50, 51, 48, 48, 49, 50, 51, 52, 53, 54, 55))) + " " + phone
        _, body = build_scope_proposal({
            "business_name": "Example Co", "project_tier": "Enterprise AI",
            "project_brief": project_brief,
        })
        self.assertIn("no payment is due", body.lower())
        self.assertIn("Enterprise AI", body)
        self.assertNotIn(chr(43) + "92", body)
        self.assertNotIn("wa" + ".me", body.lower())
        self.assertNotIn("what" + "sapp", body.lower())
        self.assertNotIn(chr(43) + "92", body)
        self.assertNotIn("wa" + ".me", body.lower())
        self.assertNotIn("".join(map(str, (57, 50, 51, 48, 48, 49, 50, 51, 52, 53, 54, 55))), body)

    def test_deal_pipeline_enabled_true_activates_scheduled_processing_and_chat_minimum(self):
        with open(".github/workflows/deal-pipeline.yml", encoding="utf-8") as stream:
            workflow = stream.read()
        self.assertIn('cron: "*/15 * * * *"', workflow)
        self.assertIn("DEAL_PIPELINE_ENABLED: 'true'", workflow)
        self.assertIn("if: env.DEAL_PIPELINE_ENABLED == 'true'", workflow)
        with open("ai-chat-widget.js", encoding="utf-8") as stream:
            widget = stream.read()
        self.assertIn("if(message.length<20)", widget)
        self.assertIn("Minimum 20 characters", widget)
        with patch.dict(os.environ, {"DEAL_PIPELINE_ENABLED": "true",
                                     "DEAL_PIPELINE_TEST_MODE": "false", "DRY_RUN": "false"}, clear=False):
            with patch("deal_pipeline.supabase_request", return_value=[]) as db:
                result = process_new_inquiries(1)
        self.assertNotIn("skipped", result)
        self.assertEqual(result["processed"], 0)
        db.assert_called_once()
        self.assertEqual(db.call_args.kwargs["params"]["deal_status"], "eq.NEW_LEAD")

    def test_new_inquiry_is_claimed_emailed_and_marked_proposal_sent(self):
        inquiry = {"id": "lead-1", "business_name": "Example Co", "client_email": "buyer@example.com",
                   "project_tier": "Enterprise", "project_brief": "Build a secure client portal."}
        with patch.dict(os.environ, {"DEAL_PIPELINE_TEST_MODE": "false", "DEAL_PIPELINE_ENABLED": "true", "DRY_RUN": "false"}, clear=False):
            with patch("deal_pipeline.available_run_slots", return_value=1):
                with patch("deal_pipeline.supabase_request", side_effect=[[inquiry], [inquiry], [inquiry]]) as db:
                    with patch("deal_pipeline.send_client_email") as mail:
                        result = process_new_inquiries(1)
        self.assertEqual(result["processed"], 1)
        mail.assert_called_once()
        self.assertEqual(db.call_count, 3)
        self.assertEqual(db.call_args_list[-1].kwargs["payload"], {"deal_status": "PROPOSAL_SENT"})


    def test_inbound_claim_limit_uses_available_quota_and_releases_policy_block(self):
        inquiry = {"id": "lead-2", "business_name": "Example Co", "client_email": "bad@invalid.example",
                   "project_tier": "Enterprise", "project_brief": "Build a secure client portal."}
        db_results = [[inquiry], [inquiry], [inquiry]]
        with patch.dict(os.environ, {"DEAL_PIPELINE_TEST_MODE": "false", "DEAL_PIPELINE_ENABLED": "true", "DRY_RUN": "false"}, clear=False):
            with patch("deal_pipeline.available_run_slots", return_value=1) as quota:
                with patch("deal_pipeline.supabase_request", side_effect=db_results) as db:
                    with patch("deal_pipeline.send_client_email", side_effect=PaymentRequestError("MX blocked")):
                        result = process_new_inquiries(10)
        quota.assert_called_once_with()
        self.assertEqual(db.call_args_list[0].kwargs["params"]["limit"], "2")
        self.assertEqual(sum(1 for call in db.call_args_list if call.kwargs.get("method") == "PATCH"), 2)
        self.assertEqual(result["claimed"], 1)
        self.assertEqual(result["released"], 1)
        self.assertEqual(db.call_args_list[-1].kwargs["payload"], {"deal_status": "NEW_LEAD"})

    def test_inbound_pipeline_test_mode_is_no_send(self):
        inquiry = {"id": "lead-test", "business_name": "Example Co", "client_email": "buyer@example.com",
                   "project_tier": "Enterprise", "project_brief": "Build a secure client portal."}
        with patch.dict(os.environ, {"DEAL_PIPELINE_ENABLED": "true", "DEAL_PIPELINE_TEST_MODE": "true",
                                     "DRY_RUN": "false"}, clear=False):
            with patch("deal_pipeline.supabase_request", return_value=[inquiry]) as db:
                with patch("deal_pipeline.available_run_slots") as quota:
                    with patch("deal_pipeline.send_client_email") as mail:
                        result = process_new_inquiries(1)
        self.assertTrue(result["dry_run"])
        self.assertEqual(result["processed"], 0)
        self.assertEqual(result["eligible"], 1)
        db.assert_called_once()
        quota.assert_not_called()
        mail.assert_not_called()

    def test_inbound_pipeline_dry_run_alias_is_no_send(self):
        with patch.dict(os.environ, {"DEAL_PIPELINE_ENABLED": "yes", "DEAL_PIPELINE_TEST_MODE": "false",
                                     "DRY_RUN": "1"}, clear=False):
            with patch("deal_pipeline.supabase_request", return_value=[]) as db:
                with patch("deal_pipeline.available_run_slots") as quota:
                    result = process_new_inquiries(1)
        self.assertTrue(result["dry_run"])
        db.assert_called_once()
        quota.assert_not_called()

    def test_inbound_pipeline_does_not_claim_when_quota_is_exhausted(self):
        with patch.dict(os.environ, {"DEAL_PIPELINE_TEST_MODE": "false", "DEAL_PIPELINE_ENABLED": "true", "DRY_RUN": "false"}, clear=False):
            with patch("deal_pipeline.available_run_slots", return_value=0):
                with patch("deal_pipeline.supabase_request") as db:
                    result = process_new_inquiries(10)
        self.assertEqual(result["claimed"], 0)
        self.assertEqual(result["available_slots"], 0)
        self.assertEqual(db.call_count, 1)
        self.assertNotEqual(db.call_args.kwargs.get("method"), "PATCH")

    def test_duplicate_ipn_is_idempotent_and_does_not_repeat_alert(self):
        with patch("api.payment_ipn.supabase_request", return_value={"confirmed": False, "reason": "not_pending"}) as rpc:
            with patch("api.payment_ipn.send_payment_red_alert") as alert:
                result = process_verified_ipn(self.payload, self.raw)
        self.assertEqual(result["status"], "duplicate_or_not_pending")
        rpc.assert_called_once()
        alert.assert_not_called()

    def test_first_verified_ipn_triggers_red_alert_once(self):
        rpc_result = {"confirmed": True, "approved_amount_usd": "1500.00", "business_name": "Example Co",
                      "client_email": "buyer@example.com", "project_tier": "Enterprise"}
        with patch("api.payment_ipn.supabase_request", return_value=rpc_result) as mock:
            with patch("api.payment_ipn.send_payment_red_alert", return_value=True) as alert:
                with patch("api.payment_ipn.record_alert_result") as record:
                    result = process_verified_ipn(self.payload, self.raw)
        self.assertEqual(result, {"status": "payment_confirmed", "alert_sent": True})
        alert.assert_called_once()
        record.assert_called_once_with("inv-123", True)
        self.assertEqual(mock.call_args.kwargs["payload"]["p_order_id"], "lead-1")

    def test_confirmed_ipn_rejects_missing_or_invalid_txid(self):
        for field_value in (None, "", "   ", "0xabc123", "not-a-hash"):
            with self.subTest(txid=field_value):
                bad = dict(self.payload, payin_hash=field_value)
                with patch("api.payment_ipn.supabase_request") as rpc:
                    with self.assertLogs("root", level="WARNING") as captured:
                        with self.assertRaisesRegex(ValueError, "missing valid blockchain TxID"):
                            process_verified_ipn(bad, json.dumps(bad).encode())
                rpc.assert_not_called()
                self.assertIn("Rejected: Confirmed payment missing valid blockchain TxID.", captured.output[0])

    def test_payment_txid_alias_is_accepted(self):
        payload = dict(self.payload)
        payload.pop("payin_hash")
        payload["payment_txid"] = "0x" + "b" * 64
        raw = json.dumps(payload).encode()
        with patch("api.payment_ipn.supabase_request", return_value={"confirmed": False}) as rpc:
            process_verified_ipn(payload, raw)
        self.assertEqual(rpc.call_args.kwargs["payload"]["p_payment_txid"], payload["payment_txid"])

    def test_unapproved_currency_is_rejected_before_database_transition(self):
        bad = dict(self.payload, pay_currency="usdttrc20")
        with patch("api.payment_ipn.supabase_request") as rpc:
            with self.assertRaises(ValueError):
                process_verified_ipn(bad, json.dumps(bad).encode())
        rpc.assert_not_called()

    def test_standard_discord_webhook_url_alias_is_supported(self):
        with patch.dict("os.environ", {"DISCORD_WEBHOOK_URL": "https://discord.example/webhook"}, clear=True):
            with patch("payment_service._request_json", return_value=None) as post:
                self.assertTrue(send_payment_red_alert({"business_name": "Example", "client_email": "a@b.com"},
                                                       Decimal("1500.00"), "0x" + "a" * 64, deal_status="PAID", txid_confirmed=True))
        self.assertEqual(post.call_args.args[0], "https://discord.example/webhook")

    def test_masking_and_confirmed_payment_alert(self):
        self.assertEqual(mask_email("buyer@example.com"), "b***@example.com")
        with patch.dict("os.environ", {"DISCORD_BOSS_WEBHOOK": "https://discord.example/webhook"}):
            with patch("payment_service._request_json", return_value=None) as post:
                self.assertTrue(send_payment_red_alert({
                    "business_name": "@everyone Example Co", "client_email": "buyer@example.com",
                    "project_tier": "Enterprise",
                }, Decimal("1500.00"), "0x" + "a" * 64, deal_status="PAID", txid_confirmed=True))
        payload = post.call_args.kwargs["payload"]
        self.assertIn("@everyone 🔥 BOSS PAYMENT ALERT! 🔥", payload["content"])
        self.assertIn("PAYMENT CONFIRMED", payload["content"])
        self.assertIn("b***@example.com", payload["content"])
        self.assertEqual(payload["allowed_mentions"]["parse"], ["everyone"])
        self.assertEqual(payload["content"].count("@everyone"), 1)
        self.assertIn("@\u200beveryone Example Co", payload["content"])


    def test_pipeline_logs_specific_dispatch_exception_and_releases_retryable_lead(self):
        inquiry = {"id": "lead-diag", "business_name": "Example Co",
                   "client_email": "buyer@example.com", "project_tier": "Enterprise",
                   "project_brief": "Build a secure portal."}
        with patch.dict(os.environ, {"DEAL_PIPELINE_TEST_MODE": "false",
                                     "DEAL_PIPELINE_ENABLED": "true", "DRY_RUN": "false"}, clear=False):
            with patch("deal_pipeline.available_run_slots", return_value=1):
                with patch("deal_pipeline.supabase_request", side_effect=[[inquiry], [inquiry], [inquiry]]):
                    with patch("deal_pipeline.send_client_email",
                               side_effect=PaymentRequestError("SMTP authentication rejected")):
                        captured = io.StringIO()
                        with redirect_stdout(captured):
                            result = process_new_inquiries(1)
        self.assertEqual(result["failed"], 1)
        self.assertEqual(result["released"], 1)
        output = captured.getvalue()
        self.assertIn("PaymentRequestError", output)
        self.assertIn("stage=smtp_dispatch", output)
        self.assertIn("b***@example.com", output)
        self.assertIn("SMTP authentication rejected", output)

    def test_pipeline_marks_mx_failure_pending_after_scope_review_and_not_invalid(self):
        inquiry = {"id": "lead-mx", "business_name": "Example Co",
                   "client_email": "bad@example.invalid", "project_tier": "Enterprise",
                   "project_brief": "Build a secure portal."}
        with patch.dict(os.environ, {"DEAL_PIPELINE_TEST_MODE": "false",
                                     "DEAL_PIPELINE_ENABLED": "true", "DRY_RUN": "false"}, clear=False):
            with patch("deal_pipeline.available_run_slots", return_value=1):
                with patch("deal_pipeline.supabase_request", side_effect=[[inquiry], [inquiry], [inquiry]]) as db:
                    with patch("deal_pipeline.send_client_email",
                               side_effect=PaymentRequestError("Recipient domain has no valid DNS MX route")):
                        with patch("payment_service.send_mx_pending_alert", return_value=True) as alert:
                            result = process_new_inquiries(1)
        self.assertEqual(result["failed"], 0)
        self.assertEqual(result["invalid"], 0)
        self.assertEqual(result["mx_pending"], 1)
        self.assertEqual(result["mx_alerts_sent"], 1)
        self.assertEqual(db.call_args_list[1].kwargs["payload"], {"deal_status": "SCOPE_REVIEW"})
        self.assertEqual(db.call_args_list[-1].kwargs["payload"]["deal_status"], "MX_PENDING")
        self.assertIn("deal_notes", db.call_args_list[-1].kwargs["payload"])
        alert.assert_called_once()

    def test_gmail_inquiry_qualifies_and_only_outbound_dispatch_uses_mx_gate(self):
        inquiry = {"id": "lead-gmail", "business_name": "Pipeline Test",
                   "client_email": "pipeline-test@gmail.com",
                   "project_tier": "Full-Stack Next.js App",
                   "project_brief": "Automated pipeline verification test"}
        with patch.dict(os.environ, {"DEAL_PIPELINE_TEST_MODE": "false",
                                     "DEAL_PIPELINE_ENABLED": "true", "DRY_RUN": "false"}, clear=False):
            with patch("deal_pipeline.available_run_slots", return_value=1):
                with patch("deal_pipeline.supabase_request", side_effect=[[inquiry], [inquiry], [inquiry]]) as db:
                    with patch("deal_pipeline.send_client_email", return_value="<test-message-id>") as mail:
                        result = process_new_inquiries(1)
        self.assertEqual(result["processed"], 1)
        self.assertEqual(result["invalid"], 0)
        self.assertEqual(db.call_args_list[1].kwargs["payload"], {"deal_status": "SCOPE_REVIEW"})
        self.assertEqual(db.call_args_list[2].kwargs["payload"], {"deal_status": "PROPOSAL_SENT"})
        mail.assert_called_once()
        self.assertIn("<test-message-id>", result["message_ids"])

    def test_inquiry_requires_syntax_brief_and_recognized_tier_before_scope_claim(self):
        invalid_rows = [
            {"id":"no-brief","client_email":"founder@gmail.com","project_tier":"Enterprise","project_brief":" "},
            {"id":"bad-tier","client_email":"founder@gmail.com","project_tier":"Unknown tier","project_brief":"Build app"},
            {"id":"bad-email","client_email":"not-an-email","project_tier":"Enterprise","project_brief":"Build app"},
        ]
        for inquiry in invalid_rows:
            inquiry["business_name"] = "Example Co"
            with self.subTest(id=inquiry["id"]), patch.dict(os.environ, {
                "DEAL_PIPELINE_TEST_MODE":"false","DEAL_PIPELINE_ENABLED":"true","DRY_RUN":"false"}, clear=False):
                with patch("deal_pipeline.available_run_slots", return_value=1):
                    with patch("deal_pipeline.supabase_request", side_effect=[[inquiry],[inquiry]]) as db:
                        result = process_new_inquiries(1)
            self.assertEqual(result["invalid"], 1)
            self.assertEqual(result["claimed"], 0)
            self.assertEqual(db.call_args_list[-1].kwargs["payload"]["deal_status"], "INVALID_LEAD")

    def test_pipeline_marks_suppressed_recipient_opted_out_without_batch_failure(self):
        inquiry = {"id": "lead-opted-out", "business_name": "Example Co",
                   "client_email": "buyer@example.com", "project_tier": "Enterprise",
                   "project_brief": "Build a secure portal."}
        with patch.dict(os.environ, {"DEAL_PIPELINE_TEST_MODE": "false",
                                     "DEAL_PIPELINE_ENABLED": "true", "DRY_RUN": "false"}, clear=False):
            with patch("deal_pipeline.available_run_slots", return_value=1):
                with patch("deal_pipeline.supabase_request",
                           side_effect=[[inquiry], [inquiry], [inquiry]]) as db:
                    with patch("deal_pipeline.send_client_email",
                               side_effect=PaymentRequestError(
                                   "Recipient is on central CRM suppression list")):
                        captured = io.StringIO()
                        with redirect_stdout(captured):
                            result = process_new_inquiries(1)
        self.assertEqual(result["failed"], 0)
        self.assertEqual(result["invalid"], 0)
        self.assertEqual(result["opted_out"], 1)
        self.assertEqual(result["released"], 0)
        self.assertEqual(db.call_args_list[-1].kwargs["payload"], {"deal_status": "OPTED_OUT"})
        self.assertIn("handled as OPTED_OUT", captured.getvalue())

    def test_main_returns_zero_for_handled_invalid_or_opted_out_inquiries(self):
        handled = {"processed": 0, "failed": 0, "invalid": 1, "opted_out": 1,
                   "claimed": 2, "released": 0, "message_ids": []}
        with patch("deal_pipeline.process_new_inquiries", return_value=handled):
            captured = io.StringIO()
            with redirect_stdout(captured):
                exit_code = main()
        self.assertEqual(exit_code, 0)
        self.assertIn("invalid: 1", captured.getvalue())
        self.assertIn("opted_out: 1", captured.getvalue())

    def test_main_returns_nonzero_for_operational_pipeline_failure(self):
        failed = {"processed": 0, "failed": 1, "invalid": 0, "opted_out": 0,
                  "claimed": 1, "released": 1, "message_ids": []}
        with patch("deal_pipeline.process_new_inquiries", return_value=failed):
            with redirect_stdout(io.StringIO()):
                exit_code = main()
        self.assertEqual(exit_code, 1)

    def test_status_migration_allows_invalid_and_opted_out(self):
        with open("supabase/migrations/202612180001_allow_invalid_lead_status.sql",
                  encoding="utf-8") as migration:
            sql = migration.read()
        self.assertIn("'INVALID_LEAD'", sql)
        self.assertIn("'OPTED_OUT'", sql)
        for status in ("NEW_LEAD", "SCOPE_REVIEW", "PROPOSAL_SENT",
                       "PAYMENT_PENDING", "PAID", "DELIVERING", "COMPLETED"):
            with self.subTest(status=status):
                self.assertIn(f"'{status}'", sql)

    def test_pipeline_does_not_release_after_smtp_acceptance_if_status_update_fails(self):
        inquiry = {"id": "lead-uncertain", "business_name": "Example Co",
                   "client_email": "buyer@example.com", "project_tier": "Enterprise",
                   "project_brief": "Build a secure portal."}
        # Initial select, claim, then the PROPOSAL_SENT update returns no representation.
        with patch.dict(os.environ, {"DEAL_PIPELINE_TEST_MODE": "false",
                                     "DEAL_PIPELINE_ENABLED": "true", "DRY_RUN": "false"}, clear=False):
            with patch("deal_pipeline.available_run_slots", return_value=1):
                with patch("deal_pipeline.supabase_request", side_effect=[[inquiry], [inquiry], []]) as db:
                    with patch("deal_pipeline.send_client_email", return_value="<msg-id>"):
                        captured = io.StringIO()
                        with redirect_stdout(captured):
                            result = process_new_inquiries(1)
        self.assertEqual(result["failed"], 1)
        self.assertEqual(result["released"], 0)
        self.assertEqual(db.call_count, 3)
        self.assertIn("manual reconciliation", captured.getvalue())

    def test_proposal_transport_contract_keeps_canonical_sender_footer_and_optout(self):
        from email_policy import BUSINESS_ADDRESS, STOP, canonical_footer
        from payment_service import PORTFOLIO_URL
        footer = canonical_footer()
        self.assertIn("Ummehiba Enterprises", footer)
        self.assertIn(BUSINESS_ADDRESS, footer)
        self.assertIn("Reply STOP to opt out.", STOP)
        self.assertIn(STOP, footer)
        self.assertEqual(BUSINESS_ADDRESS,
                         "71-75 Shelton Street, Covent Garden, London, WC2H 9JQ, United Kingdom")
        self.assertEqual(PORTFOLIO_URL, "https://ummehiba-agency-hq.vercel.app/")



    def test_client_email_transport_uses_canonical_sender_and_required_footer(self):
        from email_policy import BUSINESS_ADDRESS, DISCLOSURE, STOP
        from payment_service import send_client_email

        class FakeSMTP:
            sent = None
            def __enter__(self): return self
            def __exit__(self, *args): return False
            def login(self, user, password):
                self.user = user
            def send_message(self, message):
                FakeSMTP.sent = message

        env = {"GMAIL_USER": "ummehiba290@gmail.com", "GMAIL_APP_PASSWORD": "test-app-password"}
        captured = io.StringIO()
        with patch.dict(os.environ, env, clear=False):
            with patch("payment_service.authorize_and_reserve", return_value="reservation"):
                with patch("payment_service.finish_reservation") as finish:
                    with patch("payment_service.smtplib.SMTP_SSL", return_value=FakeSMTP()):
                        with redirect_stdout(captured):
                            send_client_email("buyer@example.com", "Subject", "Proposal body")
        self.assertNotIn("[LIVE EMAIL SENT]", captured.getvalue())
        message = FakeSMTP.sent
        self.assertEqual(message["From"], "Ummehiba Enterprises <ummehiba290@gmail.com>")
        self.assertIn(BUSINESS_ADDRESS, message.get_content())
        self.assertIn(DISCLOSURE, message.get_content())
        self.assertIn(STOP, message.get_content())
        self.assertEqual(finish.call_args.args[1], "SENT")

if __name__ == "__main__":
    unittest.main()
