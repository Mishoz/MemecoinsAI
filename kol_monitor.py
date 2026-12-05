#!/usr/bin/env python3
"""kol_monitor.py — monitor KOL-associated memecoins (ANSEM, SPX6900, PUMP).

Part of the KOL reputation research (research/kol_reputation.md). Read-only:
polls DexScreener for the watchlist mints (research/kol_watchlist.json) and
alerts on big moves. CEX-listed KOL coins (WIF, BONK, TRUMP) are already
covered by watcher.py's memecoin allowlist on the Binance websocket.

Alert rule (pure, testable): a coin alerts when its own tracked price moved
>= --threshold pct since the last poll, OR the API-reported 1h change is
>= --threshold pct. State persists in data/kol_monitor_state.json.

Usage:
    venv/bin/python kol_monitor.py --once
    venv/bin/python kol_monitor.py --interval 60 --threshold 10 --alert
"""
from __future__ import annotations

import argparse
import json
import logging
import time
import urllib.request
from pathlib import Path

logger = logging.getLogger("kol_monitor")

WATCHLIST_FILE = Path("research/kol_watchlist.json")
LOG_FILE = Path("data/kol_monitor.log")
STATE_FILE = Path("data/kol_monitor_state.json")
UA = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36",
    "Accept": "application/json",
}


def load_watchlist(path: Path = WATCHLIST_FILE) -> list[dict]:
    """Load the KOL coin watchlist; tolerant of a missing/empty file."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    coins = data.get("coins") if isinstance(data, dict) else None
    return [c for c in (coins or []) if isinstance(c, dict) and c.get("mint")]


def best_solana_pair(payload: object) -> dict | None:
    """Pick the most liquid Solana pair from a DexScreener /tokens payload."""
    if not isinstance(payload, dict):
        return None
    pairs = [
        p for p in (payload.get("pairs") or [])
        if isinstance(p, dict) and p.get("chainId") == "solana"
    ]
    if not pairs:
        return None

    def liq(p: dict) -> float:
        v = (p.get("liquidity") or {}).get("usd")
        return float(v) if isinstance(v, (int, float)) else 0.0

    return max(pairs, key=liq)


def pair_price(pair: dict | None) -> float | None:
    """USD price of a DexScreener pair, or None when unusable."""
    if not isinstance(pair, dict):
        return None
    v = pair.get("priceUsd")
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if f > 0 else None


def decide_alert(
    symbol: str, prev_price: float | None, price: float | None,
    chg_h1: object, threshold: float,
) -> str | None:
    """Pure alert rule: tracked delta vs last poll, or API 1h change, >= threshold."""
    if price is None or price <= 0:
        return None
    if prev_price is not None and prev_price > 0:
        delta = (price - prev_price) / prev_price * 100.0
        if abs(delta) >= threshold:
            return f"{symbol} moved {delta:+.2f}% since last poll (${prev_price:.10g} -> ${price:.10g})"
    h1: float | None = None
    if chg_h1 is not None:
        try:
            h1 = float(chg_h1)  # type: ignore[arg-type]
        except (TypeError, ValueError):
            h1 = None
    if h1 is not None and abs(h1) >= threshold:
        return f"{symbol} API 1h change {h1:+.2f}% >= {threshold:.0f}% threshold"
    return None


def fetch_pair(mint: str, timeout: float = 15.0) -> dict | None:
    """DexScreener token lookup -> best Solana pair (None on any failure)."""
    url = f"https://api.dexscreener.com/latest/dex/tokens/{mint}"
    req = urllib.request.Request(url, headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            payload = json.load(r)
    except (OSError, ValueError) as e:  # noqa: BLE001
        logger.warning("dexscreener fetch failed for %s: %s", mint[:12], e)
        return None
    return best_solana_pair(payload)


def load_state(path: Path = STATE_FILE) -> dict:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save_state(state: dict, path: Path = STATE_FILE) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(state, indent=1), encoding="utf-8")


def scan_once(coins: list[dict], state: dict, threshold: float,
              alert=None) -> list[str]:
    """Poll every watchlist coin once; log + return fired alerts."""
    alerts: list[str] = []
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    for coin in coins:
        symbol = str(coin.get("symbol", "?"))
        pair = fetch_pair(str(coin["mint"]))
        if pair is None:
            logger.info("%s: no solana pair (unindexed or delisted?)", symbol)
            continue
        price = pair_price(pair)
        chg = (pair.get("priceChange") or {}).get("h1")
        mcap = pair.get("marketCap")
        liq = (pair.get("liquidity") or {}).get("usd")
        line = (f"{symbol}: ${price:.10g} mcap={mcap} liq={liq} "
                f"chg1h={chg}% chg24h={(pair.get('priceChange') or {}).get('h24')}% "
                f"kol={coin.get('kol', '?')} rep={coin.get('reputation', '?')}")
        logger.info(line)
        msg = decide_alert(symbol, state.get(symbol), price, chg, threshold)
        if msg:
            logger.warning("ALERT %s", msg)
            alerts.append(msg)
            if alert is not None:
                try:
                    alert(msg)
                except Exception as e:  # noqa: BLE001
                    logger.warning("alert delivery failed: %s", e)
        if price is not None:
            state[symbol] = price
        time.sleep(1.2)  # DexScreener rate-limit courtesy
    return alerts


def main() -> None:
    ap = argparse.ArgumentParser(description="monitor KOL-associated memecoins")
    ap.add_argument("--watchlist", type=Path, default=WATCHLIST_FILE)
    ap.add_argument("--interval", type=float, default=60.0,
                    help="seconds between polls (default 60)")
    ap.add_argument("--threshold", type=float, default=10.0,
                    help="alert when a coin moves >= this %% (default 10)")
    ap.add_argument("--once", action="store_true", help="single pass, then exit")
    ap.add_argument("--alert", action="store_true",
                    help="also push alerts via alerts.py Telegram config (log-only if unset)")
    args = ap.parse_args()
    from config import load_env_file  # load .env (Telegram creds) before alerts
    load_env_file()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=[logging.StreamHandler(), logging.FileHandler(LOG_FILE)],
    )
    coins = load_watchlist(args.watchlist)
    if not coins:
        logger.error("watchlist empty or missing: %s", args.watchlist)
        raise SystemExit(2)
    logger.info("monitoring %d KOL coins: %s", len(coins),
                ", ".join(str(c.get("symbol")) for c in coins))

    alert_fn = None
    if args.alert:
        try:
            from alerts import TelegramAlerter
            al = TelegramAlerter()
            alert_fn = al.send if al.configured else None
        except Exception as e:  # noqa: BLE001
            logger.warning("telegram unavailable (%s); log-only", e)

    state = load_state()
    while True:
        scan_once(coins, state, args.threshold, alert_fn)
        save_state(state)
        if args.once:
            break
        time.sleep(max(5.0, args.interval))


if __name__ == "__main__":
    main()