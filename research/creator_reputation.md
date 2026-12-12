# Creator / Deployer Reputation — A New Learning Dimension

Data: `data/launch_outcomes.jsonl` — 4,660 tracked launches, each carrying the
creator wallet and its outcome, spanning 2,091 unique deployers. Analyzed
read-only on 2026-12-09 with `~/Documents/AI WORK/Datasets/creator_reputation.py`
(DuckDB-free, stdlib + the repo venv). This is an INTERNAL dataset analysis — no
external source is cited, so it does not go through the citations ledger; the
grounding is the outcome file itself.

Every prior signal asked WHAT a token does (pump velocity, dev-buy share, gini,
tweet content). This asks WHO deploys it. The question is whether a deployer's
track record carries information about their NEXT token — i.e. whether "serial
rug-puller" and "serial winner" are real, persistent categories.

## Finding F18 — prior launch volume is a leak-free NEGATIVE predictor of graduation

For each token we count the creator's PRIOR launches (chronologically before
it). No look-ahead: the past is known the moment the new token appears, so this
is a feature the live scanner/sniffer can compute in real time.

| creator prior launches | graduates / tokens | graduation rate |
|------------------------|--------------------|-----------------|
| 0 (first-timer)        | 30 / 2,091         | **1.43%**       |
| 1–2                    | 3 / 819            | 0.37%           |
| 3–4                    | 3 / 404            | 0.74%           |
| 5–9                    | 4 / 525            | 0.76%           |
| 10–19                  | 0 / 414            | **0.00%**       |
| 20+                    | 0 / 407            | **0.00%**       |

Baseline across all 4,660 outcomes is 0.86%. Both extremes are statistically
robust, not noise:

- First-time deployers graduate at 1.43% — 2.86 sigma above the 0.86% baseline
  (one-sided p ~ 0.002).
- Deployers with 10+ prior launches produced **0 graduates in 821 tokens**. If
  the true rate were the 0.86% baseline, P(0 in 821) = 0.0008. That is not a
  fluctuation; high-volume deployers systematically do not graduate.

Reading: the more a wallet has shipped, the less any given token graduates. The
population of 10+-prior-launch tokens is dominated by bundlers / launch-and-abandon
factories whose curves are pre-filled or dumped, never organically completed.

## Finding F19 — serial rug-pullers are real and concentrated

165 of the 174 high-volume creators (>=5 launches) have ZERO graduates. The most
prolific are unambiguous serial rugs:

| creator (truncated)   | launches | graduates | dead-rate |
|-----------------------|----------|-----------|-----------|
| F4GxYwkTfu3h...       | 89       | 0         | 97.8%     |
| GFkg2p1Do2aU...       | 79       | 0         | 100%      |
| 3ekX3FqtR6yh...       | 64       | 0         | 87.5%     |
| 52C4iT4E6vTq...       | 63       | 0         | 98.4%     |
| DFPJr7FqVcBc...       | 48       | 0         | 100%      |

These wallets are not unlucky — 89 launches with 0 graduates and ~98% dead is a
machine, not a trader. Only ONE creator in the whole set qualifies as a serial
winner (>=5 launches, >=2 graduates): `AShVrm4Nzzkof...` with 2/5 (40%) — and
n=5 is too small to trust.

## Finding F20 — individual "reputation" does NOT strongly persist (honest caveat)

A walk-forward split of the 230 creators with >=4 launches — earlier half vs
later half — shows only a 1.29x lift (earlier 0.43% -> later 0.55%). So a
creator who graduated early does NOT reliably keep graduating later. The strong,
robust signal is the GROUP-level negative one in F18/F19 (high volume = never
graduates), not individual positive reputation. Do not build a "follow the good
deployers" strategy on this data; the usable edge is AVOIDING serial-rug wallets.

## Actionable implication (dry-run / research only)

Creator prior-launch count is a leak-free negative feature. A live filter could
down-rank or suppress tokens whose creator already has many prior launches with
no graduates. This is an IDENTIFICATION signal, not a profitable entry: it says
which tokens are unlikely to graduate, not where to buy. Per AGENTS.md §8 no
trading is implied or enabled.

## Caveats

- Graduation is rare (~0.9%), so almost all per-creator rates are small-sample
  noise. Only the large-n extremes (first-timers, 10+-prior) are signal.
- The outcome file covers only tokens the tracker saw (4,660), not all ~43k
  daily launches; creator history is therefore incomplete for one-off deployers.
- Correlation, not proven causation: high-volume wallets may simply BE the
  factory/bundler segment rather than "becoming" bad.
- Directional. Do not generalize beyond the ~1-month window this data covers.

## T29 — external wallet-reputation catalogue join (2026-12-10)

Data: the same outcome file, since grown to 4,697 mints / 2,101 unique creators
(launches 2026-12-06 12:07 → 2026-12-09 UTC), joined against the ansem_intel
wallet catalogue from Diogenesprofesor/memecoins-solana [4] — "nuestro catálogo
propio de billeteras", built by tracking pump.fun contracts and judging each
wallet directly instead of trusting GMGN labels [55]. Eight small tables
(~70 MB) were downloaded and read: `kol_clasificado` (213 wallets,
limpio/sucio), `reputacion` (84,672 wallet verdicts computed 2026-08-30 →
2026-09-01 from each wallet's whole history [56]), `repartidor` (2,578
distributors/mules), `forense` (11,723 crash-window sellers), `wallet`
(345,295 profiles), plus contract-keyed `sombra`, `token`, `plataforma_ca`.
Probe: `~/Documents/AI WORK/Datasets/t29_kol_creator_join.py` (output
`t29_out.txt`). The catalogue's reputation windows end ~3 months before the
fresh window. Unlike the F18–F20 analyses above (internal data only), this
section cites external documentation and goes through the citations ledger.

### Finding F49 — external wallet reputation cannot cover fresh-launch creators

| catalogue table | wallets | fresh-creator hits |
|---|---|---|
| kol_clasificado | 213 | 2 (0.1%) |
| reputacion | 84,672 | 33 (1.6%) |
| repartidor | 2,578 | 3 (0.1%) |
| forense | 11,723 | 7 (0.3%) |
| wallet | 345,295 | 71 (3.4%) |
| **union** | **347,022** | **71 / 2,101 (3.4%)** |

Contract-level overlap is zero: 0 of 4,697 December mints appear in `sombra`,
`token`, `plataforma_ca`, or `forense` — the catalogue's contract tracking ends
around 2026-09-01 [56]. Among the 71 covered creators, 27 carry a dirty flag
(22 `es_mula`, 7 bot-flagged, 2 `kol_clasificado` sucio). Outcomes do not
separate:

| cohort | mints | graduated | dead | strong | med max SOL |
|---|---|---|---|---|---|
| covered creators | 394 | 3 (0.76%) | 79.4% | 6.6% | 0.0065 |
| uncovered creators | 4,303 | 37 (0.86%) | 79.2% | 6.8% | 0.0116 |
| dirty-flag creators | 160 | 1 (0.62%) | 73.1% | 10.0% | 0.0069 |

Verdict: the route is closed. Fresh-launch creators are ~97% wallets the
August catalogue never saw, and the covered minority shows no outcome
separation — no cohort reaches the pre-registered n≥30 + 2× rule; the
dirty-flag cohort graduates 1 in 160. External reputation import is not
viable for fresh windows; in-window creator features (F18) remain the only
usable creator dimension. The catalogue may still rank wallets active in
Aug 2026, but that population is outside the ≤1-month rule anyway.

### Finding F50 — in-window serial-creator dose-response replicates F18 (flag-passing)

Buckets by mints-per-creator within the fresh window. Baseline across all
4,697 mints: 0.85% graduation, 79.2% dead, 6.8% strong, median max SOL raised
0.0108.

| mints/creator | creators | mints | grad (lift) | dead (lift) | strong (lift) | med max SOL | flag rule |
|---|---|---|---|---|---|---|---|
| 1 | 1,596 | 1,596 | 1.63% (1.91×) | 68.9% (0.87×) | 11.8% (1.74×) | 0.204 | directional |
| 2–4 | 327 | 845 | 0.47% (0.56×) | 81.4% (1.03×) | 6.4% (0.94×) | 0.028 | directional |
| 5–9 | 99 | 637 | 0.78% (0.92×) | 81.0% (1.02×) | 6.1% (0.90×) | 0.004 | directional |
| 10–99 | 79 | 1,619 | **0.31% (0.36×)** | 87.5% (1.10×) | **2.3% (0.34×)** | **0.000** | **FLAG** |

The 10+ bucket passes the pre-registered rule on both graduation (0.36×) and
strong-buying (0.34×) at n=1,619 — the F18 negative-creator signal replicates
in a second, independent window. The capital-inflow gradient is monotonic and
stark: median max SOL raised falls 0.204 → 0.028 → 0.004 → 0.000 across the
dose (204× between the extremes), and 79 factory wallets produced 34% of all
tracked mints in the window.

T29 caveats:

- In-window mint counts are NOT a leak-free ex-ante predictor — the final count
  is unknown at launch time. F18's prior-launch-volume version remains the
  leak-free form; F50 is an associational replication, usable mid-wave as an
  identification filter ("this creator is already on mint #10 of the wave").
- F49's coverage verdict is about this catalogue's Aug-2026 tracking window;
  it does not prove wallet reputation is useless in general, only that it is
  unimportable for fresh creators from this source.
- The 1-graduate dirty-flag cohort is directional by construction.
- Association, not causation: high-volume wallets may BE the factory segment.
- Graduation is rare (0.85%); only the FLAG row has adequate n.

## T32 — creator wallet-age forensics via free RPC (2026-12-10)

Data: the same outcome file, grown to 4,854 rows / 2,116 unique creators at
analysis time (launches 2026-12-06 12:07 → 2026-12-10 05:45 UTC), joined
against each creator's on-chain signature history fetched with free public RPC
(`getSignaturesForAddress`, publicnode + mainnet-beta, no API key). Probes:
`~/Documents/AI WORK/Datasets/t32_creator_forensics.py` (pass 1),
`t32_refetch.py` (pass 2, cross-RPC merge) and `t32_final_analysis.py`
(pinned snapshot; outputs `t32_out.txt`, `t32_creators_v2.jsonl`,
`t32_out_v2.txt`). Wallet age at launch = mint created_at − oldest signature
blockTime. 4,779 mints joined (98.5% of rows; the remainder post-date the
wallet snapshot). INTERNAL dataset analysis + free RPC infrastructure — no
external source is cited, so it does not go through the citations ledger.

### Finding F56 — publicnode's signature index is systematically incomplete; cross-RPC merge is mandatory

Pass 1 (publicnode only) returned EMPTY signature pages for 1,341 of 2,112
creator wallets (63.5%) — wallets that demonstrably exist on-chain with
balances and history (mainnet-beta spot checks returned signatures for every
sampled empty-page wallet, including one whose account is closed but whose
history persists). The gaps are not just missing pages: among wallets where
both RPCs responded, mainnet-beta's oldest signature was OLDER than
publicnode's in 75% of cases (258/342), by up to 309 hours — one wallet showed
86 signatures on publicnode but 1,000 (page-saturated) on mainnet-beta. After
the cross-RPC merge (oldest = min of both pages, n = max), 0 wallets remained
empty.

Consequence: pass 1's bucket assignments — and its flag-passing
"fresh(1-24h) graduation 3.95×" cohort — were artifacts of the truncated
index and are VOID; the dropped-cohort graduation bias (1.15% vs 0.59%
joined) was the same defect. All T32 numbers below come from the merged v2
dataset. Standing rule for future signature-history forensics: query ≥2 RPCs
and merge; never trust a single publicnode empty page as evidence of an empty
history.

### Finding F57 — wallet age at launch stratifies outcomes; young (1-7d) is the worst bucket

Baseline across the 4,779 joined mints: 0.858% graduation, 78.82% dead,
6.88% strong_buying. Pre-registered flag rule: n≥30 AND lift >2×/<0.5×.
Bonferroni across the ~22 comparisons run in this task: α'≈0.002.

| bucket (wallet age at launch) | mints / creators | grad (P ≤k) | dead (P ≥k) | strong (P ≤k) | rule flags |
|---|---|---|---|---|---|
| burner (<1h) | 1,097 / 918 | 1.09% (0.845) | 70.7% (1.00) | 9.7% (1.00) | — |
| fresh (1-24h) | 791 / 362 | 0.76% (0.482) | 85.1% (4.6e-6) | **3.4% (1.8e-5)** | strong 0.49× |
| young (1-7d) | 617 / 232 | **0.16% (0.031)** | **90.4% (1.0e-14)** | **3.4% (1.4e-4)** | grad 0.19×, strong 0.49× |
| aged (7-30d) | 233 / 133 | 0.43% (0.405) | 73.8% (0.97) | 10.3% (0.98) | grad 0.50× borderline |
| veteran (>30d, non-saturated) | 392 / 182 | 1.02% (0.752) | 83.9% (0.0066) | 5.6% (0.19) | — |
| saturated (≥1,000 sigs) | 1,649 / 368 | 1.03% (0.817) | 76.3% (0.99) | 7.8% (0.94) | — |

The stratification is NON-monotonic: burners (wallet <1h old) have the LOWEST
dead rate (70.7%) and a healthy 9.7% strong rate, while 1-7-day-old wallets
are the worst bucket on every axis (graduation 0.16% = 0.19× baseline, 1
graduate in 617; dead 90.4%; strong 3.4%). The young-bucket graduation flag
passes the pre-registered rule but its p=0.031 does NOT survive Bonferroni —
label it directional. The dead/strong skews (P ≤ 1.4e-4) do survive; the
veteran dead-rate skew (P=0.0066) is nominally significant but not
multiplicity-robust.

F50 replication inside the merged dataset: creators with 10+ in-window
launches graduate at 0.36% (6/1,664, 0.42× baseline, P(≤k)=0.0117) with 87.0%
dead — the serial-creator negative signal holds a third time, on data repaired
by the cross-RPC merge.

### Finding F58 — first launch by an ESTABLISHED wallet graduates at ~3.4× (flag-passing, multiplicity-robust)

Splitting the 1,603 first-launch-in-window mints by wallet age:

| first-launch cell | mints | grads | grad rate (lift) | P(≥k) | dead |
|---|---|---|---|---|---|
| established wallet (>7d or ≥1,000 sigs) | 383 | 11 | **2.87% (3.35×)** | **5.7e-4** | 69.7% |
| veteran/saturated only (>30d or saturated) | 291 | 10 | **3.44% (4.01×)** | **2.5e-4** | 69.8% |
| young wallet (<7d) | 1,220 | 15 | 1.23% (1.43×) | 0.109 | 68.3% |

The cell passes the pre-registered rule (n≥30, >2× lift) AND is statistically
significant surviving Bonferroni; it is stable across sub-windows (Dec 6-8:
9/331 = 2.72%; Dec 9+: 2/52 = 3.85%). The young-wallet first-launch cell shows
no significant lift (p=0.109) — the split, not first-launch alone, carries the
signal. Both components are ex-ante computable at launch time: wallet age from
on-chain history, prior in-window launch count from the live feed (F18 logic).

Honest status: the two-way cell is an EXPLORATORY refinement (the
pre-registered tests were bucket-level), selected after seeing the bucket
table; it survives multiplicity correction across all ~22 comparisons run
here, but it needs replication on the accumulating fresh window before it
graduates from "identification marker" to "robust marker."

### Finding F59 — (T33) saturation is volume-dependent; non-saturated 10+ launchers are the sharpest negative cohort (0/775 graduates)

Decomposing the saturated bucket by in-window launch volume, against
non-saturated wallets at the same volume (re-runnable harness
`Datasets/t33_replicate_f58.py`; run 2026-12-10 05:59 UTC; joined 4,790;
baseline grad 0.856% / dead 78.75% / strong 6.91%):

| cell | mints | grad (lift, P≥k) | dead (P≥k) | strong (P) |
|---|---|---|---|---|
| SAT vol1 | 171 | **3.51% (4.10×, 0.0038)** | 68.4% | **15.2% (2.20×, 0.0001)** |
| SAT vol2-9 | 586 | 0.85% (1.00×) | 72.4% | 10.9% |
| SAT vol10+ | 896 | 0.67% (0.78×) | 80.2% (0.15) | 4.6% (0.0023 low) |
| non-sat vol1 | 1,430 | 1.40% (1.63×, 0.025) | 68.7% | 11.4% |
| non-sat vol2-9 | 932 | 0.43% (0.50×) | **85.6% (5.2e-8)** | **4.0% (9.6e-5 low)** |
| non-sat vol10+ | 775 | **0.00% (0/775, P=0.0013)** | **94.5% (1.5e-34)** | **0.0% (0/775, P=7.9e-25)** |

Three readings:

1. The saturated bucket's healthy 1.03% graduation rate is ENTIRELY driven by
   its first-launch wallets (SAT vol1: 3.51%, 4.10×; strong 15.2%, 2.20×) —
   the F58 population. Saturated mid/high-volume wallets fall back to baseline
   or below (0.85%, 0.67%). "Saturated" is not a uniform quality marker; it
   is a volume-dependent adjustment.
2. Non-saturated 10+ launchers (34 creators; median 16 mints each, max 89;
   lifetime signatures median 519 — just under the 1,000 saturation cut;
   median 26 sigs/mint, real but limited trading) are the sharpest negative
   cohort the program has found: 0/775 graduates, 0/775 strong_buying, 94.5%
   dead. Both zero cells pass the pre-registered rule (n≥30, <0.5×); the
   dead/strong p-values (≤1e-24) survive any correction and the zero-grad cell
   (p=0.0013) is borderline in the combined T32+T33 family (α'≈0.0013).
   Sharper than the pooled 10+ bucket (F50: 0.36%) because it isolates
   wallets whose total activity stayed under the saturation threshold.
3. The volume gradient is monotonic within both saturation states (non-sat
   1.40% → 0.43% → 0.00%; sat 3.51% → 0.85% → 0.67%): in-window launch volume
   is the dominant axis, and wallet saturation only adds at the low-volume end
   (vol1: 3.51% vs 1.40%).

Honest status: the SAT vol1 grad lift (p=0.0038) does NOT survive Bonferroni
in the combined family — directional; its strong lift (p=0.0001) does. The F58
headline cell (p=5.7e-4) already captures the sat-vol1 signal and survives
everything; F59 localizes it. The non-sat 10+ zero cells are identification
markers pending fresh-window replication.

T32 caveats:

- Identification only. Monetization is closed (T30/T30b, F51-F52): no
  tradeability, entry, or profit claims attach to any T32 cohort.
- "First launch in window" ≠ first launch ever: the window starts
  2026-12-06; a wallet may have launched before it. Wallet age ≥7d partially
  controls for this (an old wallet launching now is not a fresh deployer).
- Saturated-wallet ages are lower bounds (≥1,000 signatures; pagination caps
  at 1,000/page, so >1,000 is indistinguishable from =1,000). 368 of 2,116
  wallets (17%) are saturated.
- Wallet age uses oldest-signature blockTime (~1s granularity) vs mint
  created_at from PumpPortal; small clock skew is possible (same caveat as
  contact_delay_sec, F55).
- Buckets overlap creators: a wallet's mints can span buckets as its age
  crosses a boundary at launch time (2,195 bucket-creator slots vs 2,116
  unique creators). The unit of analysis is the mint.
- Single ~4-day window (recency gate satisfied); the young-bucket graduation
  flag is directional (Bonferroni-fragile); the headline cell awaits
  fresh-window replication (T31-4 trigger ~2026-12-12).
- F59 cells are a post-hoc decomposition of the T32 buckets (exploratory);
  the SAT vol1 cell overlaps the F58 saturated component. Multiplicity family
  for the note is T32+T33 combined (~40 comparisons, α'≈0.0013).

## T36 — metadata URI presence (`has_uri`) is not a reliable ex-ante marker (2026-12-10)

Data: `data/social_metadata.jsonl` (20,481 rows → 20,216 unique mints;
captures 2026-12-06 16:31 → 2026-12-10 07:36 UTC) joined against
`data/launch_outcomes.jsonl` (5,169 mints; launches 2026-12-06 12:07 →
2026-12-10 07:04 UTC) → **3,266 joined mints**. `has_uri` is recorded by
`social_capture.py` straight from the PumpPortal create-event payload
(`uri`/`metadataUri`, L96/L104) — a genuine ex-ante observation of dev
launch-prep made before any trading; `meta_fetched` is a separate field and the
contingency table confirms the two are not conflated (no create event has a
fetched URI without carrying a URI). Probe:
`~/Documents/AI WORK/Datasets/t36_has_uri.py` (output `t36_out.txt`). INTERNAL
dataset analysis — no external source cited, so it does not go through the
citations ledger.

### Finding F62 — `has_uri=False` is a creator-concentrated, partly-degenerate mixture, not a usable discriminator (NEGATIVE)

Only 54 of 3,266 joined mints (1.65%) were created without a metadata URI.
Clean baseline (excluding the F60 `anomalous_complete` class, n=3,226):
graduation 1.12%, dead 76.8%.

| cell | mints | grad | dead | strong |
|---|---|---|---|---|
| has_uri=True | 3,172 | 1.13% | 77.2% | 7.3% |
| has_uri=False | 54 | **0.00% (0/54)** | **50.0%** | 7.4% |

The zero-graduate cell is **underpowered, not informative**: at the 1.12%
baseline a 54-mint cell expects ~0.6 graduates, and P(≤0 | n=54, p=0.0112)
= 0.55. The mechanical flag rule (n≥30, <0.5× lift) fires on the 0.00× lift,
but that is a **false flag** — unlike the program's earlier flagged zero cells
(F50 10+ bucket expected ~14 graduates; F59 non-sat 10+ expected ~6.6), this
cell expects <1 event, so its zero carries no evidence. A lift-based rule can
fire on any zero cell whose expected count is below 1.

The only statistically strong contrast is the dead deficit (50.0% vs 76.8%,
raw P(dead ≤ 27) ≈ 1.8e-5), and it is **confounded**:

- **Creator concentration.** One creator (`58Zm2RGY…`) accounts for 26 of the
  54 no-URI mints (48%) at a 42.3% dead rate of their own. Removing that single
  creator leaves 16/28 dead (57.1%), P = 0.0175 — which does not survive
  multiplicity control.
- **Heterogeneous / degenerate create events.** The cell mixes 16 mints with
  empty symbol AND name in the social record, 15 no-pattern outcome records of
  which 14 have no trajectory rows at all (degenerate tracker records, not real
  launches), and 4 strong_buying mints that are all empty-symbol. It is not a
  coherent "dev chose no URI" behavioral cohort.
- **F60 check.** 0 of the 54 carry `anomalous_complete`, so the instant-
  graduation class is not contaminating the cell — the confounding is
  creator/artifact, not F60.

The truly-clean no-URI subset (not the top creator, symbol+name present, has
patterns, has a trajectory) is n=12, 12/12 dead (100%), 0 graduates — but n=12
is underpowered and the subset is a post-hoc cleaning, so this is exploratory
only.

Verdict: **NEGATIVE.** Metadata-URI presence is not a reliable ex-ante
identification marker. The no-URI cell is a creator-concentrated, partially
degenerate mixture; its grad-zero is underpowered (a false flag) and its dead
deficit does not survive creator deconfounding + multiplicity. Directional
(underpowered, exploratory) hypothesis for future powered testing: no-URI
launches may form an avoidance cohort (100% dead in the clean n=12 subset), but
this needs a window with ≥30 clean no-URI mints before it can be tested.

T36 caveats:

- Identification only. Monetization is closed (T30/T30b, F51-F52): no
  tradeability, entry, or profit claims attach to any T36 cohort.
- `has_uri` is a create-event field, so it is only as clean as the PumpPortal
  WS feed; the empty-symbol/no-pattern members show the feed emits degenerate
  create events that a live consumer must filter (sym+name present, has
  trajectory, has patterns) before treating `has_uri` as behavioral.
- The joined set (3,266) is ~63% of outcome mints; the ~1,900 unjoined mints
  lack a social record (WS gaps / non-pumpfun mints) and are excluded, not
  treated as has_uri=True.
- Single ~4-day window (recency gate satisfied); the clean-subset 100%-dead
  observation is directional by construction (n=12).

## What this changes (T29)

- Action item #7 in `research_sources.md` is closed: the ansem_intel KOL join
  was pulled and tested; the external-reputation route is infeasible (F49).
- F18's creator-volume negative signal now has two independent windows (F50
  replicates it flag-passing) — the identification filter is robust.
- Offensive candidate list unchanged: the execution/exit-side edge at sub-1h
  horizons (`launch_trajectories.jsonl`) remains the only untested route.
  *(Annotated 2026-12-10: since tested by T30/T30b — NEGATIVE, F51-F52, see
  `sub1h_exit_edge.md`.)*

## What this changes (T32)

- The creator dimension now carries three identification signals: prior-launch
  volume (F18/F50, replicated 3×), serial-rug concentration (F19), and wallet
  age × first launch (F57/F58). The wallet-age axis was previously untested
  (the only prior touch was launch_window_dynamics.md's first-seen times).
- Infrastructure rule recorded in F56: signature-history forensics must
  cross-RPC-merge; a single publicnode empty page is not evidence of an empty
  history. This invalidates pass 1 of this very task and is the first measured
  defect of a "free RPC" route in the program.
- Offensive routes remain closed (T30/T30b). F58 is the strongest ex-ante
  creator marker found so far (3.35-4.01×, multiplicity-robust), but it is an
  identification label, not a trade — and it awaits fresh-window replication.
- F59 (T33) localizes F58: the marker is LOW-VOLUME established wallets
  (first-launch × saturated: 3.51%, 4.10×). It also isolates non-saturated
  10+ launchers as the sharpest negative cohort (0/775 graduates, 0/775
  strong_buying, 94.5% dead) — a cleaner factory detector than the pooled
  volume bucket (F50).

## What this changes (T36)

- The metadata/URI feature family is closed: `has_uri` is not a usable ex-ante
  discriminator (F62). Together with T28b (tweet content NEGATIVE, F46-F48) and
  F47 (no-socials avoidance), the social/feed-metadata dimension carries no
  reliable fresh-window identification signal beyond creator volume.
- Methodological lesson recorded in F62: the pre-registered lift-based flag rule
  (n≥30, >2×/<0.5×) can FALSE-flag an underpowered zero cell (expected count
  <1). Future zero-cell cohorts must also report the expected count and P(≤0);
  a flag on a cell expecting <1 event is not evidence. This is the first cohort
  in the program where a flagged zero cell fails that sanity check.
- Data-quality fact: `has_uri=False` create events are dominated by a few
  creators and by degenerate/empty-field events — a capture-side mixture that
  any future use of the social feed must filter (sym+name present, has
  trajectory, has patterns) before treating `has_uri` as behavioral.
- Identification-only; monetization remains closed (T30/T30b, F51-F52).

## EXTERNAL CONFIRMATION (2026-12-12): F58-EXT on the 798K Slinky21 corpus

Independent pre-block0 window (Jun 5 – Jul 14 2026), `tokens.parquet` creator-history
columns (`creator_past_rugs`, `creator_past_tokens` — pre-window history the corpus
builder reconstructed from full trade history). Replicated by `hf_corpus_replicate.py`
→ `research/external_corpus_log.md`, citation [53]/[58]. Suspect-excluded (§2.1).

- **Clean creator history = 2.1× gradient:** `creator_past_rugs==0` graduates at
  **1.213%** (n=169,956) vs `rugs>=1` at **0.579%** (n=626,975).
- **First-launch advantage:** `creator_past_tokens==0` → **1.149%** vs 0.55–0.65%
  for every experienced bucket (1–10, 11–100, >100 flat). The advantage is for the
  FIRST coin, then saturates — matching the CCS'26 paper's Appendix J ("graduation
  rate drops sharply after the first coin within a community") and our F58.

This is external, 1000×-scale confirmation of F58 (established first-launch, 2.72×
on our n=749) and the R2 serial-rug score direction. **Clean creator history is the
strongest surviving identification signal** — but it predicts GRADUATION, not profit
(see T25-CLOSE: graduates median −87% at 24h). Identification-only; monetization closed.

## Sources

[4] https://huggingface.co/datasets/Diogenesprofesor/memecoins-solana
[55] https://huggingface.co/datasets/Diogenesprofesor/memecoins-solana/resolve/main/ansem_intel/LEEME.md — ansem_intel wallet catalogue - LEEME (dataset docs)
[56] https://huggingface.co/datasets/Diogenesprofesor/memecoins-solana/resolve/main/ansem_intel/reputacion/LEEME.md — ansem_intel/reputacion - LEEME (wallet verdict table docs)
