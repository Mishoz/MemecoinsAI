# Early-Window Trade Microstructure — Findings F21–F24

**Source discipline:** this analysis uses ONLY the project's own on-disk data
(`~/Documents/AI WORK/Datasets/pumpfun_corpus/`, 798,430 tokens, 2026-06-05 →
2026-07-16). No external sources; nothing added to the citations ledger.
Read-only dataset analysis. Scripts: `Datasets/corpus_early_signals.py`,
`Datasets/snapshot_microstructure.py`.

Baseline graduation rate in this corpus: **5,689 / 798,430 = 0.713%**.

---

## F21 — Early net flow is a very strong GRADUATION identifier (not yet a profit edge)

From `snapshots.parquet` (26.9M pre-aggregated rows), 60s buckets within
0–300s after `detected_at`, joined to outcome labels (763,041 tokens with a
window; 0.512% graduate in-window). Graduation rate by **early net flow
(buy − sell SOL, first 5 min)**:

| early net flow | n | grads | rate | lift |
|---|---|---|---|---|
| negative | 458,068 | 1,081 | 0.236% | 0.46× |
| 0–5 SOL | 297,335 | 1,786 | 0.601% | 1.17× |
| 5–20 SOL | 5,721 | 335 | 5.856% | 11.4× |
| **20–60 SOL** | **1,791** | **603** | **33.67%** | **65.8×** |
| 60+ SOL | 126 | 100 | 79.37% | 155× |

Medians (graduated vs not): early_buy_sol 8.67 vs 0.035 (≈250×), early_trades
177 vs 4 (≈44×), max_unique_wallets 9 vs 2.

**Max unique wallets (first 5 min)** is a cleaner *organic* signal: <5 → 0.19%
(0.37×); 40–99 → 1.71% (3.34×); **100+ → 5.70% (11.1×, n=8,371)**.

**Avg buy pressure** is non-monotonic: peaks at 0.6–0.8 → 2.22% (4.34×);
**extreme >0.8 drops to 0.50%** (one-sided = pump/dump or insider manipulation).

## F22 — Creator rug-history is a clean large-sample filter

From `tokens.parquet`: **creator_past_rugs = 0 → 1.212% graduation (1.70×)**;
1–2 rugs → 0.570%; 3–5 → 0.552%; 6+ → 0.581%. Leak-free (prior history) and
independently confirms the creator-reputation dimension (F18–F20) using rug
history rather than launch count.

## F23 — Holder concentration is an INSIDER-PREFILL identifier, inverted

`initial_top10_pct_corrected`: **>50% → 1.044% (1.46×)** while **<10% → 0.006%
(essentially never graduates)**. Counterintuitive until you realize concentrated
tokens graduate because insiders/bundlers pre-fill the curve. This is
identification of insider control, **not** a buy signal.

## F24 — DECISIVE: the early-window signal is NOT a profitable entry edge

Buying the net≥20-SOL cohort at the 5-minute mark and measuring
`price_close` returns (bucket-range alignment, n=1,486):

| percentile | 5→10m return |
|---|---|
| p10 | −86.3% |
| p25 | −69.8% |
| **p50 (median)** | **−5.9%** |
| p75 | +12.2% |
| p90 | +43.6% |

**The median buyer loses.** Only the top tail profits, and the early-window
signals identify *graduation*, not *profit*, so they do not pick the winners.

Corroborating: a sample graduated token crashed −91% within ~7 min of its
5-min mark, then froze at 0 trades forever — consistent with
`profit_check.py` (10/11 graduates down 92–95% post-graduation) and the
earlier momentum results (buy@1m −25.1%, @5m −51.8%, @10m −69.7%).

---

## Honest conclusion

The market's early-window structure is a **strong identification signal and a
reliable DEFENSIVE filter, but not an offensive entry edge**:

- **Defensive (works):** avoid tokens with negative early net flow (0.24%
  graduate), <5 unique wallets (0.19%), or extreme buy pressure >0.8 (0.50%).
  Prefer creators with 0 past rugs (1.70×).
- **Offensive (does not work):** buying high-net-flow / high-wallet tokens at
  any early point has a **negative median return**; graduates dump post-graduation.
  The profitable tail is a lottery that the identification signals cannot
  pre-select.

This is the **sixth** independent test confirming no offensive buy-side edge in
this data (after launch-time features, tweet presence, momentum @1/5/10/30m,
post-graduation entry, and positive-creator-reputation walk-forward). The
consistent pattern across all of them: **insiders and bundlers capture the
upside; retail buyers are the exit liquidity.**

## Caveats
- `entry_price_1m_usd` / `entry_price_30s_usd` are NULL for ~93% of tokens;
  `launch_snipe_delta_sol` is ~always <0.1 or missing — those columns are
  unusable and were not quoted.
- Dead tokens carry forward a frozen `price_close` (0 trades), which flattens
  returns; the net≥20 cohort percentiles above are the meaningful numbers.
- Exact-offset (300/600/1800s) matching is fragile; bucket-RANGE alignment was
  used for the profitability percentiles.
- Window is 2026-06-05 → 2026-07-16; regime may differ from the live window.