#!/usr/bin/env python3
"""
Sentiment MVP helpers (P1 backlog item).

HONEST SCOPE: real X/Telegram/Reddit feeds are Phase 2+ and need API keys.
Until then this module approximates "social velocity" with CoinGecko public
market-momentum data (24h price change, 24h volume) — the signals memecoin
crowds actually chase. Everything degrades gracefully: network failures
return zeros/empty lists instead of crashing (AGENTS.md design rules).

Interface expected by sentiment_analysis.py:
    collect_social_data(tokens) -> {token: {...signals}}
    compute_velocity(data)      -> {token: score}
    generate_alerts(velocity)   -> [alert strings]
"""
import json
import logging
import math
import urllib.parse
import urllib.request
from typing import Dict, List, Optional

import config

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

COINGECKO_BASE = 'https://api.coingecko.com/api/v3'
USER_AGENT = 'MemecoinsAI/0.1 (paper-trading research; public endpoints only)'
REQUEST_TIMEOUT = 10

# Cache: trading symbol -> CoinGecko coin id (resolved once per process).
_ID_CACHE: Dict[str, Optional[str]] = {}


def _http_get_json(url: str) -> Optional[Dict]:
    """
    GET a URL and parse JSON, using only the stdlib.

    Args:
        url: fully qualified http(s) URL

    Returns:
        parsed JSON dict/list, or None on any failure (logged, not raised)
    """
    try:
        request = urllib.request.Request(url, headers={'User-Agent': USER_AGENT})
        with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT) as response:
            return json.loads(response.read().decode('utf-8'))
    except Exception as e:
        logger.error(f"HTTP GET failed for {url}: {e}")
        return None


def _base_symbol(token: str) -> str:
    """Extract the base symbol from a trading pair ('DOGE/USDT' -> 'DOGE')."""
    return token.split('/')[0].upper()


def resolve_coingecko_id(token: str) -> Optional[str]:
    """
    Resolve a trading symbol to a CoinGecko coin id via /search.

    Args:
        token: trading symbol or base symbol (e.g., 'DOGE/USDT' or 'DOGE')

    Returns:
        CoinGecko coin id string, or None if unresolved
    """
    base = _base_symbol(token)
    if base in _ID_CACHE:
        return _ID_CACHE[base]

    query = urllib.parse.quote(base)
    payload = _http_get_json(f'{COINGECKO_BASE}/search?query={query}')
    coin_id = None
    if payload:
        coins = payload.get('coins', [])
        # Prefer an exact symbol match among the top results.
        for coin in coins:
            if coin.get('symbol', '').upper() == base:
                coin_id = coin.get('id')
                break
        if coin_id is None and coins:
            coin_id = coins[0].get('id')
    _ID_CACHE[base] = coin_id
    if coin_id:
        logger.info(f"Resolved {base} -> CoinGecko id '{coin_id}'")
    else:
        logger.error(f"Could not resolve {base} to a CoinGecko id")
    return coin_id


def collect_social_data(tokens: List[str]) -> Dict[str, Dict[str, float]]:
    """
    Collect public momentum signals per token as a sentiment proxy (MVP).

    Uses CoinGecko /coins/markets (no API key). On failure, returns zeroed
    signals for every token so downstream code never crashes.

    Args:
        tokens: trading symbols (e.g., ['DOGE/USDT', 'BTC/USDT'])

    Returns:
        {token: {'price_change_24h_pct': float, 'volume_24h_usd': float,
                 'social_proxy_score': float}}
    """
    signals: Dict[str, Dict[str, float]] = {
        token: {'price_change_24h_pct': 0.0, 'price_change_7d_pct': 0.0,
                'volume_24h_usd': 0.0, 'social_proxy_score': 0.0}
        for token in tokens
    }

    id_to_token: Dict[str, str] = {}
    try:
        for token in tokens:
            coin_id = resolve_coingecko_id(token)
            if coin_id:
                id_to_token[coin_id] = token

        if not id_to_token:
            logger.error("No tokens resolved on CoinGecko; returning zero signals")
            return signals

        ids_param = ','.join(id_to_token.keys())
        url = (f'{COINGECKO_BASE}/coins/markets?vs_currency=usd&ids={ids_param}'
               f'&price_change_percentage=24h,7d')
        payload = _http_get_json(url)
    except Exception as e:
        # Design rule (AGENTS.md §5): never crash the pipeline on data errors.
        logger.error(f"Signal collection failed unexpectedly: {e}")
        return signals
    if not payload or not isinstance(payload, list):
        logger.error("CoinGecko markets request failed; returning zero signals")
        return signals

    for coin in payload:
        token = id_to_token.get(coin.get('id'))
        if token is None:
            continue
        change = float(coin.get('price_change_percentage_24h') or 0.0)
        # CoinGecko names the 7d field '<window>_in_currency' for vs_currency.
        change_7d = float(coin.get('price_change_percentage_7d_in_currency') or 0.0)
        volume = float(coin.get('total_volume') or 0.0)
        # Proxy score: 24h change dominates; the 7d window adds sustained
        # momentum (weight 0.25, capped +/-20) to separate durable trends
        # from one-day pumps; heavy volume adds up to 2 extra points
        # (log-scaled). Range stays inside [-70, 72].
        weekly = max(min(change_7d * 0.25, 20.0), -20.0)
        volume_boost = min(math.log10(volume) / 10.0, 2.0) if volume > 0 else 0.0
        signals[token] = {
            'price_change_24h_pct': round(change, 4),
            'price_change_7d_pct': round(change_7d, 4),
            'volume_24h_usd': volume,
            'social_proxy_score': round(
                max(min(change, 50.0), -50.0) + weekly + volume_boost, 4),
        }
        logger.info(f"Collected signals for {token}: {signals[token]}")

    return signals


def compute_velocity(data: Dict[str, Dict[str, float]]) -> Dict[str, float]:
    """
    Compute a velocity score per token from collected signals.

    Pure function (no network): velocity is the social_proxy_score when
    present, else the mean of whatever numeric signals exist.

    Args:
        data: output of collect_social_data

    Returns:
        {token: velocity_score}
    """
    velocities: Dict[str, float] = {}
    for token, values in data.items():
        if 'social_proxy_score' in values:
            velocities[token] = float(values['social_proxy_score'])
        elif values:
            velocities[token] = sum(float(v) for v in values.values()) / len(values)
        else:
            velocities[token] = 0.0
    return velocities


def generate_alerts(velocity: Dict[str, float],
                    threshold: Optional[float] = None) -> List[str]:
    """
    Generate human-readable alerts for extreme velocity scores.

    Args:
        velocity: output of compute_velocity
        threshold: alert threshold (default from config.SENTIMENT_ALERT_THRESHOLD)

    Returns:
        List of alert strings (empty when nothing is extreme)
    """
    if threshold is None:
        threshold = config.SENTIMENT_ALERT_THRESHOLD
    alerts: List[str] = []
    for token, score in velocity.items():
        if score >= threshold:
            alerts.append(
                f"VELOCITY SPIKE {token}: score {score:.2f} >= {threshold:.2f} — momentum up"
            )
        elif score <= -threshold:
            alerts.append(
                f"VELOCITY DUMP {token}: score {score:.2f} <= -{threshold:.2f} — momentum down"
            )
    return alerts