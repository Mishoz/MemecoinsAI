# F44 — smugcalls.jsonl: strong winner-identifier, NOT a profitable entry signal

**Date:** 2026-12-10 · **Data window:** calls 2026-06-30 → 2026-12-07; ground-truth join confined to the corpus window 2026-06-05 → 2026-07-14.
**Renumbered 2026-12-10 (T24):** originally numbered F40, colliding with the internal F40 (`description_length`) of `redpump_launch_features.md`, which was committed earlier (`0d226d4`) and keeps F39/F40/F41.
**Provenance:** the call list is a local scrape of smugcalls.com (`Datasets/research_scan_20261208/smugcalls.jsonl`, 2.38 MB). All graduation / pump / P&L numbers below are computed from **our own corpus ground truth** (`pumpfun_corpus/tokens.parquet` + `trades/`), not from any smugcalls claim. No external page is cited; nothing added to the ledger. This is a research/dry-run finding, **not a buy signal**.

## Dataset

- **14,746 calls, 14,746 unique mints, 0 parse errors.**
- Fields: `mc` (USD mcap at call, med **$12,213**), `mint`, `peak` (vendor multiple, med **1.58×**), `sym`, `t`, `tg` (a per-call unique id, 14,746 distinct → **discarded, not a score**), `utc`.
- **Fresh tail:** 2,714 calls in the last 30 days (≥2026-11-10) — the first source that spans the user's ~1-month recency window.

## 1. Identification is STRONG (but on the old corpus window)

855 of the 14,746 called mints join the corpus (`tokens.parquet`).

| metric | value | vs corpus baseline 0.713% |
|---|---|---|
| graduation, loose | **189 / 855 = 22.1%** | **31×** |
| graduation, strict (≥5 min after detection, excludes instant bundles) | **72 / 855 = 8.4%** | **11.8×** |
| instant/same-second bundles among the 189 grads | **~38% (71)** | — |
| peak / initial mcap, median | **7.79×** | 99.4% pumped |
| median trade count | 1,025 | — |

**Reverse causation is ruled out:** 186 of the 189 graduates (98.4%) were called **before** graduation; only 3 after. smugcalls calls winners ahead of the outcome — it is not just reacting to tokens that already graduated.

## 2. But the entry is LATE

- smugcalls calls **~1 min after the corpus detects the token** (851 / 855 calls fire after `detected_at`; median −1.0 min).
- Graduates sit a **median 6.0 min after the call**.
- smugcalls' own `peak` label (med **1.58× from call time**) is far below the **7.79× total pump** — i.e. **most of the upside is already spent by the time the call fires.** smugcalls is a momentum-confirmation feed, not an early-discovery feed.

## 3. Profitability is NEGATIVE at every horizon (the kill-test)

Buy at the first trade after the call (`call_time`); sell at a fixed horizon; net of a 4% round-trip fee. Matched baseline = random corpus token bought at `detected_at + 60 s`. Market-cap ratio used as the price-return proxy.

**SMUGCALLS signal (n = 792 with post-entry trades):**

| exit | median | mean | % positive |
|---|---|---|---|
| 2 min | −13.5% | −10.1% | 42.4% |
| 5 min | −25.9% | −8.2% | 38.6% |
| 10 min | −50.0% | −11.7% | 32.4% |
| 30 min | −62.5% | −15.7% | 28.3% |
| 1 h / 6 h / 24 h | −62.5% | −15.7% | 28.2% |

**BASELINE random (n = 3,515):** median −4.0% at every horizon; mean −5.9% to −8.3%; 11–13% positive.

Read: smugcalled tokens are **more likely to pump** (42% vs 13% positive at 2 min — a lottery profile), but they **dump far harder**, and the signal **underperforms the baseline on median and mean at every exit.** There is **no quick-flip window** — even the 2-minute exit is negative. 1 h = 6 h = 24 h being identical shows the tokens die within ~1 h.

## Verdict

**smugcalls is a genuine, strong winner-identifier (22% loose / 8.4% strict graduation, 7.79× pump, called before the outcome) — but it is NOT a profitable trading signal.** Buying at the call loses money at every horizon (median −13.5% to −62.5%) because the feed fires after the pump and the tokens dump immediately after. This is the clearest "identification ≠ profit" case in the corpus. Useful as a **label / research source** (e.g. to train or validate an earlier-entry model), not as an entry trigger.

## Caveats

- **Coverage:** the P&L test covers only **792 of 14,746 (5.4%)** called mints — those in the June–July corpus window with post-call trades. The fresh tail (2,714 Nov–Dec calls) has **no trade data** and can only be scored on smugcalls' self-reported `peak`. Both the identification and P&L results are therefore from the **old** window, outside the recency gate.
- `peak` and `mc` are **vendor labels**, not independently verified; the graduation/pump numbers are corpus ground truth.
- ~38% of graduations are instant bundles — the strict 8.4% is the conservative organic rate.
- The corpus-window baseline (0.713%) is over all 798,430 corpus mints; smugcalled mints are a selected subset that also had to exist in the corpus, so the lift is partly a selection effect.
- **Live use would require smugcalls' real-time feed; access / licence / redistribution terms are unconfirmed.** The local JSONL is a one-time scrape.
- No slippage / depth / latency model; the median $12,213 call-time mcap entry fillability is untested.

## Scripts (durable, `Datasets/`, read-only DuckDB)

`smugcalls_scout.py` (JSONL characteriser) · `smugcalls_analysis.py` → `smugcalls_out.txt` · `smugcalls_verify.py` → `smugcalls_verify_out.txt` · `smugcalls_profit.py` → `smugcalls_profit_out.txt` (10m–24h) and `smugcalls_short_out.txt` (2m–30m sweep).
