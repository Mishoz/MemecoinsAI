# MemecoinsAI — Pattern Index (learned-pattern catalog)

**Date:** 2026-12-10 · **Branch:** feature/p0-p1-foundation · **F-numbers:** F1 + F9–F71 in use
**Scope:** every outcome-discriminating pattern discovered across the free/self-serve
capture corpus, with its verdict and the note that grounds it. This is a *learning*
artifact — it answers "what patterns exist and what do they actually predict."

**Read this with `research/PROGRAM_STATUS.md`** (program-level synthesis). The index
below is the pattern-level catalog; PROGRAM_STATUS is the bottom line.

---

## Method — the flag rule every "survivor" passed

A pattern is a **strict-bar survivor** only if it cleared all three pre-registered gates:

1. **Cohort size** n ≥ 30 (underpowered cells are never flagged — expected-count guard).
2. **Effect-size gate** lift > 2× or < 0.5× vs the population baseline.
3. **Multiplicity-corrected exact binomial** at the family's Bonferroni α′
   (e.g. α′ = 0.05/42 = 0.00119 for the T46/T47 family; α′ = 0.05/24 = 0.00208 for T53).

**Ex-ante discipline:** any predictor usable at decision time counts only strictly-prior
events (established by the T53 look-ahead fix). **Identification ≠ profit:** every lift
below is an outcome-*incidence* lift, not a monetizable edge. See §5.

---

## §1 — Strict-bar survivors (passed pre-registration)

| F# | Pattern | Verdict | Key stat | Note |
|----|---------|---------|----------|------|
| **F70** | first-60s reserve dynamics (first_sol / peak_gain / first_real_sol cells) | **POSITIVE identification** (7 cells: dead-suppression + strong-boost within the watchlist) | A5 ≥10 SOL → strong 90.4% (3.70×); monetization NEGATIVE (median −53%…−92%) | `prospective_capture.md` (T47/F70) |
| **F58** | first launch by an **established wallet** (>7d or ≥1,000 sigs) | **REPLICATED on fresh window** (FLAG-passing, multiplicity-robust) | orig grad **2.87% (3.35×)**, n=383, p=5.7e-4; **fresh window 3.78% (4.0×), n=423, p=4.1e-6** | `creator_reputation.md` (T32/T33); `forward_validation_log.md` |
| **F59** | **non-saturated 10+ launchers** = sharpest *negative* cohort | **REPLICATED on fresh window** (negative direction) | orig **0/775 graduates**; **fresh window 0/1,314 (53 creators), P~1e-6**; saturation is volume-dependent | `creator_reputation.md` (T33); `forward_validation_log.md` |
| **F50 / F18** | serial-creator **prior-launch-volume dose-response** | replicates flag-passing; now shown **redundant with F70** | F71/T53: F18×F70 do not combine — F70 subsumes F18 | `research_sources.md`, `creator_reputation.md` |
| **F17** | **factory / recycled-tweet batches** | **clean NEGATIVE filter** | batches **87% dead** | `tweet_factory.md` |
| **F22** | **creator rug-history** | clean large-sample filter | directional | `early_window_microstructure.md` |

---

## §2 — Tier-2 directional identifiers (real but not strict-bar)

| F# | Pattern | Note |
|----|---------|------|
| **F21** | early net flow: **≥60 SOL → 79.37% grad (155×, n=126)**; 20–60 SOL → 33.67% (65.8×, n=1,791) | `early_window_microstructure.md` |
| **F23** | holder concentration = insider-prefill marker | `whale_concentration.md` |
| **F34** | whale-concentration inverse relationship | `whale_concentration.md` |
| **F33** | balanced early-trading "sweet spot" | `whale_concentration.md` |
| **F39** | `initial_market_cap_sol` monotonic graduation lift — **largest identification lift measured** | `redpump_launch_features.md` |
| **F31** | delayed dev sell (60–300 s) → 3.2× dump risk | `dev_sell_signal.md` |
| **F44** | smugcalls winner-identifier | `smugcalls_signal.md` |
| **F26/F28/F29** | "well-equipped project" effect; factory hypothesis **REFUTED** | `redpump_social_presence.md`, `bundle_detection.md` |
| **F40** | `description_length` non-monotonic "Goldilocks" lift | `redpump_launch_features.md` |
| **F57** | wallet-age stratifies graduation (non-monotonic) | `creator_reputation.md` |
| **F14 / F19** | tweet factories / serial rug-pullers | `tweet_factory.md` |

---

## §3 — Decisive negatives (what does NOT predict — equally important)

| F# | Negative result | Note |
|----|-----------------|------|
| **F24** | early net flow ≥20 SOL: 5→10 min p50 **−5.9%** (n=1,486); graduation is a milestone, not profit | `early_window_microstructure.md` |
| **F32** | the dump **PRECEDES** the dev sell — the signal is lagging, not leading | `dev_sell_signal.md` |
| **F35** | graduation signal is **INVERTED** for short-term returns (decisive negative) | `whale_concentration.md` |
| **F41** | F39's lift does **not replicate** in the corpus (population gap) | `redpump_launch_features.md` |
| **F11** | tweet fields **inversely** associated with graduation | `fresh_window_features.md` |
| **F38** | pumper predictability closed identification-only — no exit rule monetizes | `pumper_predictability.md` |
| **F43** | high-mcap buying: profitability NEGATIVE | `high_mcap_profitability.md` |

---

## §4 — Closed identification families (tested, no robust cell survives)

- **has_uri** (F62) · **name/symbol text** (F63) · **social presence** (F64) ·
  **CEX pattern outcomes** (F69) · **tweet content** (F46–F48) ·
  **KOL/wallet reputation** (F49 — infeasible, 3.4% coverage) ·
  **on-chain launch-era microstructure** (F61 — infeasible for graduates on free RPC).
- **Stacking (F71/T53):** F18 × F70 do not combine — F70 subsumes F18.

---

## §5 — The monetization verdict (why none of this is an edge)

**Zero monetizable offensive (buy-side) edges exist in the free/self-serve data space —
confirmed 7+ independent times** (F24, F38/F51–F53, T30/T30b survivorship artifacts, F43,
T47 profit check, and the prior exit sweeps). Structural reasons, each independently
sufficient:

1. **Identification ≠ profit.** F70 A5 ≥10 SOL flags strong_buying at 90.4% (3.70×) yet
   forward medians are −79.6% / −92.2% — `strong_buying` is a lifetime label, not a promise.
2. **Lottery payoff you cannot pick.** ALL +5min mean +127.6% vs median −37.9%, netPos 17.4%;
   only ~15–17% of trades net positive.
3. **You are the exit liquidity** (negative-sum after fees/slippage/MEV).
4. **Selection-biased population** — the sniffer watchlist only sees mints already pumped ≥2 SOL.
5. **The profitable window is access-gated** — 0/48 graduates' launch eras reachable on free RPC (F61).
6. **The "robust" cells were survivorship artifacts** (F52).

**Standing constraint:** free/self-serve sources only; research scoring only, never a trade
action (AGENTS.md §8). Paid RPC and credential-gated sources are excluded.

---

## Cross-references

- **Program synthesis:** `research/PROGRAM_STATUS.md`
- **Prospective capture + T47/F70 + T53/F71:** `research/prospective_capture.md`
- **Capture infrastructure (F54/F55/F60/F61/F66/F67):** `research/capture_infrastructure.md`
- **Creator reputation (F56–F59, F62):** `research/creator_reputation.md`
- **Pattern library / watch outcomes:** `research/pattern_library.md`, `research/pattern_watch_outcomes.md`