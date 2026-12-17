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


if __name__ == "__main__":
    unittest.main()
