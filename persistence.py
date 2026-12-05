#!/usr/bin/env python3
"""
Persistence layer for MemecoinsAI (P1 backlog item).

SQLAlchemy models + helpers for trade history and market-data snapshots.
SQLite first (default `sqlite:///data/memecoins.db` via config.DATABASE_URL);
PostgreSQL later by changing the URL. No secrets, no external services.
"""
import logging
import os
from datetime import datetime, timezone
from typing import Dict, List, Optional

from sqlalchemy import Boolean, Column, DateTime, Float, Integer, String, create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

import config

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

Base = declarative_base()


class Trade(Base):
    """A (paper or live) trade recorded by the order executor."""

    __tablename__ = 'trades'

    id = Column(Integer, primary_key=True, autoincrement=True)
    timestamp = Column(DateTime, default=lambda: datetime.now(timezone.utc), index=True)
    exchange = Column(String(32), nullable=False)
    symbol = Column(String(32), nullable=False, index=True)
    side = Column(String(8), nullable=False)
    amount = Column(Float, nullable=False)
    price = Column(Float, nullable=False)
    cost = Column(Float, nullable=False)
    dry_run = Column(Boolean, nullable=False, default=True)
    order_id = Column(String(64))
    status = Column(String(32))

    def to_dict(self) -> Dict:
        """Return the trade as a plain dictionary."""
        return {
            'id': self.id,
            'timestamp': self.timestamp,
            'exchange': self.exchange,
            'symbol': self.symbol,
            'side': self.side,
            'amount': self.amount,
            'price': self.price,
            'cost': self.cost,
            'dry_run': self.dry_run,
            'order_id': self.order_id,
            'status': self.status,
        }


class TickerSnapshot(Base):
    """A point-in-time ticker snapshot for later backtesting."""

    __tablename__ = 'ticker_snapshots'

    id = Column(Integer, primary_key=True, autoincrement=True)
    timestamp = Column(DateTime, default=lambda: datetime.now(timezone.utc), index=True)
    exchange = Column(String(32), nullable=False, index=True)
    symbol = Column(String(32), nullable=False, index=True)
    last = Column(Float, nullable=False)
    volume = Column(Float)

    def to_dict(self) -> Dict:
        """Return the snapshot as a plain dictionary."""
        return {
            'id': self.id,
            'timestamp': self.timestamp,
            'exchange': self.exchange,
            'symbol': self.symbol,
            'last': self.last,
            'volume': self.volume,
        }


class PersistenceStore:
    """SQLite-backed store for trades and ticker snapshots."""

    def __init__(self, db_url: Optional[str] = None):
        """
        Create the engine, ensure directories exist, and create tables.

        Args:
            db_url: SQLAlchemy URL (default from config.DATABASE_URL)
        """
        self.db_url = db_url or config.DATABASE_URL
        self._ensure_sqlite_dir(self.db_url)
        self.engine = create_engine(self.db_url, future=True)
        Base.metadata.create_all(self.engine)
        self._Session = sessionmaker(bind=self.engine, future=True)
        logger.info(f"Persistence store ready at {self.db_url}")

    @staticmethod
    def _ensure_sqlite_dir(db_url: str) -> None:
        """Create the parent directory for a sqlite file URL if needed."""
        if db_url.startswith('sqlite:///'):
            path = db_url[len('sqlite:///'):]
            if path and path != ':memory:':
                parent = os.path.dirname(path)
                if parent:
                    os.makedirs(parent, exist_ok=True)

    def record_trade(self, order: Dict) -> Trade:
        """
        Persist an order dict (from OrderExecutor) as a trade row.

        Args:
            order: order dict with exchange/symbol/side/amount/price/cost keys

        Returns:
            The persisted Trade row
        """
        trade = Trade(
            exchange=order.get('exchange', 'unknown'),
            symbol=order.get('symbol', 'unknown'),
            side=order.get('side', 'unknown'),
            amount=float(order.get('amount', 0.0)),
            price=float(order.get('price', 0.0)),
            cost=float(order.get('cost', 0.0)),
            dry_run=bool(order.get('dry_run', True)),
            order_id=str(order.get('id', '')),
            status=str(order.get('status', '')),
        )
        with self._Session() as session:
            session.add(trade)
            session.commit()
            logger.info(f"Recorded {'paper' if trade.dry_run else 'LIVE'} trade: "
                        f"{trade.side} {trade.amount} {trade.symbol} on {trade.exchange}")
            session.expunge(trade)
        return trade

    def record_ticker(self, exchange: str, symbol: str, ticker: Dict) -> TickerSnapshot:
        """
        Persist a ticker snapshot.

        Args:
            exchange: Exchange name
            symbol: Trading symbol
            ticker: ccxt ticker dict (uses 'last' and 'quoteVolume')

        Returns:
            The persisted TickerSnapshot row
        """
        snapshot = TickerSnapshot(
            exchange=exchange,
            symbol=symbol,
            last=float(ticker.get('last', 0.0)),
            volume=float(ticker.get('quoteVolume') or 0.0),
        )
        with self._Session() as session:
            session.add(snapshot)
            session.commit()
            session.expunge(snapshot)
        return snapshot

    def recent_trades(self, limit: int = 50, symbol: Optional[str] = None) -> List[Dict]:
        """
        Return the most recent trades, newest first.

        Args:
            limit: max rows to return
            symbol: optional symbol filter (e.g., 'BTC/USDT')

        Returns:
            List of trade dicts
        """
        with self._Session() as session:
            query = session.query(Trade)
            if symbol:
                query = query.filter(Trade.symbol == symbol)
            return [t.to_dict()
                    for t in query.order_by(Trade.id.desc()).limit(limit).all()]

    def recent_tickers(self, limit: int = 100, symbol: Optional[str] = None) -> List[Dict]:
        """
        Return the most recent ticker snapshots, newest first.

        Args:
            limit: max rows to return
            symbol: optional symbol filter

        Returns:
            List of snapshot dicts
        """
        with self._Session() as session:
            query = session.query(TickerSnapshot)
            if symbol:
                query = query.filter(TickerSnapshot.symbol == symbol)
            return [s.to_dict()
                    for s in query.order_by(TickerSnapshot.id.desc())
                    .limit(limit).all()]

    def export_trades_csv(self, path: str, limit: Optional[int] = None,
                          symbol: Optional[str] = None) -> int:
        """
        Write trades to a CSV file (newest first).

        Args:
            path: output CSV path (parent dirs created as needed)
            limit: max rows (None = all)
            symbol: optional symbol filter

        Returns:
            Number of rows written (excluding the header)
        """
        import csv
        trades = self.recent_trades(limit=limit if limit is not None else 10**9,
                                    symbol=symbol)
        fieldnames = ['id', 'timestamp', 'exchange', 'symbol', 'side',
                      'amount', 'price', 'cost', 'dry_run', 'order_id', 'status']
        os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
        with open(path, 'w', newline='', encoding='utf-8') as handle:
            writer = csv.DictWriter(handle, fieldnames=fieldnames)
            writer.writeheader()
            for trade in trades:
                writer.writerow({k: trade.get(k) for k in fieldnames})
        logger.info(f"Exported {len(trades)} trades to {path}")
        return len(trades)

    def close(self) -> None:
        """Dispose of the engine connection pool."""
        self.engine.dispose()
        logger.info("Persistence store closed")


if __name__ == '__main__':
    import argparse

    parser = argparse.ArgumentParser(description='MemecoinsAI persistence tools')
    parser.add_argument('--export', metavar='PATH', nargs='?',
                        const='data/trades_export.csv', default=None,
                        help='export trades to CSV (default data/trades_export.csv)')
    parser.add_argument('--limit', type=int, default=None)
    parser.add_argument('--symbol', default=None)
    args = parser.parse_args()

    store = PersistenceStore()
    if args.export:
        count = store.export_trades_csv(args.export, limit=args.limit,
                                        symbol=args.symbol)
        print(f"Exported {count} trades to {args.export}")
    else:
        trades = store.recent_trades(limit=5)
        print(f"Recent trades: {len(trades)}")
        for t in trades:
            print(t)
    store.close()