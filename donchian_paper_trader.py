#!/usr/bin/env python3
"""donchian_paper_trader.py — A/B forward-test of the Donchian breakout edge.

cex_strategy_family_test.py found the Donchian entry is the best CEX family
(median OOS +14%, best cell 30d-high entry +25%, robust plateau across 20-50d
lookbacks, positive in all 3 walk-forward folds). This forward-tests it live
against the running volume-momentum trader on the SAME fake $10,000 and the
same 5 symbols, so the two strategies can be compared head-to-head.

Entry (on latest CLOSED daily bar): close > max(high) of the prior 30 days.
Exit: SL 2% / TP 8% on live price each poll, OR close < min(low) of prior 10d.
Fake balance only, Binance public REST, no credentials, read-only market data.
State: data/donchian_state.json; trades: data/donchian_trades.jsonl;
equity marks: data/donchian_equity.jsonl.
"""
import json
import os
import time
import urllib.request

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
STATE_PATH = os.path.join(DATA_DIR, "donchian_state.json")
TRADES_PATH = os.path.join(DATA_DIR, "donchian_trades.jsonl")
EQUITY_PATH = os.path.join(DATA_DIR, "donchian_equity.jsonl")

SLEEVES = {"BTC": 2000.0, "ETH": 2000.0, "SOL": 2000.0,
           "XRP": 2000.0, "DOGE": 2000.0}
ENTRY_LB = 30          # donchian entry lookback (days) — robust plateau 20-50
EXIT_LB = 10           # donchian exit lookback (days)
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


def evaluate_signal(bars):
    """Donchian signal from the latest CLOSED bar. 'BUY'/'SELL'/None."""
    closed = [b for b in bars if b["closed"]]
    if len(closed) < ENTRY_LB + 1:
        return None
    # entry: close breaks above the prior ENTRY_LB-day high
    prior_high = max(b["h"] for b in closed[-ENTRY_LB - 1:-1])
    if closed[-1]["c"] > prior_high:
        return "BUY"
    # exit: close breaks below the prior EXIT_LB-day low
    if len(closed) >= EXIT_LB + 1:
        prior_low = min(b["l"] for b in closed[-EXIT_LB - 1:-1])
        if closed[-1]["c"] < prior_low:
            return "SELL"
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

        # 1) SL/TP on live price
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

        # 2) closed-bar signal actions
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
    print(f"donchian cycle complete: equity {total:.2f} / 10000.00")


if __name__ == "__main__":
    cycle()