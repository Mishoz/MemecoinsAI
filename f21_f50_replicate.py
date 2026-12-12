#!/usr/bin/env python3
"""F21 + F50 fresh-window replication (2026-12-10T06:33Z onward).

F21 (early net flow -> graduation identifier): original buckets from
research/early_window_microstructure.md (negative / 0-5 / 5-20 / 20-60 / 60+ SOL).
Approximation on trajectory data: net SOL flow = sol_raised delta between the
first usable snapshot and the last snapshot within 300s of it (the original used
60s trade buckets from the lost snapshots.parquet; the sub1h doc already notes
F21-style entry cannot be replicated EXACTLY on this file — this is the
identifying-signal replication, not the profit edge, which F24 closed).

F50 (in-window serial-creator dose-response): buckets 1 / 2-4 / 5-9 / 10-99 /
100+ mints per creator among fresh-window resolved outcomes; grad rate, dead
rate, strong rate, median max_sol_raised. Associational (in-window counts are
not leak-free ex-ante) — same caveat as the original.

Read-only; internal captures only; no orders.
"""
from __future__ import annotations

import json
import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path

TRAJ = Path("data/launch_trajectories.jsonl")
OUTCOMES = Path("data/launch_outcomes.jsonl")
OUT = Path("data/f21_f50_replicate_out.txt")
CUT = datetime(2026, 12, 10, 6, 33, tzinfo=timezone.utc).timestamp()


def load_fresh_trajectories():
    per_mint: dict[str, list] = {}
    with TRAJ.open(errors="replace") as f:
        for line in f:
            try:
                r = json.loads(line)
            except Exception:
                continue
            ts = r.get("ts") or 0
            if not ts or ts < CUT:
                continue
            mcap = r.get("mcap_sol") or 0.0
            if mcap <= 0:
                continue
            per_mint.setdefault(r.get("mint"), []).append(
                (float(ts), float(mcap), float(r.get("sol_raised") or 0.0)))
    for v in per_mint.values():
        v.sort(key=lambda x: x[0])
    return per_mint


def early_net_flow(snaps):
    """sol_raised delta over the first 300s of observation (usable snapshots)."""
    t0, sol0 = snaps[0][0], snaps[0][2]
    sol = sol0
    for ts, _mcap, s in snaps:
        if ts <= t0 + 300:
            sol = s
        else:
            break
    return sol - sol0


F21_BUCKETS = [("negative", lambda v: v < 0), ("0-5 SOL", lambda v: 0 <= v < 5),
               ("5-20 SOL", lambda v: 5 <= v < 20), ("20-60 SOL", lambda v: 20 <= v < 60),
               ("60+ SOL", lambda v: v >= 60)]


def f21(trajs, outcomes):
    rows = []
    joined = 0
    for o in outcomes:
        if (o.get("created_at") or 0) < CUT:
            continue
        snaps = trajs.get(o.get("mint"))
        if not snaps:
            continue
        joined += 1
        rows.append((early_net_flow(snaps), bool(o.get("graduated"))))
    total = len(rows)
    grads = sum(1 for _, g in rows if g)
    base = grads / total * 100 if total else 0.0
    lines = [f"## F21 fresh-window replication (net SOL flow, first 300s of observation)",
             f"joined mints: {joined} | baseline grad: {grads}/{total} = {base:.3f}%"]
    lines.append(f"{'bucket':12} {'n':>7} {'grads':>6} {'rate':>8} {'lift':>7}")
    for name, pred in F21_BUCKETS:
        sub = [g for v, g in rows if pred(v)]
        n = len(sub)
        ng = sum(sub)
        rate = ng / n * 100 if n else 0.0
        lift = rate / base if base else 0.0
        lines.append(f"{name:12} {n:>7} {ng:>6} {rate:>7.3f}% {lift:>6.2f}x")
    return lines


F50_BUCKETS = [("1", 1, 1), ("2-4", 2, 4), ("5-9", 5, 9), ("10-99", 10, 99), ("100+", 100, 10**9)]


def f50(outcomes):
    fresh = [o for o in outcomes if (o.get("created_at") or 0) >= CUT]
    per_creator: dict[str, list] = {}
    for o in fresh:
        per_creator.setdefault(o.get("creator") or "?", []).append(o)
    total = len(fresh)
    grads = sum(1 for o in fresh if o.get("graduated"))
    base = grads / total * 100 if total else 0.0

    def rate(sub, key):
        return sum(1 for o in sub if key(o)) / len(sub) * 100 if sub else 0.0

    def is_dead(o):
        pats = o.get("patterns") or []
        return any("dead" in p for p in pats)

    def is_strong(o):
        pats = o.get("patterns") or []
        return any("strong_buying" in p for p in pats)

    lines = ["", "## F50 fresh-window replication (in-window mints-per-creator dose-response)",
             f"fresh resolved outcomes: {total} | creators: {len(per_creator)} | "
             f"baseline grad: {base:.3f}%"]
    lines.append(f"{'mints/creator':13} {'creators':>8} {'mints':>7} {'grad':>9} {'dead':>9} "
                 f"{'strong':>9} {'med maxSOL':>10}")
    for name, lo, hi in F50_BUCKETS:
        creators = [c for c, m in per_creator.items() if lo <= len(m) <= hi]
        mints = [o for c in creators for o in per_creator[c]]
        if not mints:
            continue
        g = rate(mints, lambda o: o.get("graduated"))
        d = rate(mints, is_dead)
        s = rate(mints, is_strong)
        med = statistics.median([o.get("max_sol_raised") or 0.0 for o in mints])
        lines.append(f"{name:13} {len(creators):>8} {len(mints):>7} {g:>8.3f}% {d:>8.1f}% "
                     f"{s:>8.1f}% {med:>10.4f}")
    return lines


def main():
    trajs = load_fresh_trajectories()
    outcomes = []
    with OUTCOMES.open(errors="replace") as f:
        for line in f:
            try:
                outcomes.append(json.loads(line))
            except Exception:
                continue
    lines = [f"# F21+F50 fresh-window replication — {datetime.now(timezone.utc).isoformat(timespec='seconds')}",
             f"window: ts/created_at >= {datetime.fromtimestamp(CUT, tz=timezone.utc).isoformat()}", ""]
    lines += f21(trajs, outcomes)
    lines += f50(outcomes)
    text = "\n".join(lines)
    OUT.write_text(text + "\n")
    print(text)


if __name__ == "__main__":
    main()