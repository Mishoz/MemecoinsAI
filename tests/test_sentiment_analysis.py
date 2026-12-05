"""Tests for sentiment_analysis.run_sentiment_pass (offline, helpers stubbed)."""
import sentiment_analysis


def _stub_helpers(monkeypatch, signals):
    """Replace the three helper functions with deterministic stubs."""
    monkeypatch.setattr(sentiment_analysis, 'collect_social_data',
                        lambda tokens: {t: signals.get(t, {}) for t in tokens})
    monkeypatch.setattr(sentiment_analysis, 'compute_velocity',
                        lambda data: {t: v.get('social_proxy_score', 0.0)
                                      for t, v in data.items()})
    monkeypatch.setattr(sentiment_analysis, 'generate_alerts',
                        lambda velocity, threshold=None: [
                            f"ALERT {t}: {v}" for t, v in velocity.items()
                            if v >= 5.0
                        ])


def test_run_sentiment_pass_emits_alert_for_extreme(monkeypatch):
    _stub_helpers(monkeypatch, {
        'DOGE/USDT': {'social_proxy_score': 12.0},
        'BTC/USDT': {'social_proxy_score': 0.1},
    })
    alerts = sentiment_analysis.run_sentiment_pass(['DOGE/USDT', 'BTC/USDT'])
    assert len(alerts) == 1
    assert 'DOGE/USDT' in alerts[0]


def test_run_sentiment_pass_quiet_market(monkeypatch):
    _stub_helpers(monkeypatch, {'BTC/USDT': {'social_proxy_score': 0.0}})
    alerts = sentiment_analysis.run_sentiment_pass(['BTC/USDT'])
    assert alerts == []


def test_run_sentiment_pass_defaults_to_config_allowlist(monkeypatch):
    import config
    seen = {}

    def fake_collect(tokens):
        seen['tokens'] = tokens
        return {t: {'social_proxy_score': 0.0} for t in tokens}

    monkeypatch.setattr(sentiment_analysis, 'collect_social_data', fake_collect)
    monkeypatch.setattr(sentiment_analysis, 'compute_velocity',
                        lambda data: {t: 0.0 for t in data})
    monkeypatch.setattr(sentiment_analysis, 'generate_alerts',
                        lambda velocity, threshold=None: [])
    sentiment_analysis.run_sentiment_pass()
    assert seen['tokens'] == config.SYMBOL_ALLOWLIST