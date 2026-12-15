#!/usr/bin/env python3
"""Score Axiom callout feed performance.

Reads data/axiom_callouts.jsonl (mint, mc_usd at call time, ts). For calls
younger than SCORE_MAX_AGE_H (default 48h) that haven't been scored, fetches
the token's current FDV/price from the free DexScreener batch endpoint and
computes the outcome vs the MC recorded at call time. Appends scored rows to
data/axiom_callout_scores.jsonl and prints a rolling per-caller summary.

No API key, no wallet — public REST only (PROGRAM_STATUS.md §8).
"""
import json
import os
import time
import urllib.request
from datetime import datetime, timezone

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
CALLS = os.path.join(DATA_DIR, "axiom_callouts.jsonl")
SCORES = os.path.join(DATA_DIR, "axiom_callout_scores.jsonl")
CYCLE = int(os.environ.get("SCORE_CYCLE", "900"))
MAX_AGE_H = float(os.environ.get("SCORE_MAX_AGE_H", "48"))
BATCH = 30


def log(msg):
    print("[%s] %s" % (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), msg), flush=True)


def fetch_batch(mints):
    """DexScreener v1 batch: up to 30 tokens per call. Returns {mint: {fdv, priceUsd}}."""
    out = {}
    url = "https://api.dexscreener.com/tokens/v1/solana/" + ",".join(mints[:BATCH])
    req = urllib.request.Request(url, headers={"User-Agent": "MemecoinsAI/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            data = json.loads(r.read().decode())
        if isinstance(data, list):
            for tok in data:
                base = tok.get("baseToken") or {}
                if base.get("address"):
                    out[base["address"]] = {
                        "fdv": tok.get("fdv") or tok.get("marketCap"),
                        "priceUsd": tok.get("priceUsd"),
                        "pairUrl": (tok.get("url") or ""),
                    }
    except Exception as e:
        log("dexscreener batch failed: %r" % (e,))
    return out


def main():
    log("scorer up; cycle=%ds; maxAge=%.0fh" % (CYCLE, MAX_AGE_H))
    while True:
        scored = set()
        if os.path.exists(SCORES):
            with open(SCORES) as fh:
                for line in fh:
                    try:
                        r = json.loads(line)
                        scored.add((r.get("call_id"), r.get("bucket")))
                    except Exception:
                        pass
        pending = []
        now = time.time()
        if os.path.exists(CALLS):
            with open(CALLS) as fh:
                for line in fh:
                    try:
                        r = json.loads(line)
                    except Exception:
                        continue
                    if not r.get("mint") or not r.get("mc_usd"):
                        continue
                    age_h = (now - datetime.fromisoformat(r["ts"]).timestamp()) / 3600.0
                    if not (0 <= age_h <= MAX_AGE_H):
                        continue
                    bucket = "final" if age_h >= 20 else "early"
                    if (r.get("call_id"), bucket) in scored:
                        continue
                    r["_bucket"] = bucket
                    pending.append(r)
        if pending:
            results = {}
            for i in range(0, len(pending), BATCH):
                chunk = [r["mint"] for r in pending[i:i + BATCH]]
                results.update(fetch_batch(chunk))
                time.sleep(1.2)
            with open(SCORES, "a") as fh:
                for r in pending:
                    d = results.get(r["mint"])
                    if not d or not d.get("fdv"):
                        continue
                    outcome = d["fdv"] / r["mc_usd"] - 1.0
                    row = dict(r)
                    row.pop("_bucket", None)
                    row["bucket"] = r.get("_bucket")
                    row["scored_ts"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
                    row["age_h"] = round((now - datetime.fromisoformat(r["ts"]).timestamp()) / 3600.0, 2)
                    row["fdv_now"] = d["fdv"]
                    row["outcome"] = round(outcome, 4)
                    fh.write(json.dumps(row) + "\n")
            log("scored %d of %d pending calls" % (len(results), len(pending)))
        else:
            log("nothing to score")
        # rolling summary (per bucket, so early momentum and final outcomes stay separate)
        if os.path.exists(SCORES):
            per = {}
            with open(SCORES) as fh:
                for line in fh:
                    try:
                        r = json.loads(line)
                    except Exception:
                        continue
                    c = r.get("caller") or "?"
                    b = r.get("bucket") or "early"
                    o = r.get("outcome")
                    if o is None:
                        continue
                    a = per.setdefault((b, c), [0, 0.0, 0])
                    a[0] += 1
                    a[1] += o
                    a[2] += 1 if o > 0 else 0
            if per:
                for bucket in ("early", "final"):
                    rows_b = {k: v for k, v in per.items() if k[0] == bucket}
                    if not rows_b:
                        continue
                    log("PER-CALLER SUMMARY [%s] (n, mean outcome, wins):" % bucket)
                    for (b, c), a in sorted(rows_b.items(), key=lambda kv: -kv[1][0])[:15]:
                        log("  %-20s n=%-4d mean=%+.1f%% win=%.0f%%" % (c, a[0], 100 * a[1] / a[0], 100 * a[2] / a[0]))
        time.sleep(CYCLE)


if __name__ == "__main__":
    main()