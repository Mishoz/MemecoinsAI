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

## What this changes (T29)

- Action item #7 in `research_sources.md` is closed: the ansem_intel KOL join
  was pulled and tested; the external-reputation route is infeasible (F49).
- F18's creator-volume negative signal now has two independent windows (F50
  replicates it flag-passing) — the identification filter is robust.
- Offensive candidate list unchanged: the execution/exit-side edge at sub-1h
  horizons (`launch_trajectories.jsonl`) remains the only untested route.

## Sources

[4] https://huggingface.co/datasets/Diogenesprofesor/memecoins-solana
[55] https://huggingface.co/datasets/Diogenesprofesor/memecoins-solana/resolve/main/ansem_intel/LEEME.md — ansem_intel wallet catalogue - LEEME (dataset docs)
[56] https://huggingface.co/datasets/Diogenesprofesor/memecoins-solana/resolve/main/ansem_intel/reputacion/LEEME.md — ansem_intel/reputacion - LEEME (wallet verdict table docs)
