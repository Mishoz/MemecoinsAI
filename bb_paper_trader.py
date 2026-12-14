#!/usr/bin/env python3
"""bb_paper_trader.py — A/B forward-test of Bollinger-band mean reversion.

cex_strategy_family_test.py: bb_meanrev (20,2) median OOS +3.8%, 7/13 positive —
mildly positive, weaker than the breakout families. This forward-tests it live on
the SAME fake $10,000 / same 5 symbols as the volume-momentum and Donchian
traders, so all three CEX strategies can be compared head-to-head.

Entry (latest CLOSED daily bar): close < lower band (SMA20 - 2*SD20).
Exit: close > middle band (SMA20), or SL 2% / TP 8% on live price.
Fake balance only, Binance public REST, no credentials.
State: data/bb_state.json; trades: data/bb_trades.jsonl;
equity marks: data/bb_equity.jsonl.
"""
import json
import os
import time
import urllib.request

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
STATE_PATH = os.path.join(DATA_DIR, "bb_state.json")
TRADES_PATH = os.path.join(DATA_DIR, "bb_trades.jsonl")
EQUITY_PATH = os.path.join(DATA_DIR, "bb_equity.jsonl")

SLEEVES = {"BTC": 2000.0, "ETH": 2000.0, "SOL": 2000.0,
           "XRP": 2000.0, "DOGE": 2000.0}
BB_LEN = 20
BB_K = 2.0
SL_PCT = 0.02
TP_PCT = 0.08
UA = {"User-Agent": "Mozilla/5.0 (paper-trading research)"}


def http_json(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read())


def fetch_bars(symbol, limit=40):
    url = (f"https://api.binance.com/api/v3/klines?symbol={symbol}USDT"
           f"&interval=1d&limit={limit}")
    raw = http_json(url)
    return [{"t": int(k[0]) // 1000, "h": float(k[2]), "l": float(k[3]),
             "c": float(k[4]),
             "closed": int(k[6]) < int(time.time() * 1000)} for k in raw]


def fetch_price(symbol):
    url = f"https://api.binance.com/api/v3/ticker/price?symbol={symbol}USDT"
    return float(http_json(url)["price"])


def load_state():
    if os.path.exists(STATE_PATH):
        with open(STATE_PATH) as f:
            return json.load(f)
    return {sym: {"cash": cash, "qty": 0.0, "entry_price": 0.0,
                  "entry_ts": 0} for sym, cash in SLEEVES.items()}


def save_state(state):
    tmp = STATE_PATH + ".tmp"
    with open(tmp, "w") as f:
        json.dump(state, f, indent=1)
    os.replace(tmp, STATE_PATH)


def append_jsonl(path, rec):
    with open(path, "a") as f:
        f.write(json.dumps(rec) + "\n")


def sma(values, n):
    return sum(values[-n:]) / n


def stdev(values, n):
    mu = sma(values, n)
    var = sum((v - mu) ** 2 for v in values[-n:]) / n
    return var ** 0.5


def evaluate_signal(bars):
    closed = [b for b in bars if b["closed"]]
    if len(closed) < BB_LEN + 1:
        return None
    closes = [b["c"] for b in closed]
    mid = sma(closes, BB_LEN)
    lower = mid - BB_K * stdev(closes, BB_LEN)
    last = closes[-1]
    if last < lower:
        return "BUY"          # below lower band -> mean-revert up
    if last > mid:
        return "SELL"         # back to middle band -> exit
    return None


def cycle():
    os.makedirs(DATA_DIR, exist_ok=True)
    state = load_state()
    now = int(time.time())
    prices = {}
    for sym in SLEEVES:
        try:
            prices[sym] = fetch_price(sym)
            bars = fetch_bars(sym)
        except Exception as exc:  # noqa: BLE001
            print(f"[{sym}] fetch error: {exc}")
            continue
        price = prices[sym]
        sleeve = state[sym]
        sig = evaluate_signal(bars)

        if sleeve["qty"] > 0:
            ep = sleeve["entry_price"]
            if price <= ep * (1 - SL_PCT):
                proceeds = sleeve["qty"] * price
                sleeve["cash"] += proceeds
                pnl = proceeds - sleeve["qty"] * ep
                append_jsonl(TRADES_PATH, {"ts": now, "sym": sym, "kind": "SL",
                                           "price": price, "qty": sleeve["qty"],
                                           "pnl": pnl})
                sleeve.update(qty=0.0, entry_price=0.0, entry_ts=0)
                print(f"[{sym}] SL exit @ {price:.4f} pnl {pnl:+.2f}")
            elif price >= ep * (1 + TP_PCT):
                proceeds = sleeve["qty"] * price
                sleeve["cash"] += proceeds
                pnl = proceeds - sleeve["qty"] * ep
                append_jsonl(TRADES_PATH, {"ts": now, "sym": sym, "kind": "TP",
                                           "price": price, "qty": sleeve["qty"],
                                           "pnl": pnl})
                sleeve.update(qty=0.0, entry_price=0.0, entry_ts=0)
                print(f"[{sym}] TP exit @ {price:.4f} pnl {pnl:+.2f}")

        if sig == "BUY" and sleeve["qty"] == 0 and sleeve["cash"] > 1:
            qty = sleeve["cash"] / price
            sleeve["cash"] = 0.0
            sleeve.update(qty=qty, entry_price=price, entry_ts=now)
            append_jsonl(TRADES_PATH, {"ts": now, "sym": sym, "kind": "BUY",
                                       "price": price, "qty": qty, "pnl": None})
            print(f"[{sym}] BUY @ {price:.4f} qty {qty:.4f}")
        elif sig == "SELL" and sleeve["qty"] > 0:
            qty_held = sleeve["qty"]
            proceeds = qty_held * price
            pnl = proceeds - qty_held * sleeve["entry_price"]
            sleeve["cash"] += proceeds
            sleeve.update(qty=0.0, entry_price=0.0, entry_ts=0)
            append_jsonl(TRADES_PATH, {"ts": now, "sym": sym,
                                       "kind": "signal-SELL", "price": price,
                                       "qty": qty_held, "pnl": pnl})
            print(f"[{sym}] signal SELL @ {price:.4f} pnl {pnl:+.2f}")

    save_state(state)
    total = sum(s["cash"] + s["qty"] * prices.get(sym, 0)
                for sym, s in state.items())
    append_jsonl(EQUITY_PATH, {"ts": now, "equity": total, "prices": prices})
    print(f"bb cycle complete: equity {total:.2f} / 10000.00")


if __name__ == "__main__":
    cycle()