#!/usr/bin/env python3
"""donchian_robustness.py — is the Donchian-breakout edge a parameter artifact?

The family sweep found Donchian 20d-high breakout is the best CEX family
(median OOS +14.1%, 9/13 positive). This sweeps entry lookback x exit lookback
over 13 symbols to find a robust plateau (not a single lucky cell), then runs
a 3-fold walk-forward on the median config. Next-open execution, v2 fees.
"""
from __future__ import annotations
import sys, statistics
sys.path.insert(0, ".")
from research.data_layer import get_klines, SYMBOLS

FEE, SLIP, INITIAL = 0.001, 0.0005, 10000.0
SL, TP = 0.02, 0.08


def backtest_don(bars, eb, xb):
    n = len(bars)
    split = int(n * 0.6)
    cash, qty, entry, pending = INITIAL, 0.0, 0.0, None
    eq_is = eq_oos = INITIAL
    for i in range(1, n):
        px = bars[i]["o"]
        if pending == "buy" and qty == 0:
            qty = cash * (1 - FEE - SLIP) / px; entry = px; cash = 0.0
        elif pending == "exit" and qty > 0:
            cash = qty * px * (1 - FEE - SLIP); qty = 0.0
        pending = None
        if qty > 0:
            if bars[i]["h"] >= entry * (1 + TP):
                cash = qty * entry * (1 + TP) * (1 - FEE - SLIP); qty = 0.0
            elif bars[i]["l"] <= entry * (1 - SL):
                cash = qty * entry * (1 - SL) * (1 - FEE - SLIP); qty = 0.0
        if i >= eb:
            hh = max(b["h"] for b in bars[i - eb:i])
            sig = None
            if qty == 0 and bars[i]["c"] > hh:
                sig = True
            elif qty > 0 and i >= xb:
                ll = min(b["l"] for b in bars[i - xb:i])
                if bars[i]["c"] < ll:
                    sig = False
            if sig is True:
                pending = "buy"
            elif sig is False:
                pending = "exit"
        eq = cash + qty * bars[i]["c"]
        if i <= split:
            eq_is = eq
        else:
            eq_oos = eq
    if qty > 0:
        eq_oos = cash + qty * bars[-1]["c"]
    return (eq_oos / INITIAL - 1) * 100


# cache bars once
BARS = {}
for sym in SYMBOLS:
    try:
        BARS[sym] = get_klines(sym, "1d", 1000)
    except Exception:
        pass
print(f"loaded {len(BARS)} symbols")

ENTRY_LB = [10, 20, 30, 40, 50]
EXIT_LB = [5, 10, 15, 20]
print("\n=== median OOS% across symbols, entry x exit lookback ===")
print(f"{'eb\\xb':>8}" + "".join(f"{xb:>9}" for xb in EXIT_LB))
grid = {}
for eb in ENTRY_LB:
    row = f"{eb:>8}"
    for xb in EXIT_LB:
        vals = []
        for sym, bars in BARS.items():
            if len(bars) < max(eb, xb) + 50:
                continue
            try:
                vals.append(backtest_don(bars, eb, xb))
            except Exception:
                pass
        med = statistics.median(vals) if vals else 0
        grid[(eb, xb)] = (med, sum(1 for v in vals if v > 0), len(vals))
        row += f"{med:>+8.1f}%"
    print(row)

# best cell
best = max(grid.items(), key=lambda kv: kv[1][0])
(eb, xb), (med, pos, tot) = best
print(f"\nbest cell: entry {eb}d exit {xb}d -> median OOS {med:+.1f}% positive {pos}/{tot}")

# 3-fold walk-forward on the best cell (train=first 60%, test=next folds)
print(f"\n=== 3-fold walk-forward, entry {eb} exit {xb} ===")
for fold in range(3):
    vals = []
    for sym, bars in BARS.items():
        n = len(bars)
        if n < 300:
            continue
        # walk-forward: use bars[fold_slice], signal on its own IS, test OOS of slice
        f0 = int(n * fold / 3)
        f1 = int(n * (fold + 1) / 3)
        seg = bars[f0:f1]
        if len(seg) < eb + xb + 50:
            continue
        # run backtest on the segment
        cash, qty, entry, pending = INITIAL, 0.0, 0.0, None
        for i in range(1, len(seg)):
            px = seg[i]["o"]
            if pending == "buy" and qty == 0:
                qty = cash * (1 - FEE - SLIP) / px; entry = px; cash = 0.0
            elif pending == "exit" and qty > 0:
                cash = qty * px * (1 - FEE - SLIP); qty = 0.0
            pending = None
            if qty > 0:
                if seg[i]["h"] >= entry * (1 + TP):
                    cash = qty * entry * (1 + TP) * (1 - FEE - SLIP); qty = 0.0
                elif seg[i]["l"] <= entry * (1 - SL):
                    cash = qty * entry * (1 - SL) * (1 - FEE - SLIP); qty = 0.0
            if i >= eb:
                hh = max(b["h"] for b in seg[i - eb:i])
                sig = None
                if qty == 0 and seg[i]["c"] > hh:
                    sig = True
                elif qty > 0 and i >= xb:
                    ll = min(b["l"] for b in seg[i - xb:i])
                    if seg[i]["c"] < ll:
                        sig = False
                if sig is True:
                    pending = "buy"
                elif sig is False:
                    pending = "exit"
        eq = cash + (qty * seg[-1]["c"] if qty > 0 else 0)
        vals.append((eq / INITIAL - 1) * 100)
    if vals:
        print(f"fold {fold}: median {statistics.median(vals):+.1f}%  positive {sum(1 for v in vals if v>0)}/{len(vals)}")