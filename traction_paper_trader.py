#!/usr/bin/env python3
"""Traction-confirmation paper trader (fake balance only, no credentials).

Strategy (validated in research/pulse_traction_20261216.md + traction_exit_sim.py):
  entry  = NEW row in data/pulse_confirmed.jsonl (written live by
           pulse_tracker.py: pump.fun pair whose MC >= 2x first-observed within
           180s of first sighting). Buy a $100 position AT the confirmation MC.
           Backtest under the house slippage model, n=3,388: gradual-8 mean
           +150.1%/stake, 38.1% win — beats the filtered lottery (+128.7%).
  exit   = GRADUAL-8, time-based live proxy: sell 1/8 of the stake every
           GTR_STEP_S (900s) at the then-observed FDV (8 tranches = 2h), plus
           a rug stop (full exit if FDV < GTR_RUG_RATIO x conf_mc) and a 24h
           max-age liquidation. FDV via keyless DexScreener.

State:  data/traction_state.json    {balance, open:[...], conf_pos}
Trades: data/traction_trades.jsonl  (closed, one row per position)
Log:    data/traction_log.jsonl     (every decision, incl. filtered)

No browser use -> no lock contention with the Axiom daemons.
"""
import json
import os
import time
import urllib.request
from datetime import datetime, timezone

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
CONFIRMED = os.path.join(DATA_DIR, "pulse_confirmed.jsonl")
STATE = os.path.join(DATA_DIR, "traction_state.json")
TRADES = os.path.join(DATA_DIR, "traction_trades.jsonl")
LOG = os.path.join(DATA_DIR, "traction_log.jsonl")

START_BALANCE = 10_000.0
STAKE = 100.0
N_TRANCHES = int(os.environ.get("GTR_TRANCHES", "8"))
GTR_STEP_S = int(os.environ.get("GTR_STEP_S", "900"))          # sell 1/N every 15 min
GTR_RUG_RATIO = float(os.environ.get("GTR_RUG_RATIO", "0.40")) # full exit below 0.40x
GTR_MAX_AGE_H = float(os.environ.get("GTR_MAX_AGE_H", "24"))
TRACK_CYCLE = int(os.environ.get("GTR_TRACK_CYCLE", "300"))
CONF_SCAN_CYCLE = int(os.environ.get("GTR_SCAN_CYCLE", "60"))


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
            return s
        except Exception:
            pass
    return {"balance": START_BALANCE, "open": [], "conf_pos": 0}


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


def new_confirms_since(state):
    out = []
    if not os.path.exists(CONFIRMED):
        return out, state.get("conf_pos", 0)
    with open(CONFIRMED) as fh:
        fh.seek(state.get("conf_pos", 0))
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


def jlog(row):
    with open(LOG, "a") as fh:
        fh.write(json.dumps(row) + "\n")


def close_position(state, p, exit_fdv, reason):
    remaining = p["stake"] - p["sold_usd"]
    ratio = exit_fdv / p["entry_mc"] if (exit_fdv and p["entry_mc"]) else 0
    proceeds = remaining * ratio
    state["balance"] += max(proceeds, 0.0)
    trade = dict(p)
    trade.pop("next_step_ts", None)
    trade.update({"exit_fdv": exit_fdv, "exit_reason": reason,
                  "final_proceeds": round(p["sold_usd"] + max(proceeds, 0.0), 2),
                  "outcome": round((p["sold_usd"] + max(proceeds, 0.0)) / p["stake"] - 1, 4),
                  "age_h": round((time.time() - p["entered_epoch"]) / 3600.0, 2),
                  "exited_ts": now_iso()})
    with open(TRADES, "a") as fh:
        fh.write(json.dumps(trade) + "\n")
    log("EXIT %s (%s) %s fdv=$%.0f -> %+.1f%%" %
        (p.get("symbol"), p["mint"][:8], reason, exit_fdv or 0, 100 * trade["outcome"]))


def main():
    os.makedirs(DATA_DIR, exist_ok=True)
    state = load_state()
    traded_mints = set(p["mint"] for p in state["open"])
    if os.path.exists(TRADES):
        with open(TRADES) as fh:
            for line in fh:
                try:
                    traded_mints.add(json.loads(line)["mint"])
                except Exception:
                    pass
    log("traction-trader up: stake=$%.0f gradual-%d every %ds rug<%.2fx maxAge=%.0fh balance=$%.2f"
        % (STAKE, N_TRANCHES, GTR_STEP_S, GTR_RUG_RATIO, GTR_MAX_AGE_H, state["balance"]))
    if not state.get("conf_pos") and os.path.exists(CONFIRMED):
        state["conf_pos"] = os.path.getsize(CONFIRMED)
        save_state(state)
        log("first run: backlog skipped, pos=%d" % state["conf_pos"])
    while True:
        try:
            # 1) new confirmations -> entries
            confs, pos = new_confirms_since(state)
            state["conf_pos"] = pos
            for c in confs:
                mint = c.get("mint")
                cmc = c.get("conf_mc")
                reason = None
                if mint in traded_mints:
                    reason = "dup"
                elif not cmc or cmc < 500:
                    reason = "no_mc"
                elif state["balance"] < STAKE:
                    reason = "broke"
                if reason:
                    jlog({"ts": now_iso(), "mint": mint, "symbol": c.get("symbol"),
                          "conf_mc": cmc, "decision": "skip", "reason": reason})
                    continue
                traded_mints.add(mint)
                state["balance"] -= STAKE
                state["open"].append({
                    "mint": mint, "symbol": c.get("symbol"), "entry_mc": cmc,
                    "conf_ratio": c.get("ratio"), "stake": STAKE, "sold_usd": 0.0,
                    "sold_tranches": 0, "peak_fdv": cmc,
                    "entered_epoch": time.time(), "entered_ts": now_iso(),
                    "next_step_ts": time.time() + GTR_STEP_S,
                })
                jlog({"ts": now_iso(), "mint": mint, "symbol": c.get("symbol"),
                      "conf_mc": cmc, "decision": "buy", "reason": None})
                log("BUY %s (%s) at conf MC $%.0f (%.2fx, %d tx)" %
                    (c.get("symbol"), mint[:8], cmc, c.get("ratio") or 0, c.get("tx") or 0))
            save_state(state)

            # 2) track open positions
            still_open = []
            for p in state["open"]:
                fdv = fetch_fdv(p["mint"])
                now = time.time()
                if fdv is None:
                    if now - p["entered_epoch"] >= GTR_MAX_AGE_H * 3600:
                        close_position(state, p, None, "time_no_data")
                        continue
                    still_open.append(p)
                    continue
                p["peak_fdv"] = max(p.get("peak_fdv") or 0, fdv)
                ratio = fdv / p["entry_mc"] if p["entry_mc"] else 0
                age_h = (now - p["entered_epoch"]) / 3600.0
                # rug stop
                if ratio < GTR_RUG_RATIO and p["sold_tranches"] < N_TRANCHES:
                    close_position(state, p, fdv, "rug_stop")
                    continue
                # scheduled gradual tranche
                if p["sold_tranches"] < N_TRANCHES and now >= p["next_step_ts"]:
                    proceeds = (STAKE / N_TRANCHES) * ratio
                    p["sold_usd"] += proceeds
                    p["sold_tranches"] += 1
                    p["next_step_ts"] = now + GTR_STEP_S
                    state["balance"] += proceeds
                    jlog({"ts": now_iso(), "mint": p["mint"], "symbol": p.get("symbol"),
                          "decision": "sell_tranche", "tranche": p["sold_tranches"],
                          "fdv": fdv, "ratio": round(ratio, 3),
                          "proceeds": round(proceeds, 2)})
                    log("TRANCHE %d/%d %s (%s) fdv=$%.0f -> $%.2f" %
                        (p["sold_tranches"], N_TRANCHES, p.get("symbol"), p["mint"][:8], fdv, proceeds))
                # terminal conditions
                if p["sold_tranches"] >= N_TRANCHES:
                    close_position(state, p, fdv, "gradual_done")
                elif age_h >= GTR_MAX_AGE_H:
                    close_position(state, p, fdv, "max_age")
                else:
                    still_open.append(p)
            state["open"] = still_open
            save_state(state)
        except Exception as e:
            log("cycle error: %r" % (e,))
        time.sleep(TRACK_CYCLE if state.get("open") else CONF_SCAN_CYCLE)


if __name__ == "__main__":
    main()