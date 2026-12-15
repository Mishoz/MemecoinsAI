# Post-Graduation DEX Retention — first findings (2026-12-14)

## Question
`launch_trajectories.jsonl` ENDS at graduation, so the lottery's "sell at the
last pre-graduation snapshot" payoff was never checked against the DEX phase.
`postgrad_dex_tracker.py` (daemon) polls DexScreener for graduated mints. First
353-graduate sample analyzed.

## Finding: graduates collapse after graduation, universally
- Pre-graduation peak `mcap_sol` (bonding-curve notional): median **2,817 SOL**.
- Post-graduation DEX mcap: median **21 SOL** (~$1,200). Median 24h volume $42.
- **Retention vs pre-grad peak: median 0.0087 (0.87%).**
- **94% of graduates (333/353) lose >90%** of their peak value after graduation.
- Only **2% (7/353) retain >=50%** — the genuine survivors. Real ones have real
  volume: BEAT 5.4x (vol24 $1.2M), X 6.2x (vol24 $619K). One outlier (juan,
  316x, $111M mcap but vol24 $42) is likely a stale/illiquid artifact — do not
  trust single outliers.

## Does the early-momentum filter predict post-grad survival? NO.
Joined post-grad retention with early SOL raised (first 300s):
| early SOL | n | median retention | survive (>=0.5x) |
|---|---|---|---|
| <20 | 11 | 0.0079 | 9% |
| 20-40 | 24 | 0.0090 | 0% |
| 40-60 | 49 | 0.0112 | 6% |
| >=60 | 269 | 0.0085 | **1%** |
The strongest early-momentum bucket (>=60 SOL) has the LOWEST survival. Early
momentum predicts the PRE-graduation win rate (the 20/40 SOL filter's job), but
post-graduation survival is a different game — whether the token becomes a real
project (community/utility/listing), not how strong its launch was.

## Implications
1. **Sell-before-graduation is validated.** Holding past graduation is bad:
   median value falls to ~1% of peak. The lottery's exit-at-last-pre-grad-snapshot
   is the right move; do NOT extend the hold into the DEX.
2. **The bonding-curve peak is a notional, not a market-clearing value.** The
   true post-grad market value is ~1% of the peak. For small lottery stakes the
   in-curve exit is still ~executable (the curve buys), so the +183% EV is not
   directly invalidated — but the peak mcap overstates what the "market" ever
   truly paid. Treat the lottery EV as an upper bound on realizable value.
3. **The ~2% survivors are not predictable from early momentum.** A
   "hold-the-survivors" strategy would need a post-launch signal (community,
   listing, holder growth), not a launch-momentum filter.

## Caveats
- Sample is 353 of 410 graduates; low buckets have small n (11-49).
- Corpus graduates span months; very recent graduates have had less time to
  bleed and might look different. Re-check as the tracker accumulates.
- Retention mixes a historical peak (SOL) with a current DEX value (USD/SOL);
  first-order approximation, not a tick-perfect mark-to-market.
- DexScreener mcap = price x supply on thin liquidity can be noisy; the
  >=50% survivor set should be re-verified against liquidity/volume, not mcap.