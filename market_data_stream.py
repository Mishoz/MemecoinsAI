#!/usr/bin/env python3
"""
Market Data Stream for real-time price updates using ccxt.
Listens to the exchanges in the config registry for ticker updates.

Supports two modes:
- WebSocket streaming (ccxt.pro watch_ticker) — preferred, push-based.
- REST polling fallback (fetch_ticker every interval) — used automatically
  when ccxt.pro is unavailable or the WebSocket connection fails.
"""
import asyncio
import logging
import time
from typing import Callable, Dict, Optional

import config
from config import build_exchange

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class MarketDataStream:
    """Streams market data from the registered exchanges."""

    def __init__(self):
        """Initialize exchange connections from the config registry."""
        self.exchanges = {}
        self._initialize_exchanges()

    def _initialize_exchanges(self):
        """Initialize exchange connectors from the config registry."""
        try:
            for name in config.get_exchange_names():
                exchange = build_exchange(name)
                if exchange is not None:
                    self.exchanges[name] = exchange
                    logger.info(f"{name} market data stream initialized")
                else:
                    logger.error(f"Failed to initialize {name} market data stream")

        except Exception as e:
            logger.error(f"Error initializing market data streams: {e}")
            raise

    def fetch_ticker(self, exchange: str, symbol: str) -> Optional[Dict]:
        """
        Fetch a single ticker snapshot.

        Args:
            exchange: Exchange name (registry key)
            symbol: Trading symbol (e.g., 'BTC/USDT')

        Returns:
            Ticker data dictionary or None on error
        """
        try:
            if exchange not in self.exchanges:
                logger.error(f"Exchange {exchange} not initialized")
                return None

            ticker = self.exchanges[exchange].fetch_ticker(symbol)
            logger.info(f"{exchange} {symbol} - Last: {ticker['last']}, Volume: {ticker['quoteVolume']}")
            return ticker

        except Exception as e:
            logger.error(f"Error fetching ticker from {exchange} {symbol}: {e}")
            return None

    def fetch_ticker_continuously(self, exchange: str, symbol: str,
                                interval: Optional[float] = None,
                                max_iterations: Optional[int] = None):
        """
        Continuously fetch ticker data at regular intervals.

        Args:
            exchange: Exchange name (registry key)
            symbol: Trading symbol (e.g., 'BTC/USDT')
            interval: Update interval in seconds (default from config)
            max_iterations: Stop after this many polls (None = run forever)
        """
        if interval is None:
            interval = config.DEFAULT_INTERVAL
        try:
            if exchange not in self.exchanges:
                logger.error(f"Exchange {exchange} not initialized")
                return

            logger.info(f"Starting market data stream for {symbol} on {exchange}")

            iterations = 0
            while True:
                ticker = self.fetch_ticker(exchange, symbol)
                iterations += 1
                if max_iterations is not None and iterations >= max_iterations:
                    logger.info(f"Market data stream for {symbol} finished after {iterations} polls")
                    break
                time.sleep(interval)

        except KeyboardInterrupt:
            logger.info("Market data stream stopped by user")
        except Exception as e:
            logger.error(f"Error in market data stream: {e}")
            raise

    def _build_pro(self, exchange: str):
        """
        Build a ccxt.pro instance for a registry exchange (or None).

        Args:
            exchange: registry key

        Returns:
            ccxt.pro exchange instance, or None when unavailable
        """
        if exchange not in self.exchanges:
            logger.error(f"Exchange {exchange} not initialized")
            return None
        try:
            import ccxt.pro as ccxt_pro
        except ImportError:
            logger.warning("ccxt.pro not installed; WebSocket unavailable")
            return None
        base = self.exchanges[exchange]
        try:
            return getattr(ccxt_pro, base.id)({'enableRateLimit': True})
        except Exception as e:
            logger.error(f"Could not build ccxt.pro instance for {exchange}: {e}")
            return None

    async def _watch_loop(self, pro, symbol: str,
                          max_updates: Optional[int],
                          on_update: Optional[Callable]):
        """
        Async WebSocket watch loop (closes `pro` in finally).

        Args:
            pro: ccxt.pro exchange instance
            symbol: trading pair
            max_updates: stop after this many updates (None = forever)
            on_update: optional callback(ticker_dict) per update

        Returns:
            Number of updates processed
        """
        updates = 0
        try:
            while True:
                ticker = await pro.watch_ticker(symbol)
                last = ticker.get('last') if isinstance(ticker, dict) else None
                logger.info(f"WS {symbol} - Last: {last}")
                if on_update is not None:
                    on_update(ticker)
                updates += 1
                if max_updates is not None and updates >= max_updates:
                    break
        finally:
            await pro.close()
        return updates

    def watch_ticker_continuously(self, exchange: str, symbol: str,
                                  max_updates: Optional[int] = None,
                                  on_update: Optional[Callable] = None):
        """
        Stream ticker updates over WebSocket; fall back to REST polling on any
        failure (missing ccxt.pro, connection errors, etc.).

        Args:
            exchange: registry key
            symbol: trading pair
            max_updates: stop after this many updates (None = run forever)
            on_update: optional callback invoked with each ticker dict
        """
        pro = self._build_pro(exchange)
        if pro is None:
            logger.info(f"WebSocket unavailable for {exchange}; using REST polling")
            return self.fetch_ticker_continuously(exchange, symbol,
                                                  max_iterations=max_updates)
        try:
            updates = asyncio.run(self._watch_loop(pro, symbol, max_updates,
                                                   on_update))
            logger.info(f"WebSocket stream for {symbol} finished after "
                        f"{updates} updates")
        except KeyboardInterrupt:
            logger.info("WebSocket stream stopped by user")
        except Exception as e:
            logger.error(f"WebSocket stream failed for {exchange} {symbol}: {e}; "
                         f"falling back to REST polling")
            return self.fetch_ticker_continuously(exchange, symbol,
                                                  max_iterations=max_updates)

    def close(self):
        """Close all exchange connections."""
        for exchange_name, exchange in self.exchanges.items():
            try:
                exchange.close()
                logger.info(f"Closed connection to {exchange_name}")
            except Exception as e:
                logger.error(f"Error closing {exchange_name}: {e}")

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description='MemecoinsAI market data stream')
    parser.add_argument('--exchange', default='binance')
    parser.add_argument('--symbol', default='BTC/USDT')
    parser.add_argument('--interval', type=float, default=config.DEFAULT_INTERVAL,
                        help='REST polling interval (fallback mode)')
    parser.add_argument('--updates', type=int, default=None,
                        help='stop after N updates (default: run forever)')
    parser.add_argument('--poll', action='store_true',
                        help='force REST polling instead of WebSocket')
    args = parser.parse_args()

    stream = MarketDataStream()
    try:
        if args.poll:
            stream.fetch_ticker_continuously(args.exchange, args.symbol,
                                             interval=args.interval,
                                             max_iterations=args.updates)
        else:
            stream.watch_ticker_continuously(args.exchange, args.symbol,
                                             max_updates=args.updates)
    except Exception as e:
        logger.error(f"Failed to run market data stream: {e}")
    finally:
        stream.close()