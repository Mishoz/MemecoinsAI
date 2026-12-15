# CEX new-listing pump test — 2026-12-15

Tests the CEX-listing-pump lead: do new Binance spot listings rise from the
open, and is that rise realizable? Built `listing_pump_test.py` (free/keyless,
Binance public REST). Source of listings: Binance CMS catalog 48 ("New
Cryptocurrency Listing"), filtered to genuine `Binance Will List X (TICKER)`
announcements (excludes Resume / bStocks / stock-options / spot-pair noise).

## Cohort
66 genuine new spot listings, 2023-03 -> 2026-12 (expanded from the initial
n=21 by deepening announcement pagination to 60 pages). Spans notable tokens
and majors: TNSR, ME, DYM, JTO, NEIRO, EIGEN, WLD, JUP, STRK, TON, TAO, ARB,
WIF, ORDI, BLUR, TRUMP, AERO, HYPE, MEGA, plus stablecoins (FDUSD, EURI, AEUR,
RLUSD) and large caps. Each anchored to its first trading candle (TICKERUSDT,
1h), with an ANCHOR GUARD: the first candle must sit within [-7d, +90d] of the
announcement, so truncated history or delist/relist tokens are excluded (0 were
skipped — Binance retains full 1h history back to 2023, so all 66 anchored).

## Aggregate returns from the listing open (n=66)
| horizon | median | mean | positive |
|---|---|---|---|
| +1h  | +58.0% | +357.7% | 58/66 (88%) |
| +4h  | +53.6% | +350.8% | 58/66 (88%) |
| +24h | +49.9% | +375.8% | 57/66 (86%) |
| +72h | +47.8% | +369.6% | 57/66 (86%) |
| peak-72h | +141.6% | — | — |

The verdict is now statistically robust (88% win over 66 listings, not 90% over
21). The mean (+358-376%) is carried by an even fatter tail than the n=21 sample
showed: TNSR +6223% @24h (peak +8863%), ME +1700%, DYM +2955%, JTO +2227%,
NEIRO +1197%, WLD +1240%, JUP +1876%, EIGEN +1236%, STRK +806%. Losers are
stablecoins/pegged or pre-priced majors: FDUSD 0%, EURI -1%, AEUR -0.4%,
BNSOL -0.1%, TIA -20% @24h.

## The +168h drift (new in the expanded cohort)
Buying at the first hourly close and holding LONG drifts down:
| hold | median | mean | positive |
|---|---|---|---|
| +4h  | -0.2% | +0.0% | 29/66 (44%) |
| +24h | -2.5% | -2.5% | 27/66 (41%) |
| +72h | -8.5% | -2.6% | 21/66 (32%) |
| +168h| -15.0%| -4.2% | 22/65 (34%) |

So the ~1.7x stabilization level is NOT durable: past a week the median listing
gives back the entire pump (-15%). Hold-the-listing is only +EV if you exit
within the first few days; a week-plus hold is -EV.

## THE CRITICAL NUANCE — it is a FIRST-MINUTE event
Pump timeline (median price / first-trade price):
- minute 0: 1.00x  ->  minute 1: 2.00x  ->  minute 2: 2.01x (peak)
- minute 5: 1.54x  ->  minute 15-60: ~1.6-1.7x (stabilizes)  ->  minute 240: 1.63x

The token DOUBLES in the first minute, peaks at minute 1-2, pulls back ~25%,
then trades flat at ~1.7x. The "+70% at +1h" is just the stabilization level,
NOT a gradual climb.

Realizability by execution speed (buy at minute N close, hold to +4h):
- enter @min 1:  median -1.8%  (38% positive)  <- buying the 2.0x peak
- enter @min 5:  median +0.5%  (52%)
- enter @min 15: median +0.2%  (52%)
- enter @min 60: median -0.8%  (43%)

Buying at the first hourly close (a price retail can certainly get) gives the
edge away: median -1% to -10%, win rate collapses to 29-43%. The +70% is only
captured by buying AT or NEAR the first trade (minute 0).

## VERDICT
The CEX-listing pump is REAL and LARGE (doubles in minute 1; 90% of listings
positive at +1h/+24h; median +63-70%), but it is a FIRST-MINUTE SPEED EVENT:
- To capture it you must buy at/near the opening trade (first seconds) and sell
  into the minute-1/2 spike (~2.0x) or the ~1.7x stabilization.
- A slow poller (15s+) buys the 2.0x peak or the flat 1.7x and captures little
  to nothing (median -1% to -10%).
- This is an EXECUTION edge, not a hold edge. Unlike the launch lottery (a
  hold-the-winners edge that is realizable at leisure), the listing pump demands
  second-level execution at the opening bell, where bots compete hardest.

## Caveats
- n=66 (robust); still all Binance "Will List" seed-tagged notable tokens /
  majors — not a random sample of marginal listings. Stablecoins (FDUSD/EURI/
  AEUR/RLUSD) are in the population and do not pump; they are honest dilutors
  of the median, not errors.
- Entry at the very first trade may be partly unrealizable (bot competition at
  the open); the realistic capture is between "+58% (first trade)" and "-0.2%
  (first hourly close)".
- Binance-specific (largest venue); smaller-exchange listings may differ.
- Sell timing matters: hold-to-+24h = +50% median, but the peak (+142%) needs
  minute-level timing, and a week-plus hold drifts to -15%.

## Status — the fast trader is BUILT (2026-12-15)
`listing_pump_trader.py` + `hermes-listing-pump-trader.service` (active): it
polls the announcement feed, watches pending listings' 1m klines for the opening
bell, BUYS AT THE FIRST OBSERVED CLOSE (a realistic fast-poller fill, not the
perfect first trade), logs `exec_gap` (fill vs first trade) and `capture`
(fill -> +1h sell), and is freshness-gated so historical listings are backfilled
not bought. It is the live test of where between "+58%" and "-0.2%" the real
capture lands. New listings are rare (~1.5/month), so n grows slowly; the value
is actual fill data, not throughput.