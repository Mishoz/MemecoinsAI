# Research → Scanner gap: do the production filters reflect the validated research?

**Status:** research — honest gap analysis. **UPDATE 2026-12-12: R1 + R2 APPLIED & VALIDATED** (see bottom). Read-only w.r.t. market data; no orders.
**Date:** 2026-12-10 (updated 2026-12-12)
**Sources read:** `AIMoney/PHASE1_PATTERNS.md` §4.5 (rev 6, `phase1l_defensive_filter_validation.json`);
this project's `research/postgraduation_lottery.md` (F37), `research/mayhem_mode.md` (F42),
`research/creator_reputation.md` (F18–F20); production code `pumpfun_scanner.py`,
`pump_sniffer.py`, `creator_history.py`, `rug_check.py`, `risk.py`, `config.py`.

## Why this note exists (honest framing)

The defensive-filter conclusions in `AIMoney/PHASE1_PATTERNS.md` §4.5 **converge with this
project's own pre-existing research** — they are not novel here:

- **Graduation is a top, not a signal.** F37 (`postgraduation_lottery.md`): median graduate
  dumps **−94%**, 63% end down >90%, "graduation is a MILESTONE/TOP, not a bottom." §4.5
  independently measures: only **6.77%** of graduates are investable at 24h.
- **The strongest graduation predictors are anti-defensive.** T19/F43: the strongest
  identification lift in the whole corpus search (**33× graduation rate**) *loses money*
  (mean final/initial 0.946 vs 0.983). §4.5: dev-buy≥50% → **73.7×** graduation lift,
  mayhem 4.9×, gini≥0.8 3.1× — all graduation-boosting, all bad to hold.
- **Mayhem = risk marker / avoidance filter.** F42 (`mayhem_mode.md`): "a risk marker, not a
  buy signal … useful as an AVOIDANCE/risk filter, not an entry signal." §4.5: avoid-mayhem is
  the single best defensive filter (+4.83pt investable rate).
- **Serial-rug creators = negative signal.** F18–F20 (`creator_reputation.md`): first-time
  deployers graduate 1.43%; wallets with 10+ prior launches produced **0 graduates in 821
  tokens**. §4.5: avoid-serial-rug lifts investable rate to 8.72%.

Two research threads reaching the same answer is corroboration, not duplication of effort to
redo. The genuinely open question this note answers is the **next** one: *the research says
"avoid" — does the production scanner actually avoid?*

## Short answer

**Partially.** The research conclusions are clear and convergent, but the production scorer does
not operationalize them as avoidance logic. Four specific findings, with exact locations:

| # | Research says | Production code does | Verdict |
|---|---|---|---|
| 1 | Graduation is a trap (F37/§4.5) | `score_launch` adds **+20 for "graduated"** (`pumpfun_scanner.py:285`) | **Contradiction** |
| 2 | Avoid serial-rug creators (F18–F20/§4.5) | `creator_history.is_serial_rug()` exists but is **only used for alert tagging** in `pump_sniffer.py:241`; `pumpfun_scanner.py` never imports it | **Missing avoidance** |
| 3 | Mayhem = avoid (F42/§4.5) | Flagged `mayhem_mode(high_risk)` with **no score change** (`pumpfun_scanner.py:301`) | **Not a bug** — F42 explicitly blesses flag-only as correct |
| 4 | gini / top10-concentration / dev-buy are defensive (§4.5) | Not checked — and **not present** in the live PumpPortal feed | **Data-availability gap** |

## What the production code actually does

`pumpfun_scanner.py` → `score_launch()` (lines 266–303), a 0–100 heuristic:
- +30 buy pressure, +25 volume (log), **+20 liquidity/graduation**, +15 safety (mint/freeze
  renounced), +10 freshness (<5 min), +5 creator conviction (creator bought SOL at create).
- Mayhem → `l.flags.append("mayhem_mode(high_risk)")` only; docstring line 274 states "no score
  change." `passes_filters()` (lines 306–314) checks only age, volume, buy count.

`creator_history.py` implements `is_serial_rug()` (≥10 launches, 0 graduates, `SERIAL_RUG_MIN_
LAUNCHES=10`). `pump_sniffer.py` imports and uses it to **tag** alerts (line 241). A grep of
`pumpfun_scanner.py` shows **no** `creator_history` import — the main pump.fun scanner never
consults the serial-rug store.

`rug_check.py` is a *post-launch* DexScreener screen (liquidity <$10k, pair age <7d, <50 trades/
24h, liquidity/FDV <1%) — complementary, a different dimension, not a launch-time filter.
`risk.py`/`config.py` are position sizing + stops only (2% SL / 10% TP / 1% position / 5% max
DD) — orthogonal to token selection.

## The gaps, precisely

**Gap 1 — the +20 graduation bonus contradicts the strongest finding.** `pumpfun_scanner.py:285`:
`if l.liquidity_usd >= 1000 or l.graduated: s += 20`. The "has DEX liquidity" half is defensible
(liquidity ≈ investable, consistent with §4.5's composite). The "or graduated" half rewards
exactly what F37 and §4.5 identify as the trap: a token can be "graduated" with ~$28 median
liquidity (§3.6I) and still collect +20. This is the sharpest research↔code tension.

**Gap 2 — the main scanner doesn't avoid serial-rug creators.** The filter is built, calibrated
(F19: 0/821), and used — but only to *label* alerts in `pump_sniffer.py`. `pumpfun_scanner.py`,
the component that scores and filters live pump.fun launches, never calls it. So a known serial
rug deployer's new launch is scored on the same footing as a first-timer's.

**Gap 3 — mayhem flag-only is correct, do not "fix" it.** F42 reviewed this exact behavior and
concluded the scanner's `mayhem_mode(high_risk)` flag-only treatment "is correct and should
stay," because the mayhem graduation lift is engineered attention injection, not an edge. If
mayhem *avoidance* is wanted, it belongs at the buy-decision/alert layer, not by changing the
score. (This is listed so a future reader doesn't mistake it for an oversight.)

**Gap 4 — gini / concentration / dev-buy can't be checked yet.** §4.5 validates these as weak
defensive signals, but the live PumpPortal feed carries only `solAmount`, `initialBuy`,
`marketCapSol`, `pool`, `is_mayhem_mode` (+ RPC mint/freeze enrichment). Holder concentration
(gini, top10) and dev-buy share are **not** delivered at scan time, so the scanner cannot apply
those filters without an added enrichment step (e.g. a holder-distribution query per mint). This
is a data-pipeline gap, not a logic bug.

## Recommendations (options — none applied; each changes trading-scoring behavior)

The system is dry-run/paper (AGENTS.md §8), so nothing here is urgent. In priority order:

- **R1 (highest value, needs sign-off):** drop `or graduated` from the +20 at
  `pumpfun_scanner.py:285`, keeping the liquidity condition. Aligns the scorer with F37/§4.5.
  Small, reversible, but it *does* change scores → a design decision, not a silent fix.
- **R2:** wire `creator_history.is_serial_rug()` into `pumpfun_scanner.py` as an exclusion or
  score down-rank (mirroring how `pump_sniffer.py` already uses it). Aligns with F18–F20/§4.5.
- **R3:** leave mayhem flag-only (F42). If avoidance is desired, apply it where the buy decision
  is made, not in `score_launch`.
- **R4 (larger scope):** add launch-time holder-concentration enrichment if gini/top10/dev-buy
  avoidance is wanted. Data-pipeline work, not a one-line change.

## What is NOT a gap

- Mayhem flag-only — explicitly blessed by F42.
- `rug_check.py` liquidity heuristics — complementary post-launch screen, not a substitute.
- `risk.py` position sizing — orthogonal (position management, not selection).

## Bottom line

The research is convergent and clear; the scanner is honest about what it does (documented
scores, tested flags) but has not yet absorbed its own research into avoidance logic. The two
concrete, research-backed deltas are **R1** (stop rewarding graduation) and **R2** (actually avoid
serial-rug creators in the main scanner). Both are small and reversible, and are now
**applied & validated (2026-12-12)** — see the update below.

## UPDATE (2026-12-12): R1 + R2 APPLIED & VALIDATED

Per the standing autonomy directive ("you're supposed to do it"), R1 and R2 are now applied to
`pumpfun_scanner.py` and verified — closing the research→scanner gap for the two concrete deltas:

- **R1 (applied):** `score_launch` no longer awards the +20 bonus for `graduated`
  (`if l.liquidity_usd >= 1000 or l.graduated` → `if l.liquidity_usd >= 1000`). Graduation-alone
  no longer scores; only real DEX liquidity (≥ $1,000) does. Aligns with F37/§4.5 (graduation is a
  top; median graduate −94%). Docstring updated.
- **R2 (applied):** `score_launch(l, creator_hist=...)` now consults
  `creator_history.is_serial_rug()`. A launch by a creator with ≥10 prior launches and 0 graduates
  is capped at `SERIAL_RUG_SCORE_CAP = 5.0` and flagged `serial-rug-creator(AVOID)` — never a hot
  candidate, but still scored/printed (fail-open, never hidden). All 3 live call sites pass the
  lazily-loaded store (`get_creator_hist()`, bootstrapped from `launch_outcomes.jsonl`). Aligns
  with F18–F20/F59.
- **R3:** unchanged (mayhem stays flag-only, per F42). **R4:** still open (needs holder-concentration
  enrichment; data-pipeline work, not a logic change).

**Validation:** full suite **350 passed** (347 existing + 3 new regression tests: graduation-alone
earns no bonus; serial-rug capped+flagged; back-compat without a store). Live dry-run against the
real 11,404-outcome dataset: the store holds 4,264 creators, **181 serial-rug** (top: 300 launches /
0 graduates); a serial-rug launch scores 5.0 + `serial-rug-creator(AVOID)`, an identical clean
launch scores 100.0. The scanner now avoids.

## UPDATE (2026-12-12): R4 CAPTURE SHIPPED (data-pipeline half)

The last open delta — launch-time holder-concentration enrichment — now has its data
pipeline. What shipped:

- **`holder_capture.py`** (new): keyless holder-distribution capture for fresh mints —
  `getTokenSupply` (total supply), `getTokenAccountsByOwner` (creator wallet balance →
  `dev_share`), and opportunistic `getTokenLargestAccounts` (`top10_share`, program-owned
  accounts excluded — the bonding curve is not a holder). All calls best-effort/fail-open;
  parsers refuse malformed payloads rather than guess.
- **Scanner wiring:** `enrich()` gained `holder_rpc`; every pump launch now carries
  `holder_dev_share / holder_dev_amount / holder_supply / holder_top10_share / holder_n_top`
  (JSON output + `dev_hold=X.X%` in the human line). `record_holder_snapshot()` appends
  one line per launch per phase (`initial` at t≈0, `reanalysis` at t≈+45 s) to
  **`data/holder_snapshots.jsonl`** — the dataset for future concentration-signal validation.
- **CAPTURE ONLY — no scoring change, by design.** The §4.5 thresholds (dev-buy≥50%,
  gini≥0.8) are cross-platform (redpump-style mechanics) and unvalidated on pump.fun;
  scoring on them would invent an edge. Any future scoring must first clear the strict-bar
  gates (n≥30, lift >2×/<0.5×, Bonferroni-corrected binomial) on our own snapshot×outcome
  corpus (PATTERN_INDEX §Method).
- **RPC reality (2026-12-12):** PublicNode — the scanner's default — 403s all indexed
  methods ("Indexed requests require a personal token"), so capture runs against a second
  keyless RPC via `--holder-rpc` (default `api.mainnet-beta.solana.com`, where
  getTokenSupply/getTokenAccountsByOwner verify working). getTokenLargestAccounts is
  rate-limit-saturated on shared endpoints → opportunistic only, `null` when unavailable.
  Free/self-serve only per AGENTS.md §8 — no token-gated or paid RPCs.
- **Limitations (documented):** `dev_share` sees the creator wallet's direct token accounts
  only (bot/PDA buys invisible); `top10_share` is "top-10 of the largest ≤20 non-program
  accounts" — exact when ≥10 remain, a lower bound otherwise.
- **Validation:** suite **373 passed** (350 + 23 new offline tests: parsers, curve
  exclusion, fail-open contracts, snapshot writer, CLI default). Live smoke: first real
  snapshot at `age_s=3.9` (mint 8VKpjf42…pump "OFFLINE", supply 1e15, dev_share 0.0 —
  creator bought nothing), captured 3.9 s after launch.
- **Resilience fix:** the watchdog daemon now guards BOTH `launch_tracker.py` and
  `pumpfun_scanner.py` (the 2026-12-12 reboot killed the scanner and it stayed dead 41
  min; the tracker guard already existed — same gap, same fix).

**Remaining for full R4:** accumulate snapshots → join with `launch_outcomes.jsonl`
(graduations/rugs) → test concentration→outcome relationships against the strict bar →
only then decide whether any of it earns a scoring role.

## UPDATE (2026-12-12, evening): R4 STUDY — first pre-registered run (no survivors yet)

`holder_study.py` implements the remaining half. Design (pre-registered in the script
docstring): population = mints with an initial-phase snapshot (t≈0–5 s) joined to
`launch_outcomes.jsonl` by mint; exposure = `dev_share`; four cells (==0, (0,1%],
(1%,5%], >5%); outcome = graduated; one-sided exact binomial vs pooled base rate,
Bonferroni ×4; gates per PATTERN_INDEX §1 (n≥30; lift >2×/<0.5×; p_corr<0.05).

First run (17:49 local): 412 joined (154 pending), 5 graduates, base 1.21%.

- **C3 >5%:** 4/76 = 5.26%, lift 4.34×, p_corr **0.0557** → NEAR-MISS (gates 1+2 pass,
  gate 3 fails by 0.006)
- **C0/C1 ≤1%:** 0/279 graduates → near-miss negative (p_corr 1.0 / 0.379). Post-hoc
  combined 0/279 is NOT a claim — cells were pre-registered separately.
- Exploratory dose-response (descriptive only): >5% 5.26%, >10% 6.38% (3/47),
  >20% 7.69% (2/26)
- Median dev_share: graduated 17.7% vs not-graduated 0.18%. All 5 graduates raised
  57–79 SOL → inside the F21 ≥60-SOL band; flow confound NOT separable at small k.

Verdict: hypothesis-generating gradient, **no strict-bar claim**. Power: C3 needs ~1.5–2×
more joined mints (hours–1 day at ~250 joined-mints/h) to clear p_corr<0.05 if the
gradient is real. Re-run loop: `~/.hermes/scripts/memecoin_holder_study_daemon.sh`
(6 h tick) appends every run to `research/holder_study_log.md`; manual:
`./venv/bin/python holder_study.py --append-log`.

### Run 2–3 (17:54 / 17:57 local): C3 clears the bar — PROVISIONAL, flow-confounded

A 6th graduate (Rog, dev_share 9.5%, 82 SOL) landed between runs. Run 2: C3 >5% =
5/77 = 6.49%, lift 4.71×, **p_corr 0.0173 → strict-bar survivor** (all three gates).
Run 3 (442 joined): C3 5/78 = 6.41%, lift 4.72×, p_corr 0.0171 — survivor status
persists. Per protocol the log records it; the interpretation below is the caveat.

**Flow stratification (added to the study as exploratory descriptives) shows the
signal is very likely a flow proxy, not an independent effect:**

- spearman(dev_share, max_sol_raised) = **0.718** (n=435) — dev conviction tracks flow.
- Cell SOL medians: C0 0.0, C1 0.2, C2 1.9, C3 12.1 SOL.
- All 5 C3 graduates raised 57–82 SOL — inside the F21 ≥60-SOL band (79% grad).
- Stratified: `sol>=50`: dev>5% 5/8 (62.5%) vs dev≤5% 1/2 (50.0%) — indistinguishable
  at this n; `sol<50`: **0/432 graduates regardless of dev_share**. The entire
  graduation signal lives in the high-flow stratum; within it, dev_share adds no
  measurable separation yet.

**Status: PROVISIONAL survivor, mechanism = flow proxy (working hypothesis).**
No F-number assigned. Confirmation criteria before this earns anything:
(a) k_C3 ≥ 10 on a later run; (b) the high-flow stratum grows to n ≥ 30 with a
dev_share split that survives (e.g. dev>5% ≥ 2× dev≤5% within stratum); (c) the
negative side (0/279 at dev_share ≤ 1%) stays significant as n grows. Until then
this is dataset hygiene + hypothesis tracking, consistent with the −EV verdict:
even a confirmed concentration→graduation link would be identification/avoidance
input only, never a trade action (F70 precedent, AGENTS.md §8).

## UPDATE (2026-12-12, night): external corpus re-test — C3 REFINED, flow hypothesis supported

`hf_corpus_replicate.py` on the Slinky21 corpus (798,430 launches, Jun 5 – Jul 14
2026, pre-block0; citations [53]/[58]; log `research/external_corpus_log.md`,
artifact `data/hf_corpus_replicate.json`). Suspect-excluded per KNOWN_ISSUES §2.1;
base 0.832% (n=661,243). Dev cell × launch-time buy size (`initial_buy_sol`,
tercile cut q66 = 1.0 SOL):

| flow | dev cell | n | rate | lift |
|---|---|---|---|---|
| low+mid | ≤0.5% | 263,237 | 0.938% | 1.13× |
| low+mid | 0.5–5% | 187,117 | 0.437% | 0.53× |
| high | 0.5–5% | 22,486 | 0.583% | 0.70× |
| high | 5–10% | 102,126 | **0.364%** | **0.44×** |
| high | >10% | 86,276 | **1.983%** | **2.38×** |

- **Concentration alone is NOT the signal.** dev>5% with low flow = 0.436% (BELOW
  base); dev>10% WITH large initial buy (>1 SOL) = 1.98%, 2.4× — the only strong
  cell at 1000× our scale. The 5–10% + high-flow band is actively NEGATIVE.
- **Refinement for C3:** our forward C3 (>5%) mixes two opposite subpopulations.
  Expect the survivor's lift to concentrate in the >10% + high-SOL sub-cell; the
  5–10% portion should drag it down as the joined population grows. Future C3
  analyses split at >10% and report flow-stratified numbers.
- This supports the "C3 = flow proxy" working hypothesis on independent data, and
  aligns with F70 (early ≥10 SOL reserve = the real commitment signal). Caveat:
  corpus "flow" = initial_buy_sol (launch-time buy size), same family as our C3
  SOL medians — not market-wide flow.
- Confirmation criteria (a)(b)(c) unchanged; holder-study daemon (6h) keeps running.

Read-only w.r.t. market data. No orders.