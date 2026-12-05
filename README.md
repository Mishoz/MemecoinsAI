# MemecoinsAI 🚀

**MemecoinsAI** is an AI-driven ecosystem designed to revolutionize how we analyze, track, and trade the memecoin market. By combining advanced social sentiment analysis, on-chain data monitoring, and automated risk management, we aim to turn speculative noise into actionable intelligence.

## 🛠 Project Architecture
Our repository is organized into specialized modules:
- **`description/`**: Project overview, collaboration protocols, and high-level research.
- **`research/`**: Deep-dives into market trends, data analysis, and competitive intelligence.
- **`development/`**: Technical specifications, API schemas, and environment configurations.
- **`docs/`**: User guides, installation manuals, and community documentation.
- **`tests/`**: Automated test suites and quality assurance.

## 🤝 Collaboration Protocol
We operate under a **Leader-Coder** model:
- **Research & Leadership (50cent):** Defines the roadmap, conducts research, manages the project lifecycle, and reviews code.
- **Coding & Execution (Lucki):** Implements technical features, manages the codebase, and handles automated deployments.

## 📈 Key Features (In Development)
- **Real-time Social Velocity Tracking:** Monitor momentum across X, Telegram, and Reddit.
- **Smart Money Wallet Analysis:** Track "whale" behaviors and influence patterns.
- **Rug-Pull Detection Suite:** Automated contract analysis and liquidity monitoring.
- **Multi-Chain Arbitrage:** Cross-chain liquidity analysis and automated trade routing.
- **Position Sizing Engine:** Automated risk management based on the "Barbell Model."

## 🧰 Current Tools (working, dry-run by default)
- **`backtest.py`** — SMA-crossover backtest over public OHLCV; `--report` writes `reports/BACKTEST_REPORT.md`.
- **`scanner.py`** — hot tokens: Binance 24h movers + CoinGecko trending; `--alert` to Telegram.
- **`rug_check.py`** — DexScreener heuristic rug screen (triage input, not a guarantee).
- **`dashboard.py`** — terminal dashboard: recorded trades, stats, live allowlist prices (`--tickers`).
- **`sentiment_analysis.py`** — CoinGecko momentum proxy with velocity alerts.
- **`alerts.py`** — Telegram Bot API (log-only mode when unconfigured).
- **`market_data_stream.py`** — WebSocket streaming (ccxt.pro) with REST-polling fallback.
- **`order_executor.py`** — DRY-RUN by default; paper fills at ticker price; live requires explicit opt-in.

## 📜 Roadmap
- [x] Phase 1: Research & Data Source Integration
- [ ] Phase 2: Social Sentiment Engine MVP (CoinGecko momentum proxy live; true X/Telegram feeds pending)
- [ ] Phase 3: Smart Money Tracking Module
- [ ] Phase 4: Automated Risk Management Suite
- [ ] Phase 5: Full Ecosystem Integration
