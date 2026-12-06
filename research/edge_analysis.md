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