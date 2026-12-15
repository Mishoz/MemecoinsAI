#!/usr/bin/env python3
"""neargrad_validation.py — validate the near-graduation pump.fun edge
(enter when bonding-curve progress >= threshold) under REALIZABLE exits, and
check that the entry depth can actually absorb a 20-SOL stake.

Exit modes compared:
  - oracle_peak   : max-mcap point within MAX_HOLD (the tester's optimistic exit)
  - at_graduation : first point where complete=True
  - fixed_hold    : point nearest entry+HOLD seconds
  - trail_X       : sell when mcap drops X% from the post-entry peak
Also reports entry-depth distribution (sol_raised at entry) and how often the
position graduates before the hold expires.

READ-ONLY. Corpus: data/launch_trajectories.jsonl.
"""
import json
import math
import statistics
from collections import defaultdict

TRAJ = "data/launch_trajectories.jsonl"
STAKE = 20.0
MAX_HOLD = 3600.0
FEE = 0.01
PROG_THRESH = 0.80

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
        if m:
            traj[m].append((float(r.get("age_sec", 0) or 0),
                            float(r.get("mcap_sol", 0) or 0),
                            float(r.get("sol_raised", 0) or 0),
                            float(r.get("progress", 0) or 0),
                            bool(r.get("complete", False))))
    for m in traj:
        traj[m].sort(key=lambda x: x[0])
    return traj

def entry_index(rows, thresh):
    for i, (age, mcap, depth, prog, comp) in enumerate(rows):
        if prog >= thresh and depth > 0 and not comp:
            return i
    return None

def main():
    traj = load()
    entries = []          # (rows, entry_i)
    entry_depths = []
    for m, rows in traj.items():
        if len(rows) < 3:
            continue
        ei = entry_index(rows, PROG_THRESH)
        if ei is not None:
            entries.append((rows, ei))
            entry_depths.append(rows[ei][2])
    print("neargrad entries (progress>=%.0f%%): n=%d" % (PROG_THRESH * 100, len(entries)))
    if entry_depths:
        ed = sorted(entry_depths)
        print("entry depth (sol_raised) at entry: median %.1f  p10 %.1f  p90 %.1f  min %.1f"
              % (statistics.median(ed), ed[len(ed)//10], ed[int(len(ed)*0.9)], ed[0]))
        print("  fraction with entry depth >= 20 SOL (absorb a full stake): %.1f%%"
              % (sum(1 for d in ed if d >= 20) / len(ed) * 100))

    def eval_exit(exit_fn):
        evs = []
        wins = 0
        n = 0
        grads = 0
        for rows, ei in entries:
            res = exit_fn(rows, ei)
            if res is None:
                continue
            payoff, depth = res
            pnl = one_shot(STAKE * payoff, depth) - STAKE
            evs.append(pnl / STAKE * 100)
            if payoff > 1.0 + FEE:
                wins += 1
            n += 1
        if not evs:
            return None
        return statistics.mean(evs), wins / len(evs) * 100, n

    def oracle_peak(rows, ei):
        e_age, e_mcap = rows[ei][0], rows[ei][1]
        if e_mcap <= 0:
            return None
        bj, bm = ei, e_mcap
        for j in range(ei + 1, len(rows)):
            if rows[j][0] - e_age > MAX_HOLD:
                break
            if rows[j][1] > bm:
                bj, bm = j, rows[j][1]
        if rows[bj][1] <= 0 or rows[bj][2] <= 0:
            return None
        return rows[bj][1] / e_mcap, rows[bj][2]

    def at_graduation(rows, ei):
        e_mcap = rows[ei][1]
        for j in range(ei + 1, len(rows)):
            if rows[j][4]:   # complete
                if rows[j][1] > 0 and rows[j][2] > 0:
                    return rows[j][1] / e_mcap, rows[j][2]
        return oracle_peak(rows, ei)   # never graduated -> oracle peak

    def make_fixed_hold(hold):
        def fn(rows, ei):
            e_age, e_mcap = rows[ei][0], rows[ei][1]
            best = None
            for j in range(ei + 1, len(rows)):
                if rows[j][0] - e_age <= hold:
                    best = j
                else:
                    break
            if best is None:
                best = ei + 1 if ei + 1 < len(rows) else ei
            if rows[best][1] > 0 and rows[best][2] > 0:
                return rows[best][1] / e_mcap, rows[best][2]
            return None
        return fn

    def make_trail(trail_pct):
        def fn(rows, ei):
            e_mcap = rows[ei][1]
            if e_mcap <= 0:
                return None
            peak = e_mcap
            for j in range(ei + 1, len(rows)):
                if rows[j][0] - rows[ei][0] > MAX_HOLD:
                    break
                if rows[j][1] > peak:
                    peak = rows[j][1]
                elif peak > 0 and rows[j][1] <= peak * (1 - trail_pct):
                    if rows[j][2] > 0:
                        return rows[j][1] / e_mcap, rows[j][2]
            # no trigger -> oracle peak
            return oracle_peak(rows, ei)
        return fn

    modes = [
        ("oracle_peak", oracle_peak),
        ("at_graduation", at_graduation),
        ("fixed_hold_1800s", make_fixed_hold(1800)),
        ("fixed_hold_3600s", make_fixed_hold(3600)),
        ("trail_20%", make_trail(0.20)),
        ("trail_30%", make_trail(0.30)),
    ]
    print("\n%-20s %8s %10s %8s" % ("exit mode", "n", "EV/stake", "win%"))
    for name, fn in modes:
        r = eval_exit(fn)
        if r is None:
            print("%-20s %8s" % (name, "0"))
            continue
        ev, win, n = r
        print("%-20s %8d %+9.1f%% %7.1f%%" % (name, n, ev, win))

if __name__ == "__main__":
    main()