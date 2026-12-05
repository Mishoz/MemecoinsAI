"""Offline tests for kol_monitor.py — pure functions only, no network."""
from pathlib import Path

import kol_monitor as km


def test_load_watchlist(tmp_path: Path):
    f = tmp_path / "wl.json"
    f.write_text('{"coins": [{"symbol": "X", "mint": "abc"}, {"symbol": "bad"}]}')
    coins = km.load_watchlist(f)
    assert len(coins) == 1 and coins[0]["mint"] == "abc"
    assert km.load_watchlist(tmp_path / "missing.json") == []
    bad = tmp_path / "bad.json"
    bad.write_text("not json")
    assert km.load_watchlist(bad) == []


def test_best_solana_pair():
    payload = {"pairs": [
        {"chainId": "ethereum", "liquidity": {"usd": 999}},
        {"chainId": "solana", "liquidity": {"usd": 10}},
        {"chainId": "solana", "liquidity": {"usd": 500}},
        {"chainId": "solana"},
    ]}
    p = km.best_solana_pair(payload)
    assert p is not None and p["liquidity"]["usd"] == 500
    assert km.best_solana_pair({"pairs": []}) is None
    assert km.best_solana_pair(None) is None
    assert km.best_solana_pair({"pairs": [{"chainId": "base"}]}) is None


def test_pair_price():
    assert km.pair_price({"priceUsd": "0.0734"}) == 0.0734
    assert km.pair_price({"priceUsd": 1.5}) == 1.5
    assert km.pair_price({"priceUsd": "0"}) is None
    assert km.pair_price({"priceUsd": None}) is None
    assert km.pair_price({}) is None
    assert km.pair_price(None) is None


def test_decide_alert_tracked_move():
    msg = km.decide_alert("ANSEM", 0.07, 0.08, None, 10.0)  # +14.29%
    assert msg is not None and "+14.29%" in msg
    assert km.decide_alert("ANSEM", 0.07, 0.075, None, 10.0) is None  # +7.14%
    msg = km.decide_alert("SPX", 1.0, 0.85, None, 10.0)
    assert msg and "-15.00%" in msg


def test_decide_alert_api_1h():
    msg = km.decide_alert("PUMP", None, 0.002, "12.5", 10.0)
    assert msg is not None and "1h change" in msg
    msg = km.decide_alert("PUMP", None, 0.002, "-11.0", 10.0)
    assert msg is not None and "1h change" in msg
    assert km.decide_alert("PUMP", None, 0.002, 5.0, 10.0) is None
    assert km.decide_alert("PUMP", None, 0.002, None, 10.0) is None
    # no price -> no alert regardless
    assert km.decide_alert("PUMP", 1.0, None, 50.0, 10.0) is None


def test_state_roundtrip(tmp_path: Path):
    p = tmp_path / "state.json"
    km.save_state({"ANSEM": 0.07}, p)
    assert km.load_state(p) == {"ANSEM": 0.07}
    assert km.load_state(tmp_path / "missing.json") == {}
    bad = tmp_path / "bad.json"
    bad.write_text("x")
    assert km.load_state(bad) == {}


def test_watchlist_file_is_valid():
    """The committed watchlist must parse and carry verified mints."""
    coins = km.load_watchlist()
    symbols = {c["symbol"] for c in coins}
    assert {"ANSEM", "SPX6900", "PUMP"} <= symbols
    for c in coins:
        assert len(str(c["mint"])) >= 32