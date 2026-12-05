"""Tests for the sniper watcher (offline, synthetic price feeds)."""
import pytest

from watcher import DropWatcher, format_event


def _feed(w, symbol, prices, start_ts=1000.0, step=1.0):
    events = []
    for i, p in enumerate(prices):
        ev = w.feed(symbol, p, ts=start_ts + i * step)
        if ev:
            events.append(ev)
    return events


def test_drop_event_fires_when_threshold_crossed():
    w = DropWatcher(drop_pct=0.03, window_sec=300, cooldown_sec=60)
    events = _feed(w, 'PEPE/USDT', [100.0, 100.0, 96.0])  # 4% below window high
    assert len(events) == 1
    assert events[0]['kind'] == 'drop'
    assert events[0]['change_pct'] == pytest.approx(-4.0)
    assert events[0]['ref'] == 100.0


def test_no_event_below_threshold():
    w = DropWatcher(drop_pct=0.03, window_sec=300, cooldown_sec=60)
    assert _feed(w, 'X/USDT', [100.0, 99.0, 98.5]) == []


def test_cooldown_suppresses_repeat_events():
    w = DropWatcher(drop_pct=0.03, window_sec=300, cooldown_sec=60)
    # One drop at t=1002; later dips within the cooldown must not re-alert.
    events = _feed(w, 'X/USDT', [100.0, 100.0, 96.0, 95.0, 94.0])
    assert len(events) == 1


def test_event_fires_again_after_cooldown():
    w = DropWatcher(drop_pct=0.03, window_sec=300, cooldown_sec=10)
    assert len(_feed(w, 'X/USDT', [100.0, 100.0, 96.0])) == 1
    # t=1030 is past the 10s cooldown; still 5% below the window high.
    events = _feed(w, 'X/USDT', [95.0], start_ts=1030.0)
    assert len(events) == 1


def test_window_expiry_ignores_old_high():
    w = DropWatcher(drop_pct=0.03, window_sec=10, cooldown_sec=0)
    w.feed('X/USDT', 100.0, ts=1000.0)
    # By t=1020 the 100.0 sample is outside the 10s window -> no drop event.
    assert w.feed('X/USDT', 96.0, ts=1020.0) is None


def test_spike_detection_optional():
    w = DropWatcher(drop_pct=0.03, window_sec=300, cooldown_sec=60,
                    spike_pct=0.05)
    events = _feed(w, 'X/USDT', [100.0, 106.0])
    assert len(events) == 1
    assert events[0]['kind'] == 'spike'
    assert events[0]['change_pct'] == pytest.approx(6.0)


def test_invalid_params_rejected():
    with pytest.raises(ValueError):
        DropWatcher(drop_pct=0.0)
    with pytest.raises(ValueError):
        DropWatcher(window_sec=0.0)


def test_format_event_readable():
    ev = {'symbol': 'PEPE/USDT', 'kind': 'drop', 'price': 96.0, 'ref': 100.0,
          'change_pct': -4.0, 'ts': 0.0}
    line = format_event(ev)
    assert 'DROP PEPE/USDT' in line
    assert '-4.00%' in line


def test_zero_or_negative_price_ignored():
    w = DropWatcher(drop_pct=0.03, window_sec=300, cooldown_sec=0)
    assert w.feed('X/USDT', 0.0, ts=1.0) is None
    assert w.feed('X/USDT', -5.0, ts=2.0) is None