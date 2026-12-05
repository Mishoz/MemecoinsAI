"""Tests for the Telegram alerting module (offline, _post monkeypatched)."""
import pytest

import alerts
from alerts import TelegramAlerter


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    monkeypatch.delenv('TELEGRAM_BOT_TOKEN', raising=False)
    monkeypatch.delenv('TELEGRAM_CHAT_ID', raising=False)


def test_log_only_when_unconfigured():
    alerter = TelegramAlerter()
    assert alerter.configured is False
    assert alerter.send('hello') is False
    assert alerter.outbox == ['hello']  # recorded even though not sent


def test_configured_with_explicit_args():
    alerter = TelegramAlerter(bot_token='***', chat_id='123')
    assert alerter.configured is True


def test_configured_from_env(monkeypatch):
    monkeypatch.setenv('TELEGRAM_BOT_TOKEN', 'tok')
    monkeypatch.setenv('TELEGRAM_CHAT_ID', '42')
    assert TelegramAlerter().configured is True


def test_send_posts_and_returns_true(monkeypatch):
    calls = []

    def fake_post(url, payload):
        calls.append((url, payload))
        return True

    monkeypatch.setattr(alerts, '_post', fake_post)
    alerter = TelegramAlerter(bot_token='***', chat_id='123')
    assert alerter.send('buy filled') is True
    assert calls[0][0].endswith('/sendMessage')
    assert calls[0][1] == {'chat_id': '123', 'text': 'buy filled'}


def test_send_returns_false_on_post_failure(monkeypatch):
    monkeypatch.setattr(alerts, '_post', lambda url, payload: False)
    alerter = TelegramAlerter(bot_token='***', chat_id='123')
    assert alerter.send('x') is False
    assert alerter.outbox == ['x']


def test_send_trades_empty_sends_nothing():
    alerter = TelegramAlerter()
    assert alerter.send_trades([]) == 0


def test_send_trades_formats_paper_mode(monkeypatch):
    captured = {}
    monkeypatch.setattr(alerts, '_post',
                        lambda url, payload: captured.update(payload) or True)
    alerter = TelegramAlerter(bot_token='***', chat_id='9')
    trades = [{'exchange': 'binance', 'symbol': 'DOGE/USDT', 'side': 'buy',
               'amount': 100.0, 'price': 0.1, 'dry_run': True}]
    assert alerter.send_trades(trades) == 1
    assert 'DOGE/USDT' in captured['text']
    assert '[paper]' in captured['text']


def test_send_velocity_alerts_one_message_each(monkeypatch):
    monkeypatch.setattr(alerts, '_post', lambda url, payload: True)
    alerter = TelegramAlerter(bot_token='***', chat_id='9')
    assert alerter.send_velocity_alerts(['A', 'B']) == 2
    assert len(alerter.outbox) == 2