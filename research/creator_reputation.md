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