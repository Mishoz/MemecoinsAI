# Launch-Window Dynamics — Rug vs Hold (observational)

Status: MEASURED (observational, post-fix clean data). NOT a trading rule and
NOT a buy signal. Small sample — directional only, do not generalize.

Sample: ~44 active pump.fun launches (>=2 SOL raised on the bonding curve),
tracked across the 30-minute launch window on 2026-12-06, AFTER the graduation
sanity-floor fix (commit 4b2aaee). 262 mints were tracked in total, but most
never raised >=2 SOL (dead / unbought) and are excluded here.

Data source: launch_tracker.py bonding-curve reads (real SOL raised + mcap
proxy) fed by PumpPortal `subscribeNewToken`. Clean dataset:
`data/launch_trajectories.jsonl` (~17k rows), `data/launch_outcomes.jsonl`
(169 rows after quarantining 4 false-graduation anomalies).

## Findings

1. **Rug rate is very high.** 33 of 44 active tokens (~75%) lost >=70% of their
   peak SOL-raised within the 30-min window.

2. **Collapse timing — a 5-min watch is not enough.** Of the 33 rugs, the 50%+
   collapse from peak happened: within the first 5 min → 20 (61%); 5–15 min → 11
   (33%); after 15 min → 2 (6%). A ~15-minute continuous watch would flag ~94%
   of rugs; a 5-minute-only watch misses ~39% of them (the mid/late dumpers).

3. **Early drawdown is a strong rug predictor.** Tokens that drop >=60% within
   the first 5 minutes rug at ~95% (20 of 21). Minimal early drawdown (<10%) is
   better (~33% hold) but still ~60% rug — late dumpers exist, so "no early
   crash" is necessary, not sufficient.

4. **Clean holds are rare (~10%).** DIMBULL, CHIMGUEST and "the three" never
   collapsed 50%+ and held their SOL across the full window. GLOOP is NOT a clean
   hold: it crashed ~77% at 163s then recovered (volatile, bad entry despite a
   good final kept%).

5. **Launch size does NOT predict outcome.** Rugs raised anywhere from 0.03 to
   67.6 SOL; holds raised 2–20 SOL. The biggest raiser (PQSB, 67.6 SOL) went to
   0. The predictive signal is post-launch collapse behaviour, not how much was
   raised at launch.

## Caveats

- n is small (~44 active) and the dataset is live/growing; counts shift as the
  tracker runs.
- 4 of the 9 "holds" (kept>70%) are under-sampling artefacts — only 1–4
  snapshots, so kept=100% is unverified: COMB, Kaonashi, Miller, JACK.
- **Metric disagreement:** L=ARP held 78.5% of peak SOL-raised but its mcap proxy
  fell ~83%. SOL-raised and price-based "hold" metrics can diverge; treat such
  cases as ambiguous, not clean holds.
- mcap here is a bonding-curve proxy (~6% calibration against PumpPortal), not a
  DEX price. Pre-graduation tokens are not indexed on DexScreener.
- "held" means no 50%+ collapse was observed in the window — not a prediction,
  not an endorsement, not financial advice.

## Actionable (research only)

- Watch the first ~15 minutes continuously. A >=60% drop inside the first 5
  minutes is a strong AVOID signal (~95% rug). A token that never collapses and
  holds steady SOL is a rare (~10%) clean hold, identifiable only after the fact.