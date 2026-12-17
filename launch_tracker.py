#!/usr/bin/env python3
"""launch_tracker.py — launch-window (first 30 min) pattern tracker for pump.fun.

Tracks every fresh pump.fun launch through its bonding-curve phase by polling
the on-chain BondingCurve account reserves via free JSON-RPC, records the
price / SOL-raised / graduation-progress trajectory of every launch, detects
launch-window patterns, and writes them for research. Read-only: never places orders.

Why bonding-curve polling (not DexScreener):
  Pre-graduation pump.fun tokens live on the bonding curve, NOT a DEX —
  DexScreener does not index them until graduation (verified 2026-12-06:
  11/11 newest mints unindexed while still on the curve). PumpPortal's
  real-time trade feed (subscribeTokenTrade) is paid (0.01 SOL / 10k events,
  needs API key + funded wallet). Reading the BondingCurve account reserves
  via RPC is free and captures the ENTIRE first-30-minutes window, which is
  exactly the "near launch" timeframe under study.

BondingCurve account layout (pump.fun program 6EF8…BEwF6P, discriminator
17b7f83760d8ac60), decoded from live mainnet data 2026-12-06:

    u64  virtual_token_reserves   (token base units, 6 decimals)
    u64  virtual_sol_reserves     (lamports)
    u64  real_token_reserves      (token base units)
    u64  real_sol_reserves        (lamports)
    u64  token_total_supply       (1e15 = 1B tokens @ 6 decimals)
    bool complete                 (bonding curve finished → graduation)

Market cap (exact, T35 recalibration 2026-12-17):
    mcap_sol = (real_sol + 30)² / 32.19
  pump.fun's bonding curve is a constant-product on VIRTUAL reserves:
  (real_sol + 30) × virtual_token = 32.19 × total_supply, with
  virtual_token = total_supply × (1.2799 − progress). Verified on-chain
  2026-12-17 across 6 live accounts (v_sol − real_sol = 30.0000 exactly;
  invariant holds to 4 digits) and against PumpPortal's marketCapSol field
  (5+ digit agreement, e.g. TAC create: 47.4029 = (9.0628+30)²/32.19).
  The superseded proxy r_sol × supply / r_tok diverged as r_tok → 0 near
  curve completion and inflated ~14× (TAC read 5,197 SOL at progress
  0.985; curve-peak ≈369 SOL, DEX post-migration high ≈531). Raw reserves
  are still logged on every snapshot.

Data sources:
  PumpPortal WebSocket subscribeNewToken (free) — launch detection + the
  bonding-curve account address (bondingCurveKey). subscribeMigration
  (free) — best-effort graduation cross-check. Solana JSON-RPC
  getMultipleAccounts (free, batched ≤10/call) — reserve polling.

Data-quality guards (T31, 2026-12-10 — see research/capture_infrastructure.md):
  - progress starts at ~0.2069 for EVERY pump.fun token: the bonding curve is
    created with real_token = 79.31% of supply (verified on-chain 2026-12-10:
    r_tok = 793.1e12, r_sol ≈ 0, v_sol − r_sol = 30 SOL). True curve-sold
    fraction = (progress − 0.2069) / 0.7931.
  - static_curve: progress unchanged ≥ STATIC_QUIET_SEC with < DEAD_SOL raised
    ⇒ dead-on-arrival curve (1,831/5,148 mints in the 2026-12-06→09 window).
  - below_baseline: progress < ~0.2049 ⇒ anomalous account state (350 mints
    persistently below; mechanism unknown — advisory marker only).
  - created_onchain_ts / contact_delay_sec (outcomes): oldest-signature
    blockTime (true creation) vs WS receipt — quantifies PumpPortal feed lag
    (graduates were contacted at progress ~0.907 despite age_sec ≈ 0).
  - Graceful SIGINT/SIGTERM shutdown resolves open tracks (killed runs
    previously lost outcomes: 535 trajectory mints absent from outcomes).

Outputs (data/, gitignored):
  launch_trajectories.jsonl — one row per (launch, poll) snapshot
  launch_outcomes.jsonl     — one row per resolved launch (graduated or 30 min)
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import json
import logging
import re
import signal
import struct
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

logger = logging.getLogger("launch_tracker")

# --------------------------------------------------------------------------
# Constants
# --------------------------------------------------------------------------

PUMP_PROGRAM = "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P"
DEFAULT_RPC = "https://solana-rpc.publicnode.com"
FALLBACK_RPC = "https://api.mainnet-beta.solana.com"
PORTAL_WS_URL = "wss://pumpportal.fun/api/data"
BONDING_DISCRIMINATOR = bytes.fromhex("17b7f83760d8ac60")

DATA_DIR = Path("data")
TRAJ_FILE = DATA_DIR / "launch_trajectories.jsonl"
OUTCOME_FILE = DATA_DIR / "launch_outcomes.jsonl"

LAMPORTS_PER_SOL = 1e9
TOKEN_DECIMALS = 1e6          # pump.fun mints use 6 decimals
MAX_ACCOUNTS_PER_CALL = 10   # publicnode rejects getMultipleAccounts batches >10 (HTTP 403); verified live 2026-12-09. mainnet-beta fallback accepts >=100.

# Launch-window pattern thresholds (tunable; documented, no black box)
PUMP_PCT = 20.0       # mcap +20% over launch  → "pump"
DUMP_PCT = 15.0       # mcap −15% from peak    → "dump"
DEAD_QUIET_SEC = 240.0  # quiet for 4 min → eligible for "dead"
ACTIVE_SOL = 2.0      # ≥2 SOL raised ⇒ real trading ⇒ mcap proxy reliable
DEAD_SOL = 1.0        # <1 SOL raised ⇒ no meaningful buying
STRONG_SOL = 10.0     # ≥10 SOL raised ⇒ strong buy pressure
# Graduation sanity floor. Buying out the bonding curve needs ~85 SOL on
# pump.fun (full buyout from the creation state = 85.01 SOL -> mcap 410.9),
# so a `complete=true` / account-gone signal with negligible reserves means
# the tracker never observed the curve fill. T34 (2026-12-10, on-chain probes
# via mainnet-beta): for the 48 mints frozen at progress=1.00 this is an
# INSTANT GRADUATION — the curve was bought out within seconds of creation and
# migrated before the first poll, so the tracker only ever reads the
# post-migration state (complete=true, reserves drained, MSR=0). The earlier
# "wrong/stale bondingCurveKey or closed/reused account" hypothesis is
# REFUTED for this cohort: the mints, curves and migrations are all real
# on-chain (Token-2022, authorities renounced, 1000+ sigs each). The guard
# still does its job — it separates observed graduates (MSR >= floor) from
# missed instant graduates (MSR ~ 0). Observed 2026-12-06: four mints decoded
# complete=true at 0.00-0.03 SOL raised. Guard both graduation paths.
MIN_GRADUATION_SOL = 10.0

# --- T31 data-quality constants (verified on-chain 2026-12-10) ---
# Creation-state progress: the pump.fun curve is seeded with real_token =
# 793.1e12 (79.31% of the 1e15 supply) and real_sol ≈ 0, so `progress`
# starts at 0.2069 for every token, not 0. Two independent frozen mints
# (FBg85…, Cspaibq…) decode to exactly this state on-chain.
BASELINE_PROGRESS = 0.2069
# T35 curve constants (2026-12-17, on-chain verified across 6 live accounts):
#   v_sol_reserves == real_sol + 30 SOL exactly; the curve is constant-product
#   on virtual reserves: (real_sol + 30) × v_tok = 32.19 × supply, with
#   v_tok = supply × (1.2799 − progress). Marginal price ⇒ mcap formula below.
VIRTUAL_SOL_OFFSET = 30.0
CURVE_K = 32.19
BELOW_BASELINE_EPS = 0.002    # advisory flag margin (flag below 0.2049)
STATIC_QUIET_SEC = 240.0      # progress unchanged this long + < DEAD_SOL
                              # ⇒ dead-on-arrival (static_curve) flag
ONCHAIN_LOOKUP_PER_POLL = 5   # rate limit for creation-time RPC lookups
ONCHAIN_LOOKUP_ATTEMPTS = 3   # give up after this many failed attempts


def _is_pump_mint(mint: object) -> bool:
    return isinstance(mint, str) and mint.endswith("pump")


def _looks_like_stock(*texts: object) -> bool:
    """Memecoin-only mandate: exclude tokenized-equity (xStock) launches."""
    for t in texts:
        if not isinstance(t, str):
            continue
        low = t.lower()
        if "xstock" in low or re.search(r"\bstock\b", low):
            return True
    return False


# --------------------------------------------------------------------------
# Pure, offline-testable decoding + metrics
# --------------------------------------------------------------------------

def decode_bonding_curve(raw: Optional[bytes]) -> Optional[dict]:
    """Decode a pump.fun BondingCurve account. Returns None if not one.

    Pure function — tested offline against a live-account byte sample.
    """
    if not raw or len(raw) < 8 + 40:
        return None
    if raw[:8] != BONDING_DISCRIMINATOR:
        return None
    v_tok, v_sol, r_tok, r_sol, supply = struct.unpack("<5Q", raw[8:48])
    complete = bool(raw[48]) if len(raw) > 48 else False
    return {
        "virtual_token": v_tok,
        "virtual_sol": v_sol,
        "real_token": r_tok,
        "real_sol": r_sol,
        "total_supply": supply,
        "complete": complete,
    }


def curve_metrics(bc: dict) -> dict:
    """Derive launch-window metrics from raw reserves. Pure — tested offline.

    mcap_sol is the EXACT marginal market cap (T35, 2026-12-17):
    (real_sol + 30)² / 32.19 — see module docstring for the curve invariant.
    sol_raised and complete are exact.
    """
    r_sol = bc["real_sol"] / LAMPORTS_PER_SOL
    r_tok = bc["real_token"] / TOKEN_DECIMALS
    supply_tok = bc["total_supply"] / TOKEN_DECIMALS
    if supply_tok > 0:
        mcap_sol = (r_sol + VIRTUAL_SOL_OFFSET) ** 2 / CURVE_K
    else:
        mcap_sol = 0.0
    # real_token treated as tokens still on the curve; progress = sold share.
    tokens_sold = max(0.0, supply_tok - r_tok)
    progress = (tokens_sold / supply_tok) if supply_tok > 0 else 0.0
    return {
        "sol_raised": r_sol,
        "mcap_sol": mcap_sol,
        "tokens_sold": tokens_sold,
        "progress": progress,
        "complete": bc["complete"],
    }


# --------------------------------------------------------------------------
# Tracking state
# --------------------------------------------------------------------------

@dataclass
class LaunchTrack:
    mint: str
    name: str
    symbol: str
    creator: str
    created_at: float
    bonding_key: str
    initial_mcap: float = 0.0     # PumpPortal marketCapSol at create
    initial_buy: float = 0.0
    sol_amount: float = 0.0
    n_snapshots: int = 0          # polls captured (trajectory lives in the file)
    peak_mcap: float = 0.0
    trough_after_peak: float = 0.0
    last_mcap: float = 0.0
    max_sol_raised: float = 0.0
    last_sol_raised: float = 0.0
    last_inflow_ts: float = 0.0
    had_data: bool = False
    graduated: bool = False
    ts_graduated: Optional[float] = None
    migration_seen: bool = False   # subscribeMigration fired (hint, not proof)
    ts_migration: Optional[float] = None
    resolved: bool = False
    patterns: list = field(default_factory=list)
    # --- T31 fields ---
    created_onchain: Optional[float] = None   # oldest-sig blockTime (true creation)
    onchain_exact: bool = False               # False if the sig page saturated
    static_progress: Optional[float] = None   # frozen progress (static_curve)
    _last_progress: Optional[float] = None
    _progress_change_ts: Optional[float] = None
    _onchain_attempts: int = 0

    def flag(self, tag: str) -> None:
        if tag not in self.patterns:
            self.patterns.append(tag)


# --------------------------------------------------------------------------
# JSON-RPC (batched bonding-curve reads)
# --------------------------------------------------------------------------

def _rpc_call(url: str, method: str, params: list,
              timeout: int = 25, retries: int = 3):
    import urllib.request
    import urllib.error
    body = json.dumps({"jsonrpc": "2.0", "id": 1,
                       "method": method, "params": params}).encode()
    last = None
    for i in range(retries):
        try:
            req = urllib.request.Request(
                url, data=body, headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                resp = json.loads(r.read())
            if "error" in resp:
                last = resp["error"]
                time.sleep(1.0 * (i + 1))
                continue
            return resp.get("result")
        except urllib.error.HTTPError as e:
            last = e
            if e.code in (429, 403):
                # rate-limited / temporarily banned — back off like 429
                time.sleep(min(2.0 * (2 ** i), 30.0))
                continue
            time.sleep(1.0 * (i + 1))
        except Exception as e:  # noqa: BLE001 — network tolerance
            last = e
            time.sleep(1.0 * (i + 1))
    logger.warning("RPC %s failed: %s", method, last)
    return None


def _decode_account_data(val: object) -> Optional[bytes]:
    if not isinstance(val, dict):
        return None
    data = val.get("data")
    if isinstance(data, list) and data:
        payload = data[0]
    elif isinstance(data, str):
        payload = data
    else:
        return None
    try:
        return base64.b64decode(payload)
    except Exception:  # noqa: BLE001
        return None


def read_bonding_curves(rpc_url: str,
                        keys: list[str]) -> dict[str, Optional[dict]]:
    """Batch-read bonding-curve accounts. Returns key → decoded dict (or None).

    Chunks into getMultipleAccounts calls of ≤MAX_ACCOUNTS_PER_CALL addresses
    (publicnode rejects larger batches; see constant). Never raises.
    """
    out: dict[str, Optional[dict]] = {}
    for i in range(0, len(keys), MAX_ACCOUNTS_PER_CALL):
        chunk = keys[i:i + MAX_ACCOUNTS_PER_CALL]
        res = _rpc_call(rpc_url, "getMultipleAccounts",
                        [chunk, {"encoding": "base64"}])
        if res is None and rpc_url != FALLBACK_RPC:
            # primary endpoint failed (rate-limit/ban) — try the fallback
            res = _rpc_call(FALLBACK_RPC, "getMultipleAccounts",
                            [chunk, {"encoding": "base64"}])
        values = (res or {}).get("value") or []
        for key, val in zip(chunk, values):
            raw = _decode_account_data(val)
            out[key] = decode_bonding_curve(raw) if raw else None
    return out


# --------------------------------------------------------------------------
# True on-chain creation time (T31)
# --------------------------------------------------------------------------

def _fetch_creation_time(rpc_url: str, t: LaunchTrack) -> None:
    """Best-effort: oldest-signature blockTime = true on-chain creation time.

    age_sec in trajectories is tracker-relative (WS receipt). The oldest
    signature's blockTime bounds the true creation; contact_delay =
    WS receipt − on-chain creation quantifies PumpPortal feed lag. Never
    raises; rate-limited by the caller (ONCHAIN_LOOKUP_PER_POLL).
    """
    t._onchain_attempts += 1
    params = [t.mint, {"limit": 1000}]
    res = _rpc_call(rpc_url, "getSignaturesForAddress", params)
    if res is None and rpc_url != FALLBACK_RPC:
        res = _rpc_call(FALLBACK_RPC, "getSignaturesForAddress", params)
    if not isinstance(res, list) or not res:
        return
    oldest = None
    for s in reversed(res):          # newest-first → oldest last
        if isinstance(s, dict) and s.get("blockTime") is not None:
            oldest = float(s["blockTime"])
            break
    if oldest is not None:
        t.created_onchain = oldest
        t.onchain_exact = len(res) < 1000   # saturated page ⇒ approximate


# --------------------------------------------------------------------------
# Output writers (append-only JSONL; never raise)
# --------------------------------------------------------------------------

def _append_jsonl(path: Path, rows: list[dict]) -> None:
    if not rows:
        return
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as f:
            for row in rows:
                f.write(json.dumps(row) + "\n")
    except Exception as e:  # noqa: BLE001
        logger.warning("failed to write %s: %s", path, e)


# --------------------------------------------------------------------------
# Per-poll processing + pattern detection
# --------------------------------------------------------------------------

def poll_once(rpc_url: str, tracks: dict[str, LaunchTrack],
              args, now: float) -> int:
    """Poll all active tracks; append snapshots; detect patterns. Returns count."""
    # T31: rate-limited true-creation-time lookups (runs in the poll thread,
    # so these blocking RPC calls don't stall the WebSocket stream).
    pending = [t for t in tracks.values()
               if not t.resolved and t.created_onchain is None
               and t._onchain_attempts < ONCHAIN_LOOKUP_ATTEMPTS]
    for t in pending[:ONCHAIN_LOOKUP_PER_POLL]:
        try:
            _fetch_creation_time(rpc_url, t)
        except Exception as e:  # noqa: BLE001 — best-effort
            logger.debug("creation-time lookup failed for %s: %s",
                         t.mint[:8], e)

    active = [(m, t) for m, t in tracks.items()
              if not t.resolved and t.bonding_key]
    if not active:
        return 0
    keys = [t.bonding_key for _, t in active]
    curves = read_bonding_curves(rpc_url, keys)

    traj_rows: list[dict] = []
    for (mint, t), key in zip(active, keys):
        if key not in curves:
            # RPC failed for this batch (e.g. rate-limit) — infer nothing.
            # Previously this was conflated with "account gone" and wrongly
            # marked every tracked launch graduated on a single 403.
            continue
        bc = curves[key]
        if bc is None:
            # RPC succeeded but the account is absent ⇒ curve closed. Usually a
            # real graduation/migration, but sanity-guard it: a genuine graduation
            # raised tens of SOL, so an account-gone with negligible reserves is
            # an anomalous/closed account, not a graduation (see MIN_GRADUATION_SOL).
            if t.had_data and not t.graduated:
                if t.max_sol_raised >= MIN_GRADUATION_SOL:
                    t.graduated = True
                    t.ts_graduated = now
                    t.flag("graduated")
                else:
                    t.flag("anomalous_account_gone")
            continue

        met = curve_metrics(bc)
        mcap = met["mcap_sol"]
        sol = met["sol_raised"]

        if mcap > t.peak_mcap:
            t.peak_mcap = mcap
        if t.peak_mcap > 0 and mcap < t.peak_mcap:
            t.trough_after_peak = min(t.trough_after_peak or mcap, mcap)
        t.max_sol_raised = max(t.max_sol_raised, sol)
        if sol > t.last_sol_raised + 1e-9:
            t.last_inflow_ts = now
        t.last_sol_raised = sol
        t.had_data = True

        # --- T31 data-quality guards ---
        prog = met["progress"]
        if t._last_progress is None or abs(prog - t._last_progress) >= 1e-9:
            t._last_progress = prog
            t._progress_change_ts = now
        elif (t._progress_change_ts is not None
              and now - t._progress_change_ts >= STATIC_QUIET_SEC
              and t.max_sol_raised < DEAD_SOL and not bc["complete"]
              and t.static_progress is None):
            t.static_progress = prog
            t.flag("static_curve")
        if prog < BASELINE_PROGRESS - BELOW_BASELINE_EPS:
            t.flag("below_baseline")

        t.last_mcap = mcap
        t.n_snapshots += 1
        traj_rows.append({
            "ts": round(now, 1), "mint": mint, "symbol": t.symbol,
            "age_sec": round(now - t.created_at, 1),
            "mcap_sol": round(mcap, 4), "sol_raised": round(sol, 4),
            "progress": round(met["progress"], 4),
            "complete": bc["complete"],
        })

        # --- launch-window pattern detection ---
        # The mcap proxy is only reliable when the token has real trading;
        # low-activity tokens are judged on the unambiguous sol_raised signal.
        if t.max_sol_raised >= ACTIVE_SOL:
            base = t.initial_mcap or mcap
            if base > 0:
                chg = (mcap / base - 1.0) * 100.0
                if chg >= PUMP_PCT:
                    t.flag(f"pump(+{chg:.0f}%)")
            if t.peak_mcap > 0:
                retrace = (mcap / t.peak_mcap - 1.0) * 100.0
                if retrace <= -DUMP_PCT:
                    t.flag(f"dump({retrace:.0f}%)")
        if t.max_sol_raised >= STRONG_SOL:
            t.flag("strong_buying")
        if bc["complete"] and not t.graduated:
            if t.max_sol_raised >= MIN_GRADUATION_SOL:
                t.graduated = True
                t.ts_graduated = now
                t.flag("graduated")
            else:
                # complete=true but negligible reserves ⇒ anomalous account,
                # not a graduation (see MIN_GRADUATION_SOL). Record for review.
                t.flag("anomalous_complete")
        if (now - t.created_at >= DEAD_QUIET_SEC
                and t.max_sol_raised < DEAD_SOL):
            t.flag("dead(no_buying)")

    _append_jsonl(TRAJ_FILE, traj_rows)
    return len(traj_rows)


def resolve_track(t: LaunchTrack, args, now: float) -> dict:
    """Build the outcome row for a resolved launch (graduated or timed out)."""
    final_mcap = t.last_mcap
    final_sol = t.last_sol_raised
    active = t.max_sol_raised >= ACTIVE_SOL
    base = t.initial_mcap or t.peak_mcap or 1.0
    return {
        "mint": t.mint, "name": t.name, "symbol": t.symbol,
        "creator": t.creator, "created_at": round(t.created_at, 1),
        "age_sec": round(now - t.created_at, 1),
        "graduated": t.graduated,
        "time_to_graduate_sec": (round(t.ts_graduated - t.created_at, 1)
                                 if t.ts_graduated else None),
        "initial_mcap_sol": round(t.initial_mcap, 4),
        "peak_mcap_sol": round(t.peak_mcap, 4),
        "final_mcap_sol": round(final_mcap, 4),
        "max_sol_raised": round(t.max_sol_raised, 4),
        "final_sol_raised": round(final_sol, 4),
        "pct_from_launch": round((final_mcap / base - 1.0) * 100.0, 2)
        if (active and base) else None,
        "retrace_from_peak_pct": round((final_mcap / t.peak_mcap - 1.0) * 100.0, 2)
        if (active and t.peak_mcap) else None,
        "n_snapshots": t.n_snapshots,
        "patterns": t.patterns,
        # T31 fields (additive; None on pre-T31 rows)
        "created_onchain_ts": (round(t.created_onchain, 1)
                               if t.created_onchain else None),
        "contact_delay_sec": (round(t.created_at - t.created_onchain, 1)
                              if t.created_onchain else None),
        "static_progress": t.static_progress,
    }


def resolve_timeouts(tracks: dict[str, LaunchTrack], args, now: float) -> None:
    """Resolve graduated / aged-out tracks; write outcomes; free memory."""
    rows: list[dict] = []
    for mint in list(tracks.keys()):
        t = tracks[mint]
        if t.resolved:
            continue
        age = now - t.created_at
        if t.graduated or age >= args.window_min * 60.0:
            rows.append(resolve_track(t, args, now))
            t.resolved = True
            del tracks[mint]
    _append_jsonl(OUTCOME_FILE, rows)
    if rows:
        logger.info("resolved %d launch(s); %d still tracking",
                    len(rows), len(tracks))


def _resolve_all_open(tracks: dict[str, LaunchTrack], args, now: float) -> int:
    """Resolve every open track and write outcomes (graceful shutdown).

    T31: previously a killed run (SIGTERM without a handler) lost every open
    track's outcome — 535 trajectory mints are absent from outcomes because
    of exactly this. Used by main()'s finally block on every exit path.
    """
    rows = [resolve_track(t, args, now)
            for t in tracks.values() if not t.resolved]
    if rows:
        _append_jsonl(OUTCOME_FILE, rows)
    for t in tracks.values():
        t.resolved = True
    return len(rows)


# --------------------------------------------------------------------------
# PumpPortal WebSocket stream
# --------------------------------------------------------------------------

def handle_new_token(msg: object, tracks: dict[str, LaunchTrack], args) -> bool:
    """Map a subscribeNewToken message to a tracked launch. Pure-ish — tested."""
    if not isinstance(msg, dict):
        return False
    if msg.get("txType") not in (None, "create"):
        return False
    mint = msg.get("mint")
    if not isinstance(mint, str) or not mint.endswith("pump"):
        return False
    name = str(msg.get("name") or "?")
    symbol = str(msg.get("symbol") or "?")
    if _looks_like_stock(name, symbol):
        return False
    if mint in tracks:
        return False
    if len(tracks) >= args.max_tracks:
        logger.warning("track cap %d reached; skipping %s",
                       args.max_tracks, mint[:8])
        return False
    key = msg.get("bondingCurveKey")
    if not isinstance(key, str) or not key:
        return False  # cannot track without the bonding-curve account

    def _num(k: str) -> float:
        try:
            return float(msg.get(k) or 0.0)
        except (TypeError, ValueError):
            return 0.0

    tracks[mint] = LaunchTrack(
        mint=mint, name=name, symbol=symbol,
        creator=str(msg.get("traderPublicKey") or ""),
        created_at=time.time(), bonding_key=key,
        initial_mcap=_num("marketCapSol"), initial_buy=_num("initialBuy"),
        sol_amount=_num("solAmount"),
    )
    return True


def handle_migration(msg: object, tracks: dict[str, LaunchTrack]) -> bool:
    """Record a subscribeMigration event as a graduation HINT, not proof.

    PumpPortal's migration feed fires spuriously: COMB was flagged
    'graduated' 0.9 s after create with 11.7 SOL raised and a ~$1.7k mcap,
    yet DexScreener showed no graduated pool (still on the bonding curve).
    So a migration event alone never sets graduated — it only records
    migration_seen + a 'migration_event' flag. Graduation is confirmed only
    by the bonding curve itself (complete=true or account gone) in poll_once.
    Tested.
    """
    if not isinstance(msg, dict):
        return False
    mint = msg.get("mint") or msg.get("baseMint") or msg.get("tokenMint")
    if isinstance(mint, str) and mint in tracks:
        t = tracks[mint]
        if not t.migration_seen:
            t.migration_seen = True
            t.ts_migration = time.time()
            t.flag("migration_event")
        return True
    return False


def handle_msg(msg: object, tracks: dict[str, LaunchTrack], args) -> None:
    # subscribeNewToken and subscribeMigration share the socket; dispatch by
    # shape: creation events carry txType/mint+bondingCurveKey, migrations
    # carry a mint without txType=create.
    if isinstance(msg, dict) and msg.get("txType") in (None, "create") \
            and msg.get("bondingCurveKey"):
        handle_new_token(msg, tracks, args)
    elif isinstance(msg, dict):
        handle_migration(msg, tracks)


async def stream(args, tracks: dict[str, LaunchTrack],
                 stop_flag: Optional[dict] = None) -> None:
    """PumpPortal stream + periodic bonding-curve polling. Never raises.

    stop_flag: {"stop": True} — set by main()'s SIGINT/SIGTERM handler; the
    loop exits within ~1 s so main() can resolve open tracks (T31).
    """
    import websockets  # deferred

    backoff = 1.0
    last_poll = 0.0
    while True:
        if stop_flag and stop_flag.get("stop"):
            return
        try:
            async with websockets.connect(
                    args.portal_url, open_timeout=15,
                    ping_interval=20, ping_timeout=30) as ws:
                await ws.send(json.dumps({"method": "subscribeNewToken"}))
                await ws.send(json.dumps({"method": "subscribeMigration"}))
                logger.info("launch tracker: streaming %s (program %s…)",
                            args.portal_url, PUMP_PROGRAM[:8])
                backoff = 1.0
                while True:
                    if stop_flag and stop_flag.get("stop"):
                        return
                    now = time.time()
                    if now - last_poll >= args.poll_sec:
                        try:
                            n = await asyncio.to_thread(
                                poll_once, args.rpc, tracks, args, now)
                            if n:
                                logger.debug("polled %d snapshot(s)", n)
                        except Exception as e:  # noqa: BLE001
                            logger.warning("poll error: %s", e)
                        resolve_timeouts(tracks, args, now)
                        last_poll = now
                    try:
                        raw = await asyncio.wait_for(ws.recv(), timeout=1.0)
                    except asyncio.TimeoutError:
                        continue
                    try:
                        msg = json.loads(raw)
                    except ValueError:
                        continue
                    handle_msg(msg, tracks, args)
        except KeyboardInterrupt:
            raise
        except Exception as e:  # noqa: BLE001 — keep the stream alive
            logger.warning("WS error (%s: %s); reconnecting in %.0fs",
                           type(e).__name__, e, backoff)
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, 60.0)


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def main(argv=None) -> int:
    p = argparse.ArgumentParser(
        description="Track pump.fun launch-window (first 30 min) patterns "
                    "via free bonding-curve RPC reads (read-only, no orders)")
    p.add_argument("--rpc", default=DEFAULT_RPC,
                   help="Solana JSON-RPC URL (default: PublicNode)")
    p.add_argument("--portal-url", default=PORTAL_WS_URL,
                   help="PumpPortal WebSocket URL")
    p.add_argument("--poll-sec", type=float, default=20.0,
                   help="seconds between bonding-curve polls (default 20)")
    p.add_argument("--window-min", type=float, default=30.0,
                   help="track each launch for this many minutes (default 30)")
    p.add_argument("--max-tracks", type=int, default=800,
                   help="cap concurrent tracked launches (default 800)")
    p.add_argument("--duration", type=float, default=0.0,
                   help="run for N seconds then exit (default 0 = forever)")
    args = p.parse_args(argv)

    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s")
    tracks: dict[str, LaunchTrack] = {}

    # T31: graceful shutdown. SIGINT/SIGTERM now set stop_flag so open tracks
    # are resolved + written before exit (a killed run used to lose them).
    stop_flag = {"stop": False}

    def _on_signal(signum, _frame):
        if not stop_flag["stop"]:
            stop_flag["stop"] = True
            logger.info("signal %d received — shutting down gracefully",
                        signum)

    signal.signal(signal.SIGTERM, _on_signal)
    signal.signal(signal.SIGINT, _on_signal)

    async def _run():
        try:
            await asyncio.wait_for(stream(args, tracks, stop_flag),
                                   timeout=args.duration
                                   if args.duration > 0 else None)
        except asyncio.TimeoutError:
            logger.info("duration elapsed")
        finally:
            n = _resolve_all_open(tracks, args, time.time())
            if n:
                logger.info("shutdown: resolved %d open track(s)", n)

    asyncio.run(_run())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())