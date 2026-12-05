"""Unit tests for pattern_watch.py — the live chart-pattern observer.

All tests are pure and offline: they feed synthetic candle lists to ``analyze``
and synthetic snapshots to ``track_patterns``. No network, no exchange, no
files touched beyond tmp_path where noted.
"""
from pattern_watch import PATTERNS, WatchConfig, analyze, track_patterns


def make_candles(closes, vols=None, ts0=0, step=900):
    """Build ccxt-style [ts, o, h, l, c, v] rows (oldest first) from closes."""
    vols = vols if vols is not None else [1000.0] * len(closes)
    rows = []
    for i, c in enumerate(closes):
        o = closes[i - 1] if i > 0 else c
        rows.append([ts0 + i * step, o, max(o, c) * 1.001, min(o, c) * 0.999,
                     c, vols[i]])
    return rows


def analyze_ok(candles, **kw):
    """analyze() with the not-None guarantee narrowed for the type-checker."""
    s = analyze(candles, **kw)
    assert s is not None
    return s


def snap(ts, price, **flags):
    s = {"ts": ts, "price": price}
    for p in PATTERNS:
        s[p] = flags.get(p, False)
    return s


# --- analyze(): basic guards -------------------------------------------------

def test_analyze_too_few_candles_returns_none():
    assert analyze([]) is None
    assert analyze(make_candles([100.0] * 10)) is None  # < min_bars=24


def test_analyze_flat_market_has_no_flags():
    s = analyze_ok(make_candles([100.0] * 40))
    assert s["pump"] is False and s["dump"] is False
    assert s["new_high"] is False and s["new_low"] is False  # strict breakout
    assert s["vol_spike"] is False
    assert s["bars"] == 40


def test_analyze_returns_expected_keys():
    s = analyze_ok(make_candles([100.0] * 30))
    for key in ("ts", "price", "mom_pct", "vol_z", "new_high", "new_low",
                "streak", "range_pos", "pump", "dump", "vol_spike", "bars"):
        assert key in s


# --- analyze(): momentum flags ----------------------------------------------

def test_analyze_pump_forming():
    closes = [100.0] * 32 + [102, 104, 106, 108, 110, 112, 114, 116]
    s = analyze_ok(make_candles(closes))
    assert s["mom_pct"] >= 8.0
    assert s["pump"] is True and s["dump"] is False


def test_analyze_dump_forming():
    closes = [100.0] * 32 + [98, 96, 94, 92, 90, 88, 86, 84]
    s = analyze_ok(make_candles(closes))
    assert s["mom_pct"] <= -8.0
    assert s["dump"] is True and s["pump"] is False


def test_analyze_momentum_respects_custom_threshold():
    closes = [100.0] * 32 + [101, 102, 103, 104, 105, 106, 107, 108]
    # ~8% over the window: passes a 5% pump threshold, fails a 20% one.
    assert analyze_ok(make_candles(closes), pump_pct=5.0)["pump"] is True
    assert analyze_ok(make_candles(closes), pump_pct=20.0)["pump"] is False


# --- analyze(): volume spike -------------------------------------------------

def test_analyze_volume_spike():
    closes = [100.0] * 51
    vols = [1000.0 + (i % 5) * 10.0 for i in range(50)] + [5000.0]
    s = analyze_ok(make_candles(closes, vols=vols))
    assert s["vol_z"] >= 2.0
    assert s["vol_spike"] is True


def test_analyze_no_spike_on_steady_volume():
    closes = [100.0] * 51
    vols = [1000.0 + (i % 5) * 10.0 for i in range(51)]
    s = analyze_ok(make_candles(closes, vols=vols))
    assert s["vol_spike"] is False


# --- analyze(): breakouts and streak ----------------------------------------

def test_analyze_new_high_breakout():
    candles = make_candles([float(x) for x in range(100, 130)])
    s = analyze_ok(candles)
    assert s["new_high"] is True
    assert s["new_low"] is False
    assert s["streak"] > 0  # consecutive up closes


def test_analyze_new_low_breakout():
    candles = make_candles([float(x) for x in range(129, 99, -1)])
    s = analyze_ok(candles)
    assert s["new_low"] is True
    assert s["new_high"] is False
    assert s["streak"] < 0  # consecutive down closes


def test_analyze_range_pos_bounds():
    s = analyze_ok(make_candles([float(x) for x in range(100, 130)]))
    assert 0.0 <= s["range_pos"] <= 1.0


# --- track_patterns(): lifecycle --------------------------------------------

def test_track_opens_on_flag_rise():
    state = {}
    res = track_patterns(state, "PEPE/USDT", snap(1000, 100.0, pump=True), max_age=5)
    assert len(res["opened"]) == 1
    assert res["opened"][0]["pattern"] == "pump"
    assert res["resolved"] == []
    assert "PEPE/USDT|pump" in state
    # opening a second time while still active must not duplicate
    track_patterns(state, "PEPE/USDT", snap(2000, 101.0, pump=True), max_age=5)
    assert len(state) == 1


def test_track_resolves_on_clear():
    state = {}
    track_patterns(state, "PEPE/USDT", snap(1000, 100.0, pump=True), max_age=5)
    res = track_patterns(state, "PEPE/USDT", snap(2000, 105.0, pump=False), max_age=5)
    assert len(res["resolved"]) == 1
    rec = res["resolved"][0]
    assert rec["close_reason"] == "cleared"
    assert rec["realized_pct"] == 5.0  # 100 -> 105
    assert state == {}  # removed once resolved


def test_track_resolves_on_timeout():
    state = {}
    max_age = 3
    # The opening call already bumps bars_open to 1; two more active cycles
    # bring it to max_age, where it must time out (no further cycle re-opens).
    track_patterns(state, "X", snap(1000, 100.0, pump=True), max_age=max_age)
    resolved = []
    for ts in (2000, 3000):
        res = track_patterns(state, "X", snap(ts, 100.0, pump=True), max_age=max_age)
        resolved.extend(res["resolved"])
    assert len(resolved) == 1
    assert resolved[0]["close_reason"] == "timeout"
    assert state == {}


def test_track_records_excursion():
    state = {}
    track_patterns(state, "X", snap(1000, 100.0, pump=True), max_age=10)
    track_patterns(state, "X", snap(2000, 110.0, pump=True), max_age=10)  # runs to 110
    res = track_patterns(state, "X", snap(3000, 105.0, pump=False), max_age=10)
    rec = res["resolved"][0]
    assert rec["realized_pct"] == 5.0   # settled at 105
    assert rec["mfe_pct"] == 10.0       # max favourable excursion to 110
    assert rec["mae_pct"] == 0.0        # never dipped below the open price


def test_track_isolates_symbols():
    state = {}
    track_patterns(state, "A", snap(1000, 100.0, pump=True), max_age=5)
    track_patterns(state, "B", snap(1000, 50.0, dump=True), max_age=5)
    assert len(state) == 2
    # resolving A must not touch B
    res = track_patterns(state, "A", snap(2000, 100.0, pump=False), max_age=5)
    assert [r["symbol"] for r in res["resolved"]] == ["A"]
    assert "B|dump" in state


def test_watchconfig_defaults_sane():
    cfg = WatchConfig()
    assert cfg.timeframe == "15m"
    assert cfg.pump_pct > 0 and cfg.dump_pct > 0
    assert cfg.max_age > 0