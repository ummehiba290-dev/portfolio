import boardroom


def test_raw_intent_never_triggers_boss_everyone_alert(monkeypatch):
    calls = []
    monkeypatch.setattr(boardroom, "_post_discord", lambda *args: calls.append(args) or True)
    result = boardroom.notify_boss_payment_intent(
        "buyer@example.com",
        deal_status="NEW_LEAD",
        message="Please send me pricing",
        webhook_url="https://discord.invalid/webhook",
    )
    assert result is False
    assert calls == []


def test_payment_pending_requires_active_invoice_url(monkeypatch):
    calls = []
    monkeypatch.setattr(boardroom, "_post_discord", lambda url, payload, label: calls.append((url, payload, label)) or True)
    assert boardroom.notify_boss_payment_intent(
        "buyer@example.com",
        deal_status="PAYMENT_PENDING",
        invoice_url="",
        webhook_url="https://discord.invalid/webhook",
    ) is False
    assert calls == []

    assert boardroom.notify_boss_payment_intent(
        "buyer@example.com",
        deal_status="PAYMENT_PENDING",
        invoice_url="https://payments.example/invoice/123",
        webhook_url="https://discord.invalid/webhook",
    ) is True
    payload = calls[-1][1]
    assert payload["content"] == "@everyone 🔥 BOSS PAYMENT ALERT! 🔥"
    assert payload["allowed_mentions"] == {"parse": ["everyone"]}


def test_paid_alert_requires_confirmed_evm_transaction_hash(monkeypatch):
    calls = []
    monkeypatch.setattr(boardroom, "_post_discord", lambda url, payload, label: calls.append(payload) or True)
    txid = "0x" + "a" * 64
    assert boardroom.notify_boss_payment_intent(
        "buyer@example.com",
        deal_status="PAID",
        payment_txid=txid,
        txid_confirmed=False,
        webhook_url="https://discord.invalid/webhook",
    ) is False
    assert calls == []

    assert boardroom.notify_boss_payment_intent(
        "buyer@example.com",
        deal_status="PAID",
        payment_txid=txid,
        txid_confirmed=True,
        webhook_url="https://discord.invalid/webhook",
    ) is True
    assert calls[-1]["content"] == "@everyone 🔥 BOSS PAYMENT ALERT! 🔥"

    assert boardroom.notify_boss_payment_intent(
        "buyer@example.com",
        deal_status="PAID",
        payment_txid="0xnot-a-hash",
        txid_confirmed=True,
        webhook_url="https://discord.invalid/webhook",
    ) is False


def test_cycle_telemetry_contains_discovery_mx_ids_and_fixed_quota(monkeypatch):
    calls = []
    monkeypatch.setattr(boardroom, "_post_discord", lambda url, payload, label: calls.append(payload) or True)
    assert boardroom.send_cycle_telemetry(
        {
            "agency_status": "PRODUCTION",
            "discovered_count": 5,
            "mx_valid_count": 3,
            "emails_sent_this_cycle": 1,
        },
        {
            "attempts_last_24h": 7,
            "recent_outreach": [{"message_id": "<sent-123@example.com>"}],
        },
        webhook_url="https://discord.invalid/webhook",
    ) is True
    content = calls[-1]["content"]
    assert "Discovered: 5" in content
    assert "MX Valid: 3" in content
    assert "Emails Sent: 1" in content
    assert "<sent-123@example.com>" in content
    assert "Quota Remaining: 17/24" in content


def test_manual_payment_intent_never_pings_everyone(monkeypatch):
    calls = []
    monkeypatch.setattr(boardroom, "_post_discord", lambda url, payload, label: calls.append(payload) or True)
    assert boardroom.notify_boss_payment_pending(
        "Example Co", "$1500", "Enterprise", webhook_url="https://discord.invalid/webhook"
    ) is True
    assert "@everyone" not in calls[-1]["content"]
    assert calls[-1]["allowed_mentions"] == {"parse": []}
