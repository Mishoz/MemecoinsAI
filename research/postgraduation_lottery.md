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
buy edge unless the ~30% pumpers are predictable ex-ante (open question, T12).
Consistent with graduation being a MILESTONE/TOP, not a bottom.

Read-only. No orders.