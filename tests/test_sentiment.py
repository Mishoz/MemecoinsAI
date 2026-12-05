"""Sentiment analysis pass tests (offline: feeds stubbed)."""
import sys

import pytest

import sentiment_analysis


@pytest.fixture
def stubbed(monkeypatch):
    """Stub the network-backed feeds; keep real velocity + alert logic."""
    monkeypatch.setattr(
        sentiment_analysis, 'collect_social_data',
        lambda tokens: {t: {'social_proxy_score': 0.0, 'name': t}
                        for t in tokens})
    monkeypatch.setattr(
        sentiment_analysis, 'compute_velocity',
        lambda data: {t: d['social_proxy_score'] for t, d in data.items()})


def test_run_sentiment_pass_no_alerts(stubbed):
    alerts = sentiment_analysis.run_sentiment_pass(['BTC/USDT'])
    assert alerts == []


def test_run_sentiment_pass_alerts_on_spike(stubbed, monkeypatch):
    monkeypatch.setattr(sentiment_analysis, 'compute_velocity',
                        lambda data: {'BTC/USDT': 12.0})
    alerts = sentiment_analysis.run_sentiment_pass(['BTC/USDT'])
    assert len(alerts) == 1
    assert 'SPIKE' in alerts[0]


def test_run_sentiment_pass_alerts_on_dump(stubbed, monkeypatch):
    monkeypatch.setattr(sentiment_analysis, 'compute_velocity',
                        lambda data: {'BTC/USDT': -12.0})
    alerts = sentiment_analysis.run_sentiment_pass(['BTC/USDT'])
    assert len(alerts) == 1
    assert 'DUMP' in alerts[0]


def test_run_sentiment_pass_threshold_override(stubbed, monkeypatch):
    monkeypatch.setattr(sentiment_analysis, 'compute_velocity',
                        lambda data: {'BTC/USDT': 3.0})
    # Below the default 5.0 threshold -> no alert.
    assert sentiment_analysis.run_sentiment_pass(['BTC/USDT']) == []
    # Explicit lower threshold -> alert fires.
    alerts = sentiment_analysis.run_sentiment_pass(['BTC/USDT'], threshold=1.0)
    assert len(alerts) == 1


def test_cli_main_prints_alerts(stubbed, monkeypatch, capsys):
    monkeypatch.setattr(sentiment_analysis, 'compute_velocity',
                        lambda data: {'BTC/USDT': 12.0})
    monkeypatch.setattr(sys, 'argv', ['sentiment_analysis.py'])
    sentiment_analysis.main()
    out = capsys.readouterr().out
    assert 'SPIKE' in out


def test_cli_main_threshold_flag(stubbed, monkeypatch, capsys):
    monkeypatch.setattr(sentiment_analysis, 'compute_velocity',
                        lambda data: {'BTC/USDT': 3.0})
    monkeypatch.setattr(sys, 'argv',
                        ['sentiment_analysis.py', '--threshold', '1.0'])
    sentiment_analysis.main()
    out = capsys.readouterr().out
    assert 'SPIKE' in out