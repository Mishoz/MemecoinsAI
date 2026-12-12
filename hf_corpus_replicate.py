#!/usr/bin/env python3
"""External-corpus replication of R4 / F58 / F70 / T25 on the Slinky21 Pumpfun corpus.

Source (free, self-serve, MIT — AGENTS.md §8 compliant):
  HuggingFace `Slinky21/Pumpfun_Memecoin_Corpus` — 798,430 pump.fun launches,
  33.58M trades, 26.9M snapshots, 1.02M wallets, Jun 5 – Jul 14 2026.
  Companion academic study: Szwajcok et al., "Meme Coin Factories: Uncovering
  Large-Scale Manipulations on pump.fun", CCS 2026 (arXiv:2609.10246).

This is an INDEPENDENT replication window: it predates our forward capture
(Dec 6-12 2026) and predates the Dec-4 block0 fee, so it is a clean external
check on findings our own data converged on. It does NOT replace the pre-registered
forward study (holder_study.py); it corroborates or refines it.

Three replications, all on tokens.parquet (token-level; avoids the trade-level
sol_amount §3.1 trap and the wallet_stats §4 stale-snapshot trap entirely):

  R4-REFINE  Does dev concentration predict graduation, and is it flow-confounded?
             Replicates the R4 strict-bar question (research/holder_study_log.md)
             at 1000x scale. Our forward C3 (>5% dev_share) was a PROVISIONAL
             survivor but flow-confounded (rho=0.718, 0/432 grads below 50 SOL).
             KNOWN_ISSUES handling: exclude top10_pct_suspect (§2.1), use
             dev_buy_pct_corrected (§1.1 mayhem supply bug), flow proxy =
             initial_buy_sol (launch-time buy size — a dev-commitment/demand proxy,
             NOT market-wide flow; labelled precisely to avoid overclaiming).

  F58-EXT    Does a CLEAN creator history predict graduation? External confirmation
             of F58 (established first-launch, 2.72x) and the R2 serial-rug score.
             Uses creator_past_rugs / creator_past_tokens (pre-window creator
             history the corpus builder reconstructed from full trade history).

  T25-CLOSE  Do graduates hold value post-graduation? External confirmation of the
             T25/F37 post-graduation-lottery closure, on postgard_outcomes.parquet
             (5,669 graduated tokens with 1h/6h/24h/36h price paths + liquidity).

KNOWN_ISSUES rules applied (data/external/pumpfun_corpus/KNOWN_ISSUES.md):
  §2.1  exclude top10_pct_suspect rows (bonding-curve-balance leak, 1,486 tokens)
  §1.1  use *_corrected columns (mayhem 2B-supply bug, 12.7% of tokens)
  §7    NEVER use entry_price_20s/30s/1m_usd as features (near-perfect label proxy)
  §4    wallet_stats activity columns are stale — NOT used here (token-level only)
  §4.5  outcome_label has no 'rug'; 'failed' = dead/pump_dump/slow_bleed
  §9    DuckDB USING SAMPLE bug — this script uses pyarrow, not DuckDB

LEAKAGE WARNING: this script reads outcome columns (graduated_at, price_change_*).
It is a REPLICATION/verification tool, never a feature pipeline. Do not wire its
inputs into a live model without re-checking §7.

READ-ONLY w.r.t. market data (AGENTS.md §8): research scoring only, never a trade
action. The only state written is its own JSON artifact + the research log.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
CORPUS = HERE / "data" / "external" / "pumpfun_corpus"
ARTIFACT = HERE / "data" / "hf_corpus_replicate.json"
LOG_PATH = HERE / "research" / "external_corpus_log.md"

# Dev-concentration cells (mirror R4 strict-bar cells, refined by the cross-tab)
DEV_CELLS = [(0.0, 0.5, "dev<=0.5"), (0.5, 5.0, "0.5-5"), (5.0, 10.0, "5-10"), (10.0, 1e9, ">10")]
# Creator-history buckets
RUG_CELLS = [(0, 0, "rugs==0"), (1, 10**9, "rugs>=1")]
PAST_CELLS = [(0, 0, "past==0"), (1, 10, "past1-10"), (11, 100, "past11-100"), (101, 10**9, "past>100")]


def _require_corpus():
    if not (CORPUS / "tokens.parquet").exists():
        sys.exit(
            "corpus not found at %s — download first (see data/external/pumpfun_corpus/README "
            "or quickstart.py). Tokens table is required; postgard for T25-CLOSE." % CORPUS
        )


def load_tokens():
    import pyarrow.parquet as pq
    import pyarrow.compute as pc
    import numpy as np

    t = pq.read_table(
        CORPUS / "tokens.parquet",
        columns=["dev_buy_pct_corrected", "initial_buy_sol", "graduated_at",
                 "top10_pct_suspect", "is_mayhem_mode", "creator_past_rugs", "creator_past_tokens"],
    )
    sus = t.column("top10_pct_suspect").to_numpy(zero_copy_only=False).astype(bool)
    keep = ~sus  # §2.1
    grad = pc.is_valid(t.column("graduated_at")).to_numpy(zero_copy_only=False) & keep
    db = t.column("dev_buy_pct_corrected").to_numpy(zero_copy_only=False).astype(float)
    ibs = t.column("initial_buy_sol").to_numpy(zero_copy_only=False).astype(float)
    cpr = t.column("creator_past_rugs").to_numpy(zero_copy_only=False).astype(float)
    cpt = t.column("creator_past_tokens").to_numpy(zero_copy_only=False).astype(float)
    mayhem = t.column("is_mayhem_mode").to_numpy(zero_copy_only=False).astype(bool)
    return dict(n=t.num_rows, keep=keep, grad=grad, db=db, ibs=ibs, cpr=cpr, cpt=cpt, mayhem=mayhem)


def cell_rate(mask, grad):
    n = int(mask.sum())
    k = int((mask & grad).sum())
    return n, k, (k / n * 100 if n else 0.0)


def r4_refine(D):
    """Dev concentration x launch-time buy size (initial_buy_sol) cross-tab."""
    import numpy as np
    ok = D["keep"] & ~np.isnan(D["db"]) & ~np.isnan(D["ibs"])
    db, ibs, grad = D["db"][ok], D["ibs"][ok], D["grad"][ok]
    base = float(grad.mean() * 100)
    q66 = float(np.quantile(ibs, 2 / 3))
    rows = []
    for flo, fhi, fn in [(0.0, q66, "low+mid"), (q66, 1e9, "high")]:
        for dlo, dhi, dn in DEV_CELLS:
            m = (db > dlo) & (db <= dhi) & (ibs > flo) & (ibs <= fhi)
            n, k, rate = cell_rate(m, grad)
            rows.append(dict(flow=fn, dev_cell=dn, n=n, k=k, rate_pct=round(rate, 3),
                             lift=round(rate / base, 2) if base else 0.0))
    return dict(base_pct=round(base, 3), n=int(ok.sum()), flow_cut_q66_sol=round(q66, 2), cells=rows)


def creator_history(D):
    """Clean-creator gradient (F58 external confirmation)."""
    import numpy as np
    out = {}
    keymap = {"creator_past_rugs": "cpr", "creator_past_tokens": "cpt"}
    for key, cells in [("creator_past_rugs", RUG_CELLS), ("creator_past_tokens", PAST_CELLS)]:
        v = D[keymap[key]]
        grad = D["grad"] & ~np.isnan(v)
        rows = []
        for lo, hi, nm in cells:
            m = D["keep"] & (v >= lo) & (v <= hi) & ~np.isnan(v)
            n, k, rate = cell_rate(m, grad)
            rows.append(dict(bucket=nm, n=n, k=k, rate_pct=round(rate, 3)))
        out[key] = rows
    return out


def t25_close():
    """Post-graduation value persistence (T25/F37 external confirmation)."""
    import numpy as np
    import pyarrow.parquet as pq
    p = pq.read_table(CORPUS / "postgard_outcomes.parquet")
    n = p.num_rows
    ol = p.column("outcome_label").to_pylist()
    from collections import Counter
    label_counts = dict(Counter(ol))

    def num(name):
        if name not in p.schema.names:
            return None
        try:
            return p.column(name).to_numpy(zero_copy_only=False).astype(float)
        except Exception:
            return None

    paths = {}
    for name in ["price_change_1h_pct", "price_change_6h_pct", "price_change_24h_pct", "price_change_36h_pct"]:
        v = num(name)
        if v is not None:
            vv = v[~np.isnan(v)]
            if len(vv):
                paths[name] = dict(n=int(len(vv)), median_pct=round(float(np.median(vv)), 2),
                                   mean_pct=round(float(vv.mean()), 2), frac_positive=round(float((vv > 0).mean()), 3))
    liq = {}
    for name in ["still_liquid_at_24h", "still_liquid_at_48h", "rug_detected"]:
        if name in p.schema.names:
            c = p.column(name).to_numpy(zero_copy_only=False)
            try:
                liq[name] = int(np.nansum(c.astype(float)))
            except Exception:
                liq[name] = int((c == True).sum()) if c.dtype == bool else None
    # 24h path by outcome label
    p24 = num("price_change_24h_pct")
    by_label = {}
    if p24 is not None:
        for lbl in sorted(set(ol)):
            idx = [i for i, x in enumerate(ol) if x == lbl]
            v = p24[idx]
            v = v[~np.isnan(v)]
            if len(v):
                by_label[lbl] = dict(n=int(len(v)), median_24h_pct=round(float(np.median(v)), 1),
                                     mean_24h_pct=round(float(v.mean()), 1), frac_positive=round(float((v > 0).mean()), 2))
    failed = sum(label_counts.get(x, 0) for x in ("dead", "pump_dump", "slow_bleed"))
    sustained = label_counts.get("sustained", 0)
    return dict(n_graduated=n, label_counts=label_counts, failed_label_count=failed,
                failed_pct=round(failed / n * 100, 1) if n else 0.0,
                sustained_count=sustained, sustained_pct=round(sustained / n * 100, 1) if n else 0.0,
                price_paths=paths, liquidity=liq, by_label_24h=by_label)


def render(result):
    L = []
    L.append("# External-corpus replication — Slinky21 Pumpfun corpus (798,430 launches)")
    L.append("")
    L.append("Independent pre-block0 window (Jun 5 – Jul 14 2026). MIT licence, free/self-serve.")
    L.append("")
    r4 = result["r4_refine"]
    L.append("## R4-REFINE — dev concentration x launch-time buy size")
    L.append("Base graduation (suspect-excluded): %.3f%% (n=%d). Flow cut q66 = %.2f SOL." % (r4["base_pct"], r4["n"], r4["flow_cut_q66_sol"]))
    L.append("")
    L.append("| flow | dev cell | n | k | rate | lift |")
    L.append("|---|---|---|---|---|---|")
    for c in r4["cells"]:
        L.append("| %s | %s | %d | %d | %.3f%% | %.2fx |" % (c["flow"], c["dev_cell"], c["n"], c["k"], c["rate_pct"], c["lift"]))
    L.append("")
    L.append("## F58-EXT — clean creator history gradient")
    for key, rows in result["creator_history"].items():
        L.append("- %s: " % key + ", ".join("%s %.3f%% (n=%d)" % (r["bucket"], r["rate_pct"], r["n"]) for r in rows))
    L.append("")
    t = result["t25_close"]
    L.append("## T25-CLOSE — post-graduation value (n=%d graduates)" % t["n_graduated"])
    L.append("- failed (dead/pump_dump/slow_bleed): %d (%.1f%%)" % (t["failed_label_count"], t["failed_pct"]))
    L.append("- sustained: %d (%.1f%%)" % (t["sustained_count"], t["sustained_pct"]))
    for name, p in t["price_paths"].items():
        L.append("- %s: median %.2f%%, mean %.2f%%, frac>0 %.3f" % (name, p["median_pct"], p["mean_pct"], p["frac_positive"]))
    L.append("- liquidity/rug: %s" % json.dumps(t["liquidity"]))
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--append-log", action="store_true", help="append summary to research/external_corpus_log.md")
    args = ap.parse_args()

    _require_corpus()
    D = load_tokens()
    result = dict(
        ts=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        source="Slinky21/Pumpfun_Memecoin_Corpus (HF) + CCS'26 arXiv:2609.10246",
        corpus_tokens=D["n"],
        r4_refine=r4_refine(D),
        creator_history=creator_history(D),
        t25_close=t25_close(),
    )
    ARTIFACT.write_text(json.dumps(result, indent=2))
    text = render(result)
    print(text)
    print("\n[artifact] %s" % ARTIFACT)
    if args.append_log:
        LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        with LOG_PATH.open("a") as f:
            f.write("\n\n---\n\n## Run %s\n\n" % result["ts"])
            f.write(text)
        print("[log] appended %s" % LOG_PATH)


if __name__ == "__main__":
    main()