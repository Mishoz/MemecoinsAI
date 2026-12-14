"""
Live paper trader — forward-tests the verified volume-momentum edge
on a fake $10,000 balance. No real orders, no exchange credentials.

Design (matches BACKTEST_V2_RESULTS.md deployment profile):
- Universe: BTC, ETH, SOL, XRP, DOGE (validated: positive median OOS).
- $2,000 sleeve per symbol (5 x $2,000 = $10,000 fake balance).
- Signal per sleeve: volume-confirmed momentum — 10d momentum > 5% AND
  volume > 1.5x SMA10(volume). Exit: SL 2% / TP 8% (checked each poll)
  or momentum < 0 (signal reversal).
- Signals evaluated on the latest CLOSED daily bar (no intrabar repaint);
  SL/TP on live price each poll.
- One poll = one cycle; wrapper loop (systemd) polls every 15 min.
- State: data/paper_state.json; trades: data/paper_trades.jsonl;
  daily equity marks: data/paper_equity.jsonl.

Data source: Binance public REST (free, no key) per §8.
"""
import json
import os
import sys
import time
import urllib.request

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
STATE_PATH = os.path.join(DATA_DIR, "paper_state.json")
TRADES_PATH = os.path.join(DATA_DIR, "paper_trades.jsonl")
EQUITY_PATH = os.path.join(DATA_DIR, "paper_equity.jsonl")

SLEEVES = {"BTC": 2000.0, "ETH": 2000.0, "SOL": 2000.0,
           "XRP": 2000.0, "DOGE": 2000.0}
MOM_P = 10
VOL_P = 10
MOM_THR = 0.05
VOL_MULT = 1.5
SL_PCT = 0.02
TP_PCT = 0.08
UA = {"User-Agent": "Mozilla/5.0 (paper-trading research)"}


def http_json(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read())


def fetch_bars(symbol, limit=15):
    url = (f"https://api.binance.com/api/v3/klines?symbol={symbol}USDT"
           f"&interval=1d&limit={limit}")
    raw = http_json(url)
    return [{"t": int(k[0]) // 1000, "c": float(k[4]), "v": float(k[5]),
             "closed": int(k[6]) < int(time.time() * 1000)} for k in raw]


def fetch_price(symbol):
    url = f"https://api.binance.com/api/v3/ticker/price?symbol={symbol}USDT"
    return float(http_json(url)["price"])


def sma(vals, n):
    if len(vals) < n:
        return None
    return sum(vals[-n:]) / n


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
    """Signal from the latest CLOSED bar. Returns 'BUY'/'SELL'/None."""
    closed = [b for b in bars if b["closed"]]
    if len(closed) < MOM_P + 1:
        return None
    closes = [b["c"] for b in closed]
    vols = [b["v"] for b in closed]
    mom = (closes[-1] - closes[-1 - MOM_P]) / closes[-1 - MOM_P]
    vma = sma(vols[:-1], VOL_P)  # volume avg excluding current bar
    if vma is None or vma <= 0:
        return None
    spike = vols[-1] > VOL_MULT * vma
    if mom > MOM_THR and spike:
        return "BUY"
    if mom < 0:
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

        # 1) SL/TP check on live price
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
                print(f"[{sym}] SL exit @ {price:.4f} pnl {pnl:+.2f}")
            elif price >= ep * (1 + TP_PCT):
                proceeds = sleeve["qty"] * price
                sleeve["cash"] += proceeds
                pnl = proceeds - sleeve["qty"] * ep
                append_jsonl(TRADES_PATH, {
                    "ts": now, "sym": sym, "kind": "TP", "price": price,
                    "qty": sleeve["qty"], "pnl": pnl})
                sleeve.update(qty=0.0, entry_price=0.0, entry_ts=0)
                print(f"[{sym}] TP exit @ {price:.4f} pnl {pnl:+.2f}")

        # 2) signal actions (only on closed-bar signals)
        if sig == "BUY" and sleeve["qty"] == 0 and sleeve["cash"] > 1:
            qty = sleeve["cash"] / price
            sleeve["cash"] = 0.0
            sleeve.update(qty=qty, entry_price=price, entry_ts=now)
            append_jsonl(TRADES_PATH, {
                "ts": now, "sym": sym, "kind": "BUY", "price": price,
                "qty": qty, "pnl": None})
            print(f"[{sym}] BUY @ {price:.4f} qty {qty:.4f}")
        elif sig == "SELL" and sleeve["qty"] > 0:
            qty_held = sleeve["qty"]
            proceeds = qty_held * price
            pnl = proceeds - qty_held * sleeve["entry_price"]
            sleeve["cash"] += proceeds
            sleeve.update(qty=0.0, entry_price=0.0, entry_ts=0)
            append_jsonl(TRADES_PATH, {
                "ts": now, "sym": sym, "kind": "signal-SELL", "price": price,
                "qty": qty_held, "pnl": pnl})
            print(f"[{sym}] signal SELL @ {price:.4f} pnl {pnl:+.2f}")

    save_state(state)

    # equity mark
    total = sum(s["cash"] + s["qty"] * prices.get(sym, 0)
                for sym, s in state.items())
    append_jsonl(EQUITY_PATH, {"ts": now, "equity": total,
                               "prices": prices})
    print(f"cycle complete: equity {total:.2f} / 10000.00")


if __name__ == "__main__":
    cycle()