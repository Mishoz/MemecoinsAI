# Orangie memecoin guides — extracted claims and corpus validation

**Status:** research / dry-run only. No live trading. This document records what a
vendored third-party source (YouTuber "Orangie", channel `@orangeweb3`) claims about
where memecoin edge comes from, what is actually testable against our own data, and
what survived a leak-free walk-forward test plus confounder controls.

**Sources:** the eight Orangie guides are registered in the citations ledger as
**[43]–[50]** (all `youtube.com/watch?v=…`). Verbatim evidence fragments are attached
to ledger entries [43], [46], [48], [49], [50]. Transcripts are stored verbatim in
`Datasets/orangie_transcripts/` (outside git). Orangie's own P&L / win-rate figures are
**self-reported on camera and are logged as EXCLUDED evidence** — they are marketing,
not a dataset, and are never used as ground truth.

**Corpus:** every quantitative result below comes only from this project's own data
(`pumpfun_corpus`, 2026-06-05 → 2026-07-14, 798,430 mints). That section has no
external sources and adds nothing to the ledger. The corpus window is older than the
"no more than a month" freshness rule the user applies to live signals, so results are
labelled historical-regime.

---

## TL;DR

1. Orangie **explicitly rejects blind copy-trading**. His real method is *confluence*
   (multiple skilled wallets buying the same coin) plus bundle/insider detection.
2. The one quantified, testable claim we could isolate is: **a wallet with a high
   historical win rate buying a launch early is a strong positive signal.**
3. Walk-forward test on our corpus: mints with a skilled (hist ≥3 tokens, win ≥0.3)
   early buyer graduate at **10.2%–38.1%** vs a **1.88%** test baseline — a raw
   **5.4×–20×** lift. This is the strongest signal candidate the project has found.
4. **But the raw lift is heavily inflated by a confounder.** High-skill early buyers
   concentrate on coins that already have many early buyers (median 56 vs 3). After
   controlling for early-buyer count and early SOL, the residual effect is **~1.3×–4.3×**,
   concentrated in high-attention mints. Still real, much weaker than the raw number.
5. Orangie's "bundle cluster" claim (same wallets repeating = farm/rug) **did not
   replicate** — our proxy showed the *opposite* direction (2.80% vs 0.85%).
6. **None of this is proven profit.** It is an *identification* signal. Prior work
   (F24) showed graduation ≠ profit: median 5→10 min return was **−5.9%**, and 10 of
   11 tracked graduates were down 92–95% post-graduation. A profitability kill-test is
   the mandatory next gate before any "edge" claim.

---

## Method

- Transcripts pulled with the `youtube-content` skill (`fetch_transcript.py`,
  `--text-only --timestamps`) from the repo venv. All 8 fetched cleanly (~196.5 KB).
- Claims extracted by reading the transcripts for **threshold-bearing, testable rules**
  (numbers, filters, conditions), not for vibes.
- Each claim encoded **literally** as stated, then tested against the corpus. Where a
  claim needs paid tooling we don't have, it is marked *non-replicable* rather than
  approximated.
- The walk-forward uses a **leak-free 70/30 chronological split** on `detected_at`
  (T_split = 2026-07-01 05:16 EET). Wallet "skill" is computed only from history before
  T_split. Early buyer = a buy within 60 s of launch, creator excluded.

---

## Critical framing finding: Orangie does NOT recommend copy-trading

This matters because it is the opposite of how the guides are usually summarised. From
**[46] `CNx4I-ySEp4` (How To Get Rich Trading Memecoins 2025)**, verbatim (L45–49):

> "this is not to copy trade anybody because copy trading Traders will make you lose
> money but if you see the same Traders buying all of the same coins that is a really
> really good sign at okay this coin might actually be something good"

And (L51–53):

> "A lot of the identifying good meme coins comes from from Confluence from other
> people giving you their conviction their thesis their ideas"

So the correct, faithful test of Orangie is **not** "does copying a wallet make money"
but "**do skilled/concordant early buyers identify good launches**". That is exactly
what was tested below.

---

## Claim inventory

| # | Claim (as stated) | Source | Verbatim anchor | Testable proxy | Status |
|---|---|---|---|---|---|
| A1 | High historical win rate wallet = good signal | [50] `SMq_68sHoEQ` | "Above 60 to 70% is very good. Above 70% is very good." | `wallet_stats` win rate | **non-replicable as stated** — `wallet_stats` is degenerate (97% single-token wallets, no P&L). Rebuilt skill from trades instead → see C1. |
| A2 | Same skilled traders buying the same coin = confluence = good | [46] `CNx4I-ySEp4` | "buying all of the same coins that is a really really good sign" | skilled early-buyer SOL / count | **tested → C1/C4 below** |
| A3 | Check the trades & hold time of a good wallet | [50] `SMq_68sHoEQ` | "look at the trades that that they do and how long they hold it for" | avg hold time of wallet | non-replicable (no per-wallet P&L/hold column in corpus) |
| A4 | Bundle clusters (same wallets repeating) = farm/rug, "get out before they get out" | [48] `gi-qv-Q19d8` | "get out before they get out"; "checking the first TXS on pump fun" | max prior-early-mint count of an early buyer | **tested → C2 below; did NOT replicate (inverted)** |
| A5 | Memecoins are an attention game | [43] `snLPN-KKHrg` | "fundamentally is just an attention game." | n_early / early_sol | consistent with controls (signal concentrates in high-attention mints) |
| A6 | Twitter/SL reuse check as a rug filter | [46] `CNx4I-ySEp4` | (Twitter-reuse passage, L73–84) | tweet-URL reuse across mints | already tested as F17 → **negative filter, not offensive edge** |
| A7 | Bundle detection from first ~5 pump.fun txs + 2-second candle | [48] `gi-qv-Q19d8` | "wherever this Candlestick ends is where it was bundled to that means the team" | first-5-buyer cluster | **non-replicable** — needs Neovision/Potion bundle chart (paid) |

---

## Corpus validation: skilled early buyers (A2)

Scripts: `Datasets/wallet_reputation_walkforward.py` (walk-forward) and
`Datasets/wallet_wf_controls.py` (confounder controls). Read-only, DuckDB.

**Setup.** Test window = mints detected after T_split (n = 239,529). Baseline
graduation rate in the test window = **1.878%**. (Note: this is ~2.6× the full-corpus
0.713% rate — an unexplained regime difference, flagged as a caveat.) Wallet skill =
`hist_grads / hist_tokens` over history tokens (≥3 required). Early buyer = buy ≤60 s
after launch, creator excluded.

### C1 — early-buy SOL from skilled (skill ≥0.3) wallets

| bucket | n | grads | rate | lift |
|---|---|---|---|---|
| none/low | 237,825 | 4,319 | 1.816% | 0.97× |
| mid (0–5 SOL) | 1,683 | 171 | **10.160%** | **5.41×** |
| high (≥5 SOL) | 21 | 8 | 38.095% | 20.29× |

### C1b — max single early-buyer skill

| bucket | n | grads | rate | lift |
|---|---|---|---|---|
| none/low | 232,420 | 3,918 | 1.686% | 0.90× |
| mid | 5,386 | 401 | 7.445% | 3.96× |
| high (≥0.3) | 1,723 | 179 | **10.389%** | **5.53×** |

### C4 — stricter skill ≥0.6

mid 14.789% (7.88×, n=142); high 33.333% (17.75×, n=3 — rests on a single graduate,
not meaningful).

### C2 — bundle-cluster proxy (A4): did NOT replicate

|max prior-early-mint count of an early buyer|n|grads|rate|lift|
|---|---|---|---|---|
| low | 111,348 | 945 | 0.849% | 0.45× |
| mid | 1,366 | 7 | 0.512% | 0.27× |
| high (≥5) | 126,815 | 3,546 | **2.796%** | **1.49×** |

Orangie says repeating wallets = farm/rug (worse). Our proxy shows the *opposite*: mints
whose early buyer also appeared early on many prior mints graduate at 2.80% vs 0.85%.
Either the proxy is not the same signal as his ~5-wallet bundle cluster, or the cluster
claim does not generalise to this corpus. **Unresolved; reported as an inversion, not
silently re-defined.**

---

## Confounder controls (the part that changes the conclusion)

The raw 5.5× lift is suspicious, so it was controlled. Two confounders tested:
**n_early** (how many early buyers a coin has) and **early_sol** (total early SOL).

**The confounder is large.** High-skill (≥0.3) early buyers sit on mints with median
**56** early buyers; low-skill mints have median **3** (~19× attention gap).

### max_skill lift WITHIN n_early strata (parenthesised, corrected)

| n_early | low <0.1 | mid .1–.3 | high ≥.3 |
|---|---|---|---|
| 1–2 | 0.886% (n=62,630) | 1.220% (n=246) | 1.205% (n=83) |
| 3–5 | 2.613% (n=34,749) | 2.402% (n=333) | 3.429% (n=175) |
| 6–10 | 4.827% (n=17,505) | 3.611% (n=360) | 6.410% (n=156) |
| 11–20 | 3.318% (n=9,372) | 1.734% (n=519) | 7.031% (n=128) |
| 21+ | 3.044% (n=13,306) | 9.369% (n=3,928) | **12.955% (n=1,181)** |

Within every meaningful stratum, high-skill beats low-skill: **1.31× (3-5), 1.33×
(6-10), 2.12× (11-20), 4.26× (21+)**. The 21+ stratum (high n=1,181, 153 grads) is the
cleanest and largest: **12.96% vs 3.04%**.

### max_skill lift WITHIN early_sol strata

| early_sol | low | high ≥.3 |
|---|---|---|
| 0–1 SOL | 1.017% (n=161,347) | 2.469% (n=162) |
| 1–5 SOL | 2.623% (n=37,622) | 2.646% (n=189) |
| 5–20 SOL | 3.219% (n=24,695) | 5.085% (n=295) |
| 20+ SOL | 6.336% (n=14,142) | **14.392% (n=1,077)** |

Effect is ~1.0× at 1–5 SOL but **2.27× at 20+ SOL (14.39% vs 6.34%, n=1,077)** —
i.e. the skilled-buyer signal is concentrated in coins that are already drawing heavy
early capital.

### Artifact check

373 distinct high-skill wallets early-bought test mints; the single most active touches
189 of the 1,723 high-skill mints (~11%). **Not a single-wallet artifact.**

### Corrected interpretation

> A skilled early buyer is a **real but modest** positive identifier (~1.3×–4.3× after
> controlling for attention), and the effect is strongest on coins that are already
> attracting many buyers / much SOL. The raw 5.4×–20× figure overstates it because
> high-skill buyers cluster on high-attention coins. This is consistent with A5
> ("attention game") and with the confluence framing — but it is **not** a clean,
> standalone, profitable edge.

---

## Non-replicable claims (paid tooling required)

- **Bundle detection (A7):** needs Neovision bundle chart + Potion `/bundle` (3 APIs).
  Not reproducible from the free corpus; the first-5-buyer cluster join has never been
  run and is the closest free approximation (see C2 caveat).
- **Win-rate lookup (A1, A3):** needs GMGN. Our `wallet_stats.parquet` is too degenerate
  (985,411/1,016,374 wallets traded exactly 1 token; no P&L column). Skill was rebuilt
  from trades as a substitute, which is a *different* (weaker) metric than win rate.
- **Twitter/SL reuse (A6):** already tested independently as F17 → negative filter.

## Excluded performance claims

Orangie's on-camera figures (e.g. a tracked wallet's "$1.3M/7d, $4.1M/month", "84% win
rate", "40–50K each project") are self-reported marketing. They are **not** used as
ground truth anywhere in this document and are logged as EXCLUDED evidence in the ledger.

---

## Profitability kill-test — RESULT: NEGATIVE

Script: `Datasets/signal_profitability_test.py` (read-only). Entry t=120 s, exit t=600 s,
fees 2%/leg (1% pump.fun + 1% slippage). Same leak-free 70/30 split.

| cohort | n | graduation | median gross | mean gross | net median | frac + |
|---|---|---|---|---|---|---|
| SIGNAL (skilled early buyer) | 1,704 | 10.50% | **−1.66%** | **−0.45%** | −5.66% | 19.3% |
| BASELINE (no skilled early buyer) | 174,540 | 1.99% | 0.00%* | −0.89% | −4.00% | 7.9% |

*baseline median 0.00% is the dead-coin carry-forward artifact (frozen prices), not a real
flat return.

Signal cohort split by graduation: **graduated (n=179) → +59.89% median**; not graduated
(n=1,525) → −3.31% median.

**Interpretation.** The signal's *expected return is negative* (mean −0.45% gross ≈ −2.45%
net). The 5.4× graduation lift does **not** convert into a profit lift: the only money is
in the 10.5% graduated tail, which is more than offset by the 89.5% that lose. This is the
corpus-level confirmation of F24 (graduation is a bonding-curve milestone, not a quality or
profit signal) applied to the strongest identification signal the project has found.

**Verdict: the skilled-early-buyer signal is NOT an offensive edge.** It is an
identification/avoidance signal at best. This is the **7th independent negative** on a
buy-side offensive edge.

---

## Conclusion and next gate

- The **skilled-early-buyer confluence signal (A2/C1)** is the strongest *identification*
  signal found (raw 5.4×–20× graduation lift; ~1.3×–4.3× after confounder controls), but the
  **profitability kill-test is NEGATIVE** (mean −0.45% gross). It is not tradeable.
- The **bundle-cluster claim (A4/C2) did not replicate** (inverted) and stays open.
- **No profitable offensive buy-side edge has been confirmed in any data examined.** The
  honest conclusion is that edge, if it exists here, is not a simple buy-side feature of
  launch microstructure. Next directions: (a) the sell/avoid side ("get out before they get
  out"), (b) fresh datasets with different subjects (red_pump social presence), (c) more
  sources — per the current scope of *finding the edge and gathering sources for it*.

*This document uses internal corpus data for all quantitative results; the only external
sources are the Orangie transcripts [43]–[50], cited for claims only.*

## Sources

[43] https://www.youtube.com/watch?v=snLPN-KKHrg — Orangie: Beginners Guide To Memecoin Trading in 2026 (FREE COURSE)
[46] https://www.youtube.com/watch?v=CNx4I-ySEp4 — Orangie: How To Get Rich Trading Memecoins (2025)
[48] https://www.youtube.com/watch?v=gi-qv-Q19d8 — Orangie: How To Find INSIDER Wallets Trading SOLANA MEMECOINS
[49] https://www.youtube.com/watch?v=Q0gu9yH2O0s — Orangie: How To COPY Good Solana Memecoin Traders | Tracking Wallets
[50] https://www.youtube.com/watch?v=SMq_68sHoEQ — Orangie: How To Find Insider Wallet Candidates + Copy Trading Setup (2026)
