import io
import json
import os
import unittest
import urllib.error
from unittest.mock import patch

import ai_gateway


class FakeResponse:
    def __init__(self, text):
        self.text = text

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def read(self):
        return json.dumps({"candidates": [{"content": {"parts": [{"text": self.text}]}}]}).encode("utf-8")


def http_error(status):
    return urllib.error.HTTPError(
        url="https://generativelanguage.googleapis.com/v1beta/models/test:generateContent",
        code=status, msg="mock error", hdrs=None, fp=io.BytesIO(b"{}")
    )


class TestGeminiGatewayRecovery(unittest.TestCase):
    @patch.dict(os.environ, {"GEMINI_API_KEY": "test-key", "GEMINI_MODEL": "gemini-test"})
    @patch("ai_gateway.urllib.request.urlopen", return_value=FakeResponse('{"files":{}}'))
    def test_uses_generate_content_json_mode(self, mocked):
        self.assertEqual(ai_gateway.generate_text("test", timeout=1), '{"files":{}}')
        request = mocked.call_args.args[0]
        payload = json.loads(request.data.decode("utf-8"))
        self.assertTrue(request.full_url.endswith("/models/gemini-test:generateContent"))
        self.assertEqual(payload["generationConfig"]["responseMimeType"], "application/json")
        self.assertEqual(payload["contents"][0]["parts"][0]["text"], "test")

    @patch.dict(os.environ, {"GEMINI_API_KEY": "test-key", "GEMINI_MODEL": "gemini-test", "GEMINI_FALLBACK_MODELS": "gemini-backup"})
    @patch("ai_gateway.time.sleep")
    @patch("ai_gateway.urllib.request.urlopen")
    def test_429_fails_over_to_backup_model(self, mocked, mocked_sleep):
        mocked.side_effect = [http_error(429), FakeResponse("backup response")]
        self.assertEqual(ai_gateway.generate_text("test", timeout=1), "backup response")
        self.assertEqual(mocked.call_count, 2)
        self.assertIn("/models/gemini-backup:generateContent", mocked.call_args.args[0].full_url)
        mocked_sleep.assert_not_called()

    @patch.dict(os.environ, {}, clear=True)
    @patch("ai_gateway.urllib.request.urlopen")
    def test_missing_key_does_not_make_network_request(self, mocked):
        self.assertIsNone(ai_gateway.generate_text("test"))
        mocked.assert_not_called()


if __name__ == "__main__":
    unittest.main()
