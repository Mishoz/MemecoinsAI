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
