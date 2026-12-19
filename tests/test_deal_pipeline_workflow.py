import os
import unittest
from unittest.mock import patch

import deal_pipeline


class TestDealPipelineWorkflow(unittest.TestCase):
    def test_disabled_pipeline_is_noop(self):
        with patch.dict(os.environ, {"DEAL_PIPELINE_ENABLED": "false"}, clear=False):
            with patch("deal_pipeline.supabase_request") as db, patch("deal_pipeline.send_client_email") as mail:
                result = deal_pipeline.process_new_inquiries()
        self.assertEqual(result["processed"], 0)
        self.assertIn("skipped", result)
        db.assert_not_called()
        mail.assert_not_called()

    def test_zero_new_leads_is_successful_empty_cycle(self):
        with patch.dict(os.environ, {"DEAL_PIPELINE_ENABLED": "true", "DEAL_PIPELINE_TEST_MODE": "false"}, clear=False):
            with patch("deal_pipeline.supabase_request", return_value=[]):
                result = deal_pipeline.process_new_inquiries()
        self.assertEqual(result["processed"], 0)
        self.assertEqual(result["failed"], 0)
        self.assertEqual(result["claimed"], 0)

    def test_workflow_test_mode_counts_without_claiming_or_sending(self):
        lead = {"id": "test-id", "business_name": "Test Co", "client_email": "test@example.com",
                "project_tier": "Full-Stack Next.js App", "project_brief": "Build a test web application."}
        with patch.dict(os.environ, {"DEAL_PIPELINE_ENABLED": "true", "DEAL_PIPELINE_TEST_MODE": "true"}, clear=False):
            with patch("deal_pipeline.supabase_request", return_value=[lead]) as db, patch("deal_pipeline.send_client_email") as mail:
                result = deal_pipeline.process_new_inquiries()
        self.assertTrue(result["dry_run"])
        self.assertEqual(result["eligible"], 1)
        self.assertEqual(result["processed"], 0)
        self.assertEqual(db.call_count, 1)
        mail.assert_not_called()

    def test_workflow_processes_lead_and_records_smtp_message_id(self):
        lead = {"id": "test-id", "business_name": "Test Co", "client_email": "test@example.com",
                "project_tier": "Full-Stack Next.js App", "project_brief": "Build a test web application."}
        with patch.dict(os.environ, {"DEAL_PIPELINE_ENABLED": "true", "DEAL_PIPELINE_TEST_MODE": "false"}, clear=False):
            with patch("deal_pipeline.available_run_slots", return_value=1):
                with patch("deal_pipeline.supabase_request", side_effect=[[lead], [lead], [lead]]) as db:
                    with patch("deal_pipeline.send_client_email", return_value="<test-message-id@example.com>") as mail:
                        result = deal_pipeline.process_new_inquiries()
        self.assertEqual(result["processed"], 1)
        self.assertEqual(result["failed"], 0)
        self.assertEqual(result["message_ids"], ["<test-message-id@example.com>"])
        mail.assert_called_once()
        self.assertEqual(db.call_count, 3)


if __name__ == "__main__":
    unittest.main()
