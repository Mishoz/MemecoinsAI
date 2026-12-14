#!/usr/bin/env python3
"""launch_filter_research.py — find ex-ante filters that pick lottery winners.

The launch lottery is +183% EV but extreme variance (median launch = 0, top
2% pay for everything). If an EARLY feature (observable within minutes of
launch) can separate the eventual winners from the losers, we can concentrate
capital and cut variance.

For every launch with a trajectory, compute:
  - initial_mcap (first snapshot)
  - early SOL raised (at first snapshot) and early velocity (SOL raised / age)
  - early progress
  - realizable payoff = last_real_mcap / initial_mcap, and peak/initial
Then bucket by early features and report EV + graduation rate + winner share
per bucket, so we can pick filters that raise EV and reduce variance.
Read-only research; no orders.
"""
from __future__ import annotations
import json, statistics
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TRAJ = ROOT / "data" / "launch_trajectories.jsonl"
OUT = ROOT / "data" / "launch_outcomes.jsonl"

# outcomes: graduated + initial mcap per mint
grad = {}
with open(OUT) as f:
    for line in f:
        line = line.strip()
        if not line:
            continue
        try:
            r = json.loads(line)
        except Exception:
            continue
        grad[r.get("mint")] = bool(r.get("graduated"))

# aggregate trajectories per mint
per = defaultdict(list)
with open(TRAJ) as f:
    for line in f:
        line = line.strip()
        if not line:
            continue
        try:
            r = json.loads(line)
        except Exception:
            continue
        m = r.get("mint")
        if m:
            per[m].append((r.get("age_sec", 0), r.get("mcap_sol", 0),
                           r.get("sol_raised", 0), r.get("progress", 0)))

print(f"mints with trajectories: {len(per)}")

records = []
for m, rows in per.items():
    rows.sort(key=lambda x: x[0])
    nz = [r for r in rows if r[1] and r[1] > 0]
    if len(nz) < 2:
        continue
    im = nz[0][1]
    if im <= 0:
        continue
    last_real = nz[-1][1]
    peak = max(r[1] for r in nz)
    # early features: first snapshot sol_raised + velocity over first 300s
    first_raised = nz[0][2] or 0
    early = [r for r in rows if r[0] <= 300]
    early_raised = max((r[2] or 0) for r in early) if early else first_raised
    early_dur = max((r[0] for r in early), default=0) or 1
    velocity = early_raised / early_dur  # SOL per second in first 5 min
    records.append({
        "mint": m, "graduated": grad.get(m, False),
        "initial_mcap": im, "last_real": last_real, "peak": peak,
        "payoff": last_real / im, "peak_mult": peak / im,
        "first_raised": first_raised, "early_raised": early_raised,
        "velocity": velocity,
    })

print(f"launches with usable payoff: {len(records)}")
if not records:
    raise SystemExit

def bucket_report(keyfn, buckets, label):
    print(f"\n=== bucket by {label} ===")
    print(f"{'bucket':16} {'n':>6} {'grad%':>7} {'EV(mult-1)':>11} {'med payoff':>10} {'win>1x%':>8} {'top50x%':>8}")
    for lo, hi, name in buckets:
        sub = [r for r in records if lo <= keyfn(r) < hi]
        if not sub:
            continue
        ev = statistics.mean(r["payoff"] for r in sub) - 1
        med = statistics.median(r["payoff"] for r in sub)
        win = sum(1 for r in sub if r["payoff"] > 1) / len(sub)
        top = sum(1 for r in sub if r["payoff"] >= 50) / len(sub)
        g = sum(1 for r in sub if r["graduated"]) / len(sub)
        print(f"{name:16} {len(sub):6} {g*100:6.1f}% {ev*100:+10.1f}% {med:9.2f}x {win*100:7.1f}% {top*100:7.1f}%")

# baseline: all
ev_all = statistics.mean(r["payoff"] for r in records) - 1
print(f"\nBASELINE all launches: EV {ev_all*100:+.1f}%  "
      f"grad% {sum(1 for r in records if r['graduated'])/len(records)*100:.2f}%")

# 1) bucket by early velocity (SOL/sec in first 5 min)
bucket_report(lambda r: r["velocity"],
              [(0, 0.001, "v<0.001"), (0.001, 0.005, "0.001-0.005"),
               (0.005, 0.02, "0.005-0.02"), (0.02, 0.1, "0.02-0.1"),
               (0.1, 999, "v>0.1")], "early velocity (SOL/s, first 5min)")

# 2) bucket by early SOL raised
bucket_report(lambda r: r["early_raised"],
              [(0, 1, "<1 SOL"), (1, 5, "1-5"), (5, 20, "5-20"),
               (20, 60, "20-60"), (60, 999, ">60")], "early SOL raised (first 5min)")

# 3) bucket by initial mcap
bucket_report(lambda r: r["initial_mcap"],
              [(0, 30, "<30"), (30, 40, "30-40"), (40, 60, "40-60"),
               (60, 100, "60-100"), (100, 99999, ">100")], "initial mcap (SOL)")