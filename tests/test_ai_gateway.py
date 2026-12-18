import io, json, os, unittest, urllib.error
from unittest.mock import patch
import ai_gateway

class FakeResponse:
    def __init__(self, text): self.text = text
    def __enter__(self): return self
    def __exit__(self, *args): return False
    def read(self): return json.dumps({"candidates":[{"content":{"parts":[{"text":self.text}]}}]}).encode()

def http_error(status, body=b'{"error":{"message":"model unavailable"}}'):
    return urllib.error.HTTPError("https://generativelanguage.googleapis.com/test",status,"mock",None,io.BytesIO(body))

class TestGeminiGatewayRecovery(unittest.TestCase):
    @patch.dict(os.environ, {"GEMINI_API_KEY":"test-key","GEMINI_MODEL":"gemini-3.8-flash"})
    @patch("ai_gateway.urllib.request.urlopen", return_value=FakeResponse('{"subject":"Subject","body":"Email body","tier":"Custom"}'))
    def test_uses_supported_gemini_38_flash_and_strict_system_json_mode(self, mocked):
        self.assertEqual(json.loads(ai_gateway.generate_text("test",system_prompt="JSON only"))["subject"],"Subject")
        request=mocked.call_args.args[0]
        payload=json.loads(request.data.decode())
        self.assertTrue(request.full_url.endswith("/models/gemini-3.8-flash:generateContent"))
        self.assertEqual(payload["generationConfig"]["responseMimeType"], "application/json")
        self.assertEqual(payload["generationConfig"]["responseSchema"]["required"], ["subject", "body", "tier"])
        self.assertEqual(payload["system_instruction"]["parts"][0]["text"],"JSON only")
        self.assertEqual(payload["generationConfig"]["temperature"],0.2)
        self.assertEqual(payload["generationConfig"]["maxOutputTokens"],8192)

    @patch.dict(os.environ, {"GEMINI_API_KEY":"test-key","GEMINI_MODEL":"gemini-retired-model","GEMINI_FALLBACK_MODELS":"gemini-2.0-flash"})
    @patch("ai_gateway.urllib.request.urlopen")
    def test_retired_primary_and_fallback_are_replaced_by_supported_models(self,mocked):
        mocked.side_effect=[http_error(404),FakeResponse('{"subject":"Backup","body":"Valid body","tier":"Custom"}')]
        self.assertEqual(json.loads(ai_gateway.generate_text("test",system_prompt="JSON only"))["subject"],"Backup")
        self.assertEqual(mocked.call_count,2)
        self.assertIn("/models/gemini-3.8-flash:generateContent",mocked.call_args_list[0].args[0].full_url)
        self.assertIn("/models/gemini-3.5-flash-lite:generateContent",mocked.call_args_list[1].args[0].full_url)

    @patch.dict(os.environ,{},clear=True)
    @patch("ai_gateway.urllib.request.urlopen")
    def test_missing_key_raises_visible_configuration_error(self,mocked):
        with self.assertRaisesRegex(RuntimeError,"GEMINI_API_KEY is missing"):
            ai_gateway.generate_text("test",system_prompt="JSON only")
        mocked.assert_not_called()


    @patch.dict(os.environ, {"GEMINI_API_KEY":"test-key","GEMINI_MODEL":"gemini-3.8-flash","GEMINI_FALLBACK_MODELS":"gemini-2.0-flash"})
    @patch("ai_gateway.urllib.request.urlopen")
    def test_429_from_primary_retries_approved_flash_lite_fallback(self, mocked):
        mocked.side_effect=[http_error(429), FakeResponse('{"subject":"Backup","body":"Valid body","tier":"Custom"}')]
        result=ai_gateway.generate_text("test",system_prompt="JSON only")
        self.assertEqual(json.loads(result)["subject"],"Backup")
        self.assertEqual(mocked.call_count,2)

    @patch.dict(os.environ, {"GEMINI_API_KEY":"test-key","GEMINI_MODEL":"gemini-4-hydrogen"})
    @patch("ai_gateway.urllib.request.urlopen", return_value=FakeResponse("<<<FILE:index.html>>>\\n<html></html>\\n<<<END:index.html>>>"))
    def test_unstructured_mode_preserves_file_delimited_output_without_json_schema(self, mocked):
        raw = ai_gateway.generate_text("Build a client site", system_prompt="Return file delimiters", structured=False)
        self.assertIn("<<<FILE:index.html>>>", raw)
        payload = json.loads(mocked.call_args.args[0].data.decode())
        self.assertNotIn("responseMimeType", payload["generationConfig"])
        self.assertNotIn("responseSchema", payload["generationConfig"])

if __name__ == "__main__": unittest.main()
