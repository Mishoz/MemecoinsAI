# Data-quality check: §2.1 suspect-exclusion verification (no new edge)

**Data provenance.** Internal data only — computed from this project's own
`pumpfun_corpus/tokens.parquet` (798,430 launches, window 2026-06-05 →
2026-07-14, DuckDB read-only). No external source backs any figure here; the
exclusion rule is the corpus's own `KNOWN_ISSUES.md` §2.1.

**Why this check exists.** `KNOWN_ISSUES.md` §2.1 flags 1,486 tokens with
impossible concentration (a bonding-curve-balance leak) via `top10_pct_suspect`
and states they "should be excluded, not corrected or imputed." That exclusion had
**never been applied to any corpus analysis** (F21–F24, F37, F38, F39, the
walk-forward, and the T16 chain all ran without it). This probe applies it and
re-runs the concentration-based graduation cuts to see whether any conclusion
moves.

## Result 1 — the exclusion is non-material

Graduation rate by `top10_pct_suspect`:

| cohort | n | graduate rate |
|---|---|---|
| suspect = False | 715,044 | 0.7956% |
| suspect = True | 1,486 | 0.0000% |
| suspect = NULL | 81,900 | 0.0000% |
| all rows (base) | 798,430 | 0.7125% |

**All 5,689 graduates fall entirely in the clean `suspect=False` cohort.** Both
the 1,486 suspect rows and the 81,900 NULL-suspect rows have a 0.0000% graduation
rate, so excluding the suspect rows removes **zero** graduates.

Re-running the `initial_top10_pct_corrected` buckets with and without the suspect
rows gives essentially identical results — every bucket is unchanged except
`[60,101)`, where n moves 110,046 → 108,959 and the lift 1.72× → 1.73× (the
suspect rows sit almost entirely in that top bucket and never graduate). The
non-monotonic shape (lowest graduation at `<5%` concentration, peak at `30–60%`,
lower again at `60%+`) is unchanged.

**Conclusion: no prior concentration-based finding is invalidated by the §2.1
exclusion.** The earlier concern that the 1,486 suspect rows might be driving a
concentration result is resolved — they are not.

## Result 2 — new data fact: the NULL-suspect cohort never graduates

The 81,900 rows (10.3% of the corpus) with `top10_pct_suspect = NULL` have a 0.0000%
graduation rate. A NULL suspect flag means concentration could not be computed,
which is consistent with tokens that had little or no trade data. These are
plausibly dead-on-arrival / no-trade launches — the README states the corpus
includes "every token that appeared on the platform … whether it graduated in ten
seconds or never traded again after minute one."

Two implications, both caveats rather than edges:

- The all-rows base rate (0.7125%) is diluted by 83,386 zero-graduate rows
  (1,486 suspect + 81,900 NULL). The clean-cohort base is **0.7956%**, so any lift
  quoted against 0.7125% is ~12% conservative. Direction and significance are
  unaffected.
- Whether the NULL-suspect group is genuinely DOA or a collection artifact is
  **not established here** — it would need a trade-count check. Flagged as a
  possible follow-up, not investigated in this probe.

## Caveats

- **Out-of-sample window.** Jun–Jul 2026 corpus; replication only per the recency
  gate.
- **This is an integrity check, not a discovery.** It confirms prior findings are
  robust; it does not open a new offensive-edge candidate.
- **The NULL-suspect cohort's cause is unverified** (DOA vs artifact).
- Concentration buckets use the §1.1-mandated `initial_top10_pct_corrected`
  column; the suspect rule uses `top10_pct_suspect` as flagged by the dataset.
- **New caveat (found while closing T18):** `KNOWN_ISSUES.md` §5.1 documents a
  Jun 9–10 regime break in which `initial_holder_count`'s maximum changed from
  exactly 54 to exactly 20, and `initial_top1/5/10_pct` "move in lockstep" with
  it (holder count is the denominator context for those percentiles). The
  concentration columns are therefore **non-stationary across that boundary**, so
  the absolute bucket rates above mix two measurement regimes and should not be
  over-read as a stable concentration→graduation dose-response. This does **not**
  affect the suspect-exclusion conclusion (the break applies equally to suspect
  and non-suspect rows, so the with/without comparison is unaffected). Related:
  §3.4/§5.5 put a bounded `curve_pct_depleted` overshoot (capped at exactly
  110.0) that jumps from <2% to 8–11% starting Jul 4 — a caveat for any
  curve-derived feature, none of which this probe uses.

## What this changes

The outstanding "§2.1 exclusion never applied" data-quality concern is closed: the
exclusion is applied, found non-material, and prior concentration conclusions
stand. The clean-cohort base rate (0.7956%) is recorded for future lift quoting.
No change to any signal or scanner behavior.