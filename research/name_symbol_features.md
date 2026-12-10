# Token name / symbol text as ex-ante discriminators (T37)

**Status:** research — T37, 2026-12-10. **Verdict: NEGATIVE** (no robust ex-ante
name/symbol discriminator). Internal project data only.

**Provenance.** `data/social_metadata.jsonl` (create-event payload: `name`,
`symbol`, `has_uri`, captured by `social_capture.py`) joined to
`data/launch_outcomes.jsonl`, window **2026-12-06 → 2026-12-10** (≤1-month
fresh). Read-only probes `Datasets/t37_name_symbol.py` + `Datasets/t37_deepdive.py`
(outputs `t37_out.txt`, `t37_deepdive_out.txt`). No external source; nothing added
to the citation ledger — the grounding is the live-capture files themselves.

**Question.** Does the *text* of a token's name/symbol — the one launch-time field
set by the deployer that is neither the creator wallet (creator_reputation) nor the
metadata URI (has_uri, F62) — carry ex-ante information about the outcome?

## Method (pre-registered)

Feature set fixed before inspecting outcome correlations:

- `ticker_only`: symbol == name (case-insensitive).
- `name_len` / `sym_len` buckets.
- `sym_allcaps`: symbol entirely uppercase.
- `digits`, `non_ascii` present in symbol/name.
- keyword families (fixed, word-boundary): `ai_tech`, `celebrity`, `animal`,
  `meme_slang`, `food`.

Clean cohort: drop `anomalous_complete` (F60) and require symbol+name present →
**n = 3,232** (the deep-dive ran minutes later on n = 3,241 as the daemons kept
appending; the adjudication below uses the n = 3,232 snapshot). Baseline:
grad **1.11%** (36), dead **76.8%**, strong_buying **8.3%**.

Decision rule (program standard + the T36 lesson): FLAG requires n ≥ 30 AND a
>2× or <0.5× lift AND expected count ≥ 1; a cell with expected < 1 is reported
UNDERPOWERED, never flagged. Power is taken on the high-rate dead/strong contrasts
(graduation at 1.11% / 36 positives is too rare to power). Exact binomial P and
expected counts are reported for every cell.

## Result — no cell passes the rule

**No dead-contrast cell anywhere exceeds the 2× / 0.5× bound** (dead-rate lifts
span 0.82×–1.15× across all 25 feature levels). Two *strong*-contrast cells
mechanically trip the lift rule; both fail validation:

### `celebrity=True` — creator-batch artifact, not a market signal

n = 38 (tokens: trump 25, elon 10, musk 2, putin 1). Raw strong_buying **26.3%**
(10/38, 3.16×, P = 0.0009 — the only cell surviving Bonferroni α′ ≈ 0.002 over 25
tests). But the 10 strong mints are **7/10 from two creators**, including **five
identical "Official Barron Trump" relaunches by one creator** (`58zyB7Es5q…`, also
the cell's top creator at 16%). Removing that creator: strong drops to **15.6%**
(5/32, lift **1.88× — below the 2× rule**). The early/late window split looks
consistent (26.3% both halves) only because the same creator's Barron batch spans
both halves. The cell also contains offensive-name tokens ("Official Donald Jew
Trump"). **Verdict: a serial-relauncher batch, not a deployer-agnostic feature.**

### `meme_slang=True` — weak indirect contrast

n = 78 (wif 34, goat 28, moon 10, wojak 4). The flag fired on the *strong* rate
being low: **2.6%** (2/78, 0.31×, P = 0.0399) — two events, fails Bonferroni. The
dead contrast is **87.2%** (lift 1.14×, below the rule). Robust to creator-deconfound
(85.1% dead minus top creator) but the effect is small and rests on an indirect
outcome with 2 events. **Verdict: not a discriminator.**

## Directional observations (all below threshold — recorded, not findings)

- **All-caps symbols look worse:** `sym_allcaps=True` dead 80.3% / strong 6.5%
  (n = 2,092) vs `False` dead 70.4% / strong 11.7% (n = 1,140). Coherent
  "spammy-looking ticker → worse outcome" direction, but the strong lift is only
  **1.80×** (< 2×) and the dead lift 0.92× — directional, not a flag.
- `ticker_only=True` is neutral (dead 71.9%, strong 10.1%, n = 1,023).
- `non_ascii=True` is mildly better (strong 12.5%, dead 66.7%) but n = 72 and
  P = 0.14 — noise-level.

## Verdict

**NEGATIVE.** No pre-registered name/symbol text feature is a robust ex-ante
discriminator of graduation, dead, or strong_buying in the fresh window. The two
apparent flags are a creator-batch artifact (celebrity) and a weak two-event
contrast (meme_slang); the coherent directional signals (all-caps worse) fall below
the effect-size rule. This closes the token-name/symbol text family.

## Caveats

- Identification-only — no causal or tradeability claim (monetization closed,
  T30/T30b; F51–F52).
- Keyword sets are arbitrary but were fixed pre-registration; other word choices
  could surface different cells (multiple-comparisons risk).
- Graduation is underpowered (36 positives); the dead/strong contrasts carry the
  power, and dead is the higher-base-rate, less-actionable outcome.
- Single ~4-day window; regime may shift. Live data grew between the adjudication
  (n = 3,232) and the deep-dive (n = 3,241).

## What this changes

- The **create-event metadata family is now fully tested and negative**: `has_uri`
  (F62, `creator_reputation.md`) and name/symbol text (F63, this note) are both not
  usable ex-ante discriminators.
- New methodological lesson: **a keyword/feature "signal" driven by one creator's
  duplicate relaunches is not a market-level discriminator** — always deconfound by
  creator and inspect the member mints before believing a small-n cell (the
  celebrity cell's 5 identical "Barron Trump" mints).
- **F18 (prior-launch volume, leak-free) remains the only ex-ante predictor that
  survives**, now replicated across T29/T32/T33. Every other ex-ante launch-time
  family (features, risk scores, social presence, tweet content, URI, name/symbol)
  is closed.

## Sources

Internal-only: no external sources cited; `sources.py verify` reports 0 cited
sources for this note (expected, exit 0).