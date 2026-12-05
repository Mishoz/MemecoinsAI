#!/usr/bin/env python3
"""
Rug Pull Check (P3 backlog item — MVP heuristics).

Screens DEX pairs via the public DexScreener API (no key required) and flags
classic rug-pull warning signs:

- low_liquidity:         pool liquidity under $10k (easy to drain)
- young_pair:            pair created less than 7 days ago
- low_activity:          fewer than 50 trades in 24h (no organic interest)
- thin_liquidity_vs_fdv: liquidity under 1% of fully diluted value
                         (valuation not backed by real depth)

Risk level: 0 flags = low, 1-2 = medium, 3+ = high.

HONEST SCOPE: these are heuristic red flags, NOT a guarantee. A clean screen
does not mean "safe"; flagged tokens are not automatically scams. Per the
backlog this item was research-first — treat output as triage input for a
human, never as an auto-trading signal (AGENTS.md §8).

Usage:
    python rug_check.py PEPE
    python rug_check.py 0x... --json
"""
import argparse
import json
import logging
import time
import urllib.parse
import urllib.request
from typing import Dict, List, Optional

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

DEXSCREENER_SEARCH_URL = 'https://api.dexscreener.com/latest/dex/search'
REQUEST_TIMEOUT = 15
MIN_LIQUIDITY_USD = 10_000.0
MIN_PAIR_AGE_DAYS = 7.0
MIN_TRADES_24H = 50
MIN_LIQ_FDVS_RATIO = 0.01


def fetch_pairs(query: str, limit: int = 10) -> List[Dict]:
    """
    Search DexScreener for pairs matching a query (token symbol or address).

    Args:
        query: token symbol (e.g. 'PEPE') or contract address
        limit: max pairs to return

    Returns:
        List of raw pair dicts (empty on failure — never raises)
    """
    try:
        url = DEXSCREENER_SEARCH_URL + '?q=' + urllib.parse.quote(query)
        request = urllib.request.Request(
            url, headers={'User-Agent': 'MemecoinsAI/0.1 (rug-check)'})
        with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT) as response:
            data = json.loads(response.read().decode('utf-8'))
        pairs = data.get('pairs') or []
        return pairs[:limit]
    except Exception as e:
        logger.error(f"DexScreener search failed for '{query}': {e}")
        return []


def assess_pair(pair: Dict, now_ms: Optional[float] = None) -> Dict:
    """
    Apply rug-pull heuristics to one DexScreener pair (pure function).

    Args:
        pair: raw pair dict from fetch_pairs (missing fields degrade safely)
        now_ms: current time in ms (default: time.time()*1000)

    Returns:
        {'symbol', 'chain', 'dex', 'liquidity_usd', 'age_days', 'trades_24h',
         'liq_fdv_ratio', 'flags', 'risk'}
    """
    now_ms = now_ms if now_ms is not None else time.time() * 1000
    base = pair.get('baseToken') or {}
    liquidity = (pair.get('liquidity') or {}).get('usd')
    fdv = pair.get('fdv') or pair.get('marketCap')
    txns = (pair.get('txns') or {}).get('h24') or {}
    trades_24h = (txns.get('buys') or 0) + (txns.get('sells') or 0)
    created = pair.get('pairCreatedAt')

    age_days = None
    if isinstance(created, (int, float)) and created > 0:
        age_days = (now_ms - created) / 86_400_000.0

    liq_fdv_ratio = None
    if liquidity and fdv and fdv > 0:
        liq_fdv_ratio = liquidity / fdv

    flags: List[str] = []
    if liquidity is None or liquidity < MIN_LIQUIDITY_USD:
        flags.append('low_liquidity')
    if age_days is not None and age_days < MIN_PAIR_AGE_DAYS:
        flags.append('young_pair')
    if trades_24h < MIN_TRADES_24H:
        flags.append('low_activity')
    if liq_fdv_ratio is not None and liq_fdv_ratio < MIN_LIQ_FDVS_RATIO:
        flags.append('thin_liquidity_vs_fdv')

    if len(flags) == 0:
        risk = 'low'
    elif len(flags) <= 2:
        risk = 'medium'
    else:
        risk = 'high'

    return {
        'symbol': f"{base.get('symbol', '?')}/{(pair.get('quoteToken') or {}).get('symbol', '?')}",
        'chain': pair.get('chainId'),
        'dex': pair.get('dexId'),
        'liquidity_usd': liquidity,
        'age_days': round(age_days, 2) if age_days is not None else None,
        'trades_24h': trades_24h,
        'liq_fdv_ratio': round(liq_fdv_ratio, 4) if liq_fdv_ratio is not None else None,
        'flags': flags,
        'risk': risk,
    }


def assess_query(query: str, limit: int = 10) -> List[Dict]:
    """
    Fetch pairs for a query and assess each one.

    Args:
        query: token symbol or contract address
        limit: max pairs

    Returns:
        List of assessment dicts (possibly empty when the API fails)
    """
    pairs = fetch_pairs(query, limit=limit)
    return [assess_pair(pair) for pair in pairs]


def _print_query_results(query: str, results: List[Dict]) -> None:
    """Print the assessment table for one query (or a not-found placeholder)."""
    if not results:
        print(f"No pairs found for '{query}' (or API unavailable).")
        return
    print(f"=== Rug screen: {query} ({len(results)} pairs) ===")
    print(f"{'PAIR':<22} {'CHAIN':<10} {'RISK':<7} {'LIQ $':>12} {'AGE d':>7} "
          f"{'TRADES':>7}  FLAGS")
    for result in results:
        liq = result['liquidity_usd']
        liq_text = f"{liq:,.0f}" if isinstance(liq, (int, float)) else 'n/a'
        age = result['age_days']
        age_text = f"{age:.1f}" if age is not None else 'n/a'
        flags = ','.join(result['flags']) or '-'
        print(f"{result['symbol']:<22} {str(result['chain']):<10} "
              f"{result['risk']:<7} {liq_text:>12} {age_text:>7} "
              f"{result['trades_24h']:>7}  {flags}")


def main():
    """CLI: screen a token via DexScreener and print risk assessments."""
    parser = argparse.ArgumentParser(description='MemecoinsAI rug-pull screen (heuristic MVP)')
    parser.add_argument('query', nargs='?', default=None,
                        help='token symbol or contract address')
    parser.add_argument('--limit', type=int, default=10)
    parser.add_argument('--json', action='store_true', help='machine-readable output')
    parser.add_argument('--allowlist', action='store_true',
                        help='screen every token in config.SYMBOL_ALLOWLIST')
    args = parser.parse_args()

    if args.allowlist or args.query is None:
        from config import SYMBOL_ALLOWLIST
        queries = sorted({str(s).split('/')[0].upper() for s in SYMBOL_ALLOWLIST})
        if args.json:
            print(json.dumps({q: assess_query(q, limit=args.limit)
                              for q in queries}, indent=2))
            return
        for query in queries:
            _print_query_results(query, assess_query(query, limit=args.limit))
            print()
        print("Heuristic red flags only — not a safety guarantee. "
              "Human review required.")
        return

    results = assess_query(args.query, limit=args.limit)
    if args.json:
        print(json.dumps(results, indent=2))
        return
    _print_query_results(args.query, results)
    print("\nHeuristic red flags only — not a safety guarantee. Human review required.")


if __name__ == '__main__':
    main()