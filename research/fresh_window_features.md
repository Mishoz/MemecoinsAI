# Fresh-Window Feature Test — Unbiased Ticks Sample (Nov 26 – Dec 8, 2026)

Data: fengwbd/solana-pumpfun-unbiased-ticks free daily samples, 13 days,
6,500 rows x 38 columns, survivor-bias-free, stratified from 508,663 continuous
unbiased launches [2]. Downloaded to `~/Documents/AI WORK/Datasets/pumpfun_unbiased_ticks/`,
analyzed read-only with DuckDB on 2026-12-08. This is the first per-token dataset
that satisfies the <=1-month rule AND carries launch-time features including
tweet fields.

## Finding F9 — the true fresh-window graduation rate is ~0.2%, not ~1.8%

13 of 6,500 sampled pools graduated (0.20%). The vendor's full census reports
443/260,968 = 0.17% (~1 in 589) for Nov 26 – Dec 2 [2]. This matches the
academic pooled rates (arXiv 2607.02823: 0.198%; RED-PUMP: 0.198%) and
CONTRADICTS pumpdata.fun's 1.76% for 2026-12-07 [27]. The likely reconciliation:
pumpdata.fun counts looser events — on Dec 7, 239 of its 762 "graduations" (31%)
were instant or same-second, i.e. bundled pre-fills of the curve [27]. For any
base-rate math, use ~0.2% as the unbiased denominator and treat pumpdata's rate
as an upper-bound event count.

## Finding F10 — no launch-time feature separates graduates in the fresh window

With only 13 graduate positives, no bucket can be statistically significant; the
honest reading is "no discriminator visible", which matches every prior window:

- `risk_level` is non-monotonic: MEDIUM 0.30% (5/1653), ELEVATED 0.18% (4/2171),
  LOW 0.18% (2/1098), HIGH 0.13% (2/1578). The vendor's own risk label does not
  rank-order outcomes in-window.
- `risk_score` buckets are non-monotonic: 0-19 -> 3.33% (2/60), 20-39 -> 0.00%
  (0/1618), 40-59 -> 0.52% (7/1340), 60-79 -> 0.10%, 80+ -> 0.14%. Noise.
- `shred_detected`: True 0.18% vs False 0.17% — no difference.
- `dev_sold_within_60s`: True 0.12% vs False 0.26% — weakly inverted, n too small.
- `s0_bundle_share_pct` 60+ -> 0.52% vs <10 -> 0.08%: almost certainly the
  "born near-full" bundle artifact seen live (pre-filled curves graduate
  mechanically), not an actionable signal.
- `s0_unique_buyers`: graduates median 2.0 vs non-graduates 0.0 — directionally
  real but the absolute numbers are tiny; not a filter.

## Finding F11 — tweet fields are INVERSELY associated with graduation (key negative)

`tweet_status` distribution and graduate rates in-window:

| tweet_status | n | graduated | rate |
|---|---|---|---|
| NONE | 4,539 | 11 | 0.24% |
| FRESH | 1,240 | 1 | 0.08% |
| STALE_RECYCLED | 677 | 1 | 0.16% |
| VIP6_LIVE | 44 | 0 | 0.00% |

Launches WITH a fresh tweet graduate at ~1/3 the rate of launches with no tweet;
VIP6-tagged tweets: 0 of 44. This kills the "good tweet -> winner" hypothesis in
the fresh window and independently corroborates the postmortem finding that in
measured call groups the price had already risen a median 17% before the post and
"followers were the exit" [18]. Social-presence fields should be treated as
negative/neutral filters at best, never as buy triggers.

## Finding F12 — "reached 2x" is not graduation-specific

Graduates' median `max_return_x` is 1.99x, but 209 non-graduates also reached
>=2x (3.5% of all non-graduates) and 2 reached >=5x. A 2x target inside the
launch window is achievable without graduation, so 2x-based labels overstate
"success" relative to graduation.

## Finding F13 — the market structure numbers (vendor census, in-window)

Instant dead pools (<=1 swap): 15.92% of all launches; dev <60s dumps: 52.5%;
clean launches in our sample: 4.3%; dead_pool flag: 22.2% [2]. More than half of
all fresh launches are dev-dumped within 60 seconds — the base rate of hostility
is extreme and consistent across every window measured so far.

## Vendor backtest claim (self-reported, EXCLUDED from our evidence)

The README reports a causal backtest of 19 common pump.fun strategies across
319,397 pools with 500-1500ms latency, constant-product slippage, 2% round-trip
fees and 0.002 SOL tips: 18 of 19 lost money; the single positive was their paid
"SolNook Pre-Trade Gate" (VIP-tweet feed + gate endpoint) flipping blind VIP-tweet
sniping from -12.96 SOL to +1.08 SOL (PF 4.13) [2]. This is the dataset vendor's
own marketing claim for their $9/$19-mo product, not independent evidence, and it
partially contradicts F11 (their gate is a pre-trade filter on VIP tweets, not a
launch-tweet presence signal). Do not cite +1.08 SOL as an edge; if ever tested,
reproduce it from raw data first.

## Caveats

- 13 graduate positives total: every bucket-level number above is directional.
- 500-pool/day samples are stratified, not census; rates match the vendor census
  (F9), so the sample appears representative.
- `graduated` definition in this dataset is not documented beyond the column
  name; F9's reconciliation with pumpdata.fun is inferred, not confirmed.
- Window ends 2026-12-08; regime may shift.

## What this changes

The fresh unbiased window CONFIRMS the biased live-data conclusion: there is no
clean launch-time discriminator (features, risk scores, or social presence).
Remaining offensive candidates, in priority order: (1) ~~execution/exit-side
edges from the trade ledger at sub-1-hour horizons~~ — ANSWERED 2026-12-10
(T30/T30b, `sub1h_exit_edge.md`): the trade ledger is empty (6 dry-run rows),
so the curve-state trajectory file was used instead (3,165 usable mints,
~23s polling, 30-min cap); NEGATIVE under robust adjudication — no tradeable
cell survives (F51), and the only robust survivors are survivorship-biased
progress-exit cells that collapse when made tradeable (F52); (2) ~~the
tweet-CONTENT join now
that fxtwitter/syndication are verified (content quality, not presence)~~ —
ANSWERED 2026-12-10 (T28b, `tweet_factory.md`): NEGATIVE at the content level —
no fetched content feature passes a pre-registered flag rule at n=455/4
graduates; only adequate-n observation is capital inflow (graduation flat);
(3) ~~streppy tx-level data for Nov 7-17 for pre-open buy detection
(`post_complete_buy_event`)~~ — BLOCKED 2026-12-10: the HF dataset is now
`gated: manual` (every file URL returns 401 "You must have access to it and be
authenticated"; [54]); credential-gated sources are excluded per repo policy —
recon artifact `Datasets/t28_streppy_recon.py`. ~~Candidate (1) is the only
remaining offensive route~~ — ALL OFFENSIVE ROUTES NOW CLOSED (T30/T30b,
2026-12-10): see `sub1h_exit_edge.md` F51-F53. Remaining program value is
identification-only signals plus the capture-infrastructure fixes F53 calls
out (tracker field audit, trade-level fills, launch-moment capture).

## Sources

[2] https://huggingface.co/datasets/fengwbd/solana-pumpfun-unbiased-ticks
[18] https://github.com/HunterParass/memecoin-bot-postmortem
[27] https://pumpdata.fun/stats.json
[54] https://huggingface.co/api/datasets/streppy/solana-pump-open
