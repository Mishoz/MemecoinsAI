# Memecoin Market Psychology — measured signatures + behavioral drivers

Companion to `reports/PATTERN_STUDY.md` (the numbers) and `research/kol_reputation.md`
(the people). This document explains *why* memecoins move the way they do, using
behavioral finance, and ties each psychological driver to something we can actually
measure in chart data — or explicitly labels it as a hypothesis we have NOT yet
verified. Rule of the house: **measured ≠ assumed.** Regimes shift; re-run
`pattern_study.py` before quoting any number here.

Data basis for the "measured" column: 14 CEX-listed memecoin pairs (the
`config.SYMBOL_ALLOWLIST`) + BTC benchmark, Binance, 90 days of 1h candles,
~2,160 bars/pair, 125 pump events (>= +10% within 24h), 185 dump events.
Fresh-launch (pump.fun) dynamics are a SEPARATE dataset and are marked as such.

---

## 1. The core loop: FOMO in, FOMO out

Memecoins are sentiment assets with no cash flows. Price is set almost entirely
by the marginal buyer's emotion. The dominant cycle:

1. **Accumulation (quiet)** — insiders/whales buy early at low liquidity.
2. **Ignition** — a visible move starts; it shows up on trend/volume screens.
3. **FOMO amplification** — retail buys because "everyone is making money," not
   because of any change in value. This is the Shiller "speculative mania" phase
   where the risk-reward calculation is impaired.
4. **Distribution** — early buyers sell INTO the FOMO; retail becomes exit liquidity.
5. **Retrace** — buying dries up, price mean-reverts; the late crowd is underwater.

The academic framing (LUT master's thesis on memecoin speculation; Barberis &
Thaler 2003; Shrotryia & Kalra 2022): memecoin buyers knowingly take extreme,
lottery-like risk; loss aversion is SUPPRESSED during euphoria, so people buy
high and panic-sell low — the exact opposite of the rational profile.

**Measured signature we CAN see on CEX data:** by the time a move is obvious
(fresh high, several green candles), the retail crowd is already late. See §3 and §4.

---

## 2. Psychological drivers → measurable footprint (or not)

| Driver | What it does | Measurable on CEX charts? | Our measurement |
|---|---|---|---|
| **FOMO / herding** | buys pile into visible strength | indirectly — via late-entry behavior | Fresh highs mean-revert: edge **−0.91%** (§3) |
| **Recency bias / momentum-chasing** | "it's been going up, keep buying" | yes — streak conditioning | P(up \| 3-up-run) **< baseline** on 11/14 coins (§4) |
| **Loss aversion / bargain hunting** | "it's cheap now, dip is an opportunity" | yes — post-dump rebound | Shallow dumps rebound **+3.0%** mean (n=184) (§5) |
| **Anchoring** | fixating on the previous high as "fair value" | yes — behavior at new highs | New-high bars underperform baseline (§3) |
| **Panic / capitulation** | forced or emotional selling into weakness | partially — dump depth + rebound | Deep dumps (<−35%): **no data** in this window (§5) |
| **Pre-positioning / accumulation** | smart money buys before the move | tested — volume footprint | **No** reliable pre-pump volume signal (z −0.01) (§6) |
| **Session/clock psychology** | FOMO builds with the trading day | yes — hour-of-peak | Pumps peak **12:00–15:00 UTC** (§7) |
| **Sentiment contagion** | one coin's mania lifts the whole subclass | NOT on single-coin charts | hypothesis only (§8) |
| **KOL shill / social proof** | endorsement = volatility event, not quality | NOT in price alone | see kol_reputation.md (§8) |
| **Gambling framing** | position sizing like a lottery ticket | NOT measurable | literature-backed (§8) |

---

## 3. Fresh highs mean-revert — the anchoring trap (MEASURED)

When a memecoin prints a fresh 72-hour high, the mean forward 24h return is
**−1.50%**, versus **−0.58%** for all other bars — an edge of **−0.91%**. In a
window where the whole market drifted down, fresh highs were *worse* than
average, not better.

**Read:** breakout-chasing on these coins loses. The "it's breaking out, jump in"
instinct (anchoring to the idea that a new high = continued strength) is exactly
backwards here. The crowd that buys a fresh high is the crowd that provides
exit liquidity. This is the single most actionable negative finding: **do not
chase fresh highs; the edge is negative.**

**Caveat:** measured on hourly CEX data over one 90-day bearish-drift window.
In a strong bull regime fresh highs may carry positive momentum. Re-measure per
regime; do not treat −0.91% as a law.

---

## 4. Momentum mean-reverts at the hourly scale (MEASURED)

Baseline probability the next hourly bar is up: ~0.47–0.49 across pairs (slightly
bearish). After a run of 3 consecutive up bars, P(next bar up) is **below**
baseline on 11 of 14 coins — e.g. BONK 0.375, PNUT 0.392, TRUMP 0.402, SHIB
0.407, PEPE 0.446. Only DOGE (0.516) and DOGS/NEIRO (~baseline) show any
continuation.

**Read:** recency-bias momentum-chasing ("3 green candles, it's hot") has a
NEGATIVE edge at the hourly horizon on most memecoins. Strength tends to be
followed by a breather, not more strength. This is the microstructure behind
"buy the dip, not the rip."

**Caveat:** hourly bars only; multi-hour/daily momentum may behave differently.
The effect is small in probability terms — it is a tilt, not a guarantee.

---

## 5. Shallow dumps rebound; deep dumps are unmeasured (MEASURED + HONEST GAP)

Dumps of −10% to −20% rebound a mean of **+3.0%** within 24h (n=184, and +2.9%
at 48h) — bargain hunters reliably step in on moderate dips. This is loss
aversion doing its job: "it's X% off, must be cheap."

**The honest gap:** we have almost NO deep-dump data (mid bucket n=1, deep
bucket empty). Why? The 14 CEX-listed memecoins are the "blue chips" — they did
not crash >35% in this 90-day window. The violent −50%/−90% dumps happen on
FRESH pump.fun launches, which are not in this dataset. **We therefore cannot
conclude anything about deep-dump recovery from this study.** Anyone claiming
"deep dumps always rebound" or "deep dumps never recover" is extrapolating
beyond the data. To measure it we need fresh-launch price history (a separate
study — see §9 next steps).

---

## 6. There is no pre-pump volume footprint on CEX memecoins (MEASURED NULL)

Mean rolling volume z-score in the 6 bars before a pump anchor: **−0.01** —
statistically indistinguishable from zero. Pumps are NOT preceded by measurable
accumulation on these coins.

**Read:** you cannot reliably front-run a memecoin pump by watching volume build.
The move either starts without a visible volume tell, or the accumulation is too
small/stealthy to register at hourly granularity. Combined with §3 and §4, the
picture is consistent: **the obvious signals (volume, fresh highs, green streaks)
are late or misleading; the edge, if any, is in NOT chasing, not in predicting.**

**Caveat:** this tests CEX-listed coins. Fresh pump.fun launches have different
microstructure (bonding curve, snipers, dev buys) where a pre-move footprint may
exist — untested here.

---

## 7. Pumps peak in the US morning session (MEASURED)

Pump peak hours cluster at **12:00–15:00 UTC** (15:00 = 23 events, 14:00 = 20),
with a secondary cluster at 06:00 UTC. 12:00–15:00 UTC = 08:00–11:00 US Eastern
= the US morning session and pre-market-to-open window.

**Read:** FOMO builds through the US trading day and tops out before the US
afternoon. The 06:00 UTC cluster (02:00 ET) reflects Asian-session spillover /
the tail of the US evening. Practical implication: the highest-probability window
for a memecoin to be "in play" and peaking is the US morning; late-US-afternoon
and overnight pumps are less common.

**Caveat:** correlation of peak timing, not causation; a handful of macro events
in the window could skew it. Re-measure over multiple quarters.

---

## 8. Drivers we CANNOT measure from price alone (labeled hypotheses)

These are well-supported in the literature but are NOT verified by our chart
data. Listed so nobody mistakes them for measured findings:

- **Sentiment contagion across the subclass.** Academic work (ScienceDirect,
  "Memecoin contagion") finds pump.fun creation growth statistically lifts DOGE/
  SHIB/TRUMP without any fundamental link — viral sentiment spreads across the
  whole class. We have no cross-coin sentiment feed to verify this yet.
- **KOL endorsement = volatility, not quality.** Galaxy Research + our own
  kol_reputation.md: a KOL mention moves price (a volatility event) but is not a
  quality signal; several prominent KOLs have documented pump-and-dump /
  hidden-wallet exposure. Monitoring is in `kol_monitor.py`; the reputation
  caveat is real-money-relevant.
- **Low-liquidity manipulation.** Whales can move thin pools dramatically with
  small capital, creating a FAKE demand signal that triggers FOMO buying they
  then sell into (bitquery.io analysis). Invisible in CEX aggregated candles;
  visible only in on-chain pool data.
- **Gambling framing.** Studies (ScienceDirect, "Meme asset wagering") find meme
  -coin owners perceive less risk, show more overconfidence, and have higher
  gambling-problem rates. Relevant to position sizing and to our own discipline:
  the bot must never "tilt."
- **Wash trading / fake volume.** Exchange-reported volume can be inflated; our
  volume conclusions (§6) assume reported volume is honest, which it may not be.
- **Retail narrative/catalyst taxonomy (content analysis, NOT measured).** Drei
  Flips, "How do you actually find good coins? (Memecoin narratives)"
  (2026-08-21, [57]) organizes retail selection into 3 narrative types
  (culture/viral coins — animals/art/news; celeb coins — Elon/Trump/influencer
  posts; rare tech coins — dev-built CT-resonant tech) × 3 catalyst gates ("the
  meme is good / the news is strong / the story is viral" — no catalyst, no
  entry), plus a contrast-study drill (log 5 runners vs 5 zeros with type +
  catalyst + why). This is the retail version of the narrative theme that is #1
  in the Orangie corpus (361 mentions / 48 videos); the program's closed ID
  families (F62 has_uri, F63 name/symbol, F64 social) already cover
  content/brand-based selection — no measurable free endpoint, and his examples
  are unverifiable (no tickers; "ran to 300k" ambiguous). One cross-link worth
  keeping: his "tech coin" category now includes agentic-tooling coins — the AI
  agent wave is spawning its own coin narrative (see dev_side_playbook.md
  UPDATE 2026-12-12). The irony for the verdict: retail is being taught
  narrative pattern-recognition while the program's 7+ confirmations say
  buying launches is −EV regardless of narrative quality.

---

## 9. What this means for the bot (and what it does NOT mean)

Measured, actionable tilts (all negative-edge-to-chasing, positive-edge-to-patience):
- **Do not chase fresh highs** (§3) — the sniper should treat a fresh high as a
  caution flag, not a buy trigger.
- **Do not chase 3-candle green streaks** (§4) — expect a breather.
- **Shallow dips (−10..−20%) have a measured +3% rebound tilt** (§5) — the one
  place "buy the dip" has measured support on these coins.
- **US morning (12–15 UTC) is the active window** (§7) — weight attention there.
- **No volume-based front-running** (§6) — ignore "volume is building" hype.

What this does NOT mean:
- It does NOT mean memecoins are untradeable. The SCALP strategy targets the
  opposite end (momentum bursts WITH volume confirmation) and is backtested
  separately; these findings are about CEX hourly behavior, not launch sniping.
- It does NOT give confidence about deep dumps or fresh-launch dynamics — those
  are unmeasured (§5, §9 next steps).
- It is NOT investment advice. Everything here is read-only analysis.

**Next steps (not done yet, proposed):**
1. Fresh-launch pattern study on pump.fun history — to finally measure deep-dump
   recovery and bonding-curve pump anatomy (the data this study lacks).
2. Regime split — re-run per bull/bear/chop window to see which findings are
   regime-stable vs window-specific.
3. Cross-coin contagion check — do pumps in one allowlist coin lead pumps in
   another (tests §8 contagion with data we DO have).