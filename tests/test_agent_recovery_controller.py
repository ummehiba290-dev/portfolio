import unittest
from unittest.mock import Mock
from agent_recovery_controller import AgentRecoveryController, retry_transient, sanitize_pending_queue


class AgentRecoveryControllerTests(unittest.TestCase):
    def test_monitors_all_four_agents(self):
        events = []
        controller = AgentRecoveryController(events)
        for agent in controller.AGENTS:
            controller.observe(agent, "healthy", "test")
        self.assertEqual(set(controller.snapshot()), set(controller.AGENTS))
        self.assertIn("Hunter=HEALTHY", controller.summary())

    def test_cycle_completion_marks_idle_strategist_healthy(self):
        controller = AgentRecoveryController([])
        controller.observe("Strategist", "STARTED", "run initialized")
        self.assertTrue(controller.complete_if_started("Strategist", "cycle completed without eligible leads"))
        self.assertEqual(controller.snapshot()["Strategist"]["state"], "HEALTHY")
        self.assertFalse(controller.complete_if_started("Strategist", "duplicate completion"))

    def test_cycle_completion_does_not_mask_strategist_failure(self):
        controller = AgentRecoveryController([])
        controller.observe("Strategist", "DEGRADED", "draft generation failed")
        self.assertFalse(controller.complete_if_started("Strategist"))
        self.assertEqual(controller.snapshot()["Strategist"]["state"], "DEGRADED")

    def test_retry_is_bounded_and_recovers_transient_error(self):
        events = []
        operation = Mock(side_effect=[TimeoutError("temporary"), "ok"])
        result = retry_transient(operation, label="geocoder", attempts=3, delays=(0,), events=events)
        self.assertEqual(result, "ok")
        self.assertEqual(operation.call_count, 2)
        self.assertTrue(any("retry 2/3" in event for event in events))

    def test_retry_does_not_swallow_non_transient_errors(self):
        operation = Mock(side_effect=ValueError("bad input"))
        with self.assertRaises(ValueError):
            retry_transient(operation, attempts=3, delays=(0,))
        self.assertEqual(operation.call_count, 1)

    def test_retry_stops_at_three_attempts(self):
        events = []
        operation = Mock(side_effect=TimeoutError("offline"))
        with self.assertRaises(TimeoutError):
            retry_transient(operation, attempts=9, delays=(0,), events=events)
        self.assertEqual(operation.call_count, 3)

    def test_queue_sanitizer_merges_exact_duplicates_and_preserves_distinct_statuses(self):
        queue = [
            {"email": " SALES@EXAMPLE.COM ", "domain": "www.example.com", "status": "PENDING"},
            {"email": "sales@example.com", "domain": "example.com", "public_email_evidence": True},
            {"email": "other@example.com", "domain": "example.com", "status": "PENDING_COMPLIANCE_REVIEW"},
            None,
        ]
        clean, stats = sanitize_pending_queue(queue)
        self.assertEqual(len(clean), 2)
        self.assertEqual(clean[0]["status"], "PENDING")
        self.assertTrue(clean[0]["public_email_evidence"])
        self.assertEqual(clean[1]["status"], "PENDING_COMPLIANCE_REVIEW")
        self.assertEqual(stats, {"malformed": 1, "duplicates_merged": 1, "retained": 2})

    def test_degraded_agents_send_one_aggregated_red_alert(self):
        from agent_recovery_controller import alert_degraded_agents
        notifier = Mock(return_value=True)
        events = []
        result = alert_degraded_agents({
            "Hunter": {"state": "DEGRADED"},
            "Strategist": {"state": "HEALTHY"},
            "Closer": {"state": "BLOCKED"},
        }, notifier, events)
        self.assertEqual(result["degraded_agents"], {"Hunter": "DEGRADED", "Closer": "BLOCKED"})
        self.assertTrue(result["alert_delivered"])
        notifier.assert_called_once()
        self.assertIn("Hunter=DEGRADED", str(notifier.call_args))
        self.assertTrue(any("RED ALERT delivered" in event for event in events))

    def test_healthy_agents_do_not_send_red_alert(self):
        from agent_recovery_controller import alert_degraded_agents
        notifier = Mock(return_value=True)
        result = alert_degraded_agents({"Hunter": {"state": "HEALTHY"}}, notifier, [])
        self.assertIsNone(result["alert_delivered"])
        notifier.assert_not_called()

    def test_red_alert_delivery_failure_is_recorded_without_raising(self):
        from agent_recovery_controller import alert_degraded_agents
        notifier = Mock(side_effect=TimeoutError("discord offline"))
        events = []
        result = alert_degraded_agents({"Hunter": {"state": "FAILED"}}, notifier, events)
        self.assertFalse(result["alert_delivered"])
        self.assertTrue(any("delivery raised TimeoutError" in event for event in events))


if __name__ == "__main__":
    unittest.main()
