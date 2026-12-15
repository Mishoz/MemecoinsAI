#!/usr/bin/env python3
"""pumpfun_strategy_test.py — test NEW pump.fun-native entry strategies on the
dense launch-trajectory corpus, distinct from the momentum/threshold launch lottery.

Strategies (all entered/exited on observed trajectory points, constant-product
slippage D*ln(1+P/D) with D = sol_raised at the exit point):
  - dip_X        : mean-reversion. Wait for the token to pump to >= init*1.3, then
                   enter when mcap retraces X% from that running peak.
  - neargrad_P   : late conviction. Enter when bonding-curve progress >= P.
  - breakout_Mx  : momentum. Enter when mcap first >= initial_mcap * M.

Exit for every strategy: the max-mcap point within MAX_HOLD after entry (isolates
entry quality with a consistent oracle exit), one-shot at the exit depth. Also
reports a gradual-8 variant for the leading strategy.

READ-ONLY. No network. Corpus: data/launch_trajectories.jsonl.
"""
import json
import math
import statistics
from collections import defaultdict

TRAJ = "data/launch_trajectories.jsonl"
STAKE = 20.0            # SOL per stake (matches the launch lottery)
MAX_HOLD = 3600.0       # seconds after entry within which the exit must occur
FEE = 0.01              # pump.fun ~1% round-trip fee allowance

def one_shot(P, D):
    return D * math.log1p(P / D) if D > 0 else 0.0

def load():
    traj = defaultdict(list)
    for line in open(TRAJ):
        try:
            r = json.loads(line)
        except Exception:
            continue
        m = r.get("mint")
        if not m:
            continue
        traj[m].append((float(r.get("age_sec", 0) or 0),
                        float(r.get("mcap_sol", 0) or 0),
                        float(r.get("sol_raised", 0) or 0),
                        float(r.get("progress", 0) or 0),
                        bool(r.get("complete", False))))
    for m in traj:
        traj[m].sort(key=lambda x: x[0])
    return traj

def simulate_entry_exit(rows, entry_i, hold=MAX_HOLD):
    """Enter at rows[entry_i]; exit at the max-mcap point within `hold` seconds.
    Returns (payoff_multiple, exit_depth, path) where path is the list of
    (mcap, depth) from entry to exit inclusive, or None."""
    e_age, e_mcap, e_depth, _, _ = rows[entry_i]
    if e_mcap <= 0:
        return None
    best_j, best_mcap = entry_i, e_mcap
    for j in range(entry_i + 1, len(rows)):
        age, mcap, depth, _, _ = rows[j]
        if age - e_age > hold:
            break
        if mcap > best_mcap:
            best_j, best_mcap = j, mcap
    exit_mcap, exit_depth = rows[best_j][1], rows[best_j][2]
    if exit_mcap <= 0:
        return None
    path = [(rows[k][1], rows[k][2]) for k in range(entry_i, best_j + 1)
            if rows[k][2] > 0]
    return exit_mcap / e_mcap, exit_depth, path

def run_strategy(traj, entry_fn):
    """entry_fn(rows) -> entry index or None. Returns list of (payoff, depth, path)."""
    results = []
    for m, rows in traj.items():
        if len(rows) < 3:
            continue
        ei = entry_fn(rows)
        if ei is None:
            continue
        r = simulate_entry_exit(rows, ei)
        if r:
            results.append(r)
    return results

def ev_stats(results, gradual=False, k=8):
    if not results:
        return None
    evs = []
    wins = 0
    for payoff, exit_depth, path in results:
        if gradual and len(path) >= k:
            # sell 1/k of the position at k evenly spaced points along the path;
            # notional of each tranche scales with the price at that point.
            e_mcap = path[0][0]
            proceeds = 0.0
            step = (len(path) - 1) / (k - 1) if k > 1 else 0
            for idx in range(k):
                pi = path[0] if k == 1 else path[round(idx * step)]
                mcap_i, depth_i = pi
                notional = (STAKE / k) * (mcap_i / e_mcap) if e_mcap > 0 else 0.0
                if depth_i > 0 and notional > 0:
                    proceeds += depth_i * math.log1p(notional / depth_i)
            pnl = proceeds - STAKE
        else:
            P = STAKE * payoff
            pnl = one_shot(P, exit_depth) - STAKE
        evs.append(pnl / STAKE * 100)
        if payoff > 1.0 + FEE:
            wins += 1
    return {
        "n": len(results),
        "ev": statistics.mean(evs),
        "win": wins / len(results) * 100,
        "med_payoff": statistics.median(p for p, _, _ in results),
    }

# ---- entry functions -------------------------------------------------------
def make_dip(retrace):
    def fn(rows):
        init = rows[0][1]
        if init <= 0:
            return None
        peak = init
        pumped = False
        for i, (age, mcap, depth, prog, comp) in enumerate(rows):
            if mcap > peak:
                peak = mcap
            if peak >= init * 1.3:
                pumped = True
            if pumped and peak > 0 and mcap <= peak * (1 - retrace) and depth > 0:
                return i
        return None
    return fn

def make_neargrad(prog_thresh):
    def fn(rows):
        for i, (age, mcap, depth, prog, comp) in enumerate(rows):
            if prog >= prog_thresh and depth > 0 and not comp:
                return i
        return None
    return fn

def make_breakout(mult):
    def fn(rows):
        init = rows[0][1]
        if init <= 0:
            return None
        for i, (age, mcap, depth, prog, comp) in enumerate(rows):
            if mcap >= init * mult and depth > 0:
                return i
        return None
    return fn

def main():
    traj = load()
    print("mints=%d  stake=%.0f SOL  max_hold=%.0fs  fee=%.0f%%" %
          (len(traj), STAKE, MAX_HOLD, FEE * 100))
    strategies = []
    for x in (0.2, 0.3, 0.4):
        strategies.append(("dip_%d%%" % int(x * 100), make_dip(x)))
    for p in (0.7, 0.8, 0.9):
        strategies.append(("neargrad_%d%%" % int(p * 100), make_neargrad(p)))
    for mult in (1.5, 2.0, 3.0):
        strategies.append(("breakout_%.1fx" % mult, make_breakout(mult)))

    print("\n%-16s %8s %10s %8s %12s" %
          ("strategy", "n", "EV/stake", "win%", "med payoff"))
    best = (None, -1e9)
    for name, fn in strategies:
        res = run_strategy(traj, fn)
        s = ev_stats(res)
        if s is None:
            print("%-16s %8d" % (name, 0))
            continue
        print("%-16s %8d %+9.1f%% %7.1f%% %11.2fx" %
              (name, s["n"], s["ev"], s["win"], s["med_payoff"]))
        if s["ev"] > best[1] and s["n"] >= 30:
            best = (name, s["ev"], fn)
    # gradual variant for the best strategy
    if best[0]:
        name, ev, fn = best
        res = run_strategy(traj, fn)
        g = ev_stats(res, gradual=True)
        print("\nbest strategy '%s' with gradual-8 exit: EV %+.1f%% win %.1f%% (n=%d)"
              % (name, g["ev"], g["win"], g["n"]))

if __name__ == "__main__":
    main()