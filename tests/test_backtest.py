"""Tests for the backtest harness (offline, synthetic candles)."""
import pandas as pd
import pytest

from backtest import add_signals, run_backtest
from risk import RiskManager

LIMITS = {
    'max_drawdown_pct': 0.05,
    'stop_loss_pct': 0.02,
    'take_profit_pct': 0.10,
    'max_position_pct': 0.01,
}


def _df(prices, opens=None):
    """Build a synthetic OHLCV frame from a close-price list."""
    n = len(prices)
    opens = opens if opens is not None else prices
    return pd.DataFrame({
        'ts': pd.date_range('2026-01-01', periods=n, freq='h'),
        'open': [float(o) for o in opens],
        'high': [max(o, p) for o, p in zip(opens, prices)],
        'low': [min(o, p) for o, p in zip(opens, prices)],
        'close': [float(p) for p in prices],
        'volume': [1000.0] * n,
    })


def _flat_with_signal(signal_bar: 'int | None' = 0, value=1.0, n=10, price=100.0):
    """Build a flat-price frame with a single signal at `signal_bar` (None = no signal)."""
    df = _df([price] * n)
    df['signal'] = float('nan')
    if signal_bar is not None:
        df.loc[signal_bar, 'signal'] = value
    return df


@pytest.fixture()
def rm():
    return RiskManager(limits=LIMITS)


def test_add_signals_warmup_is_nan():
    df = _df(list(range(100, 140)))
    out = add_signals(df, fast=3, slow=5)
    assert out['signal'].iloc[:4].isna().all()


def test_add_signals_detects_cross_up_and_down():
    # Rise then fall guarantees one up-cross and one down-cross of SMAs.
    prices = list(range(100, 130)) + list(range(129, 99, -1))
    out = add_signals(_df(prices), fast=3, slow=5)
    assert (out['signal'] == 1.0).any()
    assert (out['signal'] == 0.0).any()


def test_flat_market_buy_then_signal_exit(rm):
    # Constant price: buy on signal bar 0, flat signal on bar 5.
    df = _flat_with_signal(signal_bar=0, value=1.0)
    df.loc[5, 'signal'] = 0.0
    result = run_backtest(df, risk=rm, starting_equity=1000.0, fee_pct=0.001)
    assert result['metrics']['n_trades'] == 1
    trade = result['trades'][0]
    assert trade['reason'] == 'signal'
    # Fills at raw prices: entry 100.0, exit 100.0 -> small fee-driven loss.
    assert trade['entry'] == pytest.approx(100.0)
    assert trade['exit'] == pytest.approx(100.0)
    assert trade['pnl'] < 0


def test_fill_uses_next_bar_open_not_signal_close(rm):
    # Signal bar closes at 100, NEXT bar opens at 110 -> entry must be ~110.
    closes = [100.0, 110.0, 110.0, 110.0, 110.0, 110.0]
    opens = [100.0, 110.0, 110.0, 110.0, 110.0, 110.0]
    df = _df(closes, opens=opens)
    df['signal'] = float('nan')
    df.loc[0, 'signal'] = 1.0
    df.loc[4, 'signal'] = 0.0  # forced exit so the trade is closed and recorded
    result = run_backtest(df, risk=rm, fee_pct=0.001)
    assert result['metrics']['n_trades'] == 1
    assert result['trades'][0]['entry'] == pytest.approx(110.0)


def test_intrabar_stop_loss_exits(rm):
    df = _flat_with_signal(signal_bar=0, value=1.0)
    # Bar 2 wicked down to 97 (< 98 stop) while closing at 100.
    df.loc[2, 'low'] = 97.0
    result = run_backtest(df, risk=rm, fee_pct=0.001)
    assert result['metrics']['n_trades'] == 1
    assert result['trades'][0]['reason'] == 'stop_loss'
    assert result['trades'][0]['exit'] == pytest.approx(98.0)


def test_intrabar_take_profit_exits(rm):
    df = _flat_with_signal(signal_bar=0, value=1.0)
    df.loc[3, 'high'] = 111.0  # above 110 target
    result = run_backtest(df, risk=rm, fee_pct=0.001)
    assert result['metrics']['n_trades'] == 1
    assert result['trades'][0]['reason'] == 'take_profit'
    assert result['trades'][0]['exit'] == pytest.approx(110.0)


def test_position_size_capped_by_equity(rm):
    df = _flat_with_signal(signal_bar=0, value=1.0)
    df.loc[5, 'signal'] = 0.0
    result = run_backtest(df, risk=rm, starting_equity=500.0, fee_pct=0.001)
    trade = result['trades'][0]
    # size = 1% of 500 = 5 quote; amount = 5 / raw entry price.
    assert trade['amount'] == pytest.approx(5.0 / 100.0)


def test_no_trades_when_no_signals(rm):
    df = _flat_with_signal(signal_bar=None)
    result = run_backtest(df, risk=rm)
    assert result['metrics']['n_trades'] == 0
    assert result['metrics']['final_equity'] == 1000.0