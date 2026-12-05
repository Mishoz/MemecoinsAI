"""Offline tests for market_study.py — pure computation on synthetic data.

No network: every function under test is chart-math only. The network layer
(fetch_ohlcv/run_study) is exercised by live runs, not CI.
"""
from __future__ import annotations

import math

import pandas as pd
import pytest

from market_study import (
    daily_corr,
    detect_moves,
    hour_of_day_returns,
    move_stats,
    vol_profile,
    volume_lead_study,
)


# ---------------------------------------------------------------------------
# detect_moves
# ---------------------------------------------------------------------------

def _flat(n=200, base=100.0):
    return [base] * n


def test_detect_moves_finds_clean_pump():
    # flat, then +15% jump at bar 50. The event anchors at the FIRST bar whose
    # forward window contains the move: bar 50-24 = 26 (window reaches the peak).
    closes = [100.0] * 50 + [115.0] * 50
    evs = detect_moves(closes, threshold_pct=10.0, window=24, direction="up")
    assert len(evs) == 1
    e = evs[0]
    assert e["start"] == 26          # first bar whose 24-bar window sees the jump
    assert e["peak_offset"] == 24    # peak bar 50 = start + 24 (window edge)
    assert e["magnitude_pct"] == pytest.approx(15.0, abs=0.01)
    assert e["start_price"] == 100.0
    assert e["peak_price"] == 115.0


def test_detect_moves_single_run_counts_once():
    # one pump ramp — must not be counted 24 times (run dedupe)
    closes = [100.0] * 160
    for k in range(1, 11):
        closes[100 + k] = 100.0 * (1 + 0.02 * k)   # +20% ramp over 10 bars
    evs = detect_moves(closes, threshold_pct=10.0, window=24, direction="up")
    assert len(evs) == 1


def test_detect_moves_below_threshold_none():
    evs = detect_moves(_flat(), threshold_pct=10.0, window=24, direction="up")
    assert evs == []


def test_detect_moves_dump_direction():
    closes = [100.0] * 50 + [82.0] * 60
    evs = detect_moves(closes, threshold_pct=10.0, window=24, direction="down")
    assert len(evs) == 1
    assert evs[0]["magnitude_pct"] <= -17.9
    assert evs[0]["peak_offset"] == 24   # anchored window-bars before the bottom


def test_detect_moves_post_peak_retrace():
    # pump to 130 at bar 60, then fall back to 104 by bar 84 (24 bars later)
    closes = [100.0] * 50 + [130.0] + [100.0] * 9
    closes = [100.0] * 50
    closes.append(130.0)                 # bar 50: peak
    closes += [120.0, 110.0]             # bars 51-52
    closes += [104.0] * 60               # bar 53+ : settle at 104
    # event anchored at bar 49 (start), peak at 50; post-peak window = 24 bars
    # after peak -> bar 74 -> 104 => (104/130-1)*100 = -20.0
    evs = detect_moves(closes, threshold_pct=10.0, window=24, direction="up")
    assert len(evs) == 1
    assert evs[0]["post_peak_pct"] == pytest.approx(-20.0, abs=0.01)


def test_detect_moves_post_peak_none_near_end():
    closes = [100.0] * 10 + [120.0] * 5   # peak at 10, only 5 bars left
    evs = detect_moves(closes, threshold_pct=10.0, window=24, direction="up")
    assert len(evs) == 1
    assert evs[0]["post_peak_pct"] is None


def test_detect_moves_guards():
    assert detect_moves([], 10.0) == []
    assert detect_moves([100.0] * 50, 0.0) == []
    assert detect_moves([100.0] * 50, 10.0, window=0) == []


# ---------------------------------------------------------------------------
# move_stats
# ---------------------------------------------------------------------------

def test_move_stats_empty():
    assert move_stats([]) == {"count": 0}


def test_move_stats_aggregates():
    evs = [
        {"magnitude_pct": 20.0, "peak_offset": 2, "post_peak_pct": -5.0},
        {"magnitude_pct": 10.0, "peak_offset": 4, "post_peak_pct": 3.0},
        {"magnitude_pct": 30.0, "peak_offset": 6, "post_peak_pct": -9.0},
    ]
    s = move_stats(evs)
    assert s["count"] == 3
    assert s["mean_magnitude_pct"] == 20.0
    assert s["max_magnitude_pct"] == 30.0
    assert s["mean_bars_to_peak"] == 4.0
    assert s["mean_post_peak_pct"] == pytest.approx(-3.67, abs=0.01)
    assert s["post_peak_negative_share"] == pytest.approx(0.67, abs=0.01)


# ---------------------------------------------------------------------------
# volume_lead_study
# ---------------------------------------------------------------------------

def test_volume_lead_study_too_short():
    assert volume_lead_study([1.0] * 10, [100.0] * 10) == {"count": 0}


def test_volume_lead_study_spike_before_rise():
    n = 200
    closes = [100.0] * n
    volumes = [10.0] * n
    # spike at bar 100 followed by a rise
    volumes[100] = 1000.0
    for k in range(101, 115):
        closes[k] = 100.0 + (k - 100)
    out = volume_lead_study(volumes, closes, z_window=48, fwd_bars=6)
    assert out["count"] > 0
    assert out["spike_bars"] >= 1
    # the spike bar's forward return is positive
    assert out["spike_mean_fwd_pct"] > 0


def test_volume_lead_study_flat_zero():
    # constant volume -> zero rolling variance -> no z-scores -> no study rows
    out = volume_lead_study([10.0] * 200, [100.0] * 200, z_window=48, fwd_bars=6)
    assert out == {"count": 0}


# ---------------------------------------------------------------------------
# hour_of_day_returns
# ---------------------------------------------------------------------------

def test_hour_of_day_groups():
    base = 1_700_000_000_000  # arbitrary ms epoch
    hour_ms = 3_600_000
    closes = []
    timestamps = []
    for i in range(48):
        closes.append(100.0 + i)
        timestamps.append(base + i * hour_ms)
    out = hour_of_day_returns(closes, timestamps, fwd_bars=6)
    assert out  # non-empty
    total_n = sum(v["n"] for v in out.values())
    assert total_n == len(closes) - 6


# ---------------------------------------------------------------------------
# daily_corr
# ---------------------------------------------------------------------------

def test_daily_corr_identical_is_one():
    series = [100.0 + (i % 24) * 0.5 + i * 0.01 for i in range(200)]
    assert daily_corr(series, series) == 1.0


def test_daily_corr_short_none():
    assert daily_corr([1.0] * 10, [1.0] * 10) is None


def test_daily_corr_opposite_negative():
    # mirrored daily returns with varying magnitudes -> corr exactly -1.
    # (constant-magnitude series have zero variance; corr would be undefined)
    rets = [0.02, -0.01, 0.03, -0.02, 0.015, -0.025, 0.01, -0.03, 0.02, -0.015]
    la = [100.0]
    lb = [100.0]
    for r in rets:
        la.append(la[-1] * (1 + r))
        lb.append(lb[-1] * (1 - r))
    a = [lv for lv in la for _ in range(24)]   # flat within each "day"
    b = [lv for lv in lb for _ in range(24)]
    c = daily_corr(a, b)
    assert c == pytest.approx(-1.0, abs=1e-6)


# ---------------------------------------------------------------------------
# vol_profile
# ---------------------------------------------------------------------------

def test_vol_profile_synthetic():
    idx = pd.date_range("2026-01-01", periods=200, freq="h", tz="UTC")
    closes = [100.0 + (i % 10) for i in range(200)]
    df = pd.DataFrame({"close": closes, "dt": idx})
    p = vol_profile(df)
    assert p["bars"] == 200
    assert p["daily_vol_pct"] > 0
    assert p["max_drawdown_pct"] <= 0
    assert p["range_pct"] == pytest.approx(9.0, abs=0.1)