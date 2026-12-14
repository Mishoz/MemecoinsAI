# Sweep-cache recovery + external calibration (2026-12-14)

The 2026-12-13 15-domain sweep's raw search caches were pruned before
reading. Recovered from ~/.hermes/cache/pruned/ (6 files, 60 results)
on 2026-12-14 and mined for testable leads.

## Recovered leads

### Directly relevant to the memecoin program
- **arxiv 2610.39458** — "Early-Buyer Groups and Fast-Wallet Teams on a
  Bonding-Curve Launchpad": 200,443 pump.fun launches over 88.3h.
  23,710 wallet groups via multi-channel discovery (co-buying, shared
  funding, joint signing). Known members buy EARLIER than other buyers
  of the same token. Naive co-buy clustering ranks tokens as well as the
  structured groups. -> Our corpus lacks buyer-level data, but the
  "group buys early" finding is a candidate feature if holder-level
  snapshots ever join launches.
- **arxiv 2602.14860** — "Predicting the success of new crypto-tokens:
  the Pump.fun case": graduation probability conditioned on SOL locked +
  structural/behavioral explanatory variables significantly improves
  prediction. -> This is exactly our forward-validation design
  (curve0 + features); independent academic confirmation of the approach.

### External calibration of our momentum edge
- **tickfloor.com/research/momentum** — 211 momentum backtests (crypto,
  ETFs, US stocks; data to 2025-03-15): 60/211 beat benchmark, only 5
  with unadjusted p<0.05, ZERO passed the corrected q<0.10 luck check.
  Their explicit stance: "no result here is a proven edge."
  -> Our volmom family (median OOS +5.5%, IR 0.83, 61% beat flat) sits
  exactly in this band. Their multiple-testing discipline validates our
  family-level + walk-forward methodology; our edge should be read as
  "modest, possibly real" — not "proven".

### Other recovered domains (no immediate action)
- Crypto long/short momentum playbooks (+162%/+320% claims, unverified).
- Staggered vol-adjusted momentum (+779% Sharpe 3.1 claim, unverified).
- Perp funding carry (delta-neutral) — idreesm18/crypto-perp-funding-carry.
- Airdrop farming guides (defensive income, not offensive).
- RSI 30/70: won 69.8% of trades and still lost 27.6% (cautionary).
- Construct Labs research page (already a known lead, +10.4%/trade n=48).

## Also found today
- **@CallAnalyserBot / t.me/s/CallAnalyser** — public web preview of the
  Telegram channel behind the video's "Call Analyzer" tool. Free curl
  capture implemented (call_analyser_capture.py, systemd daemon).
  Per-post data: token, chain, composite Score 0-100, per-caller
  market-cap-at-call and realized ROI. Join test vs our outcomes corpus:
  3/10 pump contracts matched (n too small for correlation; daemon
  accumulates).