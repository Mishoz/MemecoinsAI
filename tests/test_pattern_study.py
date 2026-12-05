"""Offline tests for pattern_study.py — pure computation on synthetic data.

No network. Event detectors (market_study.detect_moves) are already covered in
test_market_study.py; here we feed synthetic event dicts directly so each
pattern function is tested in isolation and deterministically.
"""
from __future__ import annotations

import pytest

from pattern_study import (
    dump_rebound_by_depth,
    event_peak_hours,
    new_high_study,
    pre_pump_volume_z,
    pump_anatomy,
    streak_study,
)


# ---------------------------------------------------------------------------
# pump_anatomy
# ---------------------------------------------------------------------------

def test_pump_anatomy_shape_and_peak():
    # Reference bar at 38 (flat 100), ramp to a peak of 120 at 50, decay to 105 by 74.
    closes = [100.0] * 100
    for i in range(38, 50):
        closes[i] = 100.0 + (118.0 - 100.0) * (i - 38) / 12.0
    closes[50] = 120.0
    for i in range(51, 75):
        closes[i] = 120.0 - (120.0 - 105.0) * (i - 50) / 24.0
    events = [{"start": 38, "peak_offset": 12}]  # peak j = 50
    res = pump_anatomy(closes, events, pre=12, post=24)
    assert res["n"] == 1
    assert len(res["avg_path"]) == 12 + 24 + 1
    path = res["avg_path"]
    peak_idx = 12
    assert path[peak_idx] == max(path)              # peak is the highest point
    assert path[0] < path[peak_idx]                 # runs up into the peak
    assert path[-1] < path[peak_idx]                # gives some back after
    assert res["run_up_pct"] == pytest.approx(20.0, abs=0.5)
    assert res["max_drawdown_after_pct"] < 0


def test_pump_anatomy_empty_events():
    assert pump_anatomy([100.0] * 50, [], pre=12, post=24) == {"n": 0}


def test_pump_anatomy_skips_events_without_full_window():
    # peak too close to the start -> no full pre-window -> skipped
    closes = [100.0] * 50
    assert pump_anatomy(closes, [{"start": 2, "peak_offset": 3}], pre=12, post=24) == {"n": 0}


# ---------------------------------------------------------------------------
# streak_study
# ---------------------------------------------------------------------------

def test_streak_hand_computed():
    # dirs: +1,+1,-1,+1,+1  (bar i vs i-1 for i=1..5)
    closes = [100.0, 101.0, 102.0, 101.0, 102.0, 103.0]
    res = streak_study(closes)
    assert res["baseline_p_up"] == pytest.approx(0.8, abs=1e-6)
    # up-run length 1 ends at bar1 (next bar2 up) and bar4 (next bar5 up) -> 2/2 up
    assert res["up_streaks"][1] == {"p_up_next": 1.0, "n": 2}
    # up-run length 2 ends at bar2 (next bar3 down) -> 0/1 up
    assert res["up_streaks"][2] == {"p_up_next": 0.0, "n": 1}
    # down-run length 1 ends at bar3 (next bar4 up) -> 1/1 up
    assert res["down_streaks"][1] == {"p_up_next": 1.0, "n": 1}


def test_streak_short_series():
    assert streak_study([100.0, 101.0])["n_bars"] == 0


def test_streak_constant_series_no_direction():
    # all flat -> no up/down bars -> baseline None
    res = streak_study([100.0] * 10)
    assert res["baseline_p_up"] is None


# ---------------------------------------------------------------------------
# dump_rebound_by_depth
# ---------------------------------------------------------------------------

def test_dump_rebound_mid_bucket():
    closes = [100.0] * 100
    closes[50] = 80.0    # trough
    closes[74] = 88.0    # +24h -> +10% off trough
    closes[98] = 84.0    # +48h -> +5% off trough
    events = [{"start": 45, "peak_offset": 5, "magnitude_pct": -25.0}]
    res = dump_rebound_by_depth(closes, events, buckets=(-20.0, -35.0),
                                rebound_bars=(24, 48))
    assert "mid" in res            # -25% is between -20 and -35
    assert res["mid"]["rebound_24h"]["mean_pct"] == pytest.approx(10.0, abs=0.1)
    assert res["mid"]["rebound_24h"]["share_rebounded"] == 1.0
    assert res["mid"]["rebound_48h"]["mean_pct"] == pytest.approx(5.0, abs=0.1)


def test_dump_rebound_no_events():
    assert dump_rebound_by_depth([100.0] * 100, []) == {}


# ---------------------------------------------------------------------------
# new_high_study
# ---------------------------------------------------------------------------

def test_new_high_detects_and_returns_fields():
    # sawtooth: rises 20 bars then resets — local tops are fresh lookback-highs
    closes = [100.0 + (i % 20) * 0.5 for i in range(120)]
    res = new_high_study(closes, lookback=20, fwd_bars=10)
    assert res["n_high"] > 0
    assert res["n_baseline"] > 0
    for key in ("mean_fwd_high_pct", "mean_fwd_baseline_pct", "edge_pct"):
        assert key in res
        assert isinstance(res[key], float)


def test_new_high_too_short():
    assert new_high_study([100.0] * 10, lookback=72, fwd_bars=24)["n_high"] == 0


# ---------------------------------------------------------------------------
# event_peak_hours
# ---------------------------------------------------------------------------

def test_event_peak_hours():
    base_ms = 1_700_000_000_000  # arbitrary; align to a known hour boundary
    # build timestamps so index 15 lands on a known UTC hour
    day_start = (base_ms // 86_400_000) * 86_400_000
    ts = [day_start + i * 3_600_000 for i in range(40)]
    events = [{"start": 10, "peak_offset": 5}]  # peak at index 15 -> hour 15
    res = event_peak_hours(events, ts)
    assert res == {15: 1}


# ---------------------------------------------------------------------------
# pre_pump_volume_z
# ---------------------------------------------------------------------------

def test_pre_pump_volume_elevated_before_spike():
    n = 200
    volumes = [1000.0] * n
    # spike in the 6 bars before a synthetic event anchor at index 100
    for i in range(94, 100):
        volumes[i] = 6000.0
    events = [{"start": 100, "peak_offset": 5}]
    res = pre_pump_volume_z(volumes, events, z_window=48, pre_bars=6)
    assert res["n_events"] == 1
    assert res["mean_z_pre"] is not None
    assert res["mean_z_pre"] > 0  # the spike lifts the pre-anchor z above baseline


def test_pre_pump_volume_no_events():
    assert pre_pump_volume_z([1000.0] * 100, [])["n_events"] == 0