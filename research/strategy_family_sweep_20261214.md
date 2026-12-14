# CEX Strategy Family Sweep + Donchian Breakout — 2026-12-14

## Question
Which strategy FAMILY works on CEX daily bars, under v2 accounting (next-open
fills, 0.1% fee, 0.05% slip, 60/40 IS/OOS)? Tested 5 families x 13 symbols
(`cex_strategy_family_test.py`), then stress-tested the winner.

## Family results (OOS median over 13 symbols, next-open execution)
| family | median OOS | mean | positive |
|---|---|---|---|
| **donchian_break** (30d-high buy) | **+14.1%** | +31.4% | **9/13** |
| vol_momentum (verified edge) | +9.1% | +18.9% | 8/13 |
| bb_meanrev (20,2) | +3.8% | +4.3% | 7/13 |
| rsi_meanrev (14) | −23.0% | −20.6% | 1/13 |
| ma_cross (10/30) | −56.6% | −26.2% | 2/13 |

Findings:
- **Donchian breakout is the best CEX family**, beating the previously-verified
  volume-momentum edge. This is a NEW result, not a re-derivation.
- **MA-crossover is decisively bad** (−56.6%). The v1 "zero P&L" was a loss in
  disguise; under corrected accounting it is clearly negative.
- **RSI mean-reversion fails** (−23%, 1/13). Mean-reverting into a trending
  crypto market is the wrong bias.
- BB mean-reversion is mildly positive but dominated by the breakout families.

## Donchian robustness (`donchian_robustness.py`)
- Entry-lookback grid is a **plateau, not a lucky cell**: every entry lookback
  20/30/40/50d is positive (median OOS +14% to +25%). Best cell 30d-entry /
  10d-exit = +25.2%, 10/13 positive.
- **Exit lookback is irrelevant** (5/10/15/20 identical for a given entry) —
  exits are dominated by the fixed 2%/8% brackets, so the edge is in the
  breakout ENTRY + brackets, not the exit rule.
- 3-fold walk-forward (fixed 30d params): fold0 +1.3% (8/13), fold1 +6.1%
  (9/13), fold2 +0.9% (9/13) — **all positive**, but the honest per-fold
  magnitude is modest (+1 to +6%). The +25% headline comes from a favorable
  recent OOS window; the conservative estimate is a modest, real edge.

## Conclusion / action
- The Donchian breakout is a real but MODEST edge, comparable to (and on this
  window stronger than) volume momentum. It is NOT a second offensive edge of
  the launch-lottery magnitude — it is a better defensive/trend sleeve.
- Deployed as an **A/B forward test** (`donchian_paper_trader.py`,
  `hermes-donchian-trader.service`): same fake $10,000, same 5 symbols
  (BTC/ETH/SOL/XRP/DOGE), 30d-high breakout entry, 2%/8% brackets, writes to
  `data/donchian_*` so it does not disturb the volume-momentum trader. Head-to-
  head forward comparison will decide which CEX sleeve to keep.
- Read-only, Binance public REST, no credentials (§8 compliant).

## Caveats
- Single 1000-day window, one exchange, modeled (not measured) fill quality.
- The +25% best-cell is window-sensitive; the +1-6% per-fold figure is the
  robust expectation. Do not quote +25% as the expected forward return.
- Mean-reversion failure is regime-specific (trending market); a ranging regime
  could flip RSI/BB positive. Not re-tested here.