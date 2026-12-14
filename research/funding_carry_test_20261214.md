# Perp funding-rate carry test (2026-12-14)

Tested whether delta-neutral funding carry pays on Binance perps
(public fapi, no key, free per §8). funding_carry_test.py +
data/funding_<SYM>.json caches.

## Result: real carry, but regime-dependent and procyclical

Full period 2024-01-01 .. 2026-12-14 (~3 years, 3,236 funding periods):

| symbol | mean 8h | annualized | % positive | cumulative |
|--------|---------|-----------|-----------|-----------|
| BTC    | 0.0063% | 6.9%      | 85.1%     | +20.3%    |
| ETH    | 0.0062% | 6.8%      | 83.8%     | +20.0%    |
| SOL    | 0.0043% | 4.7%      | 69.0%     | +13.8%    |
| XRP    | 0.0057% | 6.2%      | 73.6%     | +18.4%    |
| DOGE   | 0.0066% | 7.2%      | 78.5%     | +21.4%    |

## Year-by-year (the real test)

| symbol | 2024 (bull) | 2025 | 2026 (bear) |
|--------|------------|------|-------------|
| BTC    | +11.9% (92% pos) | +5.1% (87%) | +3.3% (76%) |
| ETH    | +13.0% (96%)     | +4.9% (84%) | +2.2% (71%) |
| SOL    | +13.6% (90%)     | +0.4% (61%) | −0.2% (56%) |
| DOGE   | +14.0% (90%)     | +4.3% (75%) | +3.2% (70%) |

## Verdict

- Carry is REAL: positive in 69-85% of periods, ~5-7%/yr full-cycle.
- But PROCYCLICAL: 12-14%/yr in the 2024 bull, 2-3%/yr in the 2026 bear.
  It pays most exactly when momentum is strongest — so carry and the
  momentum edge are CORRELATED through the market regime, not independent.
  Combining them diversifies less than the labels suggest.
- SOL flipped negative in 2026 (−0.2%) — the weakest carry.
- This is DEFENSIVE income, not an offensive edge. It does not answer the
  offensive-edge question; it is a candidate market-neutral sleeve.

## Implication for the paper trader

A funding-carry sleeve (long spot + short perp, collect funding) would add
~2-7%/yr depending on regime, market-neutral. But because it is
procyclical with the momentum sleeves, it would not reduce portfolio
drawdowns much in a crash (both legs weaken together). Lower priority than
the momentum forward-test now running.