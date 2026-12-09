# red_pump launch-time social presence (F25–F27)

**Sources:** internal dataset only (`red_pump/reconstructed_mint_observation_windows_v1.parquet`).
No external sources; nothing added to the citations ledger. Analysis scripts are read-only
(`Datasets/redpump_probe.py`, `redpump_social.py`, `redpump_probe2.py`, `redpump_dev_confirm.py`).

> **Regime caveat.** This dataset's launch window is **2026-05-08 → 2026-06-10 UTC**, i.e. ~6
> months before the current date and **outside the user's "≤1 month" freshness rule**. It is
> historical-regime data: use it for replication/learning, label it whenever quoted, and do not
> treat its absolute rates as current-market rates.

## Dataset

- 860,194 rows = **860,194 distinct mints** (no duplicate rows).
- Graduation rate: **1,651 / 860,194 = 0.192%** (`outcome='GRADUATED'`, `event=1`).
  Much lower than pumpfun_corpus (0.713%) — red_pump is a broader / less-filtered launch
  population (dominated by instant-death coins: `outcome='TIMEOUT'` is 96.66%).
- Built-in **dev / validation split**: 470,441 / 389,753. All lifts below are computed against
  each split's own baseline and reported for **both** splits to check consistency.
- Launch-time social flags: `has_twitter` (63.4%), `has_website` (37.7%), `has_telegram` (2.4%).

## F25 — Launch-time social presence predicts graduation; ABSENCE is the strongest negative

Pooled single-flag lift vs each split's baseline (graduation rate):

| flag | DEV lift | VAL lift | DEV rate | VAL rate | n (approx) |
|---|---|---|---|---|---|
| `has_telegram=True` | **8.32×** | **6.53×** | 1.500% | 1.345% | ~10–11K |
| `has_website=True` | 1.31× | 1.36× | 0.237% | 0.280% | ~140–180K |
| `has_twitter=True` | 1.16× | 1.13× | 0.209% | 0.233% | ~240–306K |

Social-count dose (validation split): `n_social=0` → 0.136%, `1` → 0.218%, `2` → 0.180%,
**`3` → 1.870% (13.7× the zero-social rate)**. The jump is specifically at *all three* socials,
not a clean monotone dose-response.

Bucket view (graduation rate): the **no-socials bucket is the worst** (DEV 0.079% / 0.44×,
VAL 0.136% / 0.66×); `web_only` is the best single-social bucket (DEV 0.362% / 2.01×,
VAL 0.400% / 1.94×).

**Reading:** social presence is a positive graduation marker, and **coin-with-no-socials is the
single most reliable *avoidance* marker** in this dataset. All three lifts are consistent across
the dev and validation splits.

## F26 — The telegram lift is a "well-equipped project" effect, not telegram alone

Telegram cross-tab (validation): `tg + (twitter|website)` → **1.451%** (≈8×); `tg only` →
**0.125%** (no better than baseline). The `tg_only` bucket is small and **inconsistent across
splits** (VAL 0.61× vs DEV 7.44×; n=798 / 1,566, only 1 / 21 graduates) — it is noise.

**Reading:** telegram by itself carries no signal; it works as a **bundle marker** — a creator
who sets up a Telegram *and* a Twitter/website is running a more committed, "serious" launch.
Report this decomposition rather than the raw pooled 6.5–8.3× telegram number.

## F27 — `final_market_cap_sol` is contaminated; do not use it as a success metric

46% of rows (399,821) sit in [29.9, 30.1] SOL and 124,802 are exactly 30.0. Percentiles:
p25 = p50 = 30.0, p75 = 30.2, p90 = 34.79, p99 = 115, max 2,017. The ~30 SOL spike is the
**initial virtual-reserve value of coins that never moved** — the same dead-coin carry-forward
that produced the corpus `+0.00%` artifact. Any "do socials raise market cap?" analysis on this
column is unreliable; the graduation-rate signal (F25/F26) does not depend on it.

## Honest positioning

- This is an **identification / filter** signal, **not a proven profit**. red_pump carries no
  trade-level prices, so a P&L kill-test is not possible on it. Given F24 (graduation ≠ profit)
  and the skilled-early-buyer kill-test (negative), the prior on tradeability is **negative**.
- Most defensible use: an **avoidance filter** (skip coins with zero socials) and a **preference
  tilt** (favor coins with a website / telegram+bundle). It has not cleared the profitability bar.
- Possible follow-up (open, biased): join red_pump mints to pumpfun_corpus trades
  (108,629-mint overlap) to test whether social presence predicts *returns* — but the two
  populations and windows differ, so any join is confounded and would need careful controls.