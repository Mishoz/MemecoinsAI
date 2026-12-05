# AGENTS.md — MemecoinsAI Operating Briefing

> This file is the standing context prompt for every agent session working on this
> repository. Read it fully before touching anything. It describes what the project
> IS, what it is NOT, the rules of engagement, and the prioritized backlog.
> Version: 2026-12-05 (resynced to disk).

---

## 1. MISSION

**MemecoinsAI** is an AI-driven platform for analyzing, tracking, and (eventually)
trading memecoins. The goal is to turn speculative social noise into actionable,
risk-managed intelligence: real-time market data + social sentiment velocity +
on-chain signals → signals → guarded execution.

Product pillars (from README, in priority order):
1. **Real-time Social Velocity Tracking** — momentum across X, Telegram, Reddit.
2. **Smart Money Wallet Analysis** — whale behavior and influence patterns.
3. **Rug-Pull Detection Suite** — contract analysis + liquidity monitoring.
4. **Multi-Chain Arbitrage** — cross-chain liquidity analysis and routing.
5. **Position Sizing Engine** — risk management based on the "Barbell Model".

The near-term deliverable is the **memetrading bot** described in
`memetrading_bot_plan/PROJECT_PLAN.md`: a sentiment-aware bot that identifies
trending tokens and enters/exits positions on Binance/MEXC with hard risk limits.

---

## 2. ROLES AND AUTHORITY (non-negotiable)

This repo is maintained by AI coding agents working under a single human owner.

- **Human owner:** final authority on everything, especially anything involving
  real money (see §8). No live orders without the human owner's explicit approval.
- **AI agents:** research, implement, test, verify, and deploy on feature branches.
  Every report must include commit hashes and test evidence.

---

## 3. REPOSITORY MAP (what actually exists, verified 2026-12-05)

```
MemecoinsAI/
├── README.md   ← project vision, architecture, roadmap
├── AGENTS.md   ← THIS FILE — the agent briefing
├── .github
│   └── workflows
│       └── tests.yml   ← CI: pytest on push
├── description
│   └── project_overview.md   ← goals, target audience
├── development
│   ├── setup_env.py   ← environment bootstrap script
│   └── tech_specs.md   ← env/infra notes
├── memetrading_bot_plan
│   ├── current_plan
│   │   └── PLAN.md   ← latest plan snapshot (P0–P3 status)
│   ├── PROJECT_PLAN.md   ← the bot plan: core modules, phases
│   └── TODO.md   ← task list (Phase 1 + completed work)
├── reports
│   ├── BACKTEST_REPORT.md   ← strategy matrix + buy & hold benchmark
│   ├── MEMECOIN_MARKET_STUDY.md   ← 90d pump/dump stats
│   └── PATTERN_STUDY.md   ← measured pattern findings
├── research
│   ├── kol_reputation.md   ← KOL reputation research
│   ├── kol_watchlist.json   ← KOL coin watchlist
│   ├── market_psychology.md   ← measured-vs-hypothesis psychology synthesis
│   ├── memecoin_guide_summary.md   ← research digest
│   └── pattern_library.md   ← pattern catalogue w/ confidence labels
├── tests
│   ├── conftest.py   ← shared fixtures (offline-first)
│   ├── test_alerts.py
│   ├── test_backtest.py
│   ├── test_backtest_report.py
│   ├── test_cli_help.py
│   ├── test_config.py
│   ├── test_dashboard.py
│   ├── test_exchange_connector.py
│   ├── test_helpers.py
│   ├── test_kol_monitor.py
│   ├── test_market_data_stream.py
│   ├── test_market_data_ws.py
│   ├── test_market_study.py
│   ├── test_order_executor.py
│   ├── test_pattern_study.py
│   ├── test_persistence.py
│   ├── test_pumpfun_scanner.py
│   ├── test_risk.py
│   ├── test_rug_check.py
│   ├── test_scanner.py
│   ├── test_sentiment.py
│   ├── test_sentiment_analysis.py
│   ├── test_sentinel.py
│   └── test_watcher.py
├── .env.example   ← env template (no real secrets)
├── .gitignore   ← venv/, data/, *.log, .env, __pycache__/
├── COMBINED_MEMECOIN_TRADING_REPORT_EXPANDED.md   ← ~496 KB research. Grep, don't swallow.
├── alerts.py   ← Telegram alerter (stdlib urllib; log-only fallback)
├── backtest.py   ← SMA/RSI/MACD/SCALP backtests + --report matrix
├── config.py   ← exchange registry, risk limits, SYMBOL_ALLOWLIST
├── dashboard.py   ← terminal dashboard (trades, movers, snapshots)
├── exchange_connector.py   ← ExchangeConnector: ccxt wrappers (Binance + MEXC spot)
├── helpers.py   ← collect_social_data / compute_velocity / generate_alerts
├── kol_monitor.py   ← KOL watchlist coin monitor
├── market_data_stream.py   ← MarketDataStream: ticker loop + WebSocket stream
├── market_study.py   ← 90d chart-behaviour study + report
├── order_executor.py   ← OrderExecutor: dry-run default, live opt-in
├── pattern_study.py   ← measured movement patterns + psychology synthesis
├── persistence.py   ← SQLAlchemy trades + ticker snapshots (SQLite)
├── pumpfun_scanner.py   ← pump.fun fresh-launch sniper (PumpPortal WS)
├── requirements.txt   ← ccxt, pandas, scikit-learn, sqlalchemy, websockets
├── risk.py   ← RiskManager: sizing, SL/TP, drawdown, ATR stops
├── rug_check.py   ← DexScreener rug heuristics (triage input)
├── scanner.py   ← hot-token scanner (movers + trending)
├── sentiment_analysis.py   ← CoinGecko momentum-proxy sentiment MVP
├── sentinel.py   ← one-cycle orchestrator (movers→sentiment→alerts→rug)
└── watcher.py   ← drop/spike sniper watcher (14 memecoin pairs)
```

**Tracked file count is 64.** Everything else on disk (venv, `data/`, nested
copies) is ignored via `.gitignore`.

---

## 4. HONEST CURRENT STATE (verified, not aspirational)

What WORKS / exists as real code:
- `exchange_connector.py`, `market_data_stream.py`, `order_executor.py` — coherent
  ccxt-based classes for **Binance + MEXC spot**, consistent logging pattern,
  type hints, docstrings. Never executed as part of a test suite — no tests exist.
- API spike scripts under `development/plan/` (Binance, KuCoin, CoinGecko probes).

What is FAKE or BROKEN (do not trust the checkboxes):
- `sentiment_analysis.py` is a placeholder that **imports a `helpers` module that
  does not exist** → it crashes on import. PROJECT_PLAN.md marks "Integrate
  Twitter/Telegram API for sentiment analysis" as **[x] done — it is NOT done.**
- `PROJECT_PLAN.md` Phase 1 checkboxes are accurate; Phase 2's first checkbox is not.
- README promises a `tests/` directory — **it does not exist**.
- `requirements.txt` lists `python-telegram-bot` and `sqlalchemy` — **no code uses
  either yet**.
- The repo previously contained a nested duplicate of itself committed as a broken
  gitlink (`MemecoinsAI` submodule entry). Removed from the index on 2026-11-26;
  the on-disk copy is now gitignored. Do not re-add it.
- `test_commit.txt` and root `sync_repo.sh` are debris from sync experiments.

Phase status (real): **Phase 1 done. Phase 2 barely started. Phase 3 not started.**

---

## 5. TARGET ARCHITECTURE (from PROJECT_PLAN.md — build toward this)

1. **Data Ingestion Layer** — market data (Binance, MEXC, later Gate.io via
   WebSockets), social sentiment feeds (X, Telegram), on-chain data (Phase 2+).
2. **Signal Generation Engine** — trend analysis (RSI, MACD, volume profile),
   NLP sentiment scoring, hot-token detection (volume spikes + social velocity).
3. **Execution Engine** — order management with slippage control, portfolio/PnL
   tracking, risk management (stop-loss, max drawdown, volatility position sizing).
4. **Alerting & Monitoring** — Telegram trade/health alerts, simple dashboard.

Stack: Python primary; `ccxt` for exchanges; `pandas` for data; `scikit-learn` for
simple sentiment; `sqlalchemy` for trade history (SQLite first, PostgreSQL later);
`python-telegram-bot` for alerts.

Design rules extracted from the existing code — keep them:
- One class per concern, constructor initializes exchanges with
  `{'enableRateLimit': True, 'options': {'defaultType': 'spot'}}`.
- `logging.basicConfig` module-level logger; log every external call; return
  `None` + log on error rather than crashing the stream.
- Type hints and Google-style docstrings on all public methods.

---

## 6. ENVIRONMENT

- Python 3.x + venv (a working venv exists on nikipc; Windows side uses
  `Documents\GitHub\MemecoinsAI`). `development/setup_env.py` bootstraps deps.
- Install: `python -m venv venv && source venv/bin/activate && pip install -r
  requirements.txt` (on Windows: `venv\Scripts\activate`).
- No API keys are in the repo and none may be added: secrets live in `.env`
  (gitignored) or the OS credential store. Public endpoints (CoinGecko, public
  tickers) need no keys and should be the default for development/testing.

---

## 7. CONVENTIONS

- **Branching**: `main` = reviewed code; `feature/*` and `fix/*` for all work.
  Small docs/config changes may go straight to main.
- **Commits**: Conventional Commits — `feat:` `fix:` `docs:` `refactor:` `test:`
  `chore:`. (Auto-sync commits are prefixed `auto-sync:` — that is the cross-PC
  file watcher, not a convention violation; see §10.)
- **Review**: code changes get diff-reviewed before being called done. Reports
  must include the commit hash + test evidence.
- **Tests**: new logic lands with a test under `tests/` (create it). The spike
  scripts in `development/plan/` are throwaway probes, not tests.
- **Style**: match the existing modules (logging, type hints, docstrings, ccxt
  patterns). No new frameworks without a task spec.

---

## 8. TRADING SAFETY (hard rules — human-level policy)

1. **No live trading with real funds** until ALL of: risk-management module exists
   (stop-loss, take-profit, max drawdown), a backtest report exists, and the human
   owner explicitly approves live use. Until then: public market data and paper
   trading only.
2. Exchange API keys with withdrawal or trade permissions never go in the repo,
   in commits, or in logs.
3. `order_executor.py` currently places **real market orders** when given keys —
   treat it as a loaded gun. Any task touching it must add dry-run mode first
   (P1 in the backlog).
4. Slippage limits, order-size caps, and symbol allowlists must exist before any
   live account is connected.

---

## 9. PRIORITIZED BACKLOG (as of 2026-12-05)

**P0 — repo truthfulness & hygiene**
- [ ] Fix or delete `sentiment_analysis.py` (it crashes on import). Either create
      the `helpers` module (collect_social_data / compute_velocity / generate_alerts)
      or strip the placeholder.
- [ ] Delete debris: `test_commit.txt`, root `sync_repo.sh` (superseded by the
      systemd/scheduled-task watchers).
- [ ] Correct the false `[x]` in PROJECT_PLAN.md Phase 2 (sentiment integration).
- [ ] Create `tests/` and add smoke tests for the three ccxt modules (public
      endpoints, no keys).

**P1 — make the core real**
- [ ] `dry_run` mode in `order_executor.py` (paper fills at ticker price).
- [ ] Persistence: `sqlalchemy` trade-history + market-data store (SQLite first).
- [ ] Real sentiment MVP: CoinGecko + public sources → `helpers.py` with
      `collect_social_data`, `compute_velocity`, `generate_alerts` (the interface
      `sentiment_analysis.py` already expects).
- [ ] Config layer: single `config.py`/`.env.example` for symbols, intervals,
      exchange list (currently hardcoded Binance+MEXC in three places — dedupe
      into one exchange-registry module).

**P2 — strategy & risk**
- [ ] Momentum+sentiment strategy with backtest harness (pandas).
- [ ] Risk module: stop-loss, take-profit, max drawdown, volatility position sizing.
- [ ] Telegram alerting (python-telegram-bot) for signals and system health.

**P3 — detection & UI**
- [ ] Hot-token auto-discovery (volume spike + social velocity scanners).
- [ ] Rug-pull checks (liquidity lock, contract flags) — research first.
- [ ] Minimal dashboard (terminal or web) for positions/PnL.

---

## 10. CROSS-PC SYNC — how the repo moves between the two machines

- Both clones (nikipc `~/MemecoinsAI` and Windows `Documents\GitHub\MemecoinsAI`)
  are watched by an **auto-sync loop every 10 s**: it commits any change as
  `auto-sync: <timestamp>`, rebases on origin, and pushes.
- Implications: (a) never edit the same file on both PCs simultaneously;
  (b) don't run destructive git commands (`reset --hard`, force push) — the
  watcher will fight you; (c) if a rebase conflicts, sync PAUSES on that side
  (log: `pull --rebase failed`) until a human/agent resolves it deliberately;
  (d) `git status` may show changes you didn't make — that's the peer's work
  arriving; pull-review, don't revert.
- Feature branches are still the norm for real code work; the watcher keeps
  whatever branch is checked out in sync with its remote.

---

## 11. DEFINITION OF DONE (every task)

1. Acceptance criteria from the task ticket verified with **fresh command output**.
2. Tests added/updated and passing (`pytest tests/` once it exists).
3. No secrets, no debris files, no placeholder left claiming to be real.
4. Committed (Conventional Commit) + pushed; commit hash in the report.
5. Explicit human acceptance — the human owner signs off. Anything else is not done.

---

## 12. KEY DOCUMENTS — read order for a new session

1. This file (AGENTS.md).
2. `memetrading_bot_plan/PROJECT_PLAN.md` — the bot blueprint.
3. `memetrading_bot_plan/TODO.md` — current task list.
4. `development/tech_specs.md` — infra intentions.
5. `COMBINED_MEMECOIN_TRADING_REPORT_EXPANDED.md` — ~496 KB research; **grep it,
   don't swallow it**.

If anything in this file contradicts what you find on disk, the disk wins —
report the contradiction and update this file in the same commit.
