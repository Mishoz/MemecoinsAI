"""Tests for market_data_stream (offline stubs + optional live smoke)."""
import pytest

from market_data_stream import MarketDataStream


class StubExchange:
    """Minimal ccxt-compatible stub."""

    def __init__(self, last=1.0):
        self.last = last
        self.calls = 0

    def fetch_ticker(self, symbol):
        self.calls += 1
        return {'symbol': symbol, 'last': self.last, 'quoteVolume': 10.0}

    def close(self):
        pass


@pytest.fixture()
def stream():
    s = MarketDataStream()
    yield s
    s.close()


def test_stream_initializes_registry_exchanges(stream):
    assert 'binance' in stream.exchanges
    assert 'mexc' in stream.exchanges


def test_fetch_ticker_unknown_exchange_returns_none(stream):
    assert stream.fetch_ticker('nope', 'BTC/USDT') is None


def test_fetch_ticker_single_shot(stream):
    stub = StubExchange(last=99.5)
    stream.exchanges['binance'] = stub
    ticker = stream.fetch_ticker('binance', 'ETH/USDT')
    assert ticker['last'] == 99.5
    assert stub.calls == 1


def test_fetch_ticker_continuously_respects_max_iterations(stream):
    stub = StubExchange()
    stream.exchanges['binance'] = stub
    stream.fetch_ticker_continuously('binance', 'BTC/USDT',
                                     interval=0.0, max_iterations=3)
    assert stub.calls == 3


def test_fetch_ticker_continuously_unknown_exchange_no_loop(stream):
    # Must return immediately instead of looping on a bad exchange name.
    stream.fetch_ticker_continuously('nope', 'BTC/USDT', interval=0.0)


def test_live_smoke_stream_one_poll(stream, network_available):
    """Live public-endpoint smoke test; skipped when the network is down."""
    if not network_available:
        pytest.skip('network unavailable')
    stream.fetch_ticker_continuously('binance', 'BTC/USDT',
                                     interval=0.0, max_iterations=1)