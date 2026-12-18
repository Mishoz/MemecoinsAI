#!/usr/bin/env python3
"""Independent proof v2: recompute neargrad trades' mcap claims from raw
market data (DexScreener pool discovery + GeckoTerminal OHLCV), NOT our
curve formula. Writes data/proof_report.json for the /proof dashboard page."""
import json, os, time, random, datetime, urllib.request

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "data")
SOL_USD = 56.49
TOL = 0.25

def get(url, tries=4):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "memecoins-proof/1.0",
                                                       "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=15) as f:
                return json.loads(f.read())
        except Exception as e:
            if i < tries - 1:
                time.sleep(3 + i * 4)
                continue
            return {"err": str(e)[:80]}

def parse_ts(t):
    if t is None:
        return None
    if isinstance(t, (int, float)):
        return float(t)
    s = str(t).strip()
    if s.isdigit():
        return float(s)
    try:
        return datetime.datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()
    except Exception:
        return None

def find_pool(mint):
    d = get("https://api.dexscreener.com/tokens/v1/solana/" + mint)
    pairs = d if isinstance(d, list) else (d.get("pairs") or [])
    pairs = [p for p in pairs if p.get("chainId") == "solana" and p.get("pairAddress")]
    if not pairs:
        return None
    best = max(pairs, key=lambda p: (p.get("liquidity") or {}).get("usd") or 0)
    return best.get("pairAddress")

def fetch_candles(pool, prefer_minute=False):
    order = (("minute", 1000), ("hour", 1000)) if prefer_minute else (("hour", 1000), ("minute", 1000))
    for bucket, limit in order:
        d = get("https://api.geckoterminal.com/api/v2/networks/solana/pools/" + pool
                + "/ohlcv/" + bucket + "?limit=%d&currency=usd" % limit)
        attrs = ((d.get("data") or {}).get("attributes") or {}).get("ohlcv_list") or []
        candles = [[int(a[0]), float(a[1]), float(a[2]), float(a[3]), float(a[4])]
                   for a in attrs if a and len(a) >= 5]
        if len(candles) >= 2:
            candles.sort(key=lambda c: c[0])
            return candles
    return []

def fetch_supply(pool):
    d = get("https://api.geckoterminal.com/api/v2/networks/solana/pools/" + pool)
    a = ((d.get("data") or {}).get("attributes") or {})
    fdv = a.get("fdv_usd")
    px = a.get("base_token_price_usd")
    if isinstance(a.get("base_token_price"), dict):
        px = a["base_token_price"].get("usd")
    try:
        if fdv and px and float(px) > 0:
            return float(fdv) / float(px), False
    except Exception:
        pass
    return 1.0e9, True

def candle_at(candles, ts):
    """Candle covering ts (last one starting at/before ts+60s).
    Returns (cts, low, high, close) or None."""
    if not candles or ts is None:
        return None
    best = None
    for c in candles:
        cts = c[0] / 1000 if c[0] > 1e12 else c[0]
        if cts <= ts + 60 and (best is None or cts > best[0]):
            best = (cts, float(c[3]), float(c[2]), float(c[4]))
    return best

def verify_trade(t):
    mint = t.get("mint")
    out = {"symbol": t.get("symbol"), "mint": mint, "reason": t.get("exit_reason"),
           "ts": t.get("exited_ts") or t.get("exited_iso")}
    if not mint:
        out["status"] = "NO_MINT"
        return out
    pool = find_pool(mint)
    if not pool:
        out["status"] = "NO_POOL"
        return out
    ent_ts = parse_ts(t.get("entered_ts")) or parse_ts(t.get("entered_iso"))
    ex_ts = parse_ts(t.get("exited_ts")) or parse_ts(t.get("exited_iso"))
    recent = bool(ex_ts) and (time.time() - ex_ts) < 12 * 3600
    candles = fetch_candles(pool, prefer_minute=recent)
    if not candles:
        out["status"] = "NO_CANDLES"
        return out
    supply, assumed = fetch_supply(pool)
    t0 = (candles[0][0] / 1000 if candles[0][0] > 1e12 else candles[0][0])
    t1 = (candles[-1][0] / 1000 if candles[-1][0] > 1e12 else candles[-1][0])
    covered = (ent_ts is None or t0 - 60 <= ent_ts <= t1 + 60) and \
              (ex_ts is None or t0 - 60 <= ex_ts <= t1 + 60)
    ce = candle_at(candles, ent_ts)
    cx = candle_at(candles, ex_ts)
    rec_entry = t.get("entry_mcap")
    rec_exit = t.get("exit_mcap")
    ind_entry = round(ce[3] * supply / SOL_USD, 2) if ce else None
    ind_exit = round(cx[3] * supply / SOL_USD, 2) if cx else None
    rng_e = [round(ce[1] * supply / SOL_USD, 2), round(ce[2] * supply / SOL_USD, 2)] if ce else None
    rng_x = [round(cx[1] * supply / SOL_USD, 2), round(cx[2] * supply / SOL_USD, 2)] if cx else None

    def side(rec, rng):
        """PASS if the recorded mcap actually traded inside that candle's real range."""
        if not rec or not rng:
            return None, None
        lo, hi = rng
        if lo * 0.95 <= rec <= hi * 1.05:
            return True, 0.0
        if rec < lo:
            return False, round((lo - rec) / max(lo, 0.1) * 100, 1)
        return False, round((rec - hi) / max(hi, 0.1) * 100, 1)

    e_in, e_err = side(rec_entry, rng_e)
    x_in, x_err = side(rec_exit, rng_x)
    out.update({"independent_entry_mcap_sol": ind_entry, "independent_exit_mcap_sol": ind_exit,
                "independent_entry_candle_range_sol": rng_e, "independent_exit_candle_range_sol": rng_x,
                "recorded_entry_mcap_sol": rec_entry, "recorded_exit_mcap_sol": rec_exit,
                "candle_window_utc": [datetime.datetime.utcfromtimestamp(t0).strftime("%m-%d %H:%M"),
                                      datetime.datetime.utcfromtimestamp(t1).strftime("%m-%d %H:%M")],
                "supply_assumed": assumed})
    sides = [s for s in (e_in, x_in) if s is not None]
    errs = [e for e in (e_err, x_err) if e is not None]
    out["entry_error_pct"] = e_err
    out["exit_error_pct"] = x_err
    out["max_error_pct"] = max(errs) if errs else None
    if not sides:
        out["status"] = "NO_DATA"
    elif not covered:
        out["status"] = "OUT_OF_RANGE"
    else:
        out["status"] = "PASS" if all(sides) else "FAIL"
    stake, proceeds = t.get("stake"), t.get("final_proceeds")
    if stake and proceeds is not None:
        rec = t.get("net_pnl")
        rec = (proceeds - stake) if rec is None else rec
        out["pnl_arith_ok"] = abs((proceeds - stake) - rec) < 0.01
    return out

def main():
    rows = [json.loads(l) for l in open(os.path.join(DATA, "neargrad_trades.jsonl")) if l.strip()]
    closed = [r for r in rows if r.get("mint") and (r.get("exit_mcap") or r.get("exit_reason"))]
    random.seed(42)
    recent = closed[-25:]
    older = closed[:-25]
    sample = recent + (random.sample(older, min(15, len(older))) if older else [])
    results = []
    for i, t in enumerate(sample):
        r = verify_trade(t)
        results.append(r)
        print("[%d/%d] %s -> %s (err %s%%)" % (i + 1, len(sample), r.get("symbol"),
              r.get("status"), r.get("max_error_pct")), flush=True)
        time.sleep(2)
    npass = sum(1 for r in results if r.get("status") == "PASS")
    nfail = sum(1 for r in results if r.get("status") == "FAIL")
    errs = [r["max_error_pct"] for r in results
            if r.get("max_error_pct") is not None and r.get("status") in ("PASS", "FAIL")]
    report = {"generated_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
              "source": "DexScreener pool + GeckoTerminal OHLCV (independent of our curve formula)",
              "tolerance_pct": 5.0, "n_sampled": len(results),
              "n_pass": npass, "n_fail": nfail,
              "median_error_pct": sorted(errs)[len(errs) // 2] if errs else None,
              "trades": results}
    with open(os.path.join(DATA, "proof_report.json"), "w") as f:
        json.dump(report, f, indent=1)
    print("SUMMARY: %d sampled, %d PASS, %d FAIL, median error %s%%"
          % (len(results), npass, nfail, report["median_error_pct"]), flush=True)

if __name__ == "__main__":
    main()
