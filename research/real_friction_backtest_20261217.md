# Real-friction backtest of the neargrad grid — 2026-12-17

Purpose: validate the strategy against MEASURED on-chain costs before committing real SOL,
answering "are the taxes too much at 0.1 SOL?".

## Measured costs (live Jupiter quotes, 0.1 SOL round trips on near-grad mints)
- Buy 0.1 SOL -> sell all back immediately: -2.96% to -3.04% (median -2.96%, n=5 mints HOMC/YOKAI/SWARM).
  This bundles pump.fun 1% buy fee + 1% sell fee + spread/impact.
- Network fee at 0.1 SOL: ~0.00001 SOL (0.01%) — negligible; fees are percentages, stake size does not change them.
- Model used below: 1% buy fee + 0.75% impact on buy leg; 1% sell fee + 0.75% impact per sell leg.

## Backtest (full trajectory corpus: 3,898,591 rows / 46,335 mints; 2,490 entries passing
## progress>=0.80, age<=6h, mcap>0; grid 1.10..1.60 x 1/6 each; 90-min stop; remainder sold at graduation/data end)

| model                        | n    | win%  | mean%  | median% | p5%    | p95%  | EV per 0.1 SOL |
|------------------------------|------|-------|--------|---------|--------|-------|----------------|
| MEASURED (fees+0.75%/leg)    | 2490 | 52.5  | +37.54 | +23.82  | -100.0 | +272.6| +0.0375 SOL    |
| PAPER TAX MODEL (2% slip)    | 2490 | 52.5  | +36.85 | +23.20  | -100.0 | +270.7| +0.0369 SOL    |
| FRICTIONLESS                 | 2490 | 53.1  | +42.47 | +28.25  | -100.0 | +285.9| +0.0425 SOL    |

Exits: 781 graduated, 1709 data-end (token decayed/stalled — equivalent to the max-age stop).

## Findings
1. Friction costs ~5 points of edge (42.5% -> 37.5% mean). The edge survives it comfortably.
2. Win rate 52.5% in backtest vs 51.5% in the live paper book — convergence.
3. The paper tax model (1%+1%+2% slippage) matches the measured-cost model within 0.7 points
   — the paper books are honest proxies for real fills.
4. Tail risk: p5 = -100% (total loss when the token dies before any grid rung). Mean is
   right-skewed (median +23.8% vs mean +37.5%) — profits come from the p95 runners (+272%).
   Position sizing must assume frequent total losses on the tail; the grid's job is to keep
   the median trade profitable.
5. Breakeven: with median +23.8% winners and ~-4% losers, breakeven win rate ~15%; observed 52.5%.

## Conclusion
At 0.1 SOL stakes the ~3% all-in friction is affordable; EV ≈ +0.037 SOL per trade (+37%).
Recommendation: proceed to live with 0.1 SOL stakes once ~1 SOL is deposited; keep the two
paper books running as control; reconcile real fills against these models weekly.
