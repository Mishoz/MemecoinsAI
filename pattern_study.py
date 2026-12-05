#!/usr/bin/env python3
"""pattern_study.py — recognise HOW memecoins move, and why (psychology).

Complements market_study.py (which measures frequency/magnitude/volatility).
Here we study the SHAPE and the BEHAVIOUR behind the moves, so the sniper and
the SCALP strategy can act on measured patterns instead of vibes:

- pump_anatomy: the average aligned price path around a pump peak — how much
  runs up BEFORE the peak, how fast, and how much is given back after (the
  "buy the top" trap, quantified as a curve, not a single number).
- streak_study: P(next bar up | N consecutive up bars) vs baseline — does
  momentum-chasing (recency bias) actually pay, or mean-revert?
- dump_rebound_by_depth: after a -X% dump, how often/how much does it rebound
  within 24/48h, bucketed by depth — loss-aversion "is it cheap now?" buying.
- new_high_study: forward returns when price prints a fresh N-bar high vs
  baseline — breakout-chasing vs anchoring/mean-reversion.
- event_peak_hours: WHEN pumps peak (UTC) — the FOMO/session cycle.
- pre_pump_volume_z: is volume elevated in the bars BEFORE a pump anchor —
  does accumulation leave a footprint?

Design rules (same as the rest of the repo):
- pure computation functions are offline-testable with synthetic frames; the
  network layer (fetch/study driver) is read-only and never places orders.
- event detection reuses market_study.detect_moves (window-anchored, run
  deduped) so semantics stay consistent across tools.
- CLI: --days --timeframe --pump-pct --dump-pct --exchange --json --report PATH.
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
from typing import Optional

import pandas as pd

from market_study import BENCHMARK, detect_moves, fetch_ohlcv, make_exchange

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
logger = logging.getLogger("pattern_study")


# ---------------------------------------------------------------------------
# pure computation (offline-testable)
# ---------------------------------------------------------------------------

def pump_anatomy(closes: list[float], events: list[dict],
                 pre: int = 12, post: int = 24) -> dict:
    """Average aligned price path around each pump PEAK.

    Each event's peak sits at index j = start + peak_offset. We extract
    closes[j-pre : j+post+1] and normalise by closes[j-pre] (the reference
    bar `pre` bars before the peak), so every event lines up on its peak.

    Returns {"n", "avg_path" (list of mean % vs the pre-peak reference at each
    offset 0..pre+post, index `pre` == the peak), "run_up_pct" (mean path at
    the peak, i.e. how much ran up over the `pre` bars before it),
    "post_peak_level_pct" (mean path `post` bars after the peak vs that same
    reference; negative == gave it back), "max_drawdown_after_pct"}.
    Empty/insufficient events -> {"n": 0}.
    """
    span = pre + post + 1
    paths: list[list[float]] = []
    n = len(closes)
    for e in events:
        j = e["start"] + e["peak_offset"]
        if j - pre < 0 or j + post >= n:
            continue  # need the full window on both sides
        ref = closes[j - pre]
        if ref <= 0:
            continue
        paths.append([(closes[j - pre + k] / ref - 1.0) * 100.0 for k in range(span)])
    if not paths:
        return {"n": 0}
    avg = [round(sum(p[k] for p in paths) / len(paths), 3) for k in range(span)]
    peak_idx = pre
    # mean drawdown from the peak across events, over the post window
    dd_after: list[float] = []
    for p in paths:
        peak_val = p[peak_idx]
        worst = min(p[peak_idx:]) - peak_val
        dd_after.append(worst)
    return {
        "n": len(paths),
        "avg_path": avg,
        "run_up_pct": round(avg[peak_idx], 3),
        "post_peak_level_pct": round(avg[span - 1], 3),
        "max_drawdown_after_pct": round(sum(dd_after) / len(dd_after), 3),
    }


def streak_study(closes: list[float], max_streak: int = 5) -> dict:
    """P(next bar up) conditioned on the length of the current same-sign run.

    Walks bar-to-bar direction (+1/-1/0, 0 = flat, excluded from streaks).
    For each bar whose direction is +1 and whose run of consecutive +1s just
    reached length L (capped at max_streak), records whether the NEXT bar is
    up. Same for -1 runs. baseline_p_up is the unconditional rate.

    Returns {"baseline_p_up", "n_bars", "up_streaks": {L: {"p_up_next", "n"}},
    "down_streaks": {...}}. Too-short series -> {"n_bars": 0}.
    """
    n = len(closes)
    if n < 3:
        return {"n_bars": 0, "baseline_p_up": None, "up_streaks": {}, "down_streaks": {}}
    dirs: list[int] = []
    for i in range(1, n):
        if closes[i] > closes[i - 1]:
            dirs.append(1)
        elif closes[i] < closes[i - 1]:
            dirs.append(-1)
        else:
            dirs.append(0)
    ups = [d for d in dirs if d != 0]
    if not ups:
        return {"n_bars": n, "baseline_p_up": None, "up_streaks": {}, "down_streaks": {}}
    baseline = sum(1 for d in ups if d > 0) / len(ups)

    up_streaks: dict[int, list[int]] = {}
    down_streaks: dict[int, list[int]] = {}
    run_len = 0
    last_sign = 0
    for i, d in enumerate(dirs):
        if d == 0:
            run_len = 0
            last_sign = 0
            continue
        if d == last_sign:
            run_len += 1
        else:
            last_sign = d
            run_len = 1
        capped = min(run_len, max_streak)
        nxt = i + 1  # index into dirs for the NEXT bar's direction
        if nxt < len(dirs):
            bucket = up_streaks if d > 0 else down_streaks
            bucket.setdefault(capped, []).append(1 if dirs[nxt] > 0 else 0)
    def _agg(buckets: dict[int, list[int]]) -> dict:
        return {int(L): {"p_up_next": round(sum(v) / len(v), 3), "n": len(v)}
                for L, v in sorted(buckets.items())}
    return {
        "n_bars": n,
        "baseline_p_up": round(baseline, 3),
        "up_streaks": _agg(up_streaks),
        "down_streaks": _agg(down_streaks),
    }


def dump_rebound_by_depth(closes: list[float], events: list[dict],
                          buckets: tuple[float, float] = (-20.0, -35.0),
                          rebound_bars: tuple[int, int] = (24, 48)) -> dict:
    """After each dump trough, how much/how often does it rebound, by depth.

    `events` are down-direction moves from detect_moves (peak_offset points at
    the trough). magnitude_pct is the trough depth (negative). We bucket by
    depth using `buckets` = (shallow_edge, deep_edge), e.g. (-20, -35) gives
    "shallow" (>= -20), "mid" (-20..-35), "deep" (< -35). For each bucket and
    each rebound horizon we compute mean rebound % and the share that rebounded
    (close > trough). Buckets with no events are omitted.
    """
    n = len(closes)
    shallow, deep = buckets
    labels = ["shallow", "mid", "deep"]
    acc: dict[str, dict[int, list[float]]] = {lab: {h: [] for h in rebound_bars} for lab in labels}
    for e in events:
        mag = e["magnitude_pct"]
        if mag >= shallow:
            lab = "shallow"
        elif mag >= deep:
            lab = "mid"
        else:
            lab = "deep"
        j = e["start"] + e["peak_offset"]  # trough index
        trough = closes[j]
        if trough <= 0:
            continue
        for h in rebound_bars:
            if j + h < n:
                acc[lab][h].append((closes[j + h] / trough - 1.0) * 100.0)
    out: dict = {}
    for lab in labels:
        entry: dict = {}
        for h in rebound_bars:
            vals = acc[lab][h]
            if vals:
                entry[f"rebound_{h}h"] = {
                    "n": len(vals),
                    "mean_pct": round(sum(vals) / len(vals), 3),
                    "share_rebounded": round(sum(1 for v in vals if v > 0) / len(vals), 3),
                }
        if entry:
            out[lab] = entry
    return out


def new_high_study(closes: list[float], lookback: int = 72, fwd_bars: int = 24) -> dict:
    """Forward returns when a bar prints a fresh `lookback`-bar high vs baseline.

    A bar i is a "new high" if closes[i] is the max of closes[i-lookback+1 .. i]
    (and i >= lookback-1). We compare the mean forward `fwd_bars` return of new
    -high bars against all other bars. Positive new-high edge == breakout
    chasing pays; negative == fresh highs tend to mean-revert (anchoring trap).
    """
    n = len(closes)
    if n < lookback + fwd_bars + 1:
        return {"n_high": 0, "n_baseline": 0}
    c = pd.Series(closes, dtype=float)
    roll_max = c.rolling(lookback).max()
    is_high = (c >= roll_max) & (c.index >= lookback - 1)
    fwd = c.shift(-fwd_bars) / c - 1.0
    hi = fwd[is_high].dropna() * 100.0
    base_mask = ~is_high
    base = fwd[base_mask].dropna() * 100.0
    if len(hi) == 0:
        return {"n_high": 0, "n_baseline": int(len(base))}
    return {
        "n_high": int(len(hi)),
        "n_baseline": int(len(base)),
        "mean_fwd_high_pct": round(float(hi.mean()), 3),
        "mean_fwd_baseline_pct": round(float(base.mean()), 3),
        "edge_pct": round(float(hi.mean() - base.mean()), 3),
    }


def event_peak_hours(events: list[dict], timestamps: list[int]) -> dict:
    """Histogram of the UTC hour at which pumps PEAK. {hour: count}."""
    out: dict[int, int] = {}
    for e in events:
        idx = e["start"] + e["peak_offset"]
        if idx < 0 or idx >= len(timestamps):
            continue
        hour = pd.Timestamp(int(timestamps[idx]), unit="ms", tz="UTC").hour
        out[hour] = out.get(hour, 0) + 1
    return dict(sorted(out.items()))


def pre_pump_volume_z(volumes: list[float], events: list[dict],
                      z_window: int = 48, pre_bars: int = 6) -> dict:
    """Mean rolling volume z-score in the `pre_bars` before each pump anchor.

    Elevated (positive) mean z == volume/accumulation rises before the move the
    detector catches; ~0 == no pre-footprint (the pump is not preceded by
    measurable accumulation). Returns {"n_events", "mean_z_pre", "baseline_z"}.
    """
    n = len(volumes)
    if n < z_window + 2 or not events:
        return {"n_events": 0, "mean_z_pre": None, "baseline_z": None}
    vols = pd.Series(volumes[:n], dtype=float)
    roll = vols.rolling(z_window)
    mu, sd = roll.mean(), roll.std()
    z = (vols - mu) / sd.replace(0.0, float("nan"))
    pre_vals: list[float] = []
    for e in events:
        a = e["start"]
        lo = max(0, a - pre_bars)
        seg = z.iloc[lo:a].dropna()
        if len(seg):
            pre_vals.append(float(seg.mean()))
    baseline = float(z.dropna().mean()) if z.notna().any() else None
    if not pre_vals:
        return {"n_events": 0, "mean_z_pre": None, "baseline_z": round(baseline, 3) if baseline is not None else None}
    return {
        "n_events": len(pre_vals),
        "mean_z_pre": round(sum(pre_vals) / len(pre_vals), 3),
        "baseline_z": round(baseline, 3) if baseline is not None else None,
    }


# ---------------------------------------------------------------------------
# study driver (network, read-only)
# ---------------------------------------------------------------------------

def run_pattern_study(symbols: list[str], exchange_name: str, days: int, timeframe: str,
                      pump_pct: float, dump_pct: float, retrace_bars: int,
                      pre: int = 12, post: int = 24, include_benchmark: bool = True) -> dict:
    ex = make_exchange(exchange_name)
    out: dict = {"exchange": exchange_name, "days": days, "timeframe": timeframe,
                 "pump_pct": pump_pct, "dump_pct": dump_pct, "pairs": {},
                 "aggregate": {}}
    syms = ([BENCHMARK] if include_benchmark else []) + list(symbols)
    all_paths: list[list[float]] = []
    agg_peak_hours: dict[int, int] = {}
    agg_newhigh_hi: list[float] = []
    agg_newhigh_base: list[float] = []
    agg_pre_z: list[float] = []
    # lab -> horizon -> list of (mean_pct, n) for n-weighted pooling
    agg_rebound: dict[str, dict[int, list[tuple[float, int]]]] = {}

    for sym in syms:
        try:
            df = fetch_ohlcv(ex, sym, timeframe, days)
        except Exception as e:  # noqa: BLE001 — keep the study alive
            logger.warning("fetch failed %s: %s", sym, e)
            continue
        if df.empty or len(df) < 120:
            logger.warning("skip %s: only %d bars", sym, len(df))
            continue
        closes = df["close"].astype(float).tolist()
        vols = df["volume"].astype(float).tolist()
        ts = df["ts"].astype(int).tolist()
        entry: dict = {"bars": len(closes)}
        if sym != BENCHMARK:
            pumps = detect_moves(closes, pump_pct, retrace_bars, "up")
            dumps = detect_moves(closes, dump_pct, retrace_bars, "down")
            entry["n_pumps"] = len(pumps)
            entry["n_dumps"] = len(dumps)
            entry["anatomy"] = pump_anatomy(closes, pumps, pre, post)
            # collect raw paths for pooled averaging
            for e in pumps:
                j = e["start"] + e["peak_offset"]
                if j - pre >= 0 and j + post < len(closes) and closes[j - pre] > 0:
                    ref = closes[j - pre]
                    all_paths.append([(closes[j - pre + k] / ref - 1.0) * 100.0
                                      for k in range(pre + post + 1)])
            st = streak_study(closes)
            entry["streaks"] = st
            entry["rebound"] = dump_rebound_by_depth(closes, dumps)
            entry["new_high"] = new_high_study(closes)
            entry["peak_hours"] = event_peak_hours(pumps, ts)
            for h, c in entry["peak_hours"].items():
                agg_peak_hours[h] = agg_peak_hours.get(h, 0) + c
            nh = entry["new_high"]
            if nh.get("n_high"):
                agg_newhigh_hi.append(nh["mean_fwd_high_pct"])
            if nh.get("n_baseline"):
                agg_newhigh_base.append(nh["mean_fwd_baseline_pct"])
            entry["pre_pump_volume"] = pre_pump_volume_z(vols, pumps)
            pz = entry["pre_pump_volume"].get("mean_z_pre")
            if pz is not None:
                agg_pre_z.append(pz)
            # pool rebound lists
            for lab, horizons in entry["rebound"].items():
                for key, d in horizons.items():
                    h = int(key.split("_")[-1].replace("h", ""))
                    agg_rebound.setdefault(lab, {}).setdefault(h, [])
                    # mean_pct * n / n == mean; store mean and n for pooled mean
                    agg_rebound[lab][h].append((d["mean_pct"], d["n"]))
        out["pairs"][sym] = entry
        logger.info("pattern-studied %s: %d bars, %d pumps", sym, len(closes),
                    entry.get("n_pumps", 0))
    ex.close()

    # pooled aggregates
    span = pre + post + 1
    if all_paths:
        avg_path = [round(sum(p[k] for p in all_paths) / len(all_paths), 3) for k in range(span)]
        out["aggregate"]["anatomy"] = {
            "n_events": len(all_paths),
            "avg_path": avg_path,
            "run_up_pct": avg_path[pre],
            "post_peak_level_pct": avg_path[span - 1],
        }
    if agg_peak_hours:
        out["aggregate"]["peak_hours"] = dict(sorted(agg_peak_hours.items()))
    if agg_newhigh_hi and agg_newhigh_base:
        out["aggregate"]["new_high"] = {
            "mean_fwd_high_pct": round(sum(agg_newhigh_hi) / len(agg_newhigh_hi), 3),
            "mean_fwd_baseline_pct": round(sum(agg_newhigh_base) / len(agg_newhigh_base), 3),
            "edge_pct": round(sum(agg_newhigh_hi) / len(agg_newhigh_hi)
                              - sum(agg_newhigh_base) / len(agg_newhigh_base), 3),
        }
    if agg_pre_z:
        out["aggregate"]["pre_pump_volume_mean_z"] = round(sum(agg_pre_z) / len(agg_pre_z), 3)
    # pooled rebound: weighted by n
    pooled_reb: dict = {}
    for lab, horizons in agg_rebound.items():
        pooled_reb[lab] = {}
        for h, pairs in horizons.items():
            tot_n = sum(n for _, n in pairs)
            if tot_n:
                mean = sum(m * n for m, n in pairs) / tot_n
                pooled_reb[lab][f"rebound_{h}h"] = {"n": tot_n, "mean_pct": round(mean, 3)}
    if pooled_reb:
        out["aggregate"]["rebound"] = pooled_reb
    return out


def format_pattern_report(study: dict) -> str:
    lines = ["# Memecoin Pattern Study — measured behaviour + psychology hooks", ""]
    lines.append(f"Exchange: {study['exchange']} | window: {study['days']}d "
                 f"({study['timeframe']}) | pump >= {study['pump_pct']}% / "
                 f"dump <= {study['dump_pct']}%")
    lines.append("")
    agg = study.get("aggregate", {})
    anat = agg.get("anatomy")
    if anat:
        lines.append("## Pump anatomy (pooled across all pairs)")
        lines.append(f"- {anat['n_events']} pump events averaged, aligned on the peak.")
        lines.append(f"- Run-up into the peak (over the pre-window): {anat['run_up_pct']:+.1f}%")
        lines.append(f"- Level {24}h after the peak vs the pre-pump reference: "
                     f"{anat['post_peak_level_pct']:+.1f}% "
                     f"(negative == pumps give it back — chasing tops loses).")
        lines.append("")
    nh = agg.get("new_high")
    if nh:
        lines.append("## Fresh-high behaviour (anchoring / breakout-chasing)")
        lines.append(f"- Mean forward return at a fresh lookback-high: {nh['mean_fwd_high_pct']:+.2f}%")
        lines.append(f"- Baseline (non-high bars): {nh['mean_fwd_baseline_pct']:+.2f}%")
        lines.append(f"- Edge: {nh['edge_pct']:+.2f}% "
                     f"({'breakout-chasing pays' if nh['edge_pct'] > 0 else 'fresh highs tend to mean-revert'}).")
        lines.append("")
    reb = agg.get("rebound")
    if reb:
        lines.append("## Dump rebounds by depth (loss-aversion 'is it cheap now?')")
        for lab, horizons in reb.items():
            parts = []
            for h, d in horizons.items():
                parts.append(f"{d['mean_pct']:+.1f}% (n={d['n']})")
            lines.append(f"- {lab} dumps: mean rebound " + ", ".join(parts))
        lines.append("")
    pz = agg.get("pre_pump_volume_mean_z")
    if pz is not None:
        lines.append("## Pre-pump volume footprint")
        lines.append(f"- Mean rolling volume z-score before pump anchors: {pz:+.2f} "
                     f"({'accumulation leaves a footprint' if pz > 0.1 else 'no reliable pre-volume signal'}).")
        lines.append("")
    ph = agg.get("peak_hours")
    if ph:
        top = sorted(ph.items(), key=lambda kv: -kv[1])[:5]
        lines.append("## When pumps peak (UTC)")
        lines.append("- Busiest peak hours: " + ", ".join(f"{h:02d}:00 ({c})" for h, c in top))
        lines.append("")
    lines.append("## Per-pair streaks (momentum-chasing test)")
    lines.append("| pair | bars | baseline P(up) | P(up after 3-up run) |")
    lines.append("|---|---|---|---|")
    for sym, e in study["pairs"].items():
        if sym == BENCHMARK or "streaks" not in e:
            continue
        st = e["streaks"]
        p3 = st.get("up_streaks", {}).get(3, {}).get("p_up_next", "-")
        lines.append(f"| {sym} | {e['bars']} | {st.get('baseline_p_up')} | {p3} |")
    lines.append("")
    lines.append("Generated by pattern_study.py — read-only analysis, no orders. "
                 "Regimes shift; re-measure before quoting.")
    return "\n".join(lines)


def main(argv: Optional[list[str]] = None) -> int:
    from config import SYMBOL_ALLOWLIST
    ap = argparse.ArgumentParser(description="Measure memecoin movement patterns + psychology hooks")
    ap.add_argument("--days", type=int, default=90)
    ap.add_argument("--timeframe", default="1h")
    ap.add_argument("--pump-pct", type=float, default=10.0)
    ap.add_argument("--dump-pct", type=float, default=10.0)
    ap.add_argument("--retrace-bars", type=int, default=24)
    ap.add_argument("--pre-bars", type=int, default=12, help="anatomy pre-peak window")
    ap.add_argument("--post-bars", type=int, default=24, help="anatomy post-peak window")
    ap.add_argument("--exchange", default="binance", choices=["binance", "mexc"])
    ap.add_argument("--symbols", nargs="*", default=None, help="override allowlist")
    ap.add_argument("--no-benchmark", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--report", default=None, help="write markdown report to PATH")
    args = ap.parse_args(argv)

    symbols = args.symbols or SYMBOL_ALLOWLIST
    study = run_pattern_study(symbols, args.exchange, args.days, args.timeframe,
                              args.pump_pct, args.dump_pct, args.retrace_bars,
                              args.pre_bars, args.post_bars,
                              include_benchmark=not args.no_benchmark)
    if args.json:
        print(json.dumps(study, indent=2, default=str))
    report = format_pattern_report(study)
    if args.report:
        with open(args.report, "w", encoding="utf-8") as f:
            f.write(report + "\n")
        logger.info("report written to %s", args.report)
    else:
        print(report)
    return 0


if __name__ == "__main__":
    sys.exit(main())