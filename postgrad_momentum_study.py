#!/usr/bin/env python3
"""Post-graduation momentum study — CLEAN (leakage-free) redesign.

WHY THIS FILE WAS REWRITTEN (2026-12-12):
  The first pre-registered version used outcome_label in {sustained, major_pump}
  as the offensive winner set and reported strict-bar "survivors" (4-5x lift).
  That result was LABEL LEAKAGE, not edge: outcome_label is the corpus author's
  trajectory classification and is built from the SAME early price path as the
  m5 feature. Evidence: `dead` and `slow_bleed` tokens have 0.000 fraction with
  m5>=1.5 (a token that pumps >=50% in 5 min can never be labelled dead/slow-
  bleed), and major_pump tokens have median m5=2.6. m5 mechanically encoded the
  label. corr(m5, price_change_1h_pct)=0.025 ~ 0 confirms the label path and the
  realized 1h return are different things. This rewrite uses a CLEAN future-
  return outcome that cannot leak from the 5-min exposure.

PRE-REGISTERED DESIGN (clean, fixed 2026-12-12):

  Motivation  Launch-buying is converged -EV (8 confirmations). The remaining
              launch-ADJACENT offensive hypothesis is POST-graduation momentum:
              buy graduates showing strength in the first minutes after migration,
              bet the move continues. Strict-bar test of that hypothesis. It is a
              HYPOTHESIS TEST, not a proven edge.
  Population  Mints in data/external/pumpfun_corpus/postgard_outcomes.parquet with
              a valid graduation price and a 5m price. Graduates only.
  Decision    t = 5 min AFTER graduation. Entry proxy = price_at_5m_usd.
  Exposure    m5 = price_at_5m_usd / price_at_grad_usd (early momentum, known at
              decision time). No 24h aggregates (future-relative -> leakage).
  Outcome     CLEAN + leakage-free: trade return from the 5m entry to the 30m
              snapshot. ret30 = price_at_30m_usd / price_at_5m_usd - 1.
              POSITIVE = ret30 > 0 (the trade is green by 30 min). 30m is the
              latest clean snapshot before the -90%+ dump horizon; longer holds
              (1h/24h) are strictly worse, so this is the generous case.
              NOTE: peak_price is NOT used as an exit — peak_price_at shows peaks
              often land in the first 1-2 min, i.e. BEFORE a 5m entry, so
              "sell at peak" is unattainable and would be lookahead.
  Cells       C0: m5 < 1.0   (no/under pump)
              C1: 1.0 <= m5 < 1.5 (mild)
              C2: 1.5 <= m5 < 2.0 (pump)
              C3: m5 >= 2.0  (strong pump)
  Statistics  per cell: n, win_rate = P(ret30>0), lift vs pooled baseline win
              rate, one-sided exact binomial p (Bonferroni x4), plus the
              return-aware descriptives median ret30 and mean ret30.

  STRICT-BAR GATES (research/PATTERN_INDEX.md section 1) — survivor ONLY if ALL:
    1. n >= 30
    2. win_rate lift > 2x or < 0.5x vs baseline
    3. p_corr < 0.05
    4. OFFENSIVE viability: median ret30 > 0 (the typical trade is green)
  A cell clearing 1-3 but failing 4 is a STATISTICAL survivor but NOT offensive
  (win-rate edge with negative typical return = not tradable). Near-miss = 1+2
  without 3. Every run appended to research/postgrad_momentum_log.md.

CAVEATS (always printed):
  - Snapshot prices ignore slippage/liquidity/fees; a real 5m entry after a pump
    faces worse fills than price_at_5m suggests.
  - Historical corpus ends ~Aug 2026; regime (fee structure, meta) may have moved.
  - ret30 is a 30-min horizon; the dominant post-grad pattern is a first-minutes
    pump then a -90%+ dump, so 30m is already the flattering exit.
  - Identification != profit. Per the converged -EV verdict and AGENTS.md section
    8, even a strict-bar survivor is a research input only — never a trade action.

Usage:
    ./venv/bin/python postgrad_momentum_study.py               # human-readable
    ./venv/bin/python postgrad_momentum_study.py --json        # machine-readable
    ./venv/bin/python postgrad_momentum_study.py --append-log  # + log verdict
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
CORPUS = ROOT / "data" / "external" / "pumpfun_corpus"
POSTGARD = CORPUS / "postgard_outcomes.parquet"
LOG_FILE = ROOT / "research" / "postgrad_momentum_log.md"

# Each row: {m5, ret30}
CELLS: list[tuple[str, Callable[[dict], bool]]] = [
    ("C0 m5<1.0 (no pump)", lambda r: r["m5"] < 1.0),
    ("C1 1.0<=m5<1.5 (mild)", lambda r: 1.0 <= r["m5"] < 1.5),
    ("C2 1.5<=m5<2.0 (pump)", lambda r: 1.5 <= r["m5"] < 2.0),
    ("C3 m5>=2.0 (strong pump)", lambda r: r["m5"] >= 2.0),
]
N_CELLS = len(CELLS)
ALPHA = 0.05
MIN_CELL_N = 30


def load_rows() -> tuple[list[dict], dict]:
    import pyarrow.parquet as pq
    pg = pq.read_table(POSTGARD).to_pylist()
    rows: list[dict] = []
    meta = {"postgard": len(pg), "joined": 0, "missing_grad": 0,
            "missing_5m": 0, "missing_30m": 0}

    def num(x):
        return x if isinstance(x, (int, float)) else None

    for p in pg:
        g = num(p.get("price_at_grad_usd"))
        p5 = num(p.get("price_at_5m_usd"))
        p30 = num(p.get("price_at_30m_usd"))
        if not g or g <= 0:
            meta["missing_grad"] += 1
            continue
        if not p5 or p5 <= 0:
            meta["missing_5m"] += 1
            continue
        if not p30 or p30 <= 0:
            meta["missing_30m"] += 1
            continue
        rows.append({
            "m5": p5 / g,
            "ret30": p30 / p5 - 1.0,
        })
        meta["joined"] += 1
    return rows, meta


def binom_one_sided(k: int, n: int, p0: float, greater: bool) -> float:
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


def analyze(rows: list[dict], meta: dict) -> dict:
    n_joined = len(rows)
    k_total = sum(1 for r in rows if r["ret30"] > 0)
    base = (k_total / n_joined) if n_joined else 0.0

    cells_out = []
    survivors, near_miss, stat_only = [], [], []
    for name, pred in CELLS:
        cell = [r for r in rows if pred(r)]
        n = len(cell)
        k = sum(1 for r in cell if r["ret30"] > 0)
        rate = (k / n) if n else 0.0
        lift = (rate / base) if (n and base > 0) else None
        rets = [r["ret30"] for r in cell]
        med = statistics.median(rets) if rets else None
        mean = statistics.mean(rets) if rets else None
        if n and base > 0:
            p = binom_one_sided(k, n, base, greater=(rate > base))
            p_corr = min(1.0, p * N_CELLS)
        else:
            p, p_corr = 1.0, 1.0
        gate1 = n >= MIN_CELL_N
        gate2 = lift is not None and (lift > 2.0 or lift < 0.5)
        gate3 = p_corr < ALPHA
        gate4 = med is not None and med > 0  # offensive viability
        if gate1 and gate2 and gate3 and gate4:
            verdict = "survivor"
            survivors.append(name)
        elif gate1 and gate2 and gate3:
            verdict = "stat-only (not offensive)"
            stat_only.append(name)
        elif gate1 and gate2:
            verdict = "near-miss"
            near_miss.append(name)
        else:
            verdict = "no"
        cells_out.append({
            "cell": name, "n": n, "k": k,
            "win_rate_pct": round(rate * 100, 2),
            "lift": (round(lift, 3) if lift is not None else None),
            "p_corr": round(p_corr, 4),
            "median_ret30_pct": (round(med * 100, 2) if med is not None else None),
            "mean_ret30_pct": (round(mean * 100, 2) if mean is not None else None),
            "gates": {"n30": gate1, "lift2x": gate2, "binom": gate3, "median_pos": gate4},
            "verdict": verdict,
        })

    return {
        "ts": time.time(),
        "postgard_rows": meta["postgard"],
        "joined": n_joined,
        "missing": {k: meta[k] for k in ("missing_grad", "missing_5m", "missing_30m")},
        "winners_total": k_total,
        "base_win_rate_pct": round(base * 100, 2),
        "cells": cells_out,
        "survivors": survivors,
        "stat_only": stat_only,
        "near_miss": near_miss,
    }


def render(res: dict) -> str:
    lines = [
        f"Post-grad momentum study (CLEAN ret30 outcome) — run "
        f"{time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(res['ts']))}",
        f"  postgard rows: {res['postgard_rows']} | joined: {res['joined']}"
        f" | missing: {res['missing']}",
        f"  baseline P(ret30>0): {res['base_win_rate_pct']}%"
        f" ({res['winners_total']}/{res['joined']})",
        "",
        f"  {'cell':<26} {'n':>5} {'win%':>6} {'lift':>6} {'p_corr':>8}"
        f" {'med30%':>8} {'mean30%':>9}  verdict",
    ]
    for c in res["cells"]:
        lift = f"{c['lift']}x" if c["lift"] is not None else "-"
        med = c["median_ret30_pct"]
        mean = c["mean_ret30_pct"]
        lines.append(
            f"  {c['cell']:<26} {c['n']:>5} {c['win_rate_pct']:>6.1f} {lift:>6}"
            f" {c['p_corr']:>8.4f} {med if med is not None else 0:>8.1f}"
            f" {mean if mean is not None else 0:>9.1f}  {c['verdict']}")
    lines.append("")
    if res["survivors"]:
        lines.append(f"  VERDICT: offensive survivor(s): {', '.join(res['survivors'])}")
    elif res["stat_only"]:
        lines.append(f"  VERDICT: statistical survivor but NOT offensive (negative"
                     f" median return): {', '.join(res['stat_only'])}")
    elif res["near_miss"]:
        lines.append(f"  VERDICT: none. Near-miss (NOT claims): {', '.join(res['near_miss'])}")
    else:
        lines.append("  VERDICT: no survivor, no near-miss — post-grad momentum not"
                     " supported (buy-after-pump loses to the median).")
    lines.append("  Caveats: snapshot px ignore slippage/fees; historical corpus;"
                 " 30m is the flattering exit (1h/24h dump harder); peak NOT used"
                 " (unattainable/lookahead); identification != profit (AGENTS.md §8).")
    return "\n".join(lines)


def append_log(res: dict, path: Path) -> None:
    if not path.exists():
        path.write_text(
            "# Post-graduation momentum study — run log\n\n"
            "CLEAN redesign (leakage-free ret30 outcome); the label-based first cut was\n"
            "invalid (outcome_label encodes the early price path). Pre-registered design\n"
            "+ gates: postgrad_momentum_study.py docstring. OFFENSIVE hypothesis test\n"
            "(post-migration momentum) — NOT a launch buy. Claims only on gate clears.\n")
    stamp = time.strftime("%Y-%m-%dT%H:%M:%S%z", time.localtime(res["ts"]))
    entry = [f"\n## Run {stamp}\n"]
    entry.append(f"- joined {res['joined']} graduates, baseline P(ret30>0)="
                 f"{res['base_win_rate_pct']}%")
    for c in res["cells"]:
        lift = f"{c['lift']}x" if c["lift"] is not None else "-"
        entry.append(f"- {c['cell']}: n={c['n']} win={c['win_rate_pct']}%"
                     f" lift={lift} p_corr={c['p_corr']}"
                     f" med30={c['median_ret30_pct']}% mean30={c['mean_ret30_pct']}%"
                     f" -> {c['verdict']}")
    if res["survivors"]:
        entry.append(f"- VERDICT: offensive survivor(s): {', '.join(res['survivors'])}")
    elif res["stat_only"]:
        entry.append(f"- VERDICT: stat-only (not offensive): {', '.join(res['stat_only'])}")
    elif res["near_miss"]:
        entry.append(f"- VERDICT: none. Near-miss (NOT claims): {', '.join(res['near_miss'])}")
    else:
        entry.append("- VERDICT: none — post-grad momentum not supported.")
    with open(path, "a") as f:
        f.write("\n".join(entry) + "\n")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--append-log", action="store_true")
    args = ap.parse_args()

    if not POSTGARD.exists():
        print("corpus parquet not found — nothing to study", file=sys.stderr)
        return 1
    rows, meta = load_rows()
    if not rows:
        print("no joinable rows — nothing to study", file=sys.stderr)
        return 1
    res = analyze(rows, meta)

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