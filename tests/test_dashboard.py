"""Tests for the terminal dashboard (pure rendering + store round-trip)."""
import os

import pytest

import dashboard
from persistence import PersistenceStore


@pytest.fixture()
def store(tmp_path):
    db_path = tmp_path / 'dash_test.db'
    s = PersistenceStore(f'sqlite:///{db_path}')
    yield s
    s.close()


def test_trade_stats_counts(store):
    store.record_trade({'exchange': 'binance', 'symbol': 'DOGE/USDT',
                        'side': 'buy', 'amount': 10, 'price': 0.1,
                        'cost': 1.0, 'dry_run': True, 'status': 'backtest-signal'})
    store.record_trade({'exchange': 'binance', 'symbol': 'BTC/USDT',
                        'side': 'buy', 'amount': 0.001, 'price': 43000,
                        'cost': 43.0, 'dry_run': True, 'status': 'paper'})
    trades = store.recent_trades(limit=10)
    stats = dashboard.trade_stats(trades)
    assert stats == {'n': 2, 'dry_run': 2, 'live': 0}


def test_render_trade_rows_empty_placeholder():
    text = dashboard.render_trade_rows([])
    assert 'No trades recorded' in text


def test_render_trade_rows_table(store):
    store.record_trade({'exchange': 'binance', 'symbol': 'DOGE/USDT',
                        'side': 'buy', 'amount': 100.0, 'price': 0.123,
                        'cost': 12.3, 'dry_run': True, 'status': 'backtest-signal'})
    text = dashboard.render_trade_rows(store.recent_trades(limit=5), limit=5)
    assert 'SYMBOL' in text and 'DOGE/USDT' in text
    assert 'paper' in text
    assert 'backtest-signal' in text


def test_render_trade_rows_respects_limit(store):
    for i in range(5):
        store.record_trade({'exchange': 'binance', 'symbol': 'DOGE/USDT',
                            'side': 'buy', 'amount': float(i), 'price': 0.1,
                            'cost': 0.1, 'dry_run': True, 'status': 'x'})
    text = dashboard.render_trade_rows(store.recent_trades(limit=10), limit=2)
    body_rows = [line for line in text.splitlines() if 'DOGE/USDT' in line]
    assert len(body_rows) == 2


def test_render_snapshot_empty():
    assert 'No live snapshot' in dashboard.render_snapshot([])


def test_render_snapshot_lists_symbols():
    text = dashboard.render_snapshot([{'symbol': 'BTC/USDT', 'last': 43000.0}])
    assert 'BTC/USDT' in text and '43000' in text


def test_render_movers_empty():
    assert 'No movers available' in dashboard.render_movers([])


def test_render_movers_lists_with_source_tag():
    movers = [
        {'symbol': 'CREAM/USDT', 'last': 1.0, 'pct_change': 65.3,
         'volume': 1e5, 'exchange': 'binance'},
        {'symbol': 'ASM/USDT', 'last': 2.0, 'pct_change': 48.5,
         'volume': 1e3, 'exchange': 'mexc'},
    ]
    text = dashboard.render_movers(movers, limit=5)
    assert 'Top 2 movers' in text
    assert 'CREAM/USDT' in text and '+65.30%' in text and '[binance]' in text
    assert 'ASM/USDT' in text and '[mexc]' in text


def test_render_movers_respects_limit():
    movers = [{'symbol': f'TOK{i}/USDT', 'last': 1.0, 'pct_change': 10.0 - i,
               'volume': 1e3} for i in range(8)]
    text = dashboard.render_movers(movers, limit=3)
    assert 'Top 3 movers' in text
    assert 'TOK5/USDT' not in text

def test_render_snapshots_empty_placeholder():
    from dashboard import render_snapshots
    text = render_snapshots([])
    assert 'No ticker snapshots' in text
    assert '--record' in text


def test_render_snapshots_lists_rows_with_source():
    from datetime import datetime, timezone

    from dashboard import render_snapshots
    rows = [
        {'timestamp': datetime(2026, 12, 5, 18, 40, tzinfo=timezone.utc),
         'exchange': 'binance', 'symbol': 'BTC/USDT', 'last': 42568.99,
         'volume': 1234567.0},
    ]
    text = render_snapshots(rows)
    assert 'Recorded snapshots (1)' in text
    assert 'binance' in text and 'BTC/USDT' in text
    assert '42568.99' in text
    assert '1,234,567' in text


def test_render_snapshots_respects_limit():
    from dashboard import render_snapshots
    rows = [{'timestamp': None, 'exchange': 'x', 'symbol': f'S{i}/USDT',
             'last': 1.0, 'volume': None} for i in range(5)]
    text = render_snapshots(rows, limit=2)
    assert 'Recorded snapshots (2)' in text
    assert 'S0/USDT' in text and 'S2/USDT' not in text


def test_dashboard_cli_alert_trades(monkeypatch, capsys):
    import sys

    import alerts as alerts_module
    import dashboard

    captured = []

    class FakeAlerter:
        def send_trades(self, trades):
            captured.append(trades)
            return 1

    monkeypatch.setattr(alerts_module, 'TelegramAlerter', FakeAlerter)
    monkeypatch.setattr(sys, 'argv', ['dashboard.py', '--alert-trades', '2'])
    dashboard.main()
    out = capsys.readouterr().out
    assert 'Telegram trades alert delivered: 1' in out
    assert len(captured) == 1 and isinstance(captured[0], list)
