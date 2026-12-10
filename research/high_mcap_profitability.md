# Profitability of the high-initial-market-cap signal (F43)

**Data provenance (internal-data-only).** Sole source: the project's own
`red_pump/reconstructed_mint_observation_windows_v1.parquet` (860,194 rows,
860,194 unique mints, window 2026-05-08 → 2026-06-10). No external source backs
any figure here. Tool: DuckDB read-only (`Datasets/t19_mcap_profit.py`). **The
window is OUT of the ~1-month recency gate, so this is historical replication,
never a live edge.**

## Why this test exists

F39 (`research/redpump_launch_features.md`) found `initial_market_cap_sol >= 100`
is the strongest identification lift in red_pump: n=9,608, graduation 4.715% vs
base 0.192% (~24×), and T13b confirmed it survives instant-bundling and
detection-lag controls. It was the strongest candidate lift that had never been
profitability-tested. This note runs that test.

## The ceiling on this test (stated up front)

red_pump has NO price or trajectory columns. The only exit endpoint is
`final_market_cap_sol`, which F25–F27 flagged as contaminated. So this is a
market-CAP-MULTIPLE comparison (`final / initial`), not a real entry→exit P&L:
no slippage, no fees, no depth, gross, and a suspect exit endpoint. The median
multiple is pinned at 1.0 for both cohorts because dead tokens carry their last
price forward (the F37 frozen-price artifact), so the MEAN is the informative
statistic.

## Result — NEGATIVE: the lift does not translate to return

Market-cap multiple by cohort (rows with a non-null, positive
`final_market_cap_sol`; this excludes the 27,119 missing-label rows, so the
graduation rates here are computed against the `<100` cohort rather than F39's
all-row base):

| cohort | n | grad% | median mult | mean mult | median final | median initial |
|---|---|---|---|---|---|---|
| `initial_mcap >= 100` | 9,332 | 4.854% | 1.0 | **0.946** | 112.2 | 137.9 |
| `initial_mcap < 100` | 823,743 | 0.145% | 1.0 | **0.983** | 30.0 | 30.0 |

The high-mcap cohort graduates ~33× more often than the low-mcap cohort, yet its
mean market-cap multiple (0.946, i.e. −5.4% from launch to end) is WORSE than the
low-mcap cohort's (0.983, −1.7%). The dataset's own split confirms it:
dev 100+ mean 0.946 vs dev base 0.984; val 100+ mean 0.945 vs val base 0.981.

Mechanism: a high-initial-mcap token that fails crashes from 100+ SOL toward
zero — a large RELATIVE drop, so its multiple sits far below 1. The extra
graduates do not compensate for the deeper losses of the non-graduates.
Graduation predicts an attention milestone, not a return; here the cohort that
"identifies better" is the one that loses more on average.

## Caveats

- Market-cap multiple is a proxy, not realizable P&L. No slippage, fees or depth.
- `final_market_cap_sol` is contaminated (F25–F27); the exit endpoint is suspect.
- The mean is outlier-sensitive; the median is frozen at 1.0 by the carry-forward
  artifact, so neither statistic is a clean return measure.
- Out-of-recency-window (2026-05/06). Historical replication only.
- Filtered to non-null positive `final_market_cap_sol`, dropping 27,119
  missing-label rows; the `outcome` column has only TIMEOUT (831,424), None
  (27,119) and GRADUATED (1,651) values.

## What this changes

The strongest identification lift in the red_pump data is NOT a profitability
edge. This is another probe confirming identification ≠ profit, and it closes
the last untested item on the strongest candidate. Combined with F37
(post-graduation dump is the norm) and F38 (`dev_buy_pct` only marginal OOS),
the evidence that graduation-adjacent signals are unprofitable is now consistent
across the board. No live-trading implication; the §8 gate stays closed.