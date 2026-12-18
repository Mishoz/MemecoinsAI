#!/usr/bin/env python3
"""Near-graduation grid-sell paper trader (fake balance only, no credentials).

Strategy (validated in research/pumpfun_new_strategies_20261215.md):
  entry  = bonding-curve progress >= NG_PROGRESS (0.80) first observed for a
           mint in data/launch_trajectories.jsonl (live stream from
           launch_tracker.py). Backtest n=1,676: +128.2% oracle EV, 70.1% win;
           the TRULY REALIZABLE exit was grid-selling (+7..+10% EV).
  exit   = GRID SELL: sell 1/6 of the stake each time the observed mcap_sol
           crosses +10% levels above entry (1.10x .. 1.60x), at the level price
           minus a SLIPPAGE haircut. Full exit when the token graduates
           (complete=true), when the position ages past NG_MAX_AGE_MIN (the
           post-graduation collapse starts ~9 min after the peak), or when all
           tranches are sold. No DexScreener needed pre-graduation: the
           trajectory stream carries mcap_sol for every launch.

State:  data/neargrad_state.json   {balance, open:[...], traj_pos}
Trades: data/neargrad_trades.jsonl (closed)
Log:    data/neargrad_log.jsonl    (every decision, incl. filtered)

No browser use -> no lock contention with the Axiom daemons.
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
STATE = os.path.join(DATA_DIR, "neargrad_state.json")
TRADES = os.path.join(DATA_DIR, "neargrad_trades.jsonl")
LOG = os.path.join(DATA_DIR, "neargrad_log.jsonl")

START_BALANCE = 10_000.0
STAKE = 100.0
NG_PROGRESS = float(os.environ.get("NG_PROGRESS", "0.80"))
NG_PROG_MAX = float(os.environ.get("NG_PROG_MAX", "0.95"))  # 0.95+ entries: 33% win / deep tail (2026-12-17 audit)
NG_INFLOW_MIN = float(os.environ.get("NG_INFLOW_MIN", "0.005"))  # skip stalled entries: inflow < 0.5%/min of raised
_FLOW = {}  # mint -> [(ts, sol_raised)] rolling history for the inflow filter
NG_MAX_AGE_S = float(os.environ.get("NG_MAX_AGE_S", "21600"))   # entry sanity cap 6h
NG_MAX_AGE_MIN = float(os.environ.get("NG_MAX_AGE_MIN", "45"))  # position life cap (grid_done p90=16min; 0/287 wins older than 45)
NG_DAILY_LOSS_PCT = float(os.environ.get("NG_DAILY_LOSS_PCT", "0.08"))  # daily loss circuit breaker: pause entries below -8% of start equity (UTC day)
NG_DEAD_DD_PCT = float(os.environ.get("NG_DEAD_DD_PCT", "0.20"))
NG_MIN_RAISED_SOL = float(os.environ.get("NG_MIN_RAISED_SOL", "5.0"))  # dead-coin filter: skip entries more than this fraction below the mint's high since launch
SLIPPAGE = float(os.environ.get("NG_SLIPPAGE", "0.02"))         # 2% haircut per tranche
TRANCHE_LEVELS = [1.10, 1.20, 1.30, 1.40, 1.50, 1.60]           # grid-sell ladder
SCAN_CYCLE = int(os.environ.get("NG_SCAN_CYCLE", "30"))
RISK_PER_TRADE = STAKE / len(TRANCHE_LEVELS)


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


def close_position(state, p, exit_mcap, reason):
    """Sell all remaining tranches at exit_mcap (with slippage haircut)."""
    remaining = p["stake"] - p["sold_usd"]
    proceeds = remaining * (exit_mcap / p["entry_mcap"]) * (1 - SLIPPAGE) if p["entry_mcap"] else 0
    state["balance"] += max(proceeds, 0.0)
    state["day_pnl"] = float(state.get("day_pnl", 0.0)) + ((max(proceeds, 0.0)) + float(p.get("sold_usd", 0.0)) - float(p.get("stake", 0.0)))
    trade = dict(p)
    trade.update({"exit_mcap": exit_mcap, "exit_reason": reason,
                  "final_proceeds": round(p["sold_usd"] + max(proceeds, 0.0), 2),
                  "outcome": round((p["sold_usd"] + max(proceeds, 0.0)) / p["stake"] - 1, 4),
                  "age_min": round((time.time() - p["entered_ts"]) / 60.0, 1),
                  "exited_ts": now_iso()})
    trade.pop("entered_ts_epoch", None)
    with open(TRADES, "a") as fh:
        fh.write(json.dumps(trade) + "\n")
    log("EXIT %s (%s) %s mcap=%.3f -> %+.1f%%" %
        (p.get("symbol"), p["mint"][:8], reason, exit_mcap, 100 * trade["outcome"]))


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
    log("neargrad-trader up: progress>=%.2f stake=$%.0f grid_levels=%s maxAge=%.0fmin balance=$%.2f"
        % (NG_PROGRESS, STAKE, [round(r, 1) for r in TRANCHE_LEVELS], NG_MAX_AGE_MIN, state["balance"]))
    # First run: skip the backlog (entries price at the observed mcap; old rows misprice)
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
                    # candidate entry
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
                            and mint not in open_by_mint and state["balance"] >= STAKE
                            and (fl is None or fl >= NG_INFLOW_MIN)):
                        open_by_mint[mint] = {"mint": mint, "symbol": r.get("symbol"),
                                              "entry_mcap": mcap, "entry_prog": prog,
                                              "stake": STAKE, "sold_usd": 0.0,
                                              "sold_levels": [], "peak_mcap": mcap,
                                              "entered_ts": time.time(),
                                              "entered_iso": now_iso()}
                        state["balance"] -= STAKE
                        still_open[mint] = open_by_mint[mint]
                        jlog({"ts": now_iso(), "mint": mint, "symbol": r.get("symbol"),
                              "progress": prog, "mcap_sol": mcap, "decision": "buy",
                              "reason": None})
                        log("BUY %s (%s) progress=%.2f mcap=%.2f SOL" %
                            (r.get("symbol"), mint[:8], prog, mcap))
                    continue
                # --- track an open position ---
                if mcap > 0:
                    p["peak_mcap"] = max(p["peak_mcap"], mcap)
                    p["last_mcap"] = mcap
                ratio = mcap / p["entry_mcap"] if (mcap and p["entry_mcap"]) else 0
                # grid sell: one tranche per crossed level
                for i, lvl in enumerate(TRANCHE_LEVELS):
                    if i in p["sold_levels"] or ratio < lvl:
                        continue
                    proceeds = RISK_PER_TRADE * lvl * (1 - SLIPPAGE)
                    p["sold_usd"] += proceeds
                    p["sold_levels"].append(i)
                    state["balance"] += proceeds
                    jlog({"ts": now_iso(), "mint": mint, "symbol": p.get("symbol"),
                          "decision": "sell_tranche", "level": lvl, "mcap_sol": mcap,
                          "proceeds": round(proceeds, 2)})
                    log("GRID SELL %s (%s) level %.2fx mcap=%.3f -> $%.2f" %
                        (p.get("symbol"), mint[:8], lvl, mcap, proceeds))
                # full-exit conditions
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
            # max-age close for positions whose mint stopped streaming: the
            # row-driven close above only fires when a NEW trajectory row for
            # the mint arrives, so a mint that leaves the stream would stay
            # open forever and its loss would never be realized (zombie bug:
            # 196 opens, median age 12.6h, zero max_age closes).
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