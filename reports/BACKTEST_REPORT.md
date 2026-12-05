# Backtest Report (dry-run simulation)

Generated: 2026-12-05 | strategies: SMA 9/21 crossover, RSI 14 (30/70), MACD 12/26/9 | data: binance 1h OHLCV (public) | fees: 0.10%/leg | starting equity: 1000

NO real orders are placed. This is a simulation for review only — live trading additionally requires human approval (AGENTS.md §8).

| Strategy | Symbol | Days | Final equity | Return % | BH % | Max DD % | Trades | Wins | DD breached |
|----------|--------|------|--------------|----------|------|---------|--------|------|-------------|
| SMA | BTC/USDT | 30 | 997.9642 | -0.2036 | -44.4499 | 0.2036 | 17 | 2 | False |
| RSI | BTC/USDT | 30 | 997.6838 | -0.2316 | -44.4499 | 0.2316 | 16 | 1 | False |
| MACD | BTC/USDT | 30 | 997.6249 | -0.2375 | -44.4499 | 0.2375 | 27 | 4 | False |
| SMA | BTC/USDT | 90 | 996.9547 | -0.3045 | -46.7467 | 0.404 | 56 | 17 | False |
| RSI | BTC/USDT | 90 | 996.4177 | -0.3582 | -46.7467 | 0.3825 | 31 | 6 | False |
| MACD | BTC/USDT | 90 | 996.8695 | -0.3131 | -46.7467 | 0.4116 | 83 | 18 | False |
| SMA | ETH/USDT | 30 | 997.9801 | -0.202 | -43.4921 | 0.202 | 18 | 1 | False |
| RSI | ETH/USDT | 30 | 997.6838 | -0.2316 | -43.4921 | 0.2316 | 16 | 1 | False |
| MACD | ETH/USDT | 30 | 996.7265 | -0.3273 | -43.4921 | 0.3273 | 27 | 4 | False |
| SMA | ETH/USDT | 90 | 995.5471 | -0.4453 | -48.482 | 0.5498 | 68 | 12 | False |
| RSI | ETH/USDT | 90 | 996.4323 | -0.3568 | -48.482 | 0.4299 | 34 | 6 | False |
| MACD | ETH/USDT | 90 | 995.8284 | -0.4172 | -48.482 | 0.5121 | 80 | 21 | False |
| SMA | DOGE/USDT | 30 | 998.1691 | -0.1831 | -41.6493 | 0.1831 | 18 | 4 | False |
| RSI | DOGE/USDT | 30 | 998.6374 | -0.1363 | -41.6493 | 0.1757 | 10 | 1 | False |
| MACD | DOGE/USDT | 30 | 996.8797 | -0.312 | -41.6493 | 0.312 | 29 | 3 | False |
| SMA | DOGE/USDT | 90 | 996.0923 | -0.3908 | -52.9115 | 0.5296 | 59 | 11 | False |
| RSI | DOGE/USDT | 90 | 996.0992 | -0.3901 | -52.9115 | 0.4517 | 36 | 6 | False |
| MACD | DOGE/USDT | 90 | 995.3954 | -0.4605 | -52.9115 | 0.52 | 82 | 19 | False |

## Chunk Stability (168-bar chunks)

Each window is split into independent chunks with equity reset — a robustness view across market regimes (walk-forward style).

| Strategy | Symbol | Days | Chunks | Positive | Mean % | Best % | Worst % |
|----------|--------|------|--------|----------|--------|---------|---------|
| SMA (chunked) | BTC/USDT | 30 | 5 | 0 | -0.0392 | 0.0 | -0.0746 |
| RSI (chunked) | BTC/USDT | 30 | 5 | 1 | -0.0413 | 0.0539 | -0.0941 |
| MACD (chunked) | BTC/USDT | 30 | 5 | 0 | -0.0473 | -0.006 | -0.1171 |
| SMA (chunked) | BTC/USDT | 90 | 13 | 3 | -0.0199 | 0.058 | -0.0731 |
| RSI (chunked) | BTC/USDT | 90 | 13 | 5 | -0.0195 | 0.0306 | -0.1099 |
| MACD (chunked) | BTC/USDT | 90 | 13 | 2 | -0.0252 | 0.0709 | -0.0668 |
| SMA (chunked) | ETH/USDT | 30 | 5 | 0 | -0.0397 | -0.0021 | -0.0859 |
| RSI (chunked) | ETH/USDT | 30 | 5 | 1 | -0.0295 | 0.0979 | -0.111 |
| MACD (chunked) | ETH/USDT | 30 | 5 | 0 | -0.0608 | -0.0253 | -0.1459 |
| SMA (chunked) | ETH/USDT | 90 | 13 | 1 | -0.0325 | 0.0716 | -0.0799 |
| RSI (chunked) | ETH/USDT | 90 | 13 | 3 | -0.0254 | 0.0574 | -0.1757 |
| MACD (chunked) | ETH/USDT | 90 | 13 | 2 | -0.0313 | 0.0582 | -0.1022 |
| SMA (chunked) | DOGE/USDT | 30 | 5 | 0 | -0.0402 | -0.003 | -0.0756 |
| RSI (chunked) | DOGE/USDT | 30 | 5 | 2 | -0.0125 | 0.0286 | -0.0659 |
| MACD (chunked) | DOGE/USDT | 30 | 5 | 1 | -0.0606 | 0.0215 | -0.1402 |
| SMA (chunked) | DOGE/USDT | 90 | 13 | 3 | -0.0257 | 0.115 | -0.1023 |
| RSI (chunked) | DOGE/USDT | 90 | 13 | 4 | -0.025 | 0.0615 | -0.1538 |
| MACD (chunked) | DOGE/USDT | 90 | 13 | 1 | -0.0381 | 0.0008 | -0.0882 |

## Notes
- SMA: buy on fast/slow cross-up, flat on cross-down. RSI 14: buy on recovery above 30, flat on cooling below 70. MACD 12/26/9: buy when the MACD line crosses above its signal line, flat when it crosses below.
- Fills at next bar open (no lookahead); intrabar SL/TP use bar low/high with stop-loss checked first (conservative).
- Position sizing: RiskManager max_position_pct of current equity; stops/targets/drawdown per config.RISK_LIMITS.
- Chunk Stability: independent per-window runs (equity resets each chunk); positive-chunk count is the key robustness signal.
- BH %: buy & hold benchmark over the same window (first open to last close, no fees) — context for whether the strategy beats passive holding.
- Results are heuristic evidence for review, not a profitability claim.
