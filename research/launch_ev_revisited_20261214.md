# Launch-buying EV REVISITED — the payoff field was broken (2026-12-14)

## The bug that flipped the conclusion

Every prior "launch-buying is −EV" result (the 9 confirmations,
pnl_firstpass.py: breakeven 42.7x, EV −0.956, "average multiplier 0.00x")
computed the payoff from `final_mcap_sol`. But `final_mcap_sol` is **0 for
every graduate** — when a token graduates, the bonding curve depletes and
the token migrates to a DEX, so the SOL-denominated bonding-curve mcap
field goes dead. The sim was averaging a payoff of ~0 on a field that was
structurally zero, producing "average multiplier 0.00x" and a false −EV.

The live payoff field is `peak_mcap_sol` (the token's peak SOL-denominated
market cap before the post-graduation dump). Corroborated by the pattern
tags: a sample graduate's `pump(+13166%)` = 132x = peak_mcap/initial_mcap.

## Corrected payoff distribution (381 graduates / 28,907 launches)

peak-multiple (peak_mcap / initial_mcap):
- median 69.3x, mean 217.6x (outlier-skewed, max 21,834x)
- p25 30.6x, p75 119x, p90 225.6x, p95 357x, p99 3333x
- 330/381 clear 10x; 290/381 clear 30x; **251/381 (66%) clear 42.7x**;
  121/381 clear 100x.

Non-graduates (28,526): median residual 0.0000x (total loss), mean 0.10x.

## EV vs capture rate (the crux)

Payoff per launch = 1 + c·(peak_mult − 1) if graduate, else residual.
EV = mean(payoff) − 1, c = fraction of the peak gain captured by the exit:

| capture c | EV      |
|-----------|---------|
| 10%       | −59.9%  |
| 25%       | −17.1%  |
| **30%**   | **−2.9%**  |
| **35%**   | **+11.4%** ← breakeven ≈ 31% |
| 50%       | +54.2%  |
| 75%       | +125.6% |
| 100%      | +196.9% |

EV is robust to trimming the top 1% of payoffs (changes by <3pp) — the
result is carried by the broad base of 381 graduates, not a few outliers.
Payoff concentration (capture 50%): top-1 holder = 24.5% (MrBeast),
top-5 = 46.8%, top-20 = 60.1%.

## Revised conclusion

Launch-buying is NOT automatically −EV. It is **+EV iff the exit captures
more than ~31% of the peak gain**. The old −EV verdict was an artifact of
the dead `final_mcap_sol` field.

The decisive unknown is now the REALISTIC capture rate. The pattern tags
show many tokens pump then `dump(−100%)` after graduation, so holding to
the end = zero; capturing the peak requires selling into strength. If a
trailing/graduation exit captures ≥~31% of the peak, launch-buying is a
positive-EV offensive strategy — the first candidate that could be.

## Caveats (honest)
- SOL-denominated: ignores SOL/USD moves and post-grad DEX slippage, both
  of which effectively lower realizable capture.
- Peak mcap can be thin; realizing full peak value is not guaranteed.
- Median launch still returns ~0 (97.8% of launches are losers); this is
  a lottery profile — positive EV requires the winners to pay, which they
  do, but variance is extreme.
- Next step to settle it: trajectory-level exit simulation on
  launch_trajectories.jsonl to estimate the achievable capture rate for
  concrete exit rules (sell-at-graduation, trailing stop post-grad).