#!/usr/bin/env python3
"""
Market Data Stream for real-time price updates using ccxt.
Listens to the exchanges in the config registry for ticker updates.
"""
import logging
import time
from typing import Dict, Optional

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

    def close(self):
        """Close all exchange connections."""
        for exchange_name, exchange in self.exchanges.items():
            try:
                exchange.close()
                logger.info(f"Closed connection to {exchange_name}")
            except Exception as e:
                logger.error(f"Error closing {exchange_name}: {e}")

if __name__ == "__main__":
    stream = MarketDataStream()

    # Example usage - fetch BTC/USDT from Binance every 5 seconds
    try:
        stream.fetch_ticker_continuously('binance', 'BTC/USDT', 5.0)
    except Exception as e:
        logger.error(f"Failed to run market data stream: {e}")
    finally:
        stream.close()