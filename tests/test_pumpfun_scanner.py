"""Offline tests for pumpfun_scanner.py — no network required.

The CreateEvent fixture is a REAL payload captured from Solana mainnet
(pump.fun program 6EF8rr…, token WEBACKINU, 2026-12-05), so the decoder is
validated against actual on-chain data, not hand-made guesses.
"""

import struct

import pytest

from pumpfun_scanner import (
    CREATE_DISC,
    Launch,
    b58encode,
    decode_create_event,
    decode_mint_authorities,
    format_launch,
    passes_filters,
    score_launch,
)

# Real mainnet CreateEvent payload (after the 8-byte discriminator),
# hex captured from a "Program data:" log line.
REAL_EVENT_HEX = "17000000536f6c696e75426974636f696e7557656261636b496e750900000057454241434b494e554300000068747470733a2f2f697066732e696f2f697066732f516d65634d666f6954563167576b5854546e46565043766a7a71454c346e32346b7059744e764477546f42464c45b97e8728865c33ccc6117c7d32962c002daae042620c21e8459f07a0e7fa978f047b2da67d751b19e6df8f5c9fc995e9503e4121dd26443099c0ee24cab15d6381d668c2c93a4c76d9c803bf73caab516951c7c8ca9dee83ad587e8a65d93c41e07fb3fdd280cc0a1738d436488b5f67cbe9416657a80e9082179ef6ffc4c4dfad4a146b000000000010d847e3cf030000ac23fc060000000078c5fb51d102000080c6a47e8d030006ddf6e1ee758fde18425dbce46ccddab61afc4d83b90d27febdf928d8a18bfc0000000000000000000000000000000000000000000000000000000000000000000000ac23fc0600000000000000000000000100"
REAL_PAYLOAD = CREATE_DISC + bytes.fromhex(REAL_EVENT_HEX)
REAL_MINT = "DV6Kurd3uGuWKPrKg4Esj5BuGh55Tj2v2bH4cUcjpump"


def test_b58encode_known_vector():
    # all-zero bytes -> all '1' padding
    assert b58encode(b"\0" * 32) == "1" * 32


def test_decode_real_create_event():
    ev = decode_create_event(REAL_PAYLOAD)
    assert ev is not None
    assert ev["name"] == "SolinuBitcoinuWebackInu"
    assert ev["symbol"] == "WEBACKINU"
    assert ev["uri"].startswith("https://ipfs.io/ipfs/")
    assert ev["mint"] == REAL_MINT
    assert ev["mint"].endswith("pump")  # pump.fun mints carry the suffix
    assert ev["timestamp"] == 1796491949
    # initial virtual reserves match the pump.fun Global config
    assert ev["virtual_token_reserves"] == 1073000000000000
    assert ev["virtual_sol_reserves"] == 30000000000


def test_decode_rejects_other_discriminators():
    # TradeEvent discriminator (bddb7fd34ee661ee) must not decode as Create
    trade_disc = bytes.fromhex("bddb7fd34ee661ee")
    assert decode_create_event(trade_disc + REAL_PAYLOAD[8:]) is None


def test_decode_rejects_truncated_payload():
    assert decode_create_event(REAL_PAYLOAD[:40]) is None
    assert decode_create_event(CREATE_DISC) is None
    assert decode_create_event(b"") is None


def _mint_account(authority: bytes, decimals: int, freeze: bytes,
                  layout: str) -> str:
    """Build base64 account data for a synthetic mint account."""
    import base64
    import struct as _s
    supply = _s.pack("<Q", 10 ** 15)
    if layout == "pumpfun":
        # authority(32) + u32(0) + supply + decimals + init + freeze + pad
        # (>82 bytes total; matches live pump.fun mints, verified 2026-12-05)
        data = authority + b"\0\0\0\0" + supply + bytes([decimals, 1]) \
            + freeze + b"\0" * 24
    else:  # standard 82-byte SPL Mint
        data = authority + supply + bytes([decimals, 1]) + freeze + b"\0" * 8
        assert len(data) == 82, len(data)
    return base64.b64encode(data).decode()


def test_decode_mint_authorities_renounced_pumpfun():
    b64 = _mint_account(b"\0" * 32, 6, b"\0" * 32, "pumpfun")
    auth = decode_mint_authorities(b64)
    assert auth["mint_authority"] is None
    assert auth["freeze_authority"] is None
    assert auth["decimals"] == 6
    assert auth["layout"] == "pumpfun"


def test_decode_mint_authorities_renounced_standard():
    b64 = _mint_account(b"\0" * 32, 9, b"\0" * 32, "standard")
    auth = decode_mint_authorities(b64)
    assert auth["mint_authority"] is None
    assert auth["layout"] == "standard"


def test_decode_mint_authorities_active():
    mint_auth = bytes(range(1, 33))
    freeze_auth = bytes(range(33, 65))
    b64 = _mint_account(mint_auth, 9, freeze_auth, "pumpfun")
    auth = decode_mint_authorities(b64)
    assert auth["mint_authority"] == b58encode(mint_auth)
    assert auth["freeze_authority"] == b58encode(freeze_auth)


def test_decode_mint_authorities_bad_input():
    assert decode_mint_authorities("!!!not-base64!!!")["mint_authority"] is None
    assert decode_mint_authorities("YWJj")["decimals"] is None  # too short


def _launch(buys=0, sells=0, volume_usd=0.0, liquidity_usd=0.0,
            mint_authority_renounced=None, freeze_authority_renounced=None,
            age_min=0.0, price_usd=None, sol_amount=0.0, market_cap_sol=0.0):
    return Launch(mint=REAL_MINT, name="Test", symbol="TST", uri="u",
                  creator="c", timestamp=0, buys=buys, sells=sells,
                  volume_usd=volume_usd, liquidity_usd=liquidity_usd,
                  mint_authority_renounced=mint_authority_renounced,
                  freeze_authority_renounced=freeze_authority_renounced,
                  age_min=age_min, price_usd=price_usd,
                  sol_amount=sol_amount, market_cap_sol=market_cap_sol)


def test_score_buy_pressure_and_safety():
    l = _launch(buys=10, sells=2, volume_usd=1000, liquidity_usd=5000,
                mint_authority_renounced=True, freeze_authority_renounced=True,
                age_min=1)
    s = score_launch(l)
    assert 85 <= s <= 100


def test_score_low_activity():
    l = _launch(buys=0, sells=0, volume_usd=0, liquidity_usd=0,
                mint_authority_renounced=False, freeze_authority_renounced=False,
                age_min=60)
    s = score_launch(l)
    assert s == 0.0
    assert any("rug_risk" in f for f in l.flags)


def test_score_caps_at_100():
    l = _launch(buys=100, sells=0, volume_usd=10**9, liquidity_usd=10**6,
                mint_authority_renounced=True, freeze_authority_renounced=True,
                age_min=0.5)
    assert score_launch(l) <= 100.0


def test_passes_filters():
    l = _launch(age_min=5, volume_usd=100, buys=3)
    assert passes_filters(l, max_age_min=30, min_volume_usd=50, min_buys=2)
    assert not passes_filters(l, max_age_min=1, min_volume_usd=50, min_buys=2)
    assert not passes_filters(l, max_age_min=30, min_volume_usd=500, min_buys=2)
    assert not passes_filters(l, max_age_min=30, min_volume_usd=50, min_buys=5)


def test_format_launch_contains_key_fields():
    l = _launch(buys=4, sells=1, volume_usd=250.0, price_usd=0.0001,
                mint_authority_renounced=True, age_min=2.5)
    l.score = score_launch(l)
    line = format_launch(l)
    assert "TST" in line
    assert REAL_MINT in line
    assert "dexscreener.com" in line
    assert "mint:renounced" in line


# --- PumpPortal WS event mapping (real message shape, 2026-12-05) ---

PORTAL_CREATE_MSG = {
    "signature": "5w7kQ8nJ7pL9mR3tVxY2bN4cD6eF8gH0jK1lM3nO5pQ7rS9tU",
    "mint": "7E3Mxd1YvnH3mfdLWQzgvNuX1pmff8YpdRr2BZTumpump",
    "traderPublicKey": "FgXcnM5rGgZyNrJ9w2KdVqLsYhT4bBcXeZrA8mNopQr",
    "txType": "create",
    "initialBuy": 41254791,
    "solAmount": 1.073,
    "bondingCurveKey": "31CNHkXTnZD9QrYqLqJqJqJqJqJqJqJqJqJqJqJqJqJq",
    "vTokensInBondingCurve": 1073000000000000,
    "vSolInBondingCurve": 30000000000,
    "marketCapSol": 33.8,
    "name": "Test Token",
    "symbol": "TEST",
    "uri": "https://ipfs.io/ipfs/QmTest",
    "is_mayhem_mode": False,
    "pool": "pump",
}


def test_portal_event_to_launch_maps_fields():
    from pumpfun_scanner import portal_event_to_launch
    l = portal_event_to_launch(dict(PORTAL_CREATE_MSG))
    assert l is not None
    assert l.mint == PORTAL_CREATE_MSG["mint"]
    assert l.symbol == "TEST"
    assert l.name == "Test Token"
    assert l.creator == PORTAL_CREATE_MSG["traderPublicKey"]
    assert l.signature == PORTAL_CREATE_MSG["signature"]
    assert l.sol_amount == 1.073
    assert l.initial_buy == 41254791
    assert l.market_cap_sol == 33.8
    assert l.pool == "pump"
    assert l.mayhem is False


def test_portal_event_skips_non_create_and_acks():
    from pumpfun_scanner import portal_event_to_launch
    # subscription ack
    assert portal_event_to_launch({"message": "Successfully subscribed"}) is None
    # non-create tx types
    assert portal_event_to_launch({**PORTAL_CREATE_MSG, "txType": "buy"}) is None
    assert portal_event_to_launch({**PORTAL_CREATE_MSG, "txType": "sell"}) is None
    # missing mint
    assert portal_event_to_launch({**PORTAL_CREATE_MSG, "mint": ""}) is None
    assert portal_event_to_launch({k: v for k, v in PORTAL_CREATE_MSG.items()
                                   if k != "mint"}) is None
    # garbage
    assert portal_event_to_launch(None) is None
    assert portal_event_to_launch("not-a-dict") is None


def test_portal_event_handles_missing_optional_fields():
    from pumpfun_scanner import portal_event_to_launch
    l = portal_event_to_launch({"mint": "AbC123", "txType": "create"})
    assert l is not None
    assert l.mint == "AbC123"
    assert l.name == "?"
    assert l.sol_amount == 0.0
    assert l.mayhem is False


def test_score_creator_conviction_component():
    l = _launch()
    base = score_launch(l)
    l2 = _launch()
    l2.sol_amount = 1.0
    s2 = score_launch(l2)
    assert abs(s2 - base - 5.0) < 1e-9


def test_graduation_alone_no_longer_earns_liquidity_bonus():
    """R1 (F37 / PHASE1 §4.5): graduation is a top, not a buy signal — the
    median graduate dumps -94% within 30 min. So `graduated=True` must NOT
    earn the +20 bonus on its own; only real DEX liquidity (>= $1,000) does.
    Under the old `liquidity >= 1000 or graduated` rule this diff was 0."""
    l_grad_only = _launch(liquidity_usd=0.0)
    l_grad_only.graduated = True              # graduated, but no DEX liquidity
    s_grad_only = score_launch(l_grad_only)   # freshness +10 only
    l_liq = _launch(liquidity_usd=5000.0)     # real liquidity, not graduated
    s_liq = score_launch(l_liq)               # +20 liquidity, +10 fresh
    assert s_liq - s_grad_only == pytest.approx(20.0)


class _StubCreatorHist:
    """Minimal creator-history stub for R2 avoidance tests (mirrors
    tests/test_pump_sniffer.py::StubCreatorHistory)."""

    def __init__(self, serial):
        self.serial = set(serial)

    def is_serial_rug(self, creator):
        return creator in self.serial


def test_serial_rug_creator_is_capped_and_flagged():
    """R2 (F18-F20 / F59): a launch by a known serial-rug creator (>=10 prior
    launches, 0 graduates) is capped far below any hot threshold and flagged
    AVOID — but still scored and printed, never silently hidden."""
    import pumpfun_scanner as ps
    l_serial = _launch(buys=100, sells=1, volume_usd=10000.0,
                       liquidity_usd=5000.0, mint_authority_renounced=True,
                       freeze_authority_renounced=True, age_min=2.0)
    l_serial.creator = "rugger"
    hist = _StubCreatorHist({"rugger"})
    s_serial = ps.score_launch(l_serial, creator_hist=hist)
    assert s_serial <= ps.SERIAL_RUG_SCORE_CAP
    assert "serial-rug-creator(AVOID)" in l_serial.flags
    # an identical first-time launch is NOT capped and NOT flagged
    l_fresh = _launch(buys=100, sells=1, volume_usd=10000.0,
                      liquidity_usd=5000.0, mint_authority_renounced=True,
                      freeze_authority_renounced=True, age_min=2.0)
    l_fresh.creator = "newbie"
    s_fresh = ps.score_launch(l_fresh, creator_hist=hist)
    assert s_fresh > ps.SERIAL_RUG_SCORE_CAP
    assert "serial-rug-creator(AVOID)" not in l_fresh.flags


def test_score_launch_back_compat_without_creator_hist():
    """Back-compat: creator_hist defaults to None, so every existing
    single-arg caller scores exactly as before (no avoidance applied)."""
    l = _launch(buys=100, sells=1, volume_usd=10000.0,
                liquidity_usd=5000.0, mint_authority_renounced=True,
                freeze_authority_renounced=True, age_min=2.0)
    l.creator = "rugger"
    s = score_launch(l)
    assert s > 50.0
    assert "serial-rug-creator(AVOID)" not in l.flags


def test_score_mayhem_flag_only():
    l = _launch(age_min=60)
    l.mayhem = True
    s = score_launch(l)
    assert any("mayhem" in f for f in l.flags)
    assert s == 0.0  # flag only, no score change


def test_format_launch_shows_portal_fields():
    l = _launch(market_cap_sol=33.8, sol_amount=1.073)
    line = format_launch(l)
    assert "mcap=33.8SOL" in line
    assert "dev=1.07SOL" in line

def test_emit_launch_min_score_gate(tmp_path, monkeypatch):
    """--min-score gates the hot-candidates file: only worthy launches land."""
    from types import SimpleNamespace

    import pumpfun_scanner as ps

    hot = tmp_path / "hot.log"
    monkeypatch.setattr(ps, "HOT_FILE", hot)
    monkeypatch.setattr(ps, "SEEN_FILE", tmp_path / "seen.json")
    args = SimpleNamespace(json=False, alert=False, min_score=70.0)
    seen: set = set()

    high = _launch(buys=10, sells=2, volume_usd=1000, liquidity_usd=5000,
                   mint_authority_renounced=True, freeze_authority_renounced=True,
                   age_min=1)
    high.score = score_launch(high)
    assert high.score >= 70.0
    ps.emit_launch(high, seen, args)
    assert hot.exists() and "TST" in hot.read_text()

    low = _launch(age_min=60)
    low.score = score_launch(low)
    assert low.score < 70.0
    ps.emit_launch(low, seen, args)
    assert hot.read_text().count("TST") == 1  # low-score launch NOT recorded


def test_looks_like_tokenized_stock():
    """xStock/tokenized-equity names are excluded (memecoin-only mandate)."""
    from pumpfun_scanner import looks_like_tokenized_stock as f
    assert f("NVIDIA xStock", "NVDAx")
    assert f(None, "COINX Stock")
    assert f("Dog Stock Coin")  # word-boundary 'stock'
    assert not f("QUANTUM", "QNTM")
    assert not f("Pepe", "PEPE")
    assert not f(None, None)
    assert not f(123, object())  # non-strings ignored


def test_emit_launch_skips_tokenized_stock(tmp_path, monkeypatch, capsys):
    """A flagged tokenized-stock launch is never emitted or hot-recorded."""
    from types import SimpleNamespace

    import pumpfun_scanner as ps

    hot = tmp_path / "hot.log"
    monkeypatch.setattr(ps, "HOT_FILE", hot)
    monkeypatch.setattr(ps, "SEEN_FILE", tmp_path / "seen.json")
    args = SimpleNamespace(json=False, alert=False, min_score=0.0)
    seen: set = set()

    stock = _launch(buys=500, sells=100, volume_usd=500_000,
                    liquidity_usd=20_000, mint_authority_renounced=True,
                    freeze_authority_renounced=True, age_min=0.5)
    stock.tokenized_stock = True
    stock.score = 99.0  # would be hot if not filtered
    ps.emit_launch(stock, seen, args)
    out = capsys.readouterr().out
    assert "TST" not in out
    assert not hot.exists()
    # dedupe state file still written (save_seen ran on the skip path)
    assert (tmp_path / "seen.json").exists()


def test_is_pump_mint():
    """Only canonical pump.fun mints ('pump' suffix) count as fresh launches."""
    from pumpfun_scanner import is_pump_mint as f
    assert f(REAL_MINT)
    assert not f("QNTMzcEgmsTDz4wT7WPqRunJur6qWXUg4xDE2HWgC9M")  # Quantum Index
    assert not f(None)
    assert not f(123)


def test_emit_launch_skips_non_pump_mint(tmp_path, monkeypatch, capsys):
    """Feed-pushed non-pump.fun mints never reach firehose/hot/alerts."""
    from types import SimpleNamespace

    import pumpfun_scanner as ps

    hot = tmp_path / "hot.log"
    monkeypatch.setattr(ps, "HOT_FILE", hot)
    monkeypatch.setattr(ps, "SEEN_FILE", tmp_path / "seen.json")
    args = SimpleNamespace(json=False, alert=False, min_score=0.0)
    seen: set = set()

    l = _launch(buys=999, sells=1, volume_usd=999_999, liquidity_usd=50_000,
                mint_authority_renounced=True, freeze_authority_renounced=True,
                age_min=0.2)
    l.mint = "QNTMzcEgmsTDz4wT7WPqRunJur6qWXUg4xDE2HWgC9M"  # no 'pump' suffix
    l.score = 99.0  # would be hot if not filtered
    ps.emit_launch(l, seen, args)
    assert "TST" not in capsys.readouterr().out
    assert not hot.exists()
    assert (tmp_path / "seen.json").exists()


def test_enrich_flags_existing_and_stock_tokens(monkeypatch):
    """Old DEX pairs mark EXISTING; xStock names mark tokenized_stock."""
    import time as _t
    from typing import cast

    import pumpfun_scanner as ps

    class _Rpc:
        def call(self, *a, **k):
            return None

    rpc = cast("ps.SolanaRPC", _Rpc())

    # pair created 300 min ago -> existing token (default threshold 15 min)
    l = _launch()
    monkeypatch.setattr(ps, "dexscreener_pair", lambda m: {
        "baseToken": {"name": "Quantum Index", "symbol": "QUANTUM"},
        "pairCreatedAt": (_t.time() - 300 * 60) * 1000,
        "priceUsd": "0.99", "volume": {"h24": 1000},
        "txns": {"h24": {"buys": 5, "sells": 2}},
        "liquidity": {"usd": 100}, "dexId": "raydium",
    })
    ps.enrich(l, rpc, True)
    assert l.existing_token
    assert l.pair_age_min > 290

    # fresh pair (10 min < 15 min default) but stock-branded -> tokenized
    # stock, not existing
    l2 = _launch()
    l2.name, l2.symbol = "NVIDIA xStock", "NVDAx"
    monkeypatch.setattr(ps, "dexscreener_pair", lambda m: {
        "baseToken": {"name": "NVIDIA xStock", "symbol": "NVDAx"},
        "pairCreatedAt": (_t.time() - 10 * 60) * 1000,
        "priceUsd": "133", "volume": {"h24": 500000},
        "txns": {"h24": {"buys": 100, "sells": 50}},
        "liquidity": {"usd": 20000}, "dexId": "raydium",
    })
    ps.enrich(l2, rpc, True)
    assert l2.tokenized_stock
    assert not l2.existing_token


def test_max_pair_age_default_is_15_min():
    import inspect
    import pumpfun_scanner as ps
    sig = inspect.signature(ps.enrich)
    assert sig.parameters['max_pair_age_min'].default == 15.0


def test_record_hot_gate_and_dedupe(tmp_path, monkeypatch):
    import pumpfun_scanner as ps

    class _Args:
        min_score = 70.0
        alert = False

    monkeypatch.setattr(ps, "HOT_FILE", tmp_path / "hot.log")
    l = _launch()
    l.score = 85.0
    assert ps.record_hot(l, "line", _Args()) is True
    assert (tmp_path / "hot.log").read_text().endswith("line\n")

    # dedupe set: same mint recorded once
    hot: set = set()
    assert ps.record_hot(l, "line", _Args(), hot) is True
    assert ps.record_hot(l, "line", _Args(), hot) is False

    # below threshold -> not hot
    l.score = 69.0
    assert ps.record_hot(l, "line", _Args()) is False

    # existing token -> never hot regardless of score
    l.score = 85.0
    l.existing_token = True
    assert ps.record_hot(l, "line", _Args()) is False
