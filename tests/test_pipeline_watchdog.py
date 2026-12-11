import unittest
from unittest.mock import Mock
from pipeline_watchdog import discover_with_fallback, summarize_repairs


class PipelineWatchdogTests(unittest.TestCase):
    def test_fallback_runs_when_primary_is_empty(self):
        events = []
        result = discover_with_fallback(lambda: [], lambda: [{"domain": "example.com"}], events, "Hunter")
        self.assertEqual(len(result), 1)
        self.assertIn("DDG fallback activated", events[0])

    def test_fallback_runs_after_primary_timeout(self):
        events = []
        def timeout():
            raise TimeoutError()
        result = discover_with_fallback(timeout, lambda: [{"domain": "example.org"}], events, "OSM")
        self.assertEqual(result[0]["domain"], "example.org")
        self.assertIn("TimeoutError", events[0])

    def test_fallback_failure_is_reported_without_fabricating_leads(self):
        events = []
        def fail():
            raise OSError()
        self.assertEqual(discover_with_fallback(fail, fail, events, "Hunter"), [])
        self.assertIn("fallback failed", events[0])

    def test_summary_reports_only_verified_counts_supplied_by_caller(self):
        text = summarize_repairs(["Hunter: DDG fallback activated."], archived_count=2, ready_count=1)
        self.assertIn("Archived stale/non-target records: 2", text)
        self.assertIn("dispatch-ready leads after all gates: 1", text)


if __name__ == "__main__":
    unittest.main()
