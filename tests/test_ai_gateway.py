import io
import json
import os
import unittest
import urllib.error
from unittest.mock import patch

import ai_gateway


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def read(self):
        return json.dumps(self.payload).encode("utf-8")


def http_error(status):
    return urllib.error.HTTPError(
        url=ai_gateway.API_URL,
        code=status,
        msg="mock error",
        hdrs=None,
        fp=io.BytesIO(b"{}"),
    )


class TestGeminiGatewayRecovery(unittest.TestCase):
    @patch.dict(os.environ, {"GEMINI_API_KEY": "test-key", "GEMINI_MODEL": "gemini-4-hydrogen", "GEMINI_FALLBACK_MODEL": "gemini-3.8-flash"})
    @patch("ai_gateway.time.sleep")
    @patch("ai_gateway.urllib.request.urlopen")
    def test_503_retries_then_uses_backup_model(self, mocked_urlopen, mocked_sleep):
        mocked_urlopen.side_effect = [
            http_error(503),
            http_error(503),
            http_error(503),
            FakeResponse({"output_text": "safe generated text"}),
        ]
        result = ai_gateway.generate_text("write a short test", timeout=1)
        self.assertEqual(result, "safe generated text")
        self.assertEqual(mocked_urlopen.call_count, 4)
        self.assertEqual(mocked_sleep.call_count, 2)
        backup_request = mocked_urlopen.call_args.args[0]
        backup_payload = json.loads(backup_request.data.decode("utf-8"))
        self.assertEqual(backup_payload["model"], "gemini-3.8-flash")
        self.assertFalse(backup_payload["store"])

    @patch.dict(os.environ, {"GEMINI_API_KEY": "test-key", "GEMINI_MODEL": "gemini-4-hydrogen", "GEMINI_FALLBACK_MODEL": "gemini-3.8-flash"})
    @patch("ai_gateway.time.sleep")
    @patch("ai_gateway.urllib.request.urlopen")
    def test_502_also_fails_over_to_backup_model(self, mocked_urlopen, mocked_sleep):
        mocked_urlopen.side_effect = [
            http_error(502),
            http_error(502),
            http_error(502),
            FakeResponse({"output_text": "backup response"}),
        ]
        self.assertEqual(ai_gateway.generate_text("test", timeout=1), "backup response")
        self.assertEqual(mocked_urlopen.call_count, 4)
        backup_request = mocked_urlopen.call_args.args[0]
        backup_payload = json.loads(backup_request.data.decode("utf-8"))
        self.assertEqual(backup_payload["model"], "gemini-3.8-flash")

    @patch.dict(os.environ, {"GEMINI_API_KEY": "test-key", "GEMINI_MODEL": "gemini-4-hydrogen", "GEMINI_FALLBACK_MODEL": "gemini-3.8-flash"})
    @patch("ai_gateway.time.sleep")
    @patch("ai_gateway.urllib.request.urlopen")
    def test_429_tries_backup_once_without_retry(self, mocked_urlopen, mocked_sleep):
        mocked_urlopen.side_effect = [http_error(429), FakeResponse({"output_text": "backup after quota response"})]
        self.assertEqual(ai_gateway.generate_text("test", timeout=1), "backup after quota response")
        self.assertEqual(mocked_urlopen.call_count, 2)
        mocked_sleep.assert_not_called()
        backup_request = mocked_urlopen.call_args.args[0]
        backup_payload = json.loads(backup_request.data.decode("utf-8"))
        self.assertEqual(backup_payload["model"], "gemini-3.8-flash")

    @patch.dict(os.environ, {"GEMINI_API_KEY": "test-key", "GEMINI_MODEL": "gemini-4-hydrogen", "GEMINI_FALLBACK_MODELS": "gemini-3.8-flash"})
    @patch("ai_gateway.time.sleep")
    @patch("ai_gateway.urllib.request.urlopen")
    def test_429_from_both_models_fails_closed(self, mocked_urlopen, mocked_sleep):
        mocked_urlopen.side_effect = [http_error(429), http_error(429)]
        self.assertIsNone(ai_gateway.generate_text("test", timeout=1))
        self.assertEqual(mocked_urlopen.call_count, 2)
        mocked_sleep.assert_not_called()

    @patch.dict(os.environ, {"GEMINI_API_KEY": "test-key", "GEMINI_MODEL": "gemini-4-hydrogen", "GEMINI_FALLBACK_MODELS": "gemini-3.8-flash,gemini-3.5-flash-lite"})
    @patch("ai_gateway.time.sleep")
    @patch("ai_gateway.urllib.request.urlopen")
    def test_moves_to_second_backup_after_first_backup_overload(self, mocked_urlopen, mocked_sleep):
        mocked_urlopen.side_effect = [
            http_error(429),
            http_error(503),
            http_error(503),
            http_error(503),
            FakeResponse({"output_text": "second backup response"}),
        ]
        self.assertEqual(ai_gateway.generate_text("test", timeout=1), "second backup response")
        self.assertEqual(mocked_urlopen.call_count, 5)
        self.assertEqual(mocked_sleep.call_count, 2)
        final_request = mocked_urlopen.call_args.args[0]
        final_payload = json.loads(final_request.data.decode("utf-8"))
        self.assertEqual(final_payload["model"], "gemini-3.5-flash-lite")

    @patch.dict(os.environ, {"GEMINI_API_KEY": "test-key", "GEMINI_MODEL": "gemini-4-hydrogen", "GEMINI_FALLBACK_MODEL": "gemini-3.8-flash"})
    @patch("ai_gateway.time.sleep")
    @patch("ai_gateway.urllib.request.urlopen")
    def test_socket_reset_retries_then_falls_back(self, mocked_urlopen, mocked_sleep):
        mocked_urlopen.side_effect = [
            ConnectionResetError("mock reset"),
            ConnectionResetError("mock reset"),
            ConnectionResetError("mock reset"),
            FakeResponse({"output_text": "socket fallback response"}),
        ]
        self.assertEqual(ai_gateway.generate_text("test", timeout=1), "socket fallback response")
        self.assertEqual(mocked_urlopen.call_count, 4)
        self.assertEqual(mocked_sleep.call_count, 2)

    @patch.dict(os.environ, {"GEMINI_API_KEY": "test-key", "GEMINI_MODEL": "gemini-unknown-model", "GEMINI_FALLBACK_MODEL": "gemini-3.8-flash"})
    @patch("ai_gateway.time.sleep")
    @patch("ai_gateway.urllib.request.urlopen")
    def test_unavailable_model_switches_to_backup(self, mocked_urlopen, mocked_sleep):
        mocked_urlopen.side_effect = [
            http_error(404),
            FakeResponse({"output_text": "supported backup response"}),
        ]
        self.assertEqual(ai_gateway.generate_text("test", timeout=1), "supported backup response")
        self.assertEqual(mocked_urlopen.call_count, 2)
        mocked_sleep.assert_not_called()

    @patch.dict(os.environ, {}, clear=True)
    @patch("ai_gateway.urllib.request.urlopen")
    def test_missing_key_does_not_make_network_request(self, mocked_urlopen):
        self.assertIsNone(ai_gateway.generate_text("test"))
        mocked_urlopen.assert_not_called()

    @patch.dict(os.environ, {"GEMINI_API_KEY": "test-key", "GEMINI_MODEL": "gemini-4-hydrogen"})
    @patch("ai_gateway.urllib.request.urlopen", return_value=FakeResponse({
        "steps": [{"type": "model_output", "content": [{"type": "text", "text": "step output"}]}]
    }))
    def test_extracts_text_from_model_output_steps(self, mocked_urlopen):
        self.assertEqual(ai_gateway.generate_text("test", timeout=1), "step output")


if __name__ == "__main__":
    unittest.main()
