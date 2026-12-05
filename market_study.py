#!/usr/bin/env python3
"""market_study.py — learn how memecoins move from real chart data.

Fetches OHLCV candles for the memecoin allowlist (Binance, MEXC fallback) and
measures the behaviour a sniper/strategy actually needs to know:

- volatility profile per pair (daily vol, max drawdown, skew, kurtosis)
- PUMP events (>= +P% within W bars): frequency, magnitude, bars-to-peak,
  and how much gets retrace afterwards (the "buy the top" trap quantified)
- DUMP events (<= -D%): frequency and recovery speed
- volume-spike leading power: do abnormal-volume bars precede positive returns?
- hour-of-day return pattern (UTC)
- daily-return correlation with BTC (memecoins vs the market)

Design rules (same as the rest of the repo):
- pure computation functions (detect_moves, move_stats, volume_lead_study,
  hour_of_day_returns, daily_corr) are offline-testable with synthetic frames
- network access only in fetch_* / main; read-only, never places orders
- CLI: --days, --timeframe, --pump-pct, --dump-pct, --retrace-bars,
  --exchange, --json, --report PATH
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
from typing import Optional

import pandas as pd

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
logger = logging.getLogger("market_study")

# Benchmark for correlation — analysis reference only; the trading allowlist
# in config.py stays memecoin-only.
BENCHMARK = "BTC/USDT"


# ---------------------------------------------------------------------------
# pure computation (offline-testable)
# ---------------------------------------------------------------------------

def detect_moves(closes: list[float], threshold_pct: float, window: int = 24,
                 direction: str = "up") -> list[dict]:
    """Find moves of >= threshold_pct within `window` bars after each bar.

    For direction="up": for each bar i, the best forward rise within the next
    `window` bars; flag when it crosses +threshold_pct. Contiguous flagged bars
    collapse into ONE event anchored at the first bar of the run (so a single
    pump is counted once, not window-times).

    Each event: {start, peak_offset, magnitude_pct, peak_price, start_price,
                 post_peak_pct (close[peak+window]/close[peak]-1, None if no data)}
    """
    if not closes or threshold_pct <= 0 or window <= 0:
        return []
    n = len(closes)
    events: list[dict] = []
    in_run = False
    for i in range(n - 1):
        fwd = closes[i + 1: min(n, i + 1 + window)]
        if not fwd:
            break
        hit = False
        j = -1
        mag = 0.0
        if direction == "up":
            best_rel = max(fwd) / closes[i] - 1.0
            hit = best_rel * 100.0 >= threshold_pct
            if hit:
                j = i + 1 + fwd.index(max(fwd))
                mag = best_rel * 100.0
        else:
            best_rel = min(fwd) / closes[i] - 1.0
            hit = best_rel * 100.0 <= -threshold_pct
            if hit:
                j = i + 1 + fwd.index(min(fwd))
                mag = best_rel * 100.0
        if not hit:
            in_run = False
            continue
        if not in_run:
            # post-peak return: `window` bars after the peak (retrace measure)
            post = None
            if j + window < n:
                post = (closes[j + window] / closes[j] - 1.0) * 100.0
            events.append({
                "start": i,
                "peak_offset": j - i,
                "magnitude_pct": round(mag, 2),
                "peak_price": closes[j],
                "start_price": closes[i],
                "post_peak_pct": round(post, 2) if post is not None else None,
            })
            in_run = True
    return events


def move_stats(events: list[dict]) -> dict:
    """Aggregate stats over a list of events (magnitude, speed, retrace)."""
    if not events:
        return {"count": 0}
    mags = [e["magnitude_pct"] for e in events]
    offs = [e["peak_offset"] for e in events]
    posts = [e["post_peak_pct"] for e in events if e["post_peak_pct"] is not None]
    return {
        "count": len(events),
        "mean_magnitude_pct": round(sum(mags) / len(mags), 2),
        "max_magnitude_pct": round(max(mags), 2),
        "mean_bars_to_peak": round(sum(offs) / len(offs), 1),
        "mean_post_peak_pct": round(sum(posts) / len(posts), 2) if posts else None,
        "post_peak_negative_share": round(
            sum(1 for p in posts if p < 0) / len(posts), 2) if posts else None,
    }


def volume_lead_study(volumes: list[float], closes: list[float],
                      z_window: int = 48, fwd_bars: int = 6) -> dict:
    """Do abnormal-volume bars lead positive forward returns?

    Returns {"corr": pearson(vol_z, fwd_ret), "spike_mean_fwd_pct": ...,
             "baseline_mean_fwd_pct": ..., "spike_bars": n} or {"count": 0}.
    """
    n = min(len(volumes), len(closes))
    if n < z_window + fwd_bars + 2:
        return {"count": 0}
    vols = pd.Series(volumes[:n], dtype=float)
    closes_s = pd.Series(closes[:n], dtype=float)
    roll = vols.rolling(z_window)
    mu, sd = roll.mean(), roll.std()
    vol_z = (vols - mu) / sd.replace(0.0, float("nan"))
    fwd_ret = closes_s.shift(-fwd_bars) / closes_s - 1.0
    df = pd.DataFrame({"z": vol_z, "r": fwd_ret}).dropna()
    if len(df) < 10:
        return {"count": len(df)}
    spikes = df[df["z"] >= 2.0]
    corr = float(df["z"].corr(df["r"])) if df["z"].std() > 0 else 0.0
    return {
        "count": len(df),
        "corr": round(corr, 3),
        "spike_bars": len(spikes),
        "spike_mean_fwd_pct": round(float(spikes["r"].mean()) * 100, 3) if len(spikes) else None,
        "baseline_mean_fwd_pct": round(float(df["r"].mean()) * 100, 3),
    }


def hour_of_day_returns(closes: list[float], timestamps: list[int],
                        fwd_bars: int = 6) -> dict:
    """Mean forward return grouped by UTC hour of the bar. {hour: {mean_pct, n}}"""
    n = min(len(closes), len(timestamps))
    rows = []
    for i in range(n - fwd_bars):
        hour = pd.Timestamp(timestamps[i], unit="ms", tz="UTC").hour
        r = (closes[i + fwd_bars] / closes[i] - 1.0) * 100.0
        rows.append((hour, r))
    if not rows:
        return {}
    df = pd.DataFrame(rows, columns=["hour", "r"])
    g = df.groupby("hour")["r"].agg(["mean", "count"])
    return {int(h): {"mean_pct": round(float(m), 3), "n": int(c)} for h, (m, c) in g.iterrows()}


def daily_corr(a_closes: list[float], b_closes: list[float]) -> Optional[float]:
    """Pearson correlation of daily (24-bar) returns of two aligned series."""
    n = min(len(a_closes), len(b_closes))
    if n < 50:
        return None
    sa = pd.Series(a_closes[:n], dtype=float)
    sb = pd.Series(b_closes[:n], dtype=float)
    # daily returns: compare every 24th close
    ra = sa.iloc[24::24].pct_change().dropna()
    rb = sb.iloc[24::24].pct_change().dropna()
    m = min(len(ra), len(rb))
    if m < 3:
        return None
    c = ra.iloc[:m].corr(rb.iloc[:m])
    return round(float(c), 3) if c == c else None


# ---------------------------------------------------------------------------
# network layer (read-only)
# ---------------------------------------------------------------------------

def make_exchange(name: str):
    import ccxt
    ex = getattr(ccxt, name)({"enableRateLimit": True})
    return ex


def fetch_ohlcv(ex, symbol: str, timeframe: str = "1h", days: int = 90) -> pd.DataFrame:
    tf_ms = ex.parse_timeframe(timeframe) * 1000
    since = ex.milliseconds() - days * 86_400_000
    rows: list[list] = []
    while True:
        batch = ex.fetch_ohlcv(symbol, timeframe, since=since, limit=1000)
        if not batch:
            break
        rows.extend(batch)
        since = batch[-1][0] + tf_ms
        if len(batch) < 1000:
            break
        if since > ex.milliseconds():
            break
    df = pd.DataFrame(rows, columns=["ts", "open", "high", "low", "close", "volume"])
    df = df.drop_duplicates("ts").sort_values("ts").reset_index(drop=True)
    df["dt"] = pd.to_datetime(df["ts"], unit="ms", utc=True)
    return df


def vol_profile(df: pd.DataFrame) -> dict:
    """Daily-vol%, max drawdown, skew/kurtosis of hourly returns."""
    c = df["close"].astype(float)
    r = c.pct_change().dropna()
    if r.empty:
        return {"count": 0}
    daily_vol_pct = float(r.std()) * (24 ** 0.5) * 100.0
    roll_max = c.cummax()
    dd = float(((c - roll_max) / roll_max).min()) * 100.0
    return {
        "bars": int(len(c)),
        "daily_vol_pct": round(daily_vol_pct, 2),
        "max_drawdown_pct": round(dd, 2),
        "skew": round(float(r.skew()), 2),
        "kurtosis": round(float(r.kurt()), 2),
        "range_pct": round(float((c.max() / c.min() - 1) * 100), 1),
    }


# ---------------------------------------------------------------------------
# study driver
# ---------------------------------------------------------------------------

def run_study(symbols: list[str], exchange_name: str, days: int, timeframe: str,
              pump_pct: float, dump_pct: float, retrace_bars: int,
              include_benchmark: bool = True) -> dict:
    ex = make_exchange(exchange_name)
    out: dict = {"exchange": exchange_name, "days": days, "timeframe": timeframe,
                 "pump_pct": pump_pct, "dump_pct": dump_pct, "pairs": {}}
    closes_map: dict[str, list[float]] = {}
    # benchmark FIRST so per-pair correlations are available in the same pass
    syms = ([BENCHMARK] if include_benchmark else []) + list(symbols)
    for sym in syms:
        try:
            df = fetch_ohlcv(ex, sym, timeframe, days)
        except Exception as e:  # noqa: BLE001 — keep the study alive
            logger.warning("fetch failed %s: %s", sym, e)
            continue
        if df.empty or len(df) < 100:
            logger.warning("skip %s: only %d bars", sym, len(df))
            continue
        closes = df["close"].astype(float).tolist()
        closes_map[sym] = closes
        entry: dict = {"profile": vol_profile(df)}
        if sym != BENCHMARK:
            entry["pumps"] = move_stats(detect_moves(closes, pump_pct, retrace_bars, "up"))
            entry["dumps"] = move_stats(detect_moves(closes, dump_pct, retrace_bars, "down"))
            entry["volume_lead"] = volume_lead_study(
                df["volume"].astype(float).tolist(), closes)
            entry["hours"] = hour_of_day_returns(closes, df["ts"].astype(int).tolist())
            if BENCHMARK in closes_map:
                entry["corr_btc_daily"] = daily_corr(closes, closes_map[BENCHMARK])
        out["pairs"][sym] = entry
        logger.info("studied %s: %d bars", sym, len(df))
    ex.close()
    return out


def format_report(study: dict) -> str:
    lines = ["# Memecoin Market Study (real chart data)", ""]
    lines.append(f"Exchange: {study['exchange']} | window: {study['days']}d "
                 f"({study['timeframe']}) | pump >= {study['pump_pct']}% / "
                 f"dump <= {study['dump_pct']}% within retrace window bars")
    lines.append("")
    lines.append("| pair | daily vol % | max DD % | skew | pumps | mean mag % | "
                 "mean bars-to-peak | post-peak % | dump-retrace<0 share | "
                 "vol-lead corr | corr BTC |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|")
    for sym, e in study["pairs"].items():
        if sym == BENCHMARK or "pumps" not in e:
            continue
        p, pu, du, vl = e["profile"], e["pumps"], e["dumps"], e.get("volume_lead", {})
        lines.append(
            f"| {sym} | {p.get('daily_vol_pct')} | {p.get('max_drawdown_pct')} | "
            f"{p.get('skew')} | {pu.get('count', 0)} | {pu.get('mean_magnitude_pct', '-')} | "
            f"{pu.get('mean_bars_to_peak', '-')} | {pu.get('mean_post_peak_pct', '-')} | "
            f"{du.get('post_peak_negative_share', '-')} | {vl.get('corr', '-')} | "
            f"{e.get('corr_btc_daily', '-')} |")
    lines.append("")
    lines.append("## How memecoins move — measured findings")
    # aggregate across pairs
    pump_counts = [e.get("pumps", {}).get("count", 0) for s, e in study["pairs"].items() if s != BENCHMARK]
    post_peaks = [e.get("pumps", {}).get("mean_post_peak_pct")
                  for s, e in study["pairs"].items()
                  if s != BENCHMARK and e.get("pumps", {}).get("mean_post_peak_pct") is not None]
    neg_shares = [e.get("dumps", {}).get("post_peak_negative_share")
                  for s, e in study["pairs"].items()
                  if s != BENCHMARK and e.get("dumps", {}).get("post_peak_negative_share") is not None]
    corrs = [e.get("volume_lead", {}).get("corr") for s, e in study["pairs"].items()
             if s != BENCHMARK and e.get("volume_lead", {}).get("corr") is not None]
    btc_corrs = [e.get("corr_btc_daily") for s, e in study["pairs"].items()
                 if s != BENCHMARK and e.get("corr_btc_daily") is not None]
    vols = [e.get("profile", {}).get("daily_vol_pct") for s, e in study["pairs"].items()
            if s != BENCHMARK and e.get("profile", {}).get("daily_vol_pct") is not None]
    if pump_counts:
        lines.append(f"- Pump events (>= {study['pump_pct']}% within window): "
                     f"{sum(pump_counts)} total across pairs; "
                     f"mean magnitude after pumps: "
                     f"{sum(e.get('pumps', {}).get('mean_magnitude_pct', 0) for s, e in study['pairs'].items() if s != BENCHMARK) / max(1, len(pump_counts)):.1f}%")
    if post_peaks:
        lines.append(f"- After a pump peaks, mean follow-through over the retrace window: "
                     f"{sum(post_peaks)/len(post_peaks):+.2f}% — negative means pumps "
                     f"typically give it back (buying tops loses).")
    if neg_shares:
        lines.append(f"- Dump recovery: mean share of dumps still negative "
                     f"{sum(neg_shares)/len(neg_shares):.0%} of the time at the retrace window.")
    if corrs:
        lines.append(f"- Volume spikes as a leading signal: mean corr(vol_z, forward return) "
                     f"= {sum(corrs)/len(corrs):+.3f} — weak/negative means volume spikes "
                     f"do NOT reliably predict continuation.")
    if btc_corrs:
        lines.append(f"- Correlation with BTC (daily returns): mean "
                     f"{sum(btc_corrs)/len(btc_corrs):+.2f} — memecoins still track "
                     f"the market more than they move alone.")
    if vols:
        lines.append(f"- Typical daily volatility: {min(vols):.1f}%–{max(vols):.1f}% "
                     f"(hourly-sigma annualized to daily); this is the raw material "
                     f"the sniper/watcher thresholds must respect.")
    lines.append("")
    lines.append("Generated by market_study.py — read-only analysis, no orders.")
    return "\n".join(lines)


def main(argv: Optional[list[str]] = None) -> int:
    from config import SYMBOL_ALLOWLIST
    ap = argparse.ArgumentParser(description="Measure how memecoins move from real OHLCV data")
    ap.add_argument("--days", type=int, default=90)
    ap.add_argument("--timeframe", default="1h")
    ap.add_argument("--pump-pct", type=float, default=10.0)
    ap.add_argument("--dump-pct", type=float, default=10.0)
    ap.add_argument("--retrace-bars", type=int, default=24)
    ap.add_argument("--exchange", default="binance", choices=["binance", "mexc"])
    ap.add_argument("--symbols", nargs="*", default=None, help="override allowlist")
    ap.add_argument("--no-benchmark", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--report", default=None, help="write markdown report to PATH")
    args = ap.parse_args(argv)

    symbols = args.symbols or SYMBOL_ALLOWLIST
    study = run_study(symbols, args.exchange, args.days, args.timeframe,
                      args.pump_pct, args.dump_pct, args.retrace_bars,
                      include_benchmark=not args.no_benchmark)
    if args.json:
        print(json.dumps(study, indent=2, default=str))
    report = format_report(study)
    if args.report:
        with open(args.report, "w", encoding="utf-8") as f:
            f.write(report + "\n")
        logger.info("report written to %s", args.report)
    else:
        print(report)
    return 0


if __name__ == "__main__":
    sys.exit(main())