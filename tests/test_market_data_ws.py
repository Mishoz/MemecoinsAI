"""Tests for WebSocket streaming + REST fallback (offline, fake ccxt.pro)."""
import asyncio

from market_data_stream import MarketDataStream


class FakeBase:
    """Stand-in for a ccxt REST instance."""
    id = 'binance'

    def close(self):
        pass


class FakePro:
    """Stand-in for a ccxt.pro instance."""

    def __init__(self, fail=False):
        self.fail = fail
        self.closed = False
        self.calls = 0

    async def watch_ticker(self, symbol):
        self.calls += 1
        if self.fail:
            raise ConnectionError('ws down')
        return {'symbol': symbol, 'last': 100.0 + self.calls}

    async def close(self):
        self.closed = True


def _stream():
    stream = MarketDataStream.__new__(MarketDataStream)
    stream.exchanges = {'binance': FakeBase()}
    return stream


def test_watch_loop_processes_updates_and_closes():
    stream = _stream()
    pro = FakePro()
    received = []
    updates = asyncio.run(stream._watch_loop(pro, 'BTC/USDT', 3,
                                             received.append))
    assert updates == 3
    assert len(received) == 3
    assert pro.closed is True


def test_watch_loop_without_max_runs_until_error():
    stream = _stream()
    pro = FakePro(fail=True)
    import pytest
    with pytest.raises(ConnectionError):
        asyncio.run(stream._watch_loop(pro, 'BTC/USDT', None, None))
    assert pro.closed is True  # finally still closes


def test_fallback_to_polling_when_pro_unavailable(monkeypatch):
    stream = _stream()
    monkeypatch.setattr(stream, '_build_pro', lambda name: None)
    calls = []
    monkeypatch.setattr(stream, 'fetch_ticker_continuously',
                        lambda ex, sym, **kw: calls.append((ex, sym, kw)))
    stream.watch_ticker_continuously('binance', 'BTC/USDT', max_updates=2)
    assert calls == [('binance', 'BTC/USDT', {'max_iterations': 2})]


def test_fallback_to_polling_when_watch_fails(monkeypatch):
    stream = _stream()
    monkeypatch.setattr(stream, '_build_pro', lambda name: FakePro(fail=True))
    calls = []
    monkeypatch.setattr(stream, 'fetch_ticker_continuously',
                        lambda ex, sym, **kw: calls.append((ex, sym, kw)))
    stream.watch_ticker_continuously('binance', 'BTC/USDT', max_updates=1)
    assert len(calls) == 1


def test_build_pro_unknown_exchange_returns_none():
    stream = _stream()
    assert stream._build_pro('nope') is None

def test_watch_loop_records_snapshots_when_store_given():
    stream = _stream()
    recorded = []

    class RecStore:
        def record_ticker(self, exchange, symbol, ticker):
            recorded.append((exchange, symbol, ticker['last']))

    stream.store = RecStore()
    stream.snapshot_interval = 0.0
    stream._last_snapshot = {}
    pro = FakePro()
    updates = asyncio.run(stream._watch_loop(pro, 'BTC/USDT', 2, None,
                                             'binance'))
    assert updates == 2
    assert len(recorded) == 2
    assert recorded[0] == ('binance', 'BTC/USDT', 101.0)
