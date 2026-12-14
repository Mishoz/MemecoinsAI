#!/usr/bin/env python3
"""postgrad_dex_tracker.py — capture what happens AFTER a launch graduates.

launch_trajectories.jsonl ENDS at graduation, so the lottery's "sell at the last
pre-graduation snapshot" payoff has never been checked against the DEX phase.
This daemon polls DexScreener (free, keyless) for every graduated mint and logs
the post-graduation market cap / liquidity / volume, joined with the pre-grad
peak_mcap_sol from launch_outcomes.jsonl. Over time this answers: do graduates
hold their value into the DEX, or dump?

Read-only, no orders, fake data only. Output: data/postgrad_dex.jsonl
"""
from __future__ import annotations
import json
import os
import time
import urllib.request

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "data")
OUT = os.path.join(DATA, "postgrad_dex.jsonl")
OUTCOMES = os.path.join(DATA, "launch_outcomes.jsonl")
UA = {"User-Agent": "Mozilla/5.0 (postgrad research)"}
POLL_PER_CYCLE = 30          # rotate through graduated mints, this many/cycle
SOL_SYM = "SOLUSDT"


def http_json(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=25) as r:
        return json.loads(r.read())


def load_graduated():
    """mint -> {symbol, peak_mcap_sol, initial_mcap_sol} for graduated launches."""
    out = {}
    if not os.path.exists(OUTCOMES):
        return out
    for line in open(OUTCOMES):
        try:
            d = json.loads(line)
        except Exception:
            continue
        if d.get("graduated") and d.get("mint"):
            out[d["mint"]] = {
                "symbol": d.get("symbol"),
                "peak_mcap_sol": d.get("peak_mcap_sol"),
                "initial_mcap_sol": d.get("initial_mcap_sol"),
            }
    return out


def sol_price():
    return float(http_json(
        f"https://api.binance.com/api/v3/ticker/price?symbol={SOL_SYM}")["price"])


def fetch_pair(mint):
    d = http_json(f"https://api.dexscreener.com/latest/dex/tokens/{mint}")
    pairs = d.get("pairs") or []
    if not pairs:
        return None
    # prefer the SOL-quoted pumpswap pair, else the highest-liquidity pair
    best = None
    for p in pairs:
        if p.get("quoteToken", {}).get("symbol") == "SOL":
            best = p
            break
    if best is None:
        best = max(pairs, key=lambda p: (p.get("liquidity") or {}).get("usd") or 0)
    return best


def main():
    os.makedirs(DATA, exist_ok=True)
    grad = load_graduated()
    if not grad:
        print("no graduated mints found yet")
        return
    mints = sorted(grad.keys())
    cursor_path = os.path.join(DATA, "postgrad_cursor.json")
    cursor = 0
    if os.path.exists(cursor_path):
        try:
            cursor = int(json.load(open(cursor_path)).get("cursor", 0))
        except Exception:
            cursor = 0
    try:
        sol = sol_price()
    except Exception as exc:  # noqa: BLE001
        print(f"SOL price fetch failed: {exc}")
        return

    n = 0
    for i in range(POLL_PER_CYCLE):
        mint = mints[(cursor + i) % len(mints)]
        meta = grad[mint]
        try:
            p = fetch_pair(mint)
        except Exception as exc:  # noqa: BLE001
            print(f"{mint[:8]} fetch err {exc}")
            continue
        if not p:
            continue
        liq = (p.get("liquidity") or {}).get("usd")
        vol24 = (p.get("volume") or {}).get("h24")
        mcap_usd = p.get("marketCap") or p.get("fdv")
        price_usd = p.get("priceUsd")
        price_native = p.get("priceNative")
        # approximate retention: current post-grad mcap (in SOL) / pre-grad peak
        approx_ret = None
        if mcap_usd and sol and meta.get("peak_mcap_sol"):
            post_grad_mcap_sol = float(mcap_usd) / sol
            approx_ret = post_grad_mcap_sol / float(meta["peak_mcap_sol"])
        rec = {
            "ts": int(time.time()), "mint": mint, "symbol": meta.get("symbol"),
            "dex": p.get("dexId"), "post_grad_mcap_usd": mcap_usd,
            "post_grad_fdv_usd": p.get("fdv"), "price_usd": price_usd,
            "price_native_sol": price_native, "liquidity_usd": liq,
            "vol24_usd": vol24, "sol_usd": sol,
            "pre_grad_peak_mcap_sol": meta.get("peak_mcap_sol"),
            "pre_grad_initial_mcap_sol": meta.get("initial_mcap_sol"),
            "approx_retention_vs_peak": approx_ret,
        }
        with open(OUT, "a") as f:
            f.write(json.dumps(rec) + "\n")
        n += 1
    cursor = (cursor + POLL_PER_CYCLE) % len(mints)
    with open(cursor_path, "w") as f:
        json.dump({"cursor": cursor, "n_graduated": len(mints)}, f)
    print(f"postgrad cycle: sampled {n}/{POLL_PER_CYCLE} of {len(mints)} "
          f"graduates; cursor {cursor}")


if __name__ == "__main__":
    main()