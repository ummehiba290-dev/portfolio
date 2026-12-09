import json
import tempfile
import unittest
from unittest.mock import patch

from developer_agent import parse_model_output, validate_generated_files, generate_project

GOOD_HTML = """<!doctype html><html><head><title>Demo</title><meta name="viewport" content="width=device-width, initial-scale=1"></head><body><main><h1>Demo</h1></main></body></html>"""


class TestDeveloperAgent(unittest.TestCase):
    def test_accepts_mobile_ready_allowlisted_project(self):
        files = validate_generated_files({"index.html": GOOD_HTML, "style.css": "body { margin: 0; }"})
        self.assertIn("index.html", files)

    def test_rejects_missing_mobile_viewport_or_main(self):
        with self.assertRaises(ValueError):
            validate_generated_files({"index.html": "<html><head><title>x</title></head><body><h1>x</h1></body></html>"})

    def test_rejects_path_traversal_and_unapproved_files(self):
        with self.assertRaises(ValueError):
            validate_generated_files({"../secrets.txt": "no", "index.html": GOOD_HTML})
        with self.assertRaises(ValueError):
            validate_generated_files({"index.html": GOOD_HTML, "package.json": "{}"})

    def test_rejects_inline_script(self):
        html = GOOD_HTML.replace("</main>", "<script>alert(1)</script></main>")
        with self.assertRaises(ValueError):
            validate_generated_files({"index.html": html})

    def test_allows_only_deferred_local_app_js(self):
        html = GOOD_HTML.replace("</head>", '<script src="app.js" defer></script></head>')
        files = validate_generated_files({"index.html": html, "app.js": "document.documentElement.dataset.ready = 'true';"})
        self.assertIn("app.js", files)

    def test_rejects_inline_script_body_with_allowed_src(self):
        html = GOOD_HTML.replace("</head>", '<script src="app.js" defer>alert(1)</script></head>')
        with self.assertRaises(ValueError):
            validate_generated_files({"index.html": html, "app.js": "void 0;"})

    def test_rejects_inline_event_handlers(self):
        html = GOOD_HTML.replace("<h1>", '<h1 onclick="alert(1)">')
        with self.assertRaises(ValueError):
            validate_generated_files({"index.html": html})

    def test_parses_json_response(self):
        raw = json.dumps({"files": {"index.html": GOOD_HTML, "style.css": "body{}"}})
        self.assertEqual(set(parse_model_output(raw)), {"index.html", "style.css"})

    def test_rejects_invalid_json_shape(self):
        with self.assertRaises(ValueError):
            parse_model_output('{"files": {"../../x": "bad"}}')

    def test_parses_fenced_json_response(self):
        raw = "```json\n" + json.dumps({"files": {"index.html": GOOD_HTML}}) + "\n```"
        self.assertIn("index.html", parse_model_output(raw))

    def test_parses_json_with_trailing_provider_text(self):
        raw = json.dumps({"files": {"index.html": GOOD_HTML}}) + "\\nGeneration complete."
        self.assertIn("index.html", parse_model_output(raw))

    def test_rejects_concatenated_json_objects(self):
        raw = json.dumps({"files": {"index.html": GOOD_HTML}}) + json.dumps({"ignored": True})
        with self.assertRaises(ValueError):
            parse_model_output(raw)

    @patch("developer_agent.generate_text", side_effect=["not json", "still not json"])
    def test_uses_validated_static_fallback_when_ai_and_repair_fail(self, mocked):
        with tempfile.TemporaryDirectory() as temp:
            result = generate_project("Build a simple clinic website with verified details later.", temp)
            self.assertEqual(set(result), {"index.html", "style.css", "app.js"})
            self.assertEqual(set(__import__("os").listdir(temp)), {"index.html", "style.css", "app.js"})
            self.assertEqual(mocked.call_count, 2)

    @patch.dict("os.environ", {"REQUIRE_AI_GENERATION": "true"})
    @patch("developer_agent.generate_text", side_effect=["not json", "still not json"])
    def test_strict_client_delivery_refuses_static_fallback(self, mocked):
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaisesRegex(RuntimeError, "refusing to deploy a static fallback"):
                generate_project("Build a simple clinic website with verified details later.", temp)
            self.assertEqual(__import__("os").listdir(temp), [])
            self.assertEqual(mocked.call_count, 2)

    @patch("developer_agent.generate_text", return_value=json.dumps({"files": {"index.html": GOOD_HTML}}))
    def test_writes_only_allowlisted_files(self, mocked):
        with tempfile.TemporaryDirectory() as temp:
            result = generate_project("Build a simple clinic website with contact details placeholder.", temp)
            self.assertIn("index.html", result)
            mocked.assert_called_once()


if __name__ == "__main__":
    unittest.main()
