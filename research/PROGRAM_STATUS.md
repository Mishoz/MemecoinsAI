# MemecoinsAI — Research Program Status & Synthesis

**Date:** 2026-12-10 · **Branch:** feature/p0-p1-foundation · **HEAD:** 6998f1e · **Tests:** 347 passing · **F-numbers:** F1–F71 used

## Bottom line

The offensive edge-search has **CONVERGED**. No monetizable (offensive
buy-side) edge exists in the free/self-serve data space — confirmed **7+
independent times**. Three ex-ante identification signals survive, but none
monetize. Discovery is **~95% complete**; the remaining ~5% is replication /
robustness that can only *confirm* the verdict, not discover a new edge.

## Why there is no offensive edge

The capture stack observes a mint only **after** early capital has arrived
(the sniffer watchlist selects mints already pumped ≥2 SOL in-window). By the
time first-60s reserve dynamics are observable and actionable, the price has
already moved — buying after observing early capital is buying the top.

T47 profitability check on the F70 flagged cells: median **−53% to −92%** at
+5/+10min; netPos 10–20% everywhere; positive means only from the rare
explosive-winner right tail. This is the **seventh** independent confirmation
(after F24, F38/F51–F53, T30/T30b survivorship artifacts, F43, and the prior
exit sweeps). Sell-side, post-graduation, and CEX routes are separately closed.

## Surviving identification signals (none monetize)

| Signal | Source | What it identifies |
|---|---|---|
| **F70** first-60s reserve dynamics | T47 | 7 cells; dead-suppression + strong-boost within the watchlist population |
| **F58/F59** creator wallet-age × saturation | T32/T33 | F58 established first-launch ≈3.35× grad lift (n=383, p=5.7e-4) — **REPLICATED fresh window 3.78% (4.0×), n=423, p=4.1e-6**; F59 non-sat 10+ launchers 0/775 — **REPLICATED fresh window 0/1,314 (53 creators), P~1e-6** |
| **F18** creator prior-launch-volume | T29/T32 | serial-creator dose-response — now shown **redundant** with F70 (F71/T53) |

## Closed ex-ante identification families

has_uri (F62) · name/symbol text (F63) · social presence (F64) · CEX pattern
outcomes (F69) · tweet content (F46–F48) · KOL/wallet reputation (F49,
infeasible — 3.4% coverage) · on-chain launch-era microstructure (F61,
infeasible for graduates on free RPC). Stacking test F71/T53: F18×F70 do not
combine — F70 subsumes F18.

## Closed monetization routes

Sub-1h execution/exit (T30/T30b) · stop-less exit sweep (T27) ·
post-graduation lottery (T25/F37) · high-mcap buying (T19/F43) · dev-buy_pct
pricing (T26) · smugcalls signal (F40/F44) · early-window microstructure
(F21–F24) · whale-concentration P&L inversion (F33–F35).

## Replication queue (confirmation, not discovery)

- **T52** — F70 out-of-sample replication on post-trigger mints. Watcher
  (pid 1275385) fires at n_res≥500, ~15:30–16:00 UTC 2026-12-10. Verdict =
  which of the 7 T47-flagged cells re-flag. Identification robustness only.
- **T33-4 (F58)** — DONE 2026-12-11: fresh-window replication of F58 CONFIRMED
  (first-launch established 3.78%, 4.0×, n=423, p=4.1e-6). See `forward_validation_log.md`.
- **T31-4 / T33-4 (F59)** — F59 portion DONE 2026-12-11: the non-sat 10+ launcher
  zero-graduate cohort REPLICATED on the fresh window (0/1,314 mints, 53 creators,
  P~1e-6). See `forward_validation_log.md`. Remaining T30b + F21/F50 replication
  still open (needs trajectory/microstructure data, not just the wallet-age cache).

## Open (not refuted — merely underpowered)

redpump **F25** graduation claim: 9 events in 778 mints; static dataset, no
new data coming. Left open, not refuted.

## Standing constraint

Free/self-serve sources only; research scoring only, never a trade action
(AGENTS.md §8). All daemons are read-only w.r.t. market data. Paid RPC and
credential-gated sources are excluded.