#!/usr/bin/env python3
"""Realizable EV of the traction-confirmation edge under house exit models.

Joins launch trajectories + outcomes, builds synthetic trades for every mint
that CONFIRMS (MC >= 2x first-obs within the early window), enters at the
confirmation point, and reuses the house constant-product slippage model
(proceeds = D*ln(1+P/D), D = sol_raised at exit) with exits restricted to
trajectory points AT OR AFTER the confirmation age.

Strategies: one-shot-peak, timing-optimal, gradual-4, gradual-8.
Stake: 20 SOL (house standard). Baselines to compare (launch lottery, filtered):
  one-shot-peak +22.8%/stake floor; gradual-8 ~ +128.7%/stake; ceiling +129%.
"""
import json
import math
import statistics
from collections import defaultdict

D_DIR = "data"


def load_traj():
    traj = defaultdict(list)
    with open(D_DIR + "/launch_trajectories.jsonl") as f:
        for line in f:
            try:
                r = json.loads(line)
            except Exception:
                continue
            traj[r["mint"]].append((r.get("age_sec", 0.0),
                                    r.get("mcap_sol", 0.0),
                                    r.get("sol_raised", 0.0)))
    for m in traj:
        traj[m].sort(key=lambda x: x[0])
    return traj


def load_outcomes():
    outc = {}
    with open(D_DIR + "/launch_outcomes.jsonl") as f:
        for line in f:
            try:
                r = json.loads(line)
            except Exception:
                continue
            outc[r["mint"]] = r
    return outc


def one_shot(P, D):
    if D <= 0:
        return 0.0
    return D * math.log1p(P / D)


def build_confirmed_trades(traj, outc, t_min=2.0, stake=20.0):
    trades = []
    for mint, pts in traj.items():
        o = outc.get(mint)
        if not o:
            continue
        first = None
        for (age, mc, sr) in pts:
            if 5 <= age <= 120 and mc > 0:
                first = (age, mc)
                break
        if not first:
            continue
        conf = None
        for (age, mc, sr) in pts:
            if age >= 50 and mc >= t_min * first[1]:
                conf = (age, mc)
                break
        if not conf:
            continue
        peak_o = float(o.get("peak_mcap_sol") or 0)
        post = [(mc, sr, age) for (age, mc, sr) in pts if age >= conf[0] and mc > 0 and sr > 0]
        peak_t = max((mc for (mc, sr, age) in post), default=0.0)
        peak = max(peak_o, peak_t)
        if peak <= 0 or peak <= conf[1]:
            continue
        trades.append({"mint": mint, "stake": stake, "entry_mcap": conf[1],
                       "payoff_multiple": peak / conf[1], "conf_age": conf[0],
                       "graduated": bool(o.get("graduated"))})
    return trades


def realizable_ev(trades, traj, strategy, k=1):
    evs, wins, n = [], 0, 0
    for t in trades:
        stake = float(t["stake"])
        payoff = float(t["payoff_multiple"])
        conf_age = float(t.get("conf_age", 0))
        m = traj.get(t["mint"])
        if not m:
            continue
        notional_payout = stake * payoff
        pts = [(age, mc, sr) for (age, mc, sr) in m
               if sr > 0 and mc > 0 and age >= conf_age]
        if not pts:
            continue
        if strategy == "one-shot-peak":
            pk = max(pts, key=lambda x: x[1])
            proceeds = one_shot(notional_payout, pk[2])
        elif strategy == "timing-optimal":
            best = -1.0
            for (age, mc, sr) in pts:
                v = one_shot(notional_payout, sr)
                if v > best:
                    best = v
            proceeds = best
        elif strategy.startswith("gradual"):
            if k > 1:
                idxs = [round(i * (len(pts) - 1) / (k - 1)) for i in range(k)]
            else:
                idxs = [(len(pts) - 1) // 2]
            proceeds = 0.0
            chunk = notional_payout / k
            for i in idxs:
                if i < len(pts):
                    proceeds += one_shot(chunk, pts[i][2])
        else:
            continue
        pnl = proceeds - stake
        evs.append(pnl / stake * 100.0)
        wins += 1 if pnl > 0 else 0
        n += 1
    if not evs:
        return None
    return (statistics.mean(evs), statistics.median(evs), wins / n * 100.0, n)


def main():
    traj = load_traj()
    outc = load_outcomes()
    trades = build_confirmed_trades(traj, outc)
    print("confirmed trades (>=2x, entry at confirm): %d" % len(trades))
    print("graduated: %.0f%%" % (100 * sum(t["graduated"] for t in trades) / max(1, len(trades))))
    print("\n=== traction-confirmation subset: realizable EV per 20-SOL stake ===")
    for strat, k in [("one-shot-peak", 1), ("timing-optimal", 1),
                     ("gradual", 4), ("gradual", 8)]:
        r = realizable_ev(trades, traj, strat, k)
        if r:
            lbl = strat if k == 1 else "gradual-%d" % k
            print("%-15s mean %+8.1f%%  median %+7.1f%%  win %5.1f%%  n=%d"
                  % (lbl, r[0], r[1], r[2], r[3]))


if __name__ == "__main__":
    main()