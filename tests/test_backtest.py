"""Tests for the backtest harness (offline, synthetic candles)."""
import pandas as pd
import pytest

from backtest import (add_atr, add_macd_signals, add_rsi_signals, add_scalp_signals,
                      add_signals, build_signals, run_backtest,
                      run_chunked_backtest)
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


# --- RSI strategy ---

def test_rsi_warmup_is_nan():
    df = _df([100.0] * 20)
    out = add_rsi_signals(df, period=14)
    # Wilder smoothing needs `period` observations; diff() makes bar 0 NaN,
    # so the first 14 rows have no RSI and no signal.
    assert out['rsi'].iloc[:14].isna().all()
    assert out['signal'].iloc[:14].isna().all()


def test_rsi_buy_on_oversold_recovery():
    decline = [100.0 - i for i in range(25)]          # 100 -> 76
    recovery = [76.0 + 0.8 * i for i in range(1, 26)]  # grind up
    out = add_rsi_signals(_df(decline + recovery), period=14)
    assert (out['rsi'] < 30.0).any()          # oversold during decline
    assert (out['signal'] == 1.0).any()       # buy when RSI recovers above 30


def test_rsi_flat_on_overbought_cooling():
    decline = [100.0 - i for i in range(25)]
    rally = [76.0 + 0.8 * i for i in range(1, 41)]   # pushes RSI above 70
    dip = [108.0 - 1.2 * i for i in range(1, 16)]      # RSI cools below 70
    out = add_rsi_signals(_df(decline + rally + dip), period=14)
    assert (out['rsi'] > 70.0).any()
    assert (out['signal'] == 0.0).any()       # flat when RSI crosses below 70


# --- MACD strategy ---

def test_macd_warmup_is_nan():
    df = _df([100.0 + i for i in range(60)])
    out = add_macd_signals(df, fast=12, slow=26, signal=9)
    # Slow EMA needs 26 bars; the signal EMA needs 9 MACD values on top ->
    # first valid signal line at index 33 (25 + 9 - 1).
    assert out['macd_signal'].iloc[:33].isna().all()
    assert pd.notna(out['macd_signal'].iloc[33])


def test_macd_flat_market_has_no_signals():
    # Constant price: MACD == signal line == 0 once defined -> no crosses.
    out = add_macd_signals(_df([100.0] * 60))
    assert out['signal'].isna().all()


def test_macd_buy_on_cross_up_and_flat_on_cross_down():
    # Rally then sell-off: MACD crosses above then below its signal line.
    prices = [float(p) for p in list(range(100, 140)) + list(range(139, 99, -1))]
    out = add_macd_signals(_df(prices))
    assert (out['signal'] == 1.0).any()
    assert (out['signal'] == 0.0).any()


def test_macd_buy_on_decline_recovery():
    decline = [100.0 - i for i in range(30)]           # 100 -> 71
    recovery = [70.0 + 0.8 * i for i in range(1, 31)]  # grind back up
    out = add_macd_signals(_df(decline + recovery))
    assert (out['signal'] == 1.0).any()                # momentum turns up


def test_build_signals_dispatch():
    df = _df([100.0 + i for i in range(40)])
    assert 'rsi' in build_signals(df, strategy='rsi').columns
    assert 'sma_fast' in build_signals(df, strategy='sma').columns
    assert 'macd_hist' in build_signals(df, strategy='macd').columns
    # Strategy-specific params must not leak into the other builder.
    build_signals(df, strategy='rsi', fast=9, slow=21)
    build_signals(df, strategy='macd', period=14)
    with pytest.raises(ValueError):
        build_signals(df, strategy='bollinger')


# --- Chunked (walk-forward style) validation ---

def test_chunked_backtest_splits_and_summarizes(rm):
    df = _flat_with_signal(signal_bar=None, n=30)
    result = run_chunked_backtest(df, risk=rm, chunk_hours=10)
    assert result['summary']['n_chunks'] == 3
    assert len(result['chunks']) == 3
    # No signals anywhere -> flat equity, zero returns everywhere.
    assert result['summary']['n_positive_chunks'] == 0
    assert result['summary']['mean_return_pct'] == 0.0


def test_chunked_includes_short_tail(rm):
    df = _flat_with_signal(signal_bar=None, n=25)
    result = run_chunked_backtest(df, risk=rm, chunk_hours=10)
    # Chunks of 10 + 10 + 5 bars; the 5-bar tail is still >= 2 bars.
    assert result['summary']['n_chunks'] == 3


def test_chunked_skips_tiny_tail(rm):
    df = _flat_with_signal(signal_bar=None, n=21)
    result = run_chunked_backtest(df, risk=rm, chunk_hours=10)
    # Tail of 1 bar is too short to trade -> dropped.
    assert result['summary']['n_chunks'] == 2


def test_chunked_summary_stats(rm):
    prices = [100.0 - i for i in range(20)]  # declining -> losing trade
    df = _df(prices)
    df['signal'] = float('nan')
    df.loc[0, 'signal'] = 1.0   # buy in chunk 1
    df.loc[5, 'signal'] = 0.0   # exit in chunk 1
    result = run_chunked_backtest(df, risk=rm, chunk_hours=10)
    summary = result['summary']
    returns = [c['total_return_pct'] for c in result['chunks']]
    assert summary['n_chunks'] == 2
    assert summary['mean_return_pct'] == pytest.approx(sum(returns) / 2)
    assert summary['worst_return_pct'] == min(returns)
    assert summary['best_return_pct'] == max(returns)
    assert returns[0] < 0  # the decline costs money after fees
class _RecordingRisk:
    """Risk double that records volatility_adjusted_size calls."""

    def __init__(self):
        self.vol_calls = []

    def check_exit(self, entry, close, bar_low=None, bar_high=None):
        return None

    def stop_loss_price(self, entry):
        return entry * 0.98

    def take_profit_price(self, entry):
        return entry * 1.10

    def position_size(self, equity):
        return equity * 0.01

    def volatility_adjusted_size(self, equity, entry, atr, target_atr_pct=0.01):
        self.vol_calls.append((equity, entry, atr))
        return equity * 0.005

    def max_drawdown(self, curve):
        return 0.0

    def breach_drawdown(self, curve):
        return False


def test_add_atr_rolling_true_range():
    prices = [100.0] * 20
    df = _df(prices)
    df['high'] = [p + 2 for p in prices]
    df['low'] = [p - 2 for p in prices]
    out = add_atr(df, period=5)
    assert out['atr'].iloc[:4].isna().all()
    # Constant 4-wide candles, no gaps -> TR == 4 -> ATR == 4 after warmup.
    assert (out['atr'].iloc[5:] == 4.0).all()


def test_vol_sizing_routes_through_risk_method():
    rec = _RecordingRisk()
    df = _flat_with_signal(signal_bar=0, value=1.0)
    df.loc[5, 'signal'] = 0.0  # close the position so the trade is recorded
    result = run_backtest(df, risk=rec, vol_sizing=True)
    assert rec.vol_calls, "volatility_adjusted_size should be called on entry"
    # Sized at 0.5% of 1000 equity -> amount = 5 / 100 = 0.05
    assert result['trades'][0]['amount'] == pytest.approx(0.05)


def test_default_sizing_ignores_vol_method():
    rec = _RecordingRisk()
    df = _flat_with_signal(signal_bar=0, value=1.0)
    df.loc[5, 'signal'] = 0.0
    result = run_backtest(df, risk=rec)
    assert not rec.vol_calls
    # Flat cap: 1% of 1000 -> amount = 10 / 100 = 0.1
    assert result['trades'][0]['amount'] == pytest.approx(0.1)

def test_atr_stop_used_instead_of_fixed_stop(rm):
    # Entry at 100 with ATR 5 at the signal bar and mult 2 -> stop at 90.
    # A dip to 95 must NOT stop out (fixed 2% stop would fire at 98);
    # a dip to 89 must stop out at exactly 90.
    df = _df([100.0] * 10)
    df.loc[2, 'low'] = 95.0
    df.loc[3, 'low'] = 89.0
    df['atr'] = 5.0
    df['signal'] = float('nan')
    df.loc[0, 'signal'] = 1.0
    result = run_backtest(df, rm, atr_stop_mult=2.0)
    assert result['trades'], "expected a stop-loss exit"
    trade = result['trades'][0]
    assert trade['reason'] == 'stop_loss'
    assert trade['exit'] == pytest.approx(90.0)
    assert str(trade['exit_bar']) == str(df.iloc[3]['ts'])


def test_atr_stop_falls_back_to_fixed_stop_without_valid_atr(rm):
    # NaN ATR at entry (warmup) -> fixed percentage stop applies as before.
    df = _df([100.0] * 10)
    df.loc[3, 'low'] = 97.0  # below the fixed 2% stop (98)
    df['atr'] = float('nan')
    df['signal'] = float('nan')
    df.loc[0, 'signal'] = 1.0
    result = run_backtest(df, rm, atr_stop_mult=2.0)
    assert result['trades'][0]['reason'] == 'stop_loss'
    assert result['trades'][0]['exit'] == pytest.approx(98.0)


# ---------------------------------------------------------------------------
# Scalp strategy (momentum bursts: EMA cross + volume surge in,
# RSI spike / EMA cross-down out)
# ---------------------------------------------------------------------------

def _scalp_df(rally_bars=10, down_bars=0, rally_vol=5000.0, flat_vol=1000.0):
    """Flat warmup, then a +2%/bar rally (optionally followed by a decline)."""
    prices = [100.0] * 30
    vols = [flat_vol] * 30
    p = 100.0
    for _ in range(rally_bars):
        p *= 1.02
        prices.append(p)
        vols.append(rally_vol)
    for _ in range(down_bars):
        p *= 0.98
        prices.append(p)
        vols.append(flat_vol)
    n = len(prices)
    return pd.DataFrame({
        'ts': pd.date_range('2026-01-01', periods=n, freq='h'),
        'open': prices,
        'high': prices,
        'low': prices,
        'close': prices,
        'volume': vols,
    })


def test_scalp_entry_requires_volume_surge():
    df = _scalp_df(rally_vol=5000.0)  # surge during the rally
    out = add_scalp_signals(df)
    assert (out['signal'] == 1.0).any()
    # identical price path on flat volume -> no confirmed entry
    out2 = add_scalp_signals(_scalp_df(rally_vol=1000.0))
    assert not (out2['signal'] == 1.0).any()


def test_scalp_exit_on_rsi_spike_after_entry():
    df = _scalp_df(rally_bars=14, rally_vol=5000.0)
    out = add_scalp_signals(df)
    entries = out.index[out['signal'] == 1.0]
    exits = out.index[out['signal'] == 0.0]
    assert len(entries) >= 1
    assert len(exits) >= 1
    assert exits[0] > entries[0]  # take-profit follows the entry


def test_scalp_exit_on_cross_down_only():
    # rsi_exit=101 disables the RSI exit -> any 0 must be the EMA cross-down
    df = _scalp_df(rally_bars=10, down_bars=25, rally_vol=5000.0)
    out = add_scalp_signals(df, rsi_exit=101.0)
    assert (out['signal'] == 1.0).any()
    assert (out['signal'] == 0.0).any()


def test_build_signals_scalp_dispatch_filters_params():
    df = _scalp_df()
    out = build_signals(df, 'scalp', fast=5, slow=10, volume_window=5,
                        volume_mult=1.2, rsi_period=3, rsi_exit=75.0,
                        bogus_param=1)
    assert 'signal' in out.columns and 'ema_fast' in out.columns
    with pytest.raises(ValueError):
        build_signals(df, 'not_a_strategy')
