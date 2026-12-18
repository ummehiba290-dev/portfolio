import unittest
from datetime import datetime, timezone

from public_metrics_publisher import build_public_metrics


class PublicMetricsPublisherTests(unittest.TestCase):
    def test_builds_aggregate_metrics_and_increments_run_count(self):
        payload = build_public_metrics(
            {"total_mails_sent": 17, "email_ramp_daily_limit": 24, "total_leads_analyzed": 61},
            previous_total_runs=760,
            run_status="success",
            now=datetime(2026, 12, 19, tzinfo=timezone.utc),
        )
        self.assertEqual(payload["total_runs_completed"], 761)
        self.assertEqual(payload["lifetime_dispatches_count"], 17)
        self.assertEqual(payload["engine_ramp_capacity"], "24/day")
        self.assertEqual(payload["system_health_status"], "OPERATIONAL")
        self.assertEqual(payload["verified_service_availability"], "NOT_MEASURED")

    def test_failed_run_is_degraded(self):
        payload = build_public_metrics({}, previous_total_runs=3, run_status="failure")
        self.assertEqual(payload["system_health_status"], "DEGRADED")
        self.assertEqual(payload["total_runs_completed"], 4)

    def test_public_payload_contains_no_personal_or_domain_fields(self):
        payload = build_public_metrics({"business_name": "PRIVATE", "email": "private@example.com", "domain": "private.example"})
        serialized = str(payload)
        self.assertNotIn("PRIVATE", serialized)
        self.assertNotIn("private@example.com", serialized)
        self.assertNotIn("private.example", serialized)
        self.assertFalse({"client_name", "client_email", "domain"} & set(payload))


if __repo_test__ if False else True:
    pass

if __name__ == "__main__":
    unittest.main()
