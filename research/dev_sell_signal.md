# Dev-sell timing as a dump signal (F30–F32)

**Data provenance:** internal project data only — `pumpfun_corpus/trades/` (33.58M rows)
joined to `pumpfun_corpus/tokens.parquet` (798,430 unique mints) via DuckDB (read-only).
Window **2026-06-05 → 2026-07-14** (historical, outside the ~1-month freshness rule;
quoted as out-of-sample). 489,612 mints have creator trades. No external sources were
added to the citation ledger except the vendored claim under test [48].

This note tests the sell-side question from Orangie's insider-wallet guide [48]:
*"get out before they get out … by selling before they sold."* If the creator/dev sells
early, can a watcher detect it and exit before the dump? The most actionable candidate is
the **creator's own first sell**, observable in real time (the sniffer already tracks the
creator wallet via PumpPortal `traderPublicKey`).

## F30 — Immediate dev-dumping is the norm, not a rare trigger

Of 489,612 creator-traded mints, the dev's **first sell** timing:

| first sell | mints | share |
|---|---:|---:|
| ≤60 s | 365,747 | 74.7% |
| 60–120 s | 42,459 | 8.7% |
| 2–5 min | 32,250 | 6.6% |
| 5–10 min | 16,034 | 3.3% |
| >10 min | 17,479 | 3.6% |
| never | 15,643 | 3.2% |

Three quarters of creators sell within the first 60 seconds. "Dev sold" is therefore **not
a discriminating trigger** — it is the default state of a pump.fun launch.

## F31 — A *delayed* dev sell (60–300 s) marks a 3.2× dump-risk token

Restricting to mints alive at T=60 s (a trade at/before 60 s and a 300 s mark exists, so the
move is measurable and immune to the frozen-price carry-forward artifact), the **dump rate**
(mcap fell >10% from the 60 s mark to 300 s) by dev-sell timing:

| cohort | n | dump 60→300s | dump 60→600s | graduation |
|---|---:|---:|---:|---:|
| baseline (all alive-at-60s) | — | **14.15%** | — | — |
| never sold | 13,071 | 15.13% | 16.46% | 4.682% |
| sold ≤60 s | 353,724 | 9.48% | 10.22% | 0.475% |
| **sold 60–300 s** | **54,767** | **44.84%** | **45.94%** | 0.864% |
| sold >300 s | 21,967 | 12.33% | 21.86% | 0.560% |

A dev that **survives the first minute and then bails between 1 and 5 minutes** marks a token
that dumps at **44.84% vs the 14.15% baseline — 3.2×**, on n=54,767. Immediate sellers dump
*below* baseline (9.48%) because their damage is already front-loaded by 60 s. The rare
never-selling dev (3.2% of mints) is associated with the best graduation (4.68%) but a
baseline dump rate.

## F32 — The dump PRECEDES the sell: the signal is lagging, not leading (RESULT: negative)

Decomposing the 60→300 s move of the "sold 60–300 s" cohort into the leg **before** the dev's
first sell and the leg **after** it (n=54,785 with all three price marks):

| leg | median move | fraction dropping >10% |
|---|---:|---:|
| pre-sell drift (60 s → sell moment) | **−5.12%** | **37.88%** |
| post-sell dump (sell moment → 300 s) | **0.00%** | **14.18%** |
| total (60 s → 300 s) | −6.57% | 44.82% |

**The dump happens before the dev sells.** By the sell moment the token is already −5.12%
median, and 37.88% are already down >10%. After the sell the median move is 0.00% (the token
flatlines) and the >10% dump rate is 14.18% — statistically indistinguishable from the 14.15%
baseline. Reacting to the dev-sell event therefore does **not** avoid the dump; the exit would
come after the damage. The dev sell is a **symptom of an already-failing token, not a leading
trigger.** This refutes the executable reading of [48]'s "get out before they get out."

## Caveats

- **Causation / price semantics:** `m_sell` is the bonding-curve mcap at the dev's first-sell
  trade, which may already embed that trade's impact. The dev may be panic-selling into a fall,
  or the fall and the sell may be simultaneous. Either way the *observable* sell is not ahead of
  the observable dump.
- The >10% dump threshold is arbitrary; the verdict is robust to it because both the medians and
  the >10% fractions agree.
- The dump-rate table is restricted to mints alive at 60 s; graduation figures there are for that
  subset (they differ slightly from the all-mint cohort table).
- Historical window (2026-06-05 → 07-14); no recency claim.
- **This is a negative/avoidance result.** It closes the "exit on dev behaviour" angle as a timely
  trigger; it does not provide a profitable entry. Any leading indicator that precedes the dev sell
  reduces to early price/volume momentum, already tested negative (F24).

## What this changes

- Closes the sell-side "get out before they get out" hypothesis as a **timely** exit signal: the
  creator sell lags the dump. Eighth independent negative, and the first sell-side one.
- The only durable creator-behaviour fact is descriptive: devs who never sell (rare) produce the
  best graduation rate — not a tradeable timing signal.
- Consistent with the project's recurring pattern: intuitive signals (dev selling, momentum) turn
  out to be lagging or symptomatic rather than actionable.

## Sources

[48] https://www.youtube.com/watch?v=gi-qv-Q19d8 — Orangie: How To Find INSIDER Wallets Trading SOLANA MEMECOINS
