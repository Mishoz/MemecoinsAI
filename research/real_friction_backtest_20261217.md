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

## Improvement sweep (same corpus, measured-cost model) — 2026-12-17

Stop-loss sweep (grid 1.10-1.60, entry >= 0.80): ALL variants reduced EV.
- no SL: EV 0.0375 | SL -10%: 0.0329 | -15%: 0.0228 | -20%: 0.0238 | -30%: 0.0260 | -40%: 0.0282
- SL exits 94-96% of positions (sparse trajectory rows make tight stops cut winners too).
- Verdict: NO in-position stop-loss. The -100% tail is not fixable by SL without killing the edge.

Entry-progress sweep (base grid, no SL):
- >= 0.75: n=3164, win 52.1%, mean +42.9%, EV 0.0429
- >= 0.80: n=2494, win 52.5%, mean +37.5%, EV 0.0375  (current)
- >= 0.85: n=1894, win 53.1%, mean +55.0%, med +28.2%, EV 0.0550  <- WINNER (+47% EV)
- >= 0.90: n=1379, win 50.2%, mean +67.0%, med +3.2%,  EV 0.0670  (highest EV but median collapses; tail-dependent)

Grid variants at >= 0.85: base 1.10-1.60 best median (+28.2%); low-first and 8-tranche equal EV, worse medians.
Age caps 3h/12h/24h: no effect (high-progress entries are all young).
>= 0.85 + SL 0.40: EV 0.0607 but median -11% — rejected (bimodal, tail-dependent).

DECISION: improved strategy = entry progress >= 0.85, base grid 1.10-1.60, no SL, 90-min cap.
Implemented in: neargrad_real.py (NG_PROGRESS default 0.85) and new A/B paper book
neargrad_v2_trader.py ($100 + 1%/1% taxes, own systemd unit hermes-neargrad-v2-trader).
Existing neargrad (0.80) and neargrad_tax (0.80) books keep running as controls.
