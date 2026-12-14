"""
Backtest v2 — clean accounting harness.
====================================================
Fixes every defect found in v1:
- Real OHLCV from Binance (data_layer.py), no synthetic highs.
- Signals on bar close, execution at NEXT bar open (no lookahead).
- Fees 0.1%/side + slippage 0.05%/side (Binance spot taker + slippage).
- Mark-to-market equity curve -> max drawdown can never exceed 100%.
- Long-only spot: P&L bounded at -100%.
- In-sample / out-of-sample split (60/40) reported separately.

Strategies:
1. Volume-confirmed momentum (the v1 candidate) — re-tested WITH fees.
2. Donchian breakout (the web lead: ETH +37.7% OOS) — now possible,
   real OHLC available.
3. Buy & hold benchmark.
"""
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from data_layer import get_klines, SYMBOLS  # noqa: E402

FEE = 0.001        # 0.1% per side
SLIP = 0.0005      # 0.05% per side
INITIAL = 10000.0


# ---------- indicators ----------
def sma(vals, n):
    out = [None] * len(vals)
    s = 0.0
    for i, v in enumerate(vals):
        s += v
        if i >= n:
            s -= vals[i - n]
        if i >= n - 1:
            out[i] = s / n
    return out


def atr(bars, n=14):
    out = [None] * len(bars)
    trs = []
    for i in range(1, len(bars)):
        h, l, pc = bars[i]["h"], bars[i]["l"], bars[i - 1]["c"]
        trs.append(max(h - l, abs(h - pc), abs(l - pc)))
    if len(trs) < n:
        return out
    a = sum(trs[:n]) / n
    out[n] = a
    for i in range(n + 1, len(trs)):
        a = (a * (n - 1) + trs[i]) / n
        out[i + 1] = a
    return out


# ---------- generic engine ----------
def run_engine(bars, signals, position_pct=1.0, oos_start=None,
               trail_pct=None, vol_target=None, vol_lookback=20):
    """signals: dict bar_index -> 'BUY'/'SELL' (decided at that bar's close,
    executed at next bar's open). SL/TP handled inside via exit levels.
    trail_pct: if set, replaces fixed SL with a chandelier trailing stop
    at trail_pct below the highest high since entry (checked intrabar).
    vol_target: if set, scale position down when realized ann. vol exceeds
    the target (pct = min(position_pct, vol_target/ann_vol); never levers up)."""
    cash = INITIAL
    qty = 0.0
    entry_price = 0.0
    entry_fee = 0.0
    sl = None
    tp = None
    highest = 0.0
    trades = []
    equity = []
    peak = INITIAL
    max_dd = 0.0

    n = len(bars)
    for i in range(n):
        bar = bars[i]
        o, h, l, c = bar["o"], bar["h"], bar["l"], bar["c"]

        # 1) manage open position: trailing stop ratchet + SL/TP intrabar
        if qty > 0:
            if trail_pct is not None:
                highest = max(highest, h)
                trail_stop = highest * (1 - trail_pct)
                sl = max(sl, trail_stop) if sl is not None else trail_stop
            exit_price = None
            if sl is not None and l <= sl:
                exit_price = sl
            elif tp is not None and h >= tp:
                exit_price = tp
            if exit_price is not None:
                px = exit_price * (1 - SLIP)
                proceeds = qty * px
                fee = proceeds * FEE
                cash += proceeds - fee
                pnl = proceeds - fee - (qty * entry_price + entry_fee)
                trades.append({"kind": "SL/TP", "t": bar["t"], "pnl": pnl,
                               "ret": pnl / (qty * entry_price + entry_fee)})
                qty = 0.0
                sl = tp = None
                highest = 0.0

        # 2) execute signal from PREVIOUS bar's close at THIS bar's open
        if i > 0 and signals.get(i - 1) in ("BUY", "SELL"):
            sig = signals[i - 1]
            px = o * (1 + SLIP) if sig == "BUY" else o * (1 - SLIP)
            if sig == "BUY" and qty == 0 and cash > 0:
                pct = position_pct
                if vol_target is not None and i >= vol_lookback:
                    import math
                    rets = [math.log(bars[j]["c"] / bars[j - 1]["c"])
                            for j in range(i - vol_lookback, i)]
                    mu = sum(rets) / len(rets)
                    var = sum((r - mu) ** 2 for r in rets) / (len(rets) - 1)
                    ann_vol = math.sqrt(var) * math.sqrt(365)
                    if ann_vol > 0:
                        pct = min(position_pct, vol_target / ann_vol)
                spend = cash * pct
                fee = spend * FEE
                qty = (spend - fee) / px
                cash -= spend
                entry_price = px
                entry_fee = fee
                highest = px
                sl = SL_LEVELS.get("sl")
                tp = SL_LEVELS.get("tp")
                if trail_pct is not None:
                    sl = None  # trailing stop initializes on next bar
                if sl and entry_price:
                    sl = entry_price * (1 - sl)
                if tp and entry_price:
                    tp = entry_price * (1 + tp)
            elif sig == "SELL" and qty > 0:
                proceeds = qty * px
                fee = proceeds * FEE
                cash += proceeds - fee
                pnl = proceeds - fee - (qty * entry_price + entry_fee)
                trades.append({"kind": "signal", "t": bar["t"], "pnl": pnl,
                               "ret": pnl / (qty * entry_price + entry_fee)})
                qty = 0.0
                sl = tp = None
                highest = 0.0

        eq = cash + qty * c
        equity.append(eq)
        peak = max(peak, eq)
        dd = (peak - eq) / peak if peak > 0 else 0.0
        max_dd = max(max_dd, dd)

    # close open position at last close for accounting
    if qty > 0:
        px = bars[-1]["c"] * (1 - SLIP)
        proceeds = qty * px
        fee = proceeds * FEE
        cash += proceeds - fee
        pnl = proceeds - fee - (qty * entry_price + entry_fee)
        trades.append({"kind": "final", "t": bars[-1]["t"], "pnl": pnl,
                       "ret": pnl / (qty * entry_price + entry_fee)})
        qty = 0.0

    final = cash
    total_ret = (final - INITIAL) / INITIAL
    wins = [t for t in trades if t["pnl"] > 0]
    losses = [t for t in trades if t["pnl"] <= 0]

    # OOS split
    oos_ret = None
    oos_dd = None
    if oos_start is not None:
        seg = equity[oos_start:]
        if seg:
            base = equity[oos_start - 1] if oos_start > 0 else INITIAL
            oos_ret = (seg[-1] - base) / base
            pk = base
            mdd = 0.0
            for e in seg:
                pk = max(pk, e)
                if pk > 0:
                    mdd = max(mdd, (pk - e) / pk)
            oos_dd = mdd

    return {
        "final": final, "total_ret": total_ret, "max_dd": max_dd,
        "n_trades": len(trades), "n_wins": len(wins), "n_losses": len(losses),
        "win_rate": len(wins) / len(trades) if trades else 0.0,
        "avg_win": sum(t["pnl"] for t in wins) / len(wins) if wins else 0.0,
        "avg_loss": sum(t["pnl"] for t in losses) / len(losses) if losses else 0.0,
        "oos_ret": oos_ret, "oos_dd": oos_dd,
        "trades": trades,
    }


SL_LEVELS = {"sl": 0.02, "tp": 0.08}  # defaults; set per-strategy


# ---------- strategy signal generators ----------
def vol_momentum_signals(bars, mom_p=10, vol_p=10, mom_thr=0.05, vol_mult=1.5):
    """v1 candidate: momentum > thr AND volume > mult*SMA(volume)."""
    closes = [b["c"] for b in bars]
    vols = [b["v"] for b in bars]
    vma = sma(vols, vol_p)
    sig = {}
    for i in range(1, len(bars)):
        if closes[i - mom_p] <= 0 or vma[i] is None:
            continue
        mom = (closes[i] - closes[i - mom_p]) / closes[i - mom_p]
        spike = vols[i] > vol_mult * vma[i]
        sig[i] = "BUY" if (mom > mom_thr and spike) else "SELL" if mom < 0 else None
    return {k: v for k, v in sig.items() if v}


def donchian_signals(bars, entry_p=20, exit_p=10, atr_n=14, atr_mult=2.0):
    """Breakout of entry_p-day high (excluding current bar); exit on
    exit_p-day low break. ATR stop tracked via SL_LEVELS at entry."""
    sig = {}
    for i in range(entry_p + 1, len(bars)):
        hh = max(b["h"] for b in bars[i - entry_p:i])
        ll = min(b["l"] for b in bars[max(0, i - exit_p):i])
        c = bars[i]["c"]
        if c > hh:
            sig[i] = "BUY"
        elif c < ll:
            sig[i] = "SELL"
    return sig


def buy_hold_signals(bars):
    return {0: "BUY"}


# ---------- reporting ----------
def fmt(r, label):
    oos = ""
    if r["oos_ret"] is not None:
        oos = f" | OOS {r['oos_ret'] * 100:+.1f}% (DD {r['oos_dd'] * 100:.1f}%)"
    print(f"  {label}: ret {r['total_ret'] * 100:+.1f}%, DD {r['max_dd'] * 100:.1f}%, "
          f"{r['n_trades']} trades, win {r['win_rate'] * 100:.0f}%"
          f" (avg W {r['avg_win']:.0f} / L {r['avg_loss']:.0f}){oos}")


def main():
    global SL_LEVELS
    days = int(sys.argv[1]) if len(sys.argv) > 1 else 365
    syms = sys.argv[2:] or list(SYMBOLS)

    for sym in syms:
        bars = get_klines(sym)
        if len(bars) > days:
            bars = bars[-days:]
        oos_start = int(len(bars) * 0.6)
        print(f"\n=== {sym} ({len(bars)} bars, last {bars[-1]['c']:.2f}) ===")

        # buy & hold benchmark
        r = run_engine(bars, buy_hold_signals(bars), 1.0, oos_start)
        fmt(r, "buy&hold        ")

        # volume momentum (v1 candidate, now with fees)
        for thr in (0.05, 0.07):
            SL_LEVELS = {"sl": 0.02, "tp": 0.08}
            sig = vol_momentum_signals(bars, 10, 10, thr, 1.5)
            r = run_engine(bars, sig, 1.0, oos_start)
            fmt(r, f"volmom thr={thr:.0%}  ")

        # donchian 20/10 with ATR stop (2x average ATR as % of price)
        a = atr(bars, 14)
        SL_LEVELS = {"sl": None, "tp": None}
        sig = donchian_signals(bars, 20, 10)
        atr_pcts = [a[i] / bars[i]["c"] for i in range(len(bars))
                    if a[i] and bars[i]["c"] > 0]
        if atr_pcts:
            avg_atr_pct = sum(atr_pcts) / len(atr_pcts)
            SL_LEVELS = {"sl": min(0.20, 2.0 * avg_atr_pct), "tp": None}
        r = run_engine(bars, sig, 1.0, oos_start)
        fmt(r, "donchian 20/10  ")


if __name__ == "__main__":
    main()