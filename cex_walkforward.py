#!/usr/bin/env python3
"""cex_walkforward.py — 3-fold walk-forward for the traded CEX families.

donchian_robustness.py already fold-tested Donchian. This extends the same
walk-forward to the other two families the A/B traders actually run
(vol_momentum, bb_meanrev) plus Donchian for a clean side-by-side, so every
traded CEX family has a temporal-stability check: is its edge consistent
across time folds, or driven by one lucky period?

Method: split each symbol's ~1000 daily bars into 3 contiguous segments.
Backtest each segment independently (next-open fills, 0.1% fee, 0.05% slip,
fixed SL 2% / TP 8%). Report the median OOS return across symbols per fold.
A family whose edge is real shows positive medians in ALL folds, not just one.

READ-ONLY research. No orders. Mirrors cex_strategy_family_test accounting.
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
    if mom < 0:                      # momentum-decay exit (matches family test)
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


STRATS = [("vol_momentum", s_vol_momentum), ("bb_meanrev", s_bb),
          ("donchian_break", s_donchian)]


def backtest_segment(bars, strat):
    """Full-segment return with next-open execution + SL/TP (no IS/OOS split)."""
    n = len(bars)
    cash, qty, entry, pending = INITIAL, 0.0, 0.0, None
    for i in range(1, n):
        px = bars[i]["o"]
        if pending == "buy" and qty == 0:
            qty = cash * (1 - FEE - SLIP) / px
            entry = px
            cash = 0.0
        elif pending == "exit" and qty > 0:
            cash = qty * px * (1 - FEE - SLIP)
            qty = 0.0
        pending = None
        if qty > 0:
            if bars[i]["h"] >= entry * (1 + TP):
                cash = qty * entry * (1 + TP) * (1 - FEE - SLIP)
                qty = 0.0
            elif bars[i]["l"] <= entry * (1 - SL):
                cash = qty * entry * (1 - SL) * (1 - FEE - SLIP)
                qty = 0.0
        sig = strat(bars, i)
        if qty == 0 and sig is True:
            pending = "buy"
        elif qty > 0 and sig is False:
            pending = "exit"
    eq = cash + (qty * bars[-1]["c"] if qty > 0 else 0.0)
    return (eq / INITIAL - 1) * 100


BARS = {}
for sym in SYMBOLS:
    try:
        BARS[sym] = get_klines(sym, "1d", 1000)
    except Exception:
        pass
print(f"loaded {len(BARS)} symbols")

FOLDS = 3
print(f"\n=== {FOLDS}-fold walk-forward: median OOS% across symbols per fold ===")
print(f"{'family':16} " + "".join(f"{'fold'+str(f):>12}" for f in range(FOLDS)) + "   verdict")
for name, fn in STRATS:
    fold_meds = []
    for fold in range(FOLDS):
        vals = []
        for sym, bars in BARS.items():
            n = len(bars)
            if n < 200:
                continue
            f0 = int(n * fold / FOLDS)
            f1 = int(n * (fold + 1) / FOLDS)
            seg = bars[f0:f1]
            if len(seg) < 60:
                continue
            try:
                vals.append(backtest_segment(seg, fn))
            except Exception:
                pass
        fold_meds.append((statistics.median(vals) if vals else 0.0,
                          sum(1 for v in vals if v > 0), len(vals)))
    row = f"{name:16} "
    for med, pos, tot in fold_meds:
        row += f"{med:>+7.1f}%{pos:>2}/{tot:<2}"
    pos_folds = sum(1 for med, _, _ in fold_meds if med > 0)
    verdict = "STABLE" if pos_folds == FOLDS else ("mixed" if pos_folds else "unstable")
    row += f"   {verdict} ({pos_folds}/{FOLDS} folds positive)"
    print(row)

print("\nSTABLE = median OOS positive in every fold. A family that is positive in")
print("only one fold is period-driven, not a robust edge.")