import os
import socket
import smtplib
import unittest
import io
from contextlib import redirect_stdout

# The CI entrypoint imports smtp_guard before discovery. Import it here too so
# this regression remains safe when this module is run directly.
import smtp_guard


class StrictSMTPIsolationTests(unittest.TestCase):
    def test_smtp_and_ssl_constructors_are_blocked(self):
        # These two calls intentionally exercise the guard; keep their expected
        # blocked-attempt diagnostics out of the CI log-gate input.
        captured = io.StringIO()
        with redirect_stdout(captured):
            with self.assertRaisesRegex(RuntimeError, "disabled during automated tests"):
                smtplib.SMTP("smtp.gmail.com", 587)
            with self.assertRaisesRegex(RuntimeError, "disabled during automated tests"):
                smtplib.SMTP_SSL("smtp.gmail.com", 465)
        self.assertEqual(captured.getvalue().count("[BLOCKED LIVE SMTP ATTEMPT]"), 2)

    def test_outbound_socket_factory_is_blocked(self):
        with self.assertRaisesRegex(RuntimeError, "disabled during automated tests"):
            socket.create_connection(("smtp.gmail.com", 587), timeout=1)

    def test_automated_test_marker_is_enabled(self):
        self.assertEqual(os.getenv("AUTOMATED_TESTS"), "true")


if __name__ == "__main__":
    unittest.main()
