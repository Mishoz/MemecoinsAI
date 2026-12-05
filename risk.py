#!/usr/bin/env python3
"""
Risk Management Module (P2 backlog item).

Position sizing, stop-loss / take-profit pricing, and a max-drawdown guard,
all driven by config.RISK_LIMITS (Barbell Model: small, controlled positions).
Pure logic — no network, no exchange calls — so it is fully testable offline.
"""
import logging
from typing import Dict, List, Optional

import config

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class RiskManager:
    """Applies the configured hard risk limits to trades and equity curves."""

    def __init__(self, limits: Optional[Dict[str, float]] = None):
        """
        Args:
            limits: override dict (default: config.RISK_LIMITS)
        """
        self.limits = dict(limits) if limits else dict(config.RISK_LIMITS)

    def position_size(self, equity: float) -> float:
        """
        Max quote-currency amount risked per trade.

        Args:
            equity: current portfolio equity in quote currency (e.g. USDT)

        Returns:
            Position size = equity * max_position_pct
        """
        return equity * self.limits['max_position_pct']

    def atr_stop_price(self, entry_price: float, atr: float,
                       atr_mult: float = 2.0) -> float:
        """
        Volatility-aware stop price: entry minus atr_mult * ATR.

        Args:
            entry_price: planned entry price
            atr: Average True Range of the entry timeframe
            atr_mult: ATR multiplier (wider in volatile markets)

        Returns:
            Stop-loss price (fallback: fixed-percentage stop when ATR is unusable)
        """
        if atr is None or atr != atr or atr <= 0 or entry_price <= 0:
            return self.stop_loss_price(entry_price)
        return entry_price - atr_mult * atr

    def volatility_adjusted_size(self, equity: float, entry_price: float,
                                 atr: float,
                                 target_atr_pct: float = 0.01) -> float:
        """
        Volatility-targeted sizing: full cap in calm markets, scaled down
        when ATR exceeds the target volatility.

        ATR as a fraction of entry price is compared against target_atr_pct:
        at or below target -> the full max_position_pct cap; above target ->
        the cap shrinks proportionally (2x target vol -> half size). This
        keeps per-trade risk roughly stable across volatility regimes.

        Args:
            equity: current portfolio equity in quote currency
            entry_price: planned entry price
            atr: Average True Range of the entry timeframe
            target_atr_pct: target ATR as a fraction of price (0.01 = 1%)

        Returns:
            Position size in quote currency (never above the cap)
        """
        cap = self.position_size(equity)
        if (entry_price <= 0 or atr is None or atr != atr or atr <= 0
                or target_atr_pct <= 0):
            return cap
        current_atr_pct = atr / entry_price
        if current_atr_pct <= target_atr_pct:
            return cap
        return cap * target_atr_pct / current_atr_pct

    def stop_loss_price(self, entry_price: float) -> float:
        """Stop-loss price for a long entry (entry * (1 - stop_loss_pct))."""
        return entry_price * (1.0 - self.limits['stop_loss_pct'])

    def take_profit_price(self, entry_price: float) -> float:
        """Take-profit price for a long entry (entry * (1 + take_profit_pct))."""
        return entry_price * (1.0 + self.limits['take_profit_pct'])

    def check_exit(self, entry_price: float, current_price: float,
                   bar_low: Optional[float] = None,
                   bar_high: Optional[float] = None) -> Optional[str]:
        """
        Check whether an open long position should exit.

        Uses the bar's low/high when provided (intrabar stops), else close.

        Args:
            entry_price: position entry price
            current_price: current close price
            bar_low: bar low (intrabar stop check)
            bar_high: bar high (intrabar target check)

        Returns:
            'stop_loss', 'take_profit', or None
        """
        stop = self.stop_loss_price(entry_price)
        target = self.take_profit_price(entry_price)
        low = bar_low if bar_low is not None else current_price
        high = bar_high if bar_high is not None else current_price
        if low <= stop:
            return 'stop_loss'
        if high >= target:
            return 'take_profit'
        return None

    def max_drawdown(self, equity_curve: List[float]) -> float:
        """
        Peak-to-trough drawdown of an equity curve, as a positive fraction.

        Args:
            equity_curve: equity values over time

        Returns:
            Max drawdown fraction (0.05 = 5%); 0.0 for empty/flat curves
        """
        peak = float('-inf')
        max_dd = 0.0
        for value in equity_curve:
            peak = max(peak, value)
            if peak > 0:
                dd = (peak - value) / peak
                max_dd = max(max_dd, dd)
        return max_dd

    def breach_drawdown(self, equity_curve: List[float]) -> bool:
        """True when the curve exceeded the configured max_drawdown_pct."""
        return self.max_drawdown(equity_curve) > self.limits['max_drawdown_pct']


if __name__ == '__main__':
    rm = RiskManager()
    print(f"Limits: {rm.limits}")
    print(f"Position size for 1000 USDT equity: {rm.position_size(1000.0)}")
    print(f"Stop-loss for 100.0 entry: {rm.stop_loss_price(100.0)}")
    print(f"Take-profit for 100.0 entry: {rm.take_profit_price(100.0)}")
    print(f"ATR stop (entry 100, ATR 2, x2): {rm.atr_stop_price(100.0, 2.0)}")
    print(f"Vol-targeted size (entry 100, ATR 0.5): "
          f"{rm.volatility_adjusted_size(1000.0, 100.0, 0.5):.2f}")
    print(f"Vol-targeted size (entry 100, ATR 3.0): "
          f"{rm.volatility_adjusted_size(1000.0, 100.0, 3.0):.2f}")
    curve = [100.0, 110.0, 95.0, 105.0, 90.0]
    print(f"Max drawdown of {curve}: {rm.max_drawdown(curve):.2%}")