# Pattern-Watch Resolved Outcomes — do opening-time features discriminate?

Task T48 (2026-12-10). First analysis of the live `pattern_watch.py`
daemon's resolved-outcome store. Domain note up front: this is the
**CEX-side complementary capture** (Binance 15m OHLCV for a 14-symbol
memecoin allowlist — PEPE/DOGE/SHIB/WIF/BONK/FLOKI/MEME/TURBO/BOME/
NEIRO/PNUT/DOGS/ACT/TRUMP), **not** Solana launches. Findings here say
nothing about launch-mint edges; they characterize whether the daemon's
own pattern flags carry predictive content on listed tokens.

Probe: `~/Documents/AI WORK/Datasets/t48_pattern_outcomes.py` (+
`t48_out.txt`, run 2026-12-10 09:33 UTC). Read-only. Pre-registered in
the probe docstring BEFORE any outcome statistics were inspected.

## Data and join

- `data/pattern_outcomes.jsonl`: 587 resolved pattern records, opens
  2026-12-05 21:45 → 2026-12-10 09:00 UTC (closes through 09:15),
  14 symbols (per-symbol n 29-65; TRUMP smallest at 29).
- `data/pattern_snapshots.jsonl`: 13,286 rows, window 2026-12-05 21:15
  → 2026-12-10 09:30 UTC.
- Join semantics: the daemon cycles every 300s on 15m candles, so ~3
  snapshot rows share one candle ts and same-ts rows can differ in
  flags. A pattern record opens on the FIRST cycle where its flag turns
  True (`track_patterns`, pattern_watch.py L168-226), so the opening
  snapshot is the first file-order row at (symbol, ts_open) whose flag
  is true. Join v1 (keep-first-row index) mis-joined 447/587 outcomes
  onto flag-false rows; the v2 first-flag-true join recovers **587/587
  with 0 failures** (verified: every outcome has a flag-true row at
  ts_open). Plumbing fix only — cohorts/test/flag rule unchanged.
- `bars_open` counts 5-min cycles, not candles; the timeout ceiling
  (max_age=96 cycles = 8h) was never reached: **all 587 outcomes closed
  as "cleared"** (flag went False), zero timeouts.

## Descriptives (window published above before any stats)

By pattern: new_high n=260 (realized med −0.18%), vol_spike n=184
(+0.00%), new_low n=137 (+0.16%), pump n=4 (−1.14%), dump n=2 (+0.08%).
pump/dump flags are rare on 15m listed-token candles — thresholds tuned
for Solana-scale moves barely fire here. Overall realized median is
+0.00% with a heavy point mass at exactly 0.00 (flat 15m candles);
MFE medians are ~0 for new_high/vol_spike (most flags fire on marginal
moves and then go nowhere).

## Pre-registered family and verdict — F69: NEGATIVE

14 cells (B1 range_pos low/mid/high; B2 vol_z spike/calm; B3 mom_pct
positive/non-positive; B4 streak up/down; B5 pattern type ×5), each
tested vs complement on realized_pct (Mann-Whitney U, tie-corrected),
flag rule = n≥30 AND p<α′=0.05/14=0.00357 AND |median diff|≥1.0%
practical floor AND mean/median sign consistency.

**No cell flags. Family closed NEGATIVE for this window.** Several
cells reach p<0.00001 (B1 range_low +0.26% diff, B1 range_high −0.20%,
B3 mom_positive −0.23%, B4 streak_up −0.18%, B5 new_high −0.18%, B5
new_low +0.24%) but every one fails the 1.0% practical floor by 4-6×:
statistically detectable at n=587, economically meaningless — the
T30 lesson (detectable ≠ tradeable) repeating in a second domain.
vol_z carries no signal at all (p=0.55).

## Directional note (underpowered, NOT a finding)

The consistent direction across B1/B3/B4/B5: **entering at the open of
a strength-flag (new_high, pump-momentum, up-streak, high range_pos)
resolves ~0.1-0.26% WORSE than the complement; entering at the open of
a weakness/reversion flag (new_low, down-streak, low range_pos)
resolves ~0.16-0.26% BETTER.** Directionally consistent with F24's
median-buyer-loses result on the Solana side (early_window_
microstructure.md), but magnitudes are ~5× below the practical floor
and below realistic fees+slippage on any venue. pump n=4 (med −1.14%)
is a curiosity, not evidence.

## What this changes

- The pattern_watch flag family is closed as a discriminator on listed
  memecoins for the Dec 5-10 window. The daemon keeps running (T42:
  complementary capture; snapshots grew 13,174→13,286 during T48).
- Re-run trigger: pump/dump cells are the only structurally interesting
  gap (n=4/2 now); at ~1 pump outcome/day that needs ~30 days of
  accumulation. Re-run the probe only if the user asks or pump/dump
  rates change regime — not worth a scheduled trigger.
- No code changed. Capture stack untouched; all five daemons healthy
  through the probe run (snapshots current to 09:30 UTC).

## Caveats

- Pooled Mann-Whitney ignores within-symbol temporal overlap (records
  on one symbol share candles); a flagged cell would have required a
  block bootstrap before any claim.
- Resolutions are price-path stats from open to clear, not executable
  P&L; the 0.00% point mass means many "patterns" resolve flat by
  construction on quiet 15m candles.
- Window is 4.3 days, pre-Dec-9-host-event plus post-relaunch; regime
  shifts unmeasured.
- F69 verdict is window-scoped: "no discriminating cell clears the
  pre-registered rule on Dec 5-10 data" — not "patterns never predict."