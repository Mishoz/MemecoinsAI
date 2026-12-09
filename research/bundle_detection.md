# Bundle / factory detection via wallet early-buy reuse (F28–F29)

**Sources:** hypothesis from Orangie's bundle-detection method — insider-wallet guide
[48] ("checking the first TXS on pump fun", bundle = a small wallet cluster repeating across
launches). Measurement is from the project's own corpus (`pumpfun_corpus/trades/`, 33.58M rows,
window **2026-06-05 → 2026-07-14**, historical, outside the ≤1-month freshness rule). Read-only
scripts: `Datasets/bundle_detection.py`, `bundle_strat.py`. No new ledger entries; [48] already
registered.

> **Regime caveat.** Corpus window is ~5 months old; label whenever quoted. Do not treat absolute
> rates as current-market rates.

## Method

"Factory buyer" = a wallet that early-bought (bought within **30 s of launch**) **≥10 distinct
mints** in the corpus. Per mint we count how many of its early buyers are factory wallets, then
compare graduation rates (`tokens.graduated_at IS NOT NULL`). This is the wallet analogue of F17
(tweet-URL reuse across mints = bundler factory). Orangie's claim [48] predicts factory/bundler
activity marks launches with **worse** outcomes.

Population: 3,863,945 distinct (mint, wallet) early-buy pairs; 268,641 distinct early-buyer
wallets; **37,394 factory wallets (≥10 mints)**, of which **5,216 early-bought 100+ mints
(median 208)** — i.e. these are overwhelmingly automated sniping wallets, not humans.

## F28 — The factory hypothesis is REFUTED: high wallet reuse predicts BETTER graduation

Corpus baseline graduation 0.713% (0.868% among mints with ≥1 early buyer).

Graduation by number of factory early buyers:

| factory buyers | n | grads | rate | lift |
|---|---|---|---|---|
| 0 | 17,820 | 118 | 0.662% | 0.93× |
| 1 | 113,449 | 449 | 0.396% | 0.56× |
| 2–4 | 179,624 | 1,390 | 0.774% | 1.09× |
| **5+** | 147,059 | 2,016 | **1.371%** | **1.92×** |

By factory-buyer *fraction* of early buyers (n_early ≥ 3): <5% → 0.111% (0.16×); 5–20% → 0.130%
(0.18×); 20–50% → 0.616% (0.86×); **50%+ → 1.228% (1.72×)**.

The direction is the **opposite** of the bundle-detection claim: more sniping-wallet activity
marks launches that graduate *more*, not less. (The "1 factory" bucket is the lone dip, 0.56×.)

## F29 — The lift survives attention stratification (not just an n_early confounder)

Within each early-buyer-count band, comparing 5+ vs 1–4 factory buyers:

| n_early | 1–4 fac rate | 5+ fac rate | 5+ n | 5+ grads |
|---|---|---|---|---|
| 3–5 | 0.956% | 1.141% | 20,412 | 233 |
| 6–10 | 0.926% | 1.273% | 54,103 | 689 |
| 11–20 | 0.096% | 0.764% | 31,170 | 238 |
| **21+** | 0.147% | **2.069%** | 41,374 | 856 |

The 5+ factory-buyer cell graduates more in **every** band; the gap is largest where attention is
highest (21+ band: 2.069% vs 0.147%). The 0-factory cells in high bands are tiny (n=33–572, 0
grads) and not meaningful. So the effect is **not** purely the `n_early` attention confounder —
bot-heavy launches out-graduate their attention-matched peers with fewer bots.

## Interpretation and honest positioning

- **Orangie's bundle-detection claim [48] does not replicate as a negative filter.** The direct
  wallet-reuse measure finds the reverse association, consistent with the earlier C2 proxy
  ("max prior-early-mint count of an early buyer") which also came out inverted. Two independent
  measures now agree: high early-buyer wallet reuse marks *better*, not worse, launches.
- **These high-reuse wallets are sniping bots / "smart money,"** not harmful bundlers. Their
  presence is best read as *other experienced wallets endorsing the launch* — the same phenomenon
  as the skilled-early-buyer signal (C1), which showed a 5.4×–20× graduation lift.
- **This is identification, not profit — and the prior is strongly negative.** The skilled-buyer
  signal it echoes was kill-tested NEGATIVE (net median −5.66% vs baseline −4.00%), and exploiting
  bot activity means buying very early into a launch that is already moving — the momentum entry
  that F24 measured at −5.9% median (5→10 min). No new P&L test was run because this is almost
  certainly the same unprofitable signal in a different measurement.
- **Practical takeaway:** wallet-reuse/"bundle" screening is not a usable avoidance filter on this
  corpus. If anything, *low* sniper activity is the weak signal. Do not short or avoid launches
  because "bundlers" are present — on this data they are following, not front-running, quality.

## Caveats

- 30 s early-buy window and ≥10-mint reuse threshold are chosen, not tuned; a bundler that rotates
  fresh wallets per launch would be invisible to this measure (reuse UNDERCOUNTS true bundlers), so
  the refutation is "no negative signal among *reusing* wallets," not "bundlers don't exist."
- Corpus is a single ~5-month window; regime-specific.
- Graduation is a bonding-curve milestone, not profit (F24); all lifts here are identification.

## Sources

[48] https://www.youtube.com/watch?v=gi-qv-Q19d8 — Orangie: How To Find INSIDER Wallets Trading SOLANA MEMECOINS
