# Red-Pump Launch Features (T13)

**Data provenance:** `Datasets/red_pump/reconstructed_mint_observation_windows_v1.parquet`
(860,194 rows = 860,194 distinct mints, window **2026-05-08 → 2026-06-10**), analysed
read-only with DuckDB (`Datasets/redpump_launch_features.py`, `Datasets/redpump_mcap_timing.py`).
Label = `event = 1` (graduation; 1,651 mints, pooled base **0.192%**). The dataset's own
`dev_set` / `validation_set` split is reported separately (dev base 0.180%, val base 0.206%).

**Internal-project-data-only.** No external sources were used; nothing was added to the
citation ledger. `sources.py verify` correctly reports 0 cited sources for this note.

**Recency gate:** this window (2026-05-08 → 2026-06-10) is **older than the user's ~1-month
freshness rule** (today 2026-12-10). It is out-of-sample replication territory, labelled as such.

Only the social-presence columns of red_pump had been mined before (F25–F27). This note covers
the dataset's two remaining *launch-time* predictive columns: `initial_market_cap_sol` and
`description_length`.

## Findings

### F39 — `initial_market_cap_sol`: strong monotonic graduation lift (identification only)

Event (graduation) rate rises monotonically with launch market cap and **replicates across both
splits**. The 30-SOL "pinned" mass and the sub-30 buckets are *below* base; the lift is entirely
in the ≥40 SOL tail.

| bucket (SOL) | dev n | dev rate | dev lift | val n | val rate | val lift |
|---|---|---|---|---|---|---|
| <29.9 | 84,086 | 0.017% | 0.09× | 95,804 | 0.068% | 0.33× |
| 30-pinned [29.9,30.1] | 196,328 | 0.060% | 0.33× | 142,731 | 0.076% | 0.37× |
| 30.1–40 | 140,548 | 0.033% | 0.18× | 108,146 | 0.032% | 0.16× |
| 40–60 | 32,646 | 0.263% | 1.46× | 27,247 | 0.286% | 1.39× |
| 60–100 | 12,133 | 2.835% | **15.73×** | 10,917 | 2.794% | **13.56×** |
| 100+ | 4,700 | 5.128% | **28.45×** | 4,908 | 4.319% | **20.97×** |

This is the **largest identification lift measured anywhere in the search** (F10–F38). Contamination
check: 339,059 mints (39.4%) sit in [29.9, 30.1] SOL (median 30.000000006 — a pump.fun design-default
starting cap), but the column is *not* destroyed the way `final_market_cap_sol` was (46% pinned there);
real variance spans min 1.39 → max 2000 SOL, nulls = 0.

**Artifact checks (T13b, `redpump_mcap_timing.py`) — audited and corrected 2026-12-10 (T21).**
Column definitions recovered from the script: `instantFrac` = the fraction of a bucket's *graduates*
with `event_minutes ≤ 1` (conditioned on graduating, **not** a per-token rate); `grad%`/`gd%` are
whole-bucket rates; `medDetLag`/`medObs` are medians over all rows.
- *Reverse causation via detection lag — substantiated.* Median `detection_lag_min` is <1 min for every
  bucket (0.46–0.69) and uniform, so `initial_market_cap_sol` is observed essentially **at launch**; a
  high value is not a stale artifact of minutes of prior pumping, and lag does not differentially inflate
  the 100+ bucket.
- *Instant bundling — softened from "ruled out" to "not solely responsible."* `instantFrac` ranges
  0.24–0.50 with no monotonic trend, but the 100+ bucket carries the **highest** instant fraction
  (0.50 — half its graduates are instant), so bundling cannot be declared absent. What survives:
  excluding instant (≤1 min) graduates, the dose-response still rises monotonically
  (grad% × (1−instantFrac) ≈ 0.03% → 0.03% → 0.02% → 0.21% → 1.77% → **2.36%** at 100+), so the lift
  is not *purely* a bundling artifact. Measurement caveat: `event_minutes` median is 1.0 and
  `observable_minutes` median is 1.5 in **every** bucket — red_pump graduations are near-instant within
  a very short observation window by construction, which is a property of the dataset itself.

`event` (1,651) vs `graduation_detected` (1,604): the latter is a strict subset (47-row gap, as noted
in F25); per-bucket rates track within ~0.1pp.

**Why this is NOT a confirmed edge (three independent reasons):**
1. **Does not replicate in the corpus (F41).** The corpus `tokens.parquet` population is entirely
   <30 SOL at launch (798,427 / 798,430 in `<29.9`; only **3** mints ≥100). red_pump's high-mcap
   cohort has no corpus counterpart, so the lift cannot be independently validated, and the two
   datasets clearly measure `initial_market_cap_sol` at different points or populations.
2. **Mechanism is attention/momentum, not quality.** A high launch mcap means substantial early SOL
   inflow. This is the same known story as F21/F37: graduation predicts *attention*, not *return*.
3. **Profitability was tested later and came back NEGATIVE (F43, T19).** The original version of this
   note recorded profitability as "untestable here and doubtful" — a deliberate gap. T19 closed that gap
   with the weakest available proxy (final/initial market-cap multiple, ceiling stated in F43): the 100+
   cohort's mean multiple is **0.946 vs 0.983 for the baseline** despite the ~33× graduation lift — the
   signal cohort loses *more* on average. See `research/high_mcap_profitability.md` (commit `11896e5`).
   T23 (2026-12-10) confirmed the inversion is not a frozen-carry-forward artifact: excluding the 53.02%
   frozen rows, the unfrozen-only means are **0.9214 vs 0.9629** — the loss is slightly WORSE, not better.
   The lift is identification, definitively not profit.

### F40 — `description_length`: modest non-monotonic "Goldilocks" lift (clean launch attribute)

Description length is fixed at token creation, so **no reverse causation is possible** — this is the
cleanest launch-time attribute in the dataset. The relationship is non-monotonic: very short (0–2)
and very long (200+) descriptions sit near base, 3–50 chars sit *below* base, and **51–200 chars is
the sweet spot**.

| bucket (chars) | dev n | dev rate | dev lift | val n | val rate | val lift |
|---|---|---|---|---|---|---|
| 0 | 223,006 | 0.165% | 0.92× | 195,128 | 0.153% | 0.74× |
| 1–2 | 9,399 | 0.181% | 1.00× | 6,034 | 0.447% | 2.17× |
| 3–10 | 20,722 | 0.063% | 0.35× | 18,713 | 0.086% | 0.42× |
| 11–50 | 162,371 | 0.118% | 0.66× | 119,751 | 0.147% | 0.71× |
| 51–200 | 35,910 | 0.624% | **3.46×** | 31,505 | 0.755% | **3.67×** |
| 200+ | 19,033 | 0.173% | 0.96× | 18,622 | 0.252% | 1.23× |

The 51–200-char lift (3.46× dev / 3.67× val) replicates on both splits with large n (35,910 / 31,505),
so it is not small-sample noise. But on a 0.19% base it is only 0.62–0.76% absolute, and it is a weak
"effort/quality" proxy at best. Profitability untested (same gap as F39).

### F41 — Corpus cross-check: the lift does not replicate (population gap)

(Numbering note, T24 2026-12-10: the F40/F41 in this note are internal finding numbers committed earlier (`0d226d4`). The later standalone smugcalls and bulk-scout notes originally duplicated them and were renumbered to F44/F45.)

Bucketing the corpus `tokens.parquet` (798,430 mints, window 2026-06-05 → 2026-07-14, base 0.713%)
by the same `initial_market_cap_sol` cut points:

| bucket | corpus n | grad rate | lift |
|---|---|---|---|
| <29.9 | 798,427 | 0.712% | 1.00× |
| 100+ | 3 | 33.3% | (n=3, meaningless) |

The corpus has essentially **no** high-initial-mcap population (only 3 mints ≥100 SOL). The red_pump
≥100 cohort (9,608 mints pooled) is absent from the corpus. Two consequences: (a) the F39 lift cannot
be independently replicated; (b) the red_pump high-mcap mints are likely on a population the scanner /
live feed does not capture, which is itself an actionability caveat — *a signal is not an edge if the
deciding information is not observable at the decision point.*

## Caveats (consolidated)

- Window 2026-05-08 → 2026-06-10 is outside the ~1-month freshness rule; replication, not live signal.
- `initial_market_cap_sol` measurement point is uncertain: 39.4% pinned at a design-default 30.0, and
  the column's distribution is irreconcilable with the corpus's. It may be an early-window (post-first-buy)
  mcap rather than a true at-launch value, despite T13b's <1-min detection lag.
- F39 and F40 are **identification only**. F39's profitability was subsequently tested (F43/T19, weak
  mcap-multiple proxy) and came back **negative**; F40 remains profitability-untested (red_pump carries
  no price trajectories; no corpus counterpart for these cohorts) — recorded as a deliberate gap.
- The 51–200-char description bucket's non-monotonic neighbours (3–50 below base) are unexplained.
- Graduation is a bonding-curve milestone, not a quality/return signal (F37): a graduation-rate lift
  does not imply profit.

## What this changes

This is the **eighteenth probe with no confirmed offensive buy-side edge**, and its follow-up F43 (T19)
later confirmed the negative on the profit side directly. It does, however, add two durable lessons:
(1) the most impressive-looking lift in the entire search (28×) is an attention/identification artifact —
F43 measured the same cohort *losing* money on average (mean mcap multiple 0.946 vs 0.983 baseline;
robust to frozen-exit exclusion per T23 — unfrozen-only 0.921 vs 0.963)
despite the lift, "identification ≠ profit" in its purest form; (2) `description_length` 51–200 chars is
a clean, true-launch-time "effort" proxy with a modest replicable lift, worth carrying as a weak
tie-breaker in any future scoring model, though nowhere near an edge on its own. The shortlist and the
"no edge yet" verdict are unchanged.

## Sources

Internal-project-data-only analysis (red_pump + pumpfun_corpus parquet files under
`~/Documents/AI WORK/Datasets/`). No external sources; no ledger entries added or cited.