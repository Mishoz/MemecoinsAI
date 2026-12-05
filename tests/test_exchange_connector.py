"""Smoke tests for exchange_connector (public endpoints, no keys)."""
import pytest

from exchange_connector import ExchangeConnector


class StubExchange:
    """Minimal ccxt-compatible stub for offline unit tests."""

    def __init__(self, last=42000.0):
        self.last = last
        self.closed = False

    def fetch_ticker(self, symbol):
        return {'symbol': symbol, 'last': self.last, 'quoteVolume': 123.0}

    def close(self):
        self.closed = True


@pytest.fixture()
def connector():
    conn = ExchangeConnector()
    yield conn
    conn.close()


def test_connector_initializes_registry_exchanges(connector):
    assert 'binance' in connector.exchanges
    assert 'mexc' in connector.exchanges


def test_get_ticker_unknown_exchange_returns_none(connector):
    assert connector.get_ticker('nope', 'BTC/USDT') is None


def test_get_ticker_with_stub(connector):
    connector.exchanges['binance'] = StubExchange(last=50000.0)
    ticker = connector.get_ticker('binance', 'BTC/USDT')
    assert ticker is not None
    assert ticker['last'] == 50000.0


def test_get_ticker_handles_exchange_error(connector):
    class BrokenExchange:
        def fetch_ticker(self, symbol):
            raise ValueError('boom')

        def close(self):
            pass

    connector.exchanges['binance'] = BrokenExchange()
    assert connector.get_ticker('binance', 'BTC/USDT') is None


def test_live_smoke_ticker(connector, reachable_exchange):
    """Live public-endpoint smoke test; skipped when no exchange API responds
    (offline or geo-restricted runner, e.g. Binance HTTP 451)."""
    if reachable_exchange is None:
        pytest.skip('no public exchange API reachable from this environment')
    ticker = connector.get_ticker(reachable_exchange, 'BTC/USDT')
    assert ticker is not None, f'live {reachable_exchange} ticker fetch failed'
    assert float(ticker['last']) > 0