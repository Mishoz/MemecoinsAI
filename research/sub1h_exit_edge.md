# Sub-1h Exit/Execution Edge (T30/T30b)

Provenance: internal live capture only — `data/launch_trajectories.jsonl`
(383,994 rows / 5,148 mints, window 2026-12-06 11:29:52 → 2026-12-09 20:00:40
UTC, `launch_tracker.py` curve-state polling at ~23s, 30-minute observation cap
by design: max age_sec per mint med 1,819.6 / max 1,825.9) joined to
`data/launch_outcomes.jsonl` (4,697 mints; 2,816/3,165 of the usable cohort
joined). Probes: `Datasets/t30_exit_edge.py` (pre-registered grid, outputs
`t30_out.txt`) and `Datasets/t30b_robustness.py` (robustness adjudication +
fallback variants, outputs `t30b_out.txt`). No external sources; internal
numbers, no ledger citations.

## Question

Offensive candidate (1) in `fresh_window_features.md`: an execution/exit-side
edge at sub-1-hour horizons — the last remaining offensive route after T24
(entry), T26/T27 (monetization), T28b (tweet content) and T29 (external wallet
reputation) all closed negative. The candidate named "the trade ledger", but
`data/memecoins.db` trades is empty (6 dry-run rows), so the measurable
substitute is the curve-state trajectory: mcap_sol/sol_raised/progress per
mint at ~23s resolution. For a pump.fun curve that state IS the market, so
within-mint mcap ratios are the honest price proxy this data supports.

## Method (pre-registered before running)

- Cohort: trajectory mints with >= 3 usable snapshots (usable = mcap_sol > 0;
  post-graduation rows are degenerate — mcap_sol zeros out, only progress
  survives). 3,165 of 5,148 mints qualify; 1,983 skipped (F53).
- Entry conditions (history-only, no look-ahead; entry at first usable
  snapshot satisfying the condition): E0 first usable (n=3,165); E1
  sol_raised >= 1.0 (n=1,021); E2 mcap >= 2x first usable (n=352); E3
  progress >= 0.25 (n=1,157).
- Exits: X0 hold to window end; X1 fixed 5/10/15/20 min; X2 trailing drawdown
  30%/50% from peak since entry; X3 oracle peak exit (bound, never a
  candidate); X4 first usable snapshot with progress >= 0.90. T30b adds the
  tradeable fallback variants the T30 grid silently dropped: X2f (drawdown
  exit, else window end) and X4f (progress exit, else window end).
- P&L convention (repo T26 convention): gross multiple = M_exit / M_entry;
  net = gross x (1 - 0.04) (FEE=0.04 full round trip). Own-trade price impact
  is IGNORED, so every cell is an upper bound on achievable P&L.
- Flag rules: T30's frozen rule (n>=30 AND net mean > 1.05 OR net median >
  1.0) is reported for honesty; the verdict uses T30b's robust adjudication
  (frozen in the t30b docstring before it ran): a cell is a CANDIDATE only if
  n >= 30 AND trim2 > 1.0 AND median > 1.0, where trim2 = mean after dropping
  the top and bottom 2% of net multiples.

## Findings

### F51 — No tradeable execution/exit cell survives robust adjudication; the mean-based flags are lottery artifacts

48 cells evaluated (4 entries x 12 exits). T30's mean-based rule flagged 34,
but every flagged non-X4 cell has trim2 between 0.34 and 0.97 and median
<= 0.96, with the top 1% of trades contributing 51-74% of the E0 cells' total
net profit (19-46% elsewhere) — classic lottery distributions, the same
mean-vs-robust split T26/T27 documented. Key cells (net multiples):

| entry | exit | n | mean | trim2 | median | netPos% | top1% share |
|---|---|---|---|---|---|---|---|
| E0 | X0 end | 3,165 | 2.276 | 0.695 | 0.926 | 9.6% | 66.8% |
| E0 | X1 5m | 3,165 | 1.727 | 0.809 | 0.960 | 10.5% | 51.5% |
| E0 | X2 dd30 | 1,561 | 1.577 | 0.474 | 0.373 | 10.6% | 67.7% |
| E0 | X2f dd30 | 3,165 | 2.567 | 0.756 | 0.947 | 10.6% | 69.2% |
| E0 | X3 peak (oracle) | 3,165 | 4.978 | 1.436 | 0.960 | 25.1% | 66.5% |
| E1 | X0 end | 1,021 | 1.227 | 0.582 | 0.121 | 13.6% | 45.8% |
| E3 | X0 end | 1,157 | 1.347 | 0.590 | 0.124 | 12.4% | 46.7% |

The decisive row is the oracle: even selling each mint at its exact 30-minute
peak, the median trade returns entry x 0.960 — the fee-only value, because for
the median mint the window peak EQUALS the first observed curve price (91.0%
of consecutive usable mcap pairs within cohorts are flat). Only 25.1% of mints
peak more than 4.2% above entry. The X1 fixed-time medians sitting at exactly
0.960 are the same phenomenon: the typical mint's curve never moves between
polls, so the only realized P&L is the fee. Verdict: the sub-1h
execution/exit route is NEGATIVE in this window; since cells are upper bounds
(own-trade impact ignored), the verdict holds a fortiori for real fills —
consistent with T26's measured SL fills at median -84% all-mint.

### F52 — The progress-exit cells are the only robust survivors, and they die when made tradeable (survivorship)

X4 (exit at first usable snapshot with progress >= 0.90) is the only cell
family passing robust adjudication on all four entries: E0/X4 n=75, trim2
7.245, median 1.895, netPos 73.3%; E1/X4 n=69, median 1.842, netPos 72.5%;
E2/X4 n=49, median 1.580, netPos 71.4%; E3/X4 n=75, median 1.895, netPos
73.3%. But these cells count ONLY mints that reach progress 0.9 after entry —
the trigger-failure population is silently dropped. The tradeable rate is
P(reach 0.9 | E3 entry) = 75/1,157 = 6.5%. Made tradeable with a window-end
fallback (X4f), every cell collapses: E0/X4f median 0.937 (netPos 10.0%),
E1/X4f median 0.150, E2/X4f median 0.359, E3/X4f median 0.154 — none is a
robust candidate; the 93.5% of mints that never reach 0.9 eat the entire
edge. Composition confirms the mechanism: 40/75 X4 exitters entered at
progress >= 0.85 already (immediate-exit type — the tracker first contacts
graduates at progress med 0.907, see F53), so half the "edge" is entering one
tick before graduation and selling into it. The ride-to-graduation exit idea
is closed: the apparent edge exists only inside a subset that cannot be
identified ex-ante from this data.

### F53 — launch_trajectories.jsonl data quality: usable for within-mint ratios, not for levels or launch-moment analysis (RESOLVED by the T31 audit — see `capture_infrastructure.md` F54/F55)

- 38.5% of mints (1,983/5,148) have fewer than 3 usable snapshots; 1,937 of
  those have rows with mcap_sol = 0 while progress > 0 — the mcap source
  frequently returns zero/None while pump.fun progress keeps updating.
  (T31 correction: these are creation-state/DOA rows — progress and mcap come
  from the SAME account decode, and the zero-safe mcap proxy reads 0 when
  r_sol ≈ 0 at the creation floor; see `capture_infrastructure.md` F54.)
- age_sec is tracker-relative, not mint-birth: graduates are first contacted
  at progress med 0.907 (p25 0.84, p75 0.962; 39/40 at >= 0.5), so the
  pre-graduation shape of winners is NOT captured — for hot mints the file
  starts one tick before graduation. All 40 graduates graduated inside the
  observation window (time_to_graduate_sec min 23.3 / med 348.3 / max
  1,703.8 vs the ~1,820s cap).
- mcap_sol LEVELS are inconsistent with outcomes.initial_mcap_sol (which is
  ~28-30 SOL, a uniform virtual-reserve baseline) — e.g. mint pMiA45VPVLzG has
  first usable mcap 2,552.94 SOL at age_sec 0.0 vs initial_mcap_sol 27.96 —
  but trajectory maxima match outcomes.peak_mcap_sol exactly for graduates
  (3,957.336 vs 3,957.3362; 2,552.940 vs 2,552.9402). Within-mint ratios are
  internally consistent (the basis of every P&L number above); absolute levels
  must not be quoted as market caps until the tracker's field semantics are
  audited. (T31: audited — RESOLVED. Not a calibration failure: (a) two
  intentional sources at different moments (bonding-curve proxy vs PumpPortal
  value at creation), and (b) the cited example is a hot mint contacted
  late/at peak — its first usable row equals its peak_mcap_sol exactly, so
  the feed reported it after the curve had reached that level. See
  `capture_infrastructure.md` F54.)
- The `complete` flag is unresolved as a label: 4,358/383,994 rows, 105 mints,
  and it is NOT a migration label (overlap with migration_event mints is only
  31 of 105/112).
- Usable-mcap percentiles across all snapshots: p25 0.009, med 0.097, p75
  0.636, p95 19.65, p99 268.4, max 24,470.1 SOL — an extreme tail over a
  dead-curve median, which is why every mean in F51 needs its trim2 companion.

## Caveats

- Own-trade price impact ignored (curve-state ratios): for mints with median
  max SOL raised in the 0.01-2 SOL range, real fills would be worse than every
  number above — the cells are upper bounds, so the negative verdict is the
  conservative direction.
- 23s polling undersamples intra-interval volatility: drawdown triggers (X2)
  fire late versus a real-time stop; T26's measured fills suggest real-world
  exits are worse, not better, than these cells.
- Single 3.4-day window (2026-12-06..09), 3,165 usable mints, 40 graduates —
  all verdicts are negative, so no small-sample positive claims need caveat;
  the graduate-side numbers (F52) are directional by n.
- E1/E2/E3 are proxies (no trade-level data in the ledger); the F21-style
  early-net-flow entry cannot be replicated exactly on this file.
- F53's level inconsistency means absolute mcap quotes from this file are
  unsafe; ratio-based statements only.

## What this changes (T30/T30b)

- Offensive candidate (1) is closed, which closes the ENTIRE offensive list in
  `fresh_window_features.md`: entry-side (T24/F24), monetization (T26/T27),
  tweet content (T28b/F46-F48), external wallet reputation (T29/F49), and now
  execution/exit (F51-F52). The fresh-window program has no remaining
  untested offensive route on free data.
- Identification signals remain valid for research/labeling only, per the
  identification-not-profit discipline: F21 early net flow (65-155x graduation
  lift), F38 pumper, F46 tweet presence (~11-16x medMSR inflow), F50 serial
  creators (flag-passing dead-rate lift).
- The measured baseline any future edge must beat: doing nothing for 30 minutes
  from first observation loses a median 7.4% (E0/X0 median 0.926, net of fees)
  on an upper-bound pricing basis.
- The next data needs are infrastructure, not new hypotheses (F53): audit
  `launch_tracker.py` mcap_sol/age_sec recording, capture trade-level fills or
  extend the observation window, and capture launch-moment state for hot mints
  (current first contact is one tick before graduation for graduates). Without
  those, sub-hour monetization cannot be re-examined on better data.
  (T31, 2026-12-10, db4076b: tracker audit + fixes DELIVERED — true on-chain
  creation time (`created_onchain_ts`/`contact_delay_sec`), static_curve and
  below_baseline guards, graceful shutdown; see `capture_infrastructure.md`
  F54/F55. Daemons relaunched 2026-12-10 06:33 to accumulate a fresh window.
  Trade-level fills remain unavailable on free data; launch-moment capture for
  hot mints stays open — the free feed reports hot mints late.)