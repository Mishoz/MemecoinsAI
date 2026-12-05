#!/usr/bin/env python3
"""
Telegram Alerting (P2 backlog item).

Sends trade/velocity/health alerts via the Telegram Bot API using only the
stdlib (urllib). Graceful degradation per AGENTS.md design rules: with no
token configured the alerter runs in LOG-ONLY mode (alerts are logged and
recorded, nothing is sent, no crash). This keeps development and CI fully
offline-safe.

Configuration (via .env, see .env.example):
    TELEGRAM_BOT_TOKEN=***
    TELEGRAM_CHAT_ID=...

Note: requirements.txt lists python-telegram-bot; this module intentionally
uses the plain Bot API over urllib instead (fewer deps, sync-friendly,
trivially testable). Flagged for leader review.
"""
import logging
import os
import urllib.parse
import urllib.request
from typing import Dict, List, Optional

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

TELEGRAM_API = 'https://api.telegram.org'
REQUEST_TIMEOUT = 10


def _post(url: str, payload: Dict[str, str]) -> bool:
    """
    POST url-encoded form data to the Telegram API.

    Args:
        url: full API endpoint URL
        payload: form fields (chat_id, text)

    Returns:
        True on HTTP 200, False otherwise (errors logged, never raised)
    """
    try:
        data = urllib.parse.urlencode(payload).encode('utf-8')
        request = urllib.request.Request(url, data=data)
        with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT) as response:
            return response.status == 200
    except Exception as e:
        logger.error(f"Telegram POST failed: {e}")
        return False


class TelegramAlerter:
    """Sends alerts to a Telegram chat; degrades to log-only when unconfigured."""

    def __init__(self, bot_token: Optional[str] = None,
                 chat_id: Optional[str] = None):
        """
        Args:
            bot_token: bot token (default from TELEGRAM_BOT_TOKEN env)
            chat_id: target chat (default from TELEGRAM_CHAT_ID env)
        """
        self.bot_token = bot_token if bot_token is not None else os.environ.get('TELEGRAM_BOT_TOKEN', '')
        self.chat_id = chat_id if chat_id is not None else os.environ.get('TELEGRAM_CHAT_ID', '')
        # Every alert is recorded here (sent or log-only) — useful for tests
        # and for a future outbox/dashboard.
        self.outbox: List[str] = []
        if not self.configured:
            logger.warning(
                "Telegram not configured (TELEGRAM_BOT_TOKEN/TELEGRAM_CHAT_ID); "
                "running in LOG-ONLY mode"
            )

    @property
    def configured(self) -> bool:
        """True when both token and chat id are present."""
        return bool(self.bot_token and self.chat_id)

    def send(self, text: str) -> bool:
        """
        Send one alert. In log-only mode, records and logs it instead.

        Args:
            text: alert message

        Returns:
            True when actually delivered to Telegram, False otherwise
        """
        self.outbox.append(text)
        if not self.configured:
            logger.info(f"[ALERT log-only] {text}")
            return False
        url = TELEGRAM_API + '/bot' + self.bot_token + '/sendMessage'
        delivered = _post(url, {'chat_id': self.chat_id, 'text': text})
        if delivered:
            logger.info(f"Telegram alert delivered: {text[:80]}")
        else:
            logger.error(f"Telegram alert NOT delivered: {text[:80]}")
        return delivered

    def send_trades(self, trades: List[Dict]) -> int:
        """
        Send a summary of executed (paper or live) trades.

        Args:
            trades: list of trade dicts (exchange/symbol/side/price/amount)

        Returns:
            Number of alerts delivered
        """
        if not trades:
            return 0
        lines = [f"{len(trades)} trade(s):"]
        for trade in trades:
            mode = 'paper' if trade.get('dry_run', True) else 'LIVE'
            lines.append(
                f"- {trade.get('side', '?').upper()} {trade.get('amount', '?')} "
                f"{trade.get('symbol', '?')} on {trade.get('exchange', '?')} "
                f"@ {trade.get('price', '?')} [{mode}]"
            )
        return 1 if self.send('\n'.join(lines)) else 0

    def send_velocity_alerts(self, alerts: List[str]) -> int:
        """
        Send sentiment velocity alerts (from sentiment_analysis.run_sentiment_pass).

        Args:
            alerts: list of alert strings

        Returns:
            Number of alerts delivered (0 when list is empty)
        """
        delivered = 0
        for alert in alerts:
            if self.send(f"Sentiment: {alert}"):
                delivered += 1
        return delivered


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(
        description='MemecoinsAI Telegram alerting (smoke test; log-only '
                    'when unconfigured)')
    parser.add_argument('--message',
                        default='MemecoinsAI alerting module smoke test')
    args = parser.parse_args()
    alerter = TelegramAlerter()
    alerter.send(args.message)
    print(f"Configured: {alerter.configured}, outbox: {len(alerter.outbox)}")