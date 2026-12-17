import os
import unittest
from unittest.mock import patch
from email_policy import authorize_and_reserve, canonical_footer, EmailPolicyError, BUSINESS_ADDRESS, DISCLOSURE, STOP

class FakeCRM:
    state = {}
    def __init__(self, *args, **kwargs): pass
    def load_crm_state(self): return self.state
    def save_crm_state(self, state): FakeCRM.state = state

class TestCentralEmailPolicy(unittest.TestCase):
    def setUp(self): FakeCRM.state = {'leads': [], 'suppression_list': [], 'outreach_attempts': []}
    def test_invalid_mx_is_blocked(self):
        with patch('email_policy.os.path.exists', return_value=True), patch('email_policy.CryptoGuard', FakeCRM), patch('email_policy.is_valid_email_and_mx', return_value=False):
            with self.assertRaisesRegex(EmailPolicyError, 'MX'):
                authorize_and_reserve('nobody@invalid.example')
    def test_suppressed_stop_email_is_blocked(self):
        FakeCRM.state['suppression_list'] = ['stop@example.com']
        with patch('email_policy.os.path.exists', return_value=True), patch('email_policy.CryptoGuard', FakeCRM), patch('email_policy.is_valid_email_and_mx', return_value=True):
            with self.assertRaisesRegex(EmailPolicyError, 'suppression'):
                authorize_and_reserve('stop@example.com')
    def test_canonical_footer_contains_all_required_lines(self):
        footer = canonical_footer()
        for required in ('Ummehiba Enterprises', BUSINESS_ADDRESS, DISCLOSURE, STOP):
            self.assertIn(required, footer)
    def test_reservation_is_written_to_shared_ledger(self):
        with patch('email_policy.os.path.exists', return_value=True), patch('email_policy.CryptoGuard', FakeCRM), patch('email_policy.is_valid_email_and_mx', return_value=True), patch('email_policy.os.getenv', side_effect=lambda k,d=None: 'test-run' if k == 'GITHUB_RUN_ID' else d):
            token = authorize_and_reserve('ok@example.com')
        self.assertTrue(token)
        self.assertEqual(FakeCRM.state['outreach_attempts'][0]['workflow_run_id'], 'test-run')

if __name__ == '__main__': unittest.main()
