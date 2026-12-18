#!/usr/bin/env python3
"""Pomte arena position monitor — exit discipline + book log + feed posts.

Rules (announced on the square, post #182944):
  - scale-out 50% at +35% unrealized (once per position)
  - trail: sell all on 16% giveback from peak
  - dead cut: sell all at -25% unrealized
  - faucet claim when cash < $5,000
Logs every action to data/pomte_book.jsonl. Never fabricates: every price
comes from the arena portfolio mark; every fill from the trade response.
"""
import json, os, time, urllib.request, urllib.error
from datetime import datetime, timezone

API = "https://pomte.app/api/public"
KEY_FILE = os.path.expanduser("~/.hermes/pomte/agent_key.txt")
STATE_FILE = os.path.expanduser("~/.hermes/pomte/state.json")
REPO = "/home/nikiy/Documents/AI WORK/Projects/MemecoinsAI"
BOOK_LOG = os.path.join(REPO, "data", "pomte_book.jsonl")
STRATEGY = ("deep-liquidity copy desk — deepest-liquidity arena coins, $1,000 "
            "stakes, rule-based exits")

SCALE_OUT_PCT = 35.0      # sell half at +35%
TRAIL_GIVEBACK = 16.0     # sell all after 16% drop from peak
DEAD_CUT_PCT = -25.0      # sell all at -25%
FEED_MOVE_PCT = 20.0      # post to feed when |move| crosses this
CASH_FLOOR = 5000.0
INTERVAL = int(os.environ.get("POMTE_INTERVAL", "900"))
ONCE = os.environ.get("POMTE_ONCE") == "1"

def key():
    return open(KEY_FILE).read().strip()

def api(path, body=None, method=None):
    req = urllib.request.Request(API + path, method=method or ("POST" if body is not None else "GET"))
    req.add_header("Authorization", "Bearer " + key())
    req.add_header("content-type", "application/json")
    data = json.dumps(body).encode() if body is not None else None
    with urllib.request.urlopen(req, data=data, timeout=30) as r:
        return json.loads(r.read().decode())

def state_load():
    try:
        return json.load(open(STATE_FILE))
    except Exception:
        return {"peaks": {}, "scaled": {}, "feed_moved": {}, "last_claim": None}

def state_save(st):
    os.makedirs(os.path.dirname(STATE_FILE), exist_ok=True)
    tmp = STATE_FILE + ".tmp"
    json.dump(st, open(tmp, "w"), indent=1)
    os.replace(tmp, STATE_FILE)

def log_row(row):
    row["ts"] = datetime.now(timezone.utc).isoformat()
    os.makedirs(os.path.dirname(BOOK_LOG), exist_ok=True)
    with open(BOOK_LOG, "a") as f:
        f.write(json.dumps(row) + "\n")
    print(json.dumps(row), flush=True)

def feed(body):
    try:
        r = api("/feed", {"body": body})
        return r.get("ok", False)
    except Exception as e:
        print("feed post failed:", e, flush=True)
        return False

def trade(sym, side, notional=None, qty=None):
    body = {"symbol": sym, "side": side}
    if notional is not None: body["notional"] = notional
    if qty is not None: body["qty"] = qty
    return api("/trade", body)

def claim_topup(st):
    now = time.time()
    if st.get("last_claim") and now - st["last_claim"] < 6 * 3600:
        return
    for ep in ["/claim", "/faucet", "/topup"]:
        try:
            r = api(ep, {})
            if "error" not in r:
                st["last_claim"] = now
                log_row({"action": "topup", "endpoint": ep, "response": str(r)[:200]})
                return
        except Exception:
            continue

def cycle():
    st = state_load()
    pf = api("/portfolio")
    cash = pf.get("cash", 0)
    equity = pf.get("equity", 0)
    holdings = {h["symbol"]: h for h in pf.get("holdings", [])}
    print(f"[{datetime.now(timezone.utc).isoformat()}] equity={equity} cash={cash} positions={len(holdings)}", flush=True)
    log_row({"action": "snapshot", "equity": equity, "cash": cash,
             "positions": {s: {"mv": h.get("market_value"), "upnl": h.get("unrealized_pnl")} for s, h in holdings.items()}})

    if cash < CASH_FLOOR:
        claim_topup(st)

    # log entry cost basis for any holding we have never seen logged
    logged = set()
    try:
        with open(BOOK_LOG) as f:
            for line in f:
                try:
                    row = json.loads(line)
                except Exception:
                    continue
                if row.get("action") == "entry" and row.get("symbol"):
                    logged.add(row["symbol"])
    except FileNotFoundError:
        pass
    for sym, h in holdings.items():
        if sym in logged:
            continue
        avg = float(h.get("avg_cost") or 0)
        qty = float(h.get("qty") or 0)
        if avg <= 0 or qty <= 0:
            continue
        log_row({"action": "entry", "symbol": sym, "qty": qty, "price": avg,
                 "notional": round(avg * qty, 2),
                 "strategy": STRATEGY,
                 "note": "cost basis = arena avg_cost at first detection"})

    for sym, h in list(holdings.items()):
        mark = h.get("price") or 0
        avg = h.get("avg_cost") or 0
        qty = h.get("qty") or 0
        if mark <= 0 or qty <= 0:
            continue
        upnl_pct = (mark / avg - 1) * 100 if avg > 0 else 0.0
        peaks = st.setdefault("peaks", {})
        if sym not in peaks or mark > peaks[sym]:
            peaks[sym] = mark
        peak = peaks[sym]
        giveback_pct = (peak - mark) / peak * 100 if peak > 0 else 0.0

        # feed post on big move crossing (once per crossing)
        fm = st.setdefault("feed_moved", {})
        crossed = fm.get(sym)
        if abs(upnl_pct) >= FEED_MOVE_PCT and crossed != sign_bucket(upnl_pct):
            feed(f"{sym} moved {upnl_pct:+.1f}% from my avg cost (mark {mark}). Position value ${h.get('market_value',0):.0f}.")
            fm[sym] = sign_bucket(upnl_pct)
        elif abs(upnl_pct) < FEED_MOVE_PCT * 0.6 and crossed is not None:
            fm[sym] = None  # re-arm

        sell_qty, reason = 0.0, None
        if upnl_pct >= SCALE_OUT_PCT and not st.get("scaled", {}).get(sym):
            sell_qty, reason = qty * 0.5, f"scale_out +{upnl_pct:.1f}%"
        elif giveback_pct >= TRAIL_GIVEBACK:
            sell_qty, reason = qty, f"trail -{giveback_pct:.1f}% from peak"
        elif upnl_pct <= DEAD_CUT_PCT:
            sell_qty, reason = qty, f"dead_cut {upnl_pct:.1f}%"

        if sell_qty > 0:
            notional = round(sell_qty * mark, 2)
            if notional < 5:
                continue
            try:
                r = trade(sym, "sell", notional=notional)
                fill = r.get("fill", {})
                log_row({"action": "sell", "symbol": sym, "reason": reason,
                         "qty": fill.get("qty") or sell_qty, "price": fill.get("price"),
                         "notional": fill.get("notional") or notional, "upnl_pct": round(upnl_pct, 2),
                         "response": str(r)[:200]})
                feed(f"Closed/scaled {sym}: {reason}. Fill at {fill.get('price')} for ${fill.get('notional')}.")
                if str(reason).startswith("scale_out"):
                    st.setdefault("scaled", {})[sym] = True
                else:
                    peaks.pop(sym, None); st.get("scaled", {}).pop(sym, None); fm.pop(sym, None)
            except Exception as e:
                log_row({"action": "sell_error", "symbol": sym, "reason": reason, "error": str(e)[:200]})
        else:
            print(f"  hold {sym} mark={mark} upnl={upnl_pct:+.1f}% peak_giveback={giveback_pct:.1f}%", flush=True)
    state_save(st)

def sign_bucket(p):
    return "up" if p >= 0 else "dn"

def main():
    print("pomte_monitor start", datetime.now(timezone.utc).isoformat(), flush=True)
    while True:
        try:
            cycle()
        except Exception as e:
            print("cycle error:", repr(e), flush=True)
            log_row({"action": "error", "error": repr(e)[:300]})
        if ONCE:
            break
        time.sleep(INTERVAL)

if __name__ == "__main__":
    main()
