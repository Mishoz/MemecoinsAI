#!/usr/bin/env python3
"""
Order Executor for basic buy/sell operations using ccxt.

Executes market orders on the exchanges listed in the config registry
(Binance, MEXC). SAFETY (AGENTS.md §8): orders run in DRY-RUN mode by
default — a simulated fill at the current public ticker price, nothing is
sent to the exchange. Live orders require explicit opt-in per call and are
forbidden until the risk module, a backtest report, and human approval exist.
"""
import logging
import time
import uuid
from typing import Dict, Optional

import config
from config import build_exchange

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class OrderExecutor:
    """Executes basic market orders on exchanges (dry-run by default)."""

    def __init__(self, exchanges: Optional[list] = None, store=None):
        """
        Initialize exchange connections from the config registry.

        Args:
            exchanges: registry names to initialize (default: all registered)
            store: optional PersistenceStore; when given, every fill
                   (paper or live) is recorded as a trade row
        """
        self.exchanges = {}
        self.store = store
        self._initialize_exchanges(exchanges)

    def _initialize_exchanges(self, exchanges: Optional[list] = None):
        """Build connectors for the requested registry exchanges."""
        names = exchanges if exchanges is not None else config.get_exchange_names()
        for name in names:
            exchange = build_exchange(name)
            if exchange is not None:
                self.exchanges[name] = exchange
                logger.info(f"{name} order executor initialized")
            else:
                logger.error(f"Failed to initialize {name} order executor")

    def execute_market_order(self, exchange: str, symbol: str,
                             side: str, amount: float,
                             dry_run: Optional[bool] = None) -> Optional[Dict]:
        """
        Execute a market order on the specified exchange.

        Dry-run (default): fetches the public ticker and returns a simulated
        fill at that price. No order request is sent to the exchange. Live
        mode places a real market order and requires API keys plus explicit
        human approval (see AGENTS.md §8) — do not enable without them.

        Args:
            exchange: Exchange name (registry key, e.g. 'binance' or 'mexc')
            symbol: Trading symbol (e.g., 'BTC/USDT')
            side: 'buy' or 'sell'
            amount: Amount of the base currency to trade
            dry_run: True for a paper fill (default from config.DRY_RUN_DEFAULT)

        Returns:
            Order response dict (or simulated order in dry-run), None on error
        """
        if dry_run is None:
            dry_run = config.DRY_RUN_DEFAULT
        try:
            if exchange not in self.exchanges:
                logger.error(f"Exchange {exchange} not initialized")
                return None

            order_side = 'buy' if side.lower() == 'buy' else 'sell'

            if dry_run:
                return self._simulate_order(exchange, symbol, order_side, amount)

            logger.warning(
                f"LIVE order requested on {exchange}: {order_side} {amount} {symbol}"
            )
            logger.info(f"Executing {order_side} order on {exchange}: {amount} {symbol}")

            order = self.exchanges[exchange].create_market_order(
                symbol,
                order_side,
                amount
            )

            logger.info(f"Order executed successfully: {order['id']} on {exchange}")
            self._record({
                'id': order.get('id'),
                'exchange': exchange,
                'symbol': symbol,
                'side': order_side,
                'amount': order.get('amount', amount),
                'price': order.get('average') or order.get('price') or 0.0,
                'cost': order.get('cost') or 0.0,
                'dry_run': False,
                'status': order.get('status', 'open'),
            })
            return order

        except Exception as e:
            logger.error(f"Error executing market order on {exchange}: {e}")
            return None

    def _simulate_order(self, exchange: str, symbol: str,
                        side: str, amount: float) -> Optional[Dict]:
        """
        Paper-trade a market order at the current public ticker price.

        Args:
            exchange: Exchange name
            symbol: Trading symbol (e.g., 'BTC/USDT')
            side: 'buy' or 'sell'
            amount: Amount of the base currency

        Returns:
            Simulated order dict, or None if the ticker could not be fetched
        """
        try:
            ticker = self.exchanges[exchange].fetch_ticker(symbol)
            price = float(ticker['last'])
            order = {
                'id': f'dry-run-{uuid.uuid4().hex[:12]}',
                'exchange': exchange,
                'symbol': symbol,
                'side': side,
                'amount': amount,
                'price': price,
                'cost': round(price * amount, 8),
                'status': 'closed',
                'dry_run': True,
                'timestamp': time.time(),
            }
            logger.info(
                f"[DRY-RUN] {side} {amount} {symbol} on {exchange} "
                f"filled at {price} (cost {order['cost']} quote) — simulated, no real order"
            )
            self._record(order)
            return order
        except Exception as e:
            logger.error(f"Error simulating order on {exchange} {symbol}: {e}")
            return None

    def _record(self, order: Dict) -> None:
        """
        Best-effort persistence of a fill; never breaks the order flow.

        Args:
            order: fill dict (paper or normalized live order)
        """
        if self.store is None or not order:
            return
        try:
            self.store.record_trade(order)
        except Exception as e:
            logger.error(f"Trade persistence failed (order flow unaffected): {e}")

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

    from persistence import PersistenceStore

    parser = argparse.ArgumentParser(
        description='MemecoinsAI order executor (DRY-RUN by default; live '
                    'requires explicit opt-in per AGENTS.md §8)')
    parser.add_argument('--exchange', default='binance',
                        help='registry exchange key')
    parser.add_argument('--symbol', default='BTC/USDT')
    parser.add_argument('--side', choices=['buy', 'sell'], default='buy')
    parser.add_argument('--amount', type=float, default=0.001)
    args = parser.parse_args()

    store = PersistenceStore()
    executor = OrderExecutor(store=store)

    try:
        # Simulated (paper) order at the public ticker price — dry-run safe.
        order = executor.execute_market_order(args.exchange, args.symbol,
                                              args.side, args.amount)
        print(f"Order result: {order}")

    except Exception as e:
        logger.error(f"Error in order executor: {e}")
    finally:
        executor.close()
        store.close()