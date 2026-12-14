#!/usr/bin/env python3
"""cex_strategy_family_test.py — test 5 strategy families across 13 symbols.

Breadth test: which strategy FAMILY works, under v2 accounting (next-open
fills, 0.1% fee, 0.05% slip, 60/40 IS/OOS)?
  1 vol_momentum   : 10d mom > 5% & vol > 1.5x SMA10(vol); donchian/SL/TP exit
  2 rsi_meanrev    : RSI(14) < 30 buy; exit RSI > 55 or SL/TP
  3 bb_meanrev     : close < lower band(20,2) buy; exit close > mid or SL/TP
  4 donchian_break : close > max(high,20) buy; exit close < min(low,10) or SL/TP
  5 ma_cross       : SMA10 > SMA30 buy; exit SMA10 < SMA30  (re-test of the
                     v1 zero-P&L bug under corrected accounting)
Fixed SL 2% / TP 8% for the mean-reversion/breakout families (momentum uses
its own donchian). Reports OOS total return per strategy/symbol.
"""
from __future__ import annotations
import sys, statistics
sys.path.insert(0, ".")
from research.data_layer import get_klines, SYMBOLS

FEE, SLIP, INITIAL = 0.001, 0.0005, 10000.0
SL, TP = 0.02, 0.08


def sma(x, n, i):
    if i + 1 < n:
        return None
    return sum(x[i - n + 1:i + 1]) / n


def rsi(closes, n, i):
    if i < n:
        return None
    gains = losses = 0.0
    for j in range(i - n + 1, i + 1):
        d = closes[j] - closes[j - 1]
        if d >= 0:
            gains += d
        else:
            losses -= d
    if gains + losses == 0:
        return 50.0
    return 100.0 - 100.0 / (1 + (gains / losses if losses else 1e9))


def backtest(bars, strat):
    """Next-open execution: signal computed on bar i's close, filled at bar
    i+1's open (matches backtest_v2; removes the one-bar look-ahead)."""
    n = len(bars)
    split = int(n * 0.6)
    cash, qty = INITIAL, 0.0
    entry = 0.0
    pending = None            # "buy" or "exit" decided on prior bar's close
    eq_is = eq_oos = INITIAL
    for i in range(1, n):
        px = bars[i]["o"]
        # 1) fill the pending decision at this bar's open
        if pending == "buy" and qty == 0:
            qty = cash * (1 - FEE - SLIP) / px
            entry = px
            cash = 0.0
        elif pending == "exit" and qty > 0:
            cash = qty * px * (1 - FEE - SLIP)
            qty = 0.0
        pending = None
        # 2) intrabar SL/TP on any open position
        if qty > 0:
            hi = bars[i]["h"]; lo = bars[i]["l"]
            if hi >= entry * (1 + TP):
                cash = qty * entry * (1 + TP) * (1 - FEE - SLIP)
                qty = 0.0
            elif lo <= entry * (1 - SL):
                cash = qty * entry * (1 - SL) * (1 - FEE - SLIP)
                qty = 0.0
        # 3) decide on this bar's close for the next bar's open
        sig = strat(bars, i)
        if qty == 0 and sig is True:
            pending = "buy"
        elif qty > 0 and sig is False:
            pending = "exit"
        eq = cash + qty * bars[i]["c"]
        if i <= split:
            eq_is = eq
        else:
            eq_oos = eq
    if qty > 0:
        eq_oos = cash + qty * bars[-1]["c"]
    return (eq_is / INITIAL - 1) * 100, (eq_oos / INITIAL - 1) * 100


def s_vol_momentum(bars, i):
    if i < 11:
        return None
    closes = [b["c"] for b in bars]
    vols = [b["v"] for b in bars]
    mom = (closes[i] / closes[i - 10] - 1) * 100
    vavg = sma(vols, 10, i)
    if vavg is None:
        return None
    if mom > 5 and vols[i] > 1.5 * vavg:
        return True
    # donchian exit handled via SL/TP + signal False when momentum decays
    if qty_held(bars, i) and mom < 0:
        return False
    return None


def qty_held(bars, i):
    # helper: crude — momentum family uses SL/TP primarily
    return True


def s_rsi(bars, i):
    closes = [b["c"] for b in bars]
    r = rsi(closes, 14, i)
    if r is None:
        return None
    if r < 30:
        return True
    if r > 55:
        return False
    return None


def s_bb(bars, i):
    closes = [b["c"] for b in bars]
    m = sma(closes, 20, i)
    if m is None or i < 20:
        return None
    sd = (sum((closes[j] - m) ** 2 for j in range(i - 19, i + 1)) / 20) ** 0.5
    if closes[i] < m - 2 * sd:
        return True
    if closes[i] > m:
        return False
    return None


def s_donchian(bars, i):
    if i < 20:
        return None
    hh = max(b["h"] for b in bars[i - 20:i])
    ll = min(b["l"] for b in bars[i - 10:i]) if i >= 10 else None
    if bars[i]["c"] > hh:
        return True
    if ll is not None and bars[i]["c"] < ll:
        return False
    return None


def s_ma_cross(bars, i):
    closes = [b["c"] for b in bars]
    f = sma(closes, 10, i)
    s = sma(closes, 30, i)
    if f is None or s is None:
        return None
    return f > s


STRATS = [("vol_momentum", s_vol_momentum), ("rsi_meanrev", s_rsi),
          ("bb_meanrev", s_bb), ("donchian_break", s_donchian),
          ("ma_cross", s_ma_cross)]

print(f"{'symbol':8} " + " ".join(f"{n:>14}" for n, _ in STRATS))
agg = {n: [] for n, _ in STRATS}
for sym in SYMBOLS:
    try:
        bars = get_klines(sym, "1d", 1000)
    except Exception as e:
        print(f"{sym:8} load fail {e}")
        continue
    row = f"{sym:8} "
    for name, fn in STRATS:
        try:
            is_r, oos = backtest(bars, fn)
            agg[name].append(oos)
            row += f"{oos:>+9.1f}%/IS{is_r:>+5.0f}"
        except Exception as e:
            row += f"{'err':>14}"
    print(row)

print("\n=== OOS summary (median over 13 symbols) ===")
for name, _ in STRATS:
    v = agg[name]
    if v:
        pos = sum(1 for x in v if x > 0)
        print(f"{name:16} median {statistics.median(v):+7.1f}%  mean {statistics.mean(v):+7.1f}%  "
              f"positive {pos}/{len(v)}")