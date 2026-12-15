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

## Bottom line
The offensive edge (filtered launch lottery) is CONFIRMED live on win rate, is
net-of-fees positive, and is outlier-robust. The only open question is
realizable-vs-notional value of the very biggest winners (needs a depth/slippage
model) — not a signal, fee, or fragility problem.