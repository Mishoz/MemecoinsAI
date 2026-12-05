"""Tests for the sentiment MVP helpers (offline units + optional live smoke)."""
import pytest

import helpers
from helpers import collect_social_data, compute_velocity, generate_alerts


def test_compute_velocity_uses_proxy_score():
    data = {'DOGE/USDT': {'price_change_24h_pct': 12.0,
                          'volume_24h_usd': 1e9,
                          'social_proxy_score': 13.5}}
    assert compute_velocity(data) == {'DOGE/USDT': 13.5}


def test_compute_velocity_falls_back_to_mean():
    data = {'X/USDT': {'a': 2.0, 'b': 4.0}}
    assert compute_velocity(data) == {'X/USDT': 3.0}


def test_compute_velocity_empty_token_is_zero():
    assert compute_velocity({'X/USDT': {}}) == {'X/USDT': 0.0}


def test_generate_alerts_threshold_both_directions():
    velocity = {'UP': 10.0, 'DOWN': -10.0, 'CALM': 1.0}
    alerts = generate_alerts(velocity, threshold=5.0)
    assert any('UP' in a and 'SPIKE' in a for a in alerts)
    assert any('DOWN' in a and 'DUMP' in a for a in alerts)
    assert not any('CALM' in a for a in alerts)


def test_generate_alerts_empty_when_calm():
    assert generate_alerts({'X': 0.5}, threshold=5.0) == []


def test_collect_social_data_network_failure_returns_zeros(monkeypatch):
    """Offline resilience: HTTP failure must yield zeroed signals, not a crash."""
    def broken_get(url):
        raise OSError('network down')

    monkeypatch.setattr(helpers, '_http_get_json', broken_get)
    helpers._ID_CACHE.clear()
    # resolve_coingecko_id swallows the OSError via _http_get_json returning
    # None only for caught exceptions; here the raise propagates to the
    # caller's try/except inside resolve — verify end behaviour:
    data = collect_social_data(['DOGE/USDT'])
    assert data['DOGE/USDT']['price_change_24h_pct'] == 0.0
    assert data['DOGE/USDT']['social_proxy_score'] == 0.0


def test_collect_social_data_includes_7d_momentum(monkeypatch):
    """The proxy score blends 24h change with sustained 7d momentum."""
    monkeypatch.setattr(helpers, 'resolve_coingecko_id', lambda token: 'dogecoin')

    def fake_get(url):
        assert 'price_change_percentage=24h,7d' in url
        return [{'id': 'dogecoin', 'price_change_percentage_24h': 10.0,
                 'price_change_percentage_7d_in_currency': 40.0,
                 'total_volume': 0.0}]

    monkeypatch.setattr(helpers, '_http_get_json', fake_get)
    sig = collect_social_data(['DOGE/USDT'])['DOGE/USDT']
    assert sig['price_change_7d_pct'] == 40.0
    # 10 (24h) + 40 * 0.25 = 10 (7d) + 0 (no volume) -> 20.0
    assert sig['social_proxy_score'] == 20.0


def test_collect_social_data_weekly_contribution_is_capped(monkeypatch):
    monkeypatch.setattr(helpers, 'resolve_coingecko_id', lambda token: 'x')
    monkeypatch.setattr(helpers, '_http_get_json', lambda url: [
        {'id': 'x', 'price_change_percentage_24h': 0.0,
         'price_change_percentage_7d_in_currency': 500.0,
         'total_volume': 0.0}])
    sig = collect_social_data(['AAA/USDT'])['AAA/USDT']
    # 0 (24h) + min(500 * 0.25, 20) -> capped at 20.0
    assert sig['social_proxy_score'] == 20.0


def test_collect_social_data_zeroed_when_unresolved(monkeypatch):
    monkeypatch.setattr(helpers, 'resolve_coingecko_id', lambda token: None)
    sig = collect_social_data(['NOPE/USDT'])['NOPE/USDT']
    assert sig == {'price_change_24h_pct': 0.0, 'price_change_7d_pct': 0.0,
                   'volume_24h_usd': 0.0, 'social_proxy_score': 0.0}


def test_resolve_base_symbol():
    assert helpers._base_symbol('DOGE/USDT') == 'DOGE'
    assert helpers._base_symbol('doge') == 'DOGE'


def test_live_smoke_collect_and_velocity(coingecko_available):
    """Live CoinGecko MVP pass; skipped when the network is down."""
    if not coingecko_available:
        pytest.skip('CoinGecko unavailable')
    helpers._ID_CACHE.clear()
    data = collect_social_data(['DOGE/USDT'])
    signals = data['DOGE/USDT']
    # At least one of the two fields must be non-zero for a live pass.
    assert signals['price_change_24h_pct'] != 0.0 or signals['volume_24h_usd'] != 0.0
    velocity = compute_velocity(data)
    assert 'DOGE/USDT' in velocity