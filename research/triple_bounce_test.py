"""
Triple-Bounce Pattern Test
=================================
Tests the YouTube claim (video opXqRruYDTw): a "triple bounce" shape —
pump, dump, higher pump, dump, higher pump — predicts a run.

Method (local data only, no external claims trusted):
- Load launch_trajectories.jsonl (ts, mint, sol_raised, progress).
- Group by mint, sort by ts, require >= 10 snapshots and span >= 5 min.
- Detect local extrema in sol_raised (window ±3 snapshots, must be strict).
- Require: >= 5 extrema, pump2 > pump1, pump3 > pump2,
  dips after each pump at least 30% below that pump's peak.
- Compare graduation rate + max_sol_raised distribution for
  triple-bounce cohort vs baseline (all resolved launches).
"""
import json
import os
from collections import defaultdict

DATA_DIR = "/home/nikiy/Documents/AI WORK/Projects/MemecoinsAI/data"
TRAJ = os.path.join(DATA_DIR, "launch_trajectories.jsonl")
OUT = os.path.join(DATA_DIR, "launch_outcomes.jsonl")

WINDOW = 3          # extrema window (snapshots on each side)
DIP_THRESHOLD = 0.30  # dip must be >= 30% below the preceding pump peak
MIN_SNAPSHOTS = 10
MIN_SPAN_SEC = 300


def load_outcomes():
    outcomes = {}
    with open(OUT) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                d = json.loads(line)
            except json.JSONDecodeError:
                continue
            mint = d.get("mint")
            if mint:
                outcomes[mint] = d
    return outcomes


def load_trajectories():
    """Stream trajectories grouped by mint, keeping only plausible ones."""
    by_mint = defaultdict(list)
    with open(TRAJ) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                d = json.loads(line)
            except json.JSONDecodeError:
                continue
            mint = d.get("mint")
            ts = d.get("ts")
            sr = d.get("sol_raised")
            if not mint or ts is None or sr is None:
                continue
            by_mint[mint].append((ts, float(sr)))
    # sort + filter
    kept = {}
    for mint, points in by_mint.items():
        points.sort(key=lambda p: p[0])
        if len(points) < MIN_SNAPSHOTS:
            continue
        span = points[-1][0] - points[0][0]
        if span < MIN_SPAN_SEC:
            continue
        kept[mint] = points
    return kept


def find_extrema(points):
    """Return list of (index, value, kind) local maxima and minima, strict."""
    vals = [p[1] for p in points]
    n = len(vals)
    extrema = []
    for i in range(WINDOW, n - WINDOW):
        v = vals[i]
        left = vals[i - WINDOW:i]
        right = vals[i + 1:i + 1 + WINDOW]
        if all(v >= x for x in left) and all(v >= x for x in right):
            if any(v > x for x in left) and any(v > x for x in right):
                extrema.append((i, v, "max"))
                continue
        if all(v <= x for x in left) and all(v <= x for x in right):
            if any(v < x for x in left) and any(v < x for x in right):
                extrema.append((i, v, "min"))
    return extrema


def is_triple_bounce(points):
    """Check for pump/dump/higher-pump/dump/higher-pump shape."""
    extrema = find_extrema(points)
    if len(extrema) < 5:
        return False
    # Walk extrema looking for max/min alternating with rising highs and deep dips
    pump_peaks = []
    i = 0
    while i < len(extrema) - 1:
        idx, val, kind = extrema[i]
        if kind != "max":
            i += 1
            continue
        # find the next minimum (the dump)
        j = i + 1
        while j < len(extrema) and extrema[j][2] != "min":
            j += 1
        if j >= len(extrema):
            break
        dip_val = extrema[j][1]
        if val > 0 and (val - dip_val) / val >= DIP_THRESHOLD:
            pump_peaks.append((idx, val))
        i = j + 1
    # Need 3 pumps, each higher than the last
    if len(pump_peaks) < 3:
        return False
    # take the LAST three pumps and require strictly rising
    last3 = pump_peaks[-3:]
    return last3[0][1] < last3[1][1] < last3[2][1]


def quantile(sorted_vals, q):
    if not sorted_vals:
        return None
    idx = int(q * (len(sorted_vals) - 1))
    return sorted_vals[idx]


def main():
    print("Loading outcomes...")
    outcomes = load_outcomes()
    print(f"  {len(outcomes)} outcomes")

    print("Loading trajectories (grouping)...")
    trajs = load_trajectories()
    print(f"  {len(trajs)} mints with >= {MIN_SNAPSHOTS} snapshots, span >= {MIN_SPAN_SEC}s")

    # Resolve against outcomes
    baseline_total = 0
    baseline_grad = 0
    tb_total = 0
    tb_grad = 0
    tb_max_sr = []
    base_max_sr = []

    checked = 0
    for mint, points in trajs.items():
        oc = outcomes.get(mint)
        if oc is None:
            continue
        checked += 1
        graduated = bool(oc.get("graduated"))
        max_sr = oc.get("max_sol_raised") or 0.0

        baseline_total += 1
        if graduated:
            baseline_grad += 1
        base_max_sr.append(max_sr)

        if is_triple_bounce(points):
            tb_total += 1
            if graduated:
                tb_grad += 1
            tb_max_sr.append(max_sr)

        if checked % 200000 == 0:
            print(f"  ...checked {checked} (tb={tb_total})")

    print()
    print("=== TRIPLE-BOUNCE TEST RESULTS ===")
    print(f"Resolved launches analyzed: {checked}")
    print()
    print(f"BASELINE:")
    print(f"  n = {baseline_total}")
    print(f"  graduated = {baseline_grad} ({100.0 * baseline_grad / baseline_total:.2f}%)")
    base_max_sr.sort()
    print(f"  max_sol_raised: median {quantile(base_max_sr, 0.5):.2f}, "
          f"p90 {quantile(base_max_sr, 0.9):.2f}, p99 {quantile(base_max_sr, 0.99):.2f}")
    print()
    print(f"TRIPLE-BOUNCE COHORT:")
    if tb_total == 0:
        print("  n = 0 (pattern never detected)")
    else:
        print(f"  n = {tb_total}")
        print(f"  graduated = {tb_grad} ({100.0 * tb_grad / tb_total:.2f}%)")
        tb_max_sr.sort()
        print(f"  max_sol_raised: median {quantile(tb_max_sr, 0.5):.2f}, "
              f"p90 {quantile(tb_max_sr, 0.9):.2f}, p99 {quantile(tb_max_sr, 0.99):.2f}")
        print()
        base_rate = baseline_grad / baseline_total
        tb_rate = tb_grad / tb_total
        if tb_total > 0 and base_rate > 0:
            lift = tb_rate / base_rate
            print(f"  Graduation lift vs baseline: {lift:.2f}x")
            # quick significance (normal approx on proportion difference)
            import math
            se = math.sqrt(base_rate * (1 - base_rate) / tb_total)
            if se > 0:
                z = (tb_rate - base_rate) / se
                print(f"  z-score vs baseline: {z:.2f}")

    # Secondary cut: triple bounce AND max_sol_raised >= 20 (F21-style filter)
    print()
    print("=== SECONDARY CUT: triple bounce + high capital ===")
    for thr in (20.0, 50.0):
        sub_total = 0
        sub_grad = 0
        for mint, points in trajs.items():
            oc = outcomes.get(mint)
            if oc is None:
                continue
            if (oc.get("max_sol_raised") or 0.0) < thr:
                continue
            sub_total += 1
            if oc.get("graduated"):
                sub_grad += 1
        # triple-bounce subset with same capital filter is recomputed cheaply:
        tb_sub_total = 0
        tb_sub_grad = 0
        for mint, points in trajs.items():
            oc = outcomes.get(mint)
            if oc is None:
                continue
            if (oc.get("max_sol_raised") or 0.0) < thr:
                continue
            if is_triple_bounce(points):
                tb_sub_total += 1
                if oc.get("graduated"):
                    tb_sub_grad += 1
        print(f"  max_sol_raised >= {thr}:")
        print(f"    all: n={sub_total}, grad={sub_grad} "
              f"({100.0 * sub_grad / sub_total:.2f}%)" if sub_total else "    all: n=0")
        if tb_sub_total:
            print(f"    triple-bounce: n={tb_sub_total}, grad={tb_sub_grad} "
                  f"({100.0 * tb_sub_grad / tb_sub_total:.2f}%)")
        else:
            print("    triple-bounce: n=0")


if __name__ == "__main__":
    main()