#!/usr/bin/env python3
"""
Minimal Dashboard (P3 backlog item).

Terminal dashboard (no web server, per the "minimal" scope in the backlog):
- Recent trades from the persistence store (paper + backtest records).
- Trade stats: count, win rate, total PnL where recorded.
- Optional live price snapshot for the allowlisted symbols (--tickers).

Usage:
    python dashboard.py               # trades + stats
    python dashboard.py --tickers     # + live prices for config.SYMBOL_ALLOWLIST
    python dashboard.py --movers      # + top 24h movers (Binance + MEXC)
    python dashboard.py --limit 20    # more trade rows
"""
import argparse
import logging
from typing import Dict, List, Optional

from config import SYMBOL_ALLOWLIST, build_exchange
from persistence import PersistenceStore

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def trade_stats(trades: List) -> Dict:
    """
    Compute summary stats over trade rows (pure function).

    Win = status contains 'win' or pnl-positive markers; we count rows whose
    status/reason mentions profit vs loss when available, else neutral.

    Args:
        trades: list of persistence.Trade rows (or dicts with same keys)

    Returns:
        {'n', 'dry_run', 'live'} counts
    """
    def get(trade, key):
        return trade[key] if isinstance(trade, dict) else getattr(trade, key, None)

    n = len(trades)
    dry = sum(1 for t in trades if get(t, 'dry_run'))
    return {'n': n, 'dry_run': dry, 'live': n - dry}


def render_trade_rows(trades: List, limit: int = 10) -> str:
    """
    Render recent trades as an aligned text table.

    Args:
        trades: trade rows, newest first expected
        limit: max rows to render

    Returns:
        Table string (header + rows), or a placeholder when empty
    """
    def get(trade, key):
        return trade[key] if isinstance(trade, dict) else getattr(trade, key, None)

    if not trades:
        return "No trades recorded yet. Run the backtest with --save or a paper pass."
    header = f"{'ID':>4} {'EXCHANGE':<9} {'SYMBOL':<10} {'SIDE':<5} " \
             f"{'AMOUNT':>12} {'PRICE':>12} {'MODE':<6} {'STATUS'}"
    lines = [header, '-' * len(header)]
    for trade in trades[:limit]:
        mode = 'paper' if get(trade, 'dry_run') else 'LIVE'
        lines.append(
            f"{get(trade, 'id'):>4} {str(get(trade, 'exchange')):<9} "
            f"{str(get(trade, 'symbol')):<10} {str(get(trade, 'side')):<5} "
            f"{float(get(trade, 'amount') or 0):>12.4f} "
            f"{float(get(trade, 'price') or 0):>12.4f} {mode:<6} "
            f"{str(get(trade, 'status') or '')}"
        )
    return '\n'.join(lines)


def fetch_price_snapshot(symbols: Optional[List[str]] = None,
                         exchange_name: str = 'binance') -> List[Dict]:
    """
    Fetch live last prices for the allowlisted symbols (public tickers).

    Args:
        symbols: list of pairs (default config.SYMBOL_ALLOWLIST)
        exchange_name: registry key

    Returns:
        List of {'symbol', 'last'} (skips symbols that fail; never raises)
    """
    symbols = symbols or list(SYMBOL_ALLOWLIST)
    exchange = build_exchange(exchange_name)
    if exchange is None:
        return []
    snapshot = []
    try:
        for symbol in symbols:
            try:
                ticker = exchange.fetch_ticker(symbol)
                snapshot.append({'symbol': symbol, 'last': ticker.get('last')})
            except Exception as e:
                logger.warning(f"Ticker fetch failed for {symbol}: {e}")
    finally:
        exchange.close()
    return snapshot


def render_snapshot(snapshot: List[Dict]) -> str:
    """Render the live price snapshot as text."""
    if not snapshot:
        return "No live snapshot (offline or exchange unavailable)."
    lines = ["=== Live prices ==="]
    for entry in snapshot:
        lines.append(f"{entry['symbol']:<12} {entry['last']}")
    return '\n'.join(lines)


def render_movers(movers: List[Dict], limit: int = 5) -> str:
    """
    Render top 24h movers as a compact text section.

    Args:
        movers: ranked mover dicts (from scanner.fetch_top_movers_multi)
        limit: max rows to render

    Returns:
        Section string, or a placeholder when empty
    """
    if not movers:
        return "No movers available (offline or exchange unavailable)."
    lines = [f"=== Top {min(len(movers), limit)} movers (24h) ==="]
    for i, mover in enumerate(movers[:limit], 1):
        source = f" [{mover['exchange']}]" if mover.get('exchange') else ''
        lines.append(f"{i:2d}. {mover['symbol']:<16} "
                     f"{mover['pct_change']:+8.2f}%{source}")
    return '\n'.join(lines)


def render_snapshots(snapshots: List[Dict], limit: int = 10) -> str:
    """
    Render recorded ticker snapshots (from the persistence store).

    Args:
        snapshots: rows from PersistenceStore.recent_tickers (newest first)
        limit: max rows to render

    Returns:
        Section string, or a placeholder when empty
    """
    if not snapshots:
        return ("No ticker snapshots recorded yet. Run the market data "
                "stream with --record.")
    lines = [f"=== Recorded snapshots ({min(len(snapshots), limit)}) ==="]
    for snap in snapshots[:limit]:
        ts = snap.get('timestamp')
        if ts is not None and hasattr(ts, 'strftime'):
            ts_str = ts.strftime('%m-%d %H:%M')
        else:
            ts_str = str(ts)
        vol = snap.get('volume')
        vol_str = f"{vol:,.0f}" if vol else '-'
        lines.append(f"{ts_str}  {str(snap.get('exchange')):<9} "
                     f"{str(snap.get('symbol')):<10} last={snap.get('last')} "
                     f"vol={vol_str}")
    return '\n'.join(lines)


def main():
    """CLI: print the dashboard."""
    parser = argparse.ArgumentParser(description='MemecoinsAI terminal dashboard')
    parser.add_argument('--limit', type=int, default=10)
    parser.add_argument('--tickers', action='store_true',
                        help='fetch live prices for allowlisted symbols')
    parser.add_argument('--movers', action='store_true',
                        help='show top 24h movers (merged Binance + MEXC)')
    parser.add_argument('--movers-limit', type=int, default=5)
    parser.add_argument('--snapshots', action='store_true',
                        help='show recorded ticker snapshots from SQLite')
    parser.add_argument('--snapshots-limit', type=int, default=10)
    parser.add_argument('--alert-trades', type=int, default=0, metavar='N',
                        help='push the N most recent trades to Telegram')
    args = parser.parse_args()
    from config import load_env_file  # load .env (Telegram creds) before alerts
    load_env_file()

    store = PersistenceStore()
    trades = store.recent_trades(limit=args.limit)
    stats = trade_stats(trades)

    print(render_trade_rows(trades, limit=args.limit))
    print(f"\nRows shown: {stats['n']} (paper: {stats['dry_run']}, live: {stats['live']})")
    if args.tickers:
        print()
        print(render_snapshot(fetch_price_snapshot()))
    if args.movers:
        from scanner import fetch_top_movers_multi
        from config import get_exchange_names
        print()
        print(render_movers(fetch_top_movers_multi(get_exchange_names(),
                                                   limit=args.movers_limit),
                            limit=args.movers_limit))
    if args.snapshots:
        print()
        print(render_snapshots(store.recent_tickers(limit=args.snapshots_limit),
                               limit=args.snapshots_limit))
    if args.alert_trades > 0:
        from alerts import TelegramAlerter
        delivered = TelegramAlerter().send_trades(
            store.recent_trades(limit=args.alert_trades))
        print(f"\nTelegram trades alert delivered: {delivered}")
    store.close()


if __name__ == '__main__':
    main()