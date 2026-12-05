#!/usr/bin/env python3
"""
Backtest Harness (P2 backlog item).

Momentum strategies (SMA fast/slow crossover, RSI oversold/overbought, MACD
signal-line cross) over public OHLCV data via ccxt, simulated as dry-run
fills with RiskManager sizing. NO real orders are ever placed. Signals fire
on bar close; fills happen at the NEXT bar's open (no lookahead). Intrabar
stop-loss/take-profit use bar low/high.

Usage:
    python backtest.py --exchange binance --symbol DOGE/USDT --days 30
    python backtest.py --symbol BTC/USDT --days 60 --fast 9 --slow 21 --save
"""
import argparse
import logging
from typing import Dict, List, Optional

import pandas as pd

import config
from config import build_exchange
from risk import RiskManager

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

TIMEFRAME = '1h'
DEFAULT_FEE_PCT = 0.001  # taker fee approximation


def fetch_ohlcv(exchange_name: str, symbol: str, days: int = 30,
                timeframe: str = TIMEFRAME) -> Optional[pd.DataFrame]:
    """
    Fetch historical OHLCV candles from a public endpoint (no keys).

    Args:
        exchange_name: registry key ('binance' or 'mexc')
        symbol: trading pair (e.g., 'DOGE/USDT')
        days: how far back to fetch
        timeframe: candle size (default '1h')

    Returns:
        DataFrame with columns ts/open/high/low/close/volume, or None on error
    """
    exchange = build_exchange(exchange_name)
    if exchange is None:
        return None
    try:
        since = exchange.milliseconds() - days * 86_400_000
        all_rows: List = []
        while True:
            rows = exchange.fetch_ohlcv(symbol, timeframe, since=since, limit=1000)
            if not rows:
                break
            all_rows.extend(rows)
            since = rows[-1][0] + 1
            if len(rows) < 1000:
                break
        df = pd.DataFrame(all_rows,
                          columns=['ts', 'open', 'high', 'low', 'close', 'volume'])
        df['ts'] = pd.to_datetime(df['ts'], unit='ms')
        logger.info(f"Fetched {len(df)} {timeframe} candles for {symbol} "
                    f"from {exchange_name}")
        return df
    except Exception as e:
        logger.error(f"Error fetching OHLCV for {symbol} from {exchange_name}: {e}")
        return None
    finally:
        exchange.close()


def add_signals(df: pd.DataFrame, fast: int = 9, slow: int = 21) -> pd.DataFrame:
    """
    Add SMA columns and a position signal column.

    signal: +1 when fast SMA crosses above slow (go long),
             0 when fast crosses below slow (go flat),
            NaN while SMAs are warming up.

    Args:
        df: OHLCV dataframe
        fast: fast SMA window
        slow: slow SMA window

    Returns:
        Copy of df with sma_fast, sma_slow, signal columns
    """
    out = df.copy()
    out['sma_fast'] = out['close'].rolling(fast).mean()
    out['sma_slow'] = out['close'].rolling(slow).mean()
    above = out['sma_fast'] > out['sma_slow']
    # Only flag crosses once the slow SMA is actually defined (no warmup
    # artifacts from shift fill values).
    valid = out['sma_slow'].notna()
    crossed_up = above & ~above.shift(1, fill_value=False) & valid
    crossed_down = ~above & above.shift(1, fill_value=True) & valid
    signal = pd.Series(float('nan'), index=out.index)
    signal[crossed_up] = 1.0
    signal[crossed_down] = 0.0
    out['signal'] = signal
    return out


def add_rsi_signals(df: pd.DataFrame, period: int = 14,
                    lower: float = 30.0, upper: float = 70.0) -> pd.DataFrame:
    """
    Add RSI (Wilder smoothing) columns and a position signal column.

    signal: +1 when RSI crosses back above `lower` (recovery from oversold),
             0 when RSI crosses below `upper` (cooling from overbought),
            NaN while RSI is warming up.

    Args:
        df: OHLCV dataframe
        period: RSI lookback window
        lower: oversold threshold (buy trigger)
        upper: overbought threshold (flat trigger)

    Returns:
        Copy of df with rsi, signal columns
    """
    out = df.copy()
    delta = out['close'].diff()
    gain = delta.clip(lower=0.0)
    loss = -delta.clip(upper=0.0)
    avg_gain = gain.ewm(alpha=1.0 / period, min_periods=period).mean()
    avg_loss = loss.ewm(alpha=1.0 / period, min_periods=period).mean()
    rs = avg_gain / avg_loss
    out['rsi'] = 100.0 - 100.0 / (1.0 + rs)
    valid = out['rsi'].notna()
    crossed_up = (out['rsi'] > lower) & (out['rsi'].shift(1) <= lower) & valid
    crossed_down = (out['rsi'] < upper) & (out['rsi'].shift(1) >= upper) & valid
    signal = pd.Series(float('nan'), index=out.index)
    signal[crossed_up] = 1.0
    signal[crossed_down] = 0.0
    out['signal'] = signal
    return out


def add_macd_signals(df: pd.DataFrame, fast: int = 12, slow: int = 26,
                     signal: int = 9) -> pd.DataFrame:
    """
    Add MACD (EMA fast/slow + signal EMA) columns and a position signal column.

    signal: +1 when the MACD line crosses above its signal line (momentum
            turns up), 0 when it crosses below (momentum fades),
            NaN until the signal EMA is defined (warmup).

    Args:
        df: OHLCV dataframe
        fast: fast EMA span (default 12)
        slow: slow EMA span (default 26)
        signal: signal-line EMA span of the MACD line (default 9)

    Returns:
        Copy of df with macd, macd_signal, macd_hist, signal columns
    """
    out = df.copy()
    ema_fast = out['close'].ewm(span=fast, min_periods=fast).mean()
    ema_slow = out['close'].ewm(span=slow, min_periods=slow).mean()
    macd = ema_fast - ema_slow
    sig_line = macd.ewm(span=signal, min_periods=signal).mean()
    out['macd'] = macd
    out['macd_signal'] = sig_line
    out['macd_hist'] = macd - sig_line
    above = macd > sig_line
    # Only flag crosses once the signal line is actually defined (no warmup
    # artifacts from shift fill values).
    valid = sig_line.notna()
    crossed_up = above & ~above.shift(1, fill_value=False) & valid
    crossed_down = ~above & above.shift(1, fill_value=True) & valid
    signal_col = pd.Series(float('nan'), index=out.index)
    signal_col[crossed_up] = 1.0
    signal_col[crossed_down] = 0.0
    out['signal'] = signal_col
    return out


def add_scalp_signals(df: pd.DataFrame, fast: int = 9, slow: int = 21,
                      volume_window: int = 20, volume_mult: float = 1.5,
                      rsi_period: int = 7, rsi_exit: float = 80.0) -> pd.DataFrame:
    """
    Add a momentum-scalp signal column (short holds, quick profits).

    signal: +1 when the fast EMA crosses above the slow EMA ON A VOLUME
            SURGE (volume > volume_mult * its rolling mean) — a
            scalp-worthy momentum burst; 0 when the fast EMA crosses back
            below the slow EMA or RSI spikes above `rsi_exit` (take profit
            into strength); NaN during warmup.

    Scalping exits are signal-driven (fast), with the engine's fixed
    stop-loss / take-profit kept as the safety net underneath.

    Args:
        df: OHLCV dataframe (close + volume required)
        fast: fast EMA span (default 9)
        slow: slow EMA span (default 21)
        volume_window: rolling mean window for the volume baseline
        volume_mult: surge multiplier over the volume baseline to enter
        rsi_period: RSI window for the blow-off exit
        rsi_exit: RSI level that forces a take-profit exit

    Returns:
        Copy of df with ema_fast, ema_slow, volume_sma, rsi, signal columns
    """
    out = df.copy()
    ema_fast = out['close'].ewm(span=fast, min_periods=fast).mean()
    ema_slow = out['close'].ewm(span=slow, min_periods=slow).mean()
    out['ema_fast'] = ema_fast
    out['ema_slow'] = ema_slow
    vol_sma = out['volume'].rolling(volume_window,
                                    min_periods=volume_window).mean()
    out['volume_sma'] = vol_sma
    delta = out['close'].diff()
    gain = delta.clip(lower=0.0)
    loss = -delta.clip(upper=0.0)
    avg_gain = gain.ewm(alpha=1.0 / rsi_period, min_periods=rsi_period).mean()
    avg_loss = loss.ewm(alpha=1.0 / rsi_period, min_periods=rsi_period).mean()
    rs = avg_gain / avg_loss
    out['rsi'] = 100.0 - 100.0 / (1.0 + rs)

    valid = ema_slow.notna() & vol_sma.notna()
    above = ema_fast > ema_slow
    surge = out['volume'] > (vol_sma * volume_mult)
    crossed_up = above & ~above.shift(1, fill_value=False) & valid & surge
    crossed_down = ~above & above.shift(1, fill_value=True) & valid
    rsi_spike = (out['rsi'] > rsi_exit) & valid
    signal = pd.Series(float('nan'), index=out.index)
    signal[crossed_up] = 1.0
    signal[(crossed_down | rsi_spike) & ~crossed_up] = 0.0
    out['signal'] = signal
    return out


def build_signals(df: pd.DataFrame, strategy: str = 'sma', **params) -> pd.DataFrame:
    """Dispatch to the signal builder for the named strategy, passing only
    the parameters that strategy accepts."""
    if strategy == 'rsi':
        allowed = {'period', 'lower', 'upper'}
        return add_rsi_signals(df, **{k: v for k, v in params.items()
                                      if k in allowed})
    if strategy == 'macd':
        allowed = {'fast', 'slow', 'signal'}
        return add_macd_signals(df, **{k: v for k, v in params.items()
                                       if k in allowed})
    if strategy == 'scalp':
        allowed = {'fast', 'slow', 'volume_window', 'volume_mult',
                   'rsi_period', 'rsi_exit'}
        return add_scalp_signals(df, **{k: v for k, v in params.items()
                                        if k in allowed})
    if strategy == 'sma':
        allowed = {'fast', 'slow'}
        return add_signals(df, **{k: v for k, v in params.items()
                                  if k in allowed})
    raise ValueError(f"Unknown strategy: {strategy}")


def add_atr(df: pd.DataFrame, period: int = 14) -> pd.DataFrame:
    """
    Add an 'atr' column: simple rolling mean of the True Range.

    True Range = max(high - low, |high - prev_close|, |low - prev_close|).
    Warmup bars get NaN (no position should be sized on them).

    Args:
        df: OHLCV dataframe with high/low/close columns
        period: rolling window length

    Returns:
        Copy of df with an added 'atr' column
    """
    prev_close = df['close'].shift(1)
    true_range = pd.concat([
        df['high'] - df['low'],
        (df['high'] - prev_close).abs(),
        (df['low'] - prev_close).abs(),
    ], axis=1).max(axis=1)
    out = df.copy()
    out['atr'] = true_range.rolling(period).mean()
    return out


def run_backtest(df: pd.DataFrame, risk: Optional[RiskManager] = None,
                 starting_equity: float = 1000.0,
                 fee_pct: float = DEFAULT_FEE_PCT,
                 vol_sizing: bool = False,
                 atr_stop_mult: Optional[float] = None) -> Dict:
    """
    Simulate a signal-driven strategy over an OHLCV dataframe (see
    add_signals / add_rsi_signals / add_macd_signals for signal sources).

    Rules:
    - signal +1 on bar close -> buy at NEXT bar open, sized by RiskManager.
    - signal 0 on bar close  -> sell at NEXT bar open.
    - intrabar: bar low <= stop-loss OR bar high >= take-profit exits first
      (stop-loss checked before take-profit on the same bar — conservative).
    - fees applied to both legs.

    Args:
        df: dataframe with signal column (see add_signals)
        risk: RiskManager instance (default: config limits)
        starting_equity: initial quote-currency equity
        fee_pct: fee fraction per leg (e.g. 0.001 = 0.1%)
        vol_sizing: size entries with RiskManager.volatility_adjusted_size
            (ATR computed on the fly when the df lacks an 'atr' column)
        atr_stop_mult: when set, exits use an ATR-based stop
            (entry - atr_stop_mult * ATR-at-entry) instead of the fixed
            stop_loss_pct; take-profit stays fixed-percentage

    Returns:
        dict: equity_curve, trades, and metrics (final_equity,
        total_return_pct, max_drawdown_pct, n_trades, n_wins, drawdown_breached)
    """
    if risk is None:
        risk = RiskManager()
    if (vol_sizing or atr_stop_mult is not None) and 'atr' not in df.columns:
        df = add_atr(df)
    equity = starting_equity
    equity_curve: List[float] = [equity]
    trades: List[Dict] = []
    position: Optional[Dict] = None  # {'amount', 'entry'}

    rows = df.to_dict('records')
    for i in range(len(rows) - 1):  # last bar has no next bar to fill on
        bar = rows[i]
        nxt = rows[i + 1]

        # 1) Intrabar risk checks on an open position (conservative ordering).
        #    Stops/targets are based on the RAW entry price; fees are applied
        #    to the PnL legs, not to the risk levels.
        if position is not None:
            # ATR-based stop (when enabled) takes precedence over the fixed
            # percentage stop; take-profit is always fixed-percentage.
            atr_stop = position.get('stop_price')
            if atr_stop is not None:
                exit_reason = None
                if bar['low'] <= atr_stop:
                    exit_reason = 'stop_loss'
                elif bar['high'] >= risk.take_profit_price(position['entry']):
                    exit_reason = 'take_profit'
                exit_price = (atr_stop if exit_reason == 'stop_loss'
                              else risk.take_profit_price(position['entry'])
                              if exit_reason == 'take_profit' else None)
            else:
                exit_reason = risk.check_exit(position['entry'], bar['close'],
                                              bar_low=bar['low'], bar_high=bar['high'])
                exit_price = (risk.stop_loss_price(position['entry'])
                              if exit_reason == 'stop_loss'
                              else risk.take_profit_price(position['entry'])
                              if exit_reason == 'take_profit' else None)
            if exit_reason:
                proceeds = position['amount'] * exit_price * (1 - fee_pct)
                pnl = proceeds - position['amount'] * position['entry'] * (1 + fee_pct)
                equity += proceeds
                trades.append({
                    'exit_bar': str(bar['ts']), 'reason': exit_reason,
                    'entry': position['entry'], 'exit': exit_price,
                    'amount': position['amount'], 'pnl': pnl,
                })
                position = None
                equity_curve.append(equity)
                continue

        # 2) Signal-driven entries/exits, filled at next bar open (raw price).
        signal = bar.get('signal')
        if signal == 1.0 and position is None:
            entry_price = nxt['open']
            if vol_sizing:
                size_quote = min(risk.volatility_adjusted_size(
                    equity, entry_price, bar.get('atr')), equity)
            else:
                size_quote = min(risk.position_size(equity), equity)
            if size_quote > 0:
                amount = size_quote / entry_price
                stop_price = None
                if atr_stop_mult is not None:
                    atr_value = bar.get('atr')
                    if atr_value is not None and atr_value == atr_value \
                            and atr_value > 0:
                        stop_price = entry_price - atr_stop_mult * atr_value
                equity -= amount * entry_price * (1 + fee_pct)
                position = {'amount': amount, 'entry': entry_price,
                            'stop_price': stop_price}
        elif signal == 0.0 and position is not None:
            exit_price = nxt['open']
            proceeds = position['amount'] * exit_price * (1 - fee_pct)
            pnl = proceeds - position['amount'] * position['entry'] * (1 + fee_pct)
            equity += proceeds
            trades.append({
                'exit_bar': str(nxt['ts']), 'reason': 'signal',
                'entry': position['entry'], 'exit': exit_price,
                'amount': position['amount'], 'pnl': pnl,
            })
            position = None
            equity_curve.append(equity)

    # Mark-to-market the open position at the last close (if any).
    if position is not None and rows:
        equity += position['amount'] * rows[-1]['close']

    max_dd = risk.max_drawdown(equity_curve)
    wins = sum(1 for t in trades if t['pnl'] > 0)
    metrics = {
        'final_equity': round(equity, 4),
        'total_return_pct': round((equity / starting_equity - 1) * 100, 4),
        'max_drawdown_pct': round(max_dd * 100, 4),
        'n_trades': len(trades),
        'n_wins': wins,
        'drawdown_breached': risk.breach_drawdown(equity_curve),
    }
    return {'equity_curve': equity_curve, 'trades': trades, 'metrics': metrics}


def run_chunked_backtest(df: pd.DataFrame, risk: Optional[RiskManager] = None,
                         starting_equity: float = 1000.0,
                         fee_pct: float = DEFAULT_FEE_PCT,
                         chunk_hours: int = 168,
                         vol_sizing: bool = False,
                         atr_stop_mult: Optional[float] = None) -> Dict:
    """
    Split candles into fixed-size time chunks and backtest each independently
    (equity resets per chunk). Reveals strategy stability across market
    regimes instead of one cumulative curve.

    Signals must already be on `df` (causal — computed on the full series,
    no lookahead introduced by the split).

    Args:
        df: dataframe with a signal column
        risk: RiskManager instance (default: config limits)
        starting_equity: equity reset at the start of each chunk
        fee_pct: fee fraction per leg
        chunk_hours: chunk size in bars (1h timeframe default)

    Returns:
        dict: {'chunks': [per-chunk metrics dicts], 'summary': {...}}
    """
    chunks: List[Dict] = []
    n = len(df)
    start = 0
    while start < n:
        piece = df.iloc[start:start + chunk_hours]
        if len(piece) >= 2:
            result = run_backtest(piece, risk=risk,
                                  starting_equity=starting_equity,
                                  fee_pct=fee_pct, vol_sizing=vol_sizing,
                                  atr_stop_mult=atr_stop_mult)
            chunks.append(result['metrics'])
        start += chunk_hours
    returns = [c['total_return_pct'] for c in chunks]
    summary = {
        'n_chunks': len(chunks),
        'n_positive_chunks': sum(1 for r in returns if r > 0),
        'mean_return_pct': round(sum(returns) / len(returns), 4) if returns else 0.0,
        'best_return_pct': max(returns) if returns else 0.0,
        'worst_return_pct': min(returns) if returns else 0.0,
    }
    return {'chunks': chunks, 'summary': summary}


def build_report_file(path: str, exchange: str = 'binance', fast: int = 9,
                      slow: int = 21, equity: float = 1000.0,
                      symbols: tuple = ('BTC/USDT', 'ETH/USDT', 'DOGE/USDT'),
                      days_list: tuple = (30, 90),
                      chunk_hours: int = 168) -> str:
    """
    Run the backtest matrix and write a markdown report (P2 gate deliverable).

    Args:
        path: output markdown file path
        exchange: registry key for data
        fast/slow: SMA windows
        equity: starting equity per run
        symbols: pairs to test
        days_list: history windows in days
        chunk_hours: bar size for the chunk-stability table (0 disables it)

    Returns:
        The path written
    """
    import os
    from datetime import date
    lines = [
        '# Backtest Report (dry-run simulation)',
        '',
        f'Generated: {date.today().isoformat()} | strategies: SMA {fast}/{slow} '
        f'crossover, RSI 14 (30/70), MACD 12/26/9, SCALP 9/21 + volume surge | '
        f'data: {exchange} 1h OHLCV '
        f'(public) | fees: {DEFAULT_FEE_PCT * 100:.2f}%/leg | starting equity: {equity:.0f}',
        '',
        'NO real orders are placed. This is a simulation for review only — '
        'live trading additionally requires human approval (AGENTS.md §8).',
        '',
        '| Strategy | Symbol | Days | Final equity | Return % | BH % | Max DD % | Trades | Wins | DD breached |',
        '|----------|--------|------|--------------|----------|------|---------|--------|------|-------------|',
    ]
    strategies = [
        ('SMA', dict(strategy='sma', fast=fast, slow=slow)),
        ('RSI', dict(strategy='rsi')),
        ('MACD', dict(strategy='macd')),
        ('SCALP', dict(strategy='scalp')),
    ]
    chunk_lines = []
    for symbol in symbols:
        for days in days_list:
            df = fetch_ohlcv(exchange, symbol, days=days)
            if df is None or df.empty:
                for label, _ in strategies:
                    lines.append(f'| {label} | {symbol} | {days} | — | no data '
                                 f'| — | — | — | — | — |')
                continue
            # Buy & hold benchmark over the same window (first open -> last close).
            first_open = float(df['open'].iloc[0])
            last_close = float(df['close'].iloc[-1])
            bh_pct = round((last_close - first_open) / first_open * 100.0, 4) \
                if first_open else 0.0
            for label, params in strategies:
                sig_df = build_signals(df, **params)
                metrics = run_backtest(sig_df, starting_equity=equity)['metrics']
                lines.append(
                    f"| {label} | {symbol} | {days} | {metrics['final_equity']} | "
                    f"{metrics['total_return_pct']} | {bh_pct} | "
                    f"{metrics['max_drawdown_pct']} | "
                    f"{metrics['n_trades']} | {metrics['n_wins']} | "
                    f"{metrics['drawdown_breached']} |"
                )
                if chunk_hours > 0:
                    summary = run_chunked_backtest(
                        sig_df, starting_equity=equity,
                        chunk_hours=chunk_hours)['summary']
                    chunk_lines.append(
                        f"| {label} (chunked) | {symbol} | {days} | "
                        f"{summary['n_chunks']} | {summary['n_positive_chunks']} | "
                        f"{summary['mean_return_pct']} | {summary['best_return_pct']} | "
                        f"{summary['worst_return_pct']} |"
                    )
    lines.append('')
    if chunk_lines:
        lines += [
            f'## Chunk Stability ({chunk_hours}-bar chunks)',
            '',
            'Each window is split into independent chunks with equity reset — '
            'a robustness view across market regimes (walk-forward style).',
            '',
            '| Strategy | Symbol | Days | Chunks | Positive | Mean % | Best % | Worst % |',
            '|----------|--------|------|--------|----------|--------|---------|---------|',
        ]
        lines += chunk_lines
        lines.append('')
    lines += [
        '## Notes',
        '- SMA: buy on fast/slow cross-up, flat on cross-down. RSI 14: buy on '
        'recovery above 30, flat on cooling below 70. MACD 12/26/9: buy when '
        'the MACD line crosses above its signal line, flat when it crosses below.',
        '- Fills at next bar open (no lookahead); intrabar SL/TP use bar '
        'low/high with stop-loss checked first (conservative).',
        '- Position sizing: RiskManager max_position_pct of current equity; '
        'stops/targets/drawdown per config.RISK_LIMITS.',
        '- Chunk Stability: independent per-window runs (equity resets each '
        'chunk); positive-chunk count is the key robustness signal.',
        '- BH %: buy & hold benchmark over the same window (first open to last '
        'close, no fees) — context for whether the strategy beats passive holding.',
        '- Results are heuristic evidence for review, not a profitability claim.',
    ]
    os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
    with open(path, 'w', encoding='utf-8') as handle:
        handle.write('\n'.join(lines) + '\n')
    logger.info(f"Backtest report written to {path}")
    return path


def main():
    """CLI: fetch candles, run the backtest, print a report."""
    parser = argparse.ArgumentParser(description='MemecoinsAI momentum backtest')
    parser.add_argument('--exchange', default='binance')
    parser.add_argument('--symbol', default='DOGE/USDT')
    parser.add_argument('--days', type=int, default=30)
    parser.add_argument('--fast', type=int, default=9)
    parser.add_argument('--slow', type=int, default=21)
    parser.add_argument('--strategy', choices=['sma', 'rsi', 'macd', 'scalp'],
                        default='sma',
                        help='signal strategy (default: sma; scalp = EMA '
                             'cross + volume-surge entries, RSI-spike/cross-'
                             'down exits)')
    parser.add_argument('--equity', type=float, default=1000.0)
    parser.add_argument('--vol-sizing', action='store_true',
                        help='size entries by ATR (volatility-targeted '
                             'sizing via RiskManager) instead of the flat cap')
    parser.add_argument('--atr-stop', type=float, default=None, metavar='MULT',
                        help='use an ATR-based stop-loss (entry - MULT*ATR) '
                             'instead of the fixed stop_loss_pct')
    parser.add_argument('--chunks', type=int, default=None, metavar='BARS',
                        help='run chunked validation with BARS-sized windows '
                             '(e.g. 168 = weekly) instead of one cumulative run')
    parser.add_argument('--save', action='store_true',
                        help='record simulated trades into the persistence store')
    parser.add_argument('--report', metavar='PATH', nargs='?',
                        const='reports/BACKTEST_REPORT.md', default=None,
                        help='write the multi-symbol markdown report matrix '
                             'to PATH (default reports/BACKTEST_REPORT.md)')
    args = parser.parse_args()

    if args.report:
        build_report_file(args.report, exchange=args.exchange, fast=args.fast,
                          slow=args.slow, equity=args.equity)
        return

    df = fetch_ohlcv(args.exchange, args.symbol, days=args.days)
    if df is None or df.empty:
        logger.error("No OHLCV data; aborting")
        return
    df = build_signals(df, strategy=args.strategy, fast=args.fast, slow=args.slow)

    if args.chunks:
        result = run_chunked_backtest(df, starting_equity=args.equity,
                                      chunk_hours=args.chunks,
                                      vol_sizing=args.vol_sizing,
                                      atr_stop_mult=args.atr_stop)
        print(f"\n=== Chunked backtest: {args.symbol} on {args.exchange} "
              f"({args.days}d, {args.strategy.upper()}, {args.chunks}-bar chunks) ===")
        for i, metrics in enumerate(result['chunks'], start=1):
            print(f"chunk {i}: return {metrics['total_return_pct']}% "
                  f"dd {metrics['max_drawdown_pct']}% trades {metrics['n_trades']}")
        print(f"summary: {result['summary']}")
        return

    result = run_backtest(df, starting_equity=args.equity,
                          vol_sizing=args.vol_sizing,
                          atr_stop_mult=args.atr_stop)

    print(f"\n=== Backtest report: {args.symbol} on {args.exchange} "
          f"({args.days}d, {args.strategy.upper()}) ===")
    for key, value in result['metrics'].items():
        print(f"{key}: {value}")
    if args.save:
        from persistence import PersistenceStore
        store = PersistenceStore()
        for trade in result['trades']:
            store.record_trade({
                'exchange': args.exchange, 'symbol': args.symbol,
                'side': 'sell', 'amount': trade['amount'],
                'price': trade['exit'], 'cost': trade['amount'] * trade['exit'],
                'dry_run': True, 'status': f"backtest-{trade['reason']}",
            })
        store.close()
        logger.info(f"Saved {len(result['trades'])} simulated trades")


if __name__ == '__main__':
    main()