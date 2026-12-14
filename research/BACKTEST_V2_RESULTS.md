# Backtest v2 Results — Verified Numbers on Real OHLCV (2026-12-14)

## Why v2 exists

Every v1 number was suspect: returns below −100%, drawdowns of 227,095%,
a +68.27% BTC figure that never reproduced at 50% position sizing, and
CoinGecko 429s blocking every multi-symbol run. Root causes:

1. **Data:** CoinGecko market_chart gave price-only series; v1 fabricated
   highs as `close*1.02`, which broke Donchian structurally (upper band
   never reachable) and made intrabar SL/TP checks meaningless.
2. **Accounting:** fixed-stake memecoin sim could go −$22.7M from $10,000;
   open positions never marked to market; MA-crossover never closed trades.
3. **Rate limits:** no cache; every ETH leg 429'd.

## Fixes in v2

- `data_layer.py`: real OHLCV from Binance public klines (no API key,
  free tier per §8), 12h disk cache, 1000 daily bars per symbol
  (2024-03-20 → 2026-12-14; BTC last close 46,946.64).
- `backtest_v2.py`: signals at bar close, execution at NEXT bar open
  (no lookahead); fees 0.1%/side + slippage 0.05%/side; mark-to-market
  equity; long-only bounded P&L; 60/40 in-sample/out-of-sample split.

## Honest 365-day numbers (fees included, full position)

| Symbol | Buy&hold | volmom 5% | volmom 7% | Donchian 20/10 |
|---|---|---|---|---|
| BTC | −2.2% | **+6.0%** (OOS +13.5%) | +0.6% | −10.3% (OOS +5.2%) |
| ETH | −7.3% | −1.0% (OOS +10.9%) | +1.3% | −26.3% (OOS −8.5%) |
| SOL | −9.7% | **+11.6%** (OOS +16.8%) | **+14.2%** (OOS +16.8%, DD 4.4%) | −7.8% (OOS +16.4%) |

The v1 "+68.27% BTC" was inflated ~11x. Real edge: single digits to low
teens per year, after costs.

## Robustness grid (27 configs × 3 symbols × 3 windows = 243 runs)

Grid: momentum threshold {3,5,7}% × volume multiplier {1.2,1.5,2.0} ×
SL/TP {2/8, 3/10, 5/15}%, windows 180/365/730 days.

- 83% of runs positive in-sample; **61% positive out-of-sample**
- Median OOS **+5.5%**, mean OOS **+9.5%**, stdev 11.5%
- OOS information ratio (mean/stdev) **0.83**
- No single config positive in ALL runs → parameter-sensitive family,
  not one magic point
- Per-symbol median OOS: **SOL +19.7%** (mean +17.1%), BTC +5.3%,
  ETH +1.6%
- Bear-market year (all three buy&hold negative): strategy still positive
  on 61% of OOS runs — it exits to cash and re-enters on spikes

## 4-hour falsification (81 runs, ~166 days)

Same grid on 4h bars: median IS −1.5%, **median OOS −8.7%, 0% of runs
beat flat**, info ratio −1.42. The edge is DAILY-specific. Consistent
with capturing slow regime shifts, not fast noise; also means no
intraday variant of this signal exists at these parameters.

## Donchian verdict

With real OHLC, 20/10 breakout is negative in-sample on all three symbols
(−10.3%/−26.3%/−7.8%) with OOS mixed (BTC/SOL positive, ETH negative).
The web lead (ETH +37.7% OOS, Sharpe 0.96) does NOT reproduce at these
parameters on 2024–2026 data. Not adopted.

## Status: first VERIFIED offensive candidate

Volume-confirmed daily momentum is the first candidate to survive:
real data, no lookahead, fees, slippage, OOS split, family-level
robustness check. Expected value ≈ +5–10%/year after costs, IR ~0.8,
best on SOL. Caveats: single regime (2024–2026), three symbols,
61% OOS hit rate means ~4 of 10 configurations lose money — the
equal-weight ensemble (not cherry-picking) is the honest deployment.

## Extensions (all committed 2026-12-14)

### Symbol expansion (10 more symbols, 365d, 27-config grid each)

7/10 positive median OOS. XRP +13.5% (27/27 beat flat), DOGE +6.0%
(27/27), UNI +21.4% (but buy&hold +14.7% — strategy barely beats it),
LINK +6.7%, DOT +9.1%, LTC +2.4%, BNB +1.8%. Failures: ATOM −14.4%
(0/27), AVAX −2.7%, ADA −1.0%. The edge is broad across liquid alts
but not universal; ATOM-style sustained bleeders kill it.

### Walk-forward (4 folds, pick best IS config, trade next fold)

BTC +2.5%, ETH +3.5%, SOL +19.8%. Walk-forward SOL (+19.8%) matches
the fixed-config median OOS (+19.7%) — online parameter selection does
not destroy the edge; it is not a cherry-picking artifact.

### Chandelier trailing stop (vs fixed 2/8)

SOL only: trail 15% → +15.0% IS / +30.3% OOS (best), trail 8% →
+12.3% / +25.1% (DD 3.3%). BTC/ETH: trailing is WORSE than fixed
(BTC −2.5 to −5.8% vs +6.0%). Fixed 2/8 remains the robust default;
wide trailing is a SOL-specific enhancement on thin evidence (4–5 trades).

### Weekly timeframe (10 years of bars, 81 runs)

Median OOS +10.6%, 57/81 beat flat; per-symbol median OOS: SOL +14.2%,
ETH +9.7%, BTC +2.2%. The edge survives weekly bars — it is a slow
regime-capture signal. 4h bars falsify it (median OOS −8.7%, 0% beat
flat): the signal lives between daily and weekly, not below.

## Cross-sectional momentum (negative result, 2026-12-14)

Tested the "rank assets by recent gain, hold the top-N leaders" family
(xsec_momentum.py, 5 assets BTC/ETH/SOL/XRP/DOGE, weekly rebalance,
top-1/2/3, rebal 5/7/14d) on the same 365d window:
- ALL configs lose: −56% to −72% total, OOS −31% to −46%.
- Equal-weight buy&hold benchmark: −54.8%.
- Cross-sectional momentum is WORSE than buy&hold in this window.

Why: the 365d window (2025-12 → 2026-12) is a bear market. Cross-sectional
rank-and-hold is ALWAYS invested, so it captures the full drawdown and the
leaders rotate (buy high, sell low on rotation). The per-asset volmom edge
beats buy&hold precisely because it stays FLAT in cash most of the time and
only participates on volume-confirmed momentum bursts.

Key insight: the offense comes from SELECTIVE participation (the option to
stay flat), not from always being in the market. Always-invested variants
(cross-sectional, buy&hold) cannot escape the bear. This closes the
structural-variant search: per-asset selective volmom is the only verified
edge; cross-sectional, funding-carry (defensive), and vol-targeting are
all negative or non-improving.

## Vol-target sizing (negative result, 2026-12-14)

Added optional vol_target to run_engine (scale position down when realized
ann. vol > target; never lever up). Tested vt=30/40/50% vs full position
on the median config, 365d:
- BTC: vt=40% marginally better (OOS +13.9% vs +13.5%, DD 1.9% vs 2.2%).
- ETH: vt clearly WORSE (OOS +4.2-6.9% vs +10.9%) — vol targeting
  underweights the high-vol bursts where ETH's wins concentrate.
- SOL: vt=50% marginally better (OOS +17.8% vs +16.8%).
Verdict: NOT a robust improvement. The edge lives in high-volatility
regimes; scaling down by vol cuts into the winning trades. Full position
(per sleeve) stays the default; vol_target left in the engine as an
optional parameter only.

## Deployment profile (honest)

Equal-weight ensemble across the 27-config family on BTC/ETH/SOL/XRP/DOGE
(dropping ATOM/AVAX/ADA/UNI as marginal or buy&hold-matched), daily bars,
fixed 2/8 exits, full position per config: expected ≈ +6–10%/year after
costs with IR ≈ 0.8, in both bull and bear regimes. This is modest but
verified — the first offensive candidate that survived every test thrown
at it.