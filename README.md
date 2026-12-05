# MemecoinsAI 🚀

**MemecoinsAI** is an AI-driven ecosystem designed to revolutionize how we analyze, track, and trade the memecoin market. By combining advanced social sentiment analysis, on-chain data monitoring, and automated risk management, we aim to turn speculative noise into actionable intelligence.

## 🛠 Project Architecture
Our repository is organized into specialized modules:
- **`description/`**: Project overview, collaboration protocols, and high-level research.
- **`research/`**: Deep-dives into market trends, data analysis, and competitive intelligence.
- **`development/`**: Technical specifications, API schemas, and environment configurations.
- **`docs/`**: User guides, installation manuals, and community documentation.
- **`tests/`**: Automated test suites and quality assurance.

## 📈 Key Features (In Development)
- **Real-time Social Velocity Tracking:** Monitor momentum across X, Telegram, and Reddit.
- **Smart Money Wallet Analysis:** Track "whale" behaviors and influence patterns.
- **Rug-Pull Detection Suite:** Automated contract analysis and liquidity monitoring.
- **Multi-Chain Arbitrage:** Cross-chain liquidity analysis and automated trade routing.
- **Position Sizing Engine:** Automated risk management based on the "Barbell Model."

## 🧰 Current Tools (working, dry-run by default)
- **`watcher.py`** — sniper watcher: always-on WebSocket price monitoring for a watchlist (`--symbols` or `--allowlist`); fires the moment a pair drops `--drop-pct`% inside the `--window` rolling window (optional `--spike-pct`), per-symbol `--cooldown`, `--alert` to Telegram, `--json` event stream, `--duration` for bounded runs. Read-only, never orders.
- **`pumpfun_scanner.py`** — fresh-launch sniper: catches pump.fun memecoin launches the moment they appear. Default `--source portal` streams the keyless PumpPortal WebSocket push feed (~1-5 s latency, verified live); each launch is emitted immediately and re-analyzed after `--reanalyze-sec` (45) so DexScreener volume/buys/liquidity + mint/freeze-authority rug checks land. `--source rpc` is a degraded on-chain fallback (CreateEvent decode; the ~120 sigs/s program feed makes free-RPC polling partial by nature). Transparent 0-100 scoring, `--min-volume-usd`/`--min-buys`/`--max-age-min` filters, `--alert` Telegram, `--json`. Read-only, never orders. Axiom/FOMO have no keyless public launch API (researched 2026-12-05) — DexScreener enrichment covers whatever reaches a DEX.
- **`market_study.py`** — chart-behaviour study: fetches 90d OHLCV for the allowlist and measures how memecoins actually move — pump/dump event frequency, magnitude, bars-to-peak, post-pump retrace, volume-spike leading power, hour-of-day pattern, BTC correlation. Output: `reports/MEMECOIN_MARKET_STUDY.md`. Read-only analysis.
- **`kol_monitor.py`** — KOL coin watcher: polls DexScreener for the coins tied to researched key opinion leaders (watchlist `research/kol_watchlist.json`; reputation write-up `research/kol_reputation.md`), alerts on >= `--threshold`% moves (tracked delta or API 1h change). CEX-listed KOL coins (WIF/BONK/TRUMP) stay covered by `watcher.py`. Read-only, never orders.
- **`sentinel.py`** — one-cycle orchestrator: top movers → sentiment velocity → alerts → rug screen (read-only, never orders); `--loop SECONDS` for repeated cycles, `--min-volume` liquidity filter, `--alert` to push to Telegram.
- **`backtest.py`** — SMA/RSI/MACD backtests over public OHLCV; `--strategy`, `--chunks BARS` (chunked stability validation), `--vol-sizing` (ATR volatility-targeted entry sizing), `--atr-stop MULT` (ATR-based stop-loss), `--report` writes `reports/BACKTEST_REPORT.md` (matrix incl. buy & hold benchmark `BH %` + chunk-stability table).
- **`scanner.py`** — hot tokens: 24h movers + CoinGecko trending; `--exchange all` merges Binance + MEXC movers by base asset; `--min-volume` skips low-liquidity traps; `--alert` to Telegram.
- **`rug_check.py`** — DexScreener heuristic rug screen (triage input, not a guarantee); `--allowlist` screens every allowlist token.
- **`dashboard.py`** — terminal dashboard: recorded trades + stats, live allowlist prices (`--tickers`), top movers (`--movers`), recorded ticker snapshots (`--snapshots`).
- **`sentiment_analysis.py`** — CoinGecko momentum proxy (24h + 7d sustained window) with velocity alerts.
- **`alerts.py`** — Telegram Bot API (log-only mode when unconfigured).
- **`market_data_stream.py`** — WebSocket streaming (ccxt.pro) with REST-polling fallback; `--record` persists throttled ticker snapshots to SQLite.
- **`persistence.py`** — SQLite trade/ticker store; `--export` writes trades to CSV.
- **`order_executor.py`** — DRY-RUN by default; paper fills at ticker price, persisted to SQLite when a store is attached; live requires explicit opt-in.

## 📜 Roadmap
- [x] Phase 1: Research & Data Source Integration
- [ ] Phase 2: Social Sentiment Engine MVP (CoinGecko momentum proxy live; true X/Telegram feeds pending)
- [ ] Phase 3: Smart Money Tracking Module
- [ ] Phase 4: Automated Risk Management Suite
- [ ] Phase 5: Full Ecosystem Integration
