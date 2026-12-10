# F45 — Scouting the four never-analysed bulk files

**Date:** 2026-12-10
**Renumbered 2026-12-10 (T24):** originally numbered F41, colliding with the internal F41 (corpus cross-check) of `redpump_launch_features.md`, which was committed earlier (`0d226d4`) and keeps F39/F40/F41.
**Provenance:** internal project data only. All numbers below are computed from
local files under `~/Documents/AI WORK/Datasets/` via read-only DuckDB. No
external page is cited; nothing is added to the citation ledger. This is a
research/dry-run scout note, not a buy signal.

## Why this note exists

After closing T14 (F44, smugcalls), the standing rule is to *change the SUBJECT
of the analysis, not the metric*. Four bulk files had never been characterised:
`migrations.parquet`, `research_scan_20261208/tick_sample.parquet`,
`research_scan_20261208/gh.json`, `research_scan_20261208/zenodo.json`. This
note records what each actually is, so they are not re-scouted.

## 1. `migrations.parquet` — graduation *mechanics*, a label-integrity note

5,701 rows (matches the `postgard_snapshots` graduate count; one row per
graduated mint). `migrated_at` spans 2026-06-09 → 2026-07-14 (the old corpus
window — out-of-sample for the fresh-recency rule). The `pool_address` field
splits graduates into **three distinct detection methods**:

| pool_address type | n | null `seconds_to_graduation` | median secs | max secs |
|---|---|---|---|---|
| `real_pool` (a real DEX pool addr) | 2,790 | 1,177 (42%) | 0.1 | 2,805.8 |
| `null/empty` | 1,531 | 0 | 287.5 | 3,371.1 |
| `synthetic_graduation_queue` | 1,380 | 0 | 62.7 | 22,286.9 |

**Finding:** the corpus "graduated" label is not one homogeneous event — ~24%
are tagged `synthetic_graduation_queue`, ~49% carry a real pool address, ~27%
have no address. The `real_pool` bucket's median `seconds_to_graduation` of 0.1s
(with 42% NULL) is internally odd and suggests the column's semantics differ by
detection path. **This is a data-quality caveat on every graduation-based
finding (F37, T12, T13, T14), not an edge.** It does not change any headline
number but means "graduation" should be read as "some graduation-detection
method fired," not a single uniform on-chain event.

## 2. `tick_sample.parquet` — a FRESH 500-row teaser, weak lead only

37 columns, `date_utc` 2026-12-06 / `create_at_utc` 2026-12-05 — **the first
tick-level source inside the ~1-month recency gate.** But it is a 500-row
sample with pre-computed labels, and **0 of 500 graduated**, so only the
`dead_pool` label (107/500 = 21.4%) and `clean_launch` (16/500) are analyzable.
There is no README defining the labels.

What the 500 rows show (directional only, small n):

- **`dev_sold_within_60s` (this launch) → dead-pool rate: True 4.7% (n=257)
  vs False 39.1% (n=243).** Strong separation, fresh, and not tautological
  (12 dev-sold tokens are still labelled dead_pool). **But the direction is
  counterintuitive** (a dev who dumps within 60s → token *less* likely to be a
  "dead pool"), and with no label definition this reads more like a labelling
  convention than a tradable signal. **Lead, not a finding.**
- **`tweet_status` re-confirms F17 on fresh data:** STALE_RECYCLED → 37.9%
  dead, FRESH → 26.0%, NONE → 17.3%. Recycled tweets mark worse launches.
- **`dev_dump_60s_rate_pct <25` → 46.4% dead** vs 25%+ → 3.5–8.6% dead. This is
  *not* a new-dev proxy (every row has ≥1 prior launch; `dev_prior_launches`
  itself is non-monotonic vs dead_pool). The low-dump-rate bucket merely skews
  less-experienced (median 15 vs 89–185 prior launches). Uninterpretable without
  the label definition.
- **`risk_score`/`risk_level` (pre-computed) are NOT a clean predictor:**
  dead-pool rate is non-monotonic across risk_score buckets (21.7% / 35.9% /
  10.6% / 27.2%). `has_tw_vip6` is degenerate (all 500 False).
- `max_return_x` median 1.01, max 6.17, only 14/500 >2× — the sample is
  dominated by flat/dead tokens, consistent with 0 graduates.

**Verdict:** tick_sample is a **teaser for a larger pre-labelled "launch-quality"
dataset** (risk_score, has_tw_vip6, shred_lead_ms, dead_pool/clean_launch/
graduated). Per the standing rule we do not chase the gated full set. The free
500-row sample yields no confirmed edge; the dev-sold→dead-pool separation is
recorded as the one interesting fresh lead, explicitly caveated.

## 3. `gh.json` / `zenodo.json` — source catalogs, not trading data

- `gh.json`: GitHub code-search API result (total_count 387, 15 items/page) —
  a catalog of memecoin-scanner repos.
- `zenodo.json`: Zenodo search API result (hits + aggregations) — a catalog of
  academic datasets.

Both are **source-inventory metadata** from the 2026-12-08 research scan, not
market/trading data. They inform `research/research_sources.md` but carry no
edge. No further analysis warranted.

## Bottom line

No confirmed edge in any of the four files. `migrations.parquet` adds a
graduation-label-integrity caveat; `tick_sample.parquet` is a fresh but thin
teaser with one caveated lead (dev-sold→dead-pool) and a fresh re-confirmation
of the recycled-tweet negative; `gh.json`/`zenodo.json` are catalogs. The
edge search continues on higher-power data.
