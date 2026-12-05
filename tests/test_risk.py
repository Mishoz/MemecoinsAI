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