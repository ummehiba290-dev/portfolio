import unittest
from unittest.mock import patch
import verify_preview_deployment as verifier

class FakeResponse:
    status = 200
    headers = {"Content-Type": "text/html; charset=utf-8"}
    def __init__(self, body): self.body = body
    def __enter__(self): return self
    def __exit__(self, *args): return False
    def read(self, limit): return self.body.encode()

class TestPreviewVerification(unittest.TestCase):
    @patch("verify_preview_deployment.urllib.request.urlopen")
    def test_accepts_actual_semantic_agency_site(self, mocked):
        mocked.return_value = FakeResponse("<html><body><header>Ummehiba Enterprises</header><main><form></form></main></body></html>")
        self.assertTrue(verifier.verify("https://preview.example"))

    @patch("verify_preview_deployment.urllib.request.urlopen")
    def test_rejects_vercel_login_page_with_protection_guidance(self, mocked):
        mocked.return_value = FakeResponse("<html><title>Log in to Vercel</title>Vercel Authentication</html>")
        with self.assertRaisesRegex(RuntimeError, "Disable Vercel Deployment Protection"):
            verifier.verify("https://preview.example")

    @patch("verify_preview_deployment.urllib.request.urlopen")
    def test_rejects_missing_semantic_elements(self, mocked):
        mocked.return_value = FakeResponse("<html><body>Ummehiba Enterprises</body></html>")
        with self.assertRaisesRegex(RuntimeError, "missing"):
            verifier.verify("https://preview.example")

if __name__ == "__main__":
    unittest.main()
