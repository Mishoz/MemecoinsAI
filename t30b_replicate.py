#!/usr/bin/env python3
"""T30b fresh-window replication: sub-1h exit/execution grid on post-2026-12-10 trajectories.

Replicates the FROZEN T30b spec from research/sub1h_exit_edge.md (original harness
Datasets/t30b_robustness.py lost with the Datasets/ dir; rebuilt from the docstring-
frozen spec before running, same as the original):

- Cohort: trajectory mints with >= 3 usable snapshots (usable = mcap_sol > 0;
  post-graduation rows degenerate and are excluded).
- Fresh window: rows with ts >= 2026-12-10 06:33 UTC (daemon relaunch after T31 fixes),
  strictly after the original 2026-12-06..09 window.
- Entries (history-only, first usable snapshot satisfying the condition):
    E0 first usable; E1 sol_raised >= 1.0; E2 mcap >= 2x first usable; E3 progress >= 0.25
- Exits (12): X0 window end; X1 fixed 5/10/15/20 min (last usable snapshot at/after
  entry+Nmin, else window end); X2 trailing drawdown 30%/50% from running peak since
  entry (T30 drops never-triggered mints; X2f falls back to window end);
  X3 oracle peak (bound, never a candidate); X4 first usable snapshot with
  progress >= 0.90 after entry (X4f falls back to window end).
- P&L (T26 convention): gross = mcap_exit / mcap_entry; net = gross * (1 - 0.04).
  Own-trade impact ignored -> every cell is an upper bound.
- Frozen robust adjudication: CANDIDATE iff n >= 30 AND trim2 > 1.0 AND median > 1.0,
  where trim2 = mean after dropping the top and bottom 2% of net multiples.
  T30's mean-based rule (n>=30 AND (mean>1.05 OR median>1.0)) reported for honesty.

Read-only w.r.t. market data; internal captures only. No orders.
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path

TRAJ = Path("data/launch_trajectories.jsonl")
OUT = Path("data/t30b_replicate_out.txt")
FEE = 0.04
DEFAULT_CUT = datetime(2026, 12, 10, 6, 33, tzinfo=timezone.utc).timestamp()
MIN_SNAPS = 3


def load_mints(cut=DEFAULT_CUT, until=None):
    per_mint: dict[str, list] = {}
    with TRAJ.open(errors="replace") as f:
        for line in f:
            try:
                r = json.loads(line)
            except Exception:
                continue
            ts = r.get("ts") or 0
            if not ts or ts < cut:
                continue
            if until and ts > until:
                continue
            mcap = r.get("mcap_sol") or 0.0
            if mcap <= 0:
                continue  # usable snapshots only
            per_mint.setdefault(r.get("mint"), []).append(
                (float(ts), float(mcap), float(r.get("sol_raised") or 0.0),
                 float(r.get("progress") or 0.0)))
    for snaps in per_mint.values():
        snaps.sort(key=lambda x: x[0])
    return {m: s for m, s in per_mint.items() if len(s) >= MIN_SNAPS}


def entry_index(snaps, kind):
    first_mcap = snaps[0][1]
    for i, (ts, mcap, sol, prog) in enumerate(snaps):
        if kind == "E0":
            return i
        if kind == "E1" and sol >= 1.0:
            return i
        if kind == "E2" and mcap >= 2.0 * first_mcap:
            return i
        if kind == "E3" and prog >= 0.25:
            return i
    return None


def exit_indices(snaps, ei, kind):
    """Return exit snapshot index (or None if the mint never triggers and T30 drops it)."""
    n = len(snaps)
    last = n - 1
    entry_ts, entry_mcap = snaps[ei][0], snaps[ei][1]
    if kind == "X0" or kind == "X3":
        return last if kind == "X0" else None  # X3 handled separately
    if kind.startswith("X1_"):
        target = entry_ts + int(kind.split("_")[1]) * 60
        for j in range(ei, n):
            if snaps[j][0] >= target:
                return j
        return last
    if kind.startswith("X2_"):
        dd = float(kind.split("_")[1])
        peak = entry_mcap
        for j in range(ei, n):
            peak = max(peak, snaps[j][1])
            if snaps[j][1] <= peak * (1.0 - dd):
                return j
        return None  # never triggered
    if kind == "X4":
        for j in range(ei, n):
            if snaps[j][3] >= 0.90:
                return j
        return None
    raise ValueError(kind)


def trim2_mean(vals):
    s = sorted(vals)
    k = int(len(s) * 0.02)
    core = s[k:len(s) - k] if len(s) - 2 * k > 0 else s
    return sum(core) / len(core)


def adjudicate(nets):
    n = len(nets)
    if n == 0:
        return {}
    mean = sum(nets) / n
    med = statistics.median(nets)
    t2 = trim2_mean(nets)
    pos = sum(1 for v in nets if v > 1.0) / n * 100
    s = sorted(nets, reverse=True)
    k = max(1, int(n * 0.01))
    top1 = sum(s[:k]) / sum(s) * 100 if sum(s) > 0 else 0.0
    t30_flag = n >= 30 and (mean > 1.05 or med > 1.0)
    candidate = n >= 30 and t2 > 1.0 and med > 1.0
    return dict(n=n, mean=mean, trim2=t2, median=med, netPos=pos,
                top1=top1, t30_flag=t30_flag, candidate=candidate)


EXITS = ["X0", "X1_5", "X1_10", "X1_15", "X1_20", "X2_0.30", "X2_0.50",
         "X2f_0.30", "X2f_0.50", "X3", "X4", "X4f"]
ENTRIES = ["E0", "E1", "E2", "E3"]


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--since", type=float, default=DEFAULT_CUT,
                    help="window start (epoch seconds); default = fresh window 2026-12-10T06:33Z")
    ap.add_argument("--until", type=float, default=None,
                    help="window end (epoch seconds); default = open")
    ap.add_argument("--out", type=Path, default=OUT)
    args = ap.parse_args()

    mints = load_mints(args.since, args.until)
    since_s = datetime.fromtimestamp(args.since, tz=timezone.utc).isoformat()
    until_s = datetime.fromtimestamp(args.until, tz=timezone.utc).isoformat() if args.until else "open"
    print(f"window [{since_s} .. {until_s}]: {len(mints)} mints with >= {MIN_SNAPS} usable snapshots",
          file=sys.stderr)
    cells = {}
    for ek in ENTRIES:
        for xk in EXITS:
            cells[(ek, xk)] = []
    for snaps in mints.values():
        for ek in ENTRIES:
            ei = entry_index(snaps, ek)
            if ei is None:
                continue
            entry_mcap = snaps[ei][1]
            for xk in EXITS:
                if xk == "X3":
                    peak = max(s[1] for s in snaps[ei:])
                    cells[(ek, xk)].append(peak / entry_mcap * (1 - FEE))
                    continue
                if xk.startswith("X2f"):
                    dd = float(xk.split("_")[1])
                    peak = entry_mcap
                    xi = None
                    for j in range(ei, len(snaps)):
                        peak = max(peak, snaps[j][1])
                        if snaps[j][1] <= peak * (1.0 - dd):
                            xi = j
                            break
                    if xi is None:
                        xi = len(snaps) - 1
                elif xk == "X4f":
                    xi = None
                    for j in range(ei, len(snaps)):
                        if snaps[j][3] >= 0.90:
                            xi = j
                            break
                    if xi is None:
                        xi = len(snaps) - 1
                else:
                    xi = exit_indices(snaps, ei, xk)
                    if xi is None:
                        continue  # T30 dropped never-triggered mints
                cells[(ek, xk)].append(snaps[xi][1] / entry_mcap * (1 - FEE))

    lines = []
    lines.append(f"# T30b replication — {datetime.now(timezone.utc).isoformat(timespec='seconds')}")
    lines.append(f"window: [{since_s} .. {until_s}] | {len(mints)} usable mints | 48 cells | "
                 f"frozen adjudication: CANDIDATE iff n>=30 & trim2>1.0 & median>1.0")
    lines.append("")
    lines.append(f"{'entry':5} {'exit':10} {'n':>6} {'mean':>8} {'trim2':>8} {'median':>8} "
                 f"{'netPos%':>8} {'top1%sh':>8} {'T30flag':>8} {'CANDID':>7}")
    n_t30 = 0
    tradeable_cands = []   # cells passing robust adjudication OUTSIDE the X4 survivorship family
    x4_cands = []
    for ek in ENTRIES:
        for xk in EXITS:
            st = adjudicate(cells[(ek, xk)])
            if not st:
                continue
            n_t30 += st["t30_flag"]
            if st["candidate"]:
                # X3 = oracle peak exit (bounded diagnostic, never tradeable per the
                # frozen spec); X4 = survivorship subset (F52). Neither is a
                # tradeable cell — X4 family judged separately via its X4f form.
                if xk not in ("X3", "X4"):
                    tradeable_cands.append((ek, xk, st))
                else:
                    x4_cands.append((ek, xk, st))
            lines.append(f"{ek:5} {xk:10} {st['n']:>6} {st['mean']:>8.3f} {st['trim2']:>8.3f} "
                         f"{st['median']:>8.3f} {st['netPos']:>8.1f} {st['top1']:>8.1f} "
                         f"{'YES' if st['t30_flag'] else '-':>8} {'YES' if st['candidate'] else '-':>7}")

    # F52 survivorship check: X4 counts ONLY mints reaching progress>=0.90 post-entry.
    # The tradeable form is X4f (window-end fallback). An X4 'candidate' is a real edge
    # only if its trigger rate is high enough that X4f also survives.
    lines.append("")
    lines.append("F52 survivorship check (X4 family):")
    x4f_all_collapse = True
    for ek in ENTRIES:
        n_trig = len(cells[(ek, "X4")])
        n_ent = len(cells[(ek, "X4f")])
        trig = n_trig / n_ent * 100 if n_ent else 0.0
        stf = adjudicate(cells[(ek, "X4f")])
        if stf and not stf["candidate"]:
            pass
        else:
            x4f_all_collapse = False
        lines.append(f"  {ek}: X4 trigger rate {n_trig}/{n_ent} = {trig:.1f}% | "
                     f"X4f median {stf['median']:.3f}, trim2 {stf['trim2']:.3f}, "
                     f"candidate={'YES' if stf['candidate'] else 'no'}")
    lines.append("")
    lines.append(f"T30 mean-based rule would flag {n_t30}/48 cells. "
                 f"Robust adjudication: {len(tradeable_cands)} tradeable-cell candidates "
                 f"(outside X4), {len(x4_cands)} X4-family cells.")
    if not tradeable_cands and x4f_all_collapse:
        lines.append("VERDICT: F51+F52 REPLICATE — no tradeable execution/exit cell survives "
                     "robust adjudication; the only robust-passing family is the X4 "
                     "survivorship subset, whose tradeable X4f form collapses on every entry "
                     "(identical structure to the original 2026-12-06..09 window).")
    elif not tradeable_cands:
        lines.append("VERDICT: F51 replicates for tradeable cells, but an X4-family cell's "
                     "tradeable X4f form survived — F52 does NOT fully replicate; inspect.")
    else:
        lines.append("VERDICT: F51 does NOT replicate — tradeable cells passed robust "
                     "adjudication: " + ", ".join(f"{e}/{x}" for e, x, _ in tradeable_cands))
    text = "\n".join(lines)
    args.out.write_text(text + "\n")
    print(text)


if __name__ == "__main__":
    main()