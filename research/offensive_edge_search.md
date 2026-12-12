# Offensive-edge search — the definitive record (2026-12-12)

Question put to the program: **"how can we gain an offensive edge?"** and then
**"build all that will benefit us in trading."** This note is the honest,
complete answer. It closes the last two launch-adjacent offensive hypotheses with
pre-registered, leakage-checked tests. Short version: **there is no offensive
edge in launch-adjacent trading. Nine independent confirmations of −EV.** The
program's value is defensive (avoidance/rug prediction), which already lives in
the scanner as identification inputs only.

Everything here is research scoring under AGENTS.md §8 — free/self-serve sources,
read-only, never a trade action.

---

## 1. The prior: launch-buying is already converged −EV (8 confirmations)

Before testing anything new, the established baseline (see PROGRAM_STATUS.md):
buying pump.fun launches is −EV across 8 independent confirmations — own
backtests (F24, F38/F51–F53, T30/T30b, F43, T27, T47), live forward-validation
(grad ~1.1%, dd90 83.1% and worsening), the external 798K-token HF corpus
(0.71% graduation), and arxiv 2609.10246. Post-graduation is worse: median 24h
−86.7%, only 0.1% of graduates still liquid at 48h. Surviving signals (F70
first-60s reserve 90.4% ID / 3.70x; F58/F59 clean-creator 2.7x p=1.5e-05 /
serial-rug 0/1,314; F21/F50 flow ≥60 SOL → 79% grad) are **identification /
avoidance inputs only** — they tell you which launches to skip, not which to buy.

## 2. Payoff-side first pass (pnl_firstpass.py) — why offense is structurally hard

Computed launch-entry multiples on the 5,668 graduates with post-grad outcomes:

| subset | graduation_mult (median / mean) | peak_mult (median / mean) |
|---|---|---|
| ALL graduates | 1.02x / 20.84x | 1.97x / 66.16x |
| sustained-rule | 1.00x / 1.89x | 1.45x / 4.98x |
| non-sustained | 1.07x / 23.77x | 2.08x / 75.62x |

EV math per $1 bought at launch (EV = P(grad)·(E−1) + P(not)·(−1)):
- Breakeven needs an **average graduate payoff of 42.7x** at the real grad rate.
- At the sustained rule's 2.34% grad rate: EV = **−0.956** (graduation payoff
  1.89x) or **−0.883** even selling every graduate at peak (4.98x, unattainable).
- The only positive number (+0.548) uses the risky-token 66x peak profile — the
  tokens the safe signal *excludes*.
- At a realistic ~5x payoff, breakeven graduation rate = 20.1% vs 2.34% actual —
  an **8.6x gap**.

Structural cause: pump.fun's bonding curve **caps** the launch→grad payoff
(median graduate ~1.02x); the big multiples live entirely in the risky tail, and
the "safe" sustained signal **anti-selects** for that tail (sustained grad mean
1.89x vs non-sustained 23.77x). Safety and big payoffs are mutually exclusive →
launch-buying offense is −EV across every constructible subset.

## 3. Post-graduation momentum — the leakage catch, then a clean −EV result

**Hypothesis tested:** buy graduates showing strength in the first minutes after
migration (m5 = price_at_5m / price_at_grad ≥ threshold), bet the move continues.

### 3a. The first cut was LABEL LEAKAGE — caught and rejected

The initial pre-registered study (postgrad_momentum_study.py v1) used
outcome_label ∈ {sustained, major_pump} as the winner set and reported **all four
cells as strict-bar survivors** (lift 4.3–5.2x, p_corr < 0.0001, median 1h
+71% to +190%). That looked like a breakthrough. It was leakage:

- `dead` and `slow_bleed` tokens have **0.000** fraction with m5 ≥ 1.5 — a token
  that pumps ≥50% in 5 min can *never* be labelled dead/slow-bleed.
- `major_pump` tokens have median m5 = 2.635; `sustained` median m5 = 1.502.
- So outcome_label is built from the **same early price path** as the m5 feature;
  m5 mechanically encoded the label. corr(m5, price_change_1h_pct) = **0.025** ≈ 0
  confirms the label path and the realized 1h return are different things.

A "4–5x lift with +100–190% median returns" that appears in a market where 80% of
graduates dump is not an edge — it is a measurement artifact. Rejected.

### 3b. The clean test (leakage-free future-return outcome)

Redesign (postgrad_momentum_study.py, current): outcome = **trade return from the
5m entry to the 30m snapshot**, ret30 = price_at_30m / price_at_5m − 1, positive
if ret30 > 0. 30m is the latest clean snapshot before the −90%+ dump horizon, so
this is the *generous* exit. `peak_price` is deliberately **not** used as an exit:
peak_price_at shows peaks often land in the first 1–2 min — *before* a 5m entry —
so "sell at peak" is unattainable and would be lookahead.

Result (run 2026-12-12, n=5,637, baseline P(ret30>0) = 21.91%):

| cell | n | win% | lift | p_corr | median ret30 | mean ret30 | verdict |
|---|---|---|---|---|---|---|---|
| C0 m5<1.0 (no pump) | 3051 | 23.2 | 1.06x | 0.178 | −14.7% | +0.3% | no |
| C1 1.0≤m5<1.5 (mild) | 1704 | 15.1 | 0.69x | 0.000 | 0.0% | −1.2% | no |
| C2 1.5≤m5<2.0 (pump) | 296 | 33.1 | 1.51x | 0.000 | −9.6% | +25.2% | no |
| C3 m5≥2.0 (strong pump) | 586 | 29.2 | 1.33x | 0.000 | −0.1% | +18.4% | no |

**No survivor, no near-miss.** Even the best cells (the pump buckets) have:
- win-rate lifts of only 1.3–1.5x (below the 2x strict bar), and
- **negative median returns** (−9.6% / −0.1%) — the typical trade loses, and
- positive *means* (+18–25%) that are tail-driven on a ~30% win rate — the classic
  "most bleed, a few pump" shape, before any slippage/fees.

The dominant post-graduation pattern is a **first-minutes pump then a −90%+ dump**
(sample rows: −92.96%, −98.73%, −93.02% at 1h). Buying after the pump means
entering into that dump. **Post-graduation momentum is closed: 9th −EV
confirmation.** The study + 14 offline tests are committed so the machinery (and
the offensive-viability gate that blocks negative-median cells) is preserved and
re-runnable; the log is research/postgrad_momentum_log.md.

## 4. Shorting predicted rugs — the last theoretical offensive route, scoped out

The one place rug-prediction skill (F58/F59/F70) could turn from defense into
offense is **shorting tokens predicted to rug**. Scoped honestly:

- **Pre-graduation (pump.fun): impossible.** Bonding curves are buy-only; there is
  no borrow market for pre-graduation tokens. No short exists.
- **Post-graduation (Raydium/Meteora):** a short needs either (a) a token loan
  (lending market) or (b) a perpetual listing.
  - Solana lending markets (Kamino, Solend, Marginfi) list majors (SOL/USDC/BTC/
    ETH), **not** small-cap memecoins. Borrowing a pump.fun graduate to short is
    not available.
  - Perp desks (CEX or on-chain Drift/Jupiter) list only the largest, most liquid
    alts. The small, low-liquidity graduates this program studies are **not
    listed**.
- **Even if some were shortable:** borrow costs on risky tokens are high, and
  memecoins can squeeze 10–100x in minutes (short liquidation risk). The rug you
  want to short often goes to zero — good for a short — but you cannot borrow it,
  and timing entry before the rug is the same prediction problem, now with borrow
  and squeeze risk on top.
- **Conclusion:** shorting is structurally infeasible for the studied population
  (small-cap pump.fun graduates). It would only apply to a handful of large,
  liquid tokens that are outside this program's scope. **Not a viable offensive
  edge here.** (Caveat: listing availability was scoped structurally, not verified
  against live borrow/perp APIs — free-source constraint; the small-cap exclusion
  is robust regardless.)

## 5. Verdict

**There is no offensive edge in launch-adjacent trading.** Launch-buying (−EV, 8
confirmations), post-graduation momentum (−EV, 9th confirmation, after catching a
label-leakage artifact that briefly masqueraded as a 4–5x edge), and shorting
(infeasible for this population) are all closed. The bonding-curve payoff cap plus
the safe-signal anti-selection mean safety and big payoffs are mutually exclusive
here.

What *is* real and already built: the **defensive** stack — F70 first-60s reserve,
F58/F59 clean-creator + serial-rug, sustained-profile, flow thresholds — wired
into pumpfun_scanner.py as avoidance/ranking inputs. That stack's job is to tell
you which launches to **skip**, and it works. The correct offensive posture for
this market is: **don't play offense; the house edge is the product.**

Re-open only on: (a) a regime change that removes the bonding-curve payoff cap,
or (b) a shortable, liquid memecoin market that did not exist when this was
scoped. Neither is present.