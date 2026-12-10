"""Tests for pump_sniffer.py — creator-reputation tagging + core detection.

The sniffer is a live read-only daemon; these tests exercise its pure logic
offline (no network): bonding-curve decoding, pump/graduation detection, and
the F18-F20 serial-rug-creator tagging. The tagging tests also assert that a
tagged alert line still matches the dashboard's start-anchored/search parsers,
so the enrichment can never break the /proxy/_memes endpoint.
"""
from __future__ import annotations

import base64
import json
import re
import struct
import time

import pytest

import pump_sniffer
from pump_sniffer import (
    PumpWatcher,
    creator_tag,
    format_event,
    parse_bonding_account,
)
from creator_history import CreatorHistory

LAMPORT = 10 ** 9

# Mirrors the dashboard (server.py) parsers — tagged lines must keep matching.
_HEAD_RE = re.compile(r"^(?P<ts>[\d-]+ [\d:]+) \[(?P<kind>PUMP-WATCH|GRADUATION|GRAD-ANOMALY)\]\s+(?P<symbol>\S+)")
_MINT_RE = re.compile(r"mint=([1-9A-HJ-NP-Za-km-z]{32,44})")
_PUMP_RE = re.compile(r"real-SOL \+(?P<delta>[\d.]+) in (?P<win>\d+)s -> (?P<total>[\d.]+) SOL")

MINT_A = "A" * 32 + "pump"
MINT_B = "B" * 32 + "pump"


def _hist() -> CreatorHistory:
    return CreatorHistory(records={
        "RUGGUY": {"launches": 89, "graduates": 0},     # known serial rug
        "GOODGUY": {"launches": 5, "graduates": 2},     # serial winner, not a rug
        "SMALL": {"launches": 3, "graduates": 0},       # below threshold
    })


class _BrokenHist:
    """History whose lookups explode — tagging must fail open."""

    def is_serial_rug(self, creator, min_launches=10):  # noqa: ARG002
        raise RuntimeError("boom")


# ---- parse_bonding_account -------------------------------------------------

def test_parse_bonding_account_roundtrip():
    payload = (b"\x00" * 8
               + struct.pack("<QQQQQ", 1000, 2000, 3000, 4000, 5000)
               + b"\x01")
    parsed = parse_bonding_account(base64.b64encode(payload).decode())
    assert parsed == {"v_token": 1000, "v_sol": 2000, "real_token": 3000,
                      "real_sol": 4000, "supply": 5000, "complete": True}


def test_parse_bonding_account_too_short():
    assert parse_bonding_account(base64.b64encode(b"\x00" * 48).decode()) is None


def test_parse_bonding_account_bad_b64():
    assert parse_bonding_account("!!!not-base64!!!") is None


# ---- creator_tag (F18-F20) -------------------------------------------------

def test_creator_tag_serial_rug():
    assert creator_tag({"creator": "RUGGUY"}, _hist()) == " [serial-rug-creator]"


def test_creator_tag_non_rug_creators_untagged():
    assert creator_tag({"creator": "GOODGUY"}, _hist()) == ""
    assert creator_tag({"creator": "SMALL"}, _hist()) == ""


def test_creator_tag_missing_creator_or_hist_fails_open():
    assert creator_tag({"creator": ""}, _hist()) == ""
    assert creator_tag({}, _hist()) == ""
    assert creator_tag({"creator": "RUGGUY"}, None) == ""


def test_creator_tag_broken_hist_fails_open():
    # _BrokenHist violates the type hint on purpose: tagging must survive it.
    assert creator_tag({"creator": "RUGGUY"}, _BrokenHist()) == ""  # type: ignore[arg-type]


# ---- watcher: creator threaded through events ------------------------------

def _watcher_with(mint: str, symbol: str, creator: str) -> tuple[PumpWatcher, str]:
    w = PumpWatcher(pump_sol=2.0, window_sec=20.0, cooldown_sec=60.0,
                    max_subs=10, min_grad_sol=10.0)
    bc = "BC-" + mint
    w.add(bc, mint, symbol, creator)
    # mirror subscriber_task: register the request -> curve map, then note the
    # subscription id so on_update can resolve sub_id -> bonding curve.
    w.req_to_bc[1] = bc
    w.note_sub(1, 100)
    return w, bc


def test_add_stores_creator_and_evicts():
    w = PumpWatcher(2.0, 20.0, 60.0, max_subs=2)
    w.add("BC1", MINT_A, "AAA", "CREATOR1")
    w.add("BC2", MINT_B, "BBB", "CREATOR2")
    evicted = w.add("BC3", "C" * 32 + "pump", "CCC", "CREATOR3")
    assert evicted == "BC1"  # LRU: least-recently-added evicted
    assert w.subs["BC3"]["creator"] == "CREATOR3"
    assert "BC1" not in w.subs


def test_graduation_event_carries_creator():
    w, _ = _watcher_with(MINT_A, "TOKA", "RUGGUY")
    ev = w.on_update(100, 85 * LAMPORT, 90 * LAMPORT, True, time.time())
    assert ev is not None
    assert ev["kind"] == "graduation"
    assert ev["creator"] == "RUGGUY"


def test_grad_anomaly_event_carries_creator():
    w, _ = _watcher_with(MINT_A, "TOKA", "RUGGUY")
    ev = w.on_update(100, 3 * LAMPORT, 5 * LAMPORT, True, time.time())
    assert ev is not None
    assert ev["kind"] == "grad_anomaly"
    assert ev["creator"] == "RUGGUY"


def test_pump_event_carries_creator():
    w, _ = _watcher_with(MINT_A, "TOKA", "RUGGUY")
    now = time.time()
    assert w.on_update(100, 1 * LAMPORT, 30 * LAMPORT, False, now - 10) is None
    ev = w.on_update(100, 4 * LAMPORT, 33 * LAMPORT, False, now)
    assert ev is not None
    assert ev["kind"] == "pump"
    assert ev["creator"] == "RUGGUY"
    assert ev["rise_sol"] == pytest.approx(3.0)


def test_on_update_unknown_sub_returns_none():
    w, _ = _watcher_with(MINT_A, "TOKA", "X")
    assert w.on_update(999, 1 * LAMPORT, 1 * LAMPORT, False, time.time()) is None


# ---- format_event + parser safety with tags --------------------------------

def test_format_event_shapes_and_tagged_line_still_parses():
    hist = _hist()
    ev_pump = {"kind": "pump", "symbol": "TOKA", "mint": MINT_A,
               "creator": "RUGGUY", "rise_sol": 2.5, "window_sec": 15.0,
               "real_sol": 12.0, "v_sol": 40.0, "ts": time.time()}
    ev_grad = {"kind": "graduation", "symbol": "TOGB", "mint": MINT_B,
               "creator": "GOODGUY", "real_sol": 85.0, "ts": time.time()}
    for ev in (ev_pump, ev_grad):
        line = format_event(ev, creator_tag(ev, hist))
        # format_event output starts with "[KIND] SYMBOL"; the dashboard head
        # regex matches the same shape once the logger prefixes the timestamp.
        assert re.match(r"^\[(PUMP-WATCH|GRADUATION|GRAD-ANOMALY)\] \S+", line), line
        assert _MINT_RE.search(line), f"mint lost in: {line}"
        # [research/dry-run] remains the final framing token on every line.
        assert line.endswith("[research/dry-run]"), line
    # pump-specific fields survive tagging; tag sits before the dry-run marker
    tagged = format_event(ev_pump, creator_tag(ev_pump, hist))
    assert _PUMP_RE.search(tagged)
    assert tagged.endswith(" [serial-rug-creator] [research/dry-run]"), tagged
    # graduation from a non-rug creator gets no tag; line is unchanged
    assert creator_tag(ev_grad, hist) == ""
    plain = format_event(ev_grad)
    assert plain.endswith("mint=" + MINT_B + " [research/dry-run]"), plain


def test_module_exposes_creator_wiring():
    # the sniffer must consult a CreatorHistory built from the outcomes file
    assert hasattr(pump_sniffer, "OUTCOMES")
    assert hasattr(pump_sniffer, "creator_tag")
    import inspect
    sig = inspect.signature(pump_sniffer.emit_alert)
    assert "creator_hist" in sig.parameters
    sig2 = inspect.signature(pump_sniffer.subscriber_task)
    assert "creator_hist" in sig2.parameters


# ---- T40 trajectory persistence ---------------------------------------------

def test_traj_logger_writes_row_per_push(tmp_path):
    log_path = tmp_path / "pump_trajectories.jsonl"
    tl = pump_sniffer.TrajLogger(path=log_path, flush_rows=1000)
    w = PumpWatcher(2.0, 20.0, 60.0, max_subs=10)
    w.on_traj = tl.log
    bc = "BC-" + MINT_A
    w.add(bc, MINT_A, "TOKA", "CREATOR1")
    w.req_to_bc[1] = bc
    w.note_sub(1, 100)
    now = time.time()
    w.on_update(100, 1 * LAMPORT, 30 * LAMPORT, False, now)
    w.on_update(100, 2 * LAMPORT, 31 * LAMPORT, False, now + 1)
    tl.flush()
    rows = [json.loads(x) for x in log_path.read_text().splitlines()]
    assert len(rows) == 2
    assert rows[0]["mint"] == MINT_A
    assert rows[0]["real_sol"] == pytest.approx(1.0)
    assert rows[1]["real_sol"] == pytest.approx(2.0)
    assert rows[1]["n_samples"] == 2
    assert rows[0]["complete"] is False
    assert "ev" not in rows[0]


def test_traj_eviction_row_marked(tmp_path):
    log_path = tmp_path / "pump_trajectories.jsonl"
    tl = pump_sniffer.TrajLogger(path=log_path, flush_rows=1000)
    w = PumpWatcher(2.0, 20.0, 60.0, max_subs=1)
    w.on_traj = tl.log
    w.add("BC1", MINT_A, "AAA", "C1")
    w.req_to_bc[1] = "BC1"
    w.note_sub(1, 100)
    w.on_update(100, 1 * LAMPORT, 30 * LAMPORT, False, time.time())
    w.add("BC2", MINT_B, "BBB", "C2")  # evicts BC1
    tl.flush()
    rows = [json.loads(x) for x in log_path.read_text().splitlines()]
    assert len(rows) == 2
    push_row, evict_row = rows
    assert evict_row["ev"] == "evict"
    assert evict_row["mint"] == MINT_A
    assert evict_row["n_samples"] == 1


def test_traj_logger_empty_hist_evict_skipped(tmp_path):
    # Live 2026-12-10: evicting a curve that was subscribed but never sampled
    # raised "deque index out of range" inside TrajLogger.log (empty hist,
    # st["hist"][-1]). The guard must skip the row and count it, never raise.
    log_path = tmp_path / "pump_trajectories.jsonl"
    tl = pump_sniffer.TrajLogger(path=log_path, flush_rows=1000)
    w = PumpWatcher(2.0, 20.0, 60.0, max_subs=1)
    w.on_traj = tl.log
    w.add("BC1", MINT_A, "AAA", "C1")  # never sampled -> empty hist
    w.add("BC2", MINT_A + "2", "BBB", "C2")  # evicts BC1 through the hook
    assert tl.rows == 0
    assert tl.skipped == 1
    assert not log_path.exists() or log_path.read_text() == ""


def test_traj_hook_fail_open(tmp_path):
    # a logging failure must never break pump/graduation detection
    class Boom:
        def log(self, *a, **k):
            raise RuntimeError("disk on fire")

    w = PumpWatcher(2.0, 20.0, 60.0, max_subs=1)
    w.on_traj = Boom().log
    w.add("BC1", MINT_A, "TOKA", "C1")
    w.req_to_bc[1] = "BC1"
    w.note_sub(1, 100)
    now = time.time()
    w.on_update(100, 1 * LAMPORT, 30 * LAMPORT, False, now - 5)
    ev = w.on_update(100, 4 * LAMPORT, 33 * LAMPORT, False, now)
    assert ev is not None and ev["kind"] == "pump"
    # eviction with a broken hook must still evict cleanly
    w.add("BC2", MINT_B, "BBB", "C2")
    assert "BC1" not in w.subs


def test_no_traj_log_flag_disables_persistence():
    args = pump_sniffer.build_parser().parse_args(["--no-traj-log"])
    assert args.no_traj_log is True
    args2 = pump_sniffer.build_parser().parse_args([])
    assert args2.no_traj_log is False