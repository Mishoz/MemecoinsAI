# MemecoinsAI — Research Program Status & Synthesis

**Date:** 2026-12-12 · **Branch:** feature/p0-p1-foundation · **HEAD:** 63cb7f3 · **Tests:** 402 passing · **F-numbers:** F1–F72 used

## Bottom line

The offensive edge-search has **CONVERGED**. No monetizable (offensive
buy-side) edge exists in the free/self-serve data space — confirmed **9
independent times**. Three ex-ante identification signals survive, but none
monetize. Discovery is **~95% complete**; the remaining ~5% is replication /
robustness that can only *confirm* the verdict, not discover a new edge.

**Definitive offensive-edge record: research/offensive_edge_search.md** (2026-12-12).
It closes the last two launch-adjacent offensive hypotheses: (a) **post-graduation
momentum** — a first-cut label-based study falsely showed 4–5x "survivors," caught
as **outcome_label leakage** (the label is built from the same early price path as
the feature), then a clean leakage-free future-return test found **no survivor**
(buy-after-pump loses to the median: −9.6%/−0.1% median, ~30% win rate) = 9th −EV
confirmation; and (b) **shorting predicted rugs** — structurally infeasible for
small-cap pump.fun graduates (no pre-grad borrow, no lending/perp listing). Study
+ 14 offline tests + run log committed (postgrad_momentum_study.py).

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

- **T52 — DONE 2026-12-12** (commit 26fb515): F70 OOS replication on post-trigger
  mints; 7/7 T47-flagged cells re-flag. Identification robust; monetization closed.
- **T33-4 (F58)** — DONE 2026-12-11: fresh-window replication of F58 CONFIRMED
  (first-launch established 3.78%, 4.0×, n=423, p=4.1e-6). See `forward_validation_log.md`.
- **T31-4 / T33-4 (F59)** — F59 portion DONE 2026-12-11: the non-sat 10+ launcher
  zero-graduate cohort REPLICATED on the fresh window (0/1,314 mints, 53 creators,
  P~1e-6). See `forward_validation_log.md`.
- **T30b (F51/F52)** — DONE 2026-12-12: rebuilt harness reproduced the original
  window exactly, then 0/44 tradeable cells on the fresh window; X4 "edge" scales
  with capture density (artifact, not market edge); X4f tradeable form collapses
  on every entry. Sub-1h exit CLOSED. `data/t30b_replicate_out.txt`.
- **F21 + F50** — DONE 2026-12-12: F21 flow→grad monotonic gradient REPLICATED,
  stronger than the original (20-60 SOL bucket 48.3% grad vs 33.7%; 60+ 88.9%).
  F50 dose-response REPLICATED on a 4th window: grad 2.45%→0% across the dose;
  100+ mints 0/1,120 grads; 7 factory wallets = 13% of window mints, zero grads
  (P~1e-6). `data/f21_f50_replicate_out.txt`.

**Replication queue is EMPTY as of 2026-12-12 09:45 UTC.** All confirmation work
is done; the three surviving identification signals (F70, F58/F59, F21/F50) are
live in the scanner as avoidance/ranking inputs (R1+R2, commit aba7d68).

## Open (not refuted — merely underpowered)

redpump **F25** graduation claim: 9 events in 778 mints; static dataset, no
new data coming. Left open, not refuted.

**R4 holder-concentration study (LIVE dataset, new thread 2026-12-12):**
pre-registered strict-bar analysis (`holder_study.py`, 6 h re-run daemon).
Runs 1–3: C3 (dev_share >5%) = 5/78 grads, lift 4.7×, p_corr 0.017 →
PROVISIONAL strict-bar survivor, but flow stratification shows the signal is
confounded with F21 flow (rho=0.718; 0/432 graduates below 50 SOL regardless
of dev_share; within-stratum dev split 5/8 vs 1/2 — indistinguishable).
No F-number assigned; confirmation criteria in `research_to_scanner_gap.md`.
**External re-test (2026-12-12 night):** the Slinky21 798K-launch corpus
(`hf_corpus_replicate.py`, citations [53]/[58]) refines C3 — concentration only
predicts graduation when backed by large launch-time buys (dev>10% + >1 SOL:
1.98%, 2.38×, n=86K; dev 5–10% + high flow: 0.36%, 0.44× — BELOW base). The
flow-proxy hypothesis is supported on independent data; C3 analyses now split
at >10%.

**External corpus replication (2026-12-12):** Slinky21/Pumpfun_Memecoin_Corpus
(798,430 launches, Jun 5–Jul 14 2026, MIT, pre-block0) + CCS'26 "Meme Coin
Factories" paper (arXiv:2609.10246) mined and replicated via
`hf_corpus_replicate.py` → `research/external_corpus_log.md`. Three results:
(1) T25-CLOSE — graduates median −86.7% at 24h, 80.2% failed labels, 0.1%
liquid at 48h: post-grad lottery closed on external data (eighth confirmation
graduation ≠ profit); (2) F58-EXT — clean creator history 2.1× gradient
(1.213% vs 0.579%, n=797K): strongest surviving ID signal confirmed at scale;
(3) R4-REFINE above. All identification-only; the −EV verdict is unchanged and
now externally corroborated. Block0 fee (Dec 4: 1% on non-creator creation-block
buys, creator wallets exempt) postdates the corpus; our forward window
(Dec 6–12) is post-fee and still −EV (1.08% grad, dd90 83.1% worsening).
**(4) SUSTAINED-PROFILE:** the only value-retaining graduate cell (194 tokens,
100% positive at 24h) has a coherent ex-ante profile — clean creator (64.9% rugs==0
vs 29% dead), dev>5%, launch buy >1 SOL, fast graduation, almost never mayhem.
A leakage-free rule (rugs==0 & dev>5 & ibs>1 & not-mayhem) matches 4.07% of launches,
graduates 3.3× base, and its graduates are 8.29% sustained (2.4× base). Mayhem tokens
graduate ~5× more but are 2.6% of sustained vs 57% of dead — a pump-dump mill,
validating the scanner's mayhem flag. Every ex-ante feature is ALREADY captured live
(serial_rug, R4 dev_share, initialBuy, mayhem) — the 798K corpus confirms R4 capture
supplies the missing dev-concentration feature. Monetization stays closed (sustained
0.1% liquid at 48h); identification/ranking refinement only. See
`research/external_corpus_log.md` §SUSTAINED-PROFILE.

## Standing constraint

Free/self-serve sources only; research scoring only, never a trade action
(AGENTS.md §8). All daemons are read-only w.r.t. market data. Paid RPC and
credential-gated sources are excluded.