#!/usr/bin/env python3
"""
OFFENSIVE-EDGE FIRST PASS — entry-conditional payoff side.

Question: for tokens that GRADUATE, does buying at launch and holding produce a
payoff large enough that a low-win-rate / high-payoff strategy could be +EV?

This is the PAYOFF side only (E[return | graduate]). It is joined onto the known
graduation rate of the sustained rule to estimate EV; non-graduate loss is assumed
~ -100% (rug), which is conservative.

Scope / honesty:
- postgard_outcomes covers GRADUATES only -> this pass cannot see non-grad losses
  directly; those are modeled as -100% in the EV note, not measured here.
- Price-basis caveat: price_at_* in postgard_outcomes are POST-graduation snapshots;
  entry_price_usd is the LAUNCH entry. graduation_multiple bridges them cleanly
  (launch -> graduation). peak_multiple is best-case. Post-grad 1m/5m/... horizons
  are reported but their exact reference (grad vs launch) needs confirmation.
- Read-only research scoring (AGENTS.md §8). Never a trade action.
"""
import pyarrow.parquet as pq
import numpy as np

BASE = "data/external/pumpfun_corpus"
tok = pq.read_table(f"{BASE}/tokens.parquet").to_pylist()
pg  = pq.read_table(f"{BASE}/postgard_outcomes.parquet").to_pylist()
pg_by_mint = {r["mint"]: r for r in pg}

# join graduates
rows = []
for t in tok:
    p = pg_by_mint.get(t["mint"])
    if p is None:
        continue  # graduates only
    entry = t.get("entry_price_usd")
    grad_px = p.get("price_at_grad_usd")
    peak_px = p.get("peak_price_usd")
    if not entry or entry <= 0:
        continue
    grad_mult = (grad_px / entry) if grad_px else None
    peak_mult = (peak_px / entry) if peak_px else None
    # sustained rule (ex-ante, from corpus work): no past rugs, dev>5%, initBuy>1 SOL, not mayhem
    sustained = (
        (t.get("creator_past_rugs") == 0)
        and (t.get("dev_buy_pct") is not None and t.get("dev_buy_pct") > 5)
        and (t.get("initial_buy_sol") is not None and t.get("initial_buy_sol") > 1)
        and (t.get("is_mayhem_mode") in (False, 0, None))
    )
    rows.append((sustained, grad_mult, peak_mult))

def stats(subset, idx):
    vals = [r[idx] for r in rows if r[0] == subset and r[idx] is not None and np.isfinite(r[idx])]
    if not vals:
        return None
    a = np.array(vals)
    return {
        "n": len(a),
        "median": float(np.median(a)),
        "mean": float(np.mean(a)),
        "p25": float(np.percentile(a, 25)),
        "p75": float(np.percentile(a, 75)),
        "p90": float(np.percentile(a, 90)),
        "frac_gt2x": float((a > 2).mean()),
        "frac_gt5x": float((a > 5).mean()),
        "frac_gt10x": float((a > 10).mean()),
    }

print("=== GRADUATE PAYOFF: launch-entry multiples ===\n")
for label, subset in [("ALL graduates", None), ("SUSTAINED-rule", True), ("non-sustained", False)]:
    for metric, idx in [("graduation_mult (launch->grad)", 1), ("peak_mult (launch->peak)", 2)]:
        if subset is None:
            # all: combine both
            g = [r[idx] for r in rows if r[idx] is not None and np.isfinite(r[idx])]
            if not g:
                continue
            a = np.array(g)
            s = {"n": len(a), "median": float(np.median(a)), "mean": float(np.mean(a)),
                 "p90": float(np.percentile(a, 90)),
                 "frac_gt2x": float((a > 2).mean()), "frac_gt5x": float((a > 5).mean()),
                 "frac_gt10x": float((a > 10).mean())}
        else:
            s = stats(subset, idx)
        if s is None:
            continue
        print(f"{label} | {metric}")
        print(f"   n={s['n']}  median={s['median']:.2f}x  mean={s['mean']:.2f}x  p90={s['p90']:.2f}x")
        print(f"   >2x: {s['frac_gt2x']*100:.1f}%   >5x: {s['frac_gt5x']*100:.1f}%   >10x: {s['frac_gt10x']*100:.1f}%")
    print()

# EV sketch: sustained rule EV per launch-buy (1 unit), assuming non-grad = -100%
# grad rate of rule vs base from prior corpus work is needed; approximate with base here.
print("=== EV SKETCH (per 1 unit bought at launch) ===")
print("EV = P(graduate) * E[grad payoff - 1]  +  P(not graduate) * (-1)")
print("Needs the rule's graduation rate (from tokens.parquet) x payoff above.")
print("Payoff side computed above; graduation-rate side requires the full population scan.")