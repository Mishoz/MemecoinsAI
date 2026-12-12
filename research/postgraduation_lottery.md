# Post-graduation dynamics: a high-variance lottery, median -94% (F37)

**Status:** research - T8c. Internal project data only. Historical window
2026-06-05 -> 2026-07-14 (outside the <=1-month freshness rule).

**Provenance.** Numbers from the project's own `pumpfun_corpus/postgard_snapshots.parquet`
(1,392,085 clean snapshots across 5,701 graduated mints, 0-48h after graduation)
via read-only DuckDB. No external sources; nothing added to the citation ledger.
Confirms and quantifies `profit_check.py` (10 of 11 graduates down 92-95%) on the
full sample, and completes the "graduation is a top" story with timing.

## Structure

Snapshots are banded by `seconds_since_graduation`: phase 1 = 0-2h (624,196 snaps),
phase 2 = 2-6h (248,773), phase 3 = 6-24h (357,058), phase 4 = 24-48h (162,058).
Most density is in the first 2 hours.

## The dump is the norm

Per-mint trajectory from the first post-graduation snapshot to the last:

| metric | value |
|---|---|
| last_ret p50 | **-94.1%** |
| last_ret p25 / p10 | -96.7% / -98.7% |
| last_ret p75 / p90 | -73.4% / +1.1% |
| last_ret mean | -1.2% |
| end down >50% | 81.4% |
| end down >90% | **63.0%** |

The `price_change` windows agree: median -5.87% (1h), -27.46% (6h), -72.64% (24h).
(The window MEANS are positive, +112%/+184%/+210%, but those are contaminated at
early snapshots by the pre-graduation run-up; the first->last trajectory is the
clean post-graduation measure.)

## But ~30% transiently moon, and the pumps are real

`max_ret` (first snapshot -> peak): p50 +4.8%, p75 +145.1%, p90 +637.7%.
**37.7% ever exceed +50%; 29.5% ever exceed +100%** (n=1,684 pumpers). These are
NOT illiquid micro-cap artifacts: the pumpers' median peak liquidity is $18,704 and
median peak mcap $68,234 (vs $3,099 / $30,520 for all mints); 53.2% carry >=$10k
liquidity and 38.5% reach >=$100k mcap at peak. So the pumps are tradeable-scale,
but TRANSIENT - 63% still end down >90%, so the pump is a window, not a destination.

## Verdict

Post-graduation is a **high-variance lottery**: the median graduate dumps -94%,
63% end down >90%, but ~30% offer a transient >+100% exit window at real liquidity.
Mean last_ret is -1.2% - a fragile right-tail balance that is negative once fees are
charged, and deeply negative for the median holder. Buying graduates is not a viable
buy edge unless the ~30% pumpers are predictable ex-ante.
Consistent with graduation being a MILESTONE/TOP, not a bottom.

### Amendment (2026-12-10, after T12/T19/T20/T23): the ex-ante question is answered — NO

The "(open question, T12)" above has since been tested and closed:

- **T12/F38** (`research/pumper_predictability.md`, `cf4a82e`): the best ex-ante
  pumper predictor found is `dev_buy_pct` 5–15%, at 1.33× OOS on pumper-RATE only —
  MARGINAL, and never shown profitable as entry→exit P&L. T20 (`043ec98`) confirmed
  the rate lift survives the §1.1 corrected-column mandate (1.39× in-sample on both
  columns), which does not upgrade the verdict.
- **T19/F43** (`research/high_mcap_profitability.md`, `11896e5`): the strongest
  identification lift in the entire corpus search (33× graduation rate) LOSES money
  on average — mean final/initial multiple 0.946 vs 0.983 baseline.
- **T23** (`2c06325`): that inversion is not a frozen-carry-forward artifact —
  excluding the 53.02% frozen rows, unfrozen-only means are 0.9214 vs 0.9629,
  i.e. slightly WORSE.

So the escape clause is shut: the ~30% pumpers are only weakly predictable ex-ante,
and every adjacent identification signal tested since has come back profitable-
negative. The lottery verdict stands as written, with more evidence behind it.

## EXTERNAL CONFIRMATION (2026-12-12): T25-CLOSE on the 798K Slinky21 corpus

Independent pre-block0 window (Jun 5 – Jul 14 2026), `postgard_outcomes.parquet`
(5,669 graduated tokens with full post-grad price paths). Replicated by
`hf_corpus_replicate.py` → `research/external_corpus_log.md`, citation [53]/[58].

- **80.2% of graduates are "failed"** (dead 47.5% / pump_dump 18.9% / slow_bleed
  13.8%). Only **3.4% are "sustained"** (still positive at 24h).
- **Median 24h price change for a graduate: −86.7%** (mean +25.8% is a right-tail
  artifact). Only **12.2% of graduates are positive at 24h**; 14.6% at 6h; 20.7% at 1h.
- **Liquidity evaporates:** 31% still liquid at 24h, **0.1% (6 of 5,669) at 48h.**
- By label, 24h median: dead −72%, pump_dump −92%, slow_bleed −94%, minor_pump −88%,
  major_pump −46% (mean +321% = explosive-winner tail), sustained +236% (mean +882%,
  the only 100%-positive cell, n=194).

This is the **eighth** independent confirmation that graduation ≠ profit, and the
strongest: even the "success" event is followed by a median −87% drawdown, and the
rare sustained winners are untradeable at scale (0.1% liquid at 48h). The post-grad
lottery is closed on external data, not just our own. The monetization question is
answered: **buying launches, or graduates, is −EV for the median participant.**

Read-only. No orders.