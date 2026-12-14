# Video Analysis: "Pro Traders Playbook" (YouTube opXqRruYDTw)

Date: 2026-12-13
Source: YouTube video by "Vic" (memecoin trader), 21 min, full transcript extracted.
Status: UNTRUSTED external content — claims tested against local corpus where possible.

## Video's claims (summary)

1. Dex Screener recon filters: market cap $70K–$11M, 5-min volume >= $10K,
   boost filter 200–1000 boosts ("golden ticker"; >3000 boosts = red flag).
2. Photon security checks: mint authority off, freeze authority off,
   LP 100% burned, top-10 holders < 15% of supply, no snipers/insiders,
   dev sold out = caution.
3. Indicators: EMA cross, RSI (buy oversold, sell overbought).
4. "Triple bounce" pattern (his main signal): pump → dump → higher pump →
   dump → higher pump = the run. Claimed the featured token (Uno Reverse)
   did 10x within hours of filming.
5. Community: Telegram "raiding" = healthy sign.
6. Personal pick: "fart coin" (large cap), no data shown.

## What overlaps with existing research (no new info)

- Market cap floors/ceilings ≈ our F21 SOL-raised buckets (0–5 / 5–20 /
  20–60 / 60+ SOL). Already established: 20–60 SOL grad 48.3%, 60+ 88.9%.
- Top-10 holders < 15% ≈ our holder/dev_share studies (C3, holder_analysis).
- EMA/RSI on majors: already tested locally 2026-12-13 — both negative
  (RSI -3% to -255%, MA crossover 0 exits in 365d).
- "Speed is the edge" / post-migration dump exhaustion: consistent with
  T25-CLOSE finding (graduates median -86.7% at 24h).

## NEW claim tested: triple bounce (triple_bounce_test.py)

Method: local corpus only. 1.7M launch trajectories grouped by mint;
local extrema detection (window ±3, ~20s snapshots); require >= 5 extrema,
3 strictly-rising pump peaks, each dip >= 30% below preceding peak.
Cohort restricted to launches with >= 10 snapshots and >= 5 min span,
resolved against launch_outcomes.jsonl.

### Results (2026-12-13, n = 26,137 resolved)

| Cohort | n | Graduated | Grad rate | Median max_sol_raised |
|---|---|---|---|---|
| Baseline (all resolved) | 26,137 | 125 | 0.48% | 0.28 SOL |
| Triple bounce | 20 | 0 | 0.00% | 9.95 SOL |
| TB + max_sol_raised >= 20 | 7 | 0 | 0.00% | — |
| TB + max_sol_raised >= 50 | 2 | 0 | 0.00% | — |
| All with max_sol_raised >= 20 | 1,993 | 125 | 6.27% | — |
| All with max_sol_raised >= 50 | 529 | 125 | 23.63% | — |

- Graduation lift vs baseline: 0.00x (z = -0.31).
- Pattern is RARE: 20/26,137 = 0.077% of launches.
- Triple-bounce launches DID attract capital (median max_sol_raised 9.95
  vs baseline 0.28 = 35x more SOL) but graduated 0/20.

### Verdict

The triple bounce does NOT predict graduation on our corpus. It is a
capital-attraction pattern, not a completion pattern. With n=20 the
negative is not statistically decisive, but there is no positive signal
to justify adding it to any rule set. Consistent with the program's
standing conclusion: identification correlates with capital inflow,
monetization remains the blocker.

## Actionable residue

- Nothing added to scanner rules.
- The video's filter stack (mcap floor + 5m volume + boosts) is a
  manual-UI workflow (Dex Screener / Photon / Call Analyzer bot);
  automating it would need browser access + no credentials required,
  but the underlying signals are already covered by our corpus filters.
- Call Analyzer bot (telegram, tracks which alpha channels call which
  tokens with ROI/power scores) is the only tool in the video we do not
  have an equivalent for — candidate for a future capture daemon if
  the channel-call ROI data proves usable.