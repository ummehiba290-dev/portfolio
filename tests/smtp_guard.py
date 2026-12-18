"""Fail-closed network/email isolation for the entire unittest discovery process.

Loaded before test modules by the GitHub Actions test command. SMTP fakes in
individual tests may still replace SMTP constructors, but socket-level guards
remain active so a test can never reach a live network transport.
"""
import socket
from unittest.mock import patch

def _blocked(*args, **kwargs):
    raise RuntimeError("Outbound network access is disabled during automated tests")

_PATCHERS = [
    patch("smtplib.SMTP", side_effect=_blocked),
    patch("smtplib.SMTP_SSL", side_effect=_blocked),
    patch("socket.create_connection", side_effect=_blocked),
    patch("socket.socket.connect", side_effect=_blocked),
    patch("socket.socket.connect_ex", side_effect=_blocked),
]
for _patcher in _PATCHERS:
    _patcher.start()

print("[TEST ISOLATION] SMTP, SMTP_SSL and outbound socket connections are blocked.")
