import os
import unittest
from unittest.mock import patch

from crypto_checkout import (
    DEFAULT_IPN_CALLBACK_URL, InvoiceConfigurationError, build_invoice_payload, create_invoice,
)


class NowPaymentsInvoiceTests(unittest.TestCase):
    def test_invoice_payload_is_usd_and_usdt_bep20(self):
        payload = build_invoice_payload(
            "1250.00", order_id="contract-001",
            order_description="Approved milestone 1",
            ipn_callback_url="https://example.com/api/nowpayments/ipn",
        )
        self.assertEqual(payload["price_amount"], 1250.0)
        self.assertEqual(payload["price_currency"], "usd")
        self.assertEqual(payload["pay_currency"], "usdtbsc")
        self.assertEqual(payload["ipn_callback_url"], "https://example.com/api/nowpayments/ipn")

    @patch.dict(os.environ, {}, clear=True)
    def test_default_ipn_callback_is_used_when_unset(self):
        payload = build_invoice_payload(1250, order_id="contract-default", order_description="Milestone")
        self.assertEqual(payload["ipn_callback_url"], DEFAULT_IPN_CALLBACK_URL)
        self.assertEqual(DEFAULT_IPN_CALLBACK_URL,
                         "https://agency-client-preview.vercel.app/api/payment-ipn")

    @patch.dict(os.environ, {}, clear=True)
    def test_missing_api_key_fails_closed(self):
        with self.assertRaises(InvoiceConfigurationError):
            create_invoice(
                100, order_id="contract-002", order_description="Milestone",
                ipn_callback_url="https://example.com/ipn",
            )

    def test_rejects_non_https_callback_and_invalid_amount(self):
        with self.assertRaises(ValueError):
            build_invoice_payload(100, order_id="x", order_description="y", ipn_callback_url="http://example.com/ipn")
        with self.assertRaises(ValueError):
            build_invoice_payload(0, order_id="x", order_description="y", ipn_callback_url="https://example.com/ipn")

    def test_mock_nowpayments_api_creates_https_hosted_invoice(self):
        import json
        from unittest.mock import Mock
        response = Mock()
        response.__enter__ = Mock(return_value=response)
        response.__exit__ = Mock(return_value=False)
        response.read.return_value = json.dumps({
            "id": "invoice-mock-001",
            "invoice_url": "https://nowpayments.io/payment/?iid=invoice-mock-001",
        }).encode()
        with patch("crypto_checkout.urlopen", return_value=response) as request:
            invoice = create_invoice(
                "2500.00", order_id="deal-2500",
                order_description="Approved project scope",
                api_key="mock-api-key",
            )
        self.assertEqual(invoice["id"], "invoice-mock-001")
        self.assertTrue(invoice["invoice_url"].startswith("https://"))
        sent = json.loads(request.call_args.args[0].data.decode())
        self.assertEqual(sent["price_amount"], 2500.0)
        self.assertEqual(sent["pay_currency"], "usdtbsc")
        self.assertEqual(sent["order_id"], "deal-2500")

    def test_mock_nowpayments_api_rejects_http_invoice_url(self):
        import json
        from unittest.mock import Mock
        from crypto_checkout import InvoiceCreationError
        response = Mock()
        response.__enter__ = Mock(return_value=response)
        response.__exit__ = Mock(return_value=False)
        response.read.return_value = json.dumps({
            "id": "invoice-insecure",
            "invoice_url": "http://nowpayments.io/payment/?iid=invoice-insecure",
        }).encode()
        with patch("crypto_checkout.urlopen", return_value=response):
            with self.assertRaisesRegex(InvoiceCreationError, "non-HTTPS"):
                create_invoice(1000, order_id="deal-insecure",
                               order_description="Approved scope", api_key="mock-api-key")


if __name__ == "__main__":
    unittest.main()
