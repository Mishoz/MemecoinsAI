#!/usr/bin/env python3
"""launch_lottery_filtered.py — forward-test the FILTERED launch lottery.

From launch_filter_research2.py: buying only launches that raise >= THRESH
SOL within the first 5 minutes (entering at the price when the filter fires)
beats buy-everything. Win rate rises monotonically with the threshold
(10 SOL->13%, 20->19%, 40->33%, 60->42% vs 12.9% baseline), stable across
time halves, and outlier-robust (top-1%-trimmed EV stays positive).

This daemon tails data/launch_trajectories.jsonl (written live by
launch_tracker.py), and for each threshold in THRESHOLDS:
  - watches every fresh launch's first 300s;
  - if sol_raised first reaches THRESH within 300s, "buys" at the mcap at
    that trigger snapshot;
  - holds to resolution (complete=True or age>1800s) and "sells" at the last
    real mcap; records P&L = stake*(last_real/entry - 1).
Tracks each threshold as its own sleeve. Fake balance, read-only, no orders.
"""
from __future__ import annotations
import json
import time
from pathlib import Path
from typing import Any, Dict

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
TRAJ = DATA / "launch_trajectories.jsonl"
STATE = DATA / "lottery_filtered_state.json"
TRADES = DATA / "lottery_filtered_trades.jsonl"
EQUITY = DATA / "lottery_filtered_equity.jsonl"
LOG = ROOT / "lottery_filtered.log"

BANKROLL = 2000.0            # total fake balance for the filtered lottery
STAKE = 20.0                 # notional stake per triggered launch
THRESHOLDS = [20.0, 40.0]    # early-SOL-raised triggers (SOL)
WINDOW = 300                 # filter observation window (s)
RESOLVE_AGE = 1800           # a launch is resolved after 30 min
POLL_SEC = 60


def log(msg):
    line = f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {msg}"
    print(line, flush=True)
    with open(LOG, "a") as f:
        f.write(line + "\n")


def load_state():
    if STATE.exists():
        try:
            return json.loads(STATE.read_text())
        except Exception:
            pass
    return {"offset": 0, "cum_pnl": {str(t): 0.0 for t in THRESHOLDS},
            "n_trades": {str(t): 0 for t in THRESHOLDS},
            "n_wins": {str(t): 0 for t in THRESHOLDS},
            "equity": BANKROLL, "open": {}}


def save_state(st):
    STATE.write_text(json.dumps(st))


def append_jsonl(path, obj):
    with open(path, "a") as f:
        f.write(json.dumps(obj) + "\n")


def main():
    st = load_state()
    # normalize state keys (in case thresholds changed)
    for t in THRESHOLDS:
        st["cum_pnl"].setdefault(str(t), 0.0)
        st["n_trades"].setdefault(str(t), 0)
        st["n_wins"].setdefault(str(t), 0)
    open_positions: Dict[str, Dict[str, Any]] = st.get("open", {}) or {}
    log(f"filtered lottery start: bankroll {BANKROLL} thresholds {THRESHOLDS} "
        f"open {len(open_positions)}")

    while True:
        try:
            if not TRAJ.exists():
                time.sleep(POLL_SEC)
                continue
            size = TRAJ.stat().st_size
            offset = st.get("offset", 0)
            if offset > size:      # file truncated/rotated
                offset = 0
            new_trades = 0
            with open(TRAJ) as f:
                f.seek(offset)
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        r = json.loads(line)
                    except Exception:
                        continue
                    mint = r.get("mint")
                    if not mint:
                        continue
                    age = r.get("age_sec", 0)
                    mcap = r.get("mcap_sol", 0)
                    raised = r.get("sol_raised", 0) or 0
                    complete = bool(r.get("complete"))

                    pos = open_positions.get(mint)
                    if pos is None:
                        pos = {"symbol": r.get("symbol"), "entries": {},
                               "last_real": 0.0, "max_age": 0.0}
                        open_positions[mint] = pos
                    pos["max_age"] = max(pos["max_age"], age)
                    if mcap and mcap > 0:
                        pos["last_real"] = mcap

                    # filter trigger: first time raised>=T within WINDOW
                    if age <= WINDOW:
                        for t in THRESHOLDS:
                            key = str(t)
                            already = any(e["thr"] == t for e in pos["entries"].values())
                            if raised >= t and not already and mcap and mcap > 0:
                                pos["entries"][key] = {"thr": t, "age": age, "mcap": mcap}

                    # resolution: complete or aged out
                    if complete or pos["max_age"] >= RESOLVE_AGE:
                        for key, e in list(pos["entries"].items()):
                            t = e["thr"]
                            entry = e["mcap"]
                            if entry and entry > 0 and pos["last_real"] > 0:
                                M = pos["last_real"] / entry
                                pnl = STAKE * (M - 1.0)
                                st["cum_pnl"][key] = st["cum_pnl"].get(key, 0.0) + pnl
                                st["n_trades"][key] = st["n_trades"].get(key, 0) + 1
                                if M > 1:
                                    st["n_wins"][key] = st["n_wins"].get(key, 0) + 1
                                append_jsonl(TRADES, {
                                    "ts": int(time.time()), "mint": mint,
                                    "symbol": pos["symbol"], "threshold": t,
                                    "entry_age": e["age"], "entry_mcap": round(entry, 3),
                                    "exit_mcap": round(pos["last_real"], 3),
                                    "payoff_multiple": round(M, 3),
                                    "pnl": round(pnl, 2)})
                                new_trades += 1
                        open_positions.pop(mint, None)

                offset = f.tell()
            st["offset"] = offset
            st["open"] = open_positions
            total_pnl = sum(st["cum_pnl"].values())
            st["equity"] = BANKROLL + total_pnl
            if new_trades:
                append_jsonl(EQUITY, {"ts": int(time.time()),
                                      "equity": round(st["equity"], 2),
                                      "cum_pnl": {k: round(v, 2) for k, v in st["cum_pnl"].items()},
                                      "n_trades": st["n_trades"], "n_wins": st["n_wins"]})
                parts = " ".join(
                    f"[{t}S]:{st['n_trades'][str(t)]}tr/{st['n_wins'][str(t)]}win/{st['cum_pnl'][str(t)]:+.0f}"
                    for t in THRESHOLDS)
                log(f"+{new_trades} trades | {parts} | equity {st['equity']:.2f}")
            save_state(st)
        except Exception as e:
            log(f"error: {type(e).__name__}: {e}")
        time.sleep(POLL_SEC)


if __name__ == "__main__":
    main()