"""Tests for creator_history.py (F18-F20 creator reputation store)."""
from __future__ import annotations

import json

import pytest

from creator_history import CreatorHistory, prior_counts_from_outcomes, SERIAL_RUG_MIN_LAUNCHES


def _write_outcomes(path, rows):
    path.write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")


def test_build_from_outcomes_counts(tmp_path):
    p = tmp_path / "outcomes.jsonl"
    _write_outcomes(p, [
        {"mint": "m1", "creator": "alice", "graduated": False},
        {"mint": "m2", "creator": "alice", "graduated": True},
        {"mint": "m3", "creator": "bob", "graduated": False},
        {"mint": "m4", "creator": "bob", "graduated": False},
        {"mint": "m5", "creator": "?", "graduated": False},  # skipped
        {"mint": "m6", "creator": "", "graduated": False},   # skipped
    ])
    hist = CreatorHistory.build_from_outcomes(p)
    assert hist.records["alice"] == {"launches": 2, "graduates": 1}
    assert hist.records["bob"] == {"launches": 2, "graduates": 0}
    assert "?" not in hist.records and "" not in hist.records


def test_build_from_missing_file_is_empty(tmp_path):
    hist = CreatorHistory.build_from_outcomes(tmp_path / "nope.jsonl")
    assert hist.is_empty()


def test_prior_count_and_record(tmp_path):
    hist = CreatorHistory()
    assert hist.prior_count("alice") == 0
    hist.record_launch("alice")
    assert hist.prior_count("alice") == 1
    hist.record_launch("alice")
    assert hist.prior_count("alice") == 2
    hist.record_graduation("alice")
    assert hist.graduate_count("alice") == 1
    rep = hist.reputation("alice")
    assert rep == {"launches": 2, "graduates": 1, "grad_rate": 50.0}


def test_record_ignores_bad_creators():
    hist = CreatorHistory()
    hist.record_launch("?")
    hist.record_launch("")
    hist.record_graduation("")
    assert hist.is_empty()


def test_is_serial_rug(tmp_path):
    hist = CreatorHistory()
    # 10 launches, 0 graduates -> serial rug
    for _ in range(SERIAL_RUG_MIN_LAUNCHES):
        hist.record_launch("rugger")
    assert hist.is_serial_rug("rugger")
    # 10 launches but 1 graduate -> not a serial rug
    for _ in range(SERIAL_RUG_MIN_LAUNCHES):
        hist.record_launch("winner")
    hist.record_graduation("winner")
    assert not hist.is_serial_rug("winner")
    # below threshold -> not flagged even with 0 graduates
    hist.record_launch("newbie")
    assert not hist.is_serial_rug("newbie")
    # unknown creator -> not flagged
    assert not hist.is_serial_rug("nobody")


def test_persistence_roundtrip(tmp_path):
    p = tmp_path / "hist.json"
    hist = CreatorHistory()
    hist.record_launch("alice")
    hist.record_launch("alice")
    hist.record_graduation("alice")
    hist.save(p)
    loaded = CreatorHistory.load(p)
    assert loaded.records == hist.records
    assert loaded.prior_count("alice") == 2


def test_load_missing_or_corrupt_is_empty(tmp_path):
    assert CreatorHistory.load(tmp_path / "nope.json").is_empty()
    p = tmp_path / "bad.json"
    p.write_text("{not json", encoding="utf-8")
    assert CreatorHistory.load(p).is_empty()


def test_reputation_unknown_creator():
    hist = CreatorHistory()
    assert hist.reputation("ghost") == {"launches": 0, "graduates": 0, "grad_rate": 0.0}


def test_prior_counts_from_outcomes(tmp_path):
    p = tmp_path / "outcomes.jsonl"
    # alice launches 3 tokens at increasing created_at; prior counts 0,1,2
    _write_outcomes(p, [
        {"mint": "a3", "creator": "alice", "created_at": 300, "graduated": False},
        {"mint": "a1", "creator": "alice", "created_at": 100, "graduated": False},
        {"mint": "a2", "creator": "alice", "created_at": 200, "graduated": True},
    ])
    pcs = prior_counts_from_outcomes(p)
    assert "alice" in pcs
    # sorted chronologically -> 3 launches, prior counts [0,1,2]
    assert len(pcs["alice"]) == 3


def test_prior_counts_missing_file(tmp_path):
    assert prior_counts_from_outcomes(tmp_path / "nope.jsonl") == {}