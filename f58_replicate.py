#!/usr/bin/env python3
"""F58 fresh-window replication — incremental, cached, cross-RPC.

Replicates Finding F58 (research/creator_reputation.md): does a token launched by
an ESTABLISHED creator wallet (>7 days old OR >=1,000 lifetime signatures)
graduate at a higher rate than one launched by a young wallet? Original result:
2.87% grad (3.35x lift vs 0.86% baseline), n=383, p=5.7e-4, flag-passing,
multiplicity-robust. This tool re-runs it on the accumulating fresh window
(default since 2026-12-10T04:33Z, the post-verdict cutoff).

Method (per creator_reputation.md + F56):
  - Wallet age + lifetime signature count are fetched per creator via
    getSignaturesForAddress on publicnode + mainnet-beta and MERGED.
    F56: publicnode's signature index is systematically incomplete; mainnet-beta
    is authoritative for <1,000-sig wallets. A wallet with >=1,000 sigs on
    EITHER rpc is "established" by the signature criterion (no age needed).
  - Wallet age at launch = mint created_at - oldest signature blockTime.
  - Established = (sigs >= 1000) OR (age_days > 7).

Incremental + cached: results persist in data/wallet_age_cache.json, so re-runs
(and the auto-wake cron) never refetch a creator. Each run processes up to
--batch creators not yet cached; once the fresh-window cohort is fully cached it
prints the replication verdict and appends it to research/forward_validation_log.md.

READ-ONLY w.r.t. market data (AGENTS.md §8): research scoring only, never a
trade action. The only state written is its own cache + the research log.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.request
import urllib.error
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_OUTCOMES = HERE / "data" / "launch_outcomes.jsonl"
CACHE_PATH = HERE / "data" / "wallet_age_cache.json"
LOG_PATH = HERE / "research" / "forward_validation_log.md"

PUBLICNODE = "https://solana-rpc.publicnode.com"
MAINNET = "https://api.mainnet-beta.solana.com"

ESTABLISHED_SIG_CUT = 1000     # >= this many lifetime sigs => established
ESTABLISHED_AGE_DAYS = 7.0     # OR wallet older than this at launch
DEFAULT_SINCE = "2026-12-10T04:33:00"   # post-verdict cutoff
DEAD_SOL = 1.0                 # max_sol_raised < 1 => dead (tracker convention)


# --------------------------------------------------------------------------- #
# RPC (throttled, with 429 backoff)
# --------------------------------------------------------------------------- #
def rpc_call(url: str, method: str, params, timeout: int = 20, retries: int = 4):
    """JSON-RPC call with exponential backoff on 429/5xx. Returns result or None."""
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    delay = 1.0
    for attempt in range(retries):
        req = urllib.request.Request(url, data=body,
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                resp = json.loads(r.read().decode())
            if "error" in resp:
                return None
            return resp.get("result")
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504):
                time.sleep(delay)
                delay *= 2
                continue
            return None
        except Exception:
            time.sleep(delay)
            delay *= 2
    return None


def fetch_wallet(creator: str, created_at: float) -> dict | None:
    """Fetch + merge creator wallet history. Returns classification dict or None.

    Cross-RPC merge per F56: publicnode first (generous); if it already shows
    >=1,000 sigs the wallet is established by signature count (skip mainnet).
    Otherwise query mainnet-beta (authoritative for <1,000-sig wallets) for the
    true sig count + oldest signature.
    """
    pub = rpc_call(PUBLICNODE, "getSignaturesForAddress", [creator, {"limit": 1000}])
    pub = pub or []
    pub_count = len(pub)

    established = False
    sig_count = pub_count
    oldest_bt = min((s.get("blockTime") or 0) for s in pub) if pub else None

    if pub_count >= ESTABLISHED_SIG_CUT:
        established = True          # signature criterion met on publicnode
        source = "publicnode>=1000"
    else:
        # publicnode incomplete or wallet young -> consult mainnet (throttled)
        time.sleep(0.35)
        main = rpc_call(MAINNET, "getSignaturesForAddress", [creator, {"limit": 1000}])
        main = main or []
        main_count = len(main)
        if main_count >= ESTABLISHED_SIG_CUT:
            established = True
            sig_count = max(pub_count, main_count)
            source = "mainnet>=1000"
        else:
            sig_count = max(pub_count, main_count)
            # oldest across both (mainnet more complete for <1,000 wallets)
            cands = [s.get("blockTime") or 0 for s in (pub + main) if s.get("blockTime")]
            oldest_bt = min(cands) if cands else None
            source = "merged<1000"

    age_days = None
    if oldest_bt:
        age_days = (created_at - oldest_bt) / 86400.0
        if not established and age_days is not None and age_days > ESTABLISHED_AGE_DAYS:
            established = True

    return {
        "creator": creator,
        "sig_count": sig_count,
        "oldest_bt": oldest_bt,
        "age_days": round(age_days, 2) if age_days is not None else None,
        "established": established,
        "source": source,
        "fetched_at": round(time.time(), 1),
    }


# --------------------------------------------------------------------------- #
# cache
# --------------------------------------------------------------------------- #
def load_cache() -> dict:
    if CACHE_PATH.exists():
        try:
            return json.loads(CACHE_PATH.read_text())
        except (json.JSONDecodeError, OSError):
            return {}
    return {}


def save_cache(cache: dict) -> None:
    CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = CACHE_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(cache))
    tmp.replace(CACHE_PATH)


# --------------------------------------------------------------------------- #
# outcomes
# --------------------------------------------------------------------------- #
def parse_since(s: str) -> datetime:
    s = s.replace("Z", "+00:00")
    dt = datetime.fromisoformat(s)
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def load_fresh_outcomes(path: Path, since: datetime) -> list[dict]:
    out = []
    with path.open() as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except json.JSONDecodeError:
                continue
            cr, ca = o.get("creator"), o.get("created_at")
            if not cr or not ca:
                continue
            try:
                dt = datetime.fromtimestamp(float(ca), tz=timezone.utc)
            except (ValueError, OSError, OverflowError):
                continue
            if dt < since:
                continue
            out.append({
                "mint": o.get("mint"),
                "creator": cr,
                "created_at": float(ca),
                "graduated": bool(o.get("graduated")),
                "max_sol": float(o.get("max_sol_raised") or 0.0),
                "symbol": o.get("symbol"),
            })
    return out


# --------------------------------------------------------------------------- #
# stats
# --------------------------------------------------------------------------- #
def binom_p_geq(k: int, n: int, p: float) -> float:
    """P(X >= k) for X ~ Binomial(n, p). scipy if available, else normal approx."""
    if n == 0:
        return 1.0
    try:
        from scipy.stats import binomtest
        return float(binomtest(k, n, p, alternative="greater").pvalue)
    except Exception:
        # normal approximation with continuity correction
        import math
        mu, sd = n * p, math.sqrt(n * p * (1 - p))
        if sd == 0:
            return 1.0 if k <= mu else 0.0
        z = (k - 0.5 - mu) / sd
        return 0.5 * math.erfc(z / math.sqrt(2))


def rate(cohort: list[dict], key: str) -> tuple[int, int, float]:
    n = len(cohort)
    k = sum(1 for o in cohort if o[key])
    return k, n, (k / n * 100 if n else 0.0)


def compute_verdict(fresh: list[dict], cache: dict) -> dict:
    """Join fresh outcomes with wallet classifications; compute F58 replication."""
    # attach classification
    rows = []
    for o in fresh:
        w = cache.get(o["creator"])
        if not w:
            continue
        rows.append({**o, "established": w["established"],
                     "age_days": w.get("age_days"), "sig_count": w.get("sig_count")})
    if not rows:
        return {"n": 0}

    # first-launch-in-window: creator's chronologically first token in the window
    by_creator: dict[str, list[dict]] = {}
    for r in rows:
        by_creator.setdefault(r["creator"], []).append(r)
    for lst in by_creator.values():
        lst.sort(key=lambda r: r["created_at"])
        for i, r in enumerate(lst):
            r["first_launch"] = (i == 0)
            r["in_window_launches"] = len(lst)

    base_k, base_n, base_rate = rate(rows, "graduated")
    est = [r for r in rows if r["established"]]
    yng = [r for r in rows if not r["established"]]
    est_k, est_n, est_rate = rate(est, "graduated")
    yng_k, yng_n, yng_rate = rate(yng, "graduated")
    est_dead = sum(1 for r in est if r["max_sol"] < DEAD_SOL) / est_n * 100 if est_n else 0.0

    lift = (est_rate / base_rate) if base_rate > 0 else float("inf")
    p_val = binom_p_geq(est_k, est_n, base_rate / 100) if est_n else 1.0

    # first-launch refinement (matches F58's "first-launch-in-window" cell)
    fl_est = [r for r in rows if r["established"] and r["first_launch"]]
    fl_k, fl_n, fl_rate = rate(fl_est, "graduated")
    fl_lift = (fl_rate / base_rate) if base_rate > 0 else float("inf")
    fl_p = binom_p_geq(fl_k, fl_n, base_rate / 100) if fl_n else 1.0

    return {
        "n": base_n,
        "baseline_grad_pct": round(base_rate, 3),
        "established": {"n": est_n, "grads": est_k, "grad_pct": round(est_rate, 3),
                        "dead_pct": round(est_dead, 1), "lift": round(lift, 2), "p": p_val},
        "young": {"n": yng_n, "grads": yng_k, "grad_pct": round(yng_rate, 3)},
        "first_launch_established": {"n": fl_n, "grads": fl_k, "grad_pct": round(fl_rate, 3),
                                     "lift": round(fl_lift, 2), "p": fl_p},
        "uncached": len(fresh) - len(rows),
    }


# --------------------------------------------------------------------------- #
# log
# --------------------------------------------------------------------------- #
def append_log(v: dict, since: str, total_uncached: int) -> None:
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines = [
        f"\n## {now} — F58 fresh-window replication (since {since})",
        f"established-wallet cohort: n={v['established']['n']}, "
        f"grad {v['established']['grad_pct']}% ({v['established']['lift']}x vs baseline "
        f"{v['baseline_grad_pct']}%), p={v['established']['p']:.2e}, dead {v['established']['dead_pct']}%",
        f"first-launch established: n={v['first_launch_established']['n']}, "
        f"grad {v['first_launch_established']['grad_pct']}% "
        f"({v['first_launch_established']['lift']}x), p={v['first_launch_established']['p']:.2e}",
        f"young: n={v['young']['n']}, grad {v['young']['grad_pct']}% | "
        f"baseline n={v['n']} grad {v['baseline_grad_pct']}% | uncached creators={total_uncached}",
    ]
    # verdict line — keyed on the F58 cell: FIRST-LAUNCH by an established wallet.
    # (The broad "established" cohort mixes in repeat-launch mints, which F59 shows are
    #  much worse; F58 is specifically the first-launch slice, so that is what the verdict tests.)
    fl = v["first_launch_established"]
    if fl["n"] >= 30 and fl["lift"] >= 2.0 and fl["p"] < 0.01:
        lines.append("VERDICT: F58 REPLICATED — first-launch established-wallet lift holds on the fresh "
                     "window (identification marker; monetization remains closed per T30/T30b).")
    elif fl["n"] < 30:
        lines.append(f"VERDICT: INCONCLUSIVE — first-launch established cohort too small (n={fl['n']}); "
                     "keep accumulating.")
    else:
        lines.append(f"VERDICT: F58 DID NOT REPLICATE — first-launch established lift {fl['lift']}x "
                     f"(p={fl['p']:.3f}) below the 2x/p<0.01 bar on the fresh window.")
    with LOG_PATH.open("a") as f:
        f.write("\n".join(lines) + "\n")


# --------------------------------------------------------------------------- #
# main
# --------------------------------------------------------------------------- #
def main() -> int:
    ap = argparse.ArgumentParser(description="F58 fresh-window replication (incremental, cached).")
    ap.add_argument("--outcomes", default=str(DEFAULT_OUTCOMES))
    ap.add_argument("--since", default=DEFAULT_SINCE)
    ap.add_argument("--batch", type=int, default=100, help="max creators to fetch this run")
    ap.add_argument("--full", action="store_true", help="process ALL uncached creators")
    ap.add_argument("--no-fetch", action="store_true", help="skip RPC; verdict from cache only")
    args = ap.parse_args()

    since = parse_since(args.since)
    fresh = load_fresh_outcomes(Path(args.outcomes), since)
    cache = load_cache()

    unique_creators = {o["creator"] for o in fresh}
    uncached = [c for c in unique_creators if c not in cache]
    print(f"fresh-window outcomes: {len(fresh)} | unique creators: {len(unique_creators)} | "
          f"uncached: {len(uncached)} | cache size: {len(cache)}")

    # fetch batch (incremental, throttled)
    if not args.no_fetch and uncached:
        targets = uncached if args.full else uncached[:args.batch]
        cmap = {o["creator"]: o["created_at"] for o in fresh}
        fetched = 0
        for i, cr in enumerate(targets):
            w = fetch_wallet(cr, cmap[cr])
            if w:
                cache[cr] = w
                fetched += 1
            if (i + 1) % 25 == 0:
                save_cache(cache)   # checkpoint
                print(f"  fetched {i+1}/{len(targets)} ...", flush=True)
        save_cache(cache)
        print(f"fetched {fetched}/{len(targets)} creators this run.")

    # verdict from cache
    v = compute_verdict(fresh, cache)
    if v.get("n", 0) == 0:
        print("no cached creators yet — nothing to score.")
        return 0

    remaining = sum(1 for o in fresh if o["creator"] not in cache)
    print(f"\n=== F58 replication (since {args.since}) ===")
    print(f"baseline: n={v['n']} grad {v['baseline_grad_pct']}%")
    e = v["established"]
    print(f"ESTABLISHED (>7d or >=1000 sigs): n={e['n']} grads={e['grads']} "
          f"grad {e['grad_pct']}% ({e['lift']}x) p={e['p']:.2e} dead {e['dead_pct']}%")
    y = v["young"]
    print(f"young: n={y['n']} grads={y['grads']} grad {y['grad_pct']}%")
    fl = v["first_launch_established"]
    print(f"first-launch established: n={fl['n']} grads={fl['grads']} "
          f"grad {fl['grad_pct']}% ({fl['lift']}x) p={fl['p']:.2e}")
    print(f"uncached creators remaining: {remaining}")

    append_log(v, args.since, remaining)
    print(f"\nappended verdict to {LOG_PATH}")
    return 0


if __name__ == "__main__":
    sys.exit(main())