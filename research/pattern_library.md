# Pattern Library — recognized memecoin movement patterns

Each pattern: what it is, the psychology behind it, the DETECTION SIGNATURE (how
to spot it in data), confidence (measured / hypothesis), and what the bot should
do about it. Confidence labels:

- **MEASURED** — observed in `reports/PATTERN_STUDY.md` (14 CEX memecoins, 90d,
  1h, Binance). Re-measure before acting; regimes shift.
- **HYPOTHESIS** — literature/analyst-supported but NOT verified in our data.
- **UNMEASURABLE (here)** — real, but needs data we don't have yet (on-chain,
  fresh-launch history, cross-coin sentiment).

---

## P1. The Late-Crowe Trap (fresh-high mean reversion)
- **Psychology:** anchoring + FOMO. Retail reads "new high = strength" and buys
  the top; insiders distribute into it.
- **Detection signature:** price prints a fresh N-bar high (we use 72h); expect
  underperformance over the next ~24h, not continuation.
- **Confidence:** MEASURED — new-high forward return −1.50% vs −0.58% baseline
  (edge −0.91%).
- **Bot action:** treat a fresh high as a CAUTION flag, not a buy trigger. The
  sniper should downgrade, not upgrade, a candidate that just made a high.

## P2. The Green-Streak Breather (hourly momentum mean reversion)
- **Psychology:** recency bias. "It's been green for 3 hours, it'll keep going"
  — but strength tends to pause.
- **Detection signature:** 3 consecutive up hourly bars → next bar down more
  often than baseline.
- **Confidence:** MEASURED — P(up | 3-up) below baseline on 11/14 coins (BONK
  0.375 … DOGE 0.516). Small tilt, not a guarantee.
- **Bot action:** do not enter on a 3-candle green streak alone; expect a dip.
  Feeds the SCALP "wait for the volume-confirmed cross, not the streak" logic.

## P3. The Shallow-Dip Bounce (loss-aversion bargain hunting)
- **Psychology:** loss aversion + "it's cheap now." Dip buyers step in on
  moderate pullbacks.
- **Detection signature:** dump of −10% to −20% → mean +3% rebound within 24h.
- **Confidence:** MEASURED (n=184). This is the ONE place "buy the dip" has
  measured support on these coins.
- **Bot action:** a controlled −10..−20% dip in a fundamentally-fine coin is a
  higher-probability entry than chasing strength. Pair with the watcher's drop
  thresholds.
- **Boundary:** does NOT extend to deep dumps (see P4).

## P4. The Deep-Dump Unknown (capitulation) — DATA GAP
- **Psychology:** panic/capitulation; potential dead-cat bounces or genuine
  collapses.
- **Detection signature:** dump < −35%.
- **Confidence:** UNMEASURABLE (here) — our CEX "blue chip" memecoins did not
  crash >35% in the window (deep bucket empty, mid n=1). Deep dumps live on
  fresh pump.fun launches, which need a separate dataset.
- **Bot action:** NONE yet. Do not claim deep dumps rebound or don't. Build the
  fresh-launch study before forming a view. (Honesty over a fabricated rule.)

## P5. The Invisible Accumulation (no pre-pump volume tell)
- **Psychology:** smart money positions quietly; there is no reliable "volume is
  building" warning on CEX coins.
- **Detection signature:** volume z-score before pump anchors ≈ 0 (−0.01).
- **Confidence:** MEASURED NULL — no front-running signal via volume here.
- **Bot action:** ignore "volume spike = pump incoming" narratives on CEX coins.
  (Fresh-launch microstructure may differ — untested.)

## P6. The US-Morning Pump Window (session psychology)
- **Psychology:** FOMO builds through the US trading day; mania tops before the
  US afternoon.
- **Detection signature:** pump peaks cluster 12:00–15:00 UTC (secondary 06:00).
- **Confidence:** MEASURED (correlation of peak timing, not causation).
- **Bot action:** weight monitoring/attention toward the US morning; be more
  skeptical of late-afternoon/overnight "breakouts."

## P7. The Pump Give-Back (partial retrace, not full round-trip)
- **Psychology:** after the mania tops, price bleeds back but often holds SOME
  gain above the pre-pump baseline.
- **Detection signature:** +9.8% run-up into peak; 24h after peak still +5.8%
  above the pre-pump reference (≈4 points given back from the peak).
- **Confidence:** MEASURED (125 events). Nuance: "buy the top" loses ~4 points,
  but the coin doesn't necessarily round-trip to zero.
- **Bot action:** selling into strength after a pump beats riding the full
  retrace; but don't assume a complete collapse either.

## P8. Sentiment Contagion Across the Subclass — HYPOTHESIS
- **Psychology:** herding/viral sentiment; one coin's mania lifts unrelated coins.
- **Detection signature:** pump.fun creation growth / a big coin's mania
  statistically precedes moves in DOGE/SHIB/TRUMP-type coins.
- **Confidence:** HYPOTHESIS (academic support; not verified in our data).
- **Bot action:** none yet. Proposed test: cross-coin lead/lag within the
  allowlist (we have the data to check this).

## P9. The KOL Volatility Event — HYPOTHESIS / MONITORED
- **Psychology:** social proof + parasocial trust; an endorsement is a volatility
  event, not a quality signal.
- **Detection signature:** a KOL mention/launch → sharp volume + price move,
  often followed by distribution (several KOLs have documented dump exposure).
- **Confidence:** HYPOTHESIS, actively monitored by `kol_monitor.py`; reputation
  caveats in `research/kol_reputation.md`.
- **Bot action:** a KOL coin moving is NOT a buy signal by itself; check
  reputation + on-chain distribution first.

## P10. The Low-Liquidity Fake Demand — UNMEASURABLE (here)
- **Psychology:** a whale moves a thin pool, creating a FAKE demand signal that
  triggers FOMO buying they then sell into.
- **Detection signature:** large price move on tiny pool depth / disproportionate
  buy with low real demand.
- **Confidence:** UNMEASURABLE from CEX candles — needs on-chain pool data.
- **Bot action:** for fresh launches, the sniper's liquidity/graduation checks
  partially guard against this (a "move" with no real liquidity is suspect).

## Live Observations (auto-captured by `pattern_watch.py`)

Real-time pattern resolutions accumulated by the continuous chart watcher into
`data/pattern_outcomes.jsonl`. These are **preliminary data points, not
conclusions** — each is labeled with its sample size (n). A single observation
is never quoted as a rule; the section grows as patterns form and resolve.

### LO-1 — BOME/USDT volume spike → no follow-through (2026-12-05, n=1)
- **What happened:** BOME printed a 3.0σ volume spike (vol_z 3.00 vs the 1.5
  threshold) while already at +6.06% momentum, price 0.0003865. The watcher
  opened and tracked the pattern for 2 bars, then it cleared (volume normalized
  back to vol_z −1.55).
- **Result:** realised **+0.23%** over the 2 bars; MFE +0.23%, MAE 0.0% (never
  traded below entry). Momentum decayed +6.06% → +4.17% after the spike faded.
- **Read:** a lone volume spike produced essentially **no** price follow-through.
  Consistent with P5 (no reliable pre-pump volume tell) and market_study's
  volume-lead correlation (−0.017): a spike is not a pump without sustained
  buying behind it.
- **Status:** PRELIMINARY, n=1, CEX candle (not a fresh launch). Accumulating —
  do not generalize from one event.

### LO-2/3/4 — 11-hour aggregate (n=54 resolved, 2026-12-05 → 06)
First batch of real resolutions from continuous watching. The headline: on
these CEX memecoin pairs, **simple technical triggers do not predict
follow-through** — they average ~0% and win less than half the time.

- **Volume spikes (n=22):** avg realised **−0.02%**, win **36%**, avg MFE only
  +0.24%. A spike is noise, not signal — it fades ~two-thirds of the time.
  Confirms LO-1 and P5 at scale.
- **New-high breakouts (n=30):** avg realised **+0.03%**, win **33%**, avg MFE
  +0.45%. Breaks of the 24-bar high also fail to follow through and tend to
  fade. Consistent with the 90-day study's negative breakout edge.
- **Pumps (n=2):** both closed negative. MEME ran **+11.7%** to peak then fully
  retraced to **−1.4%** over 21 bars (complete round trip); ACT's "pump" never
  even cleared its open (−3.1%). By the time a pump is detectable it is over —
  chasing buys the top (P1, the Late-Crowe Trap).
- No dumps or new-lows formed (quiet, mildly-bid tape). All 54 closed
  "cleared." No conclusive hour-of-day edge.
- **Caveat:** CEX candles (Binance 15m), not fresh pump.fun launches. Their
  microstructure differs — do not assume this transfers to new launches.

---

## How the patterns fit together

The measured patterns (P1, P2, P3, P5, P6, P7) tell one consistent story:
**the obvious signals are late or misleading, and patience beats chasing.**
Fresh highs, green streaks, and volume builds are exactly where the late crowd
gets trapped. The measured edges are in (a) NOT chasing strength, (b) buying
controlled shallow dips, and (c) respecting the session clock.

The hypothesis patterns (P8, P9) and the data gaps (P4, P10) are deliberately
NOT turned into rules yet. The bot's job right now is to avoid the traps the
data confirms, not to fake confidence in the ones it can't see.

**Re-measurement command:** `venv/bin/python pattern_study.py --days 90 --report
reports/PATTERN_STUDY.md` — refresh before quoting any number.