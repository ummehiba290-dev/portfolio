"""Fail-closed network/email isolation for the entire unittest discovery process.

Loaded before test modules by the GitHub Actions test command. SMTP fakes in
individual tests may still replace SMTP constructors, but socket-level guards
remain active so a test can never reach a live network transport.
"""
import os
import socket
from unittest.mock import patch

def _blocked_smtp(*args, **kwargs):
    # This marker is reserved for an actual, unmocked SMTP constructor attempt.
    print("[BLOCKED LIVE SMTP ATTEMPT] SMTP transport was blocked by the test guard.")
    raise RuntimeError("Live SMTP transport is disabled during automated tests")

def _blocked_network(*args, **kwargs):
    raise RuntimeError("Outbound network access is disabled during automated tests")

_PATCHERS = [
    patch("smtplib.SMTP", side_effect=_blocked_smtp),
    patch("smtplib.SMTP_SSL", side_effect=_blocked_smtp),
    patch("socket.create_connection", side_effect=_blocked_network),
]
os.environ["AUTOMATED_TESTS"] = "true"
for _patcher in _PATCHERS:
    _patcher.start()

print("[TEST ISOLATION] SMTP, SMTP_SSL and outbound socket connections are blocked.")
