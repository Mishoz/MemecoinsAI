"""Tests for the risk module (pure offline logic)."""
import pytest

from risk import RiskManager


@pytest.fixture()
def rm():
    return RiskManager(limits={
        'max_drawdown_pct': 0.05,
        'stop_loss_pct': 0.02,
        'take_profit_pct': 0.10,
        'max_position_pct': 0.01,
    })


def test_position_size_is_one_percent_of_equity(rm):
    assert rm.position_size(1000.0) == pytest.approx(10.0)
    assert rm.position_size(0.0) == 0.0


def test_stop_loss_and_take_profit_prices(rm):
    assert rm.stop_loss_price(100.0) == pytest.approx(98.0)
    assert rm.take_profit_price(100.0) == pytest.approx(110.0)


def test_check_exit_none_in_band(rm):
    assert rm.check_exit(100.0, 105.0) is None


def test_check_exit_stop_loss_on_close(rm):
    assert rm.check_exit(100.0, 97.0) == 'stop_loss'


def test_check_exit_take_profit_on_close(rm):
    assert rm.check_exit(100.0, 111.0) == 'take_profit'


def test_check_exit_intrabar_stop(rm):
    # Close looks fine but the bar wicked down to the stop.
    assert rm.check_exit(100.0, 100.0, bar_low=97.5, bar_high=101.0) == 'stop_loss'


def test_check_exit_intrabar_target(rm):
    assert rm.check_exit(100.0, 100.0, bar_low=99.5, bar_high=110.5) == 'take_profit'


def test_check_exit_stop_wins_when_both_hit(rm):
    # Conservative ordering: stop checked before target on the same bar.
    assert rm.check_exit(100.0, 100.0, bar_low=97.0, bar_high=111.0) == 'stop_loss'


def test_max_drawdown_known_curve(rm):
    # Peak 110 -> trough 95 => 13.636...%
    assert rm.max_drawdown([100.0, 110.0, 95.0]) == pytest.approx(15.0 / 110.0)


def test_max_drawdown_empty_and_flat(rm):
    assert rm.max_drawdown([]) == 0.0
    assert rm.max_drawdown([50.0, 50.0, 50.0]) == 0.0


def test_breach_drawdown(rm):
    assert rm.breach_drawdown([100.0, 110.0, 95.0]) is True   # 13.6% > 5%
    assert rm.breach_drawdown([100.0, 105.0, 103.0]) is False  # ~1.9% < 5%


def test_custom_limits_override(rm):
    tight = RiskManager(limits={'max_drawdown_pct': 0.01, 'stop_loss_pct': 0.005,
                                'take_profit_pct': 0.01, 'max_position_pct': 0.5})
    assert tight.stop_loss_price(100.0) == pytest.approx(99.5)
    assert tight.position_size(1000.0) == pytest.approx(500.0)

def test_atr_stop_price():
    rm = RiskManager()
    assert rm.atr_stop_price(100.0, 2.0) == pytest.approx(96.0)
    assert rm.atr_stop_price(100.0, 2.0, atr_mult=1.5) == pytest.approx(97.0)


def test_atr_stop_price_falls_back_to_fixed_stop():
    rm = RiskManager()
    assert rm.atr_stop_price(100.0, 0.0) == rm.stop_loss_price(100.0)
    assert rm.atr_stop_price(100.0, None) == rm.stop_loss_price(100.0)


def test_volatility_adjusted_size_calm_market_is_full_cap():
    rm = RiskManager()
    cap = rm.position_size(1000.0)
    # ATR 0.5% of price -> below the 1% target -> full cap.
    assert rm.volatility_adjusted_size(1000.0, 100.0, 0.5) == cap


def test_volatility_adjusted_size_scales_down_in_volatile_market():
    rm = RiskManager()
    cap = rm.position_size(1000.0)
    # ATR 3% of price -> 3x target -> a third of the cap.
    assert rm.volatility_adjusted_size(1000.0, 100.0, 3.0) == pytest.approx(cap / 3)


def test_volatility_adjusted_size_degenerate_inputs_return_cap():
    rm = RiskManager()
    cap = rm.position_size(1000.0)
    assert rm.volatility_adjusted_size(1000.0, 0.0, 1.0) == cap
    assert rm.volatility_adjusted_size(1000.0, 100.0, None) == cap
    assert rm.volatility_adjusted_size(1000.0, 100.0, 1.0,
                                       target_atr_pct=0.0) == cap


def test_volatility_adjusted_size_nan_atr_returns_cap():
    rm = RiskManager()
    cap = rm.position_size(1000.0)
    assert rm.volatility_adjusted_size(1000.0, 100.0, float('nan')) == cap
