#!/usr/bin/env python3
"""pumpfun_scanner.py — real-time pump.fun fresh-launch detector and analyzer.

Catches freshly launched pump.fun memecoins the moment they appear (no API
key required), enriches each launch with DexScreener market data and
on-chain mint-authority safety checks, scores it with a transparent
heuristic, and alerts.

Detection sources (--source):
  portal (default) — PumpPortal WebSocket (wss://pumpportal.fun/api/data,
    subscribeNewToken). Push-based: new-token events arrive ~1-5 s after
    the on-chain create, pre-parsed (mint, name, symbol, uri, trader,
    initialBuy, solAmount, marketCapSol, pool, mayhem flag). Verified live
    on 2026-12-05. Auto-reconnects with exponential backoff.
  rpc — fallback: poll getSignaturesForAddress(PUMP_PROGRAM) and decode
    CreateEvent anchor events from transaction logs. NOTE: the pump.fun
    program feed runs ~120 sigs/s (mostly bot traffic, ~60% failed txs),
    so free-RPC polling covers only a small fraction of launches — this
    mode is a degraded fallback, not a sniper.

Shared pipeline (both sources):
  1. enrich via DexScreener (price/volume/buys/sells/liquidity/graduation)
     and RPC getAccountInfo (mintAuthority / freezeAuthority renouncement)
  2. score + filter + alert (console, JSON, optional Telegram)

Read-only by design: this tool NEVER places orders. Alerts only. Live
trading stays behind the AGENTS.md §8 gate.

Coverage note: pump.fun launches are detected here. Tokens launched on
other venues (Axiom, FOMO) have no keyless public feed — Axiom's WS needs
session-cookie replay and FOMO exposes no API (researched 2026-12-05);
DexScreener enrichment still covers anything that reaches a DEX.

CreateEvent schema decoded from live mainnet data (pump.fun program
6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P, anchor event
"event:CreateEvent", discriminator 1b72a94ddeeb6376):

    u32 name_len, name (utf-8)
    u32 symbol_len, symbol (utf-8)
    u32 uri_len, uri (utf-8)
    Pubkey mint          (32 bytes, ends in "pump" for pump.fun mints)
    Pubkey bonding_curve (32 bytes)
    Pubkey trader        (32 bytes, first buyer / creator-of-record)
    Pubkey creator       (32 bytes, metadata creator)
    u64  timestamp       (unix seconds)
    u64  virtual_token_reserves
    u64  virtual_sol_reserves
    ... trailing upgrade fields (ignored)
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import binascii
import json
import logging
import re
import struct
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from creator_history import CreatorHistory
import holder_capture

logger = logging.getLogger("pumpfun_scanner")

# pump.fun bonding-curve program (mainnet + devnet), per pump-public-docs
PUMP_PROGRAM = "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P"
CREATE_DISC = bytes.fromhex("1b72a94ddeeb6376")  # sha256("event:CreateEvent")[:8]
# PublicNode: free, keyless, rate-limit-tolerant (verified 2026-12-05).
# api.mainnet-beta.solana.com 429s under sustained getTransaction load.
DEFAULT_RPC = "https://solana-rpc.publicnode.com"
# PumpPortal WebSocket: keyless push feed of pump.fun token creations
# (verified live 2026-12-05; ~1-5 s end-to-end latency).
PORTAL_WS_URL = "wss://pumpportal.fun/api/data"
SEEN_FILE = Path("data/pumpfun_seen.json")
HOT_FILE = Path("data/hot_launches.log")
SEEN_CAP = 5000
# Creator-reputation avoidance (R2): serial-rug store + score cap. F18-F20 /
# F59: a deployer with >=10 prior launches and zero graduates produced 0/821
# (and 0/1,314 on the fresh window) graduates — a robust negative — so such
# launches are capped far below any hot threshold instead of silently dropped.
CREATOR_HIST_FILE = Path("data/creator_history.json")
OUTCOMES_FILE = Path("data/launch_outcomes.jsonl")
SERIAL_RUG_SCORE_CAP = 5.0
# R4 (capture only): launch-time holder-distribution snapshots → research JSONL.
# No scoring impact yet — §4.5 thresholds are cross-platform and unvalidated on
# pump.fun; scoring waits for strict-bar validation on our own corpus
# (see holder_capture.py docstring + research/research_to_scanner_gap.md).
HOLDER_SNAPSHOT_FILE = Path("data/holder_snapshots.jsonl")
# PublicNode 403s indexed methods since 2026-12-12 ("personal token required");
# holder capture needs a keyless RPC where indexed methods still work.
DEFAULT_HOLDER_RPC = "https://api.mainnet-beta.solana.com"

_CREATOR_HIST: "CreatorHistory | None" = None


def get_creator_hist() -> "CreatorHistory":
    """Lazy-load the creator-reputation store (R2; F18-F20/F59 avoidance).

    Loads ``data/creator_history.json``; if empty/missing, bootstraps from
    ``launch_outcomes.jsonl``. Fail-open: on any error an empty store is
    returned so avoidance never crashes or suppresses detection (mirrors
    ``pump_sniffer.creator_tag``).
    """
    global _CREATOR_HIST
    if _CREATOR_HIST is None:
        try:
            hist = CreatorHistory.load(CREATOR_HIST_FILE)
            if hist.is_empty():
                hist = CreatorHistory.build_from_outcomes(OUTCOMES_FILE)
            _CREATOR_HIST = hist
        except Exception:  # noqa: BLE001 — avoidance must never break scanning
            _CREATOR_HIST = CreatorHistory()
    return _CREATOR_HIST

B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


def b58encode(b: bytes) -> str:
    n = int.from_bytes(b, "big")
    out = ""
    while n:
        n, r = divmod(n, 58)
        out = B58[r] + out
    pad = len(b) - len(b.lstrip(b"\0"))
    return "1" * pad + out


# --------------------------------------------------------------------------
# Pure decoding (offline-testable)
# --------------------------------------------------------------------------

def _read_u32_string(data: bytes, pos: int) -> tuple[Optional[str], int]:
    """Read an anchor-style length-prefixed UTF-8 string; None if implausible."""
    if pos + 4 > len(data):
        return None, pos
    (ln,) = struct.unpack_from("<I", data, pos)
    if ln == 0 or ln > 300 or pos + 4 + ln > len(data):
        return None, pos
    raw = data[pos + 4:pos + 4 + ln]
    try:
        txt = raw.decode("utf-8")
    except UnicodeDecodeError:
        return None, pos
    if not all(32 <= ord(c) < 127 for c in txt):
        return None, pos
    return txt, pos + 4 + ln


def decode_create_event(payload: bytes) -> Optional[dict]:
    """Decode a pump.fun CreateEvent from raw log bytes (discriminator included).

    Returns None for non-CreateEvent payloads or malformed data.
    """
    if len(payload) < 8 or payload[:8] != CREATE_DISC:
        return None
    try:
        data = payload[8:]
        pos = 0
        name, pos = _read_u32_string(data, pos)
        symbol, pos = _read_u32_string(data, pos)
        uri, pos = _read_u32_string(data, pos)
        if name is None or symbol is None or uri is None:
            return None
        if pos + 4 * 32 + 3 * 8 > len(data):
            return None
        mint = data[pos:pos + 32]
        bonding_curve = data[pos + 32:pos + 64]
        trader = data[pos + 64:pos + 96]
        creator = data[pos + 96:pos + 128]
        ts, vtr, vsr = struct.unpack_from("<QQQ", data, pos + 128)
        return {
            "name": name,
            "symbol": symbol,
            "uri": uri,
            "mint": b58encode(mint),
            "bonding_curve": b58encode(bonding_curve),
            "trader": b58encode(trader),
            "creator": b58encode(creator),
            "timestamp": ts,
            "virtual_token_reserves": vtr,
            "virtual_sol_reserves": vsr,
        }
    except (struct.error, IndexError, ValueError):
        return None


def decode_mint_authorities(account_data_b64: str) -> dict:
    """Decode SPL-mint mintAuthority/freezeAuthority from base64 account data.

    Two layouts are handled:

    * pump.fun extended mint (account data > 82 bytes; verified empirically
      against live mainnet mints on 2026-12-05, e.g. WEBACKINU):
        authority@0 (32B, all-zero = None) | u32@32 (observed 0) |
        supply u64@36 | decimals u8@44 | is_initialized@45 |
        freeze_authority@46 (32B) | pump.fun metadata extension…
    * standard SPL Mint (82 bytes; borsh field order):
        authority@0 (32B) | supply u64@32 | decimals@40 |
        is_initialized@41 | freeze_authority@42 (32B)

    The mint authority sits at offset 0 in BOTH layouts — that is the
    primary rug signal (active authority = dev can mint unlimited supply).
    Returns {"mint_authority": str|None, "freeze_authority": str|None,
    "decimals": int|None, "layout": "pumpfun"|"standard"|"unknown"}.
    """
    try:
        raw = base64.b64decode(account_data_b64)
    except Exception:
        return {"mint_authority": None, "freeze_authority": None,
                "decimals": None, "layout": "unknown"}
    zero32 = b"\0" * 32
    mint_auth = None if raw[0:32] == zero32 else b58encode(raw[0:32])
    if len(raw) > 82:  # pump.fun extended layout (empirically verified)
        layout, dec_off, frz = "pumpfun", 44, raw[46:78]
    elif len(raw) == 82:  # standard SPL Mint
        layout, dec_off, frz = "standard", 40, raw[42:74]
    else:
        return {"mint_authority": mint_auth, "freeze_authority": None,
                "decimals": None, "layout": "unknown"}
    freeze_auth = None if frz == zero32 else b58encode(frz)
    decimals = raw[dec_off] if len(raw) > dec_off else None
    return {"mint_authority": mint_auth, "freeze_authority": freeze_auth,
            "decimals": decimals, "layout": layout}


# --------------------------------------------------------------------------
# Scoring (transparent heuristic — not financial advice)
# --------------------------------------------------------------------------

@dataclass
class Launch:
    mint: str
    name: str
    symbol: str
    uri: str
    creator: str
    timestamp: int
    signature: str = ""
    price_usd: Optional[float] = None
    volume_usd: float = 0.0
    buys: int = 0
    sells: int = 0
    liquidity_usd: float = 0.0
    age_min: float = 0.0
    mint_authority_renounced: Optional[bool] = None
    freeze_authority_renounced: Optional[bool] = None
    graduated: bool = False
    score: float = 0.0
    flags: list = field(default_factory=list)
    # portal-feed fields (zero/empty when from the rpc fallback source)
    sol_amount: float = 0.0        # SOL the creator put in at create time
    initial_buy: float = 0.0       # initial buy size (token units)
    market_cap_sol: float = 0.0    # bonding-curve mcap in SOL at create
    pool: str = "pump"
    mayhem: bool = False           # pump.fun mayhem (high-risk) mode
    tokenized_stock: bool = False  # xStock/tokenized-equity launches (not memecoins)
    existing_token: bool = False   # DEX pair predates detection (not a fresh launch)
    pair_age_min: float = 0.0      # DEX pair age in minutes when flagged existing
    # R4 holder-capture fields (CAPTURE ONLY — no scoring impact yet; see
    # holder_capture.py docstring). All None when the holder RPC is unavailable
    # or the call failed (fail-open, never blocks or hides a launch).
    holder_dev_share: Optional[float] = None    # creator wallet share of supply
    holder_dev_amount: Optional[int] = None     # creator raw token balance
    holder_supply: Optional[int] = None         # total supply, raw units
    holder_top10_share: Optional[float] = None  # top-10 non-program share
    holder_n_top: Optional[int] = None          # non-program accounts seen (<=20)


def portal_event_to_launch(msg: object) -> Optional[Launch]:
    """Map a PumpPortal subscribeNewToken message to a Launch.

    Returns None for non-create messages, subscription acks, or events
    without a mint. Pure function — offline-testable.
    """
    if not isinstance(msg, dict):
        return None
    tx_type = msg.get("txType")
    if tx_type not in (None, "create"):
        return None
    mint = msg.get("mint")
    if not mint or not isinstance(mint, str):
        return None

    def _num(key: str) -> float:
        try:
            return float(msg.get(key) or 0.0)
        except (TypeError, ValueError):
            return 0.0

    return Launch(
        mint=mint,
        name=str(msg.get("name") or "?"),
        symbol=str(msg.get("symbol") or "?"),
        uri=str(msg.get("uri") or ""),
        creator=str(msg.get("traderPublicKey") or ""),
        timestamp=int(time.time()),
        signature=str(msg.get("signature") or ""),
        sol_amount=_num("solAmount"),
        initial_buy=_num("initialBuy"),
        market_cap_sol=_num("marketCapSol"),
        pool=str(msg.get("pool") or "pump"),
        mayhem=bool(msg.get("is_mayhem_mode")),
    )


def score_launch(l: Launch, creator_hist: "CreatorHistory | None" = None) -> float:
    """0-100 heuristic score. Components (documented, no black box):
      +30 buy pressure (buys > sells, scaled by buy share)
      +25 volume (log-scaled, full at >= $1,000 24h volume)
      +20 liquidity (has DEX liquidity >= $1,000). Graduation alone does
             NOT count: F37 / PHASE1 §4.5 show graduation is a top, not a
             buy signal (median graduate dumps -94%), so rewarding it
             contradicted the research. (R1, applied 2026-12-12.)
      +15 safety (mint + freeze authority renounced)
      +10 freshness (< 5 min old)
      +5  creator conviction (portal feed: creator bought SOL at create)
    Mayhem-mode launches get a risk flag (no score change).
    """
    s = 0.0
    total_tx = l.buys + l.sells
    if total_tx > 0:
        buy_share = l.buys / total_tx
        if l.buys > l.sells:
            s += 30 * min(1.0, buy_share * 1.5)
    if l.volume_usd > 0:
        import math
        s += 25 * min(1.0, math.log10(1 + l.volume_usd) / 3.0)  # full at ~$999
    if l.liquidity_usd >= 1000:
        s += 20
    elif l.liquidity_usd > 0:
        s += 10
    if l.mint_authority_renounced is True:
        s += 7.5
    if l.freeze_authority_renounced is True:
        s += 7.5
    if l.mint_authority_renounced is False:
        l.flags.append("mint_authority_active(rug_risk)")
    if l.freeze_authority_renounced is False:
        l.flags.append("freeze_authority_active(rug_risk)")
    if l.age_min <= 5:
        s += 10
    if l.sol_amount > 0:
        s += 5
    if l.mayhem:
        l.flags.append("mayhem_mode(high_risk)")
    # R2: serial-rug creator avoidance (F18-F20, F59). A creator with >=10
    # prior launches and zero graduates is capped far below any hot threshold
    # and flagged AVOID. Fail-open: never crashes scoring, never hides the
    # launch (it still prints to the firehose, just never becomes a candidate).
    if creator_hist is not None:
        try:
            if creator_hist.is_serial_rug(l.creator):
                l.flags.append("serial-rug-creator(AVOID)")
                s = min(s, SERIAL_RUG_SCORE_CAP)
        except Exception:  # noqa: BLE001
            pass
    return round(min(100.0, s), 1)


def passes_filters(l: Launch, max_age_min: float, min_volume_usd: float,
                   min_buys: int) -> bool:
    if l.age_min > max_age_min:
        return False
    if l.volume_usd < min_volume_usd:
        return False
    if l.buys < min_buys:
        return False
    return True


# --------------------------------------------------------------------------
# JSON-RPC + enrichment
# --------------------------------------------------------------------------

class SolanaRPC:
    def __init__(self, url: str, timeout: int = 25, retries: int = 4):
        self.url = url
        self.timeout = timeout
        self.retries = retries

    def call(self, method: str, params: list):
        body = json.dumps({"jsonrpc": "2.0", "id": 1,
                           "method": method, "params": params}).encode()
        last = None
        for i in range(self.retries):
            try:
                req = urllib.request.Request(
                    self.url, data=body, headers={"Content-Type": "application/json"})
                with urllib.request.urlopen(req, timeout=self.timeout) as r:
                    resp = json.loads(r.read())
                if "error" in resp:
                    last = resp["error"]
                    time.sleep(1.0 * (i + 1))
                    continue
                return resp.get("result")
            except urllib.error.HTTPError as e:
                last = e
                if e.code == 429:  # rate limited — back off harder
                    delay = min(2.0 * (2 ** i), 30.0)
                    logger.warning("RPC 429 on %s; backing off %.0fs",
                                   method, delay)
                    time.sleep(delay)
                    continue
                time.sleep(1.0 * (i + 1))
            except Exception as e:  # noqa: BLE001 — network tolerance
                last = e
                time.sleep(1.0 * (i + 1))
        logger.warning("RPC %s failed: %s", method, last)
        return None


def is_pump_mint(mint: object) -> bool:
    """True for canonical pump.fun mints (they all end in 'pump').

    PumpPortal's new-token feed also carries non-pump.fun Solana tokens
    (existing listings, tokenized equities); only 'pump'-suffixed mints
    can be fresh pump.fun launches. Pure function — tested offline.
    """
    return isinstance(mint, str) and mint.endswith("pump")


def looks_like_tokenized_stock(*texts: object) -> bool:
    """True when a name/symbol marks a tokenized stock (xStock family).

    PumpPortal's new-token feed also carries tokenized-equity launches
    (e.g. "NVIDIA xStock"); the memecoin-only mandate excludes them.
    Pure function — tested offline.
    """
    for t in texts:
        if not isinstance(t, str):
            continue
        low = t.lower()
        if "xstock" in low:
            return True
        if re.search(r"\bstock\b", low):
            return True
    return False


def dexscreener_pair(mint: str) -> Optional[dict]:
    """Best-effort DexScreener pair lookup; None when unavailable."""
    try:
        req = urllib.request.Request(
            f"https://api.dexscreener.com/latest/dex/tokens/{mint}",
            headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=15) as r:
            data = json.loads(r.read())
        pairs = data.get("pairs") or []
        if not pairs:
            return None
        # prefer pumpfun/pumpswap pairs, else highest liquidity
        def sort_key(p):
            liq = (p.get("liquidity") or {}).get("usd") or 0
            return (p.get("dexId") in ("pumpfun", "pumpswap"), liq)
        return sorted(pairs, key=sort_key, reverse=True)[0]
    except Exception as e:  # noqa: BLE001
        logger.debug("dexscreener lookup failed for %s: %s", mint[:8], e)
        return None


def enrich(launch: Launch, rpc: SolanaRPC, do_enrich: bool = True,
           max_pair_age_min: float = 15.0,
           holder_rpc: Optional[str] = None) -> Launch:
    """Attach market data + safety flags. Never raises."""
    if not do_enrich:
        return launch
    pair = dexscreener_pair(launch.mint)
    if pair:
        try:
            base = pair.get("baseToken") or {}
            if looks_like_tokenized_stock(launch.name, launch.symbol,
                                          base.get("name"), base.get("symbol")):
                launch.tokenized_stock = True
            created = pair.get("pairCreatedAt")
            if isinstance(created, (int, float)) and created > 0:
                pair_age = (time.time() * 1000.0 - float(created)) / 60000.0
                if pair_age > max_pair_age_min:
                    launch.existing_token = True
                    launch.pair_age_min = round(pair_age, 1)
            launch.price_usd = float(pair.get("priceUsd") or 0) or None
            launch.volume_usd = float((pair.get("volume") or {}).get("h24") or 0)
            txns = pair.get("txns") or {}
            h24 = txns.get("h24") or txns.get("h1") or {}
            launch.buys = int(h24.get("buys") or 0)
            launch.sells = int(h24.get("sells") or 0)
            launch.liquidity_usd = float((pair.get("liquidity") or {}).get("usd") or 0)
            launch.graduated = any(p.get("dexId") == "pumpswap" for p in [pair])
        except (TypeError, ValueError):
            pass
    acct = rpc.call("getAccountInfo", [launch.mint, {"encoding": "base64"}])
    try:
        data_b64 = ((acct or {}).get("value") or {}).get("data", [None])[0]
        if data_b64:
            auth = decode_mint_authorities(data_b64)
            launch.mint_authority_renounced = auth["mint_authority"] is None
            launch.freeze_authority_renounced = auth["freeze_authority"] is None
    except (TypeError, IndexError):
        pass
    # R4 holder capture (best-effort, pump mints only, never raises). Runs
    # against a separate keyless RPC because PublicNode 403s indexed methods.
    if holder_rpc and is_pump_mint(launch.mint):
        try:
            stats = holder_capture.capture_holder_distribution(
                holder_rpc, launch.mint, launch.creator)
            if stats:
                launch.holder_supply = stats.get("supply")
                launch.holder_dev_amount = stats.get("dev_amount")
                launch.holder_dev_share = stats.get("dev_share")
                launch.holder_top10_share = stats.get("top10_share")
                launch.holder_n_top = stats.get("n_top")
        except Exception as e:  # noqa: BLE001 — capture must never break scanning
            logger.debug("holder capture failed for %s: %s",
                         launch.mint[:8], e)
    return launch


def record_holder_snapshot(launch: Launch, phase: str,
                           path: Path | None = None) -> bool:
    """Append one holder-distribution snapshot line to the research JSONL.

    ``phase`` is "initial" (t≈0, at detection) or "reanalysis" (t≈+45 s, after
    first trades land). Capture-only: this file is the dataset for the future
    strict-bar validation of concentration signals — it never feeds scoring.
    Skips (returns False) when no holder data was captured, so the dataset
    stays clean. Fail-open: returns False (and logs) instead of raising.
    """
    if all(getattr(launch, f, None) is None for f in
           ("holder_supply", "holder_dev_share", "holder_top10_share")):
        return False
    path = path if path is not None else HOLDER_SNAPSHOT_FILE
    try:
        rec = {
            "ts": round(time.time(), 3),
            "phase": phase,
            "mint": launch.mint,
            "name": launch.name,
            "symbol": launch.symbol,
            "creator": launch.creator,
            "age_s": round(max(0.0, time.time() - launch.timestamp), 1),
            "score": launch.score,
            "flags": list(launch.flags),
            "supply": launch.holder_supply,
            "dev_amount": launch.holder_dev_amount,
            "dev_share": launch.holder_dev_share,
            "top10_share": launch.holder_top10_share,
            "n_top": launch.holder_n_top,
        }
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec) + "\n")
        return True
    except OSError as e:
        logger.warning("holder snapshot write failed: %s", e)
        return False


# --------------------------------------------------------------------------
# Detection loop
# --------------------------------------------------------------------------

def load_seen(path: Path = SEEN_FILE) -> set:
    try:
        return set(json.loads(path.read_text()))
    except (OSError, ValueError):
        return set()


def save_seen(seen: set, path: Path | None = None) -> None:
    path = path if path is not None else SEEN_FILE
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        keep = list(seen)[-SEEN_CAP:]
        path.write_text(json.dumps(keep))
    except OSError as e:
        logger.warning("could not persist seen set: %s", e)


def scan_once(rpc: SolanaRPC, seen: set, limit: int, max_age_min: float,
              min_volume_usd: float, min_buys: int, do_enrich: bool,
              program: str = PUMP_PROGRAM,
              holder_rpc: Optional[str] = None) -> list[Launch]:
    """One detection cycle. Returns launches that passed filters."""
    sigs = rpc.call("getSignaturesForAddress", [program, {"limit": limit}]) or []
    results: list[Launch] = []
    now = time.time()
    for s in sigs:
        sig = s.get("signature")
        if not sig or sig in seen or s.get("err"):
            continue
        tx = rpc.call("getTransaction",
                      [sig, {"maxSupportedTransactionVersion": 1}])
        seen.add(sig)
        if not tx or (tx.get("meta") or {}).get("err"):
            continue
        for log in (tx.get("meta") or {}).get("logMessages") or []:
            if not log.startswith("Program data: "):
                continue
            try:
                payload = base64.b64decode(log.split(": ", 1)[1])
            except (ValueError, binascii.Error):
                continue
            ev = decode_create_event(payload)
            if not ev:
                continue
            launch = Launch(
                mint=ev["mint"], name=ev["name"], symbol=ev["symbol"],
                uri=ev["uri"], creator=ev["creator"], timestamp=ev["timestamp"],
                signature=sig,
            )
            launch.age_min = round((now - ev["timestamp"]) / 60.0, 1)
            enrich(launch, rpc, do_enrich, holder_rpc=holder_rpc)
            launch.score = score_launch(launch, get_creator_hist())
            record_holder_snapshot(launch, "initial")
            if passes_filters(launch, max_age_min, min_volume_usd, min_buys):
                results.append(launch)
            else:
                logger.debug("filtered out %s (%s)", ev["symbol"], launch.mint[:8])
            break  # one CreateEvent per tx max
    return results


def format_launch(l: Launch) -> str:
    safety = []
    if l.mint_authority_renounced is True:
        safety.append("mint:renounced")
    elif l.mint_authority_renounced is False:
        safety.append("mint:ACTIVE")
    if l.freeze_authority_renounced is True:
        safety.append("freeze:renounced")
    elif l.freeze_authority_renounced is False:
        safety.append("freeze:ACTIVE")
    grad = "GRADUATED" if l.graduated else "bonding"
    if l.existing_token:
        grad += f" EXISTING(~{l.pair_age_min:.0f}m old)" if l.pair_age_min > 0 \
            else " EXISTING"
    portal = ""
    if l.market_cap_sol > 0:
        portal = f" mcap={l.market_cap_sol:.1f}SOL dev={l.sol_amount:.2f}SOL"
    hold = ""
    if l.holder_dev_share is not None:
        hold = f" dev_hold={l.holder_dev_share * 100:.1f}%"
    return (f"[{l.score:5.1f}] {l.symbol:<12} {l.name[:24]:<24} "
            f"age={l.age_min:>6.1f}m price=${l.price_usd or 0:.10f} "
            f"vol24h=${l.volume_usd:,.0f} buys={l.buys} sells={l.sells} "
            f"liq=${l.liquidity_usd:,.0f} {grad} {' '.join(safety) or 'safety:?'}"
            f"{portal}{hold} {l.mint} https://dexscreener.com/solana/{l.mint}")


def record_hot(launch: Launch, line: str, args,
               hot_mints: set | None = None) -> bool:
    """Append to HOT_FILE + Telegram when a launch clears the min-score gate.

    Called at first emit AND after delayed re-analysis (when volume/
    liquidity data has arrived and the score is meaningful). ``hot_mints``
    (optional) dedupes so a launch already recorded is never recorded twice.
    """
    min_score = float(getattr(args, "min_score", 0.0) or 0.0)
    # existing tokens (DEX pair predates detection) stay on the firehose
    # for transparency but are never treated as fresh-launch candidates
    hot = (min_score > 0 and launch.score >= min_score
           and not launch.existing_token)
    if not hot:
        return False
    if hot_mints is not None:
        if launch.mint in hot_mints:
            return False
        hot_mints.add(launch.mint)
    try:
        HOT_FILE.parent.mkdir(parents=True, exist_ok=True)
        with HOT_FILE.open("a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S") + " " + line + "\n")
    except OSError as e:  # noqa: PERF203
        logger.warning("hot-launch record failed: %s", e)
    if args.alert:
        # Activity gate: a launch-time score can clear the bar on freshness +
        # renounced authorities alone, so dead/low-activity launches (1-5 buys,
        # ~$100 volume) would otherwise be pushed to Telegram. Require real
        # trading before alerting; they still land in HOT_FILE for research.
        min_ab = int(getattr(args, "min_alert_buys", 0) or 0)
        min_av = float(getattr(args, "min_alert_volume_usd", 0.0) or 0.0)
        if min_ab > 0 or min_av > 0:
            alive = launch.buys >= min_ab and launch.volume_usd >= min_av
            if not alive:
                logger.info("telegram alert suppressed (dead/low-activity): "
                            "%s buys=%d vol=$%.0f", launch.symbol,
                            launch.buys, launch.volume_usd)
                return True
        try:
            from alerts import TelegramAlerter
            TelegramAlerter().send(line)
        except Exception as e:  # noqa: BLE001
            logger.warning("alert failed: %s", e)
    return True


def emit_launch(launch: Launch, seen: set, args) -> None:
    """Print/JSON/Telegram one scored launch; persist dedupe state.

    ``--min-score`` gates the "worth watching" channel: launches scoring at
    or above it are appended to HOT_FILE and (with --alert) pushed to
    Telegram; everything else still prints to the firehose log but is not
    treated as a candidate.
    """
    if not is_pump_mint(launch.mint):
        logger.debug("skipping non-pump.fun mint %s (%s %s)",
                     launch.mint[:12], launch.name, launch.symbol)
        save_seen(seen)
        return
    if launch.tokenized_stock:
        logger.info("skipping tokenized-stock launch %s (%s %s)",
                    launch.mint[:12], launch.name, launch.symbol)
        save_seen(seen)
        return
    line = format_launch(launch)
    if args.json:
        print(json.dumps(launch.__dict__), flush=True)
    else:
        print(line, flush=True)
    record_hot(launch, line, args)
    save_seen(seen)


async def portal_stream(args, rpc: SolanaRPC, seen: set) -> None:
    """PumpPortal WebSocket runner (primary detection source).

    Push-based new-token events; auto-reconnects with exponential backoff
    (1 s → 60 s cap) and resubscribes. Enrichment runs in a worker thread
    so the socket keeps draining. Each launch is emitted immediately
    (sniper latency) and, when --reanalyze-sec > 0, re-enriched and
    re-emitted once after that delay so DEX data (volume/buys/liquidity/
    authorities — DexScreener needs ~30 s to index a brand-new pair)
    lands in the report. Never raises — the loop lives until --duration
    elapses or the process is interrupted.
    """
    import websockets  # deferred: only needed in portal mode

    deadline = time.time() + args.duration if args.duration > 0 else None
    backoff = 1.0
    pending: list = []  # (launch, recheck_at) awaiting delayed re-analysis
    hot_mints: set = set()  # mints already recorded as hot candidates
    while True:
        if deadline and time.time() >= deadline:
            return
        try:
            async with websockets.connect(
                    args.portal_url, open_timeout=15,
                    ping_interval=20, ping_timeout=30) as ws:
                await ws.send(json.dumps({"method": "subscribeNewToken"}))
                logger.info("pump.fun launch scanner: streaming %s "
                            "(pumpPortal WS, program %s…)",
                            args.portal_url, PUMP_PROGRAM[:8])
                backoff = 1.0
                while True:
                    now = time.time()
                    if deadline and now >= deadline:
                        return
                    # delayed re-analysis of already-emitted launches
                    if pending and now >= pending[0][1]:
                        due = [p for p in pending if now >= p[1]]
                        pending = [p for p in pending if now < p[1]]
                        for launch, _ in due:
                            try:
                                await asyncio.to_thread(
                                    enrich, launch, rpc, True,
                                    float(getattr(args, "max_pair_age_min", 15.0)),
                                    getattr(args, "holder_rpc", None))
                            except Exception as e:  # noqa: BLE001
                                logger.debug("re-enrich failed: %s", e)
                            launch.score = score_launch(launch, get_creator_hist())
                            record_holder_snapshot(launch, "reanalysis")
                            if args.json:
                                upd = dict(launch.__dict__)
                                upd["update"] = True
                                print(json.dumps(upd), flush=True)
                                upd_line = format_launch(launch)
                            else:
                                upd_line = f"[update] {format_launch(launch)}"
                                print(upd_line, flush=True)
                            # re-analyzed score is the meaningful one — gate it
                            record_hot(launch, upd_line, args, hot_mints)
                    wait = 30.0
                    if deadline:
                        wait = max(1.0, min(30.0, deadline - now))
                    try:
                        raw = await asyncio.wait_for(ws.recv(), timeout=wait)
                    except asyncio.TimeoutError:
                        continue  # silent server — keep connection alive
                    try:
                        msg = json.loads(raw)
                    except ValueError:
                        continue
                    launch = portal_event_to_launch(msg)
                    if not launch or launch.mint in seen:
                        continue
                    seen.add(launch.mint)
                    if args.enrich:
                        await asyncio.to_thread(
                            enrich, launch, rpc, True,
                            float(getattr(args, "max_pair_age_min", 15.0)),
                            getattr(args, "holder_rpc", None))
                    launch.score = score_launch(launch, get_creator_hist())
                    record_holder_snapshot(launch, "initial")
                    if not passes_filters(launch, args.max_age_min,
                                          args.min_volume_usd, args.min_buys):
                        logger.debug("filtered out %s (%s)",
                                     launch.symbol, launch.mint[:8])
                        continue
                    await asyncio.to_thread(emit_launch, launch, seen, args)
                    if args.reanalyze_sec > 0:
                        pending.append((launch, time.time() + args.reanalyze_sec))
        except KeyboardInterrupt:
            raise
        except Exception as e:  # noqa: BLE001 — keep the stream alive
            logger.warning("portal WS error (%s: %s); reconnecting in %.0fs",
                           type(e).__name__, e, backoff)
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, 60.0)
            if deadline and time.time() >= deadline:
                return


def run_poll_loop(args) -> None:
    """Degraded fallback: poll the program signature feed (--source rpc).

    Coverage is partial by nature (the feed runs ~120 sigs/s, mostly bot
    traffic); kept for environments where outbound WebSocket is blocked.
    """
    rpc = SolanaRPC(args.rpc)
    seen = load_seen()
    logger.info("pump.fun launch scanner: polling %s every %ss (program %s…)",
                args.rpc, args.poll_interval, PUMP_PROGRAM[:8])
    deadline = time.time() + args.duration if args.duration > 0 else None
    while True:
        try:
            launches = scan_once(rpc, seen, args.limit, args.max_age_min,
                                 args.min_volume_usd, args.min_buys,
                                 args.enrich,
                                 holder_rpc=getattr(args, "holder_rpc", None))
            if launches:
                save_seen(seen)
                for l in sorted(launches, key=lambda x: -x.score):
                    emit_launch(l, seen, args)
            else:
                save_seen(seen)
                logger.debug("no qualifying launches this cycle")
        except KeyboardInterrupt:
            raise
        except Exception as e:  # noqa: BLE001 — keep the loop alive
            logger.warning("scan cycle error (continuing): %s", e)
        if deadline and time.time() >= deadline:
            break
        time.sleep(args.poll_interval)


def run_loop(args) -> None:
    seen = load_seen()
    rpc = SolanaRPC(args.rpc)
    if args.source == "portal":
        asyncio.run(portal_stream(args, rpc, seen))
    else:
        run_poll_loop(args)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(
        description="Detect + analyze fresh pump.fun launches (read-only, no orders)")
    p.add_argument("--rpc", default=DEFAULT_RPC,
                   help="Solana JSON-RPC URL (default: PublicNode; used for "
                        "enrichment, and as the feed in --source rpc mode)")
    p.add_argument("--holder-rpc", default=DEFAULT_HOLDER_RPC,
                   help="keyless RPC for holder-distribution capture "
                        "(getTokenSupply/getTokenAccountsByOwner/"
                        "getTokenLargestAccounts — indexed methods the default "
                        "RPC 403s since 2026-12-12)")
    p.add_argument("--max-pair-age-min", type=float, default=15.0,
                   help="DEX pairs older than this (minutes) mark the launch "
                        "EXISTING — firehose only, never a fresh-launch "
                        "candidate (default: 15)")
    p.add_argument("--source", choices=("portal", "rpc"), default="portal",
                   help="detection source: portal = PumpPortal WebSocket push "
                        "feed (default, real-time); rpc = poll the program "
                        "signature feed (degraded fallback, partial coverage)")
    p.add_argument("--portal-url", default=PORTAL_WS_URL,
                   help="PumpPortal WebSocket URL (portal source only)")
    p.add_argument("--reanalyze-sec", type=float, default=45.0,
                   help="re-enrich + re-report each launch after this many "
                        "seconds so DEX data lands (0 = disable; portal only)")
    p.add_argument("--poll-interval", type=float, default=8.0,
                   help="seconds between signature polls (rpc source only)")
    p.add_argument("--limit", type=int, default=10,
                   help="signatures per poll (default 10; keeps free-RPC "
                        "load low — pump.fun averages ~6 launches/min)")
    p.add_argument("--max-age-min", type=float, default=30.0,
                   help="only report launches younger than this (default 30)")
    p.add_argument("--min-volume-usd", type=float, default=0.0,
                   help="minimum 24h volume USD filter (default 0 = off)")
    p.add_argument("--min-buys", type=int, default=0,
                   help="minimum buy count filter (default 0 = off)")
    p.add_argument("--no-enrich", dest="enrich", action="store_false",
                   help="skip DexScreener/mint-authority enrichment")
    p.add_argument("--alert", action="store_true",
                   help="send qualifying launches to Telegram (alerts.py config)")
    p.add_argument("--min-score", type=float, default=0.0,
                   help="only record/alert launches scoring >= this (0 = every "
                        "launch); 70 = real buy pressure + volume + renounced "
                        "authorities — the 'worth watching' bar")
    p.add_argument("--min-alert-buys", type=int, default=0,
                   help="Telegram alert additionally requires >= this many buys "
                        "(0 = off). Filters dead/low-activity launches that clear "
                        "the score on freshness+renounced alone")
    p.add_argument("--min-alert-volume-usd", type=float, default=0.0,
                   help="Telegram alert additionally requires >= this 24h volume "
                        "USD (0 = off). Filters dead/low-activity launches")
    p.add_argument("--json", action="store_true", help="JSON output lines")
    p.add_argument("--duration", type=float, default=0.0,
                   help="run for N seconds then exit (default 0 = run forever)")
    p.add_argument("--loop", action="store_true",
                   help="explicit always-on mode (same as default; kept for symmetry)")
    args = p.parse_args(argv)
    from config import load_env_file  # load .env (Telegram creds) before alerts
    load_env_file()
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s")
    run_loop(args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())