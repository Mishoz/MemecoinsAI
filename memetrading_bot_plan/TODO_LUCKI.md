# Lucki's Task List (Phase 1)

## Current Focus: Foundation & Basic Trading
- [x] Initialize git repository (if not already done).
- [x] Set up Python environment (venv/conda).
- [x] Create `requirements.txt` with `ccxt`, `pandas`, `sqlalchemy`.
- [x] Implement `exchange_connector.py` for Binance and MEXC.
- [x] Implement `market_data_stream.py` for real-time price updates.
- [x] Implement `order_executor.py` for basic buy/sell functions.

## References
- Project Plan: [PROJECT_PLAN.md](./PROJECT_PLAN.md)
- [x] Fix `sentiment_analysis.py` and create tests for sentiment analysis.

## Completed Beyond Phase 1 (feature/p0-p1-foundation, 2026-12-05)
- [x] P0: Remove debris (`test_commit.txt`, `sync_repo.sh`, `simple_test.py`, `test_order.py`) — `ae394e0`
- [x] P1: Config layer (exchange registry, risk limits, allowlist, dry-run default) — `cfda4bf`
- [x] P1: Order executor dry-run-by-default (paper fills; live requires explicit opt-in) — `6c4a24a`
- [x] P1: SQLAlchemy persistence (trades + ticker snapshots, SQLite default) — `3d22ce8`
- [x] P1: Real sentiment MVP — CoinGecko momentum proxy, no fake X/Telegram claims — `e18d801`
- [x] P1: Test suite — 98 offline tests, network tests skip gracefully — `3b7a3ef` + later commits
- [x] P2: Risk manager (position sizing, SL/TP, drawdown guard) — `c560790`
- [x] P2: Backtest harness (SMA crossover, next-bar fills, intrabar SL/TP, dry-run only) — `c560790`
- [x] P2: Telegram alerting (stdlib Bot API; log-only degradation when unconfigured) — `4cf0653`
- [x] P3: Hot-token scanner (Binance 24h movers + CoinGecko trending) — `9399ea2`
- [x] P3: Terminal dashboard (trades, stats, live allowlist prices) — `9399ea2`
- [x] P3: Rug-check MVP (DexScreener heuristics; triage input, not a guarantee) — `9399ea2`
- [x] WebSocket streaming (ccxt.pro watch_ticker with REST-polling fallback) — this branch
- [x] Backtest report matrix (reports/BACKTEST_REPORT.md, 3 symbols × 30/90d × 3 strategies) — this branch
- [x] RSI strategy for backtest harness (Wilder 14, 30/70 bands, offline tests) — `5aa7f89`
- [x] MACD strategy for backtest harness (12/26/9 signal-line cross, offline tests) — this branch
- [x] Chunked walk-forward-style validation (`--chunks`, report stability table) — `c5cdd1a`
- [x] Trades CSV export (`persistence.py --export`) — `1a36666`
- [x] Multi-exchange scanner (`--exchange all`, Binance+MEXC merge) — `1dc7e5f`
- [x] Dashboard `--movers` section — `081bddb`
- [x] Persistence glue: executor records every fill (paper/live) to SQLite — `820b3ce`
- [x] Sentiment proxy adds 7d sustained-momentum window — `4cf9416`
- [x] Buy & hold benchmark column (BH %) in backtest report — `54b74ed`
- [x] Ticker-snapshot recording in the stream (`--record`, REST + WS) — `15c9a4b`
- [x] Dashboard `--snapshots` section (recorded ticker history) — `82b2312`
- [x] Rug-check `--allowlist` batch mode — `641e982`
- [x] `sentinel.py` one-cycle orchestrator (movers → sentiment → alerts → rug) — `59ed649`
- [x] Scanner/sentinel `--min-volume` liquidity filter — `ce04003`, `e0da3cd`
- [x] RiskManager ATR stops + volatility-targeted sizing — `963f5e0`
- [x] Backtest `--vol-sizing` mode (ATR-sized entries) + NaN ATR guards — `dbf4048`
- [x] Backtest `--atr-stop MULT` mode (ATR-based stop-loss) — `9a66368`
- [x] `watcher.py` sniper drop/spike watcher (WS-first, rolling window, cooldown, Telegram) — `9aeb5c5`
- [x] `pumpfun_scanner.py` real-time pump.fun fresh-launch sniper (PumpPortal WS push ~1-5 s latency + delayed re-analysis; on-chain CreateEvent fallback; dual-layout mint-authority rug checks; transparent scoring) — `c19b8b1`
- [x] `market_study.py` chart-behaviour study (90d OHLCV: pump/dump stats, retrace, volume-lead, BTC corr) + `reports/MEMECOIN_MARKET_STUDY.md`
- Test suite now 230 passing locally; CI green on every push.

### Still open
- [ ] AGENTS.md §4 stale claims + §9 checkboxes need updating — write blocked by the
      protected-file consent gate (approval prompt timed out); corrections flagged in
      PR #2 body instead.
- [ ] Live trading: forbidden until risk module + backtest report reviewed and humans
      (Maloneam / Hristo Botev) approve (AGENTS.md §8).
- [ ] True X/Telegram sentiment feeds (Phase 2, needs API access decisions).