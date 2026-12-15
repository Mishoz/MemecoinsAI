"""
Memecoin paper trader — forward-tests the verified MEMECOIN volume-momentum edge
on a fake $13,000 balance. No real orders, no exchange credentials.

Why this exists: the memecoin strategy-family sweep (research/
memecoin_strategy_edge_20261215.md, commit d5837e9) found that the CEX strategy
families are FAR stronger on memecoins than on majors — vol_momentum +66.6%
median OOS, 13/13 positive, and fold-robust (+11.2%/fold, 77% of 65 folds
positive, positive across ALL 5 time-slices). This trader forward-tests that
edge live on the memecoin basket.

Design (matches memecoin_strategy_family_test.py accounting):
- Universe: 13 CEX-listed memecoins with >=600d Binance history (validated).
- $1,000 sleeve per memecoin (13 x $1,000 = $13,000 fake balance).
- Signal per sleeve: volume-confirmed momentum — 10d momentum > 5% AND
  volume > 1.5x SMA10(volume), on the latest CLOSED daily bar.
- Exit: SL 2% / TP 8% (checked each poll on live price) or momentum < 0.
  (Both exit rules validated as equivalent on memecoins; SL/TP dominates.)
- One poll = one cycle; hermes_run_py.sh wrapper loops every 15 min.
- State: data/meme_paper_state.json; trades: data/meme_paper_trades.jsonl;
  equity marks: data/meme_paper_equity.jsonl.

Data source: Binance public REST (free, no key) per AGENTS.md §8.
"""
import json
import os
import time
import urllib.request

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
STATE_PATH = os.path.join(DATA_DIR, "meme_paper_state.json")
TRADES_PATH = os.path.join(DATA_DIR, "meme_paper_trades.jsonl")
EQUITY_PATH = os.path.join(DATA_DIR, "meme_paper_equity.jsonl")

# 17 CEX-listed memecoins with >=600d Binance history (validated 2026-12-15;
# expanded from 13 after confirming the edge holds 16/17 on the wider set).
SLEEVES = {sym: 1000.0 for sym in [
    "DOGE", "SHIB", "PEPE", "WIF", "BONK", "FLOKI", "MEME",
    "NEIRO", "TURBO", "ACT", "PNUT", "TRUMP", "SANTOS",
    "BOME", "DOGS", "CATI", "SHELL",
]}
MOM_P = 10
VOL_P = 10
MOM_THR = 0.05
VOL_MULT = 1.5
SL_PCT = 0.02
TP_PCT = 0.08
UA = {"User-Agent": "Mozilla/5.0 (memecoin-paper-trading research)"}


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


def fmt(px):
    """Format a price that may span 1e-06 .. 1e+03."""
    if px >= 1:
        return f"{px:.4f}"
    return f"{px:.6g}"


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

        # 2) signal actions (only on closed-bar signals)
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

    # equity mark
    total = sum(s["cash"] + s["qty"] * prices.get(sym, 0)
                for sym, s in state.items())
    append_jsonl(EQUITY_PATH, {"ts": now, "equity": total,
                               "prices": prices})
    print(f"cycle complete: equity {total:.2f} / {sum(SLEEVES.values()):.2f}")


if __name__ == "__main__":
    cycle()