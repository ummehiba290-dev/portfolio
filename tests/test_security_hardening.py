"""Regression tests for Gemini credential handling and scheduled workflow safety."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class GeminiCredentialHardeningTests(unittest.TestCase):
    def test_video_clients_use_header_not_query_parameter(self):
        for filename in ("video_editor.py", "video_maker.py", "video_team.py"):
            source = (ROOT / filename).read_text(encoding="utf-8")
            with self.subTest(filename=filename):
                self.assertIn("x-goog-api-key", source)
                self.assertNotIn("?key=", source)
                self.assertNotIn("&key=", source)
                self.assertNotIn("key={GEMINI_KEY}", source)

    def test_gateway_and_video_clients_share_header_convention(self):
        gateway = (ROOT / "ai_gateway.py").read_text(encoding="utf-8")
        self.assertIn('"x-goog-api-key": api_key', gateway)
        for filename in ("video_editor.py", "video_maker.py", "video_team.py"):
            with self.subTest(filename=filename):
                source = (ROOT / filename).read_text(encoding="utf-8")
                self.assertIn("x-goog-api-key", source)


class WorkflowStabilityRegressionTests(unittest.TestCase):
    def test_scheduled_workflow_is_non_cancelling_and_has_expected_cadence(self):
        workflow = (ROOT / ".github" / "workflows" / "run.yml").read_text(encoding="utf-8")
        self.assertRegex(workflow, r"(?m)^\\s*cron:\\s*['\"]42 \\*/2 \\* \\* \\*['\"]")
        self.assertRegex(workflow, r"(?m)^\\s*cancel-in-progress:\\s*false\\s*$")

    def test_workflow_declares_required_production_credentials_and_audit_guard(self):
        workflow = (ROOT / ".github" / "workflows" / "run.yml").read_text(encoding="utf-8")
        for setting in ("CRM_ENCRYPTION_KEY", "GEMINI_API_KEY", "ENABLE_AUTONOMOUS_OUTREACH", "AUDIT_MODE"):
            with self.subTest(setting=setting):
                self.assertIn(setting, workflow)
        self.assertIn("python preflight.py", workflow)
        self.assertIn("python -m unittest discover", workflow)

    def test_raw_video_is_not_required_by_public_pages_or_scheduled_workflow(self):
        public_pages = [ROOT / name for name in ("index.html", "dashboard.html", "meeting.html")]
        workflow = ROOT / ".github" / "workflows" / "run.yml"
        for path in public_pages + [workflow]:
            with self.subTest(path=str(path.relative_to(ROOT))):
                self.assertNotIn("raw_video.mp4", path.read_text(encoding="utf-8"))
        self.assertFalse((ROOT / "raw_video.mp4").exists())


if __name__ == "__main__":
    unittest.main()
