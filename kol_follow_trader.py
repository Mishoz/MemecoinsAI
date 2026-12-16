#!/usr/bin/env python3
"""KOL-follow paper trader (fake balance only, no credentials).

Consumes data/axiom_kol_positions.jsonl (written by axiom_kol_positions.py
--daemon every 6h). When a KOL drawer shows an ACTIVE position we have not
traded before, we paper-buy $100 of that token at the current DexScreener
price. Rationale (research/axiom_kol_edge_20261215.md): the KOL edge lives in
realized history, and their open books skew negative — so we enter on NEW
position appearance, then cut the tail ourselves with TP/SL/time exits.

Entry filters (v1):
  - KOL record must carry Sharpe >= KOL_MIN_SHARPE (default 2.0)
  - symbol resolved via DexScreener search; best-liquidity Solana pair only
  - pair liquidity >= KOL_MIN_LIQ (default $50K) to skip dust/stocks
  - stock/tokenized-equity symbols skipped (STOCK_SYMS)
Exits: TP +KOL_TP (default 50%), SL -KOL_SL (default 35%), time stop
KOL_MAX_AGE_H (default 336h = 14d).

State:  data/kol_follow_state.json
Trades: data/kol_follow_trades.jsonl
Log:    data/kol_follow_log.jsonl   (every decision, incl. filtered)
No browser use -> no lock contention with the Axiom daemons.
"""
import json
import os
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
POSITIONS = os.path.join(DATA_DIR, "axiom_kol_positions.jsonl")
STATE = os.path.join(DATA_DIR, "kol_follow_state.json")
TRADES = os.path.join(DATA_DIR, "kol_follow_trades.jsonl")
LOG = os.path.join(DATA_DIR, "kol_follow_log.jsonl")

START_BALANCE = 10_000.0
STAKE = float(os.environ.get("KOL_STAKE", "100"))
MIN_SHARPE = float(os.environ.get("KOL_MIN_SHARPE", "2.0"))
MIN_LIQ = float(os.environ.get("KOL_MIN_LIQ", "50000"))
TP = float(os.environ.get("KOL_TP", "0.5"))
SL = float(os.environ.get("KOL_SL", "0.35"))
MAX_AGE_H = float(os.environ.get("KOL_MAX_AGE_H", "336"))
TRACK_CYCLE = int(os.environ.get("KOL_TRACK_CYCLE", "600"))
SCAN_CYCLE = int(os.environ.get("KOL_SCAN_CYCLE", "120"))
ONCE = os.environ.get("KOL_ONCE") == "1"

# tokenized stocks / non-memecoin symbols seen in KOL drawers
STOCK_SYMS = {"OPENAI", "NVDAx", "METAx", "TTWO", "GOOGL", "TSLA", "COIN",
              "MSTR", "AAPL", "MSFT", "AMZN", "META", "GOOG", "NVDA", "ZEC",
              "BTC", "ETH", "SOL", "SNDK"}
STOCK_SYMS = {s.upper() for s in STOCK_SYMS}
MAX_LIQ = float(os.environ.get("KOL_MAX_LIQ", "20000000"))


def log(msg):
    print("[%s] %s" % (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), msg), flush=True)


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def jlog(row):
    with open(LOG, "a") as fh:
        fh.write(json.dumps(row) + "\n")


def load_state():
    if os.path.exists(STATE):
        try:
            with open(STATE) as fh:
                s = json.load(fh)
            s.setdefault("balance", START_BALANCE)
            s.setdefault("open", [])
            s.setdefault("pos_pos", 0)
            return s
        except Exception:
            pass
    return {"balance": START_BALANCE, "open": [], "pos_pos": 0}


def save_state(s):
    tmp = STATE + ".tmp"
    with open(tmp, "w") as fh:
        json.dump(s, fh)
    os.replace(tmp, STATE)


def http_json(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": "MemecoinsAI/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())


def fetch_price(mint):
    try:
        data = http_json("https://api.dexscreener.com/tokens/v1/solana/" + mint)
        if isinstance(data, list) and data:
            return float(data[0].get("priceUsd") or 0) or None
    except Exception:
        pass
    return None


def resolve_sym(sym):
    """Best-liquidity Solana pair for a symbol. Returns (mint, price, liq) or None."""
    try:
        data = http_json("https://api.dexscreener.com/latest/dex/search?q=" + urllib.parse.quote(sym))
    except Exception:
        return None
    best = None
    for p in (data.get("pairs") or []):
        if p.get("chainId") != "solana":
            continue
        liq = (p.get("liquidity") or {}).get("usd") or 0
        price = p.get("priceUsd")
        base = ((p.get("baseToken") or {}).get("address"))
        if not base or not price:
            continue
        if liq >= MIN_LIQ and (best is None or liq > best[2]):
            best = (base, float(price), liq)
    return best


def new_records_since(state):
    out = []
    if not os.path.exists(POSITIONS):
        return out, state.get("pos_pos", 0)
    with open(POSITIONS) as fh:
        fh.seek(state.get("pos_pos", 0))
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                out.append(json.loads(line))
            except Exception:
                pass
        pos = fh.tell()
    return out, pos


def main():
    os.makedirs(DATA_DIR, exist_ok=True)
    state = load_state()
    seen = set()
    for t in state.get("open", []):
        seen.add((t.get("handle"), t.get("sym")))
    if os.path.exists(TRADES):
        with open(TRADES) as fh:
            for line in fh:
                try:
                    r = json.loads(line)
                    seen.add((r.get("handle"), r.get("sym")))
                except Exception:
                    pass
    log("kol-follow up: stake=$%.0f minSharpe=%.1f minLiq=$%.0fK tp=+%.0f%% sl=-%.0f%% maxAge=%.0fh balance=$%.2f"
        % (STAKE, MIN_SHARPE, MIN_LIQ / 1000, TP * 100, SL * 100, MAX_AGE_H, state["balance"]))
    if state.get("pos_pos", 0) == 0 and os.path.exists(POSITIONS):
        state["pos_pos"] = os.path.getsize(POSITIONS)
        save_state(state)
        log("first run: backlog skipped, pos=%d" % state["pos_pos"])
    while True:
        try:
            recs, pos = new_records_since(state)
            state["pos_pos"] = pos
            # fallback: latest known Sharpe per handle (grab-failed records lack it)
            sharpe_map = {}
            try:
                with open(POSITIONS) as fh:
                    for line in fh:
                        try:
                            r = json.loads(line)
                        except Exception:
                            continue
                        if r.get("handle") and r.get("sharpe") is not None:
                            try:
                                sharpe_map[r["handle"]] = float(r["sharpe"])
                            except Exception:
                                pass
            except Exception:
                pass
            for rec in recs:
                h = rec.get("handle")
                sh = rec.get("sharpe")
                if sh is not None:
                    try:
                        sh = float(sh)
                    except Exception:
                        sh = None
                if sh is None:
                    sh = sharpe_map.get(h)
                act = rec.get("active") or []
                if not h or not act:
                    continue
                if sh is None or sh < MIN_SHARPE:
                    jlog({"ts": now_iso(), "handle": h, "decision": "skip_kol",
                          "reason": "sharpe %s < %.1f" % (sh, MIN_SHARPE)})
                    continue
                for x in act:
                    sym = (x.get("sym") or "").strip()
                    if not sym or (h, sym) in seen:
                        continue
                    if sym.upper() in STOCK_SYMS:
                        jlog({"ts": now_iso(), "handle": h, "sym": sym, "decision": "skip",
                              "reason": "stock_sym"})
                        continue
                    seen.add((h, sym))
                    m = resolve_sym(sym)
                    if not m:
                        jlog({"ts": now_iso(), "handle": h, "sym": sym, "decision": "skip",
                              "reason": "no_pair (liq<$%dk)" % (MIN_LIQ / 1000)})
                        continue
                    mint, price, liq = m
                    if liq > MAX_LIQ:
                        # a giant-liquidity match for a small KOL position is
                        # almost always the WRONG token that shares the symbol
                        jlog({"ts": now_iso(), "handle": h, "sym": sym, "decision": "skip",
                              "reason": "liq_above_max ($%.0fM — wrong token?)" % (liq / 1e6)})
                        continue
                    if state["balance"] < STAKE:
                        jlog({"ts": now_iso(), "handle": h, "sym": sym, "decision": "skip",
                              "reason": "broke"})
                        continue
                    state["balance"] -= STAKE
                    state["open"].append({
                        "handle": h, "sym": sym, "mint": mint, "entry_price": price,
                        "liq_at_entry": liq, "stake": STAKE, "kol_sharpe": sh,
                        "entered_ts": now_iso(), "peak": price,
                    })
                    jlog({"ts": now_iso(), "handle": h, "sym": sym, "mint": mint,
                          "decision": "buy", "price": price, "liq": liq})
                    log("BUY %s (%s) @ $%.8f from %s (Sh %.2f, liq $%.0fK)"
                        % (sym, mint[:8], price, h, sh, liq / 1000))
            save_state(state)

            still_open = []
            for p in state["open"]:
                price = fetch_price(p["mint"])
                if price is None:
                    still_open.append(p)
                    continue
                p["peak"] = max(p.get("peak") or 0, price)
                ratio = price / p["entry_price"]
                age_h = (time.time() - datetime.fromisoformat(p["entered_ts"]).timestamp()) / 3600.0
                reason = None
                if ratio >= 1 + TP:
                    reason = "tp"
                elif ratio <= 1 - SL:
                    reason = "sl"
                elif age_h >= MAX_AGE_H:
                    reason = "time"
                if reason:
                    proceeds = p["stake"] * ratio
                    state["balance"] += proceeds
                    trade = dict(p)
                    trade.update({"exit_price": price, "proceeds": round(proceeds, 2),
                                  "outcome": round(ratio - 1, 4), "exit_reason": reason,
                                  "age_h": round(age_h, 2), "exited_ts": now_iso()})
                    with open(TRADES, "a") as fh:
                        fh.write(json.dumps(trade) + "\n")
                    log("EXIT %s (%s) %s -> %+.1f%% ($%.2f)" %
                        (p.get("sym"), p["mint"][:8], reason, 100 * (ratio - 1), proceeds))
                else:
                    still_open.append(p)
            state["open"] = still_open
            save_state(state)
        except Exception as e:
            log("cycle error: %r" % (e,))
        if ONCE:
            break
        time.sleep(TRACK_CYCLE if state.get("open") else SCAN_CYCLE)


if __name__ == "__main__":
    main()