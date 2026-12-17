# MemecoinsAI — Forward Validation Log

Autonomous re-validation record. Entries are appended chronologically (newest last); this file is the
durable record of verdict stability. Verdict baseline + methodology:
`research/forward_validation_replication.md` (2026-12-11). Capture: `launch_tracker.py --duration 0`
(continuous background process). All work read-only w.r.t. market data; no trades, free endpoints only.
Automation: two persistent daemons (operator re-authorized 2026-12-11) — a watchdog restarts the tracker
if it dies (60s tick) and a validation daemon appends the verdict entries below every 4h. No cron jobs.

---

## 2026-12-11 05:09 UTC (baseline — initial seed)
- resolved=7473 analyzed=7337 | active dd50=89.7% dd90=78.5% | grad all=0.9% active=4.3% | curve0>0.7 grad=26.9%
- delta vs previous: baseline (initial seed, full dataset Dec 6–11). Verdict: buying launches is -EV, CONFIRMED. Active dd90 78.5%, grad ~1%. curve0>0.7 enrichment (26.9% vs 0.3% base) is real and observed early (median 14s), but NOT monetizable — dd90 60.4% within that bucket and entry is at ~70% curve-sold.

## 2026-12-11 05:10 UTC
- resolved=7473 analyzed=7337 | active dd50=89.7% dd90=78.5% | grad all=0.9% active=4.3% | curve0>0.7 grad=26.9%
- delta vs previous: NO CHANGE — all rates identical to 05:09 UTC baseline (tracker restarted 05:06 UTC, ~4 min old; no new resolutions yet). Verdict unchanged: buying pump.fun launches -EV; ~80% of active launches crash >=90% from peak; grad ~1% overall / 4.3% active; curve0>0.7 bucket enriched (26.9% vs 0.3% base) but still 60.4% dd90 — not monetizable.

## 2026-12-11 08:13 UTC (Dec 11 fresh window — independent confirmation)
- cohort since=2026-12-11T00:00:00Z: resolved=642 analyzed=641 | active dd50=94.9% dd90=89.9% | grad all=0.8% active=2.5% | curve0>0.7 grad=30.8% (n=13)
- Verdict: INDEPENDENTLY CONFIRMED on pure Dec 11 data. Active dd90 89.9% = highest of any window (full 78.5%, Dec-10 window 83.5%) — launches are worsening, not improving. curve0>0.7 enrichment persists (30.8% vs 0.2% base) but n=13 is small and the bucket still crashes 61.5% — not monetizable. earlyDD>=60% -> 95.8% dd90 (avoid signal strengthens). Dec 11 graduates: memecoins x2, UP, ELON, GOAT.

## 2026-12-11 09:10 UTC
- resolved=8172 analyzed=8035 | active dd50=90.4% dd90=79.8% | grad all=0.9% active=4.0% | curve0>0.7 grad=26.9%
- delta vs previous: full-cohort vs 05:10 UTC baseline: +699 resolved; dd50 89.7->90.4%, dd90 78.5->79.8% (+1.3pp, immaterial); grad active 4.3->4.0%, curve0>0.7 grad flat at 26.9% (n=193). No material movement; verdict UNCHANGED — buying pump.fun launches remains -EV (~80% of active crash >=90% from peak; curve0>0.7 enriched but 60.6% dd90, not monetizable).

## 2026-12-11 11:21 UTC — F58 fresh-window replication (since 2026-12-10T04:33:00)
established-wallet cohort: n=8, grad 12.5% (2.0x vs baseline 6.25%), p=4.03e-01, dead 50.0%
first-launch established: n=7, grad 14.286% (2.29x), p=3.63e-01
young: n=8, grad 0.0% | baseline n=16 grad 6.25% | uncached creators=3789
VERDICT: INCONCLUSIVE — established cohort too small (n=8); keep accumulating.

## 2026-12-11 11:59 UTC — F58 fresh-window replication (since 2026-12-10T04:33:00)
established-wallet cohort: n=1966, grad 1.272% (1.35x vs baseline 0.945%), p=8.82e-02, dead 64.1%
first-launch established: n=423, grad 3.783% (4.0x), p=4.13e-06
young: n=1843, grad 0.597% | baseline n=3809 grad 0.945% | uncached creators=0
VERDICT: F58 REPLICATED — first-launch established cell (the F58 definition: n=423, grad 3.783%, 4.0x baseline, p=4.13e-06) clears the n>=30 / >2x / p<0.01 bar. [CORRECTION 2026-12-11: this entry's automated verdict originally read "DID NOT REPLICATE" — the verdict logic tested the broad established cohort (all mints, 1.35x, p=0.088) instead of the first-launch established cell that F58 actually defines. The cell math was correct; only the verdict selector was wrong. Recomputed independently from the wallet-age cache and confirmed.]

## 2026-12-11 13:11 UTC
- resolved=8765 analyzed=8628 | active dd50=90.6% dd90=80.6% | grad all=1.0% active=4.1% | curve0>0.7 grad=28.2%
- delta vs previous (09:10 UTC full-cohort entry): +593 resolved; dd50 90.4->90.6%, dd90 79.8->80.6% (+0.8pp, immaterial); grad active 4.0->4.1%, curve0>0.7 grad 26.9->28.2% (n=206, bucket still 61.7% dd90). No material movement; verdict UNCHANGED — buying pump.fun launches remains -EV (~81% of active crash >=90% from peak; grad ~1% overall / 4.1% active; curve0>0.7 enriched 28.2% vs 0.3% base but not monetizable).

## 2026-12-11 13:52 UTC — F59 fresh-window replication (since 2026-12-10T04:33:00)
Method: wallet-age cache (1,326 creators; sig_count via cross-RPC getSignaturesForAddress, publicnode+mainnet-beta). saturated = sig_count>=1,000; volume = in-window launches. Labels: grad = graduated bool; dead/strong are fresh-window max_sol proxies (dead=max_sol<1.0 SOL, strong=max_sol>=10.0) — NOT the original T33 definitions, so dead/strong rates are not directly comparable to the original table.
Headline negative cohort — non-saturated 10+ launchers: n=1,314 mints, 53 creators, 0 graduates (0.00%). Expected grads at baseline (1.019%) = 13.4; P(X=0) = 1.4e-6. REPLICATES the original 0/775 (P=1.3e-3) with a larger sample and ~900x stronger significance.
Full fresh cohort table (sat x volume; grad rate): SAT vol1 n=101 9.90% | SAT vol2-9 n=336 2.38% | SAT vol10+ n=725 0.55% | non-sat vol1 n=898 0.89% | non-sat vol2-9 n=553 1.81% | non-sat vol10+ n=1,314 0.00%. Baseline n=3,927 1.02%.
VERDICT: F59 headline REPLICATED — the zero-graduate non-saturated 10+ launcher cohort is the sharpest negative signal in the program (0/1,314, P~1e-6). Caveats: (1) dead/strong use fresh max_sol proxies, not the original T33 definitions (baseline dead proxy 61% vs original 79%) — cohort dead rates not directly comparable; (2) non-sat vol2-9 grad (1.81%) sits above baseline, inverting the original monotonic gradient — likely noise at small counts / short (~33h) window; (3) fresh window is ~33h but the 10+ cohort is larger than the original (burst of extreme serial launchers, ~25 mints/creator).

## 2026-12-11 20:06 UTC — daemon forward-validation (since=all)
- resolved=10857 analyzed=10717 | active n=2685 dd50=91.6% dd90=81.9% grad=4.2% | all grad=1.0% dead=69.3% | curve0>0.7 n=249 grad=71 (28.5%) dd90=65.9%

## 2026-12-11 22:37 UTC — F58 fresh-window replication (since 2026-12-10T04:33:00)
established-wallet cohort: n=3446, grad 1.306% (1.11x vs baseline 1.177%), p=2.61e-01, dead 65.0%
first-launch established: n=749, grad 3.204% (2.72x), p=1.52e-05
young: n=3183, grad 1.037% | baseline n=6629 grad 1.177% | uncached creators=0
VERDICT: F58 REPLICATED — first-launch established-wallet lift holds on the fresh window (identification marker; monetization remains closed per T30/T30b).

## 2026-12-12 00:06 UTC — daemon forward-validation (since=all)
- resolved=11904 analyzed=11764 | active n=2986 dd50=91.9% dd90=82.2% grad=4.2% | all grad=1.1% dead=68.8% | curve0>0.7 n=266 grad=77 (28.9%) dd90=66.2%

## 2026-12-12 04:06 UTC — daemon forward-validation (since=all)
- resolved=12826 analyzed=12683 | active n=3275 dd50=92.3% dd90=83.0% grad=4.3% | all grad=1.1% dead=68.3% | curve0>0.7 n=298 grad=86 (28.9%) dd90=67.4%

## 2026-12-12 08:06 UTC — daemon forward-validation (since=all)
- resolved=13481 analyzed=13308 | active n=3477 dd50=92.3% dd90=83.1% grad=4.3% | all grad=1.1% dead=67.9% | curve0>0.7 n=314 grad=92 (29.3%) dd90=67.2%


## 2026-12-12 09:35 UTC — T30b fresh-window replication (sub-1h exit grid, REBUILT harness)

Harness: t30b_replicate.py rebuilt from the frozen spec in sub1h_exit_edge.md
(original Datasets/ harness lost). Harness VALIDATED by reproducing the original
window exactly: E0/X0 n=3,165, median 0.926, trim2 0.695 (frozen F51 numbers).

Window: 2026-12-10T06:33Z .. open (~2.2 days) | 6,511 usable mints (>=3 usable
snapshots; capture ~2x denser than the original window — ~2,960 vs 931 mints/day,
consistent with the T31 tracker fixes capturing more of the lifecycle).

Results (48 cells, frozen adjudication n>=30 & trim2>1.0 & median>1.0):
- Tradeable cells (excl. X3 oracle + X4 survivorship family): 0/44 candidates.
- X4 family: 4/4 cells pass robust adjudication — IDENTICAL structure to the
  original window (E0/X4 med 9.72, E1/X4 9.69, E2/X4 3.34, E3/X4 9.72 fresh vs
  1.60-1.90 original).
- X4f (the TRADEABLE form with window-end fallback) COLLAPSES on every entry:
  medians 0.029-0.153, trim2 0.58-0.69 — no candidate. F52 replicated.
- X4 multipliers are ~5x larger than the original window while trigger rates are
  similar (3.4-11.5% vs 2.4-14.4%) — the X4 'edge' scales with capture density,
  further proving it is a capture-timing artifact, not a market edge.
- Median-cell economics are much worse fresh than original (E1/X0 med 0.024 vs
  0.121; X1 fixed-time medians 0.03-0.22 vs 0.95-0.96): denser capture includes
  many more from-first-contact mints that round-trip hard.

VERDICT: F51 + F52 REPLICATE on the fresh window. Sub-1h execution/exit remains
CLOSED. Full table: data/t30b_replicate_out.txt (fresh), data/t30b_orig_validation.txt (original-window harness check).


## 2026-12-12 09:45 UTC — F21 + F50 fresh-window replication (queue COMPLETE)

Harness: f21_f50_replicate.py (rebuilt; original Datasets/ harnesses lost).
Window: 2026-12-10T06:33Z .. open (~2.2 days, daemon capture).

F21 (early net flow -> graduation IDENTIFIER; profit side closed by F24):
joined mints 7,772 | baseline grad 1.377% | monotonic gradient REPLICATED:
  negative 0.308% (0.22x) | 0-5 SOL 0.783% (0.57x) | 5-20 6.486% (4.7x)
  20-60 SOL 48.276% (35.1x, n=87, 42 grads) | 60+ SOL 88.889% (64.6x, n=18)
Absolute separation STRONGER than the original corpus (20-60: 33.7% there).
Note: net flow approximated as sol_raised delta over first 300s of observation
(trajectory snapshots; original used 60s trade buckets — sub1h doc already notes
F21-style entry cannot be replicated exactly on this file).

F50 (in-window serial-creator dose-response; associational, not leak-free):
fresh resolved outcomes 8,709 | creators 3,028 | baseline grad 1.229%:
  1 mint: 2.451% grad, 35.0% dead, med maxSOL 2.86
  2-4: 1.709%, 53.6%, 0.79 | 5-9: 0.559%, 62.9%, 0.36
  10-99: 0.822%, 71.6%, 0.30 | 100+: 0.000% (0/1,120!), 86.0% dead, 0.06
Dose-response REPLICATED (4th independent window): grad falls 2.45%->0%, dead
rises 35%->86%, median capital inflow falls 48x across the dose. 7 factory
wallets (100+ mints) produced 13% of window mints with ZERO graduates
(expected ~13.8 at baseline; P(X=0) ~ 1e-6). Single-launch creators graduate
at 2x baseline — consistent with F58 first-launch effect.

QUEUE STATUS: T52 DONE (26fb515), F58 DONE (n=749, 2.72x, p=1.5e-05),
T30b DONE (F51+F52 replicate), F21+F50 DONE. The research queue is EMPTY.
Verdict unchanged: buying pump.fun launches is -EV; identification signals
(F21 flow, F50/F58 creator reputation, curve0) are real, early, leak-free,
and now all live in the scanner as avoidance/ranking inputs (R1+R2).
Full tables: data/f21_f50_replicate_out.txt.

## 2026-12-12 12:06 UTC — daemon forward-validation (since=all)
- resolved=14261 analyzed=14062 | active n=3708 dd50=92.6% dd90=83.3% grad=4.1% | all grad=1.1% dead=67.6% | curve0>0.7 n=319 grad=93 (29.2%) dd90=67.7%

## 2026-12-12 13:41 UTC — daemon forward-validation (since=all)
- resolved=14465 analyzed=14266 | active n=3768 dd50=92.4% dd90=83.2% grad=4.1% | all grad=1.1% dead=67.5% | curve0>0.7 n=319 grad=93 (29.2%) dd90=67.7%

## 2026-12-12 17:41 UTC — daemon forward-validation (since=all)
- resolved=15539 analyzed=15340 | active n=4064 dd50=92.4% dd90=83.3% grad=4.2% | all grad=1.1% dead=67.4% | curve0>0.7 n=333 grad=95 (28.5%) dd90=68.2%

## 2026-12-12 18:59 UTC — daemon forward-validation (since=all)
- resolved=15580 analyzed=15381 | active n=4077 dd50=92.4% dd90=83.3% grad=4.1% | all grad=1.1% dead=67.4% | curve0>0.7 n=333 grad=95 (28.5%) dd90=68.2%

## 2026-12-12 20:20 UTC — daemon forward-validation (since=all)
- resolved=15943 analyzed=15743 | active n=4190 dd50=92.4% dd90=83.4% grad=4.3% | all grad=1.1% dead=67.3% | curve0>0.7 n=337 grad=97 (28.8%) dd90=68.2%

## 2026-12-13 00:20 UTC — daemon forward-validation (since=all)
- resolved=17507 analyzed=17282 | active n=4664 dd50=92.8% dd90=84.3% grad=4.7% | all grad=1.3% dead=66.9% | curve0>0.7 n=378 grad=110 (29.1%) dd90=70.9%

## 2026-12-13 04:20 UTC — daemon forward-validation (since=all)
- resolved=18674 analyzed=18448 | active n=5064 dd50=93.1% dd90=84.8% grad=4.7% | all grad=1.3% dead=66.5% | curve0>0.7 n=413 grad=118 (28.6%) dd90=71.9%

## 2026-12-13 08:20 UTC — daemon forward-validation (since=all)
- resolved=19371 analyzed=19145 | active n=5312 dd50=93.2% dd90=85.1% grad=4.6% | all grad=1.3% dead=66.2% | curve0>0.7 n=427 grad=120 (28.1%) dd90=71.7%

## 2026-12-13 10:37 UTC — daemon forward-validation (since=all)
- resolved=19820 analyzed=19594 | active n=5451 dd50=93.3% dd90=85.1% grad=4.5% | all grad=1.3% dead=66.0% | curve0>0.7 n=429 grad=120 (28.0%) dd90=71.3%

## 2026-12-13 12:20 UTC — daemon forward-validation (since=all)
- resolved=20170 analyzed=19944 | active n=5579 dd50=93.2% dd90=85.1% grad=4.5% | all grad=1.3% dead=65.8% | curve0>0.7 n=432 grad=120 (27.8%) dd90=71.3%

## 2026-12-13 15:53 UTC — daemon forward-validation (since=all)
- resolved=21379 analyzed=21150 | active n=5844 dd50=93.2% dd90=85.0% grad=4.5% | all grad=1.2% dead=66.3% | curve0>0.7 n=440 grad=120 (27.3%) dd90=71.1%

## 2026-12-13 19:54 UTC — daemon forward-validation (since=all)
- resolved=22543 analyzed=22312 | active n=6221 dd50=93.3% dd90=85.1% grad=4.6% | all grad=1.3% dead=66.0% | curve0>0.7 n=458 grad=124 (27.1%) dd90=71.2%

## 2026-12-13 23:54 UTC — daemon forward-validation (since=all)
- resolved=24654 analyzed=24419 | active n=6836 dd50=93.6% dd90=85.8% grad=4.7% | all grad=1.3% dead=65.8% | curve0>0.7 n=493 grad=135 (27.4%) dd90=72.2%

## 2026-12-14 03:54 UTC — daemon forward-validation (since=all)
- resolved=25995 analyzed=25741 | active n=7259 dd50=93.7% dd90=86.0% grad=4.7% | all grad=1.3% dead=65.6% | curve0>0.7 n=537 grad=143 (26.6%) dd90=72.6%

## 2026-12-14 07:54 UTC — daemon forward-validation (since=all)
- resolved=26746 analyzed=26489 | active n=7514 dd50=93.7% dd90=86.0% grad=4.6% | all grad=1.3% dead=65.4% | curve0>0.7 n=550 grad=144 (26.2%) dd90=71.8%

## 2026-12-14 11:54 UTC — daemon forward-validation (since=all)
- resolved=27459 analyzed=27200 | active n=7762 dd50=93.7% dd90=86.0% grad=4.6% | all grad=1.3% dead=65.1% | curve0>0.7 n=566 grad=145 (25.6%) dd90=70.8%

## 2026-12-14 15:55 UTC — daemon forward-validation (since=all)
- resolved=28325 analyzed=28065 | active n=8038 dd50=93.8% dd90=86.2% grad=4.5% | all grad=1.3% dead=64.9% | curve0>0.7 n=586 grad=148 (25.3%) dd90=70.5%

## 2026-12-14 19:55 UTC — daemon forward-validation (since=all)
- resolved=29533 analyzed=29255 | active n=8556 dd50=93.8% dd90=86.3% grad=4.7% | all grad=1.4% dead=64.3% | curve0>0.7 n=615 grad=159 (25.9%) dd90=70.4%

## 2026-12-14 23:55 UTC — daemon forward-validation (since=all)
- resolved=30820 analyzed=30537 | active n=9081 dd50=93.9% dd90=86.3% grad=4.7% | all grad=1.4% dead=63.8% | curve0>0.7 n=655 grad=174 (26.6%) dd90=71.5%

## 2026-12-15 03:55 UTC — daemon forward-validation (since=all)
- resolved=32063 analyzed=31780 | active n=9452 dd50=94.0% dd90=86.4% grad=4.7% | all grad=1.4% dead=63.8% | curve0>0.7 n=690 grad=185 (26.8%) dd90=72.6%

## 2026-12-15 07:56 UTC — daemon forward-validation (since=all)
- resolved=32708 analyzed=32425 | active n=9659 dd50=94.0% dd90=86.4% grad=4.7% | all grad=1.4% dead=63.7% | curve0>0.7 n=700 grad=187 (26.7%) dd90=72.4%

## 2026-12-15 11:56 UTC — daemon forward-validation (since=all)
- resolved=33470 analyzed=33183 | active n=9956 dd50=94.0% dd90=86.4% grad=4.6% | all grad=1.4% dead=63.5% | curve0>0.7 n=712 grad=190 (26.7%) dd90=71.9%

## 2026-12-15 12:00 UTC — retraction re-runs on corrected payoff (peak/trajectory mcap)
Backlog item: re-verify the −EV confirmations that were originally computed off the
dead `final_mcap_sol` field (0 for every graduate), now on trajectory/peak mcap.
- **T30b (F51+F52 exit/execution cells) — REPLICATE (genuine, not a dead-field artifact).**
  Trajectory-based P&L (mcap_exit/mcap_entry, T26 convention): 0 tradeable cells survive
  robust adjudication across E0–E3 entries; only the X4 survivorship subset passes, and its
  tradeable X4f form collapses on every entry. The −EV verdict stands.
- **F21 (launch net-SOL flow → graduation) — REPLICATE on fresh window (since 2026-12-10).**
  Monotonic dose-response holds: negative flow 0.29% grad (0.17x), 0–5 SOL 0.47% (0.29x),
  5–20 SOL 9.29% (5.65x), 20–60 SOL 61.7% (37.5x), 60+ SOL 72.7% (44.2x); baseline 1.645%.
- **F50 (creator factory → graduation) — REPLICATE on fresh window.** Monotonic: 1-mint
  creators 3.11% grad, 2–4 2.24%, 5–9 0.97%, 10–99 0.42%, 100+ 0.088% (35x worse than 1-mint).
Net: the retracted confirmations are re-verified on corrected payoff data. F21/F50 graduation
edges hold; the T30b exit-cell −EV is confirmed genuine. Remaining un-re-run: F24, F38/F53,
F43, T27, T47, T25-CLOSE, post-grad momentum.

## 2026-12-15 15:56 UTC — daemon forward-validation (since=all)
- resolved=34178 analyzed=33891 | active n=10225 dd50=94.0% dd90=86.4% grad=4.6% | all grad=1.4% dead=63.4% | curve0>0.7 n=727 grad=194 (26.7%) dd90=72.1%

## 2026-12-15 17:51 UTC — daemon forward-validation (since=all)
- resolved=34722 analyzed=34434 | active n=10421 dd50=94.0% dd90=86.3% grad=4.7% | all grad=1.4% dead=63.3% | curve0>0.7 n=746 grad=203 (27.2%) dd90=72.1%

## 2026-12-15 19:48 UTC — daemon forward-validation (since=all)
- resolved=35384 analyzed=35096 | active n=10719 dd50=93.9% dd90=86.3% grad=4.7% | all grad=1.4% dead=63.0% | curve0>0.7 n=781 grad=208 (26.6%) dd90=72.7%

## 2026-12-15 23:48 UTC — daemon forward-validation (since=all)
- resolved=36985 analyzed=36695 | active n=11231 dd50=94.0% dd90=86.3% grad=4.8% | all grad=1.5% dead=62.9% | curve0>0.7 n=825 grad=223 (27.0%) dd90=73.1%

## 2026-12-16 03:48 UTC — daemon forward-validation (since=all)
- resolved=38366 analyzed=38073 | active n=11618 dd50=94.0% dd90=86.4% grad=4.8% | all grad=1.5% dead=63.0% | curve0>0.7 n=857 grad=230 (26.8%) dd90=73.0%

## 2026-12-16 07:49 UTC — daemon forward-validation (since=all)
- resolved=39179 analyzed=38879 | active n=11943 dd50=94.1% dd90=86.5% grad=4.7% | all grad=1.4% dead=62.8% | curve0>0.7 n=869 grad=231 (26.6%) dd90=72.8%

## 2026-12-16 11:49 UTC — daemon forward-validation (since=all)
- resolved=39894 analyzed=39594 | active n=12195 dd50=94.1% dd90=86.5% grad=4.6% | all grad=1.4% dead=62.7% | curve0>0.7 n=875 grad=231 (26.4%) dd90=72.7%

## 2026-12-16 15:03 UTC — daemon forward-validation (since=all)
- resolved=40483 analyzed=40179 | active n=12382 dd50=94.0% dd90=86.4% grad=4.6% | all grad=1.4% dead=62.6% | curve0>0.7 n=886 grad=235 (26.5%) dd90=72.5%

## 2026-12-16 15:38 UTC — daemon forward-validation (since=all)
- resolved=40491 analyzed=40187 | active n=12388 dd50=94.0% dd90=86.4% grad=4.7% | all grad=1.4% dead=62.6% | curve0>0.7 n=887 grad=236 (26.6%) dd90=72.5%

## 2026-12-16 16:26 UTC — daemon forward-validation (since=all)
- resolved=40574 analyzed=40270 | active n=12428 dd50=94.0% dd90=86.4% grad=4.7% | all grad=1.4% dead=62.6% | curve0>0.7 n=888 grad=237 (26.7%) dd90=72.5%

## 2026-12-16 20:26 UTC — daemon forward-validation (since=all)
- resolved=41491 analyzed=41187 | active n=12852 dd50=94.0% dd90=86.4% grad=4.7% | all grad=1.5% dead=62.2% | curve0>0.7 n=917 grad=247 (26.9%) dd90=73.0%

## 2026-12-17 00:27 UTC — daemon forward-validation (since=all)
- resolved=43025 analyzed=42717 | active n=13443 dd50=94.0% dd90=86.3% grad=4.8% | all grad=1.5% dead=61.9% | curve0>0.7 n=961 grad=266 (27.7%) dd90=73.6%

## 2026-12-17 04:27 UTC — daemon forward-validation (since=all)
- resolved=44371 analyzed=44056 | active n=13908 dd50=94.1% dd90=86.4% grad=4.8% | all grad=1.5% dead=61.6% | curve0>0.7 n=982 grad=272 (27.7%) dd90=73.9%

## 2026-12-17 08:28 UTC — daemon forward-validation (since=all)
- resolved=45093 analyzed=44777 | active n=14177 dd50=94.2% dd90=86.4% grad=4.7% | all grad=1.5% dead=61.4% | curve0>0.7 n=986 grad=274 (27.8%) dd90=73.9%
