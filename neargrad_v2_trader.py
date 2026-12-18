#!/usr/bin/env python3
"""Near-graduation grid-sell trader — $100 book WITH TAXES and per-trade receipts.

Variant of neargrad_trader.py with three differences:
  1. START_BALANCE = $100 (tiny book), stake = $10 per trade.
  2. TAXES: every buy pays BUY_TAX on top of the stake, every sell (grid
     tranche or final) pays SELL_TAX of the gross, modelled after pump.fun
     trading fees. Slippage haircut applies on top, as in the paper trader.
  3. RECEIPTS: every closed trade carries a full itemised receipt —
     entry (mcap, progress, stake, buy tax), each sell (level, mcap, gross,
     tax, slippage, net), the final exit, and totals (taxes paid, net P&L).
     The dashboard renders one expandable receipt per trade row.

Strategy constants are identical to neargrad_trader.py (entry >= 0.80
progress, age <= 6h, 6-rung grid 1.10x..1.60x, 90-min max-age cap incl. the
per-cycle zombie sweep).

State:  data/neargrad_v2_state.json
Trades: data/neargrad_v2_trades.jsonl (closed, each with .receipt)
Log:    data/neargrad_v2_log.jsonl
"""
import json
import os
import time
from datetime import datetime, timezone
import urllib.request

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
STATE = os.path.join(DATA_DIR, "neargrad_v2_state.json")
TRADES = os.path.join(DATA_DIR, "neargrad_v2_trades.jsonl")
LOG = os.path.join(DATA_DIR, "neargrad_v2_log.jsonl")

START_BALANCE = 100.0
STAKE = float(os.environ.get("NG_TAX_STAKE", "10.0"))
BUY_TAX = float(os.environ.get("NG_TAX_BUY", "0.01"))    # 1% tax on entry
SELL_TAX = float(os.environ.get("NG_TAX_SELL", "0.01"))  # 1% tax on every sell
NG_PROGRESS = float(os.environ.get("NG_PROGRESS", "0.85"))  # v2: friction-backtest winner (EV +47% vs 0.80)
NG_PROG_MAX = float(os.environ.get("NG_PROG_MAX", "0.95"))  # 0.95+ entries: 20% win / -27.8% avg (2026-12-17 audit)
NG_INFLOW_MIN = float(os.environ.get("NG_INFLOW_MIN", "0.005"))  # skip stalled entries: inflow < 0.5%/min of raised
_FLOW = {}  # mint -> [(ts, sol_raised)] rolling history for the inflow filter
NG_MAX_AGE_S = float(os.environ.get("NG_MAX_AGE_S", "21600"))    # entry sanity cap 6h
NG_MAX_AGE_MIN = float(os.environ.get("NG_MAX_AGE_MIN", "45"))   # position life cap
NG_DAILY_LOSS_PCT = float(os.environ.get("NG_DAILY_LOSS_PCT", "0.08"))  # daily loss circuit breaker: pause entries below -8% of start equity (UTC day)
NG_DEAD_DD_PCT = float(os.environ.get("NG_DEAD_DD_PCT", "0.20"))
NG_MIN_RAISED_SOL = float(os.environ.get("NG_MIN_RAISED_SOL", "5.0"))  # dead-coin filter: skip entries more than this fraction below the mint's high since launch
SLIPPAGE = float(os.environ.get("NG_SLIPPAGE", "0.02"))          # 2% haircut per sell
TRANCHE_LEVELS = [1.10, 1.20, 1.30, 1.40, 1.50, 1.60]
SCAN_CYCLE = int(os.environ.get("NG_SCAN_CYCLE", "30"))
RISK_PER_TRADE = STAKE / len(TRANCHE_LEVELS)
TOTAL_COST = round(STAKE * (1.0 + BUY_TAX), 6)


def log(msg):
    print("[%s] %s" % (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), msg), flush=True)


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def load_state():
    if os.path.exists(STATE):
        try:
            with open(STATE) as fh:
                s = json.load(fh)
            s.setdefault("balance", START_BALANCE)
            s.setdefault("open", [])
            return s
        except Exception:
            pass
    return {"balance": START_BALANCE, "open": [], "traj_pos": 0}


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


def jlog(row):
    with open(LOG, "a") as fh:
        fh.write(json.dumps(row) + "\n")


def sell_leg(gross, ratio=None):
    """Apply taxes+slippage to a gross sell amount. Returns (tax, slip, net)."""
    tax = gross * SELL_TAX
    slip = (gross - tax) * SLIPPAGE
    return tax, slip, gross - tax - slip


def close_position(state, p, exit_mcap, reason):
    """Sell all remaining tranches at exit_mcap (taxes + slippage applied)."""
    tranches_left = len(TRANCHE_LEVELS) - len(p["sold_levels"])
    ratio = (exit_mcap / p["entry_mcap"]) if (p["entry_mcap"] and exit_mcap) else 0
    gross = RISK_PER_TRADE * tranches_left * ratio
    tax, slip, net = sell_leg(gross)
    net = max(net, 0.0)
    state["balance"] += net
    state["day_pnl"] = float(state.get("day_pnl", 0.0)) + ((net) + float(p.get("sold_usd", 0.0)) - float(p.get("stake", 0.0)))
    rc = p["receipt"]
    rc["final"] = {"reason": reason, "ts_iso": now_iso(), "mcap_sol": exit_mcap,
                   "gross": round(gross, 4), "tax": round(tax, 4),
                   "slippage": round(slip, 4), "net": round(net, 4)}
    net_received = sum(s["net"] for s in rc["sells"]) + net
    taxes_paid = rc["entry"]["buy_tax"] + sum(s["tax"] for s in rc["sells"]) + tax
    slip_total = sum(s["slippage"] for s in rc["sells"]) + slip
    rc["totals"] = {"gross_sold": round(net_received + taxes_paid + slip_total - rc["entry"]["buy_tax"], 4),
                    "taxes_paid": round(taxes_paid, 4),
                    "slippage_cost": round(slip_total, 4),
                    "net_received": round(net_received, 4),
                    "total_cost": TOTAL_COST,
                    "net_pnl": round(net_received - TOTAL_COST, 4)}
    rc["totals"]["pnl_pct"] = round(100.0 * rc["totals"]["net_pnl"] / TOTAL_COST, 2)
    trade = dict(p)
    trade.update({"exit_mcap": exit_mcap, "exit_reason": reason,
                  "final_proceeds": round(net_received, 2),
                  "outcome": round(net_received / TOTAL_COST - 1, 4),
                  "age_min": round((time.time() - p["entered_ts"]) / 60.0, 1),
                  "exited_ts": now_iso()})
    trade.pop("entered_ts_epoch", None)
    with open(TRADES, "a") as fh:
        fh.write(json.dumps(trade) + "\n")
    log("EXIT %s (%s) %s mcap=%.3f -> %+.1f%% (taxes $%.2f)" %
        (p.get("symbol"), p["mint"][:8], reason, exit_mcap,
         100 * trade["outcome"], rc["totals"]["taxes_paid"]))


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
    open_by_mint = {p["mint"]: p for p in state["open"]}
    log("neargrad-v2-trader up: balance=$%.2f stake=$%.0f buyTax=%.2f%% sellTax=%.2f%% "
        "grid=%s maxAge=%.0fmin" % (state["balance"], STAKE, BUY_TAX * 100, SELL_TAX * 100,
                                    [round(r, 1) for r in TRANCHE_LEVELS], NG_MAX_AGE_MIN))
    if not state.get("traj_pos") and os.path.exists(TRAJ):
        state["traj_pos"] = os.path.getsize(TRAJ)
        save_state(state)
        log("first run: backlog skipped, pos=%d" % state["traj_pos"])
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
                    _day_ok = float(state.get("day_pnl", 0.0)) > -START_BALANCE * NG_DAILY_LOSS_PCT
                    # dead-coin filter: skip coins already bleeding far below their launch high
                    _h = _FLOW.get(mint) or []
                    if _h and max(float(x[1] or 0) for x in _h) < NG_MIN_RAISED_SOL:
                        continue  # peak raise in floor zone: curve mcap is the +30 artifact, not a real mcap
                    if len(_h) >= 3:
                        _rs_pk = max((float(x[1] or 0) for x in _h), default=0.0)
                        if _rs_pk > 0 and mcap < (_rs_pk + 30.0) ** 2 / 32.19 * (1.0 - NG_DEAD_DD_PCT):
                            continue

                    if (_day_ok and NG_PROGRESS <= prog <= NG_PROG_MAX and age <= NG_MAX_AGE_S and mcap > 0
                            and mint not in open_by_mint and state["balance"] >= TOTAL_COST
                            and (fl is None or fl >= NG_INFLOW_MIN)):
                        p = {"mint": mint, "symbol": r.get("symbol"),
                             "entry_mcap": mcap, "entry_prog": prog,
                             "stake": STAKE, "sold_usd": 0.0,
                             "sold_levels": [], "peak_mcap": mcap,
                             "entered_ts": time.time(), "entered_iso": now_iso(),
                             "receipt": {
                                 "symbol": r.get("symbol"), "mint": mint,
                                 "entry": {"ts_iso": now_iso(), "mcap_sol": mcap,
                                           "progress": prog, "stake": STAKE,
                                           "buy_tax": round(STAKE * BUY_TAX, 4),
                                           "total_cost": TOTAL_COST},
                                 "sells": [], "final": None}}
                        open_by_mint[mint] = p
                        state["balance"] -= TOTAL_COST
                        still_open[mint] = p
                        jlog({"ts": now_iso(), "mint": mint, "symbol": r.get("symbol"),
                              "progress": prog, "mcap_sol": mcap, "decision": "buy",
                              "stake": STAKE, "buy_tax": round(STAKE * BUY_TAX, 4),
                              "reason": None})
                        log("BUY %s (%s) progress=%.2f mcap=%.2f SOL stake=$%.0f tax=$%.2f" %
                            (r.get("symbol"), mint[:8], prog, mcap, STAKE, STAKE * BUY_TAX))
                    continue
                if mcap > 0:
                    p["peak_mcap"] = max(p["peak_mcap"], mcap)
                    p["last_mcap"] = mcap
                ratio = mcap / p["entry_mcap"] if (mcap and p["entry_mcap"]) else 0
                for i, lvl in enumerate(TRANCHE_LEVELS):
                    if i in p["sold_levels"] or ratio < lvl:
                        continue
                    gross = RISK_PER_TRADE * lvl
                    tax, slip, net = sell_leg(gross)
                    p["sold_usd"] += net
                    p["sold_levels"].append(i)
                    state["balance"] += net
                    p["receipt"]["sells"].append(
                        {"level": lvl, "ts_iso": now_iso(), "mcap_sol": mcap,
                         "gross": round(gross, 4), "tax": round(tax, 4),
                         "slippage": round(slip, 4), "net": round(net, 4)})
                    jlog({"ts": now_iso(), "mint": mint, "symbol": p.get("symbol"),
                          "decision": "sell_tranche", "level": lvl, "mcap_sol": mcap,
                          "gross": round(gross, 4), "tax": round(tax, 4),
                          "net": round(net, 4)})
                    log("GRID SELL %s (%s) level %.2fx mcap=%.3f -> net $%.2f (tax $%.2f)" %
                        (p.get("symbol"), mint[:8], lvl, mcap, net, tax))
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
                        # post-migration the curve reads empty: 30^2/32.19 = 27.96 floor.
                        # True graduation value = curve price at completion; use observed peak.
                        mcap = max(mcap, p.get("peak_mcap", 0) or 0)
                    close_position(state, p, mcap, live_mcap_sol(p["mint"]) or mcap, reason)
                    open_by_mint.pop(mint, None)
                    still_open.pop(mint, None)
            for mint, p in list(still_open.items()):
                age_min = (time.time() - p["entered_ts"]) / 60.0
                if age_min >= NG_MAX_AGE_MIN:
                    mcap = p.get("last_mcap") or p.get("entry_mcap") or 0
                    if mcap > 0:
                        close_position(state, p, mcap, live_mcap_sol(p["mint"]) or mcap, "max_age")
                        open_by_mint.pop(mint, None)
                        still_open.pop(mint, None)
            state["open"] = list(still_open.values())
            save_state(state)
        except Exception as e:
            log("cycle error: %r" % (e,))
        time.sleep(SCAN_CYCLE)


if __name__ == "__main__":
    main()
