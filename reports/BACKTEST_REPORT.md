# Backtest Report (dry-run simulation)

Generated: 2026-12-05 | strategy: SMA 9/21 crossover | data: binance 1h OHLCV (public) | fees: 0.10%/leg | starting equity: 1000

NO real orders are placed. This is a simulation for review only — live trading additionally requires human approval (AGENTS.md §8).

| Symbol | Days | Final equity | Return % | Max DD % | Trades | Wins | DD breached |
|--------|------|--------------|----------|---------|--------|------|-------------|
| BTC/USDT | 30 | 997.9642 | -0.2036 | 0.2036 | 17 | 2 | False |
| BTC/USDT | 90 | 996.9547 | -0.3045 | 0.404 | 56 | 17 | False |
| ETH/USDT | 30 | 997.9801 | -0.202 | 0.202 | 18 | 1 | False |
| ETH/USDT | 90 | 995.5471 | -0.4453 | 0.5498 | 68 | 12 | False |
| DOGE/USDT | 30 | 998.1841 | -0.1816 | 0.1816 | 18 | 4 | False |
| DOGE/USDT | 90 | 996.0923 | -0.3908 | 0.5296 | 59 | 11 | False |

## Notes
- Fills at next bar open (no lookahead); intrabar SL/TP use bar low/high with stop-loss checked first (conservative).
- Position sizing: RiskManager max_position_pct of current equity; stops/targets/drawdown per config.RISK_LIMITS.
- Results are heuristic evidence for review, not a profitability claim.
