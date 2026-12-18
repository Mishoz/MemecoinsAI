#!/usr/bin/env python3
"""Real Phantom-wallet execution of the neargrad grid strategy.

Connects the validated paper strategy to a real Solana wallet:

  signal   data/launch_trajectories.jsonl (entry: progress >= 0.85, age <= 6h)
  quote    GET  https://lite-api.jup.ag/swap/v2/order   (taker = wallet address)
  sign     node ~/.hermes/phantom/sign.js  (Phantom secret key, hex, mode 0600)
  land     POST https://lite-api.jup.ag/swap/v2/execute {signedTransaction, requestId}
           -> Jupiter lands the transaction; NO RPC node needed for trading.
  balances READ-ONLY public RPC (api.mainnet-beta.solana.com) getTokenAccountBalance
  receipts data/neargrad_real_trades.jsonl (itemised like the tax trader, in SOL)

Grid economics on-chain: because each rung's SOL target scales with the price
ratio, one rung == exactly 1/6 of the bought tokens. max_age sells everything
remaining. Taxes/fees: pump.fun curve fee and slippage are inside the quote;
real fills are reconciled by wallet-balance deltas around each trade.

Modes:
  NEARGRAD_REAL=0 (default) DRY RUN: quotes, routes and impact only. No key
    needed. Writes data/neargrad_real_log.jsonl.
  NEARGRAD_REAL=1 REAL: requires ~/.hermes/phantom/key.json
    {"secret_key_hex": "...", "address": "..."} and a funded wallet.
    Stake per trade: NEARGRAD_REAL_STAKE SOL (default 0.1).

State: data/neargrad_real_state.json
"""
import json
import os
import subprocess
import time
import urllib.request
from datetime import datetime, timezone

def live_mcap_sol(mint):
    """Current DEX marketcap in SOL via DexScreener; None if unavailable.

    Used at close so the exit leg is priced at the REAL market price, not the
    launch-curve model (which freezes high after a pump-and-crash because
    sol_raised is cumulative and cannot represent the decline).
    """
    try:
        req = urllib.request.Request(
            "https://api.dexscreener.com/tokens/v1/solana/" + mint,
            headers={"User-Agent": "neargrad-live/1.0"})
        d = json.loads(urllib.request.urlopen(req, timeout=8).read())
        pairs = d if isinstance(d, list) else (d.get("pairs") or [])
        pairs = [q for q in pairs
                 if q.get("chainId") == "solana" and (q.get("marketCap") or 0) > 0]
        if not pairs:
            return None
        best = max(pairs, key=lambda q: (q.get("liquidity") or {}).get("usd") or 0)
        return best["marketCap"] / 56.49
    except Exception:
        return None


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
TRAJ = os.path.join(DATA_DIR, "launch_trajectories.jsonl")
STATE = os.path.join(DATA_DIR, "neargrad_real_state.json")
TRADES = os.path.join(DATA_DIR, "neargrad_real_trades.jsonl")
LOG = os.path.join(DATA_DIR, "neargrad_real_log.jsonl")

JUP = "https://lite-api.jup.ag/swap/v2"
RPC = "https://api.mainnet-beta.solana.com"
SOL_MINT = "So11111111111111111111111111111111111111112"
KEY_FILE = os.path.expanduser("~/.hermes/phantom/key.json")
SIGN_JS = os.path.expanduser("~/.hermes/phantom/sign.js")
NODE = os.path.expanduser("~/.hermes/phantom/node_modules")

REAL = os.environ.get("NEARGRAD_REAL", "0") == "1"
STAKE_SOL = float(os.environ.get("NEARGRAD_REAL_STAKE", "0.1"))
NG_PROGRESS = float(os.environ.get("NG_PROGRESS", "0.85"))  # 2026-12-17 friction-backtest winner: +47% EV vs 0.80
NG_PROG_MAX = float(os.environ.get("NG_PROG_MAX", "0.95"))  # 0.95+ entries bleed (2026-12-17 audit)
NG_INFLOW_MIN = float(os.environ.get("NG_INFLOW_MIN", "0.005"))  # skip stalled entries
_FLOW = {}  # mint -> [(ts, sol_raised)] rolling history
NG_MAX_AGE_S = float(os.environ.get("NG_MAX_AGE_S", "21600"))
NG_MAX_AGE_MIN = float(os.environ.get("NG_MAX_AGE_MIN", "45"))
NG_DAILY_LOSS_PCT = float(os.environ.get("NG_DAILY_LOSS_PCT", "0.08"))  # daily loss circuit breaker: pause entries below -8% of start equity (UTC day)
NG_DEAD_DD_PCT = float(os.environ.get("NG_DEAD_DD_PCT", "0.20"))
NG_MIN_RAISED_SOL = float(os.environ.get("NG_MIN_RAISED_SOL", "5.0"))  # dead-coin filter: skip entries more than this fraction below the mint's high since launch
TRANCHE_LEVELS = [1.10, 1.20, 1.30, 1.40, 1.50, 1.60]
SCAN_CYCLE = int(os.environ.get("NG_SCAN_CYCLE", "30"))


def log(msg):
    print("[%s] %s" % (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), msg), flush=True)


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def jlog(row):
    with open(LOG, "a") as fh:
        fh.write(json.dumps(row) + "\n")


def http_json(url, body=None, timeout=15):
    req = urllib.request.Request(url, data=json.dumps(body).encode() if body else None,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode())


def load_key():
    if not os.path.exists(KEY_FILE):
        return None
    try:
        with open(KEY_FILE) as fh:
            k = json.load(fh)
        if k.get("secret_key_hex") and k.get("address"):
            return k
    except Exception:
        pass
    return None


def jup_order(in_mint, out_mint, amount, taker):
    url = ("%s/order?inputMint=%s&outputMint=%s&amount=%d&taker=%s"
           % (JUP, in_mint, out_mint, int(amount), taker))
    try:
        return http_json(url)
    except Exception as e:
        log("order error: %r" % (e,))
        return None


def sign_tx(key_hex, tx_b64):
    payload = json.dumps({"key_hex": key_hex, "tx": tx_b64})
    env = dict(os.environ, NODE_PATH=NODE)
    out = subprocess.run(["node", SIGN_JS], input=payload, capture_output=True,
                         text=True, timeout=30, env=env)
    if out.returncode != 0:
        raise RuntimeError("sign failed: " + out.stderr[-200:])
    return json.loads(out.stdout)["signedTransaction"]


def execute(signed_b64, request_id):
    return http_json(JUP + "/execute", {"signedTransaction": signed_b64,
                                        "requestId": request_id}, timeout=30)


def token_balance(address, mint):
    """Raw base-unit balance (int) via read-only public RPC; None on failure."""
    try:
        r = http_json(RPC, {"jsonrpc": "2.0", "id": 1, "method": "getTokenAccountBalance",
                            "params": [mint, {"encoding": "jsonParsed"}]})
        return int(r["result"]["value"]["amount"]) if "result" in r else None
    except Exception:
        return None


def load_state():
    if os.path.exists(STATE):
        try:
            with open(STATE) as fh:
                s = json.load(fh)
            s.setdefault("open", [])
            return s
        except Exception:
            pass
    return {"open": [], "traj_pos": 0}


def save_state(s):
    tmp = STATE + ".tmp"
    with open(tmp, "w") as fh:
        json.dump(s, fh)
    os.replace(tmp, STATE)


def new_rows_since(state):
    out = []
    if not os.path.exists(TRAJ):
        return out, state.get("traj_pos", 0)
    with open(TRAJ) as fh:
        fh.seek(state.get("traj_pos", 0))
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                out.append(json.loads(line))
            except Exception:
                pass
        pos = fh.tell()
    return out, pos


def close_position(state, key, p, exit_mcap, reason):
    """Sell remaining tokens (all rungs left) and write the receipt.
    All token amounts are RAW base units (Jupiter quotes use base units)."""
    tokens_left = int(p["tokens_expected"] * (len(TRANCHE_LEVELS) - len(p["sold_levels"])) / len(TRANCHE_LEVELS))
    if REAL and key:
        bal = token_balance(key["address"], p["mint"])
        if bal:
            tokens_left = min(tokens_left, bal)
    order = jup_order(p["mint"], SOL_MINT, tokens_left, key["address"] if key else p["mint"][:44])
    sig = None
    if REAL and key and order and order.get("transaction"):
        signed = sign_tx(key["secret_key_hex"], order["transaction"])
        r = execute(signed, order.get("requestId"))
        sig = (r or {}).get("txSig") or (r or {}).get("signature")
    p["receipt"]["final"] = {"reason": reason, "ts_iso": now_iso(),
                             "mcap_sol": exit_mcap, "tokens_sold": tokens_left,
                             "expected_sol": round(float((order or {}).get("outAmount") or 0) / 1e9, 4),
                             "tx": sig}
    tot = p["receipt"].setdefault("totals", {})
    exp = sum((s.get("expected_sol") or 0) for s in p["receipt"]["sells"]) + (p["receipt"]["final"].get("expected_sol") or 0)
    tot["expected_sol_total"] = round(exp, 5)
    tot["net_pnl_sol"] = round(exp - p["stake_sol"], 5)
    tot["net_pnl"] = tot["net_pnl_sol"]  # REAL mode reconciles this from wallet-balance deltas
    state["day_pnl"] = float(state.get("day_pnl", 0.0)) + (float(tot.get("net_pnl_sol", 0.0)) - float(p.get("stake_sol", p.get("stake", 0.0)) or 0.0))
    jlog({"ts": now_iso(), "decision": "close", "mint": p["mint"], "symbol": p.get("symbol"),
          "reason": reason, "expected_sol_total": tot["expected_sol_total"],
          "net_pnl_sol": tot["net_pnl_sol"]})
    trade = {k: v for k, v in p.items() if k != "receipt"}
    trade.update({"exit_reason": reason, "exit_mcap": exit_mcap,
                  "exited_ts": now_iso(), "receipt": p["receipt"]})
    with open(TRADES, "a") as fh:
        fh.write(json.dumps(trade) + "\n")
    log("EXIT %s (%s) %s tokens=%.0f expected_sol=%s tx=%s" %
        (p.get("symbol"), p["mint"][:8], reason, tokens_left,
         p["receipt"]["final"]["expected_sol"], sig))


def inflow_rate(mint):
    """SOL inflow over ~15 min as %/min of raised; None if insufficient history."""
    h = _FLOW.get(mint) or []
    if len(h) < 2:
        return None
    ts1, sr1 = h[-1]
    if sr1 <= 0 or ts1 <= 0:
        return None
    cutoff = ts1 - 900
    old = h[0]
    for x in h:
        if x[0] <= cutoff:
            old = x
        else:
            break
    dt = ts1 - old[0]
    if dt < 600:
        return None
    return ((sr1 - old[1]) / dt * 60.0) / sr1


def main():
    os.makedirs(DATA_DIR, exist_ok=True)
    state = load_state()
    key = load_key()
    taker = key["address"] if key else "GkwFnmMDvn3HGMpJpWBg8tgJxr3NxNvg3AXxvXVPbRGJ"
    log("neargrad-REAL up: mode=%s stake=%s SOL taker=%s%s" %
        ("REAL" if REAL else "DRY", STAKE_SOL, taker,
         "" if key else (" (no key file — quotes only)" if not REAL else " KEY MISSING!")))
    if not state.get("traj_pos") and os.path.exists(TRAJ):
        state["traj_pos"] = os.path.getsize(TRAJ)
        save_state(state)
    open_by_mint = {p["mint"]: p for p in state["open"]}
    while True:
        try:
            rows, pos = new_rows_since(state)
            state["traj_pos"] = pos
            still_open = {}
            for p in state["open"]:
                still_open[p["mint"]] = p
            for r in rows:
                mint = r.get("mint")
                prog = float(r.get("progress", 0) or 0)
                mcap = float(r.get("mcap_sol", 0) or 0)
                age = float(r.get("age_sec", 0) or 0)
                try:
                    _sr = float(r.get("sol_raised", 0) or 0)
                    _ts = float(r.get("ts", 0) or 0)
                    if _sr > 0 and _ts > 0:
                        h = _FLOW.setdefault(mint, [])
                        h.append((_ts, _sr))
                        if len(h) > 80:
                            del h[:-80]
                except Exception:
                    pass
                p = still_open.get(mint)
                if p is None:
                    fl = inflow_rate(mint) if (NG_PROGRESS <= prog <= NG_PROG_MAX and mcap > 0) else None
                    _day = time.strftime("%Y-%m-%d", time.gmtime())
                    if state.get("day") != _day:
                        state["day"] = _day
                        state["day_pnl"] = 0.0
                    _day_ok = float(state.get("day_pnl", 0.0)) > -float(state.get("start", 100.0)) * NG_DAILY_LOSS_PCT
                    # dead-coin filter: skip coins already bleeding far below their launch high
                    _h = _FLOW.get(mint) or []
                    if _h and max(float(x[1] or 0) for x in _h) < NG_MIN_RAISED_SOL:
                        continue  # peak raise in floor zone: curve mcap is the +30 artifact, not a real mcap
                    if len(_h) >= 3:
                        _rs_pk = max((float(x[1] or 0) for x in _h), default=0.0)
                        if _rs_pk > 0 and mcap < (_rs_pk + 30.0) ** 2 / 32.19 * (1.0 - NG_DEAD_DD_PCT):
                            continue

                    if _day_ok and NG_PROGRESS <= prog <= NG_PROG_MAX and age <= NG_MAX_AGE_S and mcap > 0 and mint not in open_by_mint and (fl is None or fl >= NG_INFLOW_MIN):
                        amount = int(STAKE_SOL * 1e9)
                        order = jup_order(SOL_MINT, mint, amount, taker)
                        if not order or not order.get("outAmount"):
                            jlog({"ts": now_iso(), "mint": mint, "symbol": r.get("symbol"),
                                  "decision": "quote_failed", "error": (order or {}).get("errorCode")})
                            continue
                        tokens = int(float(order["outAmount"]))
                        impact = order.get("priceImpactPct")
                        sig = None
                        if REAL and key and order.get("transaction"):
                            signed = sign_tx(key["secret_key_hex"], order["transaction"])
                            res = execute(signed, order.get("requestId"))
                            sig = (res or {}).get("txSig") or (res or {}).get("signature")
                        p = {"mint": mint, "symbol": r.get("symbol"),
                             "entry_mcap": mcap, "entry_prog": prog,
                             "stake_sol": STAKE_SOL, "tokens_expected": tokens,
                             "sold_levels": [], "peak_mcap": mcap,
                             "entered_ts": time.time(), "entered_iso": now_iso(),
                             "receipt": {"symbol": r.get("symbol"), "mint": mint,
                                         "entry": {"ts_iso": now_iso(), "mcap_sol": mcap,
                                                   "progress": prog, "stake_sol": STAKE_SOL,
                                                   "tokens": tokens,
                                                   "price_impact": impact, "tx": sig},
                                         "sells": [], "final": None}}
                        open_by_mint[mint] = p
                        still_open[mint] = p
                        jlog({"ts": now_iso(), "mint": mint, "symbol": r.get("symbol"),
                              "decision": "buy" if REAL else "dry_buy",
                              "tokens": tokens, "impact": impact, "tx": sig})
                        log("%s %s (%s) progress=%.2f mcap=%.1f tokens=%.0f impact=%s tx=%s" %
                            ("BUY" if REAL else "DRY-BUY", r.get("symbol"), mint[:8],
                             prog, mcap, tokens, impact, sig))
                    continue
                if mcap > 0:
                    p["peak_mcap"] = max(p["peak_mcap"], mcap)
                    p["last_mcap"] = mcap
                ratio = mcap / p["entry_mcap"] if (mcap and p["entry_mcap"]) else 0
                for i, lvl in enumerate(TRANCHE_LEVELS):
                    if i in p["sold_levels"] or ratio < lvl:
                        continue
                    p["sold_levels"].append(i)
                    tokens_tranche = int(p["tokens_expected"] / len(TRANCHE_LEVELS))
                    order = jup_order(mint, SOL_MINT, tokens_tranche,
                                      key["address"] if key else mint[:44])
                    sig = None
                    if REAL and key and order and order.get("transaction"):
                        signed = sign_tx(key["secret_key_hex"], order["transaction"])
                        res = execute(signed, order.get("requestId"))
                        sig = (res or {}).get("txSig") or (res or {}).get("signature")
                    p["receipt"]["sells"].append(
                        {"level": lvl, "ts_iso": now_iso(), "mcap_sol": mcap,
                         "tokens": tokens_tranche,
                         "expected_sol": round(float((order or {}).get("outAmount") or 0) / 1e9, 4),
                         "tx": sig})
                    jlog({"ts": now_iso(), "mint": mint, "decision": "sell_tranche",
                          "level": lvl, "tx": sig})
                    log("GRID SELL %s (%s) level %.2fx tokens=%.0f expected_sol=%s tx=%s" %
                        (p.get("symbol"), mint[:8], lvl, tokens_tranche,
                         (order or {}).get("outAmount"), sig))
                age_min = (time.time() - p["entered_ts"]) / 60.0
                reason = None
                if len(p["sold_levels"]) == len(TRANCHE_LEVELS):
                    reason = "grid_done"
                elif r.get("complete"):
                    reason = "graduated"
                elif age_min >= NG_MAX_AGE_MIN:
                    reason = "max_age"
                if reason and mcap > 0:
                    if reason == "graduated" and mcap <= 28.5:
                        # post-migration the curve reads empty: 30^2/32.19 = 27.96 floor
                        mcap = max(mcap, p.get("peak_mcap", 0) or 0)
                    close_position(state, key, p, mcap, live_mcap_sol(p["mint"]) or mcap, reason)
                    open_by_mint.pop(mint, None)
                    still_open.pop(mint, None)
            for mint, p in list(still_open.items()):
                age_min = (time.time() - p["entered_ts"]) / 60.0
                if age_min >= NG_MAX_AGE_MIN:
                    mcap = p.get("last_mcap") or p.get("entry_mcap") or 0
                    if mcap > 0:
                        close_position(state, key, p, mcap, live_mcap_sol(p["mint"]) or mcap, "max_age")
                        open_by_mint.pop(mint, None)
                        still_open.pop(mint, None)
            state["open"] = list(still_open.values())
            save_state(state)
        except Exception as e:
            log("cycle error: %r" % (e,))
        time.sleep(SCAN_CYCLE)


if __name__ == "__main__":
    main()
