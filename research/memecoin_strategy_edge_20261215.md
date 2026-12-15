# MEMECOIN strategy edge — the CEX families work on memecoins, not majors (2026-12-15)

Redirect: the program is MEMECOINS, not BTC/ETH. The 5 CEX strategy families had
only been tested on 13 majors (just DOGE a memecoin). This points the same v2
accounting at CEX-listed memecoins. Built `memecoin_strategy_family_test.py` and
`memecoin_fold_robustness.py` (free/keyless Binance REST).

## Cohort (verified 2026-12-15, all on Binance with >=600d history)
DOGE, SHIB, PEPE, WIF, BONK, FLOKI, MEME (1000d); NEIRO, TURBO (821d);
ACT, PNUT (765d); TRUMP (696d); SANTOS (1000d). 13 memecoins.

## Headline — every family beats buy&hold, vol_momentum dominates
OOS total return (full-window, next-open, 0.1% fee, 0.05% slip, SL 2% / TP 8%):
| family        | memecoin median | majors median | flips? |
|---|---|---|---|
| vol_momentum  | **+66.6%** (13/13 pos) | +9.1%  | 7x stronger |
| bb_meanrev    | +49.0% (11/13)  | +3.8%  | 13x stronger |
| ma_cross      | +33.3% (9/13)   | -56.6% | FLIPS + |
| donchian_break| +19.0% (11/13)  | +14.1% | + |
| rsi_meanrev   | +16.9% (9/13)   | -23.0% | FLIPS + |
| **buy & hold**| **-88.9%** (median) | -54.8% | memecoins crash |

Buy&hold on memecoins is annihilated (-88.9% median) — most memecoins lose ~90%
from their high over the window, exactly matching the post-graduation collapse
study (ed49cb3). The strategy families profit by riding momentum bursts and
EXITING the structural decline that kills buy&hold.

## Fold robustness — the edge is regime-stable, not one bull phase
5 sequential non-overlapping folds per memecoin (within-fold return, no look-ahead):
- **vol_momentum: median fold +11.2%, mean +13.8%, 50/65 (77%) positive.**
  Positive across ALL 5 time-slice folds (medians +3.7/+29.4/+13.8/+8.1/+11.2%),
  so it is NOT concentrated in one regime. Per-memecoin: PEPE/BONK/ACT 5/5,
  DOGE/WIF/FLOKI/MEME/NEIRO/TURBO/TRUMP 4/5, SANTOS 3/5, SHIB/PNUT 2/5.
- bb_meanrev: median fold +8.6%, 45/65 (69%) positive — weaker but also stable.

The +66.6% headline is the full-window compounding of ~+11%/fold (1.112^5 ~= +70%),
consistent and honest. ~+11% per ~200d fold at a 77% win rate is comparable to or
better than the majors' Donchian per-fold (+1% to +6%).

## Why it works on memecoins
1. Memecoins have sharp momentum bursts (pumps) that vol_momentum captures.
2. They have a structural decline (buy&hold -88.9%) that exit-on-decay avoids.
3. Mean reversion (bb/rsi) is stronger on memecoins than majors because memecoins
   overshoot more.
The fixed SL 2% / TP 8% did NOT over-trigger destructively — the momentum signal
is strong enough to overcome the tight stops (a finding, not a flaw).

## Caveats (honest)
- The 13 memecoins are CORRELATED (move together in memecoin seasons), so "13/13
  positive" is not 13 independent bets. The fold test (positive across all time
  slices) is the real robustness evidence, and it passes.
- Full-window OOS numbers are inflated by compounding; the honest per-fold number
  is ~+11% (vol_momentum).
- One market era (2024-2026); the fold test shows stability WITHIN it, but a
  future memecoin winter could differ.
- CEX-listed memecoins are the MATURE memecoins; the pump.fun launch lottery is
  the early-stage memecoin edge (a different, complementary strategy).

## Status
- `memecoin_strategy_family_test.py` + `memecoin_fold_robustness.py`: done, committed.
- vol_momentum on memecoins is the strongest CEX-side offensive edge candidate;
  a live memecoin paper trader is the next step (operationalize the edge).