"""Offline tests for R4 holder-distribution capture — no network required.

Covers holder_capture.py pure parsers + the pumpfun_scanner.py integration
(enrich wiring, snapshot JSONL writer, format_launch display). All RPC
interactions are mocked; capture is fail-open by contract, and these tests
enforce that contract.
"""

import json

import holder_capture
import pumpfun_scanner as ps

PUMP_MINT = "4BDctFp9DnPe4qjhEG9LKWdLdibh3a58k7Dn3cPHpump"
CREATOR = "FZNQDjZzbJM7qYdGfJ8ZnXjQvVRRqQqQqQqQqQqQqQ1"  # 43-char base58 shape
PROGRAM = holder_capture.PUMP_PROGRAM


def _accounts(balances):
    """Canned getTokenAccountsByOwner jsonParsed response."""
    value = []
    for b in balances:
        value.append({
            "pubkey": "acct",
            "account": {
                "data": {
                    "parsed": {
                        "type": "account",
                        "info": {
                            "tokenAmount": {"amount": str(b), "decimals": 6},
                            "isNative": False,
                            "mint": PUMP_MINT,
                        },
                    },
                    "program": "spl-token",
                    "space": 165,
                },
                "owner": "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA",
            },
        })
    return {"context": {"slot": 1}, "value": value}


def _supply(amount):
    return {"context": {"slot": 1},
            "value": {"amount": str(amount), "decimals": 6}}


def _largest(entries):
    """entries: list of (owner, amount)."""
    return {"context": {"slot": 1},
            "value": [{"address": f"addr{i}", "amount": str(a), "owner": o}
                      for i, (o, a) in enumerate(entries)]}


# ---------------------------------------------------------------- parsers

def test_parse_supply_ok():
    assert holder_capture.parse_supply(_supply(1000000)) == 1000000


def test_parse_supply_bad():
    assert holder_capture.parse_supply(None) is None
    assert holder_capture.parse_supply({}) is None
    assert holder_capture.parse_supply({"value": None}) is None
    assert holder_capture.parse_supply({"value": {"amount": None}}) is None
    assert holder_capture.parse_supply({"value": {"amount": "abc"}}) is None


def test_parse_creator_balance_single_and_multiple():
    assert holder_capture.parse_creator_balance(_accounts([500])) == 500
    assert holder_capture.parse_creator_balance(_accounts([100, 250])) == 350


def test_parse_creator_balance_no_accounts_is_zero():
    # creator bought nothing → empty value list → 0, a real data point
    assert holder_capture.parse_creator_balance(
        {"value": []}) == 0


def test_parse_creator_balance_bad():
    assert holder_capture.parse_creator_balance(None) is None
    assert holder_capture.parse_creator_balance({"value": "nope"}) is None
    assert holder_capture.parse_creator_balance(
        {"value": [{"account": {"data": {"parsed": {}}}}]}) is None


def test_compute_dev_share():
    assert holder_capture.compute_dev_share(250000, 1000000) == 0.25
    assert holder_capture.compute_dev_share(0, 1000000) == 0.0
    assert holder_capture.compute_dev_share(None, 1000000) is None
    assert holder_capture.compute_dev_share(5, 0) is None
    assert holder_capture.compute_dev_share(5, None) is None


def test_parse_largest_excludes_program_accounts():
    # bonding curve (program-owned) must NOT count as a holder
    res = _largest([(PROGRAM, 800000000), ("holderA", 100000),
                    ("holderB", 50000), ("holderC", 10000)])
    out = holder_capture.parse_largest(res, 1000000000)
    assert out["n_top"] == 3
    assert abs(out["top10_share"] - 160000 / 1000000000) < 1e-12


def test_parse_largest_top10_cap():
    entries = [(f"h{i}", 1000) for i in range(15)]
    out = holder_capture.parse_largest(_largest(entries), 100000)
    assert out["n_top"] == 15
    assert abs(out["top10_share"] - 10000 / 100000) < 1e-12  # top 10 only


def test_parse_largest_bad():
    assert holder_capture.parse_largest(None, 1000) is None
    assert holder_capture.parse_largest(_largest([]), 1000) is None
    assert holder_capture.parse_largest(_largest([("h", 5)]), None) is None
    # missing owner → refuse rather than guess the curve
    assert holder_capture.parse_largest(
        {"value": [{"address": "a", "amount": "5"}]}, 1000) is None


# ---------------------------------------------------------------- capture

def test_capture_full_flow(monkeypatch):
    def fake_call(url, method, params, tries=2, timeout=8):
        if method == "getTokenSupply":
            return _supply(1000000)
        if method == "getTokenAccountsByOwner":
            return _accounts([250000])
        if method == "getTokenLargestAccounts":
            return _largest([(PROGRAM, 700000), ("h1", 50000)])
        raise AssertionError(method)

    monkeypatch.setattr(holder_capture, "_rpc_call", fake_call)
    out = holder_capture.capture_holder_distribution(
        "https://rpc.example", PUMP_MINT, CREATOR)
    assert out["supply"] == 1000000
    assert out["dev_amount"] == 250000
    assert out["dev_share"] == 0.25
    assert out["top10_share"] == 0.05  # curve excluded
    assert out["n_top"] == 1


def test_capture_no_supply_returns_none(monkeypatch):
    monkeypatch.setattr(holder_capture, "_rpc_call",
                        lambda *a, **k: None)
    assert holder_capture.capture_holder_distribution(
        "https://rpc.example", PUMP_MINT, CREATOR) is None


def test_capture_short_creator_skips_dev_call(monkeypatch):
    calls = []

    def fake_call(url, method, params, tries=2, timeout=8):
        calls.append(method)
        if method == "getTokenSupply":
            return _supply(1000)
        return None

    monkeypatch.setattr(holder_capture, "_rpc_call", fake_call)
    out = holder_capture.capture_holder_distribution(
        "https://rpc.example", PUMP_MINT, "short")
    assert "getTokenAccountsByOwner" not in calls
    assert out["dev_share"] is None
    assert out["supply"] == 1000


def test_capture_never_raises(monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("rpc exploded")

    monkeypatch.setattr(holder_capture, "_rpc_call", boom)
    assert holder_capture.capture_holder_distribution(
        "https://rpc.example", PUMP_MINT, CREATOR) is None


# ------------------------------------------------- scanner integration

class _FakeRPC:
    def call(self, method, params):
        return None  # offline: no authority data


def _launch(**kw):
    base = dict(mint=PUMP_MINT, name="Test", symbol="TST",
                uri="ipfs://x", creator=CREATOR, timestamp=0.0,
                signature="sig")
    base.update(kw)
    return ps.Launch(**base)


def test_enrich_populates_holder_fields(monkeypatch):
    canned = {"supply": 1000000, "dev_amount": 250000, "dev_share": 0.25,
              "top10_share": 0.05, "n_top": 3}
    monkeypatch.setattr(ps, "dexscreener_pair", lambda mint: None)
    monkeypatch.setattr(holder_capture, "capture_holder_distribution",
                        lambda *a, **k: canned)
    l = _launch()
    ps.enrich(l, _FakeRPC(), True, holder_rpc="https://rpc.example")
    assert l.holder_supply == 1000000
    assert l.holder_dev_share == 0.25
    assert l.holder_top10_share == 0.05
    assert l.holder_n_top == 3


def test_enrich_holder_failure_is_fail_open(monkeypatch):
    monkeypatch.setattr(ps, "dexscreener_pair", lambda mint: None)

    def boom(*a, **k):
        raise RuntimeError("rpc exploded")

    monkeypatch.setattr(holder_capture, "capture_holder_distribution", boom)
    l = _launch()
    ps.enrich(l, _FakeRPC(), True, holder_rpc="https://rpc.example")
    assert l.holder_dev_share is None  # no crash, fields stay None


def test_enrich_without_holder_rpc_skips_capture(monkeypatch):
    called = []
    monkeypatch.setattr(ps, "dexscreener_pair", lambda mint: None)
    monkeypatch.setattr(holder_capture, "capture_holder_distribution",
                        lambda *a, **k: called.append(1) or None)
    l = _launch()
    ps.enrich(l, _FakeRPC(), True)  # holder_rpc=None
    assert not called
    assert l.holder_dev_share is None


def test_enrich_non_pump_mint_skips_capture(monkeypatch):
    called = []
    monkeypatch.setattr(ps, "dexscreener_pair", lambda mint: None)
    monkeypatch.setattr(holder_capture, "capture_holder_distribution",
                        lambda *a, **k: called.append(1) or None)
    l = _launch(mint="SomeNonPumpMintAddress11111111111111111111111")
    ps.enrich(l, _FakeRPC(), True, holder_rpc="https://rpc.example")
    assert not called


def test_record_holder_snapshot_writes_and_appends(tmp_path, monkeypatch):
    snap = tmp_path / "holder_snapshots.jsonl"
    monkeypatch.setattr(ps, "HOLDER_SNAPSHOT_FILE", snap)
    l = _launch(holder_supply=1000000, holder_dev_share=0.25,
                holder_dev_amount=250000, holder_top10_share=0.05,
                holder_n_top=3)
    assert ps.record_holder_snapshot(l, "initial") is True
    l.score = 42.0
    l.flags.append("test-flag")
    assert ps.record_holder_snapshot(l, "reanalysis") is True
    lines = [json.loads(x) for x in snap.read_text().splitlines()]
    assert len(lines) == 2
    assert lines[0]["phase"] == "initial"
    assert lines[1]["phase"] == "reanalysis"
    assert lines[0]["mint"] == PUMP_MINT
    assert lines[0]["dev_share"] == 0.25
    assert lines[0]["top10_share"] == 0.05
    assert lines[1]["score"] == 42.0
    assert "test-flag" in lines[1]["flags"]


def test_record_holder_snapshot_skips_when_no_data(tmp_path, monkeypatch):
    snap = tmp_path / "holder_snapshots.jsonl"
    monkeypatch.setattr(ps, "HOLDER_SNAPSHOT_FILE", snap)
    l = _launch()  # all holder fields None
    assert ps.record_holder_snapshot(l, "initial") is False
    assert not snap.exists()


def test_record_holder_snapshot_fail_open(tmp_path, monkeypatch):
    # parent path is an existing FILE → open() raises OSError → False, no raise
    blocker = tmp_path / "blocker"
    blocker.write_text("x")
    monkeypatch.setattr(ps, "HOLDER_SNAPSHOT_FILE", blocker / "sub" / "snap.jsonl")
    l = _launch(holder_supply=1000)
    assert ps.record_holder_snapshot(l, "initial") is False


def test_format_launch_shows_dev_hold():
    l = _launch(holder_dev_share=0.253)
    line = ps.format_launch(l)
    assert "dev_hold=25.3%" in line
    l2 = _launch()
    assert "dev_hold" not in ps.format_launch(l2)


def test_launch_holder_fields_default_none():
    l = _launch()
    assert l.holder_dev_share is None
    assert l.holder_dev_amount is None
    assert l.holder_supply is None
    assert l.holder_top10_share is None
    assert l.holder_n_top is None


def test_holder_rpc_cli_default():
    # --holder-rpc must default to the keyless mainnet-beta endpoint
    import argparse
    src = open(ps.__file__).read()
    assert "DEFAULT_HOLDER_RPC" in src
    assert ps.DEFAULT_HOLDER_RPC == "https://api.mainnet-beta.solana.com"