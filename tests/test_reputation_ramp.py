import unittest
from datetime import datetime, timezone, timedelta

from reputation_ramp import evaluate_email_ramp, rolling_attempts_in_last_24h, reconcile_ghost_bounces


class TestReputationRamp(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 9, 12, tzinfo=timezone.utc)

    def attempts(self, count, status="SENT"):
        stamp = (self.now - timedelta(days=1)).isoformat()
        return [{"attempted_at": stamp, "status": status, "email": f"u{i}@example.org"} for i in range(count)]

    def test_new_sender_starts_at_24_without_volume_warmup(self):
        result = evaluate_email_ramp([], [], self.now)
        self.assertEqual(result["daily_cap"], 24)
        self.assertEqual(result["stage"], "standard_24")
        self.assertEqual(result["automatic_ceiling"], 24)

    def test_clean_sender_keeps_24_cap_without_volume_threshold(self):
        self.assertEqual(evaluate_email_ramp(self.attempts(1), [], self.now)["daily_cap"], 24)
        self.assertEqual(evaluate_email_ramp(self.attempts(30), [], self.now)["daily_cap"], 24)
        self.assertEqual(evaluate_email_ramp(self.attempts(150), [], self.now)["daily_cap"], 24)

    def test_bounce_rate_freezes_at_base_cap(self):
        attempts = self.attempts(30)
        attempts[0].update({
            "status": "BOUNCED", "message_id": "<campaign@ummehiba.com>",
            "sent_at": (self.now - timedelta(days=1)).isoformat(),
            "bounced_at": (self.now - timedelta(hours=23)).isoformat(),
            "bounce_original_message_id": "<campaign@ummehiba.com>",
            "bounce_received_at": (self.now - timedelta(hours=23)).isoformat(),
        })
        result = evaluate_email_ramp(attempts, [], self.now)
        self.assertEqual(result["daily_cap"], 6)
        self.assertEqual(result["stage"], "deliverability_guard_6")
        self.assertFalse(result["quality_ok"])

    def test_opt_out_rate_freezes_at_base_cap(self):
        leads = [{"status": "OPTED_OUT", "last_updated": self.now.isoformat()}]
        result = evaluate_email_ramp(self.attempts(30), leads, self.now)
        self.assertEqual(result["daily_cap"], 6)
        self.assertEqual(result["stage"], "deliverability_guard_6")

    def test_old_attempts_do_not_reduce_clean_sender_cap(self):
        attempts = [{"attempted_at": (self.now - timedelta(days=31)).isoformat(), "status": "SENT"} for _ in range(200)]
        self.assertEqual(evaluate_email_ramp(attempts, [], self.now)["daily_cap"], 24)

    def test_legacy_ghost_bounce_is_not_counted_or_allowed_to_freeze_ramp(self):
        attempts = self.attempts(30)
        attempts[0]["status"] = "BOUNCED"
        result = evaluate_email_ramp(attempts, [], self.now)
        self.assertEqual(result["bounced_30d"], 0)
        self.assertTrue(result["quality_ok"])
        self.assertEqual(result["daily_cap"], 24)

    def test_reconcile_resets_unverified_ghost_bounces_and_lead_status(self):
        attempts = [{"email": "ghost@example.org", "status": "BOUNCED",
                     "attempted_at": (self.now - timedelta(days=1)).isoformat()}]
        leads = [{"email": "ghost@example.org", "status": "BOUNCED"}]
        reset = reconcile_ghost_bounces(attempts, leads, self.now)
        self.assertEqual(reset, 1)
        self.assertEqual(attempts[0]["status"], "SENT")
        self.assertEqual(leads[0]["status"], "PITCHED")
        self.assertNotIn("bounced_at", attempts[0])

    def test_rolling_24_hour_attempt_count(self):
        attempts = [
            {"attempted_at": (self.now - timedelta(hours=23)).isoformat()},
            {"attempted_at": (self.now - timedelta(hours=25)).isoformat()},
        ]
        self.assertEqual(rolling_attempts_in_last_24h(attempts, self.now), 1)

    def test_simulated_and_mock_attempts_do_not_consume_quota(self):
        attempts = [{"attempted_at": (self.now - timedelta(hours=1)).isoformat(),
                     "status": status} for status in ("SIMULATED", "MOCK", "MOCK_SENT")] * 8
        self.assertEqual(rolling_attempts_in_last_24h(attempts, self.now), 0)

    def test_pre_smtp_rejected_leads_do_not_consume_quota(self):
        attempts = [{"attempted_at": (self.now - timedelta(hours=1)).isoformat(),
                     "status": status} for status in ("DNS_FAILED", "POLICY_BLOCKED", "REJECTED", "INVALID")]
        self.assertEqual(rolling_attempts_in_last_24h(attempts, self.now), 0)

    def test_sent_and_attempting_consume_quota(self):
        attempts = [{"attempted_at": (self.now - timedelta(hours=1)).isoformat(),
                     "status": status} for status in ("SENT", "ATTEMPTING")]
        self.assertEqual(rolling_attempts_in_last_24h(attempts, self.now), 2)

    def test_conservative_default_for_unrecognized_status(self):
        attempts = [{"attempted_at": (self.now - timedelta(hours=1)).isoformat(),
                     "status": "UNRECOGNIZED"}]
        attempts.append({"attempted_at": (self.now - timedelta(hours=1)).isoformat()})
        self.assertEqual(rolling_attempts_in_last_24h(attempts, self.now), 2)


if __name__ == "__main__":
    unittest.main()
