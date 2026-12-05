#!/usr/bin/env python3
"""
Sniper watcher: always-on price monitoring for a watchlist of pairs.

Fires the MOMENT a pair drops (or spikes) more than a threshold inside a
rolling time window — not on a cron cadence. WebSocket streaming via ccxt.pro
is preferred; REST polling at a short interval is the automatic fallback.

Read-only: this tool never places orders. Alerts go to the console always and
to Telegram only with --alert.

Detection core (PriceWindow / DropWatcher) is pure and offline-testable; the
network layer only feeds prices into it.
"""
import argparse
import asyncio
import json
import logging
import time
from collections import deque
from typing import Callable, Deque, Dict, List, Optional, Tuple

import config
from config import build_exchange

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class PriceWindow:
    """Rolling (timestamp, price) samples for one symbol."""

    def __init__(self, max_age_sec: float):
        self.max_age_sec = max_age_sec
        self.samples: Deque[Tuple[float, float]] = deque()

    def update(self, ts: float, price: float):
        self.samples.append((ts, price))
        self._prune(ts)

    def _prune(self, now: float):
        cutoff = now - self.max_age_sec
        while self.samples and self.samples[0][0] < cutoff:
            self.samples.popleft()

    def high_within(self, now: float, window_sec: float) -> Optional[float]:
        """Highest price in the last window_sec seconds (None if no samples)."""
        cutoff = now - window_sec
        prices = [p for ts, p in self.samples if ts >= cutoff]
        return max(prices) if prices else None

    def low_within(self, now: float, window_sec: float) -> Optional[float]:
        cutoff = now - window_sec
        prices = [p for ts, p in self.samples if ts >= cutoff]
        return min(prices) if prices else None


class DropWatcher:
    """
    Emits an event when a symbol moves more than a threshold inside a rolling
    window, with a per-symbol cooldown so one crash is not alerted every tick.

    Args:
        drop_pct: drop fraction that triggers (0.03 = 3% below window high)
        window_sec: rolling window length in seconds
        cooldown_sec: minimum seconds between events for one symbol
        spike_pct: optional upward trigger (None = drops only)
    """

    def __init__(self, drop_pct: float = 0.03, window_sec: float = 300.0,
                 cooldown_sec: float = 60.0,
                 spike_pct: Optional[float] = None):
        if drop_pct <= 0:
            raise ValueError("drop_pct must be positive")
        if window_sec <= 0:
            raise ValueError("window_sec must be positive")
        self.drop_pct = drop_pct
        self.window_sec = window_sec
        self.cooldown_sec = cooldown_sec
        self.spike_pct = spike_pct
        self.windows: Dict[str, PriceWindow] = {}
        self._last_event: Dict[str, float] = {}

    def feed(self, symbol: str, price: float,
             ts: Optional[float] = None) -> Optional[Dict]:
        """
        Feed one price update; return an event dict when a threshold trips.

        Event: {'symbol', 'kind' ('drop'|'spike'), 'price', 'ref' (window
        high/low), 'change_pct', 'ts'} or None.
        """
        if price is None or price <= 0:
            return None
        now = time.time() if ts is None else ts
        window = self.windows.setdefault(symbol, PriceWindow(self.window_sec))
        window.update(now, price)

        last = self._last_event.get(symbol, 0.0)
        if now - last < self.cooldown_sec:
            return None

        event = None
        high = window.high_within(now, self.window_sec)
        if high is not None and high > 0:
            drop = (high - price) / high
            if drop >= self.drop_pct:
                event = {'symbol': symbol, 'kind': 'drop', 'price': price,
                         'ref': high, 'change_pct': round(-drop * 100, 2),
                         'ts': now}
        if event is None and self.spike_pct is not None:
            low = window.low_within(now, self.window_sec)
            if low is not None and low > 0:
                spike = (price - low) / low
                if spike >= self.spike_pct:
                    event = {'symbol': symbol, 'kind': 'spike', 'price': price,
                             'ref': low, 'change_pct': round(spike * 100, 2),
                             'ts': now}
        if event is not None:
            self._last_event[symbol] = now
        return event


def format_event(event: Dict) -> str:
    kind = event['kind'].upper()
    return (f"{kind} {event['symbol']}: {event['change_pct']:+.2f}% "
            f"(price {event['price']} vs window {event['kind'] == 'drop' and 'high' or 'low'} "
            f"{event['ref']})")


def _resolve_symbols(args) -> List[str]:
    if args.symbols:
        return [s.strip() for s in args.symbols.split(',') if s.strip()]
    if args.allowlist:
        return list(config.SYMBOL_ALLOWLIST)
    raise SystemExit("provide --symbols PAIR,PAIR or --allowlist")


def run_watch(symbols: List[str], exchange_name: str = 'binance',
              drop_pct: float = 0.03, window_sec: float = 300.0,
              cooldown_sec: float = 60.0, spike_pct: Optional[float] = None,
              poll_interval: float = 2.0, duration: float = 0.0,
              alert: bool = False, on_event: Optional[Callable] = None):
    """
    Watch symbols until `duration` seconds elapse (0 = forever) or Ctrl-C.

    WebSocket streaming is attempted first; any failure falls back to REST
    polling at `poll_interval` seconds. Read-only — never places orders.
    """
    watcher = DropWatcher(drop_pct=drop_pct, window_sec=window_sec,
                          cooldown_sec=cooldown_sec, spike_pct=spike_pct)
    alerter = None
    if alert:
        from alerts import TelegramAlerter
        alerter = TelegramAlerter()

    def handle(event: Optional[Dict]):
        if event is None:
            return
        line = format_event(event)
        logger.warning(line)
        if on_event is not None:
            on_event(event)
        if alerter is not None:
            try:
                alerter.send(line)
            except Exception as e:
                logger.warning(f"Telegram alert failed (watching continues): {e}")

    try:
        exchange = build_exchange(exchange_name)
        if exchange is None:
            raise SystemExit(f"exchange {exchange_name} not in registry")

        use_ws = False
        try:
            import ccxt.pro  # noqa: F401
            use_ws = True
        except ImportError:
            logger.info("ccxt.pro unavailable; REST polling mode")

        if use_ws:
            use_ws = _run_ws(watcher, exchange_name, symbols, handle,
                             duration)
        if not use_ws:
            _run_poll(watcher, exchange, symbols, handle, poll_interval,
                      duration)
    except KeyboardInterrupt:
        logger.info("Watcher stopped by user")


def _run_ws(watcher: DropWatcher, exchange_name: str, symbols: List[str],
            handle: Callable, duration: float) -> bool:
    """
    asyncio WebSocket watch (one watch_ticker task per symbol).

    Returns True when streaming ran (even if it later errored), False when
    WebSocket setup failed and the caller should fall back to REST polling.
    """
    try:
        import ccxt.pro as ccxt_pro
    except ImportError:
        return False
    base = build_exchange(exchange_name)
    if base is None:
        return False
    try:
        pro = getattr(ccxt_pro, base.id)({'enableRateLimit': True})
    except Exception as e:
        logger.error(f"Could not build ccxt.pro instance: {e}")
        return False

    deadline = (time.monotonic() + duration) if duration > 0 else None

    async def watch_one(symbol: str):
        try:
            while True:
                if deadline is not None and time.monotonic() >= deadline:
                    break
                try:
                    ticker = await pro.watch_ticker(symbol)
                except Exception as e:
                    logger.warning(f"WS error {symbol}: {e}; retrying in 2s")
                    await asyncio.sleep(2.0)
                    continue
                price = ticker.get('last') if isinstance(ticker, dict) else None
                if price:
                    handle(watcher.feed(symbol, float(price)))
        finally:
            pass

    async def run_all():
        try:
            tasks = [asyncio.create_task(watch_one(s)) for s in symbols]
            if deadline is not None:
                await asyncio.sleep(duration)
                for t in tasks:
                    t.cancel()
                await asyncio.gather(*tasks, return_exceptions=True)
            else:
                await asyncio.gather(*tasks)
        finally:
            try:
                await pro.close()
            except Exception:
                pass

    try:
        logger.info(f"WS watching {len(symbols)} symbol(s) on {exchange_name}")
        asyncio.run(run_all())
        return True
    except KeyboardInterrupt:
        raise
    except Exception as e:
        logger.error(f"WebSocket watching failed: {e}; falling back to REST")
        return False


def _run_poll(watcher: DropWatcher, exchange, symbols: List[str],
              handle: Callable, poll_interval: float, duration: float):
    """REST polling fallback: fetch_ticker per symbol every poll_interval."""
    deadline = (time.monotonic() + duration) if duration > 0 else None
    logger.info(f"Polling {len(symbols)} symbol(s) every {poll_interval}s")
    while True:
        for symbol in symbols:
            if deadline is not None and time.monotonic() >= deadline:
                return
            try:
                ticker = exchange.fetch_ticker(symbol)
            except Exception as e:
                logger.warning(f"fetch_ticker {symbol} failed: {e}")
                continue
            price = ticker.get('last') if isinstance(ticker, dict) else None
            if price:
                handle(watcher.feed(symbol, float(price)))
        if deadline is not None and time.monotonic() >= deadline:
            return
        time.sleep(poll_interval)


def main():
    parser = argparse.ArgumentParser(
        description='Sniper watcher: alert the moment a pair drops/spikes '
                    'inside a rolling window (read-only, never orders)')
    parser.add_argument('--symbols', metavar='PAIR,PAIR',
                        help='comma-separated watchlist, e.g. PEPE/USDT,DOGE/USDT')
    parser.add_argument('--allowlist', action='store_true',
                        help='watch config.SYMBOL_ALLOWLIST instead')
    parser.add_argument('--exchange', default='binance')
    parser.add_argument('--drop-pct', type=float, default=3.0, metavar='PCT',
                        help='drop %% below window high that triggers (default 3)')
    parser.add_argument('--spike-pct', type=float, default=None, metavar='PCT',
                        help='also alert on rises of PCT%% above window low')
    parser.add_argument('--window', type=float, default=300.0, metavar='SEC',
                        help='rolling window length in seconds (default 300)')
    parser.add_argument('--cooldown', type=float, default=60.0, metavar='SEC',
                        help='per-symbol alert cooldown (default 60)')
    parser.add_argument('--poll-interval', type=float, default=2.0,
                        help='REST fallback poll interval (default 2s)')
    parser.add_argument('--duration', type=float, default=0.0, metavar='SEC',
                        help='run for SEC seconds then exit (0 = forever)')
    parser.add_argument('--alert', action='store_true',
                        help='also send events to Telegram (needs config)')
    parser.add_argument('--json', action='store_true',
                        help='print events as JSON lines (with --duration)')
    args = parser.parse_args()
    from config import load_env_file  # load .env (Telegram creds) before alerts
    load_env_file()

    symbols = _resolve_symbols(args)
    events: List[Dict] = []

    def collect(event):
        events.append(event)
        if args.json:
            print(json.dumps(event))

    run_watch(symbols, exchange_name=args.exchange,
              drop_pct=args.drop_pct / 100.0, window_sec=args.window,
              cooldown_sec=args.cooldown, spike_pct=(args.spike_pct / 100.0
                                                     if args.spike_pct else None),
              poll_interval=args.poll_interval, duration=args.duration,
              alert=args.alert, on_event=collect if args.json else None)
    if args.json:
        print(json.dumps({'events': len(events)}))


if __name__ == '__main__':
    main()