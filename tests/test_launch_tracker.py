"""Offline tests for launch_tracker — decoding, metrics, message handlers.

No network: decode_bonding_curve and curve_metrics are pure; handlers are
tested with synthetic PumpPortal messages. Byte layout mirrors a live
mainnet BondingCurve account sampled 2026-12-06.
"""

from __future__ import annotations

import struct
import time
from types import SimpleNamespace

import launch_tracker as lt

DISC = bytes.fromhex("17b7f83760d8ac60")


def make_curve(v_tok, v_sol, r_tok, r_sol, supply, complete=0):
    return (DISC + struct.pack("<5Q", v_tok, v_sol, r_tok, r_sol, supply)
            + bytes([1 if complete else 0]))


# Live KEYHAM sample decoded from mainnet 2026-12-06.
KEYHAM = dict(v_tok=746015293029036, v_sol=43149249579,
              r_tok=466115293029036, r_sol=13149249579,
              supply=1000000000000000)


def _args(max_tracks=800):
    return SimpleNamespace(max_tracks=max_tracks)


# --------------------------------------------------------------------------
# decode_bonding_curve
# --------------------------------------------------------------------------

def test_decode_live_sample():
    bc = lt.decode_bonding_curve(make_curve(**KEYHAM))
    assert bc is not None
    assert bc["virtual_token"] == KEYHAM["v_tok"]
    assert bc["real_sol"] == KEYHAM["r_sol"]
    assert bc["total_supply"] == KEYHAM["supply"]
    assert bc["complete"] is False


def test_decode_complete_flag():
    bc = lt.decode_bonding_curve(make_curve(**KEYHAM, complete=1))
    assert bc is not None
    assert bc["complete"] is True


def test_decode_rejects_short():
    assert lt.decode_bonding_curve(b"\x00" * 20) is None
    assert lt.decode_bonding_curve(None) is None


def test_decode_rejects_wrong_discriminator():
    bad = b"\xff" * 8 + struct.pack("<5Q", *([0] * 5)) + b"\x00"
    assert lt.decode_bonding_curve(bad) is None


# --------------------------------------------------------------------------
# curve_metrics
# --------------------------------------------------------------------------

def test_metrics_sol_raised_and_mcap():
    bc = lt.decode_bonding_curve(make_curve(**KEYHAM))
    assert bc is not None
    m = lt.curve_metrics(bc)
    assert abs(m["sol_raised"] - 13.149) < 0.01
    # mcap proxy calibrated within ~6% of PumpPortal's 29.83 on this sample
    assert 25.0 < m["mcap_sol"] < 32.0
    assert 0.0 < m["progress"] < 1.0


def test_metrics_zero_real_token_is_safe():
    bc = lt.decode_bonding_curve(make_curve(
        v_tok=0, v_sol=0, r_tok=0, r_sol=0, supply=1000000000000000))
    assert bc is not None
    m = lt.curve_metrics(bc)
    assert m["mcap_sol"] == 0.0
    # real_token=0 ⇒ nothing left on the curve ⇒ everything sold
    assert m["progress"] == 1.0


# --------------------------------------------------------------------------
# handle_new_token
# --------------------------------------------------------------------------

def _create_msg(**over):
    msg = {
        "txType": "create",
        "mint": "TestMint1111111111111111111111111111111pump",
        "name": "Test Coin", "symbol": "TEST",
        "traderPublicKey": "Creator111",
        "bondingCurveKey": "BondKey111",
        "marketCapSol": 30.0, "initialBuy": 100.0, "solAmount": 1.0,
    }
    msg.update(over)
    return msg


def test_handle_new_token_tracks_pump_mint():
    tracks = {}
    assert lt.handle_new_token(_create_msg(), tracks, _args()) is True
    assert "TestMint1111111111111111111111111111111pump" in tracks
    t = tracks["TestMint1111111111111111111111111111111pump"]
    assert t.symbol == "TEST"
    assert t.initial_mcap == 30.0
    assert t.bonding_key == "BondKey111"


def test_handle_new_token_rejects_non_pump():
    tracks = {}
    msg = _create_msg(mint="NotPumpMint111111111111111111111111111")
    assert lt.handle_new_token(msg, tracks, _args()) is False
    assert tracks == {}


def test_handle_new_token_rejects_stock():
    tracks = {}
    msg = _create_msg(name="Apple xStock", symbol="AAPLx")
    assert lt.handle_new_token(msg, tracks, _args()) is False
    assert tracks == {}


def test_handle_new_token_requires_bonding_key():
    tracks = {}
    msg = _create_msg(bondingCurveKey=None)
    assert lt.handle_new_token(msg, tracks, _args()) is False
    assert tracks == {}


def test_handle_new_token_rejects_duplicate():
    tracks = {}
    lt.handle_new_token(_create_msg(), tracks, _args())
    assert lt.handle_new_token(_create_msg(), tracks, _args()) is False
    assert len(tracks) == 1


def test_handle_new_token_respects_cap():
    tracks = {}
    lt.handle_new_token(_create_msg(), tracks, _args(max_tracks=1))
    msg2 = _create_msg(mint="OtherMint2222222222222222222222222222222pump")
    assert lt.handle_new_token(msg2, tracks, _args(max_tracks=1)) is False


def test_handle_new_token_ignores_non_create():
    tracks = {}
    msg = _create_msg(txType="buy")
    assert lt.handle_new_token(msg, tracks, _args()) is False


# --------------------------------------------------------------------------
# handle_migration
# --------------------------------------------------------------------------

def test_handle_migration_records_hint_not_graduation():
    """A migration event alone is a HINT — it must NOT set graduated.

    Regression: COMB was falsely 'graduated' by a spurious migration event
    (11.7 SOL raised, ~$1.7k mcap, no graduated pool on DexScreener).
    """
    tracks = {}
    lt.handle_new_token(_create_msg(), tracks, _args())
    mint = "TestMint1111111111111111111111111111111pump"
    assert lt.handle_migration({"mint": mint}, tracks) is True
    assert tracks[mint].graduated is False        # hint only, not proof
    assert tracks[mint].migration_seen is True
    assert "migration_event" in tracks[mint].patterns
    assert "graduated(migration)" not in tracks[mint].patterns


def test_handle_migration_unknown_mint():
    tracks = {}
    assert lt.handle_migration({"mint": "UnknownMint"}, tracks) is False


# --------------------------------------------------------------------------
# resolve_track
# --------------------------------------------------------------------------

def test_resolve_track_shape():
    tracks = {}
    lt.handle_new_token(_create_msg(), tracks, _args())
    t = tracks["TestMint1111111111111111111111111111111pump"]
    t.last_mcap = 40.0
    t.last_sol_raised = 2.0
    t.n_snapshots = 2
    t.peak_mcap = 40.0
    t.max_sol_raised = 2.0
    row = lt.resolve_track(t, _args(), time.time() + 60)
    assert row["symbol"] == "TEST"
    assert row["final_mcap_sol"] == 40.0
    assert row["n_snapshots"] == 2
    assert row["graduated"] is False


# --------------------------------------------------------------------------
# poll_once — graduation inference (regression: RPC-failure vs account-gone)
# --------------------------------------------------------------------------

def test_poll_once_rpc_failure_does_not_mark_graduated(monkeypatch):
    """A failed RPC batch (keys absent) must NOT infer graduation.

    Regression: a single PublicNode 403 once marked every tracked launch
    'graduated' because an absent key was conflated with a closed account.
    """
    tracks = {}
    lt.handle_new_token(_create_msg(), tracks, _args())
    t = tracks["TestMint1111111111111111111111111111111pump"]
    t.had_data = True            # had a successful read before the failure
    t.graduated = False
    monkeypatch.setattr(lt, "read_bonding_curves", lambda url, keys: {})
    monkeypatch.setattr(lt, "_append_jsonl", lambda path, rows: None)
    lt.poll_once("http://rpc", tracks, _args(), time.time())
    assert t.graduated is False
    assert "graduated" not in t.patterns


def test_poll_once_account_absent_marks_graduated(monkeypatch):
    """RPC succeeded but the account is gone (key present, value None) after a
    real raise ⇒ curve closed ⇒ graduated.

    The sanity floor (MIN_GRADUATION_SOL) requires substantial SOL raised; a
    genuine graduation/migration buys out the curve (~85 SOL on pump.fun), so we
    set max_sol_raised accordingly. The low-SOL anomaly case is covered by
    test_poll_once_account_absent_low_sol_not_graduated.
    """
    tracks = {}
    lt.handle_new_token(_create_msg(), tracks, _args())
    t = tracks["TestMint1111111111111111111111111111111pump"]
    t.had_data = True
    t.graduated = False
    t.max_sol_raised = 50.0      # real graduation raised tens of SOL
    monkeypatch.setattr(lt, "read_bonding_curves",
                        lambda url, keys: {k: None for k in keys})
    monkeypatch.setattr(lt, "_append_jsonl", lambda path, rows: None)
    lt.poll_once("http://rpc", tracks, _args(), time.time())
    assert t.graduated is True
    assert "graduated" in t.patterns


def test_poll_once_account_absent_low_sol_not_graduated(monkeypatch):
    """Account gone but negligible SOL raised ⇒ anomalous, NOT graduated.

    Regression: an anomalous/closed account (zero reserves) that later read as
    absent must not be counted as a graduation.
    """
    tracks = {}
    lt.handle_new_token(_create_msg(), tracks, _args())
    t = tracks["TestMint1111111111111111111111111111111pump"]
    t.had_data = True
    t.graduated = False
    t.max_sol_raised = 0.03      # negligible — cannot be a real graduation
    monkeypatch.setattr(lt, "read_bonding_curves",
                        lambda url, keys: {k: None for k in keys})
    monkeypatch.setattr(lt, "_append_jsonl", lambda path, rows: None)
    lt.poll_once("http://rpc", tracks, _args(), time.time())
    assert t.graduated is False
    assert "graduated" not in t.patterns
    assert "anomalous_account_gone" in t.patterns


def test_poll_once_complete_flag_marks_graduated(monkeypatch):
    """A successful read with complete=True AND a real raise marks it graduated.

    KEYHAM carries 13.15 SOL raised (>= MIN_GRADUATION_SOL), so a genuine
    buy-out is accepted. The low-SOL anomaly is the next test.
    """
    tracks = {}
    lt.handle_new_token(_create_msg(), tracks, _args())
    t = tracks["TestMint1111111111111111111111111111111pump"]
    key = t.bonding_key
    bc = lt.decode_bonding_curve(make_curve(**KEYHAM, complete=1))
    monkeypatch.setattr(lt, "read_bonding_curves",
                        lambda url, keys: {key: bc})
    monkeypatch.setattr(lt, "_append_jsonl", lambda path, rows: None)
    lt.poll_once("http://rpc", tracks, _args(), time.time())
    assert t.graduated is True
    assert "graduated" in t.patterns


def test_poll_once_complete_low_sol_not_graduated(monkeypatch):
    """complete=True but negligible SOL raised ⇒ anomalous, NOT graduated.

    Regression (2026-12-06): four mints decoded complete=true at 0.00-0.03 SOL
    raised — physically impossible (buying out the curve needs ~85 SOL), so the
    bondingCurveKey pointed at an anomalous/closed account. Must not count as a
    graduation; flag anomalous_complete for review instead.
    """
    tracks = {}
    lt.handle_new_token(_create_msg(), tracks, _args())
    t = tracks["TestMint1111111111111111111111111111111pump"]
    key = t.bonding_key
    # complete=1 but only 0.03 SOL raised (30_000_000 lamports) — the anomaly.
    bc = lt.decode_bonding_curve(
        make_curve(v_tok=0, v_sol=0, r_tok=0, r_sol=30_000_000,
                   supply=1_000_000_000_000_000, complete=1))
    monkeypatch.setattr(lt, "read_bonding_curves",
                        lambda url, keys: {key: bc})
    monkeypatch.setattr(lt, "_append_jsonl", lambda path, rows: None)
    lt.poll_once("http://rpc", tracks, _args(), time.time())
    assert t.graduated is False
    assert "graduated" not in t.patterns
    assert "anomalous_complete" in t.patterns