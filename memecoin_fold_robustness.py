#!/usr/bin/env python3
"""memecoin_fold_robustness.py — is the memecoin vol_momentum edge regime-stable?

The memecoin family sweep showed vol_momentum +66.6% median OOS, 13/13 positive.
But memecoins are highly correlated and move together in seasons, so "13/13" may
be ONE memecoin bull phase, not 13 independent confirmations. The majors' Donchian
edge was fragile per-fold (+1% to +6%), so we must check.

Method: 5 SEQUENTIAL folds per memecoin (no overlap). For each fold we report the
strategy's return WITHIN that fold only (eq[fold_end]/eq[fold_start] - 1), using
next-open fills and prior-bar signals (no look-ahead). Then we aggregate per-fold
returns across all memecoins: if the edge is real, the median fold is positive and
most folds win; if it is a single-regime artifact, returns concentrate in one fold.

Families tested: vol_momentum (the standout) and bb_meanrev (second best).
"""
from __future__ import annotations
import json, statistics, urllib.request

BASE = "https://api.binance.com/api/v3/klines"
UA = {"User-Agent": "Mozilla/5.0 (memecoin fold robustness)"}
FEE, SLIP, INITIAL = 0.001, 0.0005, 10000.0
SL, TP = 0.02, 0.08
NFOLDS = 5

MEME_SYMBOLS = {
    "DOGE": "DOGEUSDT", "SHIB": "SHIBUSDT", "PEPE": "PEPEUSDT",
    "WIF": "WIFUSDT", "BONK": "BONKUSDT", "FLOKI": "FLOKIUSDT",
    "MEME": "MEMEUSDT", "NEIRO": "NEIROUSDT", "TURBO": "TURBOUSDT",
    "ACT": "ACTUSDT", "PNUT": "PNUTUSDT", "TRUMP": "TRUMPUSDT",
    "SANTOS": "SANTOSUSDT",
}


def fetch_klines(pair, interval="1d", limit=1000):
    url = f"{BASE}?symbol={pair}&interval={interval}&limit={limit}"
    req = urllib.request.Request(url, headers=UA)
    raw = json.load(urllib.request.urlopen(req, timeout=30))
    return [{"t": int(k[0]) // 1000, "o": float(k[1]), "h": float(k[2]),
             "l": float(k[3]), "c": float(k[4]), "v": float(k[5])} for k in raw]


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


STRATS = [("vol_momentum", s_vol_momentum), ("bb_meanrev", s_bb)]


def equity_curve(bars, strat):
    """Per-bar equity, next-open execution, intrabar SL/TP. No look-ahead."""
    n = len(bars)
    cash, qty = INITIAL, 0.0
    entry = 0.0
    pending = None
    eq = [INITIAL]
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
            hi = bars[i]["h"]; lo = bars[i]["l"]
            if hi >= entry * (1 + TP):
                cash = qty * entry * (1 + TP) * (1 - FEE - SLIP)
                qty = 0.0
            elif lo <= entry * (1 - SL):
                cash = qty * entry * (1 - SL) * (1 - FEE - SLIP)
                qty = 0.0
        sig = strat(bars, i)
        if qty == 0 and sig is True:
            pending = "buy"
        elif qty > 0 and sig is False:
            pending = "exit"
        eq.append(cash + qty * bars[i]["c"])
    return eq


def fold_returns(eq, nfolds):
    """Return within each sequential fold: eq[end]/eq[start] - 1."""
    n = len(eq)
    out = []
    step = n // nfolds
    for f in range(nfolds):
        a = f * step
        b = (f + 1) * step if f < nfolds - 1 else n - 1
        if b > a and eq[a] > 0:
            out.append((eq[b] / eq[a] - 1) * 100)
    return out


def main():
    all_folds = {name: [] for name, _ in STRATS}
    per_sym_fold = {name: {} for name, _ in STRATS}
    for sym, pair in MEME_SYMBOLS.items():
        try:
            bars = fetch_klines(pair, "1d", 1000)
        except Exception as e:
            print(f"{sym:8} load fail {str(e)[:40]}")
            continue
        if len(bars) < 250:
            print(f"{sym:8} too short ({len(bars)}d)")
            continue
        for name, fn in STRATS:
            eq = equity_curve(bars, fn)
            fr = fold_returns(eq, NFOLDS)
            all_folds[name].extend(fr)
            per_sym_fold[name][sym] = fr
        print(f"{sym:8} done ({len(bars)}d)")

    print("\n=== per-fold robustness (aggregate across all memecoins) ===")
    for name, _ in STRATS:
        v = all_folds[name]
        if not v:
            continue
        pos = sum(1 for x in v if x > 0)
        print(f"\n{name}: {len(v)} folds across memecoins")
        print(f"  median fold {statistics.median(v):+.1f}%  mean {statistics.mean(v):+.1f}%  "
              f"positive {pos}/{len(v)} ({100*pos/len(v):.0f}%)")
        # per-fold-index breakdown (is it concentrated in one fold/time-slice?)
        by_fold = [[] for _ in range(NFOLDS)]
        for sym, fr in per_sym_fold[name].items():
            for idx, r in enumerate(fr):
                if idx < NFOLDS:
                    by_fold[idx].append(r)
        for idx, frs in enumerate(by_fold):
            if frs:
                p = sum(1 for x in frs if x > 0)
                print(f"  fold {idx+1} (earliest->latest): median {statistics.median(frs):+.1f}%  "
                      f"positive {p}/{len(frs)}")

    print("\n=== per-memecoin fold consistency (vol_momentum) ===")
    for sym, fr in per_sym_fold["vol_momentum"].items():
        if fr:
            p = sum(1 for x in fr if x > 0)
            print(f"  {sym:8} folds: " + " ".join(f"{r:+7.1f}%" for r in fr) +
                  f"   ({p}/{len(fr)} positive)")


if __name__ == "__main__":
    main()