# Backtest Report (dry-run simulation)

Generated: 2026-12-05 | strategies: SMA 9/21 crossover + RSI 14 (30/70) | data: binance 1h OHLCV (public) | fees: 0.10%/leg | starting equity: 1000

NO real orders are placed. This is a simulation for review only — live trading additionally requires human approval (AGENTS.md §8).

| Strategy | Symbol | Days | Final equity | Return % | Max DD % | Trades | Wins | DD breached |
|----------|--------|------|--------------|----------|---------|--------|------|-------------|
| SMA | BTC/USDT | 30 | 997.9642 | -0.2036 | 0.2036 | 17 | 2 | False |
| RSI | BTC/USDT | 30 | 997.6838 | -0.2316 | 0.2316 | 16 | 1 | False |
| SMA | BTC/USDT | 90 | 996.9547 | -0.3045 | 0.404 | 56 | 17 | False |
| RSI | BTC/USDT | 90 | 996.4177 | -0.3582 | 0.3825 | 31 | 6 | False |
| SMA | ETH/USDT | 30 | 997.9801 | -0.202 | 0.202 | 18 | 1 | False |
| RSI | ETH/USDT | 30 | 997.6838 | -0.2316 | 0.2316 | 16 | 1 | False |
| SMA | ETH/USDT | 90 | 995.5471 | -0.4453 | 0.5498 | 68 | 12 | False |
| RSI | ETH/USDT | 90 | 996.4323 | -0.3568 | 0.4299 | 34 | 6 | False |
| SMA | DOGE/USDT | 30 | 998.1691 | -0.1831 | 0.1831 | 18 | 4 | False |
| RSI | DOGE/USDT | 30 | 998.6374 | -0.1363 | 0.1757 | 10 | 1 | False |
| SMA | DOGE/USDT | 90 | 996.0923 | -0.3908 | 0.5296 | 59 | 11 | False |
| RSI | DOGE/USDT | 90 | 996.0992 | -0.3901 | 0.4517 | 36 | 6 | False |

## Notes
- SMA: buy on fast/slow cross-up, flat on cross-down. RSI 14: buy on recovery above 30, flat on cooling below 70.
- Fills at next bar open (no lookahead); intrabar SL/TP use bar low/high with stop-loss checked first (conservative).
- Position sizing: RiskManager max_position_pct of current equity; stops/targets/drawdown per config.RISK_LIMITS.
- Results are heuristic evidence for review, not a profitability claim.
