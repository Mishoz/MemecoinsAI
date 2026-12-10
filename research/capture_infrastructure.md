# Capture-Infrastructure Audit + Fixes (T31)

Provenance: internal only — `launch_tracker.py` source audit (592-line pre-fix
version, git history ae11f77..ea9065f), on-chain probes via free public RPC
(`api.mainnet-beta.solana.com`: getSignaturesForAddress, getMultipleAccounts,
bonding-curve account decode), and the 2026-12-06..09 capture window
(`data/launch_trajectories.jsonl` 383,994 rows / 5,148 mints at audit time;
`data/launch_outcomes.jsonl` 4,697 mints). Fixes committed db4076b
(2026-12-10), smoke-verified live. No external sources; internal numbers, no
ledger citations.

## Question

F53 (`sub1h_exit_edge.md`) flagged `launch_trajectories.jsonl` as usable for
within-mint ratios but not for levels or launch-moment analysis: 38.5% unusable
mints, tracker-relative age, graduates first contacted at progress med 0.907,
level inconsistencies. T31 asked: is the capture infrastructure itself sound,
what exactly is broken, and can free RPC fix any of it?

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