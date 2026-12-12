# Research Sources & Methods Inventory

Date compiled: 2026-12-08. Purpose: catalogue every research route gathered for the
memecoin edge search, with verification status. Rules applied throughout: free and
self-serve only (no paid tiers, no credentials we must ask the user for), recency
preferred (<=1 month where the signal is regime-sensitive), read-only, and every
claim verified by direct fetch where possible.

Verification legend: VERIFIED = fetched/parsed/downloaded today (2026-12-08) with
tool output. LEAD = seen in search results or READMEs, not yet independently
confirmed. EXCLUDED = paid or credential-gated, deliberately not pursued.

## A. Bulk historical datasets (free, downloadable)

### A1. streppy/solana-pump-open — was VERIFIED 2026-12-08; GATED (401) since 2026-12-09, now EXCLUDED
STATUS UPDATE 2026-12-10: the dataset flipped to `gated: "manual"` on the HF API
[54]. Every file URL (`daily/dt=.../...parquet` via resolve) now returns HTTP 401
with "Access to dataset streppy/solana-pump-open is restricted. You must have
access to it and be authenticated to access it." The listing/description is still
public and still says "Public, zero-token ... decoded Parquet data" [54] — the
vendor description and the gating flag contradict each other; trust the 401.
Recon artifact: `Datasets/t28_streppy_recon.py` (2026-12-09). Excluded per the
credential-gating rule (no account, no request for manual access — the data's
Nov 7-17 window is also now out of the <=1-month rule). The verified schema
notes below are kept for the record only.
MIT-licensed daily partitions of decoded pump.fun + PumpSwap on-chain activity,
2026-09-01 to 2026-11-17 (47 complete UTC days plus anchor epochs), served as
Parquet under `daily/dt=YYYY-MM-DD/` and readable over plain HTTP with DuckDB
(no download, no auth): tables include `blocks.parquet` (full slot chain),
`tx_meta.parquet` (1:1 per tx: fee, CU limit/price/consumed, Jito tip,
`is_pumpswap`, `is_pumpfun`), `sol_transfers.parquet`, and per-pool event
tables `pumpswap/ev-buy_event`, `ev-sell_event`, plus ix-level tables [1].
The README documents four traps we must respect: failed pump.fun-only txs are
absent from `tx_meta` (scanned `include_failed=false`) so failure rates from it
undercount toward ~0%; SIMD-0385 V1 txs store CU limit/priority fee in
`message.transactionConfig` so `compute_unit_limit`/`compute_unit_price` are NULL
for ~41.7% of rows on 2026-11-19 (compute total priority fee as
`fee - 5000 * num_required_signatures`); `ev-buy_event` swaps the meaning of
`quote_amount_in` vs `user_quote_amount_in` by `ix_name` (verified across 32.15M
rows, zero exceptions; `ev-sell_event` does not swap); `virtual_quote_reserves`
is a signed i128 stored as VARCHAR and the pricing reserve is
`pool_quote_token_reserves + virtual_quote_reserves` [1].
Coverage note: its tail (Nov 7-17) sits inside the <=1-month rule window; the
rest is out-of-window background.

### A2. fengwbd/solana-pumpfun-unbiased-ticks — VERIFIED, freshest per-launch features
CC-BY-4.0 free daily SAMPLE files, 12 days: 2026-11-26 to 2026-12-07, ~120 KB
each, 500 rows x 38 columns per day (one sample day parsed today) [2][12].
Schema is the richest fresh-window feature set found anywhere: `create_slot`,
`s0_end_price`/`s1_end_price`/`max_price`/`last_price`, `max_return_x`,
`total_swaps`, `shred_detected`/`shred_lead_ms`, `s0_buy_count`,
`s0_unique_buyers`, `s0_bundle_share_pct`, `s0_price_impact_pct`,
`dev_prior_launches`, `dev_dump_60s_rate_pct`, `dev_sold_within_60s`,
`dev_first_sell_ms`, **`tweet_status`/`tweet_author`/`tweet_age_sec`/
`has_tw_vip6`** (the social fields our live capture has never had), `graduated`,
`dead_pool`, `clean_launch`, `risk_score`, `risk_level` [2].
Caveat: ~500 rows/day is a SAMPLE; the repo also ships `case_study_vip_gate.md`,
suggesting the full unbiased archive is gated/paid. The sample alone is directly
usable for the <=1-month rule.

### A3. Smurfetc/solana-memecoin-calls — VERIFIED, fresh call outcomes
CC0-style public calls file `calls.jsonl`, downloaded today: 14,746 records,
range 2026-06-30T13:24:43Z to 2026-12-07T02:01:55Z, keys `mc, mint, peak, sym,
t, tg, utc`; median entry `mc` 12,223; median `peak` 1.58x; 5,272 calls (35.8%)
reached peak >= 2x [3][25]. Copy saved to
`~/Documents/AI WORK/Datasets/research_scan_20261208/smugcalls.jsonl`.
Semantics of `peak` (post-call peak multiple from entry) and `tg` are UNVERIFIED
— confirm before use as labels. Its site publishes a graduation tracker:
1.82% of pump.fun launches graduated within 24h over the last 30 days
(15,532 of 854,802), from an 825,123-launch study, page modified 2026-12-08 [28].
Related Zenodo record: 4,356 calls with entry market cap and post-call peak [39].

### A4. Diogenesprofesor/memecoins-solana — ansem_intel small tables PULLED + tested (T29); rest not pulled
Spanish-language catalogue, ~65M rows: `ansem_intel/` wallet catalogue late Aug
2026 (19 tables, ~58M rows: who enters/exits each token, who dumps price, mules,
distributors, bundles, plus `kol_clasificado` KOL wallet classification);
`memeseasson/` Mar-Jul 2026 (18 tables, ~5.8M rows, 2.2M contract price curves,
group-call outcomes, dev/wallet clinic); `legacy/` Jun-Jul 2026 (4 tables, ~1.7M
rows: pump.fun contract endings, featured wallets); `loki_memoria/` (3 tables,
~7.2M rows: sell-hits and bands); `archivo_umbrella/` Feb-Mar 2026 (per-token
txs, holders archives, snipers, bundlers, detected rugs with creators, ~150,000
contracts) [4]. Its README is honest that no edge survived costs after fees.
Part of the data is Robinhood Chain (filter via the `cadena` column). Only the
ansem_intel KOL tables are near the <=1-month rule; the rest is background.
STATUS UPDATE 2026-12-10 (T29): the 8 small ansem_intel tables (~70 MB:
kol_clasificado, reputacion, repartidor, forense, wallet, sombra, token,
plataforma_ca) were pulled and joined against the fresh-window Dec 6-9 launch
creators — route INFEASIBLE: 3.4% creator coverage (71/2,101), zero mint-level
overlap, no outcome separation for dirty-flag creators (creator_reputation.md
F49). The KOL/wallet-reputation layer is closed for fresh windows; F18's
in-window creator-volume feature replicated flag-passing instead (F50). The
large tables (bundle_edge ~2.7 GB, snapshot ~1 GB, tx_vivo ~215 MB, venta
~317 MB) and memeseasson/legacy/loki_memoria/archivo_umbrella remain unpulled.

### A5. Other HF datasets — VERIFIED listings, contents unexplored
- Agnuxo/memecoins-causal-source-archive-20261109: Apache-2.0 causal source
  audit of memecoins, negative-results, corrected CPU notebook registered with
  the official organiser bot, passed trial and all three look-ahead cuts [5].
- Nyamanteikq/solana-memecoin-risk-snapshot: CC-BY-4.0, `solcheck.py` risk
  snapshot built on rugcheck + dexscreener [6].
- pumpdatafun/pump-fun-trades-sample: single-day (2026-10-15) trade sample of a
  commercial product [7].
- loopholetape/pumpfun-launches: 8,083,204 rows 2026-08-31 to 2026-11-16 but the
  repo is gated (`gated: auto`, resolve returns 401/139 B) — terminal for direct
  download; the free JSON API remains usable (see C5) [8][41].
- jalvart/solana-tick-level-trade-data-free-sample (2026-10-25) [9];
  noah-miller/pumpswap-fee-schedule-2026 (2026-12-01, fee table for cost
  realism) [10]; DataStore/pumpswap-amm-historical-data-sample (2026-09-11) [11].
- HYUKI5/Slinky21__Pumpfun_Memecoin_Corpus: mirror of the corpus we already own
  on disk (identical filenames, different owner). Relationship CONFIRMED 2026-12-10:
  the mirror's HF API carries the tag `source_datasets:Slinky21/Pumpfun_Memecoin_Corpus`,
  so the canonical repo is Slinky21/Pumpfun_Memecoin_Corpus [53]; licence obligations
  and the required citation live in `research/dataset_attributions.md` [13].

### A6. Kaggle danmina/solana-pump-fun-launches-and-price-trajectories — LEAD
1,393,386 tokens, 1,216,379 price series, 55,715 AI verdicts, daily exports
since Sep 8. Requires a Kaggle account (browser login) — not self-serve for us;
user-side option only [31].

## B. Academic records (methodology + benchmarks)

Zenodo search `pump.fun` sorted by recency, all fetched via API today:
- RED-PUMP-2026 Missed-Graduations Check: 2,000 TIMEOUT-labelled tokens
  (2026-11-27) [32].
- Memecoins, Perpetual Futures and Prediction Markets Against Casino Odds
  (2026-11-28) [33].
- pump.fun On-Chain Trading Dataset for Pump-and-Dump Detection, April-May 2026
  (2026-10-27) [34].
- Look-Ahead Bias in On-Chain Memecoin Backtests: Seven Failure Modes
  (2026-10-18) — must-read before any backtest we build [35].
- Selling Second: How Pre-Executing a Large Holder's Sale Changes Exit (2026-10-13) [36].
- How Bonding-Curve Design Shapes Early Token Price Behavior (2026-09-30) [37].
- Alpha Without Access: Execution Constraints in a Bonding-Curve Market
  (2026-08-26) — directly relevant to our sniper feasibility question [38].
- SmugCalls: 4,356 Solana memecoin calls (2026-08-17) [39].
- RED-PUMP-2026 v1 (Zenodo 20633486): the 860,213-launch set already on disk
  (May 8 - Jun 10, out of window) [40].

arXiv 2608.20271 "Catching the Rug: Early Prediction of Fraudulent Memecoins on
Solana via Machine Learning" (Higher School of Economics Moscow, 2026-08-20):
dataset of 6.4 million tokens over 7 months; argues Solana rug pulls are driven
by liquidity manipulation and social dynamics rather than contract backdoors;
evaluates cross-platform generalization PumpFun to Raydium and reports
multi-source fusion mitigates domain shift. Abstract VERIFIED today; full text
not yet read [14]. "MemeTrans" (high-risk launch dataset, pump.fun Dec 2024 -
Mar 2025) surfaced in search but the arXiv API query returned nothing — LEAD
only, and out of window regardless [unverified].

## C. Live / real-time sources (keyless)

### C1. PumpPortal WebSocket — IN USE
`wss://pumpportal.fun/api/data`, `subscribeNewToken` / `subscribeMigration`,
keyless, ~1-5 s latency; payload keys `mint,name,symbol,uri,txType:create`.
Powers pumpfun_scanner, launch_tracker, social_capture.

### C2. DexScreener — IN USE (dashboard)
Three free `latest` feeds (token-profiles, token-boosts/latest,
token-boosts/top) plus per-mint resolution `/latest/dex/tokens/{mint}`. No
timestamps in the feeds; recency derived from `pairCreatedAt`. Third-party
comparisons report 300 req/min on pair/token endpoints and 60 on profiles —
LEAD, limits unpublished by DexScreener [unverified].

### C3. GeckoTerminal API — VERIFIED TODAY, new candidate feed
`https://api.geckoterminal.com/api/v2/` works keyless; today's test resolved the
GitShip/SHIP mint to its SHIP/SOL pool with live prices [42]. Third-party
comparison reports 30 calls/min (1,800/hr) — LEAD. Used as mint validation in
the nikolan17 pipeline [17]. Candidate second live feed for the scanner tab.

### C4. pumpdata.fun/stats.json — VERIFIED, free daily aggregates
Fetched today: rolling UTC-day JSON (day 2026-12-07, source: recorder):
43,184 launched; 762 graduated (1.76%); 11,326,171 trades; volume 3.44M SOL
($209M); 57.77% of traders down; median 4.6 min to graduate; 174 instant and 65
same-second graduations; 24 hourly buckets; top winners/exits/losers; fastest
graduations [27]. Aggregate-only (no per-token rows), but an independent,
denominator-stated daily benchmark. Whether past days are retrievable is
UNVERIFIED.

### C5. loopholetape.com free JSON — VERIFIED previously, aggregate only
Free routes: `/v1/stats/pumpfun`, `/v1/graduations/public`, `/token/MINT`,
`/v1/token_check`, OpenAPI spec; free key = 500 requests/day; per-token Parquet
needs x402 9 USDC (EXCLUDED) [41][8].

### C6. Official pump.fun Developer API — LEAD, application-gated
docs.pump.fun fetched today (200, 29 KB, "Developer API | pump.fun API"):
profiles, follow graph, callouts, leaderboards, wallet positions; keyed per
organization, described as free for approved teams — requires an application, so
not self-serve today [26].

### C7. Tweet content routes — BOTH VERIFIED TODAY (2026-12-08)
`api.fxtwitter.com/status/<id>` returned HTTP 200 with the FULL tweet text for
id 2130019202685657235 (user flikeroo, the RECAP launch tweet our own
social_capture recorded) — keyless tweet-content access CONFIRMED [29]. The X
syndication endpoint (`cdn.syndication.twimg.com/tweet-result?id=<id>&token=<b36>`,
token = base-36 of `floor(id/1e15 * pi)`) returned the same tweet as full JSON
(keys include `text`, `user`, `entities`, `mediaDetails`, `created_at`,
`favorite_count`, `conversation_count`) — second independent keyless route
CONFIRMED [unverified: endpoint URL not in ledger; test output inline this
session]. oEmbed (`publish.twitter.com/oembed`) returns limited HTML embeds [30].
Full X API is pay-per-use (~$0.005/post since 2026-02) — EXCLUDED [unverified].
This closes the social->outcome join question: every tweet URL in
`social_metadata.jsonl` can now be resolved to content without credentials.

### C8. Telegram public channel previews — VERIFIED for real channels
`https://t.me/s/<channel>` with `-L` + browser UA returned HTTP 200, 99 KB, 20
message widgets for `whale_alert` today. The earlier 302/0-byte result was
because `ducati3x` is a USER, not a channel (contact page) — the method itself
works, matching the nikolan17 pipeline's usage [17][unverified: whale_alert test
output inline this session].

### C9. j7tracker — EXCLUDED (credentials)
Auth is a JWT session token plus encrypted wallet key; per the standing rule we
do not ask the user to paste credentials into chat.

## D. Tools & code references (no data, but reusable methods)

- nikolan17/pumpfun-call-analyzer: daily GitHub Action grading Telegram
  pump.fun calls from entry market cap; `scan_telegram.py` (public `t.me/s/`
  preview keyless or telethon), `pull_calls.py` (OHLCV merge across
  bonding-curve to migrated Raydium/PumpSwap pools with GeckoTerminal
  validation, fixed 1e9 supply), Streamlit dashboard [17].
- HunterParass/memecoin-bot-postmortem: FINAL_VERDICT after ~4,500 filter/exit/
  timing variants and >100 pre-registered studies: nothing beat holding after
  costs; a BOOST rule (buy near graduation) averaged ~-5%/trade; in the measured
  call groups the price had already risen a median 17% before the post —
  "followers were the exit"; outcomes from Oct 17 2026 held back for locked
  tests; methodology (pre-registration, frozen fits, block bootstrap, blinding)
  is worth copying even though the result is negative [18].
- Redmdis/kage (kagesol.com): live terminal with new/graduating/graduated/
  trending columns, risk badges (top-10 holder share, dev share, insiders,
  RugCheck flags), Jupiter routing, 0.75% platform fee — a feature reference for
  what a memecoin desk screen should show [19].
- meex-works/assay: curation scoring for pump.fun coins "from the first second":
  social presence, authenticity, mindshare; repo is 12.9 MB but the bulk is
  tutorial media (verified via git tree: 132 files, mostly .mp4) — no dataset [20].
- no-limit-nodes/pumpfun-api: claims a free self-hosted pump.fun API (price,
  market cap, bonding curve progress); 0 stars, empty README — UNVERIFIED [21].
- openpumptrade/trenchkit: Solana/pump.fun JS building blocks (claims, buys,
  burns, airdrops, holder snapshots) [22].
- comedevalk-cyber/agent-trade: French research + backtests on Solana memecoins
  (collection, rug detection, strategies) [23].
- gv211432/memecoin-data: REST API aggregating DexScreener, CoinGecko,
  CryptoCompare, GeckoTerminal, DeFi Llama, Bitquery; no auth for basic usage [15].
- KoinPedia/solana-meme-desk: Birdeye scanner + RugCheck keyless safety scoring +
  15m momentum, paper-mode default — a safety-scoring reference [16].
- BankkRoll/pumpfun-apis: API list/lead index [24].
- SolNook explorer (HF Space `fengwbd/solnook-pumpfun-explorer`) and
  sol.ainook.app (paid archive) — exploration reference for the A2 dataset [2][12].
- Profesor Diogenes YouTube playlist + `bots-solana` GitHub code, referenced by
  the A4 dataset README [4].

## E. Paid / blocked (EXCLUDED, with reason)

loopholetape per-token Parquet (9 USDC x402); pumpdata.fun archives ($5/day,
$100/month, $600 for 6-12 months); Bitquery (from $300); SolNook full unbiased
archive (gated); X API (pay-per-use); j7tracker (JWT + wallet key); Kaggle
dataset (account login); streppy/solana-pump-open (gated=manual since 2026-12-09,
all file URLs 401 [54] — was free and verified 2026-12-08, see A1). All excluded
by the free/self-serve rule.

## F. Prioritized action list

1. BLOCKED 2026-12-10: Query streppy daily partitions over HTTP with DuckDB for
   the Nov 7-17 window — dataset is now gated=manual (401 on all file URLs [54]);
   window is out of the <=1-month rule anyway. Original plan kept in A1 for the
   record [1].
2. Join Smurfetc calls (fresh tail to 2026-12-07) against our live outcomes and
   the streppy window: call -> peak -> drawdown at our measurable horizons [3].
3. Parse all 12 fengwbd sample days: test whether `risk_score`,
   `dev_dump_60s_rate_pct`, `s0_bundle_share_pct` and the `tweet_*` fields
   separate graduates from dead pools inside the <=1-month window [2].
4. DONE today: fxtwitter + syndication content routes VERIFIED. Next: wire
   tweet-id extraction from `social_capture.py` output into a content fetcher
   (closes the social->outcome join that has been 0 all along) [29].
5. Add pumpdata.fun/stats.json as a daily regime benchmark when daemons run [27].
6. Read Zenodo look-ahead-bias [35] and alpha-without-access [38] BEFORE building
   any backtest on the new data.
7. DONE 2026-12-10 (T29): ansem_intel small tables pulled and joined vs fresh
   Dec 6-9 creators — route INFEASIBLE (3.4% coverage, no discrimination;
   creator_reputation.md F49/F50) [4].
8. Evaluate GeckoTerminal as the scanner tab's second live feed (verified keyless
   today, 30/min reported) [42][17].

## G. Freshness scoreboard (<=1-month rule, window 2026-11-07 to 2026-12-08)

| Source | Per-token? | Window | In-window? |
|---|---|---|---|
| fengwbd ticks sample [2] | yes, 38 cols | Nov 26 - Dec 7 | YES (freshest) |
| Smurfetc calls [3] | yes, call-level | Jun 30 - Dec 7 | YES (tail) |
| pumpdata.fun stats [27] | no, aggregates | daily rolling | YES |
| loopholetape JSON [41] | no, aggregates | live | YES |
| DexScreener feeds [C2] | yes, live | real-time | YES |
| GeckoTerminal [42] | yes, live pools | real-time | YES |
| streppy [1] | yes, tx-level | Sep 1 - Nov 17 | GATED since 2026-12-09 (401) [54] |
| memelaunch (on disk) | yes, graduates | Oct 16 - Nov 30 | PARTIAL |
| Diogenesprofesor [4] | yes, wallets | Aug-Oct 2026 | TESTED — route closed (T29, F49) |
| corpus / red_pump (on disk) | yes | May-Jul 2026 | NO (background only) |

Bottom line: no free per-token dataset fully covers 2026-12-01 to 2026-12-08 at
scale; the freshest per-token sources are the fengwbd sample (features + tweets)
and the Smurfetc call tail (outcomes), with live feeds (PumpPortal, DexScreener,
GeckoTerminal) covering the last 24h in real time.

## Sources

[1] https://huggingface.co/datasets/streppy/solana-pump-open
[2] https://huggingface.co/datasets/fengwbd/solana-pumpfun-unbiased-ticks
[3] https://huggingface.co/datasets/Smurfetc/solana-memecoin-calls
[4] https://huggingface.co/datasets/Diogenesprofesor/memecoins-solana
[5] https://huggingface.co/datasets/Agnuxo/memecoins-causal-source-archive-20261109
[6] https://huggingface.co/datasets/Nyamanteikq/solana-memecoin-risk-snapshot
[7] https://huggingface.co/datasets/pumpdatafun/pump-fun-trades-sample
[8] https://huggingface.co/datasets/loopholetape/pumpfun-launches
[9] https://huggingface.co/datasets/jalvart/solana-tick-level-trade-data-free-sample
[10] https://huggingface.co/datasets/noah-miller/pumpswap-fee-schedule-2026
[11] https://huggingface.co/datasets/DataStore/pumpswap-amm-historical-data-sample
[12] https://huggingface.co/datasets/SolNook/solana-pumpfun-unbiased-ticks
[13] https://huggingface.co/datasets/HYUKI5/Slinky21__Pumpfun_Memecoin_Corpus
[14] https://arxiv.org/abs/2608.20271
[15] https://github.com/gv211432/memecoin-data
[16] https://github.com/KoinPedia/solana-meme-desk
[17] https://github.com/nikolan17/pumpfun-call-analyzer
[18] https://github.com/HunterParass/memecoin-bot-postmortem
[19] https://github.com/Redmdis/kage
[20] https://github.com/meex-works/assay
[21] https://github.com/no-limit-nodes/pumpfun-api
[22] https://github.com/openpumptrade/trenchkit
[23] https://github.com/comedevalk-cyber/agent-trade
[24] https://github.com/BankkRoll/pumpfun-apis
[25] https://github.com/Smurfetc/solana-memecoin-calls-dataset
[26] https://docs.pump.fun
[27] https://pumpdata.fun/stats.json
[28] https://smugcalls.com/pumpfun-graduation-rate.html
[29] https://api.fxtwitter.com
[30] https://publish.twitter.com/oembed
[31] https://www.kaggle.com/datasets/danmina/solana-pump-fun-launches-and-price-trajectories
[32] https://zenodo.org/records/24601098
[33] https://zenodo.org/records/24626515
[34] https://zenodo.org/records/23696223
[35] https://zenodo.org/records/23452786
[36] https://zenodo.org/records/23338649
[37] https://zenodo.org/records/23084152
[38] https://zenodo.org/records/22110674
[39] https://zenodo.org/records/21983722
[40] https://zenodo.org/records/20633486
[41] https://loopholetape.com
[42] https://api.geckoterminal.com/api/v2

[43] https://www.youtube.com/watch?v=snLPN-KKHrg
[44] https://www.youtube.com/watch?v=_JshJ1g4ibg
[45] https://www.youtube.com/watch?v=XKrDD5CG2ao
[46] https://www.youtube.com/watch?v=CNx4I-ySEp4
[47] https://www.youtube.com/watch?v=Uh777mcVd3Y
[48] https://www.youtube.com/watch?v=gi-qv-Q19d8
[49] https://www.youtube.com/watch?v=Q0gu9yH2O0s
[50] https://www.youtube.com/watch?v=SMq_68sHoEQ
[51] https://pump.fun/docs/mayhem-mode
[52] https://pump.fun/docs/mayhem-mode-disclaimer
[53] https://huggingface.co/datasets/Slinky21/Pumpfun_Memecoin_Corpus
[54] https://huggingface.co/api/datasets/streppy/solana-pump-open
[55] https://www.youtube.com/watch?v=BrUcHYAXo3U (@climber.Crypto, "how us teenagers make $50k/month by creating crypto memecoins" — dev-side playbook; content analysis only, see research/dev_side_playbook.md)
[56] https://www.youtube.com/watch?v=uyer_2gFYzo (Tyrelle Anderson-Brown, "How I Use Grok ai to Trade Memecoins in 2026 (GrokBot Setup)", 2026-10-15 — agentic trading/smart-money/shill tooling setup; content analysis only, see research/dev_side_playbook.md UPDATE 2026-12-12)
[57] https://www.youtube.com/watch?v=fKYKqqZU4tM (Drei Flips, "How do you actually find good coins? (Memecoin narratives)", 2026-08-21 — retail narrative taxonomy; content analysis only, see research/market_psychology.md §8)
[58] https://arxiv.org/abs/2609.10246 (Szwajcok, Tsuchiya, Liu, Soska, Payer, Christin — "Meme Coin Factories: Uncovering Large-Scale Manipulations on pump.fun", CCS 2026. 15.2M-coin / 2-year academic manipulation study: wash-trade → graduation 2.0% vs 0.90% (500+ wash trades 9.64%); copycat original 9.2% vs copycat 0.86%; top-1% creator clusters = 58.6% of all coins; first coin in a community graduates far above subsequent. External corroboration of F21/F50/F58/F63. Replicated against the [53] Slinky21 corpus in hf_corpus_replicate.py → research/external_corpus_log.md)

## Source-sweep addendum (2026-12-12, all-hands info gathering)

- **[54] streppy/solana-pump-open — EXCLUDED (§8, credential-gated).** Event-level raw
  pump.fun + PumpSwap parquet (Aug 31 – Nov 22 2026, MIT, would have covered the
  post-block0 regime + creator-fee/cashback events), but the files are **gated: HTTP 401
  "must be authenticated."** AGENTS.md §8 excludes credential-gated sources, so the
  dev-side creator-fee/cashback economy is **not extractable from free data.** Metadata
  is public; payloads are not.
- **Mint/freeze-authority rug check is non-discriminating on pump.fun.** Sampled live
  mints (mainnet-beta getAccountInfo, keyless): mintAuthority=None, freezeAuthority=None
  on all — pump.fun renounces both at creation. The scanner's "primary rug signal"
  (pumpfun_scanner.py:196-211, active mint authority) therefore never fires on legitimate
  pump.fun launches; it is a harmless safety net, not a pump.fun discriminator. Real
  pump.fun rug risk is economic (dev concentration, creator history, flow) — exactly what
  R4 capture / F58 / the sustained profile target.
- **RugCheck API (api.rugcheck.xyz/v1/tokens/{mint}/report) — free, keyless (HTTP 200),
  available but NOT integrated.** Exposes score, rugged, creatorTokens, topHolders,
  insiderNetworks / graphInsidersDetected, launchpad, deployPlatform, totalHolders,
  liquidity. The insider-network detection is the only dimension we don't already capture;
  it is third-party proprietary, rate-limited per mint, and largely redundant with our
  economic signals. Logged as an optional cross-check source, not wired in (keeps the
  scanner dependency-light and §8-clean).
- **[53] Slinky21 corpus — MINED** (798,430 launches): T25-CLOSE, F58-EXT, R4-REFINE,
  SUSTAINED-PROFILE → research/external_corpus_log.md, hf_corpus_replicate.py.
- Net: the free/self-serve source surface is now exhausted for launch-buying research.
  The only richer source (event-level creator-fee/cashback) is gated and excluded. The
  −EV verdict stands, externally corroborated; no new monetizable angle is reachable
  under §8.

**Axiom pro-trader "Edge" tab (2026-12-12, requested follow-up).**
- **[59] Axiom "Most Profitable Wallets" leaderboard** (recovered via search extraction of
  the public Dune mirror `dune.com/tobirama/wallet-list-dashboard`, Sep–Oct 2026; live
  axiom.trade + Dune are Cloudflare-blocked to the automated browser). 21-wallet slice,
  Net PnL $941–$7,752. Computed breakdown: **38% of wallets = 56% of profit are
  allocation/insider dumps** (median buy cost basis $21 vs $1,915 sold, ~100% margin, often
  1–2 trades); the one clear high-turnover "real trader" nets **8.1% margin** on $11.6k
  volume / 101 trades; the rest are PnL-selected "balanced" winners (survivorship bias).
  Axiom "Edge" = Profit Factor (gain÷loss; <0.9 paying for action, >1.25 has edge) + Win
  Rate + PnL — but for zero-cost-basis insiders the metric is ≈∞ and measures *access*, not
  tradable skill. **Copying a "high-edge" wallet is a trap** (you can't replicate a $0
  basis). Reinforces the −EV verdict; no reproducible edge to copy. Full analysis:
  `research/axiom_pro_traders.md`.
