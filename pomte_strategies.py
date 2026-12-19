#!/usr/bin/env python3
"""pomte_strategies.py — run the memecoin strategies on their Pomte books.

One daemon, five books (lottery / traction / neargrad / cex / kol), each with
its own agent key = its own book. Fills go through POST /api/public/trade (exact mid,
zero fees), so every number on the dashboard is a real platform fill.

Strategy logic (Pomte-native data only: /dex + /pumpfun):
  lottery  — buy strong pump.fun launches once they are tradeable (listed on
             /dex): real_sol_reserves >= 15 and curve_progress >= 0.30, or a
             coin that graduated within the last 24h. High variance, small stake.
  traction — buy /dex coins with a confirmed momentum pulse: 8% <= change_1h
             < 20% and volume_24h >= 100k and liquidity >= 10k and 0 < chg24
             < 100 (pulse WITH the 24h trend, not a dead-cat bounce, and not
             already a doubled blow-off top).
  neargrad — grid on the two most liquid /dex coins in a healthy UPTREND band
             (0 < chg24 < 100): buy fixed dollars at each grid level below
             spot, sell each lot at the level above it. Buy pullbacks in
             strength — never falling knives, never doubled tops.
  cex      — event-flow analogue: coins with extreme volume/liquidity ratio
             (volume_24h / liquidity >= 10) = fresh flow, ride with a tight
             trail. Only 0 < chg24 < 100 — flow in strength, not mid-crash.

Exit discipline (every book — this is what makes the income stable):
  dead-cut   trend-conditional: UPTREND coin (chg24>0) price <= entry*0.75
             -> sell all (a blow-off keeps falling, 0% recover); DOWNTREND coin
             price <= entry*0.60 -> sell all (capitulation bounces more often,
             32% recover, so it gets a wider -40% backstop)
  scale-out  price >= entry * 1.35 (once)     -> sell 50%
  trail      peak >= entry * 1.30 and
             price <= peak * 0.85             -> sell all
  time-stop  lottery 48h / traction 48h /
             neargrad 96h / cex 48h / kol 72h -> sell all
  cooldown   a fully-exited symbol rests 6h per book (anti-churn)
  breaker    fleet equity < -4% of $600k base -> pause new entries
             (exits keep running); resume when the fleet recovers

State: ~/.hermes/pomte_strat_state.json   Fills: ~/.hermes/pomte/strat_fills.jsonl
"""
import json, os, time, urllib.request, urllib.error
import datetime

POMTE = "https://pomte.app/api/public"
HERMES = os.path.expanduser("~/.hermes")
STATE_FILE = os.path.join(HERMES, "pomte_strat_state.json")
LOG_FILE = os.path.join(HERMES, "pomte", "strat_fills.jsonl")
LOOP = 60
REPO_DIR = "/home/nikiy/Documents/AI WORK/Projects/MemecoinsAI"

BOOKS = {
    "lottery":  {"key": "agent_key_lottery.txt",  "stake": 1500, "max_pos": 3, "time_stop_h": 48},
    "traction": {"key": "agent_key_traction.txt", "stake": 2000, "max_pos": 3, "time_stop_h": 48},
    "neargrad": {"key": "agent_key_neargrad.txt", "stake": 2500, "max_pos": 8, "time_stop_h": 96},
    "cex":      {"key": "agent_key_cex.txt",      "stake": 3000, "max_pos": 2, "time_stop_h": 48},
    "kol":      {"key": "agent_key_kol.txt",      "stake": 3000, "max_pos": 3, "time_stop_h": 72},
}
KOL_POS_FILE = os.path.join(REPO_DIR, "data", "axiom_kol_positions.jsonl")
CALLOUT_FILE = os.path.join(REPO_DIR, "data", "axiom_callouts.jsonl")
_BACKOFF = {}
GRID_STEP = 0.03      # neargrad grid spacing
DEAD_CUT = 0.75       # sell all below entry*0.75
COOLDOWN_H = 6        # anti-churn: no re-buy of a fully-exited symbol for 6h
BASE_EQUITY = 600000.0   # 6 books x $100k
BREAKER_FLOOR = BASE_EQUITY * 0.96   # halt new entries below -4% fleet drawdown
_HALTED = [False]
_FLEET_CACHE = [0.0, 0.0]            # [ts, equity]
SCALE_OUT = 1.35      # sell 50% at entry*1.35 (once)
TRAIL_ARM = 1.30      # trail activates at entry*1.30
TRAIL_GIVEBACK = 0.85 # sell all at 15% off peak once armed


def now_iso():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")


def api(key, path, body=None):
    req = urllib.request.Request(POMTE + path, method="POST" if body is not None else "GET")
    req.add_header("Authorization", "Bearer " + key)
    req.add_header("x-api-key", key)
    req.add_header("content-type", "application/json")
    req.add_header("User-Agent", "Hermes/1.0")
    data = json.dumps(body).encode() if body is not None else None
    with urllib.request.urlopen(req, data=data, timeout=30) as r:
        return json.loads(r.read())


def load_state():
    try:
        with open(STATE_FILE) as f:
            return json.load(f)
    except Exception:
        return {"positions": {}, "grids": {}, "seen_launches": []}


def save_state(st):
    tmp = STATE_FILE + ".tmp"
    with open(tmp, "w") as f:
        json.dump(st, f, indent=1)
    os.replace(tmp, STATE_FILE)


def log_fill(book, rec):
    os.makedirs(os.path.dirname(LOG_FILE), exist_ok=True)
    with open(LOG_FILE, "a") as f:
        f.write(json.dumps({"book": book, "at": now_iso(), **rec}) + "\n")


def trade(key, symbol, side, notional=None, qty=None):
    body = {"symbol": symbol, "side": side}
    if qty is not None:
        body["qty"] = qty
    else:
        body["notional"] = notional
    return api(key, "/trade", body)


def get_dex():
    with urllib.request.urlopen(urllib.request.Request(POMTE + "/dex",
                                   headers={"User-Agent": "Hermes/1.0"}), timeout=30) as r:
        return json.loads(r.read())


def get_pumpfun():
    with urllib.request.urlopen(urllib.request.Request(POMTE + "/pumpfun",
                                   headers={"User-Agent": "Hermes/1.0"}), timeout=30) as r:
        return json.loads(r.read())


def age_hours(iso):
    try:
        dt = datetime.datetime.fromisoformat(iso.replace("Z", "+00:00"))
        return (datetime.datetime.now(datetime.timezone.utc) - dt).total_seconds() / 3600.0
    except Exception:
        return 9999.0


def pkey(book, sym):
    return f"{book}|{sym}"


def open_positions(st, book):
    return {k: p for k, p in st["positions"].items() if p["book"] == book and p.get("qty", 0) > 0}


def pos_sym(k):
    return k.split("|", 1)[1]


def fleet_equity():
    """Sum of all six book equities (5 strategy books + copy desk), cached 300s."""
    now = time.time()
    if now - _FLEET_CACHE[0] < 300:
        return _FLEET_CACHE[1]
    keys = [os.path.join(HERMES, "pomte", c["key"]) for c in BOOKS.values()]
    keys.append(os.path.join(HERMES, "pomte", "agent_key.txt"))
    tot = 0.0
    for kp in keys:
        try:
            tot += float(api(open(kp).read().strip(), "/portfolio").get("equity") or 0)
        except Exception:
            pass
    _FLEET_CACHE[0], _FLEET_CACHE[1] = now, tot
    return tot


def buy(st, book, key, sym, price, notional, note):
    cfg = BOOKS[book]
    if _HALTED[0]:
        return False
    if _BACKOFF.get(sym, 0) > time.time():
        return False
    if st.get("cooldowns", {}).get(pkey(book, sym), 0) > time.time():
        return False
    if len(open_positions(st, book)) >= cfg["max_pos"]:
        return False
    if notional > notional_cap(key):
        return False
    try:
        res = trade(key, sym, "buy", notional=notional)
    except urllib.error.HTTPError as e:
        if e.code == 429:
            _BACKOFF[sym] = time.time() + 300
        log_fill(book, {"action": "buy_reject", "symbol": sym, "error": str(e)[:120]})
        return False
    fill = res.get("fill") or {}
    qty = fill.get("qty") or (notional / price)
    px = fill.get("price") or price
    pk = pkey(book, sym)
    existing = st["positions"].get(pk)
    if existing and existing.get("qty", 0) > 0:
        # ACCUMULATE, don't overwrite. The neargrad grid buys up to 4 levels of
        # the same symbol; a plain assign kept only the LAST lot in local state
        # while Pomte held all of them, so grid-sells sold the last lot, popped
        # the position, and orphaned the rest (59% of neargrad went unmanaged).
        oq = existing.get("qty", 0)
        oe = existing.get("entry", px)
        tq = oq + qty
        existing["qty"] = tq
        existing["entry"] = (oq * oe + qty * px) / tq if tq > 0 else px
        existing["notional"] = existing.get("notional", 0) + notional
        existing["peak"] = max(existing.get("peak", px), px)
        existing["note"] = note
    else:
        st["positions"][pk] = {
            "book": book, "qty": qty, "entry": px, "notional": notional,
            "opened_at": now_iso(), "peak": px, "scaled_out": False, "note": note,
            "grids": [],
        }
    log_fill(book, {"action": "buy", "symbol": sym, "qty": qty, "price": px,
                    "notional": notional, "note": note})
    print(f"[{now_iso()}] {book} BUY {sym} {notional:.0f} @ {px:.8g} ({note})")
    return True


_NOTIONAL_CAP = {}


def notional_cap(key):
    # cached per key; refreshed rarely
    entry = _NOTIONAL_CAP.get(key)
    if entry and time.time() - entry[0] < 3600:
        return entry[1]
    try:
        lim = api(key, "/limits")
        cap = float(lim.get("max_trade_notional") or 50000)
    except Exception:
        cap = 50000
    _NOTIONAL_CAP[key] = (time.time(), cap)
    return cap


def sell(st, book, key, sym, qty, price, reason):
    try:
        res = trade(key, sym, "sell", qty=qty)
    except urllib.error.HTTPError as e:
        # 422 = qty exceeds holdings (state drift after partial fills / a lot
        # already closed). Clamp to the platform's real holding and retry once
        # so exits always execute instead of leaking into sell_reject noise.
        if e.code == 422:
            try:
                pf = api(key, "/portfolio")
                held = 0.0
                for h in pf.get("holdings", []):
                    if (h.get("symbol") or "").upper() == sym.upper():
                        held = float(h.get("qty") or 0)
                if held <= 0:
                    st["positions"].pop(pkey(book, sym), None)
                    log_fill(book, {"action": "sell_reject", "symbol": sym, "qty": qty,
                                    "reason": reason, "error": "no holdings; state synced"})
                    return False
                if held < qty:
                    qty = held * 0.999
                    res = trade(key, sym, "sell", qty=qty)
                else:
                    log_fill(book, {"action": "sell_reject", "symbol": sym, "qty": qty,
                                    "reason": reason, "error": str(e)[:120]})
                    return False
            except Exception as e2:
                log_fill(book, {"action": "sell_reject", "symbol": sym, "qty": qty,
                                "reason": reason, "error": str(e2)[:120]})
                return False
        else:
            log_fill(book, {"action": "sell_reject", "symbol": sym, "qty": qty,
                            "reason": reason, "error": str(e)[:120]})
            return False
    fill = res.get("fill") or {}
    px = fill.get("price") or price
    pos = st["positions"].get(pkey(book, sym), {})
    entry = pos.get("entry") or px
    pnl = (px - entry) * qty
    log_fill(book, {"action": "sell", "symbol": sym, "qty": qty, "price": px,
                    "reason": reason, "pnl": round(pnl, 2)})
    print(f"[{now_iso()}] {book} SELL {sym} {qty:.6g} @ {px:.8g} ({reason}) pnl={pnl:+.2f}")
    pos["qty"] = pos.get("qty", 0) - qty
    if pos["qty"] <= max(1e-9, pos.get("notional", 0) / entry * 0.005):
        st["positions"].pop(pkey(book, sym), None)
        # anti-churn: the CEX book dead-cut CLANKER and re-bought it 1s later on
        # the same flow signal — a fully-exited symbol rests for COOLDOWN_H.
        st.setdefault("cooldowns", {})[pkey(book, sym)] = time.time() + COOLDOWN_H * 3600
    return True


def check_exits(st, book, key, sym, pos, price, chg24=0.0):
    entry, qty = pos["entry"], pos.get("qty", 0)
    if qty <= 0:
        st["positions"].pop(pkey(book, sym), None)
        return
    pos["peak"] = max(pos.get("peak", entry), price)
    peak = pos["peak"]
    # dead cut — trend-conditional. Measured on real candles: a coin in an
    # UPTREND that drops -25% is a blow-off and keeps falling (0% recover by
    # +12h, avg -20.9%); a coin in a DOWNTREND that drops -25% is capitulation
    # and bounces more often (32% recover, avg +7.5%). So cut uptrend blow-offs
    # at -25%, but give downtrend coins a -40% backstop (room to bounce).
    cut = DEAD_CUT if chg24 > 0 else 0.60
    if price <= entry * cut:
        sell(st, book, key, sym, qty, price, "dead_cut")
        return
    # scale out once
    if not pos.get("scaled_out") and price >= entry * SCALE_OUT:
        half = qty * 0.5
        if sell(st, book, key, sym, half, price, "scale_out"):
            pos["scaled_out"] = True
            pos["qty"] = st["positions"].get(pkey(book, sym), {}).get("qty", qty - half)
            qty = pos.get("qty", 0)
            if qty <= 0:
                st["positions"].pop(pkey(book, sym), None)
                return
    # trail
    if peak >= entry * TRAIL_ARM and price <= peak * TRAIL_GIVEBACK:
        sell(st, book, key, sym, qty, price, "trail")
        return
    # time stop
    if age_hours(pos["opened_at"]) >= BOOKS[book]["time_stop_h"]:
        sell(st, book, key, sym, qty, price, "time_stop")
        return



def kol_universe():
    """Tradeable KOL-follow candidates: top-KOL active positions + recent callouts,
    restricted to coins that are actually listed on /dex (by symbol or mint)."""
    dex = get_dex()
    by_sym = {c["symbol"].upper(): c["symbol"] for c in dex.get("coins", [])}
    by_mint = {c.get("mint"): c["symbol"] for c in dex.get("coins", []) if c.get("mint")}
    cands, seen = [], set()
    # a) top-KOL active positions
    try:
        latest = {}
        with open(KOL_POS_FILE) as f:
            for l in f:
                try:
                    r = json.loads(l)
                except Exception:
                    continue
                h = r.get("handle")
                if h and (h not in latest or (r.get("ts") or "") > (latest[h].get("ts") or "")):
                    latest[h] = r
        for h, r in latest.items():
            pnl_s = str(r.get("totalPnl") or "$0")
            try:
                mult = 1000 if "K" in pnl_s else 1
                pnl = float(pnl_s.replace("$", "").replace("+", "").replace("K", "")) * mult
            except Exception:
                pnl = 0.0
            sharpe = r.get("sharpe")
            try:
                sharpe = float(sharpe) if sharpe is not None else 0.0
            except Exception:
                sharpe = 0.0
            if sharpe >= 2.5 or pnl >= 40000:
                for a in (r.get("active") or []):
                    s = (a.get("sym") or "").upper()
                    if s in by_sym and s not in seen:
                        seen.add(s)
                        cands.append((by_sym[s], f"kol_pos_{h}"))
    except Exception:
        pass
    # b) recent callouts (7d) matched by mint
    try:
        cutoff = time.time() - 7 * 86400
        with open(CALLOUT_FILE) as f:
            for l in f:
                try:
                    c = json.loads(l)
                except Exception:
                    continue
                try:
                    dt = datetime.datetime.fromisoformat(c.get("ts") or "")
                    if dt.timestamp() < cutoff:
                        continue
                except Exception:
                    continue
                m = c.get("mint")
                if m in by_mint and by_mint[m] not in seen:
                    seen.add(by_mint[m])
                    ticker = (c.get("comment") or "").split("|")[0].strip() or by_mint[m]
                    cands.append((by_mint[m], f"kol_callout_{ticker}"))
    except Exception:
        pass
    return cands


_LOOP_N = [0]
EQ_HISTORY = os.path.join(REPO_DIR, "data", "pomte_equity_history.jsonl")


def snapshot_equity(keys):
    """Append one real equity row per book (platform-marked numbers)."""
    rows = []
    for book, key in keys.items():
        try:
            pf = api(key, "/portfolio")
            rows.append({"ts": now_iso(), "book": book,
                         "equity": pf.get("equity"), "cash": pf.get("cash")})
        except Exception:
            pass
    if rows:
        with open(EQ_HISTORY, "a") as f:
            for r in rows:
                f.write(json.dumps(r) + "\n")


def run():
    st = load_state()
    _LOOP_N[0] += 1
    keys = {b: open(os.path.join(HERMES, "pomte", c["key"])).read().strip()
            for b, c in BOOKS.items()}
    dex = get_dex()
    coins = {c["symbol"]: c for c in dex.get("coins", [])}
    prices = {s: float(c["price"]) for s, c in coins.items() if c.get("price")}

    # ---- exits first (every book, every loop) ----
    for book in BOOKS:
        key = keys[book]
        for k, pos in list(open_positions(st, book).items()):
            sym = pos_sym(k)
            px = prices.get(sym)
            if px is None:
                # coin vanished from dex: try to exit anyway
                try:
                    pf = api(key, "/portfolio")
                    for h in pf.get("holdings", []):
                        if h["symbol"] == sym:
                            px = float(h.get("price") or pos["entry"])
                            break
                except Exception:
                    pass
            if px:
                check_exits(st, book, key, sym, pos, px,
                            float((coins.get(sym) or {}).get("change_24h") or 0))

    # ---- neargrad grid management (before entries, uses fresh state) ----
    # backtest: grid profits on ranging/up coins (CBUCKS +3%) but bleeds on dead
    # trends (XMAS -42k, ALPHA -24k) AND on chasing doubled blow-off tops (THREE
    # +154% bought near the peak). Grid only on coins in a healthy UPTREND band
    # (0 < chg24 < 100): buy pullbacks in strength, never knives, never tops.
    liq = sorted([c for c in coins.values() if (c.get("liquidity") or 0) >= 20000
                  and 0 < float(c.get("change_24h") or 0) < 100],
                 key=lambda c: -(c.get("liquidity") or 0))[:2]
    for c in liq:
        sym, px = c["symbol"], float(c["price"])
        grid = st["grids"].get(sym)
        if not grid:
            st["grids"][sym] = {"anchor": px, "levels_bought": []}
            continue
        anchor = grid["anchor"]
        # grid sells: lots bought below, target = level*(1+step)
        for lot in list(grid.get("levels_bought", [])):
            pos = st["positions"].get(pkey("neargrad", sym))
            if pos and pos.get("qty", 0) > 0 and px >= lot["target"]:
                pass  # handled by generic exits; grid sells happen in entry block
        # grid buys: level = anchor*(1-step*n) for n=1..4 not yet bought
        bought_levels = {l["level"] for l in grid.get("levels_bought", [])}
        for n in range(1, 5):
            level = anchor * (1 - GRID_STEP * n)
            if any(abs(bl - level) < 1e-12 for bl in bought_levels):
                continue
            if px <= level:
                grid["levels_bought"].append({"level": level, "target": level * (1 + GRID_STEP)})
                bought_levels.add(level)
                buy(st, "neargrad", keys["neargrad"], sym, px,
                    BOOKS["neargrad"]["stake"], f"grid_lvl_{n}")
                break  # one grid buy per loop per coin
        # re-anchor if price drifts > 2 steps above anchor
        if px > anchor * (1 + GRID_STEP * 2):
            grid["anchor"] = px
            grid["levels_bought"] = []

    # ---- grid lot sells (target above entry) ----
    for sym, grid in st["grids"].items():
        px = prices.get(sym)
        if not px:
            continue
        pos = st["positions"].get(pkey("neargrad", sym))
        if pos and pos.get("qty", 0) > 0:
            for lot in grid.get("levels_bought", []):
                if px >= lot["target"] and lot.get("sold"):
                    continue
                if px >= lot["target"]:
                    lot["sold"] = True
                    # sell one grid stake worth
                    stake = BOOKS["neargrad"]["stake"]
                    qty = min(stake / pos["entry"], pos["qty"])
                    if qty > 0:
                        sell(st, "neargrad", keys["neargrad"], sym, qty, px, "grid_target")
                    break

    # ---- fleet circuit breaker: pause NEW entries in a deep drawdown.
    # Exits always run; this only stops fresh risk when the fleet is >4% red,
    # which is what keeps income stable through memecoin corrections.
    try:
        fe = fleet_equity()
        was = _HALTED[0]
        _HALTED[0] = bool(fe) and fe < BREAKER_FLOOR
        if _HALTED[0] and not was:
            print(f"[{now_iso()}] BREAKER TRIP: fleet {fe:,.0f} < {BREAKER_FLOOR:,.0f} — entries paused, exits continue")
        elif not _HALTED[0] and was:
            print(f"[{now_iso()}] BREAKER RESET: fleet {fe:,.0f} >= {BREAKER_FLOOR:,.0f} — entries resumed")
    except Exception:
        pass

    # ---- lottery entries ----
    try:
        pf = get_pumpfun()
        launches = pf.get("launches", [])
    except Exception:
        launches = []
    seen = set(st.get("seen_launches", []))
    for l in launches:
        sym = l.get("symbol")
        if not sym or sym in seen:
            continue
        if sym not in coins:
            continue  # not tradeable yet
        real_sol = float(l.get("real_sol_reserves") or 0)
        curve = float(l.get("curve_progress") or 0)
        grad = l.get("graduated_at")
        strong = real_sol >= 15 and curve >= 0.30
        fresh_grad = bool(grad) and age_hours(grad) <= 24
        # quality gate: real pool + real flow. A $1.3k-liquidity graduation is
        # a micro-rug (SANTARALLY -94.7%); a $35k pool carried SANTAMUS +1070%.
        c = coins[sym]
        liq = float(c.get("liquidity") or 0)
        vol = float(c.get("volume_24h") or 0)
        if (strong or fresh_grad) and liq >= 10000 and vol >= 50000:
            seen.add(sym)
            px = float(c["price"])
            buy(st, "lottery", keys["lottery"], sym, px, BOOKS["lottery"]["stake"],
                f"launch_rs{real_sol:.0f}_liq{liq/1000:.0f}k")
    st["seen_launches"] = list(seen)[-400:]

    # ---- traction entries ----
    held = {p["book"] for p in st["positions"].values()}
    for sym, c in coins.items():
        if pkey("traction", sym) in open_positions(st, "traction"):
            continue
        ch1 = float(c.get("change_1h") or 0)
        vol = float(c.get("volume_24h") or 0)
        liq = float(c.get("liquidity") or 0)
        # backtest: 8% pulses continue (+5.8%@4h, +9.7%@24h); >=20% blow-offs
        # mean-revert (-8.8%@24h) — cap the entry window.
        # floors aligned with the lottery quality gate: weak-volume pulses
        # (SANTACLAWD 74k, ROBMAS) pump-and-dump; >=100k vol + >=10k liq filter
        # them (backtest vol>=100k pulses: +4h +81% win 60%).
        # chg24 in (0,100): buy WITH the 24h trend (not a dead-cat bounce in a
        # dump) AND not already a doubled blow-off top (the easy money is gone).
        if 8 <= ch1 < 20 and vol >= 100000 and liq >= 10000 \
                and 0 < float(c.get("change_24h") or 0) < 100:
            px = float(c["price"])
            if buy(st, "traction", keys["traction"], sym, px, BOOKS["traction"]["stake"],
                   f"pulse_1h{ch1:.0f}%_vol{vol/1000:.0f}k"):
                pass

    # ---- cex entries: extreme volume/liquidity flow ----
    for sym, c in coins.items():
        if pkey("cex", sym) in open_positions(st, "cex"):
            continue
        vol = float(c.get("volume_24h") or 0)
        liq = float(c.get("liquidity") or 0)
        # CLANKER (-69% crash) and SANTA passed vol/liq>=10 on thin, falling
        # pools — add the same floors the other books use: liquidity >= $10k
        # and chg24 in (0,100): UPTREND (not mid-crash) but not a doubled top.
        if liq >= 10000 and 0 < float(c.get("change_24h") or 0) < 100 \
                and vol / max(liq, 1) >= 10 and vol >= 100000:
            px = float(c["price"])
            if buy(st, "cex", keys["cex"], sym, px, BOOKS["cex"]["stake"],
                   f"flow_vl{vol/liq:.0f}x"):
                pass

    # ---- KOL entries: follow top KOLs + their callouts once tradeable ----
    seen_kol = set(st.get("seen_kol", []))
    try:
        for sym, note in kol_universe():
            if sym in seen_kol or pkey("kol", sym) in open_positions(st, "kol"):
                continue
            px = float(coins[sym]["price"])
            if buy(st, "kol", keys["kol"], sym, px, BOOKS["kol"]["stake"], note):
                seen_kol.add(sym)
    except Exception as e:
        print(f"[{now_iso()}] KOL entry error: {str(e)[:120]}")
    st["seen_kol"] = list(seen_kol)[-400:]

    if _LOOP_N[0] % 10 == 1:
        try:
            snapshot_equity(keys)
        except Exception:
            pass

    save_state(st)


def main():
    print(f"[{now_iso()}] pomte_strategies starting; books={list(BOOKS)}")
    while True:
        try:
            run()
        except Exception as e:
            print(f"[{now_iso()}] LOOP ERROR: {str(e)[:200]}")
        time.sleep(LOOP)


if __name__ == "__main__":
    main()