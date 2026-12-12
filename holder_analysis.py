#!/usr/bin/env python3
"""R4 dataset health + joinability analyzer.

Reads data/holder_snapshots.jsonl (launch-time holder distribution captured by
pumpfun_scanner.py) and reports:

  * capture volume/rate and field coverage (supply / dev_share / top10_share)
  * dev_share distribution across launches (the primary concentration signal)
  * joinability with data/launch_outcomes.jsonl (graduated vs not) — the
    early indicator for the future concentration→outcome study

This is MONITORING, not validation: no strict-bar claims are made here. Any
scoring decision needs n>=30 per cell, lift >2x/<0.5x, and a
Bonferroni-corrected exact binomial test on this joined corpus
(research/PATTERN_INDEX.md §Method).

Usage:
    ./venv/bin/python holder_analysis.py            # human report
    ./venv/bin/python holder_analysis.py --json     # machine-readable

Read-only w.r.t. market data (AGENTS.md §8).
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from collections import Counter
from pathlib import Path

DEFAULT_SNAPSHOTS = Path("data/holder_snapshots.jsonl")
DEFAULT_OUTCOMES = Path("data/launch_outcomes.jsonl")


def load_jsonl(path: Path) -> list[dict]:
    """Parse a JSONL file, skipping malformed lines (fail-open)."""
    rows: list[dict] = []
    if not path.exists():
        return rows
    with path.open() as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(obj, dict):
                rows.append(obj)
    return rows


def pct(n: int, d: int) -> str:
    return f"{100.0 * n / d:.1f}%" if d else "n/a"


def analyze(snap_rows: list[dict], outcome_rows: list[dict]) -> dict:
    outcomes = {}
    for r in outcome_rows:
        m = r.get("mint")
        if isinstance(m, str) and m:
            outcomes[m] = r  # last write wins

    phases = Counter(r.get("phase") for r in snap_rows)
    mints: set[str] = set()
    ts: list[float] = []
    for r in snap_rows:
        m = r.get("mint")
        if isinstance(m, str):
            mints.add(m)
        v = r.get("ts")
        if isinstance(v, (int, float)):
            ts.append(float(v))
    span_h = (max(ts) - min(ts)) / 3600.0 if len(ts) >= 2 else 0.0

    n = len(snap_rows)
    have_supply = sum(1 for r in snap_rows if r.get("supply") is not None)
    have_dev = [r for r in snap_rows if r.get("dev_share") is not None]
    have_top10 = sum(1 for r in snap_rows if r.get("top10_share") is not None)

    dev_shares = [r["dev_share"] for r in have_dev]
    dev_stats = {
        "n": len(dev_shares),
        "zero": sum(1 for x in dev_shares if x == 0),
        "gt_1pct": sum(1 for x in dev_shares if x > 0.01),
        "gt_3pct": sum(1 for x in dev_shares if x > 0.03),
        "gt_5pct": sum(1 for x in dev_shares if x > 0.05),
        "gt_10pct": sum(1 for x in dev_shares if x > 0.10),
        "median": statistics.median(dev_shares) if dev_shares else None,
        "max": max(dev_shares) if dev_shares else None,
    }

    # joinability: snapshot mints that already have an outcome row
    joined_mints: set[str] = set()
    for r in snap_rows:
        m = r.get("mint")
        if isinstance(m, str) and m in outcomes:
            joined_mints.add(m)
    grad = sum(1 for m in joined_mints if outcomes[m].get("graduated") is True)
    # dev_share (one row per mint+phase) by outcome — early indicator only
    by_outcome: dict[str, list[float]] = {"graduated": [], "not_graduated": []}
    seen_key: set[tuple[str, str]] = set()
    for r in snap_rows:
        m = r.get("mint")
        ph = r.get("phase")
        ds = r.get("dev_share")
        if (isinstance(m, str) and isinstance(ph, str)
                and isinstance(ds, (int, float)) and m in outcomes):
            key = (m, ph)
            if key not in seen_key:
                seen_key.add(key)
                bucket = "graduated" if outcomes[m].get("graduated") else "not_graduated"
                by_outcome[bucket].append(float(ds))

    return {
        "snapshots": n,
        "unique_mints": len(mints),
        "phases": dict(phases),
        "span_hours": round(span_h, 2),
        "rows_per_hour": round(n / span_h, 1) if span_h > 0 else None,
        "coverage": {
            "supply": pct(have_supply, n),
            "dev_share": pct(len(have_dev), n),
            "top10_share": pct(have_top10, n),
        },
        "dev_share_stats": dev_stats,
        "joined": {
            "snapshot_mints_with_outcome": len(joined_mints),
            "join_rate": pct(len(joined_mints), len(mints)),
            "graduated": grad,
            "grad_rate_joined": pct(grad, len(joined_mints)),
            "dev_share_median_graduated": (
                statistics.median(by_outcome["graduated"])
                if by_outcome["graduated"] else None),
            "dev_share_median_not_graduated": (
                statistics.median(by_outcome["not_graduated"])
                if by_outcome["not_graduated"] else None),
        },
        "strict_bar_ready": len(joined_mints) >= 60,  # ~30 per outcome cell
    }


def report(a: dict) -> str:
    lines = [
        "=== R4 holder-snapshot dataset health ===",
        f"snapshots: {a['snapshots']} rows / {a['unique_mints']} mints "
        f"(phases: {a['phases']})",
        f"span: {a['span_hours']}h -> {a['rows_per_hour']} rows/h",
        f"coverage: supply {a['coverage']['supply']}, "
        f"dev_share {a['coverage']['dev_share']}, "
        f"top10_share {a['coverage']['top10_share']} (opportunistic)",
    ]
    d = a["dev_share_stats"]
    if d["n"]:
        lines.append(
            f"dev_share (n={d['n']}): zero {d['zero']}, >1% {d['gt_1pct']}, "
            f">3% {d['gt_3pct']}, >5% {d['gt_5pct']}, >10% {d['gt_10pct']}, "
            f"median {d['median']:.4f}, max {d['max']:.4f}"
        )
    else:
        lines.append("dev_share: no captured values yet")
    j = a["joined"]
    lines.append(
        f"joined with outcomes: {j['snapshot_mints_with_outcome']}/{a['unique_mints']} mints "
        f"({j['join_rate']}), graduated {j['graduated']} ({j['grad_rate_joined']})"
    )
    lines.append(
        f"dev_share median — graduated: {j['dev_share_median_graduated']}, "
        f"not graduated: {j['dev_share_median_not_graduated']} "
        "(early indicator, NOT a validation result)"
    )
    lines.append(
        "strict-bar readiness: "
        + ("YES — enough joined mints for cell-level tests"
           if a["strict_bar_ready"] else
           "NO — keep accumulating (need ~60 joined mints for 2x30 cells)")
    )
    return "\n".join(lines)


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--snapshots", default=str(DEFAULT_SNAPSHOTS))
    p.add_argument("--outcomes", default=str(DEFAULT_OUTCOMES))
    p.add_argument("--json", action="store_true", help="machine-readable output")
    args = p.parse_args()

    snap_rows = load_jsonl(Path(args.snapshots))
    outcome_rows = load_jsonl(Path(args.outcomes))
    if not snap_rows:
        print(f"no snapshot rows in {args.snapshots}", file=sys.stderr)
        return 1
    result = analyze(snap_rows, outcome_rows)
    if args.json:
        print(json.dumps(result, indent=1))
    else:
        print(report(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())