import unittest
from datetime import datetime, timezone, timedelta

from reputation_ramp import evaluate_email_ramp, rolling_attempts_in_last_24h, reconcile_ghost_bounces


class TestReputationRamp(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 9, 12, tzinfo=timezone.utc)

    def attempts(self, count, status="SENT"):
        stamp = (self.now - timedelta(days=1)).isoformat()
        return [{"attempted_at": stamp, "status": status, "email": f"u{i}@example.org"} for i in range(count)]

    def test_new_sender_starts_at_probation_twelve_attempt_cap(self):
        result = evaluate_email_ramp([], [], self.now)
        self.assertEqual(result["daily_cap"], 12)
        self.assertEqual(result["stage"], "probation_12")
        self.assertEqual(result["automatic_ceiling"], 24)

    def test_clean_sender_remains_on_probation_until_two_clean_runs(self):
        attempts = [{"attempted_at": (self.now - timedelta(hours=48)).isoformat(),
                     "sent_at": (self.now - timedelta(hours=48)).isoformat(), "status": "SENT"}]
        self.assertEqual(evaluate_email_ramp(attempts, [], self.now)["daily_cap"], 12)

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
        self.assertEqual(result["daily_cap"], 12)
        self.assertEqual(result["stage"], "probation_12")
        self.assertFalse(result["quality_ok"])

    def test_opt_out_rate_freezes_at_base_cap(self):
        leads = [{"status": "OPTED_OUT", "last_updated": self.now.isoformat()}]
        result = evaluate_email_ramp(self.attempts(30), leads, self.now)
        self.assertEqual(result["daily_cap"], 6)
        self.assertEqual(result["stage"], "deliverability_guard_6")

    def test_old_attempts_do_not_reduce_probation_cap(self):
        attempts = [{"attempted_at": (self.now - timedelta(days=31)).isoformat(), "status": "SENT"} for _ in range(200)]
        self.assertEqual(evaluate_email_ramp(attempts, [], self.now)["daily_cap"], 12)

    def test_legacy_ghost_bounce_is_not_counted_or_allowed_to_freeze_ramp(self):
        attempts = self.attempts(30)
        attempts[0]["status"] = "BOUNCED"
        result = evaluate_email_ramp(attempts, [], self.now)
        self.assertEqual(result["bounced_30d"], 0)
        self.assertTrue(result["quality_ok"])
        self.assertEqual(result["daily_cap"], 12)

    def test_unverified_bounce_is_preserved_and_flagged_for_review(self):
        attempts = [{"email": "ghost@example.org", "status": "BOUNCED",
                     "attempted_at": (self.now - timedelta(days=1)).isoformat()}]
        leads = [{"email": "ghost@example.org", "status": "BOUNCED"}]
        crm = {"suppression_list": []}
        pending = reconcile_ghost_bounces(attempts, leads, self.now, crm_state=crm)
        self.assertEqual(pending, 1)
        self.assertEqual(attempts[0]["status"], "BOUNCED")
        self.assertEqual(attempts[0]["bounce_audit_status"], "UNVERIFIED_PENDING_REVIEW")
        self.assertIn("ghost@example.org", crm["suppression_list"])
        self.assertEqual(leads[0]["status"], "BOUNCED_SUPPRESSED")
        self.assertEqual(crm["bounce_suppression_records"][0]["status"], "BOUNCED_SUPPRESSED")

    def test_probation_and_bounce_isolation_do_not_halt_healthy_queue(self):
        from reputation_ramp import record_probation_run
        attempts = [{"email": "bad@example.org", "status": "BOUNCED",
                     "attempted_at": (self.now - timedelta(days=1)).isoformat()}]
        bounced = {"email": "bad@example.org", "status": "BOUNCED"}
        healthy = {"email": "good@example.org", "status": "READY_FOR_DISPATCH", "is_eligible": True, "outreach_ready": True}
        crm = {"suppression_list": []}
        reconcile_ghost_bounces(attempts, [bounced, healthy], self.now, crm_state=crm)
        self.assertEqual(bounced["status"], "BOUNCED_SUPPRESSED")
        self.assertEqual(healthy["status"], "READY_FOR_DISPATCH")
        self.assertTrue(healthy["outreach_ready"])
        state = {"phase": 1, "consecutive_clean_runs": 0}
        self.assertEqual(evaluate_email_ramp([], [], self.now, state)["daily_cap"], 12)
        record_probation_run(state, "run-1", 0)
        record_probation_run(state, "run-2", 0)
        self.assertEqual(evaluate_email_ramp([], [], self.now, state)["daily_cap"], 24)
        immediate_bounce = [{
            "email": "bounced@example.org",
            "status": "BOUNCED",
            "attempted_at": self.now.isoformat(),
            "sent_at": (self.now - timedelta(hours=1)).isoformat(),
            "bounced_at": self.now.isoformat(),
            "bounce_received_at": self.now.isoformat(),
            "message_id": "<campaign@example.org>",
            "bounce_original_message_id": "<campaign@example.org>",
        }]
        self.assertEqual(evaluate_email_ramp(immediate_bounce, [], self.now, state, current_bounce_count=1)["daily_cap"], 12)
        record_probation_run(state, "run-3", 1)
        self.assertEqual(evaluate_email_ramp([], [], self.now, state)["daily_cap"], 12)
        self.assertEqual(state["consecutive_clean_runs"], 0)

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
