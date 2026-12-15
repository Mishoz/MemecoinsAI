"""
Gradual-exit simulation for the filtered launch lottery — tightens the realizable
EV by modelling exits along each mint's actual trajectory instead of the
interpolated "3x depth" multiplier.

The standing gap (research/lottery_live_validation_20261214.md): the one-shot
floor (+22.8%/stake) uses each mint's peak curve depth, but the +110% "gradual
central" was INTERPOLATED from a 3x depth multiplier, never simulated. This
script joins every filtered trade to its launch trajectory (mcap_sol + sol_raised
over time) and computes realizable proceeds under explicit exit strategies.

Exit strategies compared (all per-trade, constant-product slippage proceeds =
D*ln(1+P/D) where D is available depth in SOL and P is the notional value sold):
  one-shot-peak   : sell the whole notional payout at the peak-mcap point.
  timing-optimal  : sell the whole notional at the trajectory point maximising
                    realizable proceeds (allows exiting before the mcap peak).
  gradual-k       : split into k equal chunks, sold across k evenly spaced
                    trajectory points (tests whether spreading beats one-shot).

Depth proxy: sol_raised at the exit point (the SOL backing the bonding curve).
Calibration target: one-shot-peak should reproduce the ~+22.8%/stake floor.
"""
import json
import math
import statistics
from collections import defaultdict

TRADES = "data/lottery_filtered_trades.jsonl"
TRAJ = "data/launch_trajectories.jsonl"


def load_traj():
    traj = defaultdict(list)
    with open(TRAJ) as f:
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


def load_trades():
    trades = []
    with open(TRADES) as f:
        for line in f:
            try:
                r = json.loads(line)
            except Exception:
                continue
            if r.get("payoff_multiple") is None:
                continue
            trades.append(r)
    return trades


def one_shot(P, D):
    if D <= 0:
        return 0.0
    return D * math.log1p(P / D)


def realizable_ev(trades, traj, strategy, k=1):
    """Return (ev_per_stake_pct, win_rate_pct, n)."""
    evs = []
    wins = 0
    n = 0
    for t in trades:
        stake = float(t.get("threshold", 20.0))
        payoff = float(t["payoff_multiple"])
        entry_mcap = float(t.get("entry_mcap", 0.0))
        m = traj.get(t["mint"])
        if not m or entry_mcap <= 0:
            continue
        notional_payout = stake * payoff
        pts = [(age, mc, sr) for (age, mc, sr) in m if sr > 0 and mc > 0]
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
                proceeds += one_shot(chunk, pts[i][2])
        else:
            continue
        pnl = proceeds - stake
        evs.append(pnl / stake * 100.0)
        if pnl > 0:
            wins += 1
        n += 1
    if not evs:
        return None
    return (statistics.mean(evs), wins / n * 100.0, n)


def main():
    traj = load_traj()
    trades = load_trades()
    print(f"trades={len(trades)}  mints_with_traj="
          f"{sum(1 for t in trades if t['mint'] in traj)}")
    print("\n=== one-shot models (calibrate to +22.8% floor) ===")
    r = realizable_ev(trades, traj, "one-shot-peak")
    if r:
        print(f"one-shot-peak (payout=D*ln(1+P/D)): "
              f"EV/stake {r[0]:+.1f}%  win {r[1]:.1f}%  n={r[2]}")
    print("\n=== exit-timing / gradual strategies ===")
    for strat, k in [("timing-optimal", 1), ("gradual", 2), ("gradual", 4),
                     ("gradual", 8)]:
        r = realizable_ev(trades, traj, strat, k)
        if r:
            lbl = strat if k == 1 else f"gradual-{k}"
            print(f"{lbl:16}: EV/stake {r[0]:+.1f}%  win {r[1]:.1f}%  n={r[2]}")


if __name__ == "__main__":
    main()