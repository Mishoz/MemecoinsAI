#!/usr/bin/env python3
"""R4 strict-bar study: launch-time holder concentration -> graduation outcome.

PRE-REGISTERED DESIGN (fixed 2026-12-12, before any strict-bar claim):

  Population   Mints with BOTH (a) an "initial"-phase holder snapshot (earliest
               ts per mint, taken at t~0-5s by pumpfun_scanner via
               holder_capture.py) and (b) a resolved row in
               data/launch_outcomes.jsonl (tracker resolves ~30 min after
               launch). Join key: mint.
  Exposure     dev_share at snapshot time = creator wallet's direct SPL token
               balance / total supply. Captured BEFORE any outcome is known,
               so exposure provably precedes outcome (no look-ahead).
  Cells        C0: dev_share == 0
               C1: 0 < dev_share <= 1%
               C2: 1% < dev_share <= 5%
               C3: dev_share > 5%
  Outcome      graduated (bool).
  Baseline     pooled graduation rate of the joined population.
  Statistic    per cell: n, k grads, rate, lift = rate/base, one-sided exact
               binomial p (scipy binomtest; "greater" if cell rate > base,
               "less" if below), Bonferroni-corrected p_corr = min(1, p * 4).

  STRICT-BAR GATES (research/PATTERN_INDEX.md section 1) — a cell is a
  survivor ONLY if ALL THREE hold:
    1. n >= 30
    2. lift > 2x or < 0.5x vs baseline
    3. p_corr < 0.05
  Cells passing gates 1+2 but failing 3 are reported as NEAR-MISS
  (hypothesis-generating, explicitly NOT claims).

  Re-run protocol: re-run as the dataset grows (daily is enough). Claims only
  when gates are cleared on that run; every run is appended to
  research/holder_study_log.md via --append-log.

CAVEATS (always printed):
  - dev_share sees the creator wallet's DIRECT token accounts only; bot/PDA
    buys are invisible, so true dev-side holding is under-measured.
  - Small-n pools: a handful of graduation events drives everything; one
    reclassified outcome can move p materially.
  - Flow confound: graduates in the early pool raised 57-79 SOL, inside the
    F21 >=60-SOL band (79% grad). dev_share may proxy for funded dev
    marketing rather than acting independently. Not separable at small k.
  - Identification != profit. Per F70 precedent and the program's converged
    -EV verdict on buying launches, even a strict-bar survivor here would be
    an identification/avoidance input only — never a trade action
    (AGENTS.md section 8).
  - top10_share coverage is ~0% (getTokenLargestAccounts rate-limited), so
    top-10 concentration is NOT testable by this study yet.

Usage:
    ./venv/bin/python holder_study.py               # human-readable run
    ./venv/bin/python holder_study.py --json        # machine-readable
    ./venv/bin/python holder_study.py --append-log  # + verdict entry to
                                                     # research/holder_study_log.md
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from pathlib import Path
from typing import Callable, Optional

ROOT = Path(__file__).resolve().parent
SNAPSHOT_FILE = ROOT / "data" / "holder_snapshots.jsonl"
OUTCOME_FILE = ROOT / "data" / "launch_outcomes.jsonl"
LOG_FILE = ROOT / "research" / "holder_study_log.md"

CELLS: list[tuple[str, Callable[[float], bool]]] = [
    ("C0 dev_share==0", lambda d: d == 0.0),
    ("C1 (0,1%]", lambda d: 0.0 < d <= 0.01),
    ("C2 (1%,5%]", lambda d: 0.01 < d <= 0.05),
    ("C3 >5%", lambda d: d > 0.05),
]
N_CELLS = len(CELLS)
ALPHA = 0.05
MIN_CELL_N = 30


# --------------------------------------------------------------------------- #
# loading
# --------------------------------------------------------------------------- #
def load_initial_snapshots(path: Path) -> dict[str, dict]:
    """Earliest 'initial'-phase snapshot per mint."""
    initial: dict[str, dict] = {}
    if not path.exists():
        return initial
    with open(path) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                s = json.loads(line)
            except Exception:
                continue
            if not isinstance(s, dict) or s.get("phase") != "initial":
                continue
            mint = s.get("mint")
            ts = s.get("ts")
            if not isinstance(mint, str) or not isinstance(ts, (int, float)):
                continue
            cur = initial.get(mint)
            if cur is None or ts < cur["ts"]:  # type: ignore[operator]
                initial[mint] = s
    return initial


def load_outcomes(path: Path) -> dict[str, bool]:
    """mint -> graduated. File verified unique-per-mint; last wins defensively."""
    out: dict[str, bool] = {}
    if not path.exists():
        return out
    with open(path) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
            except Exception:
                continue
            if not isinstance(r, dict):
                continue
            mint = r.get("mint")
            if isinstance(mint, str):
                out[mint] = bool(r.get("graduated"))
    return out


def load_sol_raised(path: Path) -> dict[str, float]:
    """mint -> max_sol_raised (for the flow-stratified descriptives)."""
    out: dict[str, float] = {}
    if not path.exists():
        return out
    with open(path) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
            except Exception:
                continue
            if not isinstance(r, dict):
                continue
            mint = r.get("mint")
            sol = r.get("max_sol_raised")
            if isinstance(mint, str) and isinstance(sol, (int, float)):
                out[mint] = float(sol)
    return out


# --------------------------------------------------------------------------- #
# stats
# --------------------------------------------------------------------------- #
def binom_one_sided(k: int, n: int, p0: float, greater: bool) -> float:
    """One-sided exact binomial p; scipy when available, normal-approx fallback
    (same convention as f58_replicate.py)."""
    if n == 0 or p0 <= 0.0:
        return 1.0
    try:
        import importlib
        binomtest = importlib.import_module("scipy.stats").binomtest
        alt = "greater" if greater else "less"
        return float(binomtest(k, n, p0, alternative=alt).pvalue)
    except Exception:
        import math
        mu, var = n * p0, n * p0 * (1.0 - p0)
        sd = math.sqrt(var)
        if sd == 0:
            return 1.0
        if greater:
            z = (k - 0.5 - mu) / sd
            return 0.5 * math.erfc(z / math.sqrt(2.0))
        z = (k + 0.5 - mu) / sd
        return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))


def analyze(initial: dict[str, dict], outcomes: dict[str, bool],
            sol_raised: Optional[dict[str, float]] = None) -> dict:
    if sol_raised is None:
        sol_raised = {}
    joined: list[tuple[float, bool]] = []  # (dev_share, graduated)
    pending = 0
    missing_exposure = 0
    for mint, s in initial.items():
        if mint not in outcomes:
            pending += 1
            continue
        d = s.get("dev_share")
        if not isinstance(d, (int, float)):
            missing_exposure += 1
            continue
        joined.append((float(d), outcomes[mint]))

    n_joined = len(joined)
    k_total = sum(1 for _, g in joined if g)
    base = (k_total / n_joined) if n_joined else 0.0

    cells_out: list[dict] = []
    survivors: list[str] = []
    near_miss: list[str] = []
    for name, pred in CELLS:
        cell = [(d, g) for d, g in joined if pred(d)]
        n = len(cell)
        k = sum(1 for _, g in cell if g)
        rate = (k / n) if n else 0.0
        lift = (rate / base) if (n and base > 0) else None
        if n and base > 0:
            p = binom_one_sided(k, n, base, greater=(rate > base))
            p_corr = min(1.0, p * N_CELLS)
        else:
            p, p_corr = 1.0, 1.0
        gate1 = n >= MIN_CELL_N
        gate2 = lift is not None and (lift > 2.0 or lift < 0.5)
        gate3 = p_corr < ALPHA
        verdict = "survivor" if (gate1 and gate2 and gate3) else (
            "near-miss" if (gate1 and gate2) else "no")
        if verdict == "survivor":
            survivors.append(name)
        elif verdict == "near-miss":
            near_miss.append(name)
        cells_out.append({
            "cell": name, "n": n, "k": k, "rate_pct": round(rate * 100, 3),
            "lift": (round(lift, 3) if lift is not None else None),
            "p_one_sided": p, "p_corr": p_corr,
            "gates": {"n30": gate1, "lift2x": gate2, "binom": gate3},
            "verdict": verdict,
        })

    # exploratory sub-buckets of C3 — descriptive only, no claims
    sub: list[dict] = []
    for thr in (0.05, 0.10, 0.20):
        cell = [(d, g) for d, g in joined if d > thr]
        n = len(cell)
        k = sum(1 for _, g in cell if g)
        sub.append({"threshold": f">{thr * 100:.0f}%", "n": n, "k": k,
                    "rate_pct": round((k / n * 100) if n else 0.0, 3)})

    # flow-stratified descriptives (EXPLORATORY, NOT claims): does dev_share>5%
    # predict graduation WITHIN the high-flow stratum (>=50 SOL, F21-band proxy)?
    # Added 2026-12-12 after observing rho(dev_share, max_sol)=0.718 — the C3
    # "survivor" may be a flow proxy. Descriptive only; no gates, no claims.
    strat: dict[str, dict[str, dict]] = {}
    missing_sol = 0
    for mint, s in initial.items():
        if mint not in outcomes:
            continue
        d = s.get("dev_share")
        if not isinstance(d, (int, float)):
            continue
        sol = sol_raised.get(mint)
        if not isinstance(sol, (int, float)):
            missing_sol += 1
            continue
        band = "sol>=50" if sol >= 50.0 else "sol<50"
        grp = "dev>5%" if d > 0.05 else "dev<=5%"
        cell = strat.setdefault(band, {}).setdefault(grp, {"n": 0, "k": 0})
        cell["n"] += 1
        if outcomes[mint]:
            cell["k"] += 1

    grads = [d for d, g in joined if g]
    nongrads = [d for d, g in joined if not g]
    return {
        "ts": time.time(),
        "snapshot_mints": len(initial),
        "joined": n_joined,
        "pending_outcome": pending,
        "missing_exposure": missing_exposure,
        "graduates_total": k_total,
        "base_rate_pct": round(base * 100, 3),
        "cells": cells_out,
        "survivors": survivors,
        "near_miss": near_miss,
        "exploratory_c3": sub,
        "stratified": strat,
        "missing_sol": missing_sol,
        "median_dev_share_graduated": (round(statistics.median(grads), 5)
                                       if grads else None),
        "median_dev_share_not_graduated": (round(statistics.median(nongrads), 5)
                                           if nongrads else None),
    }


# --------------------------------------------------------------------------- #
# output
# --------------------------------------------------------------------------- #
def render(res: dict) -> str:
    lines = [
        f"R4 holder study — run {time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(res['ts']))}",
        f"  snapshot mints: {res['snapshot_mints']} | joined: {res['joined']}"
        f" | pending outcome: {res['pending_outcome']}"
        f" | missing exposure: {res['missing_exposure']}",
        f"  graduates: {res['graduates_total']} | base rate: {res['base_rate_pct']}%",
        f"  median dev_share: graduated={res['median_dev_share_graduated']}"
        f" vs not={res['median_dev_share_not_graduated']}",
        "",
        f"  {'cell':<16} {'n':>5} {'k':>3} {'rate%':>7} {'lift':>7} {'p_corr':>9}  verdict",
    ]
    for c in res["cells"]:
        lift = f"{c['lift']}x" if c["lift"] is not None else "-"
        lines.append(
            f"  {c['cell']:<16} {c['n']:>5} {c['k']:>3} {c['rate_pct']:>7.2f}"
            f" {lift:>7} {c['p_corr']:>9.4f}  {c['verdict']}")
    lines.append("")
    lines.append("  exploratory (descriptive, NOT claims): " +
                 ", ".join(f"{s['threshold']} n={s['n']} k={s['k']} ({s['rate_pct']}%)"
                           for s in res["exploratory_c3"]))
    lines.append("")
    lines.append("  flow-stratified descriptives (exploratory, NOT claims):")
    for band in ("sol>=50", "sol<50"):
        parts = []
        for grp in ("dev>5%", "dev<=5%"):
            c = res.get("stratified", {}).get(band, {}).get(grp)
            if c:
                rate = (c["k"] / c["n"] * 100) if c["n"] else 0.0
                parts.append(f"{grp}: {c['k']}/{c['n']} ({rate:.1f}%)")
        lines.append(f"    {band}: " + (" | ".join(parts) if parts else "no data"))
    lines.append(f"    (missing max_sol: {res.get('missing_sol', 0)})")
    lines.append("")
    if res["survivors"]:
        lines.append(f"  VERDICT: strict-bar survivor(s): {', '.join(res['survivors'])}")
    elif res["near_miss"]:
        lines.append(f"  VERDICT: no strict-bar survivor. Near-miss (hypothesis-"
                     f"generating only): {', '.join(res['near_miss'])}")
    else:
        lines.append("  VERDICT: no strict-bar survivor; no near-miss cells.")
    lines.append("  Caveats: creator-wallet direct holdings only (bot/PDA invisible);"
                 " small-k sensitivity; F21 flow-band confound possible;"
                 " identification != profit (-EV verdict unchanged); top10 not testable.")
    return "\n".join(lines)


def append_log(res: dict, path: Path) -> None:
    if not path.exists():
        path.write_text(
            "# R4 holder study — run log\n\n"
            "Pre-registered design + gates: holder_study.py docstring and\n"
            "research/PATTERN_INDEX.md section 1. Claims only on gate-clearing runs.\n")
    stamp = time.strftime("%Y-%m-%dT%H:%M:%S%z", time.localtime(res["ts"]))
    entry = [f"\n## Run {stamp}\n"]
    entry.append(f"- joined {res['joined']} mints (pending {res['pending_outcome']}),"
                 f" {res['graduates_total']} graduates, base {res['base_rate_pct']}%")
    entry.append(f"- median dev_share: graduated {res['median_dev_share_graduated']}"
                 f" vs not {res['median_dev_share_not_graduated']}")
    for c in res["cells"]:
        lift = f"{c['lift']}x" if c["lift"] is not None else "-"
        entry.append(f"- {c['cell']}: n={c['n']} k={c['k']} rate={c['rate_pct']}%"
                     f" lift={lift} p_corr={round(c['p_corr'], 4)} -> {c['verdict']}")
    for band in ("sol>=50", "sol<50"):
        parts = []
        for grp in ("dev>5%", "dev<=5%"):
            c = res.get("stratified", {}).get(band, {}).get(grp)
            if c:
                rate = (c["k"] / c["n"] * 100) if c["n"] else 0.0
                parts.append(f"{grp} {c['k']}/{c['n']} ({rate:.1f}%)")
        entry.append(f"- strat {band}: " + (" | ".join(parts) if parts else "no data"))
    if res["survivors"]:
        entry.append(f"- VERDICT: survivor(s): {', '.join(res['survivors'])}")
    elif res["near_miss"]:
        entry.append(f"- VERDICT: none. Near-miss (NOT claims):"
                     f" {', '.join(res['near_miss'])}")
    else:
        entry.append("- VERDICT: none.")
    with open(path, "a") as f:
        f.write("\n".join(entry) + "\n")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    ap.add_argument("--append-log", action="store_true",
                    help="append verdict entry to research/holder_study_log.md")
    args = ap.parse_args()

    initial = load_initial_snapshots(SNAPSHOT_FILE)
    outcomes = load_outcomes(OUTCOME_FILE)
    sol = load_sol_raised(OUTCOME_FILE)
    if not initial:
        print("no initial-phase snapshots found — nothing to study", file=sys.stderr)
        return 1
    res = analyze(initial, outcomes, sol)

    if args.json:
        print(json.dumps(res, indent=1))
    else:
        print(render(res))
    if args.append_log:
        append_log(res, LOG_FILE)
        print(f"\nappended to {LOG_FILE}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())