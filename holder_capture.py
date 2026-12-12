"""holder_capture.py — R4 launch-time holder-distribution capture (research data).

Fills the program's documented data gap: we hold NO holder-distribution data for
pump.fun launches. The concentration signals (F23 insider-prefill marker, F33/F34
whale-concentration) were tested only on stale/thin sources, and the AIMoney §4.5
defensive filters (gini/top10/dev-buy) cannot be applied at all without it. The
live scanner is present at t≈0 — the only place launch-era distribution is
observable at all (F61: launch eras of past graduates are unreachable on free
RPC). This module captures that distribution while launches are fresh.

CAPTURE ONLY — no scoring change, by design. Ex-ante discipline (PATTERN_INDEX
§Method): the §4.5 thresholds (dev-buy≥50%, gini≥0.8) are cross-platform
(redpump-style mechanics) and unvalidated on pump.fun, so scoring on them would
invent an edge. This module builds the dataset; any future scoring must clear
the strict-bar gates on our own corpus first.

Data sources (keyless + free — AGENTS.md §8):
  - getTokenSupply           total mint supply (raw units)
  - getTokenAccountsByOwner  creator wallet's token accounts for the mint
                             → dev_share = creator balance / supply
  - getTokenLargestAccounts  opportunistic top-10 concentration. Program-owned
                             accounts are EXCLUDED (on a fresh pump.fun launch
                             the bonding-curve PDA holds most of the supply and
                             is not a "holder" in any meaningful sense). This
                             method is rate-limit-saturated on shared public
                             endpoints, so every call here is best-effort and
                             fail-open.

Endpoint note: PublicNode (the scanner's default RPC) returns 403 for indexed
methods since 2026-12-12 ("Indexed requests require a personal token"), so
capture runs against a separate keyless RPC (caller passes the URL; default in
the scanner is api.mainnet-beta.solana.com, where getTokenSupply and
getTokenAccountsByOwner verified working on 2026-12-12).

Limitations (documented, not hidden):
  - dev_share covers the creator WALLET's direct token accounts only; tokens
    bought through a bot/PDA are invisible to it.
  - getTokenLargestAccounts caps at the 20 largest accounts, so top10_share is
    "top-10 of the largest ≤20 non-program accounts" — exact when ≥10 remain
    after exclusion, a lower bound otherwise.
"""

from __future__ import annotations

import json
import logging
import time
import urllib.error
import urllib.request
from typing import Optional

logger = logging.getLogger("holder_capture")

PUMP_PROGRAM = "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P"


def _rpc_call(url: str, method: str, params: list,
              tries: int = 2, timeout: int = 8) -> Optional[object]:
    """Minimal JSON-RPC GET-less POST with a small retry budget.

    Capture is opportunistic: never block the scanner for long, never raise.
    Returns the ``result`` payload or None.
    """
    body = json.dumps({"jsonrpc": "2.0", "id": 1,
                       "method": method, "params": params}).encode()
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(
                url, data=body, headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                resp = json.loads(r.read())
            if isinstance(resp, dict) and "error" in resp:
                last = resp["error"]
                time.sleep(1.0 * (i + 1))
                continue
            if isinstance(resp, dict):
                return resp.get("result")
            return None
        except urllib.error.HTTPError as e:
            last = e
            time.sleep(1.0 * (i + 1))
        except Exception as e:  # noqa: BLE001 — capture must never break scanning
            last = e
            time.sleep(1.0 * (i + 1))
    logger.debug("holder-capture RPC %s failed: %s", method, last)
    return None


def parse_supply(supply_result: object) -> Optional[int]:
    """Raw token supply from getTokenSupply; None when unusable."""
    try:
        if not isinstance(supply_result, dict):
            return None
        value = supply_result.get("value")
        if not isinstance(value, dict):
            return None
        amount = value.get("amount")
        if amount is None:
            return None
        return int(amount)
    except (TypeError, ValueError):
        return None


def parse_creator_balance(accounts_result: object) -> Optional[int]:
    """Sum of the creator's raw token amounts for one mint.

    getTokenAccountsByOwner (jsonParsed) → value: [{account: {data: {parsed:
    {info: {tokenAmount: {amount}}}}}}]. Multiple accounts sum; a creator with
    no token account for the mint returns 0 (they bought nothing — itself a
    data point); malformed/absent payloads return None.
    """
    try:
        if not isinstance(accounts_result, dict):
            return None
        value = accounts_result.get("value")
        if not isinstance(value, list):
            return None
        total = 0
        for entry in value:
            if not isinstance(entry, dict):
                return None
            account = entry.get("account")
            if not isinstance(account, dict):
                return None
            data = account.get("data")
            if not isinstance(data, dict):
                return None
            parsed = data.get("parsed")
            if not isinstance(parsed, dict):
                return None  # layout we don't understand — refuse to guess
            info = parsed.get("info")
            if not isinstance(info, dict):
                return None
            token_amount = info.get("tokenAmount")
            if not isinstance(token_amount, dict):
                return None
            amount = token_amount.get("amount")
            if amount is None:
                return None
            total += int(amount)
        return total
    except (TypeError, ValueError):
        return None


def compute_dev_share(balance: Optional[int], supply: Optional[int]) -> Optional[float]:
    """Creator share of total supply in [0, 1]; None when not computable."""
    if balance is None or supply is None or supply <= 0:
        return None
    return balance / supply


def parse_largest(largest_result: object, supply: Optional[int],
                  program: str = PUMP_PROGRAM) -> Optional[dict]:
    """Top-10 non-program holder share from getTokenLargestAccounts.

    Excludes accounts owned by the pump.fun program (the bonding curve and any
    other PDA-held supply). Requires the ``owner`` field — without it the curve
    cannot be identified and the result is refused (None) rather than gamed.
    Returns {"top10_share": float, "n_top": int} or None.
    """
    try:
        if not isinstance(largest_result, dict):
            return None
        value = largest_result.get("value")
        if not isinstance(value, list) or not value:
            return None
        if supply is None or supply <= 0:
            return None
        holdings = []
        for entry in value:
            if not isinstance(entry, dict):
                return None
            owner = entry.get("owner")
            amount = entry.get("amount")
            if owner is None or amount is None:
                return None  # schema changed — refuse to guess
            if owner == program:
                continue  # bonding curve / PDA supply is not a holder
            holdings.append(int(amount))
        holdings.sort(reverse=True)
        top = holdings[:10]
        return {"top10_share": sum(top) / supply, "n_top": len(holdings)}
    except (TypeError, ValueError):
        return None


def capture_holder_distribution(rpc_url: str, mint: str, creator: str,
                                program: str = PUMP_PROGRAM) -> Optional[dict]:
    """Best-effort holder snapshot for one mint. Never raises.

    Returns a dict with keys supply, dev_amount, dev_share, top10_share,
    n_top (any of the latter four may be None when that call failed), or None
    when the supply itself could not be fetched (nothing else is meaningful
    without it).
    """
    if not isinstance(mint, str) or not mint:
        return None
    try:
        supply = parse_supply(_rpc_call(rpc_url, "getTokenSupply", [mint]))
        if supply is None:
            return None
        out = {"supply": supply, "dev_amount": None, "dev_share": None,
               "top10_share": None, "n_top": None}
        if isinstance(creator, str) and len(creator) >= 32:
            bal = parse_creator_balance(_rpc_call(
                rpc_url, "getTokenAccountsByOwner",
                [creator, {"mint": mint}, {"encoding": "jsonParsed"}]))
            if bal is not None:
                out["dev_amount"] = bal
                out["dev_share"] = compute_dev_share(bal, supply)
        stats = parse_largest(_rpc_call(rpc_url, "getTokenLargestAccounts", [mint]),
                              supply, program)
        if stats:
            out["top10_share"] = stats["top10_share"]
            out["n_top"] = stats["n_top"]
        return out
    except Exception:  # noqa: BLE001 — capture must never break scanning
        return None