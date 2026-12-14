#!/usr/bin/env python3
"""funding_carry_tracker.py — live perp-funding carry dataset.

funding_carry_test.py established carry is procyclical (~5-7%/yr, defensive).
This daemon logs the CURRENT Binance perp funding rate for the core symbols each
cycle, building a live forward dataset and an annualized-carry estimate for a
hypothetical $10k perp-long sleeve. Confirms whether the carry regime still pays
and feeds a defensive carry sleeve if it does. Read-only, fapi public, no keys.
Output: data/funding_carry_live.jsonl
"""
from __future__ import annotations
import json
import os
import time
import urllib.request

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "data")
OUT = os.path.join(DATA, "funding_carry_live.jsonl")
UA = {"User-Agent": "Mozilla/5.0 (funding research)"}
SYMBOLS = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "XRPUSDT", "DOGEUSDT"]
NOTIONAL = 10000.0          # hypothetical perp-long sleeve for carry estimate


def http_json(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=25) as r:
        return json.loads(r.read())


def main():
    os.makedirs(DATA, exist_ok=True)
    ts = int(time.time())
    rows = []
    for sym in SYMBOLS:
        try:
            d = http_json(
                f"https://fapi.binance.com/fapi/v1/premiumIndex?symbol={sym}")
        except Exception as exc:  # noqa: BLE001
            print(f"{sym} err {exc}")
            continue
        rate = float(d.get("lastFundingRate") or 0)
        mark = float(d.get("markPrice") or 0)
        idx = float(d.get("indexPrice") or 0)
        next_t = d.get("nextFundingTime")
        # annualized carry if you were perp-long and funding stays at this rate
        ann_carry_pct = rate * 3 * 365 * 100          # 3 funding intervals/day
        carry_per_interval_usd = rate * NOTIONAL
        rows.append({
            "ts": ts, "symbol": sym, "funding_rate": rate,
            "mark_price": mark, "index_price": idx,
            "next_funding_ts": next_t,
            "ann_carry_pct": ann_carry_pct,
            "carry_per_interval_usd": carry_per_interval_usd,
        })
    if rows:
        with open(OUT, "a") as f:
            for r in rows:
                f.write(json.dumps(r) + "\n")
    avg = sum(r["ann_carry_pct"] for r in rows) / len(rows) if rows else 0
    print(f"funding cycle: {len(rows)} symbols, avg annualized carry {avg:+.2f}%")


if __name__ == "__main__":
    main()