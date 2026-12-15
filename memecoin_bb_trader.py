"""
Memecoin BB paper trader — A/B forward-test of the memecoin mean-reversion edge.

Companion to memecoin_paper_trader.py (vol_momentum). Same 13-memecoin book,
same $13,000 fake balance, same 15-min cadence — only the SIGNAL differs, so the
two traders are a clean A/B: which memecoin family wins live?

The bb_meanrev family was +49.0% median OOS (11/13 positive) on the memecoin
basket (research/memecoin_strategy_edge_20261215.md), vs vol_momentum +66.6%.

Signal (Bollinger mean-reversion, on the latest CLOSED daily bar):
- BUY  when close < lower band (20-day SMA - 2 std dev)  -> oversold dip.
- EXIT when close > mid band (20-day SMA)               -> reversion complete,
  or SL 2% / TP 8% on live price as a risk backstop.

Free/keyless Binance public REST per AGENTS.md §8. No real orders.
"""
import json
import os
import time
import urllib.request

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
STATE_PATH = os.path.join(DATA_DIR, "meme_bb_state.json")
TRADES_PATH = os.path.join(DATA_DIR, "meme_bb_trades.jsonl")
EQUITY_PATH = os.path.join(DATA_DIR, "meme_bb_equity.jsonl")

SLEEVES = {sym: 1000.0 for sym in [
    "DOGE", "SHIB", "PEPE", "WIF", "BONK", "FLOKI", "MEME",
    "NEIRO", "TURBO", "ACT", "PNUT", "TRUMP", "SANTOS",
    "BOME", "DOGS", "CATI", "SHELL",
]}
BB_P = 20
BB_K = 2.0
SL_PCT = 0.02
TP_PCT = 0.08
UA = {"User-Agent": "Mozilla/5.0 (memecoin-bb-paper-trading research)"}


def http_json(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read())


def fetch_bars(symbol, limit=30):
    url = (f"https://api.binance.com/api/v3/klines?symbol={symbol}USDT"
           f"&interval=1d&limit={limit}")
    raw = http_json(url)
    return [{"t": int(k[0]) // 1000, "c": float(k[4]),
             "closed": int(k[6]) < int(time.time() * 1000)} for k in raw]


def fetch_price(symbol):
    url = f"https://api.binance.com/api/v3/ticker/price?symbol={symbol}USDT"
    return float(http_json(url)["price"])


def fmt(px):
    return f"{px:.4f}" if px >= 1 else f"{px:.6g}"


def load_state():
    default = {sym: {"cash": cash, "qty": 0.0, "entry_price": 0.0,
                     "entry_ts": 0} for sym, cash in SLEEVES.items()}
    if os.path.exists(STATE_PATH):
        with open(STATE_PATH) as f:
            loaded = json.load(f)
        for sym, v in default.items():  # add any newly-added sleeves
            if sym not in loaded:
                loaded[sym] = v
        return loaded
    return default


def save_state(state):
    tmp = STATE_PATH + ".tmp"
    with open(tmp, "w") as f:
        json.dump(state, f, indent=1)
    os.replace(tmp, STATE_PATH)


def append_jsonl(path, rec):
    with open(path, "a") as f:
        f.write(json.dumps(rec) + "\n")


def evaluate_signal(bars):
    """Bollinger mean-reversion signal on the latest CLOSED bar."""
    closed = [b for b in bars if b["closed"]]
    if len(closed) < BB_P:
        return None
    closes = [b["c"] for b in closed]
    window = closes[-BB_P:]
    mid = sum(window) / BB_P
    var = sum((c - mid) ** 2 for c in window) / BB_P
    sd = var ** 0.5
    last = closes[-1]
    if sd <= 0:
        return None
    if last < mid - BB_K * sd:
        return "BUY"
    if last > mid:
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

        if sleeve["qty"] > 0:
            ep = sleeve["entry_price"]
            if price <= ep * (1 - SL_PCT):
                proceeds = sleeve["qty"] * price
                sleeve["cash"] += proceeds
                pnl = proceeds - sleeve["qty"] * ep
                append_jsonl(TRADES_PATH, {
                    "ts": now, "sym": sym, "kind": "SL", "price": price,
                    "qty": sleeve["qty"], "pnl": pnl})
                sleeve.update(qty=0.0, entry_price=0.0, entry_ts=0)
                print(f"[{sym}] SL exit @ {fmt(price)} pnl {pnl:+.2f}")
            elif price >= ep * (1 + TP_PCT):
                proceeds = sleeve["qty"] * price
                sleeve["cash"] += proceeds
                pnl = proceeds - sleeve["qty"] * ep
                append_jsonl(TRADES_PATH, {
                    "ts": now, "sym": sym, "kind": "TP", "price": price,
                    "qty": sleeve["qty"], "pnl": pnl})
                sleeve.update(qty=0.0, entry_price=0.0, entry_ts=0)
                print(f"[{sym}] TP exit @ {fmt(price)} pnl {pnl:+.2f}")

        if sig == "BUY" and sleeve["qty"] == 0 and sleeve["cash"] > 1:
            qty = sleeve["cash"] / price
            sleeve["cash"] = 0.0
            sleeve.update(qty=qty, entry_price=price, entry_ts=now)
            append_jsonl(TRADES_PATH, {
                "ts": now, "sym": sym, "kind": "BUY", "price": price,
                "qty": qty, "pnl": None})
            print(f"[{sym}] BUY @ {fmt(price)} qty {qty:.4f}")
        elif sig == "SELL" and sleeve["qty"] > 0:
            qty_held = sleeve["qty"]
            proceeds = qty_held * price
            pnl = proceeds - qty_held * sleeve["entry_price"]
            sleeve["cash"] += proceeds
            sleeve.update(qty=0.0, entry_price=0.0, entry_ts=0)
            append_jsonl(TRADES_PATH, {
                "ts": now, "sym": sym, "kind": "signal-SELL", "price": price,
                "qty": qty_held, "pnl": pnl})
            print(f"[{sym}] signal SELL @ {fmt(price)} pnl {pnl:+.2f}")

    save_state(state)
    total = sum(s["cash"] + s["qty"] * prices.get(sym, 0)
                for sym, s in state.items())
    append_jsonl(EQUITY_PATH, {"ts": now, "equity": total, "prices": prices})
    print(f"cycle complete: equity {total:.2f} / {sum(SLEEVES.values()):.2f}")


if __name__ == "__main__":
    cycle()