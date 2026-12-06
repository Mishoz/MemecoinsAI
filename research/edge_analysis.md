# Systematic Edge Analysis — Launch Window

Status: MEASURED (observational). NOT a trading rule, NOT a buy signal. Small sample — directional only, do not generalize.
Date: 2026-12-06.
Data: `launch_tracker.py` bonding-curve reads -> `data/launch_trajectories.jsonl` + `data/launch_outcomes.jsonl`.
Sample: 237 tokens with trajectory+outcome; **42 ACTIVE** (max SOL raised >= 2.0). Active labels: **rug 32, hold 6, mid 3, graduate 1**.
Labeling: SOL-based (max drawdown from peak SOL). The outcome's `retrace_from_peak_pct` field is unreliable (reads negative / mcap-derived) and was NOT used.

## Headline: the measurable edge is DEFENSIVE, not offensive.

On-chain data reliably identifies tokens to AVOID. It does NOT reliably identify winners.

### EDGE 1 — "Never crashed" is the cleanest hold signal; "crashed" the cleanest rug signal
- Never dropped >=50% from peak SOL: **6/6 = 100% held**.
- Did crash >=50%: **32/36 = 89% ruged**.
- CAVEAT: "never crashed" is only knowable at window END. It is a classifier, not an early trigger. You cannot act on it in the first minutes.

### EDGE 2 — Early drawdown (first 5 min) is a rug-avoidance signal, only at the HIGH end
- Early DD >= 60%: **17/18 = 94% rug**. AVOID.
- Early DD < 10%: only **56% rug** — low early drawdown is NOT a clean hold signal.
- So early DD separates "about to rug" but not "safe."

### EDGE 3 — Launch size does NOT predict winners
- 2-5 SOL raised: 83% rug. 5-10: 80%. 10-20: 71%. 20-40: 50% (n=2). 40-100: 60%.
- No clean separation. Bigger launch != safer.

### EDGE 4 — Very fast pumps are rugs (tiny sample, do not trust yet)
- Velocity 50-200 SOL/min to peak: **4/4 = 100% rug**. n too small.
- 0-10 SOL/min: 73% rug. No clean gradient.

### EDGE 5 — Combined (never-crashed AND early DD < 30%): 5/5 holds
- Clean subset: 5/5 = 100% hold. Dirty subset: 32/37 = 86% rug.
- Still a post-hoc classifier; n=5.

## Honest bottom line
- The edge that exists today is **rug avoidance**: skip tokens that (a) crash >=60% in the first 5 min, (b) crash >=50% at any point, or (c) pump abnormally fast. That filters most of the ~75% that rug.
- There is **no ex-ante offensive edge** in on-chain data. Nothing cleanly separates the 6 holds from the 32 rugs before the window closes. Graduation is ~0.3% (1/332).
- "Never crashed = hold" is real but only usable after the fact — useful for scoring what already happened, not for catching winners early.
- Offensive edge (finding winners before they pop) would require **social / narrative signals**, which are not measured on-chain. That is the open question the social-signal track is meant to answer.

## Caveats
- n=42 active is small; every rate above is directional, not statistically robust.
- "Hold" means "did not crash >=50% within the 30-min window," NOT "went up a lot." Some holds are flat/dead, not winners.
- Labels are SOL-based; mcap-based labels are unreliable near graduation (proxy collapses to 0).
- Counts will shift as the tracker keeps collecting; re-run before acting on any number.

## Refresh (2026-12-06 ~20:50, larger sample)
Re-ran on the full dataset: 283 outcomes, **48 ACTIVE** (max SOL >= 2.0) -> **rug 36, hold 6, mid 4, graduate 2**. Overall rug rate holds at **75%**.
- EDGE 1 is ROBUST: never-crashed (<50% dd) still **0/6 rug (100% hold)**; crashed **36/42 = 86% rug**. The defensive edge survived the bigger sample.
- EDGE 2 high end: early DD >=60% now **19/22 = 86% rug** (was 94% at smaller n) — still the strongest avoid signal.
- EDGE 3 unchanged: launch size still non-predictive (40-200 SOL bucket = 50% rug).
- **Second confirmed graduation: SpaceX** (74.19 SOL, graduated in 141 s, 7 snapshots). Now 2 graduates / ~340 tracked launches — still well under 1%.
- Social-signal join: still **0 joinable** (social cohort started 18:31, outcome cohort predates it; tracker restarted 20:44). Social capture logged 95 launches but only 16 metadata resolved / 13 with a link. Offensive social edge remains UNMEASURED.

## Offensive-edge CANDIDATE (2026-12-06 ~21:00) — high-progress launches
Hunted for an early-predictive signal that separates winners from rugs. Found a real
structural one, with honest limits:

- **Every graduate launched NEAR-FULL.** Binned active launches by bonding-curve progress
  at first snapshot: progress **<=0.7 -> 50 launches, 0 graduates**. Progress **>0.7 -> 6
  launches, 2 graduates** (Miller 0.83, SpaceX 0.97). High progress is the only place
  graduates occur; ~9x enriched vs the 3.6% active base rate.
- **Sharpened filter** "progress >0.7 AND no >30% dump in first 2 min" -> Miller + SpaceX
  (both graduated) + **1 false positive** (BUNKERS, clean early then rug'd). Signature:
  launch near-full, keep accumulating, don't dump early.
- Graduate creators each appear **1x** in the active set (not the serial-rug launchers).

**Limits (do not overclaim):** rests on only **2 graduates**; BUNKERS is a false positive;
4 of 6 high-progress launches still rug, so buying every high-progress launch is NOT
automatically +EV. n=2 cannot validate expectancy. This is a strong HYPOTHESIS with a real
mechanism, not a proven edge. Validation needs ~15-20 graduates; collectors are running, so
each new high-progress launch is now tested against this signal.

## Correction — most "holds" are DEAD, not winners
Re-audit of the 7 "holds": **4-5 have near-zero trading** (flat sol_raised across the whole
window). DIMBULL moved **3.1 SOL total** over 79 snapshots; CHIMGUEST **0.4 SOL**. They did
not rug but also did not go up — they are stagnant/dead. The two Telegram candidates sent
earlier (DIMBULL, CHIMGUEST) were therefore **dead tokens, not upside** — flagged for honesty.
Only Miller, SpaceX and ERA show real upward activity. "Didn't crash" was conflated with
"alive"; the hold class must be split into dead-flat vs genuinely-accumulating.