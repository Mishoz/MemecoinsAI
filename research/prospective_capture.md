# Prospective launch-era capture (T39) — pump_sniffer live + a Dec 9 coverage observation (F65)

**Sources:** internal capture only (`data/pump_alerts.log`, `data/launch_outcomes.jsonl`,
`data/launch_trajectories.jsonl`, `data/pumpfun_seen.json`). No external sources; nothing added to
the citations ledger (internal-only note). Probe `Datasets/t39_prospective_capture.py` (read-only,
local data only, no RPC); output `Datasets/t39_out.txt`.

**Window:** live capture, 2026-12-06 → 2026-12-10 UTC. The alert feed spans 2026-12-09 → 12-10.

## Question

F61 (`capture_infrastructure.md`) concluded the on-chain launch era is NOT minable retrospectively
for the graduate class (0/48 grads' launch eras reachable vs 219/250 non-grads) and named
**prospective capture** as the only viable path. T39 asks: is a prospective launch-era capture path
already available in the repo, is it running, and what does it see that the retrospective stack
(pumpfun_scanner → launch_tracker → launch_outcomes) does not?

## What is live (the PoC)

`pump_sniffer.py` already implements prospective launch-era capture: it subscribes to PumpPortal
`subscribeNewToken` (create-events), decodes each create event, and `accountSubscribe`s the mint's
bonding-curve account over WebSocket, watching SOL reserves update push-style. It flags rapid
real-SOL inflows (pumps) and bonding-curve completions (graduations) in near-real-time. Read-only,
log-only by default (no Telegram unless `--alert`).

Config (dry-run): max_subs=120, pump threshold 2.0 SOL / 20 s window, cooldown 60 s, graduation
floor 10 SOL, WS `wss://solana-rpc.publicnode.com`.

**Launched log-only 2026-12-10 (~10:15 local / 08:15 UTC), python child pid 1080098** — the
prospective event feed is now LIVE, complementing:

- `pumpfun_scanner.py` (create-events firehose → seen set / hot log),
- `launch_tracker.py` (bonding-curve STATE at ~23 s cadence → trajectories/outcomes),
- `social_capture.py` (metadata).

Key limitation: `pump_sniffer` keeps each curve's reserve trajectory in an in-memory deque
(maxlen 2048) and detects graduation/pump on the push, but persists only a one-line alert to
`pump_alerts.log` — the fine-grained sub-23 s launch-era trajectory is observed and then discarded.
Persisting it is the natural next step IF the event feed proves informative; it is not done here.

## F65 — A Dec 9 coverage observation: the prospective feed saw launch-era mints the retrospective stack lacks

A join of `pump_alerts.log` (220 unique alerted mints, Dec 9–10) against the retrospective stack:

- Only **26/220 (12%)** alerted mints are in `launch_outcomes`; **194 are not**.
- Of the 194, **139 are absent from `launch_trajectories.jsonl` too** (tracker never saw them); 55
  have trajectory rows but no outcome row.
- `pumpfun_scanner`'s seen set (`pumpfun_seen.json`) contains **115** of the unjoined mints — the
  scanner firehose saw them, but no outcome was written.
- Outcomes' `created_at` day distribution is anomalously thin on Dec 9: **604** outcomes vs
  **1,581 / 1,848** on Dec 7 / Dec 8.

Reading: pump_sniffer's `subscribeNewToken` feed observed a set of Dec 9 launch-era mints that the
pumpfun_scanner → launch_tracker → outcomes chain missed or failed to finalize. This is consistent
with F61's point that the retrospective stack is not a complete view of the launch era.

### Caveats (why this is an observation, not a quantified gap)

- The alerted set is a **selected subset** (only mints that pumped past 2 SOL / 20 s, or graduated)
  — not a random sample of launches, so the 88% miss rate is NOT a general coverage estimate.
- Concentrated in **Dec 9** (424 of 443 unjoined alert lines); Dec 10 alerts are few (daemon
  restarted 10:15) and mostly join, so current-run coverage cannot be confirmed either way yet.
- Dec 9 thinness may be a **historical run artifact** (the pre-Dec-10 tracker run), not a standing
  property of the current stack.
- No controlled completeness audit has been run. **Follow-up:** a side-by-side completeness audit
  (prospective feed vs outcomes over one fixed window, random mint sample) before quoting any gap
  percentage.

## Outcome rates of alerted mints (selection bias, not an edge)

| cohort | n | grad | strong | dead |
|---|---|---|---|---|
| baseline (all outcomes) | 5,314 | 0.92% | 7.75% | 77.61% |
| alerted unique mints | 26 | 7.69% | 23.08% | 53.85% |

Alerted mints show higher grad/strong rates, but this is **selection bias** — pump_sniffer only
alerts on mints already pumping. It is not an ex-ante signal. Consistent with T30/T30b (offensive
routes closed) and the identification≠profit rule.

## What this changes (T39)

- Prospective launch-era capture is **live** (pump_sniffer, log-only) — the path F61 named is now
  running, not just proposed.
- F65 records a concrete Dec 9 coverage observation: the prospective feed saw launch-era mints the
  retrospective stack lacks. It is a caveat on the completeness of `launch_outcomes.jsonl`, not an
  edge.
- No tradeable edge from pump detection itself (selection bias).
- The launch-era data question is now closed prospectively by T40: the fine-grained trajectory is
  no longer captured-then-discarded — it is persisted to `data/pump_trajectories.jsonl` (addendum
  below).

## T40 addendum — trajectory persistence (2026-12-10)

The follow-up named above was implemented the same day (commit following `3e270be`):

- `pump_sniffer.py` gains a `TrajLogger`: one append-only JSONL row per bonding-curve reserve push
  (`ts`, `iso`, `mint`, `symbol`, `creator`, `bonding_curve`, `real_sol`, `v_sol`, `complete`,
  `n_samples`), written to `data/pump_trajectories.jsonl` (gitignored, alongside the alert log).
- LRU-evicted curves get a final `"ev": "evict"` row with `n_samples`, so a truncated trajectory is
  distinguishable from a complete one; the hook is fail-open — logging can never break detection.
- Buffered writes (flush at 200 rows or 5 s, plus a periodic flusher task) keep I/O off the WS hot
  loop; `--no-traj-log` disables persistence. Read-only posture unchanged (`mode: read-only
  research`, alerts still log-only by default).
- Verified live: daemon restarted 2026-12-10 10:39 local; ~3 min in, 36 rows / 3 unique mints with
  sub-second resolution and incrementing `n_samples` per mint; 346 tests pass (4 new for the
  logger); alert flow unaffected.
- This is the launch-era substrate F61 showed unreachable retrospectively for graduates. No
  analytical claim yet — the file must accumulate before any feature work, and identification ≠
  profit still applies to anything mined from it.

## T41 addendum — Dec 9 coverage gap root-caused (2026-12-10)

The F65 coverage observation is resolved: it was a **tracker outage plus an unstable
partial-coverage run**, not a pipeline handoff failure. Probe: `Datasets/t41_coverage_gap.py`
(`t41_out.txt`, run 2026-12-10 10:53 EET).

- **Hard dead window Dec 9 06:00-15:23 UTC** (~9.4 h): zero launch_tracker trajectory rows in
  06-14 UTC and ~zero outcomes; hourly rows drop 6,528 → 3,831 → 0. No daemon was running
  (old pre-T31 run's log ends Dec 7 14:04 local; the next logged run starts Dec 9 17:23).
- **The Dec 9 15:23-20:00 UTC run (`data/tracker.log`) was unstable**: 27 `streaming`
  (re)connect lines in 4.5 h. Of the 424 unjoined Dec 9 alert lines, **347 mints are absent
  from `launch_trajectories.jsonl` entirely** (firehose coverage gap during the unstable run)
  and **77 have trajectory rows but no outcome row** (resolution lag).
- **Scanner→tracker handoff ruled out**: `launch_tracker.py` never reads `pumpfun_seen.json`;
  it subscribes to the PumpPortal `subscribeNewToken` firehose itself. The seen-set is the
  scanner's own dedupe store.
- **Seen-cap ruled out as a cause**: `SEEN_CAP = 5000` exists and the file is at exactly 5,000
  entries, all mint-shaped — but it feeds nothing downstream. The 120 unjoined alert mints found
  in the seen-set only confirm the scanner saw them.
- **Dec 10 unjoined alerts are benign**: all 37 are 1-30 min old at probe time and 37/37 are
  already in trajectories — ordinary outcome-resolution lag, not a gap.
- Consequence: F65's "prospective feed saw launch-era mints the retrospective stack lacks" stands,
  now with a named cause. The sniffer's independent RPC-level subscription is why its alerts
  exist where the firehose-based stack went dark — a coverage argument for keeping both daemons
  running. The Dec 9 outcome thinness (604 vs 1,581/1,848) is ~11 active hours at partial rate,
  fully accounted for.

## T44 addendum — first characterization of the T40 trajectory store (F68, 2026-12-10)

Probe: `Datasets/t44_traj_store.py` (+ `t44_out.txt`), run 2026-12-10 09:02 UTC —
20.5 minutes of store life (08:41:47 → 09:02:19 UTC), 5,470 rows, 1.73 MB
(317 B/row), 43 unique mints, 0 evict rows, 0 unparseable lines. PRELIMINARY:
n=43 < 50 and a 20-minute window — everything below is characterization and
planning, directional only, no signal claims.

- **Dynamics are measurable.** Rows/mint: med 36, p10 2, p90 373, max 866
  (heavy tail — hot mints get pushed far more). Observed lifespan med 156s,
  max 1,035s; push rate med 0.60 pushes/s, p90 4.61. First-row real_sol med
  0.55 SOL (11/43 start <0.01 SOL — the sniffer subscribes mid-curve for some
  mints), peak real_sol med 1.54, max 50.4. One mint hit complete=true
  mid-store. 32/43 mints have first-seconds dynamics measurable (≥2 rows
  spanning ≥30s or ≥5 rows) — the ex-ante question F61 ruled infeasible
  retrospectively (first-60s reserve dynamics vs eventual outcome) is now
  prospectively MEASURABLE per mint; the binding constraint is n, not the
  data shape.
- **Growth:** ~16,000 rows/h, 5.07 MB/h → 121.6 MB/day (~3.6 GB/month) at
  the current quiet-window rate; busy periods with all 120 subs active could
  run higher. Disk check: 2.5T free, data/ = 108 MB total — rotation/cap
  DEFERRED as unnecessary; revisit if data/ passes ~5 GB or if the rate
  proves bursty over 24h. (For scale, the tracker's own
  launch_trajectories.jsonl runs ~22 MB/day over 4 days.)
- **Join divergence — the real follow-up:** 0/43 stored mints have a
  launch_outcomes row. Two candidate causes, not yet separated: (i) these
  mints are <30 min old (resolution window not elapsed) and (ii) population
  divergence — the sniffer's watchlist (portal-discovered bonding curves,
  pump-threshold driven) is not the tracker's firehose population (all new
  tokens). Recheck the join rate as n grows; if it stays near 0, the store
  needs its own outcome labeling (sniffer-side resolution pass or a mint-list
  handoff to the tracker) before it can answer any outcome-relative question.
  **T45 RESOLVED: elapsed-time artifact, no divergence — see addendum below.**
- No code changed; store schema verified end-to-end (ts/iso/mint/symbol/
  creator/bonding_curve/real_sol/v_sol/complete/n_samples).

## T45 addendum — T44 follow-up resolved: no population divergence (2026-12-10)

Probes: `Datasets/t45_join_recheck.py` (+ `t45_out.txt`, `t45_out2.txt`),
runs 2026-12-10 09:08:44 and 09:17:38 UTC, plus an inline first-contact
delta check between them (~09:09 UTC).

- **T44's 0/43 join was an elapsed-time artifact, not divergence.** First
  pass (09:08 UTC): 0/63 sniffer mints had outcome rows, but all 63 were
  <27 min old (med 13) — the store was 27 minutes old and the resolution
  window is 30 min, so nothing was resolvable yet. After a ~9-minute wait
  (09:17 UTC): 13/94 joined, and **3/3 of mints past the 30-minute line had
  outcome rows** (the other 10 joiners were 30–35 min old, resolved by
  window expiry or early graduation). The tracker's own young-mint pipeline
  agrees: 101/186 (54.3%) of mints first-seen <60 min already carried
  outcomes at probe time.
- **Population overlap is complete and near-simultaneous.** 94/94 sniffer
  mints appear in the tracker's `launch_trajectories` population (63/63 and
  65/65 on the earlier passes). First-contact delta (sniffer − tracker):
  med −6s, range −17s..+119s — the tracker typically sees each mint seconds
  before the sniffer; same firehose, same population. Top-50 symbol overlap
  50/50. T44's candidate cause (ii) is REFUTED; cause (i) (youth) is the
  whole story.
- **No labeling path needed.** The tracker already resolves the sniffer's
  mints; `pump_trajectories.jsonl` joins to `launch_outcomes.jsonl` by mint.
  The store can answer outcome-relative questions — including the F61-
  blocked ex-ante question (first-60s reserve dynamics vs eventual outcome)
  — once n is large enough. Constraint remains accumulation time, not
  plumbing.
- **Schema note:** `launch_trajectories.jsonl` carries no creator field
  (0 tracker creators found); the sniffer store carries creator +
  bonding_curve + per-push real_sol/v_sol. The two stores are complementary;
  creator-level prospective analysis must use the sniffer store.
- **Watchlist criteria (from the T39/T40 code audit, sanity-checked here):**
  the sniffer subscribes to discovered bonding curves up to max_subs=120
  with LRU eviction. Observed concurrency is far below the cap (med store
  lifespan 156s at ~157 mints/h → ~7 concurrent), and the store's mint rate
  (~157/h) approaches the tracker's first-seen rate (~186/h) — so the store
  population is near the full new-token population with minimal selection
  bias. Evict rows stay tagged (`ev: "evict"`) for any future cap pressure.
- No code changed.

## T46 addendum — ex-ante harness pre-registered + dry-run validated (2026-12-10)

Harness: `Datasets/t46_exante.py` (+ `t46_out.txt`), dry run 2026-12-10
09:20 UTC at 38 minutes of store life (101 mints; 19 resolved+analyzed).
Pre-registered while n is small so the final run (trigger: n_res ≥ 500,
~Dec 11-12, shared with T31-4/T33-4) has zero post-hoc freedom.

- **Cohort family fixed (14 cells × 3 outcomes = 42 tests):** A1
  net_inflow_60 high/low (median split), A2 pushes_60 high/low, A3
  peak_gain_60 high/low, A4 complete_60 yes/no, A5 first_sol_bucket
  (<0.01 / [0.01,1) / [1,10) / ≥10 SOL), A6 first_real_sol high/low.
  Labels T39-proven (grad=bool(graduated); strong*/dead* patterns).
  Splits: high = >median, low = ≤median (median of analyzed mints at
  runtime); degenerate all-equal cohorts are reported, never flagged.
- **Flag rule:** n≥30 AND expected≥1 AND ((lift>2× AND P(X≥k)<α′) OR
  (lift<0.5× AND P(X≤k)<α′)), α′=0.05/42=0.00119 Bonferroni, exact
  binomial. Expected-count discipline (T36 lesson): a cell expecting <1
  event is UNDERPOWERED and can never flag.
- **Dry-run validation (NO VERDICTS, n=19 < 500):** coverage accounting
  correct — 82 too-young (<30 min), 0 unresolved ≥30 min (no coverage
  alarm), 0 no-rows, 0 no-real_sol; expected-count discipline active on
  every EXP<1 cell; flag rule correctly suppressed all cells. Closest
  directional notes (underpowered, fail the 2× effect rule at lift
  1.46×): A2_pushes_60_low dead 11/11=100% (raw P(≥k)=0.0154) and
  A6_first_real_sol_low dead 10/10 (raw P=0.0225) — low early activity
  → dead, consistent in direction with the early-window literature
  (F21/F24) but nowhere near flag threshold.
- **Data-quality observation:** partial mints (lifespan <60s; 9/19 in
  the dry run) skew dead — excluding them moves dead 68.4% → 50.0%.
  Short-lived mints are disproportionately dead, so the final run reports
  baseline and cells both with and without partials.
- **A3 note:** the dry-run median split for peak_gain_60 landed at
  0.0000 (over half of mints had zero peak gain within 60s). The split
  rule stays fixed; no amendment without documented pre-run rationale.
- No code changed; harness read-only w.r.t. market data.

## T50 addendum — T47-readiness audit: GREEN LIGHT with two documented caveats (2026-12-10)

Probes: `Datasets/t50_label_audit.py` (+ `t50_out.txt`),
`Datasets/t50_unresolved_check.py` (+ `t50_out2.txt`), harness re-run
`Datasets/t50_t46_out.txt` — run 2026-12-10 09:47-09:50 UTC at 66 min of
store life (158-160 mints, n_res=95 analyzed). Pre-run integrity check for
the T47 powered final; read-only; no harness/family/rule changes.

- **Harness mechanical re-run clean:** exit 0, dry-run mode correctly held
  (n_res=95 < 500 → NO VERDICTS), flag rule suppressed every cell,
  expected-count guard active on all EXP<1 cells. Coverage 95 analyzed +
  62 too-young + 0 no-rows; one transient ≥30-min alarm (below). Baseline
  (n=95): grad 1.05% / strong 31.58% / dead 52.63% — the strong rate runs
  far above the tracker population (~8-10%), expected for a pump-threshold
  watchlist (F65 selection bias); the family tests within-population
  contrasts, so this does not affect verdicts.
- **Coverage alarm benign — transient resolution lag:** the single
  UNRESOLVED≥30min mint at 09:47:55 UTC had an outcome row ~2 min later;
  the 09:50 recheck shows all 62 unresolved store mints <29.2 min old and
  **160/160 store mints present in the tracker population** (T45's join
  asymptote holds at scale). Same structural class as T43 (resolves after
  window expiry). Expect such alarms to be transient at T47 run time; no
  fix needed.
- **Label partition exhaustive, but "other" is not small:** 5,584 outcome
  rows = 5,584 unique mints, **0 label conflicts**. T39 semantics
  (grad=bool(graduated); strong*/dead* prefix; else other): dead 76.7% /
  grad 0.9% / strong 7.3% / **other 15.1%** all-time; fresh window
  (≥ 2026-12-10 04:33 UTC, n=869): dead 64.3% / grad 1.3% / strong 14.5% /
  **other 19.9%**. "Other" mints (dump-only / no-pattern middling outcomes;
  sample: same-creator "fomo" relaunch batches peaking ~8 SOL) count in
  cell denominators but attribute to no pre-registered outcome.
  **Verdict-wording caveat for T47:** grad/strong/dead cells measure
  outcome incidence over ~80-85% of resolved mints. That is a property of
  the frozen pre-registration, not a bug — no post-hoc rule change.
- **anomalous_complete:** 70 mints all-time / 13 fresh. T34's exclusion
  applies to lifecycle/initial-state analysis of frozen tracker state;
  T46/T47 features come from the sniffer's LIVE store pushes (measured
  before completion) and the outcomes grad-bool is correct for this class —
  so no exclusion is applied or needed. A4_complete_60_yes is underpowered
  at n=2; the expected-count guard suppresses it until powered.
- **ETA correction:** n_res=95 at 09:48 UTC, store rate 158 mints/66 min
  ≈ 143/h → n_res≥500 expected **~12:30-12:45 UTC today (Dec 10)**, not
  Dec 11-12 as the harness footer string says. T31-4/T33-4 unchanged
  (~Dec 12; their triggers need established-first wallet-age forensics).
- Verdict: **T47 GREEN-LIGHT at trigger**, with the two caveats above
  carried into the verdict wording. No code changed anywhere.

## T47 addendum — ex-ante family FINAL verdict (2026-12-10 12:34 UTC):
## POSITIVE, identification-only (F70)

- **Trigger:** watcher `Datasets/t47_watch.sh` fired at poll 47,
  **12:34:48 UTC**, n_res=503 ≥ 500; full output in
  `Datasets/t47_watch_final.txt`. Store 586 mints / 6,038 outcome mints /
  span 233 min (08:41:47→12:34:47 UTC). Coverage: 503 analyzed / 83
  too-young <30min / **0 UNRESOLVED≥30min** / 0 no-rows / 0 no-real_sol;
  partials (lifespan<60s) 143, single-row 30.
- **Baseline (n=503):** grad 1.19% / strong 24.45% / dead 53.48%. The
  strong baseline ≫ tracker population (~8-10%) is the F65 watchlist
  selection bias — irrelevant to within-population contrasts (caveat 2).
- **FAMILY VERDICT: POSITIVE — 8 flagged cells (7 distinct; A5_>=10
  double-flagged).** Flags concentrate on early-60s capital/uptake:
  low first_real_sol / low first-sol buckets / low peak-gain suppress
  strong (0.4-10.7%) and/or elevate dead (69-92%); first-sol ≥10 SOL →
  strong 90.4%, grad 4.3%, dead 2.1%. **Grad flagged nowhere** (A5_>=10
  grad lift 3.57× but P=0.0265 misses α'=0.00119). A1 net-inflow and A2
  pushes produced NO flags. The pre-registered effect-size gate (>2×/<0.5×)
  demonstrably worked — it blocked statistically-significant-but-small
  cells (A3_high strong 1.56×, A6_high strong 1.97×, both p<α'). Zero
  post-hoc freedom was exercised.
- **Caveat 1 (T50, carried):** grad/strong/dead cells measure outcome
  incidence over ~80-85% of resolved mints; "other" (15.1% all-time /
  19.9% fresh) stays in cell denominators.
- **Sensitivity (pre-registered follow-up 1):** `t47_sensitivity.py`
  imports the frozen harness verbatim and removes the top creator
  (`F4cc7uTMRijziUYLEKVcPqFFvc5izNtF96w44WgZ2cZc`, 28 mints) before
  baseline+cells (reduced n=498; baseline grad 1.20% / strong 25.30% /
  dead 52.21%). **All 8 flags survive on the same 7 cells** — the family
  is not a creator-concentration artifact.
- **Profitability (pre-registered follow-up 2):** `t47_profit_check.py`
  (entry = first tracker snapshot ≥ store t0+60s; gross mcap returns;
  287 usable, 129 skipped mcap≤0-at-entry, 2 complete-at-entry, 2
  no-snapshot). **Every cell deeply median-negative:** ALL +5min −37.9% /
  +10min −61.3%; A5_>=10 −79.6% / −92.2%; A6_high −53.2% / −80.7%;
  netPos 10-20% everywhere; positive means only from rare explosive
  winners (lottery right tail). Buying after observing early capital =
  buying the top. **Seventh independent confirmation that no offensive
  buy-side edge exists** (after F24, F38/F51-F53, T30b survivorship
  artifacts, F43).
- **F70:** first-60s reserve dynamics discriminate launch outcomes within
  the sniffer watchlist population — identification POSITIVE on 7 cells,
  monetization decisively NEGATIVE. Post-FLAG pipeline complete:
  sensitivity ✓ + profitability ✓ → family closed identification-only.
- Single-window caveat stands: one 233-min capture window; a replication
  run of the frozen harness on a later powered window remains available
  (spawned as T52) but no offensive claim is pending on it.
- **T51:** sniffer restarted 12:36 UTC on `96533e1` (empty-hist guard),
  pid 1261697; store resumed writing immediately.

## T53 addendum — stacking test: F18 (creator history) × F70 (first-60s) (2026-12-10)

**Question:** do the two surviving ex-ante identification signals STACK — does
crossing creator-history (F18/F50) with first-60s reserve dynamics (F70/T47)
produce outcome cells stronger than either alone? Pre-registered 2026-12-10
(`Datasets/t53_stacking.py`) before any run. Identification-only; monetization
closed per F70.

**Method:** 640 sniffer-store mints joined to resolved outcomes (T45 join). 2D
cells: creator-history (FIRST = no strictly-earlier in-window launch vs SERIAL
= ≥1 prior) × T47's A5 first_sol buckets (<0.01, [0.01,1), [1,10), ≥10) = 8
cells × 3 outcomes = 24 tests, α' = 0.05/24 = 0.00208. Flag rule identical to
T46/T47 (n≥30, expected≥1, lift >2×/<0.5×, exact two-sided binomial p < α').
Two corrections made before the verdict, both documented in code: (1) the first
p-value routine was mathematically broken (upper+lower tails ≥ 1 for every k,
so it returned 1.0 for every cell and could never flag) — fixed to the standard
two-sided 2×-smaller-tail; (2) the first creator-history bucket counted a
creator's TOTAL in-window mints (look-ahead bias) — fixed to a leak-free
prior-only count. Flag rule and α' unchanged throughout.

**Mechanical result:** the pre-registered rule flags 9 cells — but every one is
carried by the first_sol marginal, replicating T47's A5 signal (e.g. ≥10 strong
FIRST 78.0% / SERIAL 88.3%; [0.01,1) strong FIRST 0% / SERIAL 0.5%). Within
every first_sol bucket FIRST vs SERIAL is indistinguishable: post-hoc
two-proportion interaction checks (8 comparisons, Bonferroni α'=0.00625) find
no robust creator-history effect — the best cell is <0.01 dead (FIRST 70% vs
SERIAL 96.1%, p=0.0060) but that is an underpowered n=10 cell; ≥10 dead
(p=0.0117) fails correction. The marginal FIRST-vs-SERIAL gap is itself
confounded: FIRST creators concentrate in high first_sol buckets ([1,10)+≥10:
68% vs 35%) and high first_sol → low dead.

**F71:** stacking NOT supported. F18 and F70 do not combine — F70 (first-60s
reserve dynamics) subsumes F18 (creator history) in this population; creator
history adds no reliable incremental identification signal within first_sol
buckets. The 9 mechanically-flagged stacked cells are first_sol replications,
not interaction gains. Negative result recorded as a deliverable. Grad cells
underpowered (baseline 1.7%, n=11) — verdict speaks to dead/strong only
(pre-registered caveat).

## T52 addendum — out-of-sample replication of the F70 family (2026-12-10)

**Question:** do the 7 distinct T47-flagged cells (F70) re-flag on a fully
independent post-trigger cohort? Pre-registered 2026-12-10 12:44 UTC before any
post-trigger data existed (`Datasets/t52_replicate.py`); frozen `t46_exante.py`
harness imported verbatim (cohort defs, splits, flag rule, α′=0.00119 unchanged).
Trigger: TRIGGER_TS = 2026-12-10T12:34:47.715666Z (the instant T47 fired),
MIN_RESOLVED=500. Watcher fired 16:17:24 UTC at n_res=503.

**Cohort:** post-trigger mints only (first_ts ≥ TRIGGER_TS); 694 store mints, 503
analyzed (resolved+features). Baseline (n=503): grad 1.79% / strong 23.66% / dead
46.72% — a DIFFERENT cohort from T47 (grad 1.19% / strong 24.45% / dead 53.48%),
so this is a genuine out-of-sample test, not a re-run of the same window.

**Verdict — identification replicates cleanly: 7/7, zero lost.** Every distinct
T47-flagged cell re-flagged (8 flags across 7 cells; A5_≥10 flags both strong and
dead, mirroring T47):

| cell (T47 flag) | T52 post-trigger | lift |
|---|---|---|
| A5_first_sol_≥10 [strong] | strong 94/119 = 79.0% | 3.34× |
| A5_first_sol_≥10 [dead] | dead 14/119 = 11.8% | 0.25× |
| A6_first_real_sol_low [strong] | strong 1/252 = 0.4% | 0.02× |
| A6_first_real_sol_high [dead] | dead 32/251 = 12.7% | 0.27× |
| A3_peak_gain_60_low [strong] | strong 21/252 = 8.3% | 0.35× |
| A5_first_sol_<0.01 [strong] | strong 0/51 = 0.0% | 0.00× |
| A5_first_sol_[0.01,1) [strong] | strong 1/173 = 0.6% | 0.02× |
| A5_first_sol_[1,10) [dead] | dead 29/160 = 18.1% | 0.39× |

(T47's in-window values for these cells are in the T47/F70 section above; the
post-trigger lifts track them closely — e.g. A5_≥10 strong 3.70×→3.34×, A6_low
strong 0.03×→0.02×, A3_low strong 0.44×→0.35×.)

**New flag (secondary):** A2_pushes_60_low — strong 28/254 = 11.0% (0.47×,
P(≤k)=0.0000). Within the frozen A2 axis (pushes); flagged out-of-sample but not
in T47. The complementary A2_high (strong 36.5%, 1.54×, p<α′) stays blocked by the
effect-size gate (1.54× < 2×), consistent with T47's treatment of A2.

**Interpretation:** the F70 family's identification is robust across two
independent time windows — not a single-window artifact. This upgrades F70 from
"identified in one window" to "identified AND out-of-sample-replicated." It says
nothing about profit: monetization remains decisively closed per F70 (T47 forward
returns median −37.87% / −61.33%). Replication is about identification robustness
only.

**Caveats:** post-trigger cohort is smaller (503 analyzed vs T47's 586 store
mints), and the 14:35–15:19 UTC capture outage removed ~133 mints before the
trigger — unbiased for the verdict (cells still clear n≥30 and expected≥1) but the
effective cohort is smaller. A2_pushes_60_low is one new flag within an existing
axis; treated as a secondary observation, not a new pattern (no new F-number).

Read-only. No orders.