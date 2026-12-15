# CEX walk-forward: which traded family is temporally stable? (2026-12-15)

**Question.** The family sweep (`cex_strategy_family_test.py`, next-open fills)
ranked vol_momentum +9.1%, bb_meanrev +3.8%, donchian +14.1% (median OOS over
13 symbols). But a single OOS number can be period-driven. Donchian already had
a fold test; this extends the same 3-fold walk-forward to **vol_momentum** and
**bb_meanrev** so every traded CEX family has a temporal-stability check.

**Method.** `cex_walkforward.py`. Split each symbol's ~1000 daily bars into 3
contiguous segments; backtest each segment independently (next-open fills, 0.1%
fee, 0.05% slip, fixed SL 2% / TP 8%). Report median OOS across symbols per
fold. A robust edge is positive in EVERY fold; a period-driven edge is positive
in only one.

## Result

| family | fold0 | fold1 | fold2 | verdict |
|---|---|---|---|---|
| vol_momentum | −1.0% (5/13) | −2.5% (6/13) | +1.8% (8/13) | **unstable (1/3)** |
| bb_meanrev | +6.6% (7/13) | +9.6% (10/13) | −2.9% (6/13) | mixed (2/3) |
| donchian_break | +6.1% (8/13) | +8.6% (9/13) | +6.1% (7/13) | **STABLE (3/3)** |

## What this changes

1. **Donchian confirmed as the most robust CEX family.** Positive in all 3
   folds (+6 to +9%), consistent with its adoption as the best CEX family and
   the `donchian_robustness.py` plateau result. This is the one CEX edge to
   trust going forward.

2. **vol_momentum's +9.1% headline is period-driven, not robust.** Only the
   most recent fold (fold2, +1.8%) is positive; the two earlier folds are
   −1.0% and −2.5%. The family sweep's OOS window happened to land on the
   favourable recent period. The `hermes-paper-trader` (vol_momentum) should be
   held to a LOWER expected edge than the sweep implied — it is forward-testing
   a fragile strategy.

3. **bb_meanrev is mixed (2/3).** Positive in folds 0–1, negative in fold 2.
   Weaker than Donchian, stronger than vol_momentum. The `hermes-bb-trader`
   keeps a moderate prior.

## Operating consequence

The three CEX A/B traders stay live (that is the point of an A/B comparison),
but the walk-forward sets the priors: **Donchian > bb_meanrev > vol_momentum**.
If the live A/B book ever has to be cut to one CEX strategy, Donchian is the
survivor on this evidence. No trader was stopped by this test — it refines
expectations, it does not change the live book.

## Caveats

- 3 folds over ~1000 daily bars is ~333 bars/fold; per-fold medians carry
  symbol-selection noise (the x/13 positive counts move around).
- The fold medians are NOT directly comparable to the family-sweep OOS numbers
  (different windowing: thirds vs last-40%). The value is the STABILITY signal,
  not the level.
- All 13 symbols are USDT spot pairs on Binance; the result is one-venue.
- This tests temporal stability, not parameter robustness (Donchian's parameter
  plateau is already covered in `donchian_robustness.py`).

## Next

- Nothing urgent. The CEX family is defensive/modest either way; the offensive
  edge remains the launch lottery. If a CEX slot is ever consolidated, this is
  the evidence that picks Donchian.