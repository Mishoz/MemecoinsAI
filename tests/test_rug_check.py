"""Tests for the rug-pull check module (pure assessment logic, offline)."""
import rug_check


def _pair(**overrides):
    """Build a synthetic DexScreener pair dict with sane defaults."""
    pair = {
        'baseToken': {'symbol': 'SAFE', 'address': '0xabc'},
        'quoteToken': {'symbol': 'WETH'},
        'chainId': 'ethereum',
        'dexId': 'uniswap',
        'liquidity': {'usd': 500_000.0},
        'fdv': 10_000_000.0,
        'txns': {'h24': {'buys': 5000, 'sells': 4000}},
        'pairCreatedAt': 1_700_000_000_000,  # well over 7 days before now_ms below
    }
    pair.update(overrides)
    return pair


NOW_MS = 1_760_000_000_000  # fixed "now" for deterministic age math


def test_clean_pair_is_low_risk():
    result = rug_check.assess_pair(_pair(), now_ms=NOW_MS)
    assert result['flags'] == []
    assert result['risk'] == 'low'
    assert result['symbol'] == 'SAFE/WETH'
    assert result['trades_24h'] == 9000


def test_low_liquidity_flag():
    result = rug_check.assess_pair(_pair(liquidity={'usd': 500.0}), now_ms=NOW_MS)
    assert 'low_liquidity' in result['flags']


def test_missing_liquidity_flagged():
    result = rug_check.assess_pair(_pair(liquidity=None), now_ms=NOW_MS)
    assert 'low_liquidity' in result['flags']


def test_young_pair_flag():
    young = NOW_MS - 2 * 86_400_000  # 2 days old
    result = rug_check.assess_pair(_pair(pairCreatedAt=young), now_ms=NOW_MS)
    assert 'young_pair' in result['flags']
    assert result['age_days'] == 2.0


def test_low_activity_flag():
    result = rug_check.assess_pair(_pair(txns={'h24': {'buys': 10, 'sells': 5}}),
                                   now_ms=NOW_MS)
    assert 'low_activity' in result['flags']


def test_thin_liquidity_vs_fdv_flag():
    # $50k liquidity vs $50M FDV = 0.1% < 1% threshold.
    result = rug_check.assess_pair(_pair(liquidity={'usd': 50_000.0},
                                         fdv=50_000_000.0), now_ms=NOW_MS)
    assert 'thin_liquidity_vs_fdv' in result['flags']


def test_multiple_flags_escalate_risk():
    pair = _pair(liquidity={'usd': 100.0},          # low_liquidity
                 pairCreatedAt=NOW_MS - 86_400_000,  # young_pair (1 day)
                 txns={'h24': {'buys': 1, 'sells': 0}},  # low_activity
                 fdv=100_000_000.0)
    result = rug_check.assess_pair(pair, now_ms=NOW_MS)
    assert len(result['flags']) >= 3
    assert result['risk'] == 'high'


def test_two_flags_medium_risk():
    # FDV chosen so liquidity/FDV stays exactly at the 1% threshold (not below).
    pair = _pair(liquidity={'usd': 100.0}, fdv=10_000.0,
                 pairCreatedAt=NOW_MS - 86_400_000)
    result = rug_check.assess_pair(pair, now_ms=NOW_MS)
    assert result['flags'] == ['low_liquidity', 'young_pair']
    assert result['risk'] == 'medium'


def test_empty_pair_degrades_safely():
    result = rug_check.assess_pair({}, now_ms=NOW_MS)
    assert 'low_liquidity' in result['flags']
    assert 'low_activity' in result['flags']
    assert result['risk'] in ('medium', 'high')
    assert result['symbol'] == '?/?'


def test_assess_query_handles_api_failure(monkeypatch):
    monkeypatch.setattr(rug_check, 'fetch_pairs', lambda query, limit=10: [])
    assert rug_check.assess_query('NOPE') == []

def test_cli_allowlist_screens_each_token(monkeypatch, capsys):
    import sys

    import rug_check

    calls = []

    def fake_assess(query, limit=10):
        calls.append(query)
        return [{'symbol': query, 'chain': 'eth', 'risk': 'low',
                 'liquidity_usd': 1000.0, 'age_days': 30.0,
                 'trades_24h': 5, 'flags': []}]

    monkeypatch.setattr(rug_check, 'assess_query', fake_assess)
    from config import SYMBOL_ALLOWLIST
    monkeypatch.setattr(sys, 'argv', ['rug_check.py', '--allowlist'])
    rug_check.main()
    out = capsys.readouterr().out
    expected = sorted({str(s).split('/')[0].upper() for s in SYMBOL_ALLOWLIST})
    assert calls == expected
    for token in expected:
        assert f'Rug screen: {token}' in out


def test_cli_single_query_unchanged(monkeypatch, capsys):
    import sys

    import rug_check

    monkeypatch.setattr(rug_check, 'assess_query', lambda query, limit=10: [])
    monkeypatch.setattr(sys, 'argv', ['rug_check.py', 'PEPE'])
    rug_check.main()
    out = capsys.readouterr().out
    assert "No pairs found for 'PEPE'" in out
