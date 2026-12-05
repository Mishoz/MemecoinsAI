#!/usr/bin/env python3
"""pattern_watch.py — continuously watch memecoin charts and learn the patterns
that develop.

Part of the "watch the charts, don't rush" directive (2026-12-05). This is the
LIVE companion to the one-shot ``pattern_study.py`` / ``market_study.py``:
instead of analysing 90 days of history once, it observes the charts every
cycle, records what pattern is forming on each memecoin pair right now, and
tracks how each developing pattern later resolves. Over hours/days it
accumulates real evidence about which patterns actually precede follow-through
— no rushing to conclusions, the data does the talking.

READ-ONLY. It never places orders (AGENTS.md §8 gate untouched). Outputs:

* ``data/pattern_snapshots.jsonl`` — one row per symbol per cycle: price,
  recent momentum, volume z-score, range position, up/down streak, breakout
  flags, and the derived pump/dump/vol_spike flags.
* ``data/pattern_outcomes.jsonl`` — one row per RESOLVED pattern: how far it
  ran (max favourable/adverse excursion), the realised move at resolution, and
  why it resolved (flag cleared / aged out).
* ``data/pattern_watch_state.json`` — currently open (unresolved) patterns.

Pattern rule (pure, testable): a snapshot flags ``pump`` when recent momentum
>= +pump_pct over the last ``mom_bars`` bars, ``dump`` when <= -dump_pct,
``vol_spike`` when the current bar's volume is >= ``vol_z`` standard deviations
above its trailing mean, and ``new_high``/``new_low`` when price breaks the
prior ``lookback``-bar range. A pattern record opens the cycle a flag turns
True and resolves when the flag clears or the record ages past ``max_age``.

Usage:
    venv/bin/python pattern_watch.py --once
    venv/bin/python pattern_watch.py --interval 300 --alert
"""
from __future__ import annotations

import argparse
import json
import logging
import time
from dataclasses import dataclass
from pathlib import Path

logger = logging.getLogger("pattern_watch")

LOG_FILE = Path("data/pattern_watch.log")
SNAPSHOT_FILE = Path("data/pattern_snapshots.jsonl")
OUTCOME_FILE = Path("data/pattern_outcomes.jsonl")
STATE_FILE = Path("data/pattern_watch_state.json")

# Derived pattern flags tracked for outcomes (order is deterministic).
PATTERNS = ("pump", "dump", "vol_spike", "new_high", "new_low")


@dataclass
class WatchConfig:
    """Tunables for one observation cycle (all pure-analytic, no network)."""

    timeframe: str = "15m"
    bars: int = 200
    pump_pct: float = 8.0
    dump_pct: float = 8.0
    mom_bars: int = 8
    vol_window: int = 48
    vol_z_thresh: float = 2.0
    lookback: int = 96
    max_age: int = 96
    sleep_between: float = 0.5


def analyze(
    candles: list[list[float]],
    *,
    pump_pct: float = 8.0,
    dump_pct: float = 8.0,
    mom_bars: int = 8,
    vol_window: int = 48,
    vol_z_thresh: float = 2.0,
    lookback: int = 96,
    min_bars: int = 24,
) -> dict | None:
    """Snapshot the current pattern state of one symbol.

    Args:
        candles: raw ccxt OHLCV rows ``[ts, open, high, low, close, volume]``,
            oldest first.
        pump_pct/dump_pct: momentum thresholds (percent) for pump/dump flags.
        mom_bars: bars over which momentum is measured.
        vol_window: trailing bars used for the volume mean/std.
        vol_z_thresh: z-score at/above which ``vol_spike`` fires.
        lookback: bars of prior range used for new_high/new_low + range_pos.
        min_bars: minimum candles required for a meaningful snapshot.

    Returns:
        A dict of metrics + flags, or None when there are too few candles.
        Pure: no network, no pandas, no globals.
    """
    if not candles or len(candles) < min_bars:
        return None

    closes = [float(c[4]) for c in candles]
    highs = [float(c[2]) for c in candles]
    lows = [float(c[3]) for c in candles]
    vols = [float(c[5]) for c in candles]
    price = closes[-1]

    # Recent momentum: percent change over the last `mom_bars` bars.
    ref = closes[max(0, len(closes) - 1 - mom_bars)]
    mom_pct = (price / ref - 1.0) * 100.0 if ref > 0 else 0.0

    # Volume z-score vs the trailing `vol_window` bars (current bar excluded).
    prior = vols[-1 - vol_window:-1] if len(vols) > vol_window else vols[:-1]
    vol_z = 0.0
    if prior:
        mean = sum(prior) / len(prior)
        var = sum((v - mean) ** 2 for v in prior) / len(prior)
        sd = var ** 0.5
        if sd > 0:
            vol_z = (vols[-1] - mean) / sd

    # Breakout vs the prior range (current bar excluded from the comparison).
    cut = max(0, len(closes) - 1 - lookback)
    prior_closes = closes[cut:-1]
    new_high = bool(prior_closes) and price > max(prior_closes)
    new_low = bool(prior_closes) and price < min(prior_closes)

    # Position within the recent high-low range (0 = at the low, 1 = at the high).
    seg_lo = min(lows[-lookback:])
    seg_hi = max(highs[-lookback:])
    rng = seg_hi - seg_lo
    range_pos = (price - seg_lo) / rng if rng > 0 else 0.5

    # Signed consecutive same-direction closes (+N up, -N down) from the last bar.
    streak = 0
    if len(closes) >= 2:
        def direction(i: int) -> int:
            if closes[i] > closes[i - 1]:
                return 1
            if closes[i] < closes[i - 1]:
                return -1
            return 0

        last_dir = direction(len(closes) - 1)
        if last_dir != 0:
            count = 0
            for i in range(len(closes) - 1, 0, -1):
                if direction(i) == last_dir:
                    count += 1
                else:
                    break
            streak = last_dir * count

    return {
        "ts": int(candles[-1][0]),
        "price": price,
        "mom_pct": round(mom_pct, 2),
        "vol_z": round(vol_z, 2),
        "new_high": new_high,
        "new_low": new_low,
        "streak": streak,
        "range_pos": round(range_pos, 3),
        "pump": mom_pct >= pump_pct,
        "dump": mom_pct <= -dump_pct,
        "vol_spike": vol_z >= vol_z_thresh,
        "bars": len(candles),
    }


def track_patterns(
    state: dict, symbol: str, snap: dict, *, max_age: int
) -> dict:
    """Update open pattern records for ``symbol`` from its latest snapshot.

    A record opens the cycle a flag turns True and stays open while the flag
    holds; it resolves when the flag clears or the record ages past ``max_age``
    bars. Mutates ``state`` (keyed ``"SYMBOL|pattern"``) and returns newly
    ``opened`` and newly ``resolved`` record copies. Pure bookkeeping — no
    network, no I/O.
    """
    opened: list[dict] = []
    resolved: list[dict] = []
    active = {p for p in PATTERNS if snap.get(p)}
    now = snap["ts"]
    price = float(snap["price"])
    prefix = f"{symbol}|"

    for pat in sorted(active):
        key = prefix + pat
        if key not in state:
            rec = {
                "symbol": symbol,
                "pattern": pat,
                "ts_open": now,
                "price_open": price,
                "max_price": price,
                "min_price": price,
                "bars_open": 0,
            }
            state[key] = rec
            opened.append(dict(rec))

    for key in list(state.keys()):
        if not key.startswith(prefix):
            continue
        rec = state[key]
        rec["bars_open"] += 1
        rec["max_price"] = max(rec["max_price"], price)
        rec["min_price"] = min(rec["min_price"], price)

        reason = None
        if rec["pattern"] not in active:
            reason = "cleared"
        elif rec["bars_open"] >= max_age:
            reason = "timeout"

        if reason:
            po = rec["price_open"]
            rec["ts_close"] = now
            rec["price_close"] = price
            rec["realized_pct"] = round((price / po - 1.0) * 100.0, 2) if po > 0 else 0.0
            rec["mfe_pct"] = round((rec["max_price"] / po - 1.0) * 100.0, 2) if po > 0 else 0.0
            rec["mae_pct"] = round((rec["min_price"] / po - 1.0) * 100.0, 2) if po > 0 else 0.0
            rec["close_reason"] = reason
            resolved.append(dict(rec))
            del state[key]

    return {"opened": opened, "resolved": resolved}


def load_state(path: Path = STATE_FILE) -> dict:
    """Load open-pattern state; tolerant of a missing/empty file."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save_state(state: dict, path: Path = STATE_FILE) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(state, indent=1), encoding="utf-8")


def _append_jsonl(path: Path, row: dict) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, ensure_ascii=False) + "\n")


def scan_cycle(ex, symbols: list[str], state: dict, cfg: WatchConfig,
               alert_fn=None) -> int:
    """One observation pass over ``symbols``; returns symbols snapshotted.

    Fetches recent candles, snapshots the pattern state, records it, and tracks
    pattern outcomes. Read-only: appends JSONL, never trades. Per-symbol fetch
    failures are logged and skipped so one bad pair can't stall the cycle.
    """
    ok = 0
    for symbol in symbols:
        try:
            candles = ex.fetch_ohlcv(symbol, cfg.timeframe, limit=cfg.bars)
        except Exception as e:  # noqa: BLE001
            logger.warning("%s: fetch failed: %s", symbol, e)
            continue
        snap = analyze(
            candles,
            pump_pct=cfg.pump_pct,
            dump_pct=cfg.dump_pct,
            mom_bars=cfg.mom_bars,
            vol_window=cfg.vol_window,
            vol_z_thresh=cfg.vol_z_thresh,
            lookback=cfg.lookback,
        )
        if snap is None:
            logger.info("%s: not enough candles (%d)", symbol, len(candles))
            continue
        ok += 1

        _append_jsonl(SNAPSHOT_FILE, {"symbol": symbol, **snap})
        res = track_patterns(state, symbol, snap, max_age=cfg.max_age)
        for rec in res["resolved"]:
            _append_jsonl(OUTCOME_FILE, rec)

        flags = [p for p in PATTERNS if snap.get(p)]
        logger.info(
            "%-11s $%.10g mom=%+.2f%% volz=%.2f rng=%.2f streak=%+d bars=%d %s",
            symbol, snap["price"], snap["mom_pct"], snap["vol_z"],
            snap["range_pos"], snap["streak"], snap["bars"],
            ",".join(flags) or "-",
        )
        for rec in res["opened"]:
            logger.warning("PATTERN OPEN %s %s @ $%.10g",
                           rec["symbol"], rec["pattern"], rec["price_open"])
        for rec in res["resolved"]:
            logger.info(
                "PATTERN RESOLVED %s %s realized=%+.2f%% mfe=%+.2f%% mae=%+.2f%% (%s, %d bars)",
                rec["symbol"], rec["pattern"], rec["realized_pct"],
                rec["mfe_pct"], rec["mae_pct"], rec["close_reason"], rec["bars_open"],
            )

        if alert_fn is not None:
            for rec in res["opened"]:
                msg = (
                    f"MemecoinsAI pattern: {rec['symbol']} {rec['pattern']} forming "
                    f"@ ${rec['price_open']:.10g} (mom {snap['mom_pct']:+.2f}%, "
                    f"volz {snap['vol_z']:.2f}). Tracking outcome — monitoring only, "
                    f"no orders."
                )
                try:
                    alert_fn(msg)
                except Exception as e:  # noqa: BLE001
                    logger.warning("alert delivery failed: %s", e)

        if cfg.sleep_between > 0:
            time.sleep(cfg.sleep_between)
    return ok


def main() -> None:
    ap = argparse.ArgumentParser(
        description="continuously watch memecoin charts and record pattern outcomes")
    ap.add_argument("--symbols", nargs="*", default=None,
                    help="pairs to watch (default: config.SYMBOL_ALLOWLIST)")
    ap.add_argument("--exchange", default="binance",
                    help="ccxt exchange id (default binance)")
    ap.add_argument("--timeframe", default="15m", help="candle timeframe (default 15m)")
    ap.add_argument("--bars", type=int, default=200, help="candles fetched per cycle")
    ap.add_argument("--interval", type=float, default=300.0,
                    help="seconds between cycles in --loop (default 300)")
    ap.add_argument("--pump-pct", type=float, default=8.0,
                    help="momentum %% for a pump flag (default 8)")
    ap.add_argument("--dump-pct", type=float, default=8.0,
                    help="momentum %% for a dump flag (default 8)")
    ap.add_argument("--mom-bars", type=int, default=8,
                    help="bars over which momentum is measured (default 8)")
    ap.add_argument("--vol-window", type=int, default=48,
                    help="trailing bars for the volume mean/std (default 48)")
    ap.add_argument("--vol-z", type=float, default=2.0,
                    help="volume z-score for a vol_spike flag (default 2)")
    ap.add_argument("--lookback", type=int, default=96,
                    help="bars of prior range for breakouts (default 96)")
    ap.add_argument("--max-age", type=int, default=96,
                    help="bars before an open pattern times out (default 96)")
    ap.add_argument("--once", action="store_true", help="single pass, then exit")
    ap.add_argument("--alert", action="store_true",
                    help="push new-pattern alerts via alerts.py (log-only if unset)")
    args = ap.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=[logging.StreamHandler()],
        force=True,
    )

    from config import SYMBOL_ALLOWLIST, load_env_file  # lazy: keeps import side-effect free
    load_env_file()
    symbols = args.symbols or list(SYMBOL_ALLOWLIST)

    alert_fn = None
    if args.alert:
        try:
            from alerts import TelegramAlerter
            al = TelegramAlerter()
            alert_fn = al.send if al.configured else None
            if alert_fn is None:
                logger.warning("telegram not configured; alerts log-only")
        except Exception as e:  # noqa: BLE001
            logger.warning("telegram unavailable (%s); log-only", e)

    from market_study import make_exchange
    ex = make_exchange(args.exchange)

    cfg = WatchConfig(
        timeframe=args.timeframe, bars=args.bars, pump_pct=args.pump_pct,
        dump_pct=args.dump_pct, mom_bars=args.mom_bars, vol_window=args.vol_window,
        vol_z_thresh=args.vol_z, lookback=args.lookback, max_age=args.max_age,
    )
    state = load_state()
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    logger.info(
        "pattern watcher: %d symbols on %s, timeframe %s, interval %.0fs, exchange %s",
        len(symbols), ", ".join(symbols), cfg.timeframe, args.interval, args.exchange,
    )

    while True:
        ok = scan_cycle(ex, symbols, state, cfg, alert_fn=alert_fn)
        save_state(state)
        logger.info("cycle done: %d/%d snapshotted; %d open patterns tracked",
                    ok, len(symbols), len(state))
        if args.once:
            break
        time.sleep(max(5.0, args.interval))


if __name__ == "__main__":
    main()