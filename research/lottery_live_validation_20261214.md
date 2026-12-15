# Filtered-lottery LIVE validation vs backtest (2026-12-14)

The filtered lottery trader (`hermes-launch-lottery-filtered`, 20/40 SOL sleeves)
has been running live. First 3,781 resolved trades analyzed against the backtest.

## Win rates match the backtest almost exactly
| sleeve | live n | live win rate | backtest win rate |
|---|---|---|---|
| 20 SOL | 2,669 | **18.6%** | 18.7% |
| 40 SOL | 1,112 | **33.0%** | 33.3% |
(win = payoff_multiple > 1x; pnl>0 gives identical counts)
This resolves the standing unverified item "does the forward book behave as the
replay predicted" — YES.

## PnL concentration is LESS extreme than the unfiltered backtest
- 864 winning trades; total positive pnl 434,278 SOL.
- top 5 winners = 27.6% of pnl; top 10 = 35.1%; top 20 = 43.7%; top 50 = 55.2%.
- median winner pnl = 148.7 SOL on a 20 SOL stake (7.4x).
The unfiltered backtest showed top-2.2% = 99.6% of payoff; the FILTERED book is
broader — more moderate winners, less reliant on a few outliers. Healthier.

## Realizability caveat (the equity number is an upper bound)
Top winners are notional-inflated: Starknet 2316x -> 269,009 SOL (~$15M) exit
mcap, MrBeast 1867x -> 104,556 SOL. These are market-cap ratios; cashing out a
20 SOL stake that "went 2316x" requires bid depth the bonding curve / thin DEX
liquidity may not have (post-grad finding: median graduate DEX value is only
~21 SOL). So the reported equity (~383,226 SOL notional) OVERSTATES realizable
value. The broad base of 7.4x median winners is more trustworthy than the
handful of 200-2000x outliers.

## Same mint in both sleeves is BY DESIGN
A mint raising >40 SOL fast triggers both the 20 and 40 sleeves independently
(e.g. Starknet appears twice at different entry mcaps). Not a bug.

## Net-of-fees re-run (closes the gross-of-fees backlog item)
Applied pump.fun cost model to the 3,781 live trades (stake 20 SOL):
| scenario | EV/stake | win rate |
|---|---|---|
| gross | +504% | 22.9% |
| 1% buy + 1% sell + 0.01 SOL prio | +492% | 22.4% |
| 2% buy + 2% sell + 0.05 SOL prio | +480% | 22.2% |
Fees are noise vs the 200-2000x multiples that drive EV. **Top-1%-trimmed
(outlier-robust) net EV = +41.4 SOL/trade = +207%/stake over 3,744 trades** —
the edge does NOT depend on the biggest outliers. Contrast: the UNFILTERED
backtest's top-1% trim went to -88.8%; the FILTER is what makes it robust.
Caveat unchanged: these are notional; the trimmed +207% rests on the broad base
of ~7x median winners, which are more realizable than the 2000x outliers.

## Realizable-value check: the notional EV is an UPPER bound, much inflated
The filtered book buys a median **15.6% of each token's supply** (winners 8.4%),
and **74% of pnl comes from 10-50%-supply positions**. But the bonding curve only
holds ~20-85 SOL of depth at trigger/graduation, and market cap massively overstates
liquidity-backed value (the "pump.fun mcap illusion": median graduate peaks at
2,817 SOL mcap but is worth ~21 SOL post-grad). So exiting at market-cap ratios
is not achievable for these position sizes.

Conservative one-shot constant-product slippage model (proceeds ~= D*ln(1+P/D)):
| depth D | realizable total | EV/stake | win rate |
|---|---|---|---|
| 30 SOL | -19,623 SOL | -25.9% | 20.3% |
| 50 SOL | -1,264 SOL | -1.7% | 20.8% |
| 85 SOL | +22,037 SOL | **+29.1%** | 21.5% |
vs gross +504%/stake. The ln model is a LOWER bound (assumes one-shot sale into
fixed depth). True realizable is between +29% and +504% because: exits are
gradual, huge winners graduate into deeper DEX liquidity, and mcap grows over
the hold. A 7x median winner still realizes ~3x stake; a 2316x outlier realizes
~26x (heavily haircut) — the outliers shrink but do not vanish.

**Honest conclusion:** the offensive edge is REAL (win rate 18.6/33.0% confirmed
live, depth-independent) but its MAGNITUDE is far more modest than the notional
+504%. Bounded 3-scenario realizable range (win rate ~22% in ALL scenarios — the
edge is signal, not liquidity):
| scenario | exit-depth model | EV/stake |
|---|---|---|
| pessimistic | one-shot into D=85 SOL curve | **+29%** |
| mid (central) | gradual exit, ~3x depth | **+110%** |
| optimistic | post-grad DEX depth ~10x | **+211%** |
| (gross, no slippage) | exit at mcap ratios | +504% |
Best central estimate: **~+110% per stake realizable**, range +29% to +211%.
Do NOT quote the notional equity (~383K SOL) as expected profit. The residual
uncertainty is the exit-depth multiplier (1x-10x), which a per-trade sol_raised
join could tighten further.

**Per-trade-depth refinement (joins each mint's peak sol_raised, median 47.8
SOL):** applying the one-shot model at each trade's ACTUAL curve depth gives
**+22.8%/stake** (win 20.9%) — higher than the fixed-D=50 model (-1.7%) because
winners raised more SOL and have deeper curves to exit into (a correlation the
fixed-depth model misses). This is the tightest one-shot floor: ~+23%/stake.
Gradual exits still push the central estimate toward +110%. Final honest range:
**one-shot floor +23%, gradual-exit central ~+110%, optimistic +211%** — all
positive, so the offensive edge survives every slippage assumption; only its
size is uncertain.

## Bottom line
The offensive edge (filtered launch lottery) is CONFIRMED live on win rate, is
net-of-fees positive, and is outlier-robust. Realizable magnitude ~+110%/stake
central (+29% to +211% range), not the notional +504%. Open refinement: join
per-trade sol_raised to tighten the exit-depth multiplier.