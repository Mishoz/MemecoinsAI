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
- Scripts: `Datasets/t12_predict_pumpers.py`, `t12b_killtest.py`, `t12c_sltP.py`,
  `t20_devbuy_corrected.py`, `t26_devbuy_pnl_corrected.py`,
  `t27_time_exit_monetization.py` (all exit 0).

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

### T12b / T12c — profitability is marginal and execution-dependent (superseded on P&L by T26 below)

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

### T26 — P&L on corrected columns: the +8% headline dies OOS (2026-12-10)

T12c's +8.0%/−9.6% gross SL/TP numbers used the **uncorrected** `dev_buy_pct`;
T20 re-ran the rate tables on corrected columns but never the P&L. T26 prices the
signal as net P&L on corrected columns with the in-time OOS split
(`Datasets/t26_devbuy_pnl_corrected.py`, exit 0). Pipeline validated: the
uncapped-ideal variant reproduces T12c exactly (+8.0% signal-orig / −9.6% outside,
corrected +7.9%; bucket membership orig 620 / corr 591 / both 551). Split
`detected_at < 2026-07-09 12:56+03` reproduces T20's OOS cohort (n=1,707) exactly.
All 5,689 graduates have ≥2 clean snapshots (median 256), so snapshot hygiene
drops nothing here.

Two exit models: **IDEAL** = T12c convention (TP +100% / SL −50% hardcoded,
48h-capped); **MIXED** = TP +100% limit fill, SL at the *measured* first-crossing
snapshot price (stops gap — you sell into the dump). Net = −4pp round-trip fee.

| window | cohort | n | TP-first | SL-first | IDEAL mean | MIXED mean | MIXED net |
|---|---|---|---|---|---|---|---|
| train | ALL | 3,982 | 28.2% | 65.6% | −4.5% | −23.9% | −27.9% |
| train | signal corr 5–15% | 421 | 40.4% | 55.8% | **+12.9%** | +2.6% | −1.4% |
| train | outside corr | 3,561 | 26.7% | 66.8% | −6.6% | −27.0% | −31.0% |
| OOS | ALL | 1,707 | 22.3% | 70.9% | −13.3% | −32.8% | −36.8% |
| OOS | signal corr 5–15% | 170 | 28.8% | 67.1% | **−4.4%** | −16.7% | −20.7% |
| OOS | signal orig 5–15% | 171 | 27.5% | 68.4% | −6.4% | −19.1% | −23.1% |
| OOS | outside corr | 1,537 | 21.6% | 71.3% | −14.3% | −34.6% | −38.6% |

Two independent kills:

1. **The +8% was train-dominated.** OOS, the IDEAL mean flips negative for the
   signal (−4.4% corr / −6.4% orig) even before fees — T12c never split its P&L;
   its +8.0% full-sample figure is the train period (+12.9%/+13.5%) carrying it.
2. **Measured stops are far below −50%.** SL-first mints realize a median
   **−83.9%** (mean −78.9%, n=3,823); the signal cohort's stops are milder
   (median −60.7% train / −62.3% OOS vs −80.8% outside) but sit at-or-past the
   slippage breakeven this note already computed (−60% → ~+0.7%, −65% → negative).
   Under MIXED fills the OOS signal is −16.7% gross / −20.7% net.

Breakeven sensitivity: the OOS signal cohort reaches gross zero only if TP fills
average ≥ ~+158% (net zero ≥ ~+172%) at 28.8% TP-first. The measured TP snapshot
median is +152.5% (mean +14,512% — outlier garbage from coarse sampling catching
post-pump prices), and a limit order realistically fills near the level, not at
the post-gap snapshot — so breakeven is not credibly reachable.

What survives is only the **rate**: OOS netPos 31.2% vs 23.2% ALL, and milder
signal-cohort SL gaps — consistent with T20's 33.5%-vs-25.6% pumper-rate lift.
The identification edge is real; the TP/SL monetization of it is not.

### T27 — stop-less exits die OOS too: F38 closed identification-only (2026-12-10)

T26 killed the TP/SL exit family; T27 sweeps the other family — fixed-horizon
holds with **no stops** (1/6/12/24/48h from entry, exit at the last snapshot in
the window; `Datasets/t27_time_exit_monetization.py`, exit 0). Same frame as T26
(entry = first post-graduation snapshot, 4pp fee, split reproduces train 3,982 /
OOS 1,707). trim2 = T12's outlier rule (drop top/bottom 2%); raw means here are
outlier-driven (train ALL 1h: raw +76.8% vs trim2 −3.0%).

OOS cells (trim2 mean; netPos = share net of fees > 0):

| H from entry | sig trim2 | ALL trim2 | sig netPos | ALL netPos |
|---|---|---|---|---|
| 1h | −27.4% | −46.7% | 25.9% | 14.5% |
| 6h | −63.9% | −65.0% | 14.7% | 9.2% |
| 12h | −69.2% | −68.9% | 12.9% | 8.1% |
| 24h | −72.7% | −71.7% | 12.4% | 7.3% |
| 48h | −78.7% | −78.4% | 8.2% | 5.6% |

- **Every OOS cell is negative** on raw mean, trim2, and median (sig raw best
  cell −8.6% at 1h, median −70.4%). ALL's raw +16.0% at 1h is entirely
  outlier-driven (trim2 −46.7%) — re-confirms T12's "do not quote raw means".
- The one in-sample bright spot — sig-corr 1h trim2 **+24.2%** (train) —
  collapses to −27.4% OOS. The 1h horizon is also the one closest to the
  in-sample-chosen threshold; data-snooping risk remains.
- Snapshot coverage truncates the long end: early-exit (coverage ends before the
  horizon) runs 39–53% at 24h and **100% at 48h** — the 48h row is "hold until
  data death", not a true 48h hold (consistent with T26's capped≈uncapped).
- What survives is again only the **rate**: sig netPos is 1.5–1.8× ALL at every
  horizon (25.9/14.5 at 1h … 8.2/5.6 at 48h) — same direction as T20's pumper
  rate lift, but it never converts into positive mean P&L anywhere.

With T26 (TP/SL) and T27 (stop-less), **both exit families are negative OOS**:
F38 is closed as an identification-only signal — no tested exit rule monetizes
the dev_buy 5–15% lift in this corpus.

## Verdict

`dev_buy_pct` 5–15% is a **real but weak-to-moderate pumper-identification signal** that
partially survives out-of-sample validation (1.51× train → 1.33× test on the pumper rate).
**Monetization is dead under every exit tested:** T26 killed the TP/SL family (the gross
+8% headline was a train-period artifact — OOS ideal-fill mean −4.4%; measured stop fills
median −62% signal / −84% all-mint put OOS at ≈ −21% net) and T27 killed the stop-less
family (every OOS horizon negative on raw mean, trim2, and median; best cell −8.6% raw /
−27.4% trim2 at 1h). This is **not a confirmed offensive edge and not tradeable as-is**:
the identification edge (rate lift; netPos 1.5–1.8× ALL at every T27 horizon) survives OOS,
but no exit rule monetizes it. F38 is closed as identification-only. It remains the first
signal in the search to partially survive OOS validation on rates — a modest step from the
run of identification-only negatives — now with explicit P&L kills recorded for both exit
families.

## Caveats

- Threshold (5–15%) chosen in-sample; OOS decay is consistent with some data snooping
  (T27's best OOS cell, 1h, is the horizon closest to the in-sample choice).
- SL/TP figures are gross of slippage; realised stops on gapped dumpers are worse than −50%
  (T26 measured them: median −84% all-mint, −62% signal cohort).
- T26's measured fills are snapshot-based: coarse sampling over fast moves inflates the TP
  fill median (+152.5%) above what a limit order realistically captures, while SL fills are
  best-effort estimates of realised dump prices. Neither direction rescues the OOS mean
  (breakeven needs TP fills ≥ ~+158% average).
- T27's long horizons are truncated by snapshot coverage: 39–53% early-exit at 24h, 100% at
  48h — the 48h cells are "hold until data death", conflating strategy with data truncation.
- Entry is the first post-graduation snapshot price; no depth/slippage model on entry either.
- Corpus window 2026-06/07, outside the ≤1-month freshness rule.
- Signal cohort n=620 (171 in test) — modest sample.
- A dev_buy=15 boundary value is double-counted across the 5–15 and outside buckets (5 tokens);
  negligible for the rates.