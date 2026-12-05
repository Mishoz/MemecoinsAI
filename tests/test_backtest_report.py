"""Tests for the markdown report generator (offline; fetch is stubbed)."""
import pandas as pd

import backtest


def _synthetic_df(n=80):
    """Deterministic synthetic OHLCV frame (no network)."""
    closes = [100.0 - i * 0.5 for i in range(n)]
    return pd.DataFrame({
        'ts': pd.date_range('2026-01-01', periods=n, freq='h'),
        'open': closes,
        'high': [c + 0.5 for c in closes],
        'low': [c - 0.5 for c in closes],
        'close': closes,
        'volume': [1000.0] * n,
    })


def test_build_report_file_writes_matrix(tmp_path, monkeypatch):
    calls = []

    def fake_fetch(exchange, symbol, days=30, timeframe='1h'):
        calls.append((symbol, days))
        return _synthetic_df()

    monkeypatch.setattr(backtest, 'fetch_ohlcv', fake_fetch)
    out = tmp_path / 'REPORT.md'
    path = backtest.build_report_file(str(out), symbols=('AAA/USDT', 'BBB/USDT'),
                                      days_list=(7,))
    text = open(path, encoding='utf-8').read()
    # One fetch per symbol/window; one table row per strategy per window.
    assert calls == [('AAA/USDT', 7), ('BBB/USDT', 7)]
    assert text.count('| SMA |') == 2
    assert text.count('| RSI |') == 2
    assert text.count('| MACD |') == 2
    assert text.count('| SCALP |') == 2
    assert 'NO real orders are placed' in text
    assert 'dry-run simulation' in text
    # Buy & hold benchmark column present (synthetic series declines -39.5%).
    assert '| BH % |' in text
    assert '-39.5' in text
    # Chunk-stability table present, one row per strategy per window.
    assert '## Chunk Stability' in text
    assert text.count('(chunked) |') == 8


def test_build_report_chunk_section_disabled(tmp_path, monkeypatch):
    monkeypatch.setattr(backtest, 'fetch_ohlcv',
                        lambda *a, **k: _synthetic_df())
    out = tmp_path / 'REPORT.md'
    path = backtest.build_report_file(str(out), symbols=('AAA/USDT',),
                                      days_list=(7,), chunk_hours=0)
    text = open(path, encoding='utf-8').read()
    assert '## Chunk Stability' not in text
    assert '(chunked)' not in text


def test_build_report_file_handles_missing_data(tmp_path, monkeypatch):
    monkeypatch.setattr(backtest, 'fetch_ohlcv',
                        lambda *a, **k: None)
    out = tmp_path / 'REPORT.md'
    path = backtest.build_report_file(str(out), symbols=('ZZZ/USDT',),
                                      days_list=(1,))
    text = open(path, encoding='utf-8').read()
    assert text.count('no data') == 4  # one row per strategy
    # Missing data produces no chunk rows either.
    assert '(chunked)' not in text
