# CEX new-listing pump test — 2026-12-15

Tests the CEX-listing-pump lead: do new Binance spot listings rise from the
open, and is that rise realizable? Built `listing_pump_test.py` (free/keyless,
Binance public REST). Source of listings: Binance CMS catalog 48 ("New
Cryptocurrency Listing"), filtered to genuine `Binance Will List X (TICKER)`
announcements (excludes Resume / bStocks / stock-options / spot-pair noise).

## Cohort
21 genuine new spot listings, 2025-10 -> 2026-12 (seed-tagged notable tokens:
MON, HYPE, AERO, MEGA, GENIUS, AIGENSYN, CHIP, CFG, KAT, ESP, ZAMA, SENT,
FOGO, BANK, GIGGLE, ASTER, PREDICT, MARSCOIN, RE, RLUSD, ROBO). Anchored each
to its first trading candle (TICKERUSDT, 1h and 1m).

## Aggregate returns from the listing open (n=21)
| horizon | median | mean | positive |
|---|---|---|---|
| +1h  | +70.3% | +139.8% | 19/21 (90%) |
| +4h  | +62.3% | +132.2% | 19/21 (90%) |
| +24h | +63.1% | +169.8% | 19/21 (90%) |
| +72h | +48.0% | +168.2% | 17/21 (81%) |
| peak-72h | +144.3% | — | — |

Big winners: RE +1403% @24h (peak +2089%), CHIP +698% @24h, GIGGLE +241%,
MEGA +184%, PREDICT +177%. Losers: BANK -35% @24h, MON -2% (pumped then faded),
RLUSD +0.1% (stablecoin, no pump).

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
- n=21 (real but small); all seed-tagged NOTABLE tokens (attention/quality
  driven) — not necessarily representative of marginal listings.
- Entry at the very first trade may be partly unrealizable (bot competition at
  the open); the realistic capture is between "+70% (first trade)" and "-1%
  (first hourly close)".
- Binance-specific (largest venue); smaller-exchange listings may differ.
- Sell timing matters: hold-to-+24h = +63% median, but the peak (+144%) needs
  minute-level timing.

## Next (if pursued)
A fast listing-trader daemon: detect upcoming listings from the announcement
feed, buy at the opening bell (second-level poll for the first hour), sell into
the minute-1/2 spike. Requires second-level execution to be more than a scalps
of the stabilization level. Decide whether that execution burden is worth it
versus the lottery's leisurely hold-the-winners edge.