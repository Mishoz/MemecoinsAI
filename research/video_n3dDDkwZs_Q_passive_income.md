# Video Analysis: "$1000 Passive Income Crypto Test" (n3dDDkwZs_Q, 2026-06-11)

Date: 2026-12-14
Source: Vic Laranja channel (same creator as opXqRruYDTw memecoin playbook).
Captured automatically by hermes-video-monitor daemon (first-cycle backlog).
Status: UNTRUSTED external content; numbers below are his reported results.

## Setup

$1,000 split into three 7-day tests, starting 2026-06-02 (bear market;
SOL fell ~18% during the test window). $415 per test.

1. Copy trading Telegram CALLERS (not wallets) via Soul Pump terminal
   auto-bots. Channels hand-picked for high win rate from a tracked
   leaderboard (channel ROI / win-rate / W-L record visible in terminal).
2. CoinDepot SOL lending: 12.5% APY paid weekly, collateralized loans,
   SA Tech audit + Fireblocks custody claimed.
3. Phantom liquid staking (receives pSOL): 6% APY claimed.

His TP/SL on copy trades: first TP 1.6x, SL -20%.

## Reported results (7 days)

| Method | Promised | Realized | $ result | Detail |
|---|---|---|---|---|
| Copy trading | n/a | +1.8% | +$7.47 | 9 trades, 3W/6L (33% win); peaked +80% early; one caller posted an old non-call contract |
| CoinDepot | 12.5% APY | 12.5% APY | +$0.65 | paid exactly as promised |
| Phantom liquid staking | 6% APY | 5.1% APY | +$0.26 | below estimate |

His extrapolation: 1.8%/week compounded ≈ 2x/year (claim, not backtested).

## What is useful for our program

1. 33% win rate + asymmetric exits can be +EV in a week — consistent with
   our own momentum results (28–33% win rates printing positive returns)
   and the Axiom pro-trader finding (38% of wallets = 56% of profit).
   Win rate alone is the wrong metric; payoff asymmetry is what matters.
2. Mechanism he identifies matches our adverse-selection findings:
   "a good call channel will have an instant pump because people are
   watching those channels" — if you miss the instant pump, you get
   adversely selected; "if it slides down at all, it's probably going to
   slide down quite a bit" ≈ our dd90 ~85% and post-call dump patterns.
3. His fix (tighten SL to -10%, first TP to 1.3x) is testable in principle
   but requires the caller feed we don't capture.
4. NEW capture candidate: Soul Pump terminal's Telegram-channel
   leaderboard (per-channel ROI, win rate, W/L). Same family as the
   Call Analyzer bot noted in video_triple_bounce_test.md. Would need
   browser access; no credentials required for reading.
5. Yield benchmarks (free, no trading infra needed): CoinDepot SOL 12.5%
   APY realized exactly; liquid staking ~5–6%. These are the "defensive
   floor" numbers if offensive edge stays unfound — but they need an
   account (CEX-like), excluded from trade actions per §8 scoring-only.

## Verdict

Confirms our standing conclusion from another angle: identification and
selection are easy, monetization is the bottleneck, and the winners pay
via asymmetry not accuracy. No new tradeable edge by itself; the
channel-ROI leaderboard is the one genuinely new data source mentioned.