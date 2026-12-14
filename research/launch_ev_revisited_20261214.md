# Launch-buying EV REVISITED — it is a positive-EV power-law lottery (2026-12-14)

## The bug that flipped the conclusion

Every prior "launch-buying is −EV" result (the 9 confirmations,
pnl_firstpass.py: breakeven 42.7x, EV −0.956, "average multiplier 0.00x")
computed the payoff from `final_mcap_sol`. But `final_mcap_sol` is **0 for
every graduate** — when a token graduates, the bonding curve depletes and
the token migrates to a DEX, so the SOL-denominated bonding-curve mcap
field goes structurally dead. The sim averaged a payoff of ~0 on that dead
field, producing "average multiplier 0.00x" and a false −EV.

The live payoff fields are `peak_mcap_sol` and the last real pre-graduation
snapshot. Corroborated by pattern tags: a sample graduate's `pump(+13166%)`
= 132x = peak_mcap/initial_mcap.

## Corrected payoff distribution (381 graduates / 28,907 launches)

peak-multiple (peak_mcap / initial_mcap): median 69.3x, mean 217.6x,
p90 225.6x, max 21,834x. 251/381 graduates (66%) clear 42.7x; 121 clear 100x.
Non-graduates (28,526): median residual 0.0000x, mean 0.10x.

## Retention: graduates rise INTO graduation

Trajectory check on all 381 graduates: the last real (non-zero) mcap
snapshot before graduation, divided by the peak, has **median 1.000** and
98.6% of graduates preserve ≥31% of peak. Graduation is the buying climax —
most tokens rise steadily into it. (Exceptions like Miller, which wick-spiked
to 3,957 then retraced to 2,457 = 62%, are the minority.) So a
sell-near-graduation / trailing exit captures most of the peak for the median
graduate. The breakeven capture rate is ~31%; the median exit captures ~100%.

## The concrete strategy EV (no assumed capture rate)

Strategy: buy at launch (initial_mcap_sol), sell at the last real
pre-graduation/death snapshot. Payoff = last_real_mcap / initial_mcap.

- Graduate exit payoff: median 59.1x, mean 207.4x (n=381).
- **ALL-launch EV = +183.7% per launch (SOL-denominated).**
- Bootstrap (2,000 resamples): 95% CI [+52.9%, +375.1%]; **100% of resamples
  positive.** The mean EV is robustly positive, not a few lucky tokens.

## But it is a power-law lottery — extreme concentration

- Median launch payoff: 0.000x. Winners (>1x): 625/28,922 = 2.2%.
- Payoff concentration: top-1 launch = 26.6% of total payoff; top-5 = 50.9%;
  top-20 = 64.5%; top-100 = 81.3%; top-289 (1%) = 96.0%; top-625 = 99.6%.
- Trim the top 1% of launches and the EV falls from +183% to −89%; trim the
  top 5% → −99.7%. The mean is carried by the fat right tail.

## Revised conclusion

Launch-buying is NOT −EV. It is a **positive-EV power-law lottery**: mean
+183% per launch (SOL-denominated, 95% CI lower bound +53%), but only
realizable by (a) buying many launches (diversification), (b) holding the
winners to their exit (not selling early), and (c) accepting extreme
variance — the median launch returns zero and ~98% of payoff comes from the
top ~2% of launches.

The old −EV verdict was an artifact of the dead `final_mcap_sol` field. The
edge is real but it is a lottery profile, not a steady carry.

## Caveats (honest)
- SOL-denominated: excludes SOL/USD moves and post-graduation DEX slippage;
  both effectively lower realizable value.
- Entry at initial_mcap assumes early execution; snipers/bots may push the
  price up before a given buyer fills.
- The corpus ends trajectories at graduation; post-graduation DEX prices are
  not in the dataset, so "last real snapshot" is the realizable ceiling.
- Variance is extreme: a small sample of launches can easily look like a
  total loss; the mean only converges with full diversification.
- This is research scoring, not a trade action (§8). No real orders placed.