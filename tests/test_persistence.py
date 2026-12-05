"""Tests for the persistence layer (in-memory SQLite)."""
import pytest

from persistence import PersistenceStore


@pytest.fixture()
def store():
    s = PersistenceStore(db_url='sqlite://')
    yield s
    s.close()


def _order(**overrides):
    order = {
        'id': 'dry-run-abc123',
        'exchange': 'binance',
        'symbol': 'BTC/USDT',
        'side': 'buy',
        'amount': 0.001,
        'price': 50000.0,
        'cost': 50.0,
        'dry_run': True,
        'status': 'closed',
    }
    order.update(overrides)
    return order


def test_record_and_read_trade(store):
    stored = store.record_trade(_order())
    assert stored.id is not None
    trades = store.recent_trades()
    assert len(trades) == 1
    assert trades[0]['symbol'] == 'BTC/USDT'
    assert trades[0]['dry_run'] is True


def test_record_trade_symbol_filter(store):
    store.record_trade(_order(symbol='BTC/USDT'))
    store.record_trade(_order(symbol='DOGE/USDT', side='sell'))
    doge = store.recent_trades(symbol='DOGE/USDT')
    assert len(doge) == 1
    assert doge[0]['side'] == 'sell'


def test_recent_trades_newest_first_and_limit(store):
    for i in range(5):
        store.record_trade(_order(amount=0.001 * (i + 1)))
    recent = store.recent_trades(limit=2)
    assert len(recent) == 2
    assert recent[0]['amount'] == 0.005  # last recorded


def test_record_and_read_ticker_snapshot(store):
    store.record_ticker('binance', 'BTC/USDT',
                        {'last': 50000.0, 'quoteVolume': 1.5e9})
    snapshots = store.recent_tickers(symbol='BTC/USDT')
    assert len(snapshots) == 1
    assert snapshots[0]['last'] == 50000.0
    assert snapshots[0]['volume'] == 1.5e9


def test_paper_trade_flagged(store):
    store.record_trade(_order(dry_run=True))
    store.record_trade(_order(dry_run=False))
    trades = store.recent_trades()
    flags = sorted(t['dry_run'] for t in trades)
    assert flags == [False, True]