"""Tests for order_executor: dry-run safety + paper fills (no real orders)."""
import pytest

import config
from order_executor import OrderExecutor


class StubExchange:
    """Minimal ccxt-compatible stub that would FAIL if a real order were sent."""

    def __init__(self, last=50000.0):
        self.last = last
        self.real_orders = 0

    def fetch_ticker(self, symbol):
        return {'symbol': symbol, 'last': self.last, 'quoteVolume': 1.0}

    def create_market_order(self, symbol, side, amount):
        # Dry-run tests must NEVER reach this method.
        self.real_orders += 1
        raise AssertionError('real order attempted during dry-run test')

    def close(self):
        pass


@pytest.fixture()
def executor():
    ex = OrderExecutor()
    yield ex
    ex.close()


def test_executor_initializes_registry_exchanges(executor):
    assert 'binance' in executor.exchanges
    assert 'mexc' in executor.exchanges


def test_dry_run_is_default_and_simulates_fill(executor):
    stub = StubExchange(last=50000.0)
    executor.exchanges['binance'] = stub
    order = executor.execute_market_order('binance', 'BTC/USDT', 'buy', 0.001)
    assert order is not None
    assert order['dry_run'] is True
    assert order['price'] == 50000.0
    assert order['cost'] == pytest.approx(50.0)
    assert order['side'] == 'buy'
    assert stub.real_orders == 0, 'dry-run must not place a real order'


def test_explicit_dry_run_true(executor):
    executor.exchanges['mexc'] = StubExchange(last=0.5)
    order = executor.execute_market_order('mexc', 'DOGE/USDT', 'sell', 100.0,
                                          dry_run=True)
    assert order['dry_run'] is True
    assert order['cost'] == pytest.approx(50.0)


def test_unknown_exchange_returns_none(executor):
    assert executor.execute_market_order('nope', 'BTC/USDT', 'buy', 1.0) is None


def test_dry_run_ticker_failure_returns_none(executor):
    class BrokenExchange:
        def fetch_ticker(self, symbol):
            raise ValueError('boom')

        def close(self):
            pass

    executor.exchanges['binance'] = BrokenExchange()
    assert executor.execute_market_order('binance', 'BTC/USDT', 'buy', 1.0) is None


def test_config_dry_run_default_is_safe():
    assert config.DRY_RUN_DEFAULT is True


def test_live_smoke_dry_run(executor, reachable_exchange):
    """Live public ticker + simulated fill; skipped when no exchange API
    responds (offline or geo-restricted runner)."""
    if reachable_exchange is None:
        pytest.skip('no public exchange API reachable from this environment')
    order = executor.execute_market_order(reachable_exchange, 'BTC/USDT',
                                          'buy', 0.001)
    assert order is not None
    assert order['dry_run'] is True
    assert order['price'] > 0