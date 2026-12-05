#!/usr/bin/env python3
"""
Hot Token Discovery (P3 backlog item).

Finds top movers on public, keyless data:
- Exchange gainers/losers: Binance 24h ticker statistics (public REST).
- Trending coins: CoinGecko /search/trending (public REST).

Pure ranking logic (rank_movers) is separated from network IO so it is
fully unit-testable offline. Optional Telegram alerting via alerts.py.

Usage:
    python scanner.py                     # top 10 USDT gainers + trending
    python scanner.py --losers           # biggest losers instead
    python scanner.py --exchange all    # merge Binance + MEXC movers
    python scanner.py --limit 20 --alert # send the report to Telegram
"""
import argparse
import logging
import urllib.request
from typing import Dict, List, Optional

from alerts import TelegramAlerter
from config import build_exchange, get_exchange_names

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

COINGECKO_TRENDING_URL = 'https://api.coingecko.com/api/v3/search/trending'
REQUEST_TIMEOUT = 15
# Filter out leveraged/stable pairs from the movers report.
QUOTE = 'USDT'
BLOCKLIST_SUFFIXES = ('DOWN', 'UP', 'BEAR', 'BULL')


def _pct_change(ticker: Dict) -> Optional[float]:
    """
    Extract the 24h percent change from a ccxt ticker dict (pure function).

    ccxt versions differ: some expose 'percentageChange', newer ones 'percentage',
    and some provide neither — fall back to (last - open) / open * 100.

    Args:
        ticker: a single ccxt ticker dict

    Returns:
        Percent change as float, or None when not derivable
    """
    pct = ticker.get('percentageChange')
    if pct is None:
        pct = ticker.get('percentage')
    if pct is None:
        last = ticker.get('last')
        open_price = ticker.get('open')
        if last and open_price:
            pct = (last - open_price) / open_price * 100.0
    if pct is None:
        return None
    try:
        return float(pct)
    except (TypeError, ValueError):
        return None


def rank_movers(tickers: List[Dict], quote: str = QUOTE, limit: int = 10,
                direction: str = 'gainers', min_volume: float = 0.0) -> List[Dict]:
    """
    Rank exchange tickers by 24h percent change (pure function, no IO).

    Args:
        tickers: list of ticker dicts as returned by ccxt fetch_tickers()
            (keys used: 'symbol', 'last', percent change, 'open', 'quoteVolume')
        quote: quote currency to filter on (default USDT)
        limit: how many top movers to return
        direction: 'gainers' (descending) or 'losers' (ascending)
        min_volume: skip pairs with 24h quote volume below this (0 = no filter);
            guards against low-liquidity traps showing outsized % moves

    Returns:
        List of {'symbol', 'last', 'pct_change', 'volume'} sorted dicts
    """
    ranked = []
    for ticker in tickers:
        symbol = ticker.get('symbol') or ''
        if not symbol.endswith('/' + quote):
            continue
        base = symbol.split('/')[0]
        if base.endswith(BLOCKLIST_SUFFIXES):
            continue
        pct = _pct_change(ticker)
        if pct is None:
            continue
        volume = ticker.get('quoteVolume')
        if min_volume > 0:
            if not isinstance(volume, (int, float)) or volume < min_volume:
                continue
        ranked.append({
            'symbol': symbol,
            'last': ticker.get('last'),
            'pct_change': pct,
            'volume': volume,
        })
    ranked.sort(key=lambda item: item['pct_change'],
                reverse=(direction == 'gainers'))
    return ranked[:limit]


def fetch_top_movers(exchange_name: str = 'binance', quote: str = QUOTE,
                     limit: int = 10, direction: str = 'gainers',
                     min_volume: float = 0.0) -> List[Dict]:
    """
    Fetch 24h ticker statistics and rank the top movers.

    Args:
        exchange_name: registry key ('binance' or 'mexc')
        quote: quote currency filter
        limit: number of movers to return
        direction: 'gainers' or 'losers'
        min_volume: skip pairs below this 24h quote volume

    Returns:
        Ranked mover list (empty on failure — never raises)
    """
    exchange = build_exchange(exchange_name)
    if exchange is None:
        return []
    try:
        tickers = exchange.fetch_tickers()
        movers = rank_movers(list(tickers.values()), quote=quote,
                             limit=limit, direction=direction,
                             min_volume=min_volume)
        logger.info(f"Ranked {len(movers)} {direction} on {exchange_name}")
        return movers
    except Exception as e:
        logger.error(f"Error fetching tickers from {exchange_name}: {e}")
        return []
    finally:
        exchange.close()


def fetch_top_movers_multi(exchange_names: List[str], quote: str = QUOTE,
                           limit: int = 10, direction: str = 'gainers',
                           min_volume: float = 0.0) -> List[Dict]:
    """
    Fetch movers from several exchanges and merge by base asset.

    Meme coins often list on MEXC long before Binance (and vice versa), so a
    single-exchange scan misses half the picture. Each base keeps its largest
    absolute 24h move across exchanges, tagged with the source.

    Args:
        exchange_names: registry keys to scan (e.g. ['binance', 'mexc'])
        quote: quote currency filter
        limit: number of merged movers to return
        direction: 'gainers' or 'losers'

    Returns:
        Ranked merged mover list (each dict has an 'exchange' key)
    """
    merged: Dict[str, Dict] = {}
    for name in exchange_names:
        for mover in fetch_top_movers(name, quote=quote, limit=limit * 3,
                                      direction=direction,
                                      min_volume=min_volume):
            base = mover['symbol'].split('/')[0]
            current = merged.get(base)
            if current is None or abs(mover['pct_change']) > abs(current['pct_change']):
                entry = dict(mover)
                entry['exchange'] = name
                merged[base] = entry
    ranked = sorted(merged.values(), key=lambda item: item['pct_change'],
                    reverse=(direction == 'gainers'))
    logger.info(f"Merged {len(ranked)} movers across {len(exchange_names)} exchanges")
    return ranked[:limit]


def fetch_trending(limit: int = 7) -> List[Dict]:
    """
    Fetch trending coins from CoinGecko's public trending endpoint.

    Args:
        limit: max coins to return

    Returns:
        List of {'name', 'symbol', 'market_cap_rank', 'price_change_24h'}
        (empty on failure — never raises)
    """
    try:
        request = urllib.request.Request(
            COINGECKO_TRENDING_URL,
            headers={'User-Agent': 'MemecoinsAI/0.1 (scanner)'})
        with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT) as response:
            import json
            data = json.loads(response.read().decode('utf-8'))
        coins = data.get('coins', [])[:limit]
        trending = []
        for entry in coins:
            item = entry.get('item', {})
            data_obj = item.get('data', {})
            trending.append({
                'name': item.get('name'),
                'symbol': item.get('symbol'),
                'market_cap_rank': data_obj.get('market_cap_rank'),
                'price_change_24h': data_obj.get('price_change_percentage_24h', {}).get('usd')
                if isinstance(data_obj.get('price_change_percentage_24h'), dict)
                else data_obj.get('price_change_percentage_24h'),
            })
        return trending
    except Exception as e:
        logger.error(f"Error fetching CoinGecko trending: {e}")
        return []


def format_report(movers: List[Dict], trending: List[Dict],
                  direction: str = 'gainers') -> str:
    """
    Build a plain-text report of movers and trending coins.

    Args:
        movers: ranked mover dicts (from fetch_top_movers/rank_movers)
        trending: trending coin dicts (from fetch_trending)
        direction: label for the movers section

    Returns:
        Multi-line report string
    """
    lines = [f"=== Hot tokens: top {len(movers)} {direction} (24h) ==="]
    for i, mover in enumerate(movers, 1):
        pct = mover['pct_change']
        volume = mover.get('volume')
        vol_text = f"{volume:,.0f}" if isinstance(volume, (int, float)) else 'n/a'
        source = f" [{mover['exchange']}]" if mover.get('exchange') else ''
        lines.append(f"{i:2d}. {mover['symbol']:<16} {pct:+8.2f}%  vol {vol_text}{source}")
    if trending:
        lines.append("")
        lines.append("=== Trending on CoinGecko ===")
        for i, coin in enumerate(trending, 1):
            rank = coin.get('market_cap_rank')
            rank_text = f"#{rank}" if rank else 'n/r'
            lines.append(f"{i}. {coin.get('name')} ({coin.get('symbol')}) {rank_text}")
    return '\n'.join(lines)


def main():
    """CLI: print the hot-token report; optionally alert via Telegram."""
    parser = argparse.ArgumentParser(description='MemecoinsAI hot token scanner')
    parser.add_argument('--exchange', default='binance')
    parser.add_argument('--quote', default=QUOTE)
    parser.add_argument('--limit', type=int, default=10)
    parser.add_argument('--losers', action='store_true',
                        help='show biggest losers instead of gainers')
    parser.add_argument('--min-volume', type=float, default=0.0,
                        help='skip pairs with 24h quote volume below this '
                             '(guards against low-liquidity traps)')
    parser.add_argument('--alert', action='store_true',
                        help='send the report through the Telegram alerter')
    args = parser.parse_args()
    from config import load_env_file  # load .env (Telegram creds) before alerts
    load_env_file()

    direction = 'losers' if args.losers else 'gainers'
    if args.exchange == 'all':
        movers = fetch_top_movers_multi(get_exchange_names(), quote=args.quote,
                                        limit=args.limit, direction=direction,
                                        min_volume=args.min_volume)
    else:
        movers = fetch_top_movers(args.exchange, quote=args.quote,
                                  limit=args.limit, direction=direction,
                                  min_volume=args.min_volume)
    trending = fetch_trending()
    report = format_report(movers, trending, direction=direction)
    print(report)
    if args.alert:
        TelegramAlerter().send(report)


if __name__ == '__main__':
    main()