# Traction-confirmation edge + Pulse firehose (2026-12-16)

## The backtest (launch corpus, n=27,125 joined mints)
Data: `data/launch_trajectories.jsonl` (2.8M rows, 39,358 mints) joined with
`data/launch_outcomes.jsonl` (38,681 mints). Entry = first observation with
age 5-120s; confirmation = first observation age>=50s with MC >= T x entry MC.

### Naive version (entry BEFORE the pump is known)
| traction quartile | n | traction med | peak EV med | win (peak>1.2x) | grad |
|---|---|---|---|---|---|
| Q1 slowest | 6,781 | 0.05x | +0% | 22% | 0% |
| Q2 | 5,804 | 0.70x | +0% | 38% | 1% |
| Q3 | 7,758 | 1.00x | +0% | 20% | 0% |
| Q4 fastest | 6,782 | 1.55x | **+165%** | **82%** | 6% |
| traction>=2x | 2,560 | - | **+585%** | **100%** | 10% |

The +585% is mostly "buying before the pump" - not actionable as-is.

### Honest version (ENTER AT THE CONFIRMATION POINT)
| confirm T | n | conf age med | peak EV med | win>20% | grad |
|---|---|---|---|---|---|
| 1.5x | 6,744 | 70s | +23% | 51% | 7% |
| 2.0x | 5,467 | 76s | **+24%** | **51%** | 8% |
| 3.0x | 4,022 | 89s | +24% | 52% | 10% |
| 5.0x | 2,781 | 105s | +23% | 51% | 14% |

Reading: entering at the confirmation point (~75-105s), the median peak
capture is +23-24% at EVERY threshold, win ~51%, and graduation rate rises
with T (7% -> 14%). Compared with the launch lottery (one-shot +10% realizable
/ 18-20% win), traction confirmation is a better offensive candidate on the
win-rate axis and comparable-or-better on EV - BEFORE slippage/realizability
discounts (flat 0.05% model is optimistic at 75s; the /2 and /4 estimates give
+12% / +6% median realizable).

Caveats: peak capture is a ceiling; sparse trajectory observations bias the
joined set toward actively-traded mints; buy-at-confirmation assumes filling
at the post-pump MC.

## Live forward test: Pulse firehose tracker
`pulse_tracker.py` + `hermes-pulse-tracker.service` (60s cycle, lock-aware):
- Samples `/pulse?chains=sol` (new pump.fun pairs at 5-150s age; cards expose
  full mints via `pump.fun/coin/<mint>` links - 44 unique on first read).
- First observation = first card seen with age <=150s and MC >=$200.
- CONFIRM when MC >= 2.0x first MC within 180s -> `data/pulse_confirmed.jsonl`.
- DexScreener outcome tracking at +30m/+2h/+24h -> `data/pulse_outcomes.jsonl`.
- Smoke test 06:45: 21 cards, 19 new tracked.

This forward-tests the backtest rule on live data with real timestamps.

## Overnight callout-feed analysis (585-610 scored early-bucket rows)
- Overall: win 44.3%, mean -5.4% (1 outlier: TROLL, FDV $89B vs misparsed MC),
  median -1.3%. Blind follow-the-call is EV-NEGATIVE.
- By MC at call: <20K n=347 win 41% med -2.7% | 20-100K n=183 win 44% med
  -4.2% | **100K-1M n=60 win 58% med +4.1%** | **>1M n=19 win 63% mean +4.5%**.
- Conclusion: the feed's value is in CONFIRMATION calls (already >=$100K),
  not discovery calls. `callout_follow_trader.py` (commit 2100b7c) forward-tests
  exactly that: entry MC >=$100K, $100 stake, TP+50/SL-50/24h, fake $10k.
- 669 distinct feed callers vs 10 KOL leaderboard handles: ZERO overlap - the
  callout feed is a different (broader X-caller) population; per-caller quality
  is unmeasurable at n~1/caller, so the MC-at-call filter is the only signal.
- Parser hardening (commit deb23fb): MC suffix regex now tolerates space before
  K/M/B; MC <$500 treated as missing (TROLL 89.1 bug class).
- Scanner tab-recovery fix (~/.hermes/axiom_kol_scan.py): the app persists the
  selected tab in localStorage (`walletTrackerPageTab`); when the callout
  sampler leaves the page on Callouts, the KOLs element is absent and the
  scanner parsed callout text (0 entries for hours). Fix: force
  walletTrackerPageTab="smartMoney" + trackersPageLeftPane="wallet", navigate,
  then verify "Followers"+"PnL" present, retry KOLs/Wallet click up to 3x.
  Sampler lock rule also fixed: a LIVE holder always wins (was: steal after 60s,
  which let the sampler navigate mid-scan). Verified: 06:36 scan saved 8 KOLs.

## Realizable EV under house exit models (traction_exit_sim.py, n=3,388)
Entry AT the confirmation point (MC >= 2x first-obs), exits only at trajectory
points after confirmation, house constant-product slippage (D*ln(1+P/D),
D = sol_raised), 20-SOL stake. 11% of the subset graduates.

| strategy | mean EV/stake | median | win |
|---|---|---|---|
| one-shot-peak | **+56.8%** | -23.5% | 40.3% |
| timing-optimal | +56.9% | -23.4% | 40.3% |
| gradual-4 | +89.2% | -46.6% | 33.7% |
| gradual-8 | **+150.1%** | -35.2% | 38.1% |

Lottery baselines (filtered 20-SOL): one-shot floor +22.8%, gradual-8 ~+128.7%,
win 18.5%. => traction confirmation BEATS the lottery on mean EV (+150 vs
+129), on one-shot (+57 vs +23) and on win rate (38-40% vs 18.5%). Median is
negative at every exit: right-skewed, a few big winners carry the mean - the
same structure as the lottery, at a higher win rate. Sell-before-graduation
doctrine applies (11% graduate). The Pulse tracker forward-tests this live.

## Daemon count: 30 active hermes-* units (2026-12-16 06:46 EET)