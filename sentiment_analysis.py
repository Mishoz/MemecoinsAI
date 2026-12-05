#!/usr/bin/env python3
"""
Sentiment Analysis entry point (MVP).

Runs one sentiment pass: collect public momentum signals (helpers.py,
CoinGecko-backed MVP) -> compute velocity -> generate alerts. True
X/Telegram/Reddit feeds are Phase 2+ (see AGENTS.md §9 P1/P2).
"""
import logging
from typing import List, Optional

import config
from helpers import collect_social_data, compute_velocity, generate_alerts

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def run_sentiment_pass(tokens: Optional[List[str]] = None,
                       threshold: Optional[float] = None) -> List[str]:
    """
    Run one full sentiment pass over the given (or default) tokens.

    Args:
        tokens: trading symbols to scan (default: config.SYMBOL_ALLOWLIST)
        threshold: override config.SENTIMENT_ALERT_THRESHOLD (None = default)

    Returns:
        List of alert strings (empty when nothing is extreme)
    """
    if tokens is None:
        tokens = config.SYMBOL_ALLOWLIST
    logger.info(f"Sentiment pass over {len(tokens)} tokens: {tokens}")
    data = collect_social_data(tokens)
    velocity = compute_velocity(data)
    alerts = generate_alerts(velocity, threshold=threshold)
    for token, score in velocity.items():
        logger.info(f"Velocity {token}: {score:.2f}")
    return alerts


def main():
    """CLI entry: print alerts for the configured symbol allowlist."""
    import argparse
    parser = argparse.ArgumentParser(
        description='MemecoinsAI sentiment pass (CoinGecko momentum proxy)')
    parser.add_argument('--threshold', type=float, default=None,
                        help='override the sentiment alert threshold')
    args = parser.parse_args()

    alerts = run_sentiment_pass(threshold=args.threshold)
    if not alerts:
        print("No extreme velocity alerts this pass.")
    for alert in alerts:
        print(alert)


if __name__ == "__main__":
    main()