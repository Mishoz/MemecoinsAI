#!/usr/bin/env python3
"""memecoin_strategy_family_test.py — the CEX strategy families, on MEMECOINS.

The point of the program is memecoins, not BTC/ETH. The 5 strategy families
(volume momentum, RSI mean-rev, BB mean-rev, Donchian breakout, MA cross) were
previously tested on 13 MAJORS (only DOGE was a memecoin). This points the same
accounting at CEX-LISTED MEMECOINS to answer: do the verified CEX edges transfer
to high-volatility memecoins, or do they die on the volatility?

Same v2 accounting as cex_strategy_family_test.py: next-open fills (no look-ahead),
0.1% fee, 0.05% slip, 60/40 IS/OOS, fixed SL 2% / TP 8% (memecoins are far more
volatile, so tight stops may over-trigger — that itself is a finding).

Free/keyless (Binance public REST). Read-only.
"""
from __future__ import annotations
import json, statistics, urllib.request, datetime

BASE = "https://api.binance.com/api/v3/klines"
UA = {"User-Agent": "Mozilla/5.0 (memecoin strategy research)"}
FEE, SLIP, INITIAL = 0.001, 0.0005, 10000.0
SL, TP = 0.02, 0.08

# CEX-listed memecoins with >=600d of Binance history (verified 2026-12-15).
MEME_SYMBOLS = {
    "DOGE": "DOGEUSDT", "SHIB": "SHIBUSDT", "PEPE": "PEPEUSDT",
    "WIF": "WIFUSDT", "BONK": "BONKUSDT", "FLOKI": "FLOKIUSDT",
    "MEME": "MEMEUSDT", "NEIRO": "NEIROUSDT", "TURBO": "TURBOUSDT",
    "ACT": "ACTUSDT", "PNUT": "PNUTUSDT", "TRUMP": "TRUMPUSDT",
    "SANTOS": "SANTOSUSDT", "BOME": "BOMEUSDT", "DOGS": "DOGSUSDT",
    "CATI": "CATIUSDT", "SHELL": "SHELLUSDT",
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
    """Next-open execution: signal on bar i's close, fill at bar i+1's open."""
    n = len(bars)
    split = int(n * 0.6)
    cash, qty = INITIAL, 0.0
    entry = 0.0
    pending = None
    eq_is = eq_oos = INITIAL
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
    return None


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


def main():
    print("MEMECOIN strategy-family sweep (CEX-listed memecoins, v2 accounting)")
    print(f"{'symbol':8} " + " ".join(f"{n:>14}" for n, _ in STRATS))
    agg = {n: [] for n, _ in STRATS}
    per_sym = {}
    for sym, pair in MEME_SYMBOLS.items():
        try:
            bars = fetch_klines(pair, "1d", 1000)
        except Exception as e:
            print(f"{sym:8} load fail {str(e)[:40]}")
            continue
        if len(bars) < 60:
            print(f"{sym:8} too short ({len(bars)}d)")
            continue
        first = datetime.datetime.fromtimestamp(bars[0]["t"], datetime.UTC).strftime("%Y-%m-%d")
        # buy&hold benchmark over the full window
        bh = (bars[-1]["c"] / bars[0]["o"] - 1) * 100
        row = f"{sym:8} "
        per_sym[sym] = {"bh": bh, "ndays": len(bars), "first": first}
        for name, fn in STRATS:
            try:
                is_r, oos = backtest(bars, fn)
                agg[name].append(oos)
                row += f"{oos:>+9.1f}%/IS{is_r:>+5.0f}"
            except Exception:
                row += f"{'err':>14}"
        print(row + f"   | buyhold {bh:>+8.1f}% ({len(bars)}d)")

    print("\n=== OOS summary (median over memecoins) ===")
    for name, _ in STRATS:
        v = agg[name]
        if v:
            pos = sum(1 for x in v if x > 0)
            print(f"{name:16} median {statistics.median(v):+7.1f}%  mean {statistics.mean(v):+7.1f}%  "
                  f"positive {pos}/{len(v)}")
    bhs = [d["bh"] for d in per_sym.values()]
    if bhs:
        print(f"{'buy&hold':16} median {statistics.median(bhs):+7.1f}%  mean {statistics.mean(bhs):+7.1f}%")
    print("\n(major-coin reference medians: vol_mom +9.1, donchian +14.1, bb +3.8, rsi -23.0, ma -56.6)")


if __name__ == "__main__":
    main()