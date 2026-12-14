#!/usr/bin/env python3
"""launch_filter_research2.py — realistic-entry EV for filtered lottery.

The minute-5 filter (early SOL raised) tells us WHICH launches win, but you
can only act after observing it, so the realistic entry is the market price
when the filter fires, not the launch mcap. Recompute payoff = last_real /
entry_price_at_filter_trigger for several thresholds, and compare to the
buy-everything-at-launch baseline. Read-only research.
"""
from __future__ import annotations
import json, statistics
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TRAJ = ROOT / "data" / "launch_trajectories.jsonl"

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
                           r.get("sol_raised", 0)))

records = []
for m, rows in per.items():
    rows.sort(key=lambda x: x[0])
    nz = [r for r in rows if r[1] and r[1] > 0]
    if len(nz) < 2:
        continue
    last_real = nz[-1][1]
    records.append(rows)
records = [r for r in records]

def filtered_ev(threshold_sol, max_age=300):
    """Buy at the first snapshot where sol_raised >= threshold (age<=max_age).
    Entry = mcap at that snapshot. Payoff = last_real / entry."""
    pays = []
    entries = []
    for rows in records:
        entry = None
        for age, mcap, raised in rows:
            if age > max_age:
                break
            if raised and raised >= threshold_sol and mcap and mcap > 0:
                entry = mcap
                break
        if entry is None:
            continue
        nz = [r for r in rows if r[1] and r[1] > 0]
        last_real = nz[-1][1]
        pays.append(last_real / entry)
        entries.append(entry)
    return pays, entries

print(f"launches with trajectories: {len(records)}")
# baseline buy-at-launch
base = []
for rows in records:
    nz = [r for r in rows if r[1] and r[1] > 0]
    if len(nz) < 2:
        continue
    base.append(nz[-1][1] / nz[0][1])
print(f"BASELINE buy-at-launch: n={len(base)} EV {(statistics.mean(base)-1)*100:+.1f}% "
      f"med {statistics.median(base):.3f}x win {sum(1 for p in base if p>1)/len(base)*100:.1f}%")

for thr in [10, 20, 40, 60, 80]:
    pays, entries = filtered_ev(thr)
    if not pays:
        print(f"threshold {thr} SOL: no triggers")
        continue
    ev = statistics.mean(pays) - 1
    med = statistics.median(pays)
    win = sum(1 for p in pays if p > 1) / len(pays)
    top50 = sum(1 for p in pays if p >= 50) / len(pays)
    # trimmed (drop top 1%)
    ps = sorted(pays)
    keep = ps[:int(len(ps) * 0.99)]
    ev_t = statistics.mean(keep) - 1 if keep else 0
    print(f"trigger >= {thr:3} SOL: n={len(pays):5} ({len(pays)/len(records)*100:4.1f}%) "
          f"EV {ev*100:+9.1f}% med {med:6.2f}x win {win*100:5.1f}% top50x {top50*100:4.1f}% "
          f"trim-top1% EV {ev_t*100:+8.1f}%")