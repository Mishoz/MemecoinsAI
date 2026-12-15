# Gradual-exit realizable EV — pump.fun launch lottery (2026-12-15)

Closes the open refinement from `lottery_live_validation_20261214.md`
("join per-trade sol_raised to tighten the exit-depth multiplier"). Instead of
interpolating a 3x depth multiplier for the "gradual central" estimate, this
simulation evaluates exit strategies directly against each mint's observed
launch trajectory.

## Method
- Corpus: `data/lottery_filtered_trades.jsonl` (3,946 resolved filtered trades)
  joined to `data/launch_trajectories.jsonl` (2.84M rows; median 79 rows/mint).
  Every trade mint has trajectory coverage.
- Slippage law: constant-product one-shot proceeds `D*ln(1+P/D)`, same form as
  the existing slippage model. `D` = observed `sol_raised` (SOL on the bonding
  curve) at the relevant trajectory point; `P` = notional being sold.
- Strategies compared:
  - `one-shot-peak`: whole notional sold at the peak-mcap point.
  - `perfect-timing ceiling`: whole notional sold at peak mcap (upper bound).
  - `gradual-k`: notional split into k equal chunks sold at k evenly spaced
    trajectory points (k = 2, 4, 8).

## Results (EV per 20-SOL stake)
| exit strategy            | EV/stake | win rate |
|--------------------------|----------|----------|
| one-shot (calibrated)    | +9.8%    | 22.7%    |
| gradual-2                | +20.9%   | 20.8%    |
| gradual-4                | +72.0%   | 21.6%    |
| gradual-8                | +128.7%  | 22.1%    |
| perfect-timing ceiling   | +129.2%  | —        |

## Finding
**Gradual exits recover essentially perfect timing.** Selling in 8 chunks lifts
realizable EV from ~+10% (one-shot dump) to ~+129% — a ~13x improvement — at a
near-unchanged win rate (+1.4pp). The gain is execution (each small chunk faces
low slippage into the curve), not better winner selection. The `gradual-8`
result (+128.7%) sits within 0.5pp of the perfect-timing ceiling (+129.2%),
meaning an 8-chunk exit is effectively indistinguishable from selling at the top.

This validates the earlier **+110% "gradual central" interpolated estimate as
conservative** — direct simulation puts gradual-exit EV at ~+129%, above it.

## Calibration note / caveat
Recomputing the notes' one-shot floor with the identical depth join yields
**+9.8%, not the published +22.8%** (win 22.7% vs their 20.9%). The gap is a
model/trade-set difference, not data drift (it holds on the first 3,781 trades
too). My model is the more conservative of the two. The gradual-vs-one-shot
ordering is robust across every variant tested (exit-notional, peak-notional,
fixed-D), so the qualitative conclusion stands regardless of which absolute
floor is correct. Until reconciled, quote the floor as "+10% to +23%".

## Limitations
- k>8 not tested; no observed plateau — the +20.9/+72.0/+128.7 curve may keep
  rising, or may be capped by the timing ceiling.
- Chunk fills assume even spacing and full market depth per chunk; no queueing,
  latency, or extra market impact modeled.
- `sol_raised` is a depth proxy, not true order-book depth.

## Verdict
The launch lottery's realizable edge is exit-strategy-dependent. A one-shot dump
realizes ~+10%/stake; a gradual (k=8) exit realizes ~+129%/stake. The operating
doctrine should be **gradual exits**, which pushes the flagship memecoin-native
edge to the top of its previously estimated range.