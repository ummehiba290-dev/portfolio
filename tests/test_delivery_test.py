import os
import unittest
from unittest.mock import patch

import delivery_test


class TestManualDeliveryTest(unittest.TestCase):
    @patch.dict(os.environ, {"GMAIL_USER": "sender@example.com", "GMAIL_APP_PASSWORD": "test"}, clear=True)
    @patch("delivery_test._post_discord", return_value=True)
    @patch("delivery_test.EmailCommander")
    def test_manual_delivery_test_checks_sender_mailbox_and_discord(self, commander_cls, discord_post):
        commander = commander_cls.return_value
        commander.dispatch_cold_email.return_value = True
        self.assertEqual(delivery_test.main(), 0)
        commander_cls.assert_called_once_with(
            user="sender@example.com", password="test", audit_mode=False
        )
        commander.dispatch_cold_email.assert_called_once()
        args = commander.dispatch_cold_email.call_args.args
        self.assertEqual(args[0], "sender@example.com")
        discord_post.assert_called_once()

    @patch.dict(os.environ, {}, clear=True)
    @patch("delivery_test.EmailCommander")
    @patch("delivery_test._post_discord")
    def test_manual_delivery_test_fails_closed_without_gmail_credentials(self, discord_post, commander_cls):
        self.assertEqual(delivery_test.main(), 1)
        commander_cls.assert_not_called()
        discord_post.assert_not_called()


if __name__ == "__main__":
    unittest.main()
