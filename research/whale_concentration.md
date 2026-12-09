# Whale concentration in the first 60s — identification signal, P&L inversion (F33-F35)

**Status:** research - T7. Internal project data only. Historical window
2026-06-05 -> 2026-07-14 (outside the <=1-month freshness rule).

**Provenance.** Every number is from the project's own `pumpfun_corpus/`
(33.58M trade rows joined to `tokens.parquet`, 798,430 mints) via read-only
DuckDB. No external sources; nothing added to the citation ledger. This is a
different dimension from the cross-mint wallet reuse tested in
`bundle_detection.md` (F28/F29): here the question is the concentration of buy
volume *within a single launch*, not wallet reuse *across launches*.

## Signal definition

For each mint, over trades in the first 60 seconds:

- `whale_conc` = (largest single buy, SOL) / (total buy SOL). Observable at the
  60 s mark.
- `buy_share` = (number of buys) / (total trades) in the first 60 s.

Cohorts: 465,277 mints with early buys (full corpus) for identification; the
P&L test uses a leak-free 70/30 chronological split (test = last 30%, 239,529
mints; 146,252 with early buys).

## F33 - buy_share is non-monotonic; balanced early trading is the sweet spot

| buy_share (first 60s) | n | graduation | lift |
|---|---|---|---|
| <50% (sell-dominated) | 211,011 | 0.307% | 0.43x |
| 50-70% | 180,408 | 1.412% | 1.98x |
| 70-90% | 37,622 | 1.265% | 1.78x |
| >=90% | 36,236 | 0.831% | 1.17x |

Sell-dominated early flow (<50% buys) is the worst cohort; a balanced, slightly
buy-tilted book (50-70% buys) graduates best. Weak, non-monotonic; identification only.

## F34 - whale_conc is strongly inverse to graduation and survives the attention control

| whale_conc | n | graduation | lift |
|---|---|---|---|
| <20% (dispersed buying) | 137,347 | 1.978% | 2.78x |
| 20-50% | 152,234 | 0.535% | 0.75x |
| 50-80% | 67,911 | 0.215% | 0.30x |
| >=80% (one dominant buyer) | 107,785 | 0.274% | 0.38x |

Full-corpus baseline 0.713%. The gradient is monotonic and **survives the
trade-count (attention) control** - within every `n_trades` band, higher
whale_conc -> lower graduation:

| n_trades band | <30% | 30-60% | 60-80% | >=80% |
|---|---|---|---|---|
| 10-29 | 0.533% (n=63,924) | 0.257% | 0.198% | 0.128% (n=8,589) |
| 30-79 | 1.243% (n=93,811) | 0.991% | 0.721% | 0.546% (n=366) |
| 80+ | 3.791% (n=44,735) | 2.697% (n=890) | 0.000% (n=96) | 0.000% (n=36) |

This is the strongest identification signal found so far that survives the
confounder (`n_early`/volume) that killed the skilled-buyer signal. A single
dominant early buyer marks a launch that rarely graduates; dispersed buying
marks one that does.

## F35 - P&L inversion: the graduation signal is INVERTED for short-term returns (DECISIVE NEGATIVE)

Entry t=60s, exit t=300s/600s, actively-traded cohort, 2%/leg fees. Leak-free
70/30 test split. Note the cohort baseline graduation (3.17%/3.08%) is far above
the full-corpus 0.713% because conditioning on early buys + survival selects
active tokens.

**Exit t=300s** (n=95,269, baseline grad 3.170%):

| cohort | n | grad | gross med | mean | p25 | p75 | net~ | pos% |
|---|---|---|---|---|---|---|---|---|
| LOW whale (<20%) | 38,347 | 5.77% | -11.01% | -1.87% | -61.13% | -0.21% | -15.01% | 20.5% |
| MID whale (20-50%) | 25,942 | 2.47% | -3.10% | +1.05% | -25.19% | -0.10% | -7.10% | 20.2% |
| HIGH whale (>=50%) | 30,980 | 0.54% | -1.86% | -1.75% | -4.45% | -0.20% | -5.86% | 16.0% |
| ALL | 95,269 | 3.17% | -3.28% | -1.03% | -26.46% | -0.17% | -7.28% | 19.0% |

**Exit t=600s** (n=98,524, baseline grad 3.079%):

| cohort | n | grad | gross med | mean | p25 | p75 | net~ | pos% |
|---|---|---|---|---|---|---|---|---|
| LOW whale (<20%) | 38,789 | 5.71% | -18.00% | -4.53% | -66.09% | -0.61% | -22.00% | 16.7% |
| MID whale (20-50%) | 26,931 | 2.41% | -3.68% | +4.03% | -28.50% | -0.23% | -7.68% | 17.6% |
| HIGH whale (>=50%) | 32,804 | 0.52% | -1.94% | -1.64% | -4.50% | -0.30% | -5.94% | 13.8% |
| ALL | 98,524 | 3.08% | -4.39% | -1.23% | -32.08% | -0.33% | -8.39% | 16.0% |

The cohort that graduates best (LOW whale) is the **worst** for short-term P&L:
median -11%/-18%, bottom quartile -61%/-66%. The cohort that graduates worst
(HIGH whale) is the most stable (median -1.9%, p25 -4.5%). The inversion is
robust at both horizons.

**Caveats.** (1) The actively-traded filter conditions on survival - it excludes
dead/frozen tokens, which flatters the HIGH-whale cohort (more of its members die
early, so their true loss including death risk is worse than -1.9%). Including
death risk would shrink or reverse the median gap, so do not read "HIGH whale is
best" as a strategy. (2) The median is the honest metric; MID whale's positive
mean (+4.03% at 600s) is tail-driven while its median is negative (-3.68%).

## Interpretation

`whale_conc` is a **volatility identifier, not a profitability signal.**
Dispersed buying (low concentration) produces chaotic, high-variance price
action that graduates more often but bleeds harder short-term; a single dominant
buyer pins the price stable. This is the cleanest demonstration yet of the
graduation != profit decoupling (F24): the cohort that best predicts the
graduation milestone is the worst for short-term P&L. **Buying low-whale_conc
tokens is not profitable.** No actionable buy-side edge from whale concentration.

## Relation to bundle_detection.md

F28/F29 tested wallet reuse *across* mints (serial snipers) and found it predicts
*better* graduation (inverting the vendored bundle hypothesis). F34 tests buy
concentration *within* a single mint and finds a dominant single buyer predicts
*worse* graduation. The two are complementary, not contradictory: cross-mint
sniper reuse is not the same as single-mint volume concentration. Neither survives
as a profitable edge (F35 here; the skilled-buyer kill-test in `orangie_claims.md`).