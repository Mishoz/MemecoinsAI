#!/usr/bin/env python3
"""
Config layer for MemecoinsAI.

Single source of truth for the exchange registry, trading symbols, polling
intervals, and risk limits. Secrets live in `.env` (gitignored); public
endpoints (CoinGecko, public tickers) need no keys and are the default for
development and paper trading.

This module replaces the hardcoded Binance+MEXC initialisation scattered
across exchange_connector.py, market_data_stream.py and order_executor.py
with one exchange-registry builder.
"""
import logging
import os
from typing import Dict, List, Optional

import ccxt

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Exchange registry: one ccxt config per supported exchange.
# ---------------------------------------------------------------------------
EXCHANGE_REGISTRY: Dict[str, Dict] = {
    'binance': {
        'class': 'binance',
        'config': {'enableRateLimit': True, 'options': {'defaultType': 'spot'}},
    },
    'mexc': {
        'class': 'mexc',
        'config': {'enableRateLimit': True, 'options': {'defaultType': 'spot'}},
    },
}

# Default polling interval for the market data stream (seconds).
DEFAULT_INTERVAL: float = 5.0

# Default order mode: True = paper fills at ticker price (no real orders).
# Live trading is forbidden until the risk module + backtest + human approval
# exist (see AGENTS.md §8). Only flip after explicit human sign-off.
DRY_RUN_DEFAULT: bool = True

# Symbol allowlist for paper trading / smoke tests. MEMECOIN-ONLY per user
# direction (2026-12-05): no BTC/ETH/other non-meme assets. High-liquidity
# USDT pairs verified live on Binance/MEXC. Public tickers only.
SYMBOL_ALLOWLIST: List[str] = [
    'PEPE/USDT', 'DOGE/USDT', 'SHIB/USDT', 'WIF/USDT', 'BONK/USDT',
    'FLOKI/USDT', 'MEME/USDT', 'TURBO/USDT', 'BOME/USDT', 'NEIRO/USDT',
    'PNUT/USDT', 'DOGS/USDT', 'ACT/USDT', 'TRUMP/USDT',
]

# Persistence: SQLAlchemy database URL (SQLite first, PostgreSQL later).
DATABASE_URL: str = os.environ.get('MEMECOINS_DATABASE_URL', 'sqlite:///data/memecoins.db')

# Sentiment alert threshold: velocity score above this triggers an alert.
SENTIMENT_ALERT_THRESHOLD: float = 5.0

# Hard risk limits (Barbell Model: small, controlled positions).
RISK_LIMITS: Dict[str, float] = {
    'max_drawdown_pct': 0.05,      # stop the bot after 5% drawdown
    'stop_loss_pct': 0.02,         # 2% stop-loss per position
    'take_profit_pct': 0.10,       # 10% take-profit per position
    'max_position_pct': 0.01,      # 1% of portfolio risked per trade
}


def load_env_file(path: str = '.env') -> None:
    """
    Load key=value pairs from a local `.env` file into os.environ.

    Secrets (exchange API keys, Telegram token) are NEVER committed; they
    live here or in the OS credential store. Missing file is not an error.

    Args:
        path: relative path to the .env file (default '.env')
    """
    if not os.path.exists(path):
        logger.info("No .env file found; using defaults (public endpoints only)")
        return
    try:
        with open(path, 'r') as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith('#'):
                    continue
                if '=' in line:
                    key, _, value = line.partition('=')
                    os.environ.setdefault(key.strip(), value.strip())
                    logger.info(f"Loaded env variable {key.strip()} from {path}")
    except Exception as e:
        logger.error(f"Error loading .env from {path}: {e}")


def build_exchange(name: str) -> Optional[ccxt.Exchange]:
    """
    Build a ccxt exchange instance from the registry.

    Args:
        name: registry key ('binance' or 'mexc')

    Returns:
        ccxt.Exchange instance, or None if the name is not in the registry
    """
    if name not in EXCHANGE_REGISTRY:
        logger.error(f"Exchange '{name}' not present in registry")
        return None
    entry = EXCHANGE_REGISTRY[name]
    try:
        exchange_cls = getattr(ccxt, entry['class'])
        exchange = exchange_cls(entry['config'])
        logger.info(f"Built {name} exchange instance from registry")
        return exchange
    except Exception as e:
        logger.error(f"Error building {name} exchange: {e}")
        return None


def get_exchange_names() -> List[str]:
    """Return the list of registered exchange names."""
    return list(EXCHANGE_REGISTRY.keys())


if __name__ == '__main__':
    load_env_file()
    logger.info(f"Registered exchanges: {get_exchange_names()}")
    logger.info(f"Symbol allowlist: {SYMBOL_ALLOWLIST}")
    logger.info(f"Risk limits: {RISK_LIMITS}")