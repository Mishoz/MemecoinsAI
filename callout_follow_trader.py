#!/usr/bin/env python3
"""Follow-the-call paper trader (fake balance only, no credentials).

Watches data/axiom_callouts.jsonl for NEW calls. Entry filter (v1):
  - MC at call >= CALL_ENTRY_MC_MIN (default $100K) -> the "confirmation
    call" segment (58-63% win rate, positive median in the overnight batch)
  - first call per mint only (dedupe)
Buys a fixed $100 position at the call MC, then tracks the token's FDV via
DexScreener every TRACK_CYCLE seconds (default 600) for up to MAX_AGE_H
(default 24). Exits: take-profit +TP%, stop-loss -SL%, or time exit.

State:  data/callout_follow_state.json  {balance, open:[...]}
Trades: data/callout_follow_trades.jsonl (closed)
Log:    data/callout_follow_log.jsonl   (every decision, incl. filtered)

No browser use -> no lock contention with the Axiom daemons.
"""
import json
import os
import time
import urllib.request
from datetime import datetime, timezone

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
CALLS = os.path.join(DATA_DIR, "axiom_callouts.jsonl")
STATE = os.path.join(DATA_DIR, "callout_follow_state.json")
TRADES = os.path.join(DATA_DIR, "callout_follow_trades.jsonl")
LOG = os.path.join(DATA_DIR, "callout_follow_log.jsonl")

START_BALANCE = 10_000.0
STAKE = 100.0
ENTRY_MC_MIN = float(os.environ.get("CALL_ENTRY_MC_MIN", "100000"))
TP = float(os.environ.get("CALL_TP", "0.5"))
SL = float(os.environ.get("CALL_SL", "0.5"))
MAX_AGE_H = float(os.environ.get("CALL_MAX_AGE_H", "24"))
TRACK_CYCLE = int(os.environ.get("CALL_TRACK_CYCLE", "600"))
CALL_SCAN_CYCLE = int(os.environ.get("CALL_SCAN_CYCLE", "60"))


def log(msg):
    print("[%s] %s" % (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), msg), flush=True)


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def load_state():
    if os.path.exists(STATE):
        try:
            with open(STATE) as fh:
                s = json.load(fh)
            s.setdefault("balance", START_BALANCE)
            s.setdefault("open", [])
            s.setdefault("seen_calls", 0)
            return s
        except Exception:
            pass
    return {"balance": START_BALANCE, "open": [], "seen_calls": 0}


def save_state(s):
    tmp = STATE + ".tmp"
    with open(tmp, "w") as fh:
        json.dump(s, fh)
    os.replace(tmp, STATE)


def fetch_fdv(mint):
    url = "https://api.dexscreener.com/tokens/v1/solana/" + mint
    req = urllib.request.Request(url, headers={"User-Agent": "MemecoinsAI/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            data = json.loads(r.read().decode())
        if isinstance(data, list) and data:
            return data[0].get("fdv") or data[0].get("marketCap")
    except Exception:
        pass
    return None


def new_calls_since(state):
    """Return call rows added after the byte offset recorded in state."""
    out = []
    if not os.path.exists(CALLS):
        return out, state.get("calls_pos", 0)
    with open(CALLS) as fh:
        fh.seek(state.get("calls_pos", 0))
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
    mints_traded = set()
    for t in state.get("open", []):
        mints_traded.add(t["mint"])
    # also treat already-closed trades as seen for dedupe
    if os.path.exists(TRADES):
        with open(TRADES) as fh:
            for line in fh:
                try:
                    mints_traded.add(json.loads(line)["mint"])
                except Exception:
                    pass
    log("follow-trader up: entry>=$%.0fK stake=$%.0f tp=+%.0f%% sl=-%.0f%% maxAge=%.0fh balance=$%.2f"
        % (ENTRY_MC_MIN / 1000, STAKE, TP * 100, SL * 100, MAX_AGE_H, state["balance"]))
    # First run ever: skip the backlog (entries assume buying AT the call MC;
    # old calls would misprice). Only trade calls that arrive from now on.
    if "calls_pos" not in state and os.path.exists(CALLS):
        state["calls_pos"] = os.path.getsize(CALLS)
        save_state(state)
        log("first run: backlog skipped, pos=%d" % state["calls_pos"])
    while True:
        try:
            # 1) new calls -> entries
            calls, pos = new_calls_since(state)
            state["calls_pos"] = pos
            for c in calls:
                mint = c.get("mint")
                mc = c.get("mc_usd")
                reason = None
                if mint in mints_traded:
                    reason = "dup"
                elif not mc or mc < ENTRY_MC_MIN:
                    reason = "mc_below_min" if mc else "no_mc"
                elif state["balance"] < STAKE:
                    reason = "broke"
                if reason:
                    with open(LOG, "a") as fh:
                        fh.write(json.dumps({"ts": now_iso(), "mint": mint, "ticker": c.get("ticker"),
                                             "mc_usd": mc, "decision": "skip", "reason": reason}) + "\n")
                    continue
                # enter
                mints_traded.add(mint)
                state["balance"] -= STAKE
                state["open"].append({
                    "mint": mint, "ticker": c.get("ticker"), "caller": c.get("caller"),
                    "entry_mc": mc, "stake": STAKE, "ts": c.get("ts"),
                    "entered_ts": now_iso(), "peak_mc": mc, "trough_mc": mc,
                })
                with open(LOG, "a") as fh:
                    fh.write(json.dumps({"ts": now_iso(), "mint": mint, "ticker": c.get("ticker"),
                                         "mc_usd": mc, "decision": "buy", "reason": None}) + "\n")
                log("BUY %s (%s) at MC $%.0f from @%s" % (c.get("ticker"), mint[:8], mc, c.get("caller")))
            save_state(state)

            # 2) track open positions
            still_open = []
            for p in state["open"]:
                fdv = fetch_fdv(p["mint"])
                if fdv is None:
                    still_open.append(p)
                    continue
                age_h = (time.time() - datetime.fromisoformat(p["entered_ts"]).timestamp()) / 3600.0
                p["peak_mc"] = max(p.get("peak_mc") or 0, fdv)
                p["trough_mc"] = min(p.get("trough_mc") or fdv, fdv)
                ratio = fdv / p["entry_mc"]
                exit_reason = None
                if ratio >= 1 + TP:
                    exit_reason = "tp"
                elif ratio <= 1 - SL:
                    exit_reason = "sl"
                elif age_h >= MAX_AGE_H:
                    exit_reason = "time"
                if exit_reason:
                    proceeds = STAKE * ratio
                    state["balance"] += proceeds
                    trade = dict(p)
                    trade.update({"exit_mc": fdv, "proceeds": round(proceeds, 2),
                                  "outcome": round(ratio - 1, 4), "exit_reason": exit_reason,
                                  "age_h": round(age_h, 2), "exited_ts": now_iso()})
                    with open(TRADES, "a") as fh:
                        fh.write(json.dumps(trade) + "\n")
                    log("EXIT %s (%s) %s at $%.0f -> %+.1f%% ($%.2f)" %
                        (p.get("ticker"), p["mint"][:8], exit_reason, fdv, 100 * (ratio - 1), proceeds))
                else:
                    still_open.append(p)
            state["open"] = still_open
            save_state(state)
        except Exception as e:
            log("cycle error: %r" % (e,))
        time.sleep(TRACK_CYCLE if state.get("open") else CALL_SCAN_CYCLE)


if __name__ == "__main__":
    main()