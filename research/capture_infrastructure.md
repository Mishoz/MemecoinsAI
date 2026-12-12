# Capture-Infrastructure Audit + Fixes (T31) + Complete-Flag Anomaly Resolution (T34) + Launch-Microstructure Route Feasibility (T35)

Provenance: internal only — `launch_tracker.py` source audit (592-line pre-fix
version, git history ae11f77..ea1065f), on-chain probes via free public RPC
(`api.mainnet-beta.solana.com`: getSignaturesForAddress, getMultipleAccounts,
getTransaction, bonding-curve account decode), the `data/hot_launches.log`
scanner cross-check, and the 2026-12-06..10 capture window
(`data/launch_trajectories.jsonl` 383,994 rows / 5,148 mints at audit time;
`data/launch_outcomes.jsonl` 4,697 mints). Fixes committed db4076b
(2026-12-10), smoke-verified live; T34 probes run 2026-12-10. T35 (2026-12-10)
mined 298 mints (48 graduates + 250 random non-graduates, F60 class excluded)
via backward signature paging on mainnet-beta. No external sources; internal
numbers, no ledger citations.

## Question

F53 (`sub1h_exit_edge.md`) flagged `launch_trajectories.jsonl` as usable for
within-mint ratios but not for levels or launch-moment analysis: 38.5% unusable
mints, tracker-relative age, graduates first contacted at progress med 0.907,
level inconsistencies. T31 asked: is the capture infrastructure itself sound,
what exactly is broken, and can free RPC fix any of it? T34 asked the standing
follow-up: are the 48 mints frozen at progress=1.00 (complete=true, zero
reserves, flagged anomalous_complete) late-contacted graduates, DOA decode
artifacts, or wrong/stale bondingCurveKey reads — and what filter rule does
that imply for the fresh-window re-runs? T35 asked the follow-up F60 left
open: F60 concluded the on-chain signature route is "the only place" the
pre-graduation shape of winners exists — is that route actually minable? Can
the first ~60s of on-chain microstructure (signature counts, slot
concentration, failures) be retrieved for graduates and non-graduates alike,
and does it separate them?

## Findings

### F54 — Audit verdict: tracker reads are accurate; the frozen mints are genuine dead-on-arrival on-chain state; progress 0.2069 is the pump.fun CREATION state, not an anomaly

- **Reads verified against chain.** Four frozen/anomalous mints re-decoded
  on-chain (2026-12-10, free RPC): Bc4a2my… (tracker prog 0.2069 → on-chain
  0.2069), Cspaibq… (0.2069 → 0.2069), BDRMyo… (0.3151 → 0.3151), EvwCNT…
  (0.1997 → 0.1997). Exact matches — the earlier "stale/wrong reads"
  suspicion (raised when a 959-sig creation burst coexisted with frozen
  tracker values) is REFUTED. The frozen state is genuine static on-chain
  state: DOA tokens whose curves never moved.
- **0.2069 is the creation floor.** On-chain decodes of the frozen class show
  r_tok = exactly 793,100,000,000,000 (79.31% of the 1e15-raw supply),
  r_sol ≈ 0 (33/6/1 lamports), v_sol − r_sol = exactly 30e9 lamports
  (FBg85, Cspaibq, KEYHAM). That is the pump.fun creation seed, so
  progress = (supply − r_tok)/supply reads 0.2069 AT BIRTH. Consequences:
  - Normal-mint first-contact progress (med 0.2115, p25 0.2069, p10 0.2050)
    means the tracker contacts normal tokens essentially AT creation — the
    "~0.21 first-contact offset" was a misreading of the creation baseline,
    not feed latency. 1,825/5,173 mints (35.3%) first-contact exactly at the
    floor (the DOA class + pre-first-buy fresh tokens).
  - The 195,507 zero-mcap rows (50.9%) split: 60.7% AT the creation floor
    (r_sol ≈ 0 → the zero-safe mcap proxy reads 0 by design), 15.8% below it
    (anomalous class), 21.3% above-but-not-complete (tiny-r_sol rows that
    round to 0.0), 2.2% complete-flag rows. F53's bullet-1 interpretation
    ("mcap source returns zero while progress keeps updating") is CORRECTED:
    progress and mcap come from the SAME account decode; the zeros are
    creation-state/DOA rows, not a second source failing.
  - T30's usability filter (mcap_sol > 0) therefore excluded exactly the
    r_sol = 0 rows — healthy early-state snapshots, not corrupt data. The T30
    NEGATIVE verdict is unaffected (within-mint ratios), but fresh-window
    re-runs should treat r_sol ≈ 0 rows as usable early state.
- **The real anomalies are the below-floor class.** 350-512 mints (threshold-
  dependent: prog < 0.20 / < 0.2049) first-contact BELOW the creation floor —
  impossible via normal trading (net buys move r_tok down, never below seed;
  r_tok > seed means more real tokens in the curve than at birth). EvwCNT's
  on-chain state confirms it: v_sol ≈ 3.9 SOL (below the 30 SOL seed),
  v_tok above the creation virtual, r_sol = 1 lamport — a state inconsistent
  with standard curve seeding; mechanism unconfirmed. The v_sol − r_sol = 30
  SOL invariant holds for clean DOA curves but breaks for anomalous ones
  (4YYrxf 41.4e9, BDRMyo 54.0e9, EvwCNT 3.9e9) → NOT usable as a guard.
  v_tok − r_tok = 279.9e12 holds across all 6 decoded accounts (including
  mid-flight KEYHAM) but the program source was not consulted → suggestive
  only, not a guard.
- **Graduates remain late-contacted, and that IS feed latency.** First-contact
  progress med 0.907 (39/40 ≥ 0.5; ttg min 23.3 s ≈ one poll cycle) — for fast
  fillers the free WS feed reports the token after the curve is nearly full.
  Unfixable from subscribeNewToken; the pre-graduation shape of winners is not
  recoverable on free data (on-chain signature polling = degraded coverage,
  not implemented).
- **Creation-burst composition uncharacterizable.** Frozen mint Bc4a2my… has
  966 signatures spanning 2,638 s (959 in the first 5 min), but all sampled
  txs return tx = None (pruned) from public RPC. Documented as a limitation;
  no guards built on it.
- **Level "inconsistency" (F53 bullet 3) is RESOLVED — not a bug, two causes**:
  (a) mcap_sol is the bonding-curve proxy (r_sol × supply / r_tok, ~6%
  calibrated against the PumpPortal feed) while initial_mcap_sol is the
  PumpPortal marketCapSol at creation — two intentional sources at different
  moments; (b) the cited example (pMiA45VPVLzG: first usable mcap 2,552.94
  SOL at age_sec 0.0 vs initial 27.96) is a hot mint contacted late/at peak —
  its first usable row equals its outcomes.peak_mcap_sol exactly (2,552.940 vs
  2,552.9402), i.e. the free feed reported it only after the curve had
  reached that level, so the trajectory's "first" row is not the creation
  state. Proxy accuracy is confirmed by the exact max-vs-peak matches
  (3,957.336 vs 3,957.3362; 2,552.940 vs 2,552.9402). The `complete` flag
  (4,359 rows, all prog ≥ 0.999, sol_raised med 0.000) remains the
  anomalous_complete class, not a migration label.
- **Polling cadence confirmed**: ~23.3 s (consecutive ts deltas med 23.30 s,
  99.5% within 20-25 s, zero below 1 s, n = 378,846) = --poll-sec 20 +
  processing overhead. First snapshot is immediate at WS receipt (first ts −
  created_at med 0.00, 97.8% < 0.2 s).

### F55 — T31 fixes implemented and smoke-verified (commit db4076b, 2026-12-10)

- **True on-chain creation time**: `getSignaturesForAddress(mint, limit
  1000)` → oldest non-null blockTime, rate-limited (5 lookups/poll, ≤ 3
  attempts/track, publicnode primary + mainnet-beta fallback), saturation-
  aware (a full 1,000-sig page sets `onchain_exact = False`). New outcome
  fields: `created_onchain_ts`, `contact_delay_sec` (WS receipt − on-chain
  creation), `static_progress`.
- **contact_delay_sec caveat**: blockTime is per-slot and local/RPC clocks
  skew, so small negatives occur (smoke: Hanko +0.4 s, MOOTOO −4.4 s,
  BaroniaFun +0.9 s). Treat as ±seconds noise — enough to separate
  contact-at-creation from contact-mid-flight, not for sub-second claims.
- **static_curve guard**: progress unchanged ≥ 240 s (STATIC_QUIET_SEC) with
  max_sol_raised < 1.0 SOL and !complete → flag. Captures the DOA class
  (1,831/5,148 mints never showed nonzero mcap in the audit window) directly
  in the data instead of requiring post-hoc spread analysis.
- **below_baseline guard**: first-contact progress < 0.2049 (creation floor
  0.2069 − 1%) → flag. Captures the anomalous class (350-512 mints).
- **Graceful shutdown**: SIGTERM/SIGINT resolves + writes ALL open tracks
  (previously a kill lost every in-flight track). Smoke-verified live:
  signal 15 at 06:32:39 → "shutdown: resolved 18 open track(s)" at 06:32:40,
  clean exit.
- **Tests**: +11 offline tests (342 total passing), autouse fixture keeps the
  suite network-free now that poll_once performs creation lookups.
- **Smoke run** (5.5 min, 2026-12-10 06:27-06:32): 18 tracks, new fields
  populated on every resolved row, no RPC errors. Daemons relaunched
  06:33:33 (launch_tracker + pumpfun_scanner --loop without --alert +
  social_capture); fresh window accumulating since.

### F60 — The frozen-at-1.00 class is RESOLVED: genuine instant graduations (buyout within seconds of creation), not decode artifacts or wrong keys (T34, 2026-12-10)

The standing T31 open item: 48 mints (of 1,842 never-showing-nonzero-mcap)
first-contact frozen at progress=1.00 with complete=true and zero reserves,
plus the anomalous_complete rows. Three probes (offline state, scanner
cross-check, on-chain via mainnet-beta) converge on one verdict.

- **Offline state (48 mints, window 2026-12-06 21:21 → 2026-12-10 04:37
  UTC).** complete=true on EVERY row from the first snapshot; progress frozen
  at 1.00 (within-mint spread med/max 0.0000); sol_raised = 0.0 and
  mcap_sol = 0.0 on every row; contact immediate (first_ts − created_at med
  0.0 s, max 15.0 s, 0/40 > 60 s) → the tracker is NOT late; the event
  arrives already complete. initial_mcap_sol med 43.2 / p75 304.5 / max
  410.9 vs 28.3 for all other mints → the curve was ALREADY FILLED when the
  create event fired. 22/48 also carry migration_event; 41/48 have outcome
  rows (the 7 without are old Dec 6-9 mints lost at daemon kills pre-T31-fix
  — the exact in-flight-track loss the graceful shutdown now prevents; all 7
  show the identical frozen state).
- **Buyout math + scanner cross-check.** A full buyout from the creation
  state needs exactly 85.01 SOL → mcap 410.9; a ~69 SOL partial cluster →
  304.5. `data/hot_launches.log` (written by our own pumpfun_scanner.py)
  contains 26/48: ALL first-seen at age=0.0m, dev buys med 9.06 SOL (p25
  0.89 / p75 69.0 / max 85.01; 7/26 ≥ 50 SOL), 4 mints marked GRADUATED
  (ACR, ALM, LILPUMP — 5 scanner lines), only 3/26 liq > $0, 26/26 mint AND
  freeze renounced. The 85.01/410.9 pair repeats across 3 different creators
  → a shared playbook, not one wallet.
- **On-chain, mainnet-beta authoritative (6 sampled mints).** All exist:
  Token-2022, decimals=6, mint+freeze authorities renounced, real supplies
  (8.7e14–2.0e15 raw). All SATURATED at ≥ 1,000 signatures on mainnet-beta
  vs 1–2 on publicnode for the same mints → F56's index gap reconfirmed;
  mainnet-beta is the authoritative source for launch-era signature history.
  Creation-era activity is visible: B7ieTSR sigs at −112 s..−0 s (failed
  Custom 6040 bot txs + real buys); 5hignjC pump-owned curve accounts
  (curve discriminator, len=206) among −278 s..−239 s keys; 6UmpTrfq 959
  sigs within ±1 h incl. a large-fee (289,285) tx. Some sigs PRE-date
  created_at → created_at is the feed's relay/emit time, not on-chain
  creation.
- **Mechanism.** Dev/bundler buys out the curve within seconds of creation →
  r_tok → 0 → complete=true → migration drains reserves (r_sol → 0) →
  PumpPortal's create event fires at/after completion carrying the post-
  buyout mcap → the tracker's first poll reads the frozen post-migration
  state → flagged anomalous_complete (MSR = 0 < MIN_GRADUATION_SOL). The
  tracker's reads were ACCURATE; the capture missed the entire lifecycle
  (create → buyout → graduate → migrate) inside the feed event's latency
  window. This is the extreme tail of F54's "graduates remain late-contacted"
  finding — not minutes late, but late by the whole lifecycle.
- **Filter rule (unblocks T31-4).** The existing usable-snapshot filter
  (mcap_sol > 0) ALREADY excludes all 48 (every row mcap = 0); no new filter
  needed. Data-quality rules added: (a) exclude anomalous_complete-flagged
  mints from launch-lifecycle / initial-state analysis — their
  initial_mcap_sol is post-buyout, not creation-state; (b) initial_mcap_sol
  is creation-state-reliable only for non-anomalous mints; (c) for signature
  history use mainnet-beta, not publicnode (F56).
- **Tracker guard: no code change.** anomalous_complete (complete + MSR < 10
  SOL) correctly separates observed graduates (MSR ≥ floor) from missed
  instant graduates (MSR ≈ 0). The MIN_GRADUATION_SOL docstring was updated
  to record the confirmed mechanism (the wrong/stale-key hypothesis is
  REFUTED for this cohort). Optional future refinement (NOT implemented):
  use contact_delay_sec to label instant graduates at first contact (large
  delay + complete=true on the first poll).

### F61 — The on-chain launch-microstructure route is NOT minable for the graduate class: 0/48 grads' launch eras reachable vs 219/250 (88%) non-grads — mining cost is confounded with outcome (T35, 2026-12-10)

T35 tested F60's "the on-chain route is the only place it exists" hope by
mining launch-era signature history directly. Cohort: all 48 graduates + 250
random non-graduates (F60 anomalous_complete class excluded), Dec 6–10 window,
anchored on `created_at`; backward `until`-paging on mainnet-beta (free RPC),
era window [created−30 s, +90 s], first-60 s features (sig count, distinct
slots, max single-slot share, failed txs). Scripts: `Datasets/t35_feasibility.py`,
`t35_paging.py`, `t35_micro.py`, `t35_analyze.py`.

- **Reachability is the finding.** GRAD: 0/48 (0%) reached the launch era —
  paging med 4 pages / 3,994 sigs, and the oldest blockTime recovered was
  still med +0.445 h AFTER creation (the era is buried, not near). NON-GRAD:
  219/250 (88%) reached — med 1 page / 83.5 sigs; the 31 truncated
  non-grads are the busy tail (max 3,994 sigs). The positive class is exactly
  the un-mineable class.
- **Mechanism 1 — burial + time-explosion.** A grad's era sigs are buried
  under post-launch activity, and backward paging advances in time at a
  glacial pace in dense eras: 3PgL… (0.77 h old) paged 15 pages / 15,000 sigs
  and the oldest blockTime moved only +0.7435 h → +0.7482 h (~17 s total).
  Its era sits ~44 min further back → thousands of pages away. The feasibility
  probe found all sampled fresh-window grads saturated at 1,000 sigs with the
  oldest +0.2..0.8 h post-creation.
- **Mechanism 2 — cursor stalls.** On some burst mints the `until` cursor
  returns the same or even NEWER blockTime instead of older ones (3dvngys…
  pages 2–3), and short pages (<1,000) are NOT end-of-history on this
  endpoint — naive paging either loops or stops early. Both failure modes
  were hit in the wild; the probe detects stalls (3 consecutive no-advance
  pages) and short pages are treated as non-terminal.
- **Time-dependence (the confound, measured).** The same mint 3PgL… was fully
  pageable at 0.2 h old (11 pages to end-of-history, earlier probe) but
  practically unminable at 0.77 h. Signature accumulation scales with
  activity, activity with success → mining cost scales with outcome. There is
  no stable retrospective window in which grads are both labelable and
  minable.
- **What the cheaply minable class shows (directional only).** Dead mints
  (n=184 reached) are first-60 s sparse: P(first60_n ≤ 3) = 0.92 vs 0.63 for
  reached non-dead (n=35); P(≤5) 0.93 vs 0.63. No feature passes the
  pre-registered flag rule (n≥30 + >2×/<0.5×), and the sparsity is redundant
  with the tracker's dead(no_buying) label. Reached strong_buying (n=10) has
  med 17 first-60 s sigs / 10.5 slots vs dead 0/0 — directional, thin n.
  High early activity alone does NOT discriminate: a hyper-busy NON-grad was
  found with 1,000 sigs entirely inside its era window.
- **Verdict: route infeasible for an ex-ante grad discriminator on free RPC.**
  Not "microstructure doesn't discriminate" — free data cannot deliver the
  graduate launch era after the fact. The grad-vs-non-grad microstructure
  comparison is structurally impossible here (0 reached grads → empty cell).
- **Feasible paths (NOT taken):** (a) PROSPECTIVE capture — a daemon logging
  first-60 s sig metadata (or PumpPortal trade events) at launch, accumulating
  a forward cohort with labels later; (b) paid RPC with reliable historical
  indexing — excluded by the free/self-serve rule; (c) mine-then-wait: mints
  are pageable for a short window right after launch, but that is exactly
  when no outcome exists yet — it reduces to (a).

## Caveats

- contact_delay_sec carries ±seconds noise (blockTime granularity + clock
  skew); negatives are measurement artifacts, not data errors.
- Graduates' pre-graduation shape remains uncapturable on the free feed
  (first contact 0.907); on-chain creation time anchors true age but does not
  recover the missed early ticks for hot mints.
- The below-floor anomaly mechanism (350-512 mints) is unconfirmed — guards
  flag the class; they do not explain it. One on-chain sample (EvwCNT) shows
  states inconsistent with standard seeding; per-mint causes not investigated.
- The 959-sig creation burst cannot be characterized (txs pruned from public
  RPC) — limitation documented, not a blocker.
- Polling cadence unchanged (~23.3 s); intra-interval volatility remains
  undersampled (T30 caveat still applies).
- All audit numbers are from the single 2026-12-06..09 window; fresh-window
  re-verification (T30b + F21/F50 re-runs on flagged data) pending
  accumulation.
- T34: the 22/48 frozen mints NOT in `hot_launches.log` are a scanner coverage
  gap (feed subscription/seen-set), not a different mechanism — they share the
  identical frozen state. The 6-mint on-chain sample is small; the verdict is
  corroborated by the 26/48 scanner match + identical offline state.
- T34: mint supplies vary (8.7e14–2.0e15 raw vs the 1e15 standard) →
  launch-tool variants exist; the 85.01→410.9 buyout math holds for the
  standard-curve cluster, feed mcap values are quoted as reported. The Custom
  6040 failed launch txs (bot/MEV attempts) are not fully characterized (some
  txs pruned from public RPC).
- T35: the stall-stop threshold (3 consecutive no-advance pages) is
  conservative — grads needing more pages count as truncated. The verdict is
  robust to the threshold anyway: the 3PgL… diagnostic shows ~1.1 s of
  blockTime advance per 1,000 sigs in dense eras, so "more pages" means
  thousands. The 250 non-grads are a random draw (seed 35), not stratified —
  the reached-class mix (184 dead / 25 other / 10 strong_buying / 0
  static_curve) reflects the natural window composition. Era anchor is
  `created_at` (feed relay time); some sigs pre-date it (F60), so era windows
  can be slightly misaligned per mint. Signature counts are index-level
  (some txs pruned from public RPC — F54/F60).

## What this changes (T31)

- F53's infrastructure asks are delivered: true on-chain age anchored
  (`created_onchain_ts` + `contact_delay_sec`), the DOA class flaggable
  ex-post (`static_curve`), anomalous first contacts flaggable
  (`below_baseline`), and shutdown no longer loses open tracks.
- The "~0.21 offset" and "38.5% unusable mints" mysteries are RESOLVED as
  creation-state semantics, not capture failure: 0.2069 is the pump.fun
  creation floor, and the unusable-mint share is dominated by genuine DOA
  tokens (frozen at the floor, verified on-chain).
- Fresh-window re-examination of sub-1h monetization is unblocked pending
  accumulation, with one methodology correction: usable-snapshot filters
  should not exclude r_sol ≈ 0 rows (healthy creation state).
- Identification-not-profit discipline unchanged: the guards are data-quality
  labels, never trade signals.

## What this changes (T34)

- The T31 standing open item is CLOSED: the frozen-at-1.00 / anomalous_complete
  class is explained as genuine instant graduations (buyout within seconds of
  creation), not decode artifacts, DOA, or wrong/stale keys. The tracker's
  curve reads were accurate throughout.
- T31-4's usable-snapshot filter is unblocked: `mcap_sol > 0` already excludes
  the entire class; the added rule is to drop anomalous_complete-flagged mints
  from launch-lifecycle / initial-state analysis (their initial_mcap_sol is
  post-buyout), while r_sol ≈ 0 rows stay usable for non-anomalous mints (F54
  unchanged).
- F54's "graduates remain late-contacted" is extended to its extreme: for
  instant graduates the free feed delivers the event only after the whole
  lifecycle, so the pre-graduation shape is unrecoverable on free data — the
  on-chain route (mainnet-beta sig history) is the only place it exists.
- publicnode signature retention is doubly confirmed inadequate (1–2 sigs vs
  ≥ 1,000 on mainnet-beta for the same mints) → the standing cross-RPC-merge
  rule (F56) now also names mainnet-beta as authoritative for launch-era
  history, not just as a fallback.
- Identification-not-profit discipline unchanged: the instant-buyout playbook
  (85.01 SOL full buyout / ~69 SOL partial, renounced authorities, shared
  across creators) is quantified for identification only; all offensive routes
  remain closed (T30/T30b, F51-F52).

## What this changes (T35)

- F60's "the on-chain route is the only place it exists" is now MEASURED, not
  assumed: that route exists but is practically unminable for the graduate
  class on free RPC. The pre-graduation shape of winners is unrecoverable
  retrospectively — confirmed, not inferred.
- The ex-ante grad-discrimination route map is now complete: feed-based
  features closed (T28b/T30), creator wallet age = identification-only
  (F58, replicated fresh 2026-12-11/12: n=423 3.78% p=4.1e-06; cumulative
  n=749 3.20% 2.72x p=1.5e-05), creator launch history replicated
  negative (F18/F50/F59), on-chain launch microstructure INFEASIBLE (F61).
  No retrospective free-data route to a graduate discriminator remains open.
- If launch-era microstructure is ever wanted, it must be PROSPECTIVE: a
  capture daemon logging first-60 s sig/trade metadata at launch time. The
  current daemons do not do this — flagged as candidate infrastructure for a
  future task, not started here.
- Negative-result hygiene: the reachability asymmetry (0/48 vs 88%) is itself
  a usable data-quality fact — any future feature set built from
  free-RPC signature history will be systematically biased toward quiet/
  losing mints unless it is captured live.
- Identification-not-profit discipline unchanged; nothing here is a trade
  signal.

### F66 — T42 audit: `pattern_watch.py` is the CEX-side watcher, disjoint from the Solana launch stack; it died in the Dec 9 ~22:00 host-wide event, not on its own; relaunched (2026-12-10)

The fifth daemon had never been audited. Audit findings (read-only, local
files + source):

- **What it captures:** Binance 15m OHLCV for the 14-symbol CEX memecoin
  allowlist (PEPE/DOGE/SHIB/WIF/BONK/FLOKI/MEME/TURBO/BOME/NEIRO/PNUT/DOGS/
  ACT/TRUMP). Per cycle: one snapshot row per symbol (`data/
  pattern_snapshots.jsonl`: price, mom%, vol-z, range-pos, streak, pump/dump/
  vol_spike/new_high/new_low flags); resolved patterns append MFE/MAE/
  realized% + close reason to `data/pattern_outcomes.jsonl`; open records in
  `data/pattern_watch_state.json`. Pure analytic functions, no orders, no
  Telegram unless `--alert`.
- **Overlap: none.** It is the only daemon covering listed CEX memecoins;
  `launch_tracker`/`pump_sniffer` cover Solana bonding-curve launches.
  Disjoint asset domains — complementary, not redundant.
- **Why it was stopped:** host-wide event, not a daemon failure. Last snapshot
  2026-12-09 21:45 local; the old tracker run ended 22:00:40 and the old
  sniffer run ~22:00 the same night — all three within ~15 min. (Same
  signature as the T41 Dec 9 gap: data written Dec 7 14:00 → Dec 9 while
  `pattern_watch.log` stopped at Dec 7 14:00, i.e. a run whose stdout went
  elsewhere.)
- **Accumulated evidence base:** 13,174 snapshots + 584 resolved patterns over
  Dec 5 21:15 → Dec 9 19:45 UTC (2026). ~4 days of MFE/MAE outcome data on
  14 listed tokens — only useful if accumulation continues.
- **Tests:** 17 pure-function tests (`tests/test_pattern_watch.py`: analyze
  flags, track_patterns open/resolve/timeout/excursion/symbol-isolation,
  config defaults) — part of the 346-pass suite.
- **Action:** relaunched ad hoc 2026-12-10 ~10:54 local, no `--alert`
  (Telegram paused), stdout appended to `data/pattern_watch.log`; health
  verified first cycle: 14/14 snapshotted, 2 open patterns tracked. State
  file was empty at relaunch (clean start, no stale records).
- **Standing-daemon count is now five, all running:** `launch_tracker.py`,
  `pumpfun_scanner.py --loop`, `social_capture.py`, `pump_sniffer.py`
  (with T40 trajectory persistence), `pattern_watch.py`. No systemd/cron per
  repo rule — ad hoc relaunch only; a host event like Dec 9 takes all five
  down simultaneously, so uptime checks after any host restart are part of
  the capture-completeness discipline (T41).

### F67 — T43 outcome-coverage audit: the 625 trajectory mints without outcome rows are 535 pre-fix killed-run losses + 90 structural still-open tracks; post-fix loss rate is ZERO (2026-12-10)

Probe: `Datasets/t43_outcome_coverage.py` (+ `t43_out.txt`), run 2026-12-10
09:01 UTC on trajectories 86.6 MB / outcomes 2.9 MB. Window: 2026-12-06 →
2026-12-10 09:01 UTC. 5,950 unique trajectory mints, 5,409 outcome mints,
625 missing (10.5%). Write path confirmed from code: outcome rows are appended
ONLY at resolution (`resolve_timeouts`: graduated or `window_min`=30 timeout;
`_resolve_all_open` in the T31-fix finally block covers graceful exits).

- **535 of 625 (85.6%) are historical killed-run losses** — mints older than
  2h at probe time with no outcome. This is exactly the 535 figure the
  tracker docstring attributes to "killed runs [that] previously lost
  outcomes". Distribution by first-traj day: Dec 6 127/786 (16.2%), Dec 7
  125/1,674 (7.5%), Dec 8 0/1,829 (0.0%), Dec 9 283/859 (32.9%), Dec 10
  90/802. All 535 pre-date the T31 graceful-shutdown fix (committed `db4076b`,
  daemon relaunched 2026-12-10 04:33 UTC).
- **The Dec 9 concentration (283) is the T41 unstable run, not the dead
  window:** zero missing mints first-seen in the 06-14 UTC dead window (the
  tracker wasn't running, so no trajectories either — consistent); the 283
  cluster at 17-19 UTC first-seen (162 at 19h alone), i.e. mints the
  15:23-20:00 UTC reconnect-storm run tracked but never resolved before that
  run ended in the ~20:00 UTC host event. Pre-fix code, so open tracks died
  with the process.
- **90 of 625 (14.4%) are structural:** every one has its last trajectory row
  <1h old and first row <35min old — still-open tracks inside the 30-minute
  resolution window, not losses.
- **Post-fix verification:** of 784 trajectory mints first-seen after 04:33
  UTC Dec 10, 90 missing — and ZERO of them older than 35 minutes. The T31
  fix is working: no new killed-run loss since deployment.
- **Bias caveat for Dec 6-9 outcome analysis:** killed-run losses are
  non-random — open tracks at kill time are mints created within ~30 min of
  the kill, so pre-fix outcome files under-represent very-young mints
  (up to 33% of a day's mints missing on Dec 9). Outcome-rate statistics
  from Dec 6-9 windows are lower bounds on resolved mints; post-fix (Dec 10+)
  data is complete modulo the structural still-open tail.
- Read-only audit; no code changed. The docstring's 535 claim is now
  MEASURED and decomposed rather than assumed.