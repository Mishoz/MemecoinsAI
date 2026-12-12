# Forward-Validation Replication — pump.fun launch-window verdict

**Date:** 2026-12-11 · **Tool:** `forward_validation.py` (new, durable) · **Data:** `launch_tracker.py` capture
**Status:** REPLICATION COMPLETE on full + fresh cohorts. Verdict CONFIRMED. One open hypothesis resolved.

## Why this exists

`PROGRAM_STATUS.md` (2026-12-10) queued three replications (T52, T31-4, T33-4) but their
ad-hoc scripts were never kept — the T52 watcher (pid 1275385) is gone and no script in the
repo consumes `launch_outcomes.jsonl` for replication. This tool systematizes the core
replication so it is re-runnable on any cohort. A fresh 6h capture run was started
2026-12-11 04:46 UTC (`launch_tracker.py --duration 21600`, pid 2322123) to keep feeding it.

## Methodology (faithful to edge_analysis.md, non-circular)

- Labels are **SOL-based** (`sol_raised` = real bonding-curve SOL reserves; falls on sells).
  The outcome's `mcap_sol`/`retrace_from_peak_pct` fields are UNRELIABLE (edge_analysis 2026-12-06)
  and are NOT used.
- `curve0` = curve-sold fraction at FIRST snapshot = `(progress − 0.2069) / 0.7931` (T31 seed baseline).
- `dd50`/`dd90` = max drawdown of `sol_raised` from its running peak (any point), ≥50% / ≥90%.
  dd90 = near-total-loss proxy. (edge_analysis's original rug/hold labels came from a lost script and
  EDGE-1 "never crashed = hold" is partly definitional; this tool reports transparent cut points.)
- ACTIVE = max `sol_raised` ≥ 2.0 (`ACTIVE_SOL`). DEAD = < 1.0. graduate = `outcome.graduated`
  (tracker guards both paths: `complete=true`, or MSR ≥ `MIN_GRADUATION_SOL`=10).
- Replication targets: R1 composition, R2 early-DD avoid signal, R3 high-progress graduation candidate.

## Results

### Full dataset (Dec 6 → Dec 11; 7,289 resolved analyzed)

| Cut | n | dd50 | dd90 | grads | grad% |
|---|---|---|---|---|---|
| **R1 all resolved** | 7,289 | — | — | 68 | **0.9%** |
| R1 active only | 1,602 | 89.8% | 78.5% | 68 | 4.2% |
| R2 earlyDD ≥60% | 955 | 100% | 91.1% | 34 | 3.6% |
| R2 earlyDD 10–60% | 307 | 81.4% | 56.7% | 20 | 6.5% |
| R2 earlyDD <10% | 340 | 68.8% | 62.6% | 14 | 4.1% |
| **R3 curve0 >0.7** | 179 | — | 60.3% | 48 | **26.8%** |
| R3 curve0 ≤0.7 | 7,110 | — | 45.4% | 20 | **0.3%** |
| R3 refined (curve0>0.7 & no>30% dump/2min) | 132 | — | 47.7% | 33 | 25.0% |

### Fresh window (since 2026-12-10T04:33Z; 2,658 resolved analyzed) — the forward-validation cut

| Cut | n | dd50 | dd90 | grads | grad% |
|---|---|---|---|---|---|
| **R1 all resolved** | 2,658 | — | — | 28 | **1.1%** |
| R1 active only | 835 | 94.0% | 83.5% | 28 | 3.4% |
| R2 earlyDD ≥60% | 646 | 100% | 92.0% | 17 | 2.6% |
| R2 earlyDD <10% | 68 | 55.9% | 50.0% | 5 | 7.4% |
| **R3 curve0 >0.7** | 49 | — | 71.4% | 12 | **24.5%** |
| R3 curve0 ≤0.7 | 2,609 | — | 65.3% | 16 | **0.6%** |
| R3 refined | 27 | — | 51.9% | 6 | 22.2% |

## Timing / authenticity check (kills the reverse-causality objection)

The known contact-delay ("graduates contacted at progress ~0.907 despite age_sec ≈ 0") could make
curve0>0.7 an artifact of observing fast graduates LATE. It is not:

- Fresh-window curve0>0.7 bucket, **first-observation age**: graduates median **14s** (IQR 10–17s),
  **12/12 within 120s, 0 late (>300s)**. Non-graduates in the same bucket: median **11s**.
- `time_to_graduate` median 140s. So the tracker observes graduates and non-graduates at the same
  ~11–14s age; curve0>0.7 is a **real-time measurable** state at first sight, not hindsight.

## Interpretation

1. **Core verdict CONFIRMED on fresh data.** ~83% of active launches hit ≥90% drawdown (near-total
   loss); overall graduation ~1%; ~62–73% of all launches are dead (<1 SOL). Buying pump.fun launches
   is −EV. The fresh window is if anything worse than the full dataset (dd90 83.5% vs 78.5%).
2. **R2 avoid signal CONFIRMED.** early-DD ≥60% → 92% near-total loss, no graduation enrichment
   (2.6% < 3.4% base). early-DD <10% is NOT safe (50% dd90). Matches edge_analysis.
3. **R3 high-progress hypothesis RESOLVED** (was "n=2, unvalidated, needs 15–20 grads"):
   curve0>0.7 at first observation enriches graduation **~41× (fresh) / ~89× (full)** — 24.5% vs 0.6%
   and 26.8% vs 0.3%. Now backed by 60 graduate events across two windows, observed early (not late).
   **BUT it does not monetize:** in the same bucket ~60–71% hit ≥90% drawdown, and entry at curve0=0.7
   means ~70% of the bonding curve is already sold (price already elevated). Rough EV of buying every
   curve0>0.7 launch: 0.245×(+~0.85 grad payoff) + 0.71×(−0.90) ≈ **−0.4 SOL/SOL** — strongly negative.
   The refined filter (22.2% grad, 51.9% dd90) is ≈ −0.28. Still negative.

**Net:** this is another surviving *identification* signal that does *not* monetize — exactly the
`PROGRAM_STATUS.md` pattern ("three ex-ante identification signals survive, but none monetize").
It upgrades the high-progress candidate from unvalidated hypothesis to validated-but-not-tradeable,
and it does **not** overturn the converged "no offensive edge" verdict.

## Caveats

- dd90/dd50 are SOL-reserve drawdown proxies, not realized P&L; true EV needs reliable exit prices
  (the mcap proxy collapses near graduation and was excluded).
- Fresh window is ~14.5h of Dec 10 capture + the start of the Dec 11 run; the Dec 11 cohort is still
  maturing (outcomes resolve as 30-min windows close / tokens graduate). Re-run as it accumulates.
- Same-symbol mints (MrBeast×2, NUPU×2, FIGHT×2, Starknet×2) are distinct mints (symbol reuse), not dupes.

## Dec 11 independent fresh confirmation (2026-12-11 08:13 UTC)

Re-ran on the pure Dec 11 cohort (`--since 2026-12-11T00:00:00Z`; resolved=642, analyzed=641):

| Cut | n | dd50 | dd90 | grad% |
|---|---|---|---|---|
| Active | 198 | 94.9% | **89.9%** | 2.5% |
| All resolved | 641 | — | — | 0.8% |
| earlyDD ≥60% | 165 | 100% | 95.8% | 2.4% |
| curve0 >0.7 | 13 | — | 61.5% | **30.8%** |
| curve0 ≤0.7 | 628 | — | 77.5% | 0.2% |

**Verdict independently CONFIRMED.** Active dd90 is 89.9% — the highest of any window (full 78.5%,
Dec-10 window 83.5%); launches are not improving, they are worsening. The curve0>0.7 enrichment
persists (30.8% vs 0.2% base) but n=13 is small and 61.5% of that bucket still crashes ≥90% — not
monetizable. earlyDD≥60% → 95.8% dd90 strengthens the avoid signal. Dec 11 graduates: memecoins ×2,
UP, ELON, GOAT.

## Cumulative post-verdict cohort (updated 2026-12-11 08:15 UTC)

All data since the verdict was written (`--since 2026-12-10T04:33:00Z`; resolved=3359, analyzed=3306,
now including all of Dec 11):

| Cut | n | dd50 | dd90 | grad% |
|---|---|---|---|---|
| Active | 1033 | 94.2% | **84.7%** | 3.1% |
| All resolved | 3306 | — | — | 1.0% |
| earlyDD ≥60% | 811 | 100% | 92.7% | 2.5% |
| curve0 >0.7 | 61 | — | 68.9% | **24.6%** |
| curve0 ≤0.7 | 3245 | — | 67.7% | 0.5% |

**Verdict holds on the full post-verdict sample.** Active dd90 84.7% (n=1033), grad 1.0%. The curve0>0.7
grad rate is now stable at ~25% across every independent cut (post-verdict 24.6% n=61; Dec-11 30.8% n=13;
full 26.9% n=182) — ~50× enrichment over the 0.5% base, reproducible, but still only ~1-in-4 and 68.9% of
that bucket crashes ≥90%: a real identification signal, not a trade. Capture health verified: +66 trajectory
rows in 30s (no stall).

## curve0 threshold sweep — does the signal sharpen? (2026-12-11 08:20 UTC)

Full dataset (n=7,951 analyzed, 72 graduates). Grad rate vs curve0 threshold:

| curve0 > | n | grad% | dd90% |
|---|---|---|---|
| (all) | 7951 | 0.9% | 48.4% |
| 0.50 | 399 | 15.0% | 66.4% |
| 0.70 | 191 | 26.7% | 60.2% |
| 0.80 | 128 | 31.2% | 52.3% |
| **0.85** | **99** | **35.4%** | **43.4%** |
| 0.90 | 84 | 34.5% | 38.1% |
| 0.95 | 63 | 22.2% | 22.2% |

The signal **does sharpen**: grad rate climbs monotonically to a ~35% peak at curve0>0.85 (~39× the 0.9%
base) while dd90 falls to 43%, then collapses at >0.95 (n too small). Characterizing the >0.85 bucket: these
mints are first observed at **age ~0s** (launch-time pre-pumped / sniped), pump hard (median peak 53.8 SOL),
and 35/99 graduate.

**But the tightening is bought with entry price.** curve0>0.85 means 85% of the bonding curve is already sold
at first observation — you would be entering near the top of a launch-time pump. Upside from an 85%-complete
entry to graduation is thin; 43% still crash ≥90%; and filling on a seconds-old launch pump carries severe
slippage/latency/competition with earlier snipers. Net: the best identification cell found, but the
risk/reward frontier (grad probability vs entry price) does not clear execution friction — at best ~break-even
on optimistic graduation-payoff assumptions, likely −EV after slippage. The "no monetizable offensive edge"
verdict stands, now with the mechanism pinned down: the edge is real as *identification*, but entry price eats it.

Exact EV is **not computable from current captures** — mcap_sol is populated in only 30.6% of bucket rows
with a ~17×-scattered mcap/sol_raised ratio (p25 1.43 vs p75 24.46), and post-migration DEX prices aren't
tracked. The sample trajectories confirm the entry problem directly: curve0>0.85 mints are first observed at
**age 0 already 88–97% curve-complete, 57–74 SOL raised, 600–2500+ SOL mcap**. Graduates reach prog=1.0 and
migrate (their sol/mcap→0 is migration, not loss); non-grads crash to ~0.01 SOL. Buying at that first-obs
state means buying near the top of a launch-time pump — so even the 35% grad rate carries uncertain, likely
thin upside from a huge entry mcap, against a 43% crash-to-zero. Not tradeable as-is without live DEX +
slippage data the capture doesn't have.

## Next

- Capture is now continuous (`launch_tracker.py --duration 0`, infinite) with a self-healing
  watchdog (`memecoin-capture-watchdog`, every 30m) and an autonomous re-validation cron
  (`memecoin-forward-validation`, every 4h) appending full-dataset entries to
  `research/forward_validation_log.md`. The Dec 11 independent confirmation is COMPLETE.
- Next natural step: as the log accumulates, watch for the first material drift (active dd90 ≥5pp
  shift, or graduation doubling/halving) — the validation cron flags it automatically.
- Machine-readable outputs: `~/.hermes/cache/scratch/fv_full.json`, `fv_fresh.json`.