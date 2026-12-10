# Pumper Predictability (F38)

**Source: internal project data only** (`pumpfun_corpus`, window 2026-06-05 → 2026-07-14,
labelled outside the ≤1-month freshness rule). No external sources; nothing added to the
citation ledger. Read-only DuckDB; no orders.

## Question

F37 found ~30% of graduates transiently pump >100% at real liquidity while the median still
dumps −94%. Are the pumpers predictable from pre-graduation features? If yes, that would be a
buy-side edge. This note is the T12 follow-up to F37 (`research/postgraduation_lottery.md`).

## Method

- Outcome: `max_ret` (first post-graduation snapshot → peak price) > 100% = "pumper".
  1,681 / 5,689 graduates = **29.5% base pumper rate**.
- Features: `tokens.parquet` launch-time columns (all pre-graduation, no lookahead).
- Scripts: `Datasets/t12_predict_pumpers.py`, `t12b_killtest.py`, `t12c_sltP.py` (all exit 0).

## Results

### T12 — identification

| feature bucket | n | pumper rate | lift |
|---|---|---|---|
| **dev_buy_pct 5–15%** | 620 | **41.1%** | **1.39×** |
| dev_buy_pct 15%+ | 1,560 | 23.5% | 0.80× |
| dev_buy_pct <1% | 2,540 | 28.3% | 0.96× |
| initial_buy_sol 1–5 | 902 | 38.8% | 1.31× |
| initial_buy_sol 5+ | 1,480 | 23.3% | 0.79× |
| initial_gini <0.5 | 1,034 | 37.8% | 1.28× |
| creator_past_rugs =0 | 2,061 | 32.7% | 1.11× |

Pattern is a **Goldilocks effect**: moderate dev buying (5–15%) and moderate initial buying
(1–5 SOL) predict pumping; the extremes do not. Mechanism: some skin in the game but not a
dump setup. `creator_past_*` and holder-count features are weak or degenerate.

### Robustness — the mean return is an artifact

The signal cohort's mean `last_ret` is **+39.1%**, but this is an outlier artifact: dropping
the single highest token (a **+43,026%** outlier) collapses the mean to −30.3%; the trimmed
mean (drop top/bottom 2%) is **−63.%**; the median is −92.6%. The **pumper-rate** signal is
robust across thresholds (38–42% for every dev_buy band from 3–20%); the **mean-return**
signal is not. Do not quote the +39% mean.

### T12b / T12c — profitability is marginal and execution-dependent

- **+100% target / 48h hold:** signal-cohort mean −9.3% vs control −32.5% (better, still negative).
- **SL −50% / TP +100% / 48h (gross):** signal-cohort mean **+8.0%** vs control −9.6%;
  TP-first 37.6% vs 24.7% (1.52×). But the median outcome is −50% (the stop), and the result
  is SL-slippage sensitive: at a −60% realised stop the mean is ~+0.7%, at −65% it is negative.
  Since the median dumper goes to −92.6%, a real stop would gap well below −50%.

### Out-of-sample validation (70/30 time split, T_split 2026-07-09 12:56 EET)

| cohort | train n / pumper% | test n / pumper% |
|---|---|---|
| dev_buy 5–15% | 449 / **44.5%** | 171 / **32.2%** |
| dev_buy outside 5–15 | 3,402 / 29.4% | 1,493 / 24.3% |
| ALL | 3,982 / 31.2% | 1,707 / 25.6% |

The signal **generalises but decays**: 1.51× (train) → 1.33× (test). The test period is weaker
overall (base 25.6% vs 31.2%). The OOS lift is modest and directionally consistent, not strong.

### Correction robustness (T20, 2026-12-10) — verdict unchanged

`KNOWN_ISSUES.md` §1.1 mandates the `*_corrected` columns over the originals
(the uncorrected `dev_buy_pct` is ~2× inflated for the 109,561 supply-bug/mayhem
tokens). T12 used the uncorrected column, so T20 re-derived every bucket on
`dev_buy_pct_corrected` (`Datasets/t20_devbuy_corrected.py`, exit 0; joined
n=5,689, of which 2,493 = 43.8% are mayhem; 180 graduates have NULL corrected
values and drop out of the corrected buckets):

| window | cohort | original | corrected |
|---|---|---|---|
| in-sample | 5–15% bucket | 41.1% (n=620), 1.39× | 40.9% (n=591), 1.39× |
| OOS test | 5–15% bucket | 32.2% (n=171) | 33.5% (n=170) |

Only 109 of ~600 bucket members change membership under the correction. The
supply-bug inflation does **not** explain the pumper-rate lift; the MARGINAL
verdict stands as written. (T20's lifts are quoted against the all-row base;
the table above's 1.33× is against the non-signal cohort — 32.2/24.3 reconciles.)

## Verdict

`dev_buy_pct` 5–15% is a **real but weak-to-moderate pumper-identification signal** that
partially survives out-of-sample validation (1.51× train → 1.33× test). It is **not a confirmed
offensive edge**: profitability is marginal and execution-dependent (gross SL/TP +8%, likely
breakeven-to-negative after realistic slippage on −92.6% median dumpers), and the headline mean
return is a single-outlier artifact. This is the first signal in the search to partially survive
OOS validation — a modest step from the run of identification-only negatives — but not tradeable
as-is.

## Caveats

- Threshold (5–15%) chosen in-sample; OOS decay is consistent with some data snooping.
- SL/TP figures are gross of slippage; realised stops on gapped dumpers are worse than −50%.
- Corpus window 2026-06/07, outside the ≤1-month freshness rule.
- Signal cohort n=620 (171 in test) — modest sample.
- A dev_buy=15 boundary value is double-counted across the 5–15 and outside buckets (5 tokens);
  negligible for the rates.