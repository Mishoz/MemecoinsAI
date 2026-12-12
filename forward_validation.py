#!/usr/bin/env python3
"""forward_validation.py — durable replication of the pump.fun launch-window verdict.

Why this exists: the T52 / T31-4 / T33-4 replications (research/PROGRAM_STATUS.md)
were run ad-hoc and their scripts were never kept. This tool systematizes the
core replication so it can be re-run on any cohort, including the fresh
post-2026-12-10 capture from launch_tracker.py.

Methodology (from research/edge_analysis.md + launch_tracker.py constants):
  - Labels are SOL-based (sol_raised = real bonding-curve SOL reserves; can
    fall on sells). The outcome's mcap/retrace fields are UNRELIABLE
    (edge_analysis.md 2026-12-06: reads negative / collapses near graduation)
    and are NOT used here.
  - Curve-sold fraction = (progress - 0.2069) / 0.7931  (T31 baseline seed).
  - dd50 / dd90 = max drawdown of sol_raised from its running peak, >=50% / >=90%.
    dd90 is the near-total-loss proxy; dd50 is edge_analysis's rug cut.
  - ACTIVE = max sol_raised >= 2.0 (tracker ACTIVE_SOL). DEAD = < 1.0.
  - graduate = outcome.graduated (tracker already guards both paths:
    complete=true, or MSR >= MIN_GRADUATION_SOL=10).
  - Replication targets (documented verdicts, not circular):
      R1 composition: ~75% of active launches crash >=50%; graduation <1%
      R2 early-DD avoid signal: first-5-min dd >= 60% bucket rugs far above base
      R3 high-progress candidate (the ONE unvalidated hypothesis): curve-sold
         > 0.7 at first snapshot enriches graduates ~9x (2/6, n too small);
         refined filter: curve0 > 0.7 AND no >30% dump in first 2 min.
    NOTE: edge_analysis's original hold/rug labels came from a lost ad-hoc
    script; EDGE-1 ("never crashed = hold") is partly definitional. This tool
    reports transparent cut points instead of claiming label-identical output.

Read-only: parses data files, never touches the network or places orders.

Usage:
  python3 forward_validation.py                     # full dataset
  python3 forward_validation.py --since 2026-12-10T04:33:00Z   # fresh-window cohort
  python3 forward_validation.py --json out.json     # machine-readable
"""
import argparse
import json
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent / "data"
TRAJ_FILE = DATA_DIR / "launch_trajectories.jsonl"
OUTCOME_FILE = DATA_DIR / "launch_outcomes.jsonl"

ACTIVE_SOL = 2.0
DEAD_SOL = 1.0
BASELINE_PROGRESS = 0.2069
CURVE_SPAN = 1.0 - BASELINE_PROGRESS  # 0.7931


def parse_since(s):
    if s is None:
        return None
    s = s.strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        return datetime.fromisoformat(s).timestamp()
    except ValueError:
        # bare epoch seconds
        return float(s)


def load_outcomes(path, since=None):
    """mint -> outcome row (resolved launches only). Dedup keeps last."""
    out = {}
    dupes = 0
    with open(path) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                d = json.loads(line)
            except json.JSONDecodeError:
                continue
            mint = d.get("mint")
            if not mint:
                continue
            if mint in out:
                dupes += 1
            out[mint] = d
    if since is not None:
        before = len(out)
        out = {m: d for m, d in out.items()
               if (d.get("created_at") or 0) >= since}
        dropped = before - len(out)
    else:
        dropped = 0
    return out, dupes, dropped


def load_trajectories(path, mints):
    """mint -> sorted list of snapshot rows, only for mints in `mints`."""
    tracks = defaultdict(list)
    with open(path) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                d = json.loads(line)
            except json.JSONDecodeError:
                continue
            mint = d.get("mint")
            if mint in mints:
                tracks[mint].append(d)
    for rows in tracks.values():
        rows.sort(key=lambda r: r.get("ts", 0))
    return tracks


def analyze_mint(rows):
    """Per-mint metrics from the snapshot series. All SOL-based."""
    sol = [r.get("sol_raised", 0.0) for r in rows]
    ts = [r.get("ts", 0.0) for r in rows]
    age = [r.get("age_sec", 0.0) for r in rows]
    if not sol:
        return None
    max_sol = max(sol)
    peak_idx = sol.index(max_sol)
    # max drawdown from running peak (SOL-based)
    run_peak = 0.0
    max_dd = 0.0
    early_dd_5m = 0.0   # first 300 s
    dump_2m = 0.0       # first 120 s
    for i, (t0, s0) in enumerate(zip(ts, sol)):
        if s0 > run_peak:
            run_peak = s0
        if run_peak > 0:
            dd = (run_peak - s0) / run_peak
            max_dd = max(max_dd, dd)
            if age[i] <= 300.0:
                early_dd_5m = max(early_dd_5m, dd)
            if age[i] <= 120.0:
                dump_2m = max(dump_2m, dd)
    # drawdown strictly AFTER the global peak (edge_analysis rug cut)
    dd_after_peak = 0.0
    rp = 0.0
    for i in range(peak_idx, len(sol)):
        if sol[i] > rp:
            rp = sol[i]
        if rp > 0:
            dd_after_peak = max(dd_after_peak, (rp - sol[i]) / rp)
    first = rows[0]
    progress0 = first.get("progress", 0.0)
    curve0 = (progress0 - BASELINE_PROGRESS) / CURVE_SPAN
    complete_any = any(bool(r.get("complete")) for r in rows)
    return {
        "n_snapshots": len(rows),
        "max_sol": max_sol,
        "final_sol": sol[-1],
        "dd50": max_dd >= 0.50,
        "dd90": max_dd >= 0.90,
        "max_dd": round(max_dd, 4),
        "dd_after_global_peak": round(dd_after_peak, 4),
        "early_dd_5m": round(early_dd_5m, 4),
        "dump_2m": round(dump_2m, 4),
        "progress0": progress0,
        "curve0": round(curve0, 4),
        "complete_any": complete_any,
        "first_ts": ts[0],
    }


def pct(n, d):
    return f"{100.0 * n / d:.1f}%" if d else "n/a"


def rate(subset):
    n = len(subset)
    if n == 0:
        return {"n": 0}
    dd50 = sum(1 for m in subset if m["dd50"])
    dd90 = sum(1 for m in subset if m["dd90"])
    grad = sum(1 for m in subset if m["graduated"])
    active = sum(1 for m in subset if m["max_sol"] >= ACTIVE_SOL)
    dead = sum(1 for m in subset if m["max_sol"] < DEAD_SOL)
    return {
        "n": n, "active": active, "dead": dead,
        "dd50": dd50, "dd50_rate": round(dd50 / n, 4),
        "dd90": dd90, "dd90_rate": round(dd90 / n, 4),
        "grad": grad, "grad_rate": round(grad / n, 5),
    }


def _append_log_entry(path, report, since):
    """Append a compact verdict entry to a markdown log (used by the validation daemon)."""
    from datetime import datetime as _dt
    ts = _dt.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    c = report["cohort"]
    r1a = report["R1_composition"]["active_only"]
    r1 = report["R1_composition"]["all"]
    hp = report["R3_high_progress"]["curve0_gt_0.7"]
    def p(n, d):
        return f"{100.0 * n / d:.1f}%" if d else "n/a"
    entry = (
        f"\n## {ts} — daemon forward-validation (since={since or 'all'})\n"
        f"- resolved={c['resolved_outcomes']} analyzed={c['analyzed']} | "
        f"active n={r1a.get('n', 0)} dd50={p(r1a.get('dd50', 0), r1a.get('n', 0))} "
        f"dd90={p(r1a.get('dd90', 0), r1a.get('n', 0))} "
        f"grad={p(r1a.get('grad', 0), r1a.get('n', 0))} | "
        f"all grad={p(r1.get('grad', 0), r1.get('n', 0))} "
        f"dead={p(r1.get('dead', 0), r1.get('n', 0))} | "
        f"curve0>0.7 n={hp.get('n', 0)} grad={hp.get('grad', 0)} "
        f"({p(hp.get('grad', 0), hp.get('n', 0))}) dd90={p(hp.get('dd90', 0), hp.get('n', 0))}\n"
    )
    with open(path, "a") as f:
        f.write(entry)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--since", help="ISO ts or epoch; cohort filter on outcome.created_at")
    ap.add_argument("--trajectories", default=str(TRAJ_FILE))
    ap.add_argument("--outcomes", default=str(OUTCOME_FILE))
    ap.add_argument("--json", help="write machine-readable results here")
    ap.add_argument("--log-append", help="append a compact verdict entry to this markdown log (validation daemon)")
    args = ap.parse_args()

    since = parse_since(args.since)
    outcomes, dupes, dropped = load_outcomes(args.outcomes, since)
    if not outcomes:
        print("no resolved outcomes in cohort", file=sys.stderr)
        return 1
    tracks = load_trajectories(args.trajectories, set(outcomes))

    cohort = []
    no_traj = 0
    for mint, oc in outcomes.items():
        rows = tracks.get(mint)
        if not rows:
            no_traj += 1
            continue
        met = analyze_mint(rows)
        if met is None:
            continue
        met["mint"] = mint
        met["symbol"] = oc.get("symbol") or "?"
        met["graduated"] = bool(oc.get("graduated"))
        met["created_at"] = oc.get("created_at")
        cohort.append(met)

    # ---- cohort labels (transparent definitions) ----
    for m in cohort:
        m["is_active"] = m["max_sol"] >= ACTIVE_SOL
        m["is_dead"] = m["max_sol"] < DEAD_SOL
        m["rug50"] = m["is_active"] and m["dd50"] and not m["graduated"]
        m["hold50"] = m["is_active"] and (not m["dd50"]) and not m["graduated"]

    active = [m for m in cohort if m["is_active"]]
    report = {
        "cohort": {
            "since": args.since,
            "resolved_outcomes": len(outcomes),
            "dup_outcome_rows": dupes,
            "dropped_before_since": dropped,
            "outcomes_without_trajectory": no_traj,
            "analyzed": len(cohort),
        },
        "R1_composition": {
            "all": rate(cohort),
            "active_only": rate(active),
            "verdict_check": "documented: ~75% of actives crash >=50% (dd50); graduation <1%",
        },
        "R2_early_dd": {
            "bucket_ge60": rate([m for m in active if m["early_dd_5m"] >= 0.60]),
            "bucket_lt10": rate([m for m in active if m["early_dd_5m"] < 0.10]),
            "bucket_mid": rate([m for m in active if 0.10 <= m["early_dd_5m"] < 0.60]),
            "verdict_check": "documented: >=60% early DD bucket rugs ~86-94%; <10% is NOT safe (~56-74% rug)",
        },
        "R3_high_progress": {
            "curve0_gt_0.7": rate([m for m in cohort if m["curve0"] > 0.7]),
            "curve0_le_0.7": rate([m for m in cohort if m["curve0"] <= 0.7]),
            "refined_filter": rate([m for m in cohort
                                    if m["curve0"] > 0.7 and m["dump_2m"] <= 0.30]),
            "graduates_list": [
                {"mint": m["mint"], "symbol": m["symbol"], "curve0": m["curve0"],
                 "max_sol": m["max_sol"], "dump_2m": m["dump_2m"]}
                for m in cohort if m["graduated"]
            ],
            "verdict_check": "documented: curve0>0.7 enriched ~9x (2/6 grads, unvalidated); "
                              "refined filter had 1 false positive (BUNKERS). Needs 15-20 grads.",
        },
    }

    # ---- print ----
    c = report["cohort"]
    print(f"cohort since={args.since or '(all)'}  resolved={c['resolved_outcomes']}  "
          f"analyzed={c['analyzed']}  (dupes={c['dup_outcome_rows']}, "
          f"no-traj={c['outcomes_without_trajectory']}, dropped={c['dropped_before_since']})")
    r1a = report["R1_composition"]["active_only"]
    print(f"\nR1 composition (active, n={r1a.get('n')}): "
          f"dd50 {r1a.get('dd50')} ({pct(r1a.get('dd50',0), r1a.get('n',0))}), "
          f"dd90 {r1a.get('dd90')} ({pct(r1a.get('dd90',0), r1a.get('n',0))}), "
          f"grads {r1a.get('grad')} ({pct(r1a.get('grad',0), r1a.get('n',0))})")
    r1 = report["R1_composition"]["all"]
    print(f"   all resolved (n={r1.get('n')}): dead {r1.get('dead')} ({pct(r1.get('dead',0), r1.get('n',0))}), "
          f"grads {r1.get('grad')} ({pct(r1.get('grad',0), r1.get('n',0))})")
    for key, label in (("bucket_ge60", "earlyDD>=60%"), ("bucket_mid", "earlyDD 10-60%"), ("bucket_lt10", "earlyDD<10%")):
        b = report["R2_early_dd"][key]
        print(f"R2 {label}: n={b.get('n',0)} dd50={pct(b.get('dd50',0), b.get('n',0))} "
              f"dd90={pct(b.get('dd90',0), b.get('n',0))} grads={b.get('grad',0)}")
    hp = report["R3_high_progress"]
    for key, label in (("curve0_gt_0.7", "curve0>0.7"), ("curve0_le_0.7", "curve0<=0.7"), ("refined_filter", "refined(curve0>0.7 & no>30%dump/2min)" % 30)):
        b = hp[key]
        print(f"R3 {label}: n={b.get('n',0)} grads={b.get('grad',0)} "
              f"({pct(b.get('grad_rate',0)*b.get('n',0), b.get('n',0)) if b.get('n') else 'n/a'}) "
              f"dd90={pct(b.get('dd90',0), b.get('n',0))}")
    gl = hp["graduates_list"]
    print(f"R3 graduates in cohort: {len(gl)}")
    for g in gl[:20]:
        print(f"   {g['symbol']:<10} curve0={g['curve0']:<7} max_sol={g['max_sol']:<8.2f} dump2m={g['dump_2m']}")

    if args.json:
        with open(args.json, "w") as f:
            json.dump(report, f, indent=1)
        print(f"\nwrote {args.json}")
    if args.log_append:
        _append_log_entry(args.log_append, report, args.since)
        print(f"appended verdict entry to {args.log_append}")
    return 0


if __name__ == "__main__":
    sys.exit(main())