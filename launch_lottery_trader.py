#!/usr/bin/env python3
"""launch_lottery_trader.py — forward-test the positive-EV launch lottery.

Strategy (from research/launch_ev_revisited_20261214.md): buy EVERY pump.fun
launch at its initial market cap with a fixed stake, hold to resolution
(graduation or 30-min death), sell at the realizable value. Backtest EV was
+183%/launch (SOL-denominated, 95% CI [+53%,+375%]) — a power-law lottery
where the median launch returns 0 and the top ~2% of launches pay for
everything. This daemon forward-tests that EV prospectively.

It consumes resolved launches from data/launch_outcomes.jsonl (written by
launch_tracker.py). For each newly resolved launch it records ONE paper
trade: a fixed stake and the payoff multiple.

Payoff multiple M (SOL-denominated, realizable ceiling):
  - graduate:   peak_mcap_sol / initial_mcap_sol  (retention median ~1.0, so
                peak ~= last real pre-graduation snapshot; slightly optimistic)
  - non-grad:   max(final_mcap_sol / initial_mcap_sol, 0)  (usually ~0)

P&L per launch = stake * (M - 1). Lottery equity = BANKROLL + cum P&L.
Read-only w.r.t. market data; fake balance only; no exchange credentials.
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
OUTCOMES = DATA / "launch_outcomes.jsonl"
STATE = DATA / "lottery_state.json"
TRADES = DATA / "lottery_trades.jsonl"
EQUITY = DATA / "lottery_equity.jsonl"
LOG = ROOT / "lottery_trader.log"

BANKROLL = 2000.0          # separate fake balance for the lottery
STAKE = 20.0               # fixed stake per launch (notional EV test)
POLL_SEC = 300


def log(msg: str) -> None:
    line = f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {msg}"
    print(line, flush=True)
    with open(LOG, "a") as f:
        f.write(line + "\n")


def load_state() -> dict:
    if STATE.exists():
        try:
            return json.loads(STATE.read_text())
        except Exception:
            pass
    return {"seen_mints": [], "cum_pnl": 0.0, "n_trades": 0,
            "n_grads": 0, "equity": BANKROLL}


def save_state(st: dict) -> None:
    STATE.write_text(json.dumps(st, indent=1))


def append_jsonl(path: Path, obj: dict) -> None:
    with open(path, "a") as f:
        f.write(json.dumps(obj) + "\n")


def payoff_multiple(r: dict) -> float | None:
    im = r.get("initial_mcap_sol")
    if not im or im <= 0:
        return None
    if r.get("graduated"):
        pm = r.get("peak_mcap_sol")
        if pm and pm > 0:
            return pm / im
        return 1.0
    fm = r.get("final_mcap_sol")
    if fm is not None:
        return max(fm / im, 0.0)
    return 0.0


def main() -> None:
    st = load_state()
    seen = set(st.get("seen_mints", []))
    log(f"launch lottery trader start: bankroll {BANKROLL} stake/launch {STAKE} "
        f"equity {st.get('equity', BANKROLL):.2f} seen {len(seen)}")

    while True:
        try:
            if OUTCOMES.exists():
                new = 0
                with open(OUTCOMES) as f:
                    for line in f:
                        line = line.strip()
                        if not line:
                            continue
                        try:
                            r = json.loads(line)
                        except Exception:
                            continue
                        mint = r.get("mint")
                        if not mint or mint in seen:
                            continue
                        M = payoff_multiple(r)
                        if M is None:
                            seen.add(mint)
                            continue
                        pnl = STAKE * (M - 1.0)
                        st["cum_pnl"] = st.get("cum_pnl", 0.0) + pnl
                        st["n_trades"] = st.get("n_trades", 0) + 1
                        if r.get("graduated"):
                            st["n_grads"] = st.get("n_grads", 0) + 1
                        equity = BANKROLL + st["cum_pnl"]
                        st["equity"] = equity
                        seen.add(mint)
                        append_jsonl(TRADES, {
                            "ts": int(time.time()), "mint": mint,
                            "symbol": r.get("symbol"),
                            "graduated": bool(r.get("graduated")),
                            "stake": STAKE, "payoff_multiple": round(M, 3),
                            "pnl": round(pnl, 2), "equity": round(equity, 2),
                        })
                        new += 1
                st["seen_mints"] = list(seen)[-5000:]
                if new:
                    append_jsonl(EQUITY, {"ts": int(time.time()),
                                          "equity": round(st["equity"], 2),
                                          "cum_pnl": round(st["cum_pnl"], 2),
                                          "n_trades": st["n_trades"],
                                          "n_grads": st["n_grads"]})
                    log(f"+{new} launches | trades {st['n_trades']} "
                        f"grads {st['n_grads']} | cum_pnl {st['cum_pnl']:+.2f} "
                        f"| equity {st['equity']:.2f}")
                save_state(st)
        except Exception as e:
            log(f"error: {type(e).__name__}: {e}")
        time.sleep(POLL_SEC)


if __name__ == "__main__":
    main()