import os
import unittest
from unittest.mock import patch
from email_policy import authorize_and_reserve, available_run_slots, canonical_footer, summarize_attempt_quota, EmailPolicyError, BUSINESS_ADDRESS, DISCLOSURE, STOP

class FakeCRM:
    state = {}
    def __init__(self, *args, **kwargs): pass
    def load_crm_state(self): return self.state
    def save_crm_state(self, state): FakeCRM.state = state

class TestCentralEmailPolicy(unittest.TestCase):
    def setUp(self): FakeCRM.state = {'leads': [], 'suppression_list': [], 'outreach_attempts': []}
    def test_invalid_mx_is_blocked(self):
        from email_policy import STRICT_EMAIL_RE
        self.assertTrue(STRICT_EMAIL_RE.fullmatch("first.last+tag@example.co.uk"))
        self.assertFalse(STRICT_EMAIL_RE.fullmatch("not-an-email"))
        self.assertFalse(STRICT_EMAIL_RE.fullmatch("first..last@example.co.uk"))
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

    def test_bounced_lead_is_permanently_suppressed(self):
        FakeCRM.state['leads'] = [{'email': 'bounced@example.com', 'status': 'BOUNCED'}]
        with patch('email_policy.os.path.exists', return_value=True), patch('email_policy.CryptoGuard', FakeCRM), patch('email_policy.is_valid_email_and_mx', return_value=True):
            with self.assertRaisesRegex(EmailPolicyError, 'suppression'):
                authorize_and_reserve('bounced@example.com')

    def test_bounced_attempt_is_permanently_suppressed_without_lead_row(self):
        FakeCRM.state['outreach_attempts'] = [{'email': 'hardbounce@example.com', 'status': 'BOUNCED'}]
        with patch('email_policy.os.path.exists', return_value=True), patch('email_policy.CryptoGuard', FakeCRM), patch('email_policy.is_valid_email_and_mx', return_value=True):
            with self.assertRaisesRegex(EmailPolicyError, 'suppression'):
                authorize_and_reserve('hardbounce@example.com')

    def test_canonical_footer_has_single_signoff_and_exact_order(self):
        expected = 'Ummehiba Enterprises\n' + BUSINESS_ADDRESS + '\n' + DISCLOSURE + '\n' + STOP
        self.assertEqual(canonical_footer(), expected)
        self.assertEqual(len(canonical_footer().splitlines()), 4)

    def test_available_run_slots_respects_shared_run_and_rolling_quotas(self):
        with patch('email_policy.os.path.exists', return_value=True), patch('email_policy.CryptoGuard', FakeCRM), patch.dict(os.environ, {'GITHUB_RUN_ID': 'run-1'}):
            self.assertEqual(available_run_slots(), 2)
            FakeCRM.state['outreach_attempts'] = [{'attempted_at': __import__('datetime').datetime.now(__import__('datetime').timezone.utc).isoformat(), 'workflow_run_id': 'run-1', 'status': 'SENT'}]
            self.assertEqual(available_run_slots(), 1)
            FakeCRM.state['outreach_attempts'].append({'attempted_at': __import__('datetime').datetime.now(__import__('datetime').timezone.utc).isoformat(), 'workflow_run_id': 'run-1', 'status': 'ATTEMPTING'})
            self.assertEqual(available_run_slots(), 0)

    def test_quota_snapshot_explains_rolling_and_same_run_blockers(self):
        from datetime import datetime, timezone, timedelta
        now = datetime.now(timezone.utc)
        attempts = [
            {'attempted_at': (now - timedelta(minutes=5)).isoformat(), 'workflow_run_id': 'run-1', 'status': 'SENT'},
            {'attempted_at': (now - timedelta(minutes=4)).isoformat(), 'workflow_run_id': 'run-1', 'status': 'FAILED'},
            {'attempted_at': (now - timedelta(minutes=3)).isoformat(), 'workflow_run_id': 'run-2', 'status': 'ATTEMPTING'},
            {'attempted_at': (now - timedelta(hours=25)).isoformat(), 'workflow_run_id': 'run-1', 'status': 'SENT'},
        ]
        snapshot = summarize_attempt_quota(attempts, run_id='run-1', now=now)
        self.assertEqual(snapshot['attempts_last_24h'], 3)
        self.assertEqual(snapshot['attempt_status_counts'], {'SENT': 1, 'FAILED': 1, 'ATTEMPTING': 1})
        self.assertEqual(snapshot['same_run_attempts'], 2)
        self.assertEqual(snapshot['available_slots'], 0)
        self.assertEqual(snapshot['rolling_remaining'], 21)

    def test_simulated_and_mock_attempts_do_not_consume_quota(self):
        from datetime import datetime, timezone, timedelta
        now = datetime.now(timezone.utc)
        attempts = [{'attempted_at': (now - timedelta(hours=1)).isoformat(), 'status': s}
                    for s in ('SIMULATED', 'MOCK', 'MOCK_SENT')] * 8
        snapshot = summarize_attempt_quota(attempts, now=now)
        self.assertEqual(snapshot['rolling_remaining'], 24)
        self.assertEqual(snapshot['attempts_last_24h'], 0)
        self.assertEqual(snapshot['excluded_attempts_last_24h'], 24)

    def test_pre_smtp_rejected_leads_do_not_consume_quota(self):
        from datetime import datetime, timezone, timedelta
        now = datetime.now(timezone.utc)
        attempts = [{'attempted_at': (now - timedelta(hours=1)).isoformat(), 'status': s}
                    for s in ('DNS_FAILED', 'POLICY_BLOCKED', 'REJECTED', 'INVALID')]
        snapshot = summarize_attempt_quota(attempts, now=now)
        self.assertEqual(snapshot['rolling_remaining'], 24)
        self.assertEqual(snapshot['excluded_attempts_last_24h'], 4)

    def test_sent_and_attempting_consume_quota(self):
        from datetime import datetime, timezone, timedelta
        now = datetime.now(timezone.utc)
        attempts = [{'attempted_at': (now - timedelta(hours=1)).isoformat(), 'status': s}
                    for s in ('SENT', 'ATTEMPTING')]
        snapshot = summarize_attempt_quota(attempts, now=now)
        self.assertEqual(snapshot['rolling_remaining'], 22)
        self.assertEqual(snapshot['attempts_last_24h'], 2)

    def test_conservative_default_for_unrecognized_status(self):
        from datetime import datetime, timezone, timedelta
        now = datetime.now(timezone.utc)
        attempts = [{'attempted_at': (now - timedelta(hours=1)).isoformat(), 'status': 'UNKNOWN'},
                    {'attempted_at': (now - timedelta(hours=1)).isoformat()}]
        snapshot = summarize_attempt_quota(attempts, now=now)
        self.assertEqual(snapshot['rolling_remaining'], 22)

    def test_authorize_reserve_ignores_pre_smtp_and_mock_history(self):
        from datetime import datetime, timezone, timedelta
        now = datetime.now(timezone.utc)
        FakeCRM.state['outreach_attempts'] = [
            {'attempted_at': (now - timedelta(hours=1)).isoformat(), 'status': s}
            for s in (['MOCK'] * 24 + ['DNS_FAILED'] * 4 + ['POLICY_BLOCKED'] * 4)
        ]
        with patch('email_policy.os.path.exists', return_value=True), patch('email_policy.CryptoGuard', FakeCRM), patch('email_policy.is_valid_email_and_mx', return_value=True), patch('email_policy.os.getenv', side_effect=lambda k,d=None: 'new-run' if k == 'GITHUB_RUN_ID' else d):
            token = authorize_and_reserve('live@example.com')
        self.assertTrue(token)

    def test_reservation_is_written_to_shared_ledger(self):
        with patch('email_policy.os.path.exists', return_value=True), patch('email_policy.CryptoGuard', FakeCRM), patch('email_policy.is_valid_email_and_mx', return_value=True), patch('email_policy.os.getenv', side_effect=lambda k,d=None: 'test-run' if k == 'GITHUB_RUN_ID' else d):
            token = authorize_and_reserve('ok@example.com')
        self.assertTrue(token)
        self.assertEqual(FakeCRM.state['outreach_attempts'][0]['workflow_run_id'], 'test-run')

class TestUnifiedTelemetry(unittest.TestCase):
    def test_inbound_outbound_summary_format(self):
        from boardroom import send_cycle_telemetry
        captured = {}
        def fake_post(url, payload, label):
            captured['payload'] = payload
            return True
        with patch('boardroom._post_discord', side_effect=fake_post), patch.dict(os.environ, {'INBOUND_INQUIRIES_PROCESSED':'3','GITHUB_RUN_NUMBER':'85','DISCORD_WEBHOOK_URL':'https://discord.com/api/webhooks/test/token'}):
            self.assertTrue(send_cycle_telemetry({'agency_status':'PRODUCTION','total_mails_sent':0}, {'attempts_last_24h':0,'daily_attempt_limit':24,'first_contact_cycle_limit':2}))
        self.assertEqual(captured['payload']['content'], '📊 Cycle Report — Discovered: 0 | MX Valid: 0 | Emails Sent: 0 (Message-IDs: none) | Quota Remaining: 24/24')

if __name__ == '__main__': unittest.main()
