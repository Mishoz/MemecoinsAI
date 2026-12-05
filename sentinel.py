#!/usr/bin/env python3
"""
Sentinel: one end-to-end scan cycle tying the modules together.

Cycle (read-only — never places orders; dry-run ecosystem integration):
1. Top 24h movers merged across registered exchanges (scanner).
2. Sentiment proxy for the top tokens (CoinGecko momentum, helpers).
3. Velocity alerts at the configured threshold (helpers.generate_alerts).
4. Rug screen for the #1 mover (rug_check) — triage input only.
5. Optional Telegram delivery of velocity alerts (alerts; log-only default).

Usage:
    python sentinel.py                 # one cycle, compact report
    python sentinel.py --top 5         # wider mover set
    python sentinel.py --json          # machine-readable
    python sentinel.py --alert         # also push velocity alerts to Telegram
    python sentinel.py --no-rug        # skip the rug screen step
"""
import argparse
import json
import logging
import time
from typing import Dict, List, Optional

import config
from helpers import collect_social_data, compute_velocity, generate_alerts
from rug_check import assess_query
from scanner import fetch_top_movers_multi

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def run_cycle(top: int = 3, rug: bool = True, alert: bool = False,
              min_volume: float = 0.0) -> Dict:
    """
    Run one scan cycle; returns the report dict (never places orders).

    Args:
        top: number of movers to include
        rug: run the rug screen for the #1 mover
        alert: push velocity alerts to Telegram when configured
        min_volume: skip movers below this 24h quote volume

    Returns:
        {'movers', 'velocity', 'alerts', 'rug', optionally 'alerted'}
    """
    movers: List[Dict] = fetch_top_movers_multi(config.get_exchange_names(),
                                                limit=top,
                                                min_volume=min_volume)
    tokens = [m['symbol'] for m in movers]

    signals = collect_social_data(tokens) if tokens else {}
    velocity = compute_velocity(signals)
    alerts = generate_alerts(velocity,
                             threshold=config.SENTIMENT_ALERT_THRESHOLD)

    report: Dict = {'movers': movers, 'velocity': velocity, 'alerts': alerts,
                    'rug': None}

    if rug and movers:
        base = str(movers[0]['symbol']).split('/')[0]
        try:
            report['rug'] = assess_query(base, limit=5)
        except Exception as e:
            # Rug data is triage-only; a failure must not kill the cycle.
            logger.warning(f"Rug screen failed for {base}: {e}")
            report['rug'] = None

    if alert and alerts:
        from alerts import TelegramAlerter
        report['alerted'] = TelegramAlerter().send_velocity_alerts(alerts)

    return report


def format_report(report: Dict) -> str:
    """Render the cycle report as compact terminal text."""
    lines = ['=== Sentinel cycle ===']
    movers = report.get('movers') or []
    if movers:
        lines.append('Top movers:')
        for i, mover in enumerate(movers, 1):
            source = f" [{mover['exchange']}]" if mover.get('exchange') else ''
            lines.append(f" {i}. {mover['symbol']:<16} "
                         f"{mover['pct_change']:+8.2f}%{source}")
    velocity = report.get('velocity') or {}
    if velocity:
        lines.append('Sentiment velocity:')
        for token, score in velocity.items():
            lines.append(f" {token:<16} {score:+8.2f}")
    alerts = report.get('alerts') or []
    lines.append('Alerts: ' + ('; '.join(alerts) if alerts else 'none'))
    rug = report.get('rug')
    if rug:
        risks = ', '.join(f"{r['symbol']}:{r['risk']}" for r in rug[:3])
        lines.append(f'Rug screen (top mover): {risks} — heuristic only')
    return '\n'.join(lines)


def main():
    """CLI: run one sentinel cycle."""
    parser = argparse.ArgumentParser(description='MemecoinsAI sentinel cycle')
    parser.add_argument('--top', type=int, default=3,
                        help='number of top movers to include')
    parser.add_argument('--json', action='store_true',
                        help='machine-readable output')
    parser.add_argument('--alert', action='store_true',
                        help='push velocity alerts to Telegram')
    parser.add_argument('--no-rug', action='store_true',
                        help='skip the rug screen step')
    parser.add_argument('--min-volume', type=float, default=0.0,
                        help='skip movers below this 24h quote volume')
    parser.add_argument('--loop', type=float, default=0, metavar='SECONDS',
                        help='repeat the cycle every N seconds (0 = run once)')
    parser.add_argument('--cycles', type=int, default=0,
                        help='max cycles when looping (0 = unlimited)')
    args = parser.parse_args()
    from config import load_env_file  # load .env (Telegram creds) before alerts
    load_env_file()

    cycles = 0
    try:
        while True:
            report = run_cycle(top=args.top, rug=not args.no_rug,
                               alert=args.alert, min_volume=args.min_volume)
            if args.json:
                print(json.dumps(report, indent=2, default=str))
            else:
                print(format_report(report))
            cycles += 1
            if args.loop <= 0:
                break
            if args.cycles and cycles >= args.cycles:
                break
            time.sleep(args.loop)
    except KeyboardInterrupt:
        print(f"\nSentinel stopped after {cycles} cycle(s)")


if __name__ == '__main__':
    main()