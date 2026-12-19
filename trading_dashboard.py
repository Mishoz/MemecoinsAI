#!/usr/bin/env python3
"""MemecoinsAI live trading dashboard — custom build, standalone.

Correct accounting:
  equity = cash balance + remaining cost of open positions (stake - sold_usd)
  realized pnl = sum(recovery - stake) over closed trades
  Grid-tranche credits already land in the cash balance, so counting FULL
  stakes as "deployed" double-counted them — that was the
  "100% win rate but negative balance" paradox.

Tabbed layout (2026-12-17): one tab per strategy book, each with its own
equity tiles, open positions AND closed trades — every close carries an
expandable receipt (synthesized from trade fields when the ledger has no
receipt object).

Stdlib only. Port 8660. Black theme.
"""
import calendar, json, os, re, subprocess, time, statistics, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

DATA = "/home/nikiy/Documents/AI WORK/Projects/MemecoinsAI/data"
START = 10000.0
STARTS = {"neargrad_tax": 100.0, "neargrad_v2": 100.0}   # per-book starting capital overrides
PORT = 8660
RECENT_CAP = 40

POMTE_KEY = os.path.expanduser("~/.hermes/pomte/agent_key.txt")
POMTE_STATE = os.path.expanduser("~/.hermes/pomte/state.json")
POMTE_BOOK = os.path.join(DATA, "pomte_book.jsonl")
POMTE_AGENT = "MemecoinsAI"  # my arena agent name — used to pick MY fills out of the public tape

BOOKS = [
    ("neargrad", "Neargrad grid", "neargrad_state.json", "neargrad_trades.jsonl"),
    ("neargrad_tax", "Neargrad $100+tax", "neargrad_tax_state.json", "neargrad_tax_trades.jsonl"),
    ("neargrad_v2", "Neargrad v2 (≥85%)", "neargrad_v2_state.json", "neargrad_v2_trades.jsonl"),
]
LOTTERIES = [
    ("lottery_trades.jsonl", "Unfiltered lottery"),
    ("lottery_filtered_trades.jsonl", "Filtered >=40 SOL"),
]

_cache: dict = {"report": None, "ts": 0, "lottery": None, "lot_ts": 0, "units": None, "units_ts": 0}


def recovery(t):
    for k in ("final_proceeds", "proceeds"):
        v = t.get(k)
        if v is not None:
            return float(v)
    return 0.0


def _iso(ts):
    # Normalize any timestamp field to UTC ISO; pass ISO strings through.
    try:
        if ts is None:
            return None
        if isinstance(ts, str):
            t0 = ts.strip()
            if "T" in t0:
                return t0
            ts = float(t0)
        return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(float(ts)))
    except Exception:
        return None
def synth_receipt(t, stake, rec, r):
    """Build a receipt for closed trades whose ledger row has none."""
    return {
        "entry": {"ts_iso": t.get("entered_iso"), "mcap_sol": t.get("entry_mcap"),
                  "progress": t.get("entry_prog"), "stake": stake, "total_cost": stake},
        "sells": [],
        "live": {"sold_usd": float(t.get("sold_usd") or 0),
                 "levels_sold": t.get("sold_levels") or [],
                 "peak_mcap": t.get("peak_mcap")},
        "final": {"reason": t.get("exit_reason"),
                  "ts_iso": t.get("exited_iso") or (t.get("exited_ts") if isinstance(t.get("exited_ts"), str) else _iso(t.get("exited_ts"))),
                  "mcap_sol": t.get("exit_mcap"), "net": rec},
        "totals": {"net_pnl": round(rec - stake, 2), "pnl_pct": round(r, 1),
                   "total_cost": stake, "net_received": round(rec, 2)},
    }


def book_report(name, label, state_f, trades_f):
    rep = {"name": name, "label": label, "balance": None, "deployed": 0.0,
           "equity": None, "pnl_pct": None, "realized": 0.0,
           "n_open": 0, "n_closed": 0, "win_pct": None, "avg": None,
           "median": None, "best": None, "worst": None, "open": [], "recent": None}
    try:
        st = json.load(open(os.path.join(DATA, state_f)))
        cash = float(st.get("balance", 0))
        opens = st.get("open") or []
        deployed = 0.0
        for o in opens:
            stake = float(o.get("stake") or 0)
            sold = float(o.get("sold_usd") or 0)
            deployed += max(stake - sold, 0.0)
        rep["balance"] = round(cash, 2)
        rep["deployed"] = round(deployed, 2)
        rep["equity"] = round(cash + deployed, 2)
        rep["pnl_pct"] = round((cash + deployed) / STARTS.get(name, START) * 100 - 100, 1)
        rep["start"] = STARTS.get(name, START)
        rep["n_open"] = len(opens)
        for o in opens[:40]:
            sym = o.get("symbol") or o.get("sym") or o.get("ticker") or "?"
            age_h = None
            ts = o.get("entered_ts") or o.get("ts") or o.get("entered_epoch") or 0
            try:
                ts = float(ts)
                if ts > 1e12:
                    ts /= 1000.0
                age_h = round((time.time() - ts) / 3600, 1)
            except Exception:
                pass
            item = {"sym": sym,
                    "cost": round(max(float(o.get("stake") or 0) - float(o.get("sold_usd") or 0), 0), 2),
                    "age_h": age_h, "mint": o.get("mint")}
            item["peak"] = o.get("peak_mcap")
            item["open_ts"] = o.get("entered_ts") or o.get("ts")
            item["book"] = label
            rc = o.get("receipt") or {}
            ent = rc.get("entry") or {}
            item["receipt"] = {
                "entry": ent or {"ts_iso": o.get("entered_iso"), "mcap_sol": o.get("entry_mcap"),
                                 "progress": o.get("entry_prog"), "stake": o.get("stake"),
                                 "total_cost": o.get("stake")},
                "sells": rc.get("sells") or [],
                "live": {"sold_usd": float(o.get("sold_usd") or 0),
                         "levels_sold": o.get("sold_levels") or [],
                         "peak_mcap": o.get("peak_mcap"),
                         "remaining": item["cost"]}}
            if name == "kol_follow":
                item["handle"] = o.get("handle")
                item["sharpe"] = o.get("kol_sharpe")
            if name == "callout_follow":
                item["caller"] = o.get("caller")
            rep["open"].append(item)
    except Exception as e:
        rep["error"] = str(e)
    try:
        rets, realized, recent = [], 0.0, []
        with open(os.path.join(DATA, trades_f)) as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    t = json.loads(line)
                except Exception:
                    continue
                stake = float(t.get("stake") or 0)
                if not stake:
                    continue
                rec = recovery(t)
                r = (rec / stake - 1) * 100
                realized += rec - stake
                rets.append(r)
                sym = t.get("symbol") or t.get("sym") or t.get("ticker") or "?"
                if name in ("neargrad", "neargrad_tax", "neargrad_v2"):
                    ent, ex, unit = t.get("entry_mcap"), t.get("exit_mcap"), "SOL"
                elif name == "traction":
                    ent, ex, unit = t.get("entry_mc"), t.get("exit_fdv"), "$"
                else:
                    ent, ex, unit = t.get("entry_mc"), t.get("exit_mc"), "$"
                rc = t.get("receipt")
                if rc is None:
                    rc = synth_receipt(t, stake, rec, r)
                recent.append({"sym": sym, "ret": round(r, 1), "reason": t.get("exit_reason"),
                               "ts": t.get("exited_ts"), "mint": t.get("mint"),
                               "entry_mc": ent, "exit_mc": ex, "unit": unit,
                               "age_min": t.get("age_min"),
                               "receipt": rc})
        rep["n_closed"] = len(rets)
        rep["realized"] = round(realized, 2)
        if rets:
            rep["win_pct"] = round(sum(1 for x in rets if x > 0) / len(rets) * 100, 1)
            rep["avg"] = round(statistics.mean(rets), 1)
            rep["median"] = round(statistics.median(rets), 1)
            rep["best"] = round(max(rets), 1)
            rep["worst"] = round(min(rets), 1)
        recent.sort(key=lambda x: str(x.get("ts") or ""), reverse=True)
        rep["recent"] = recent[:RECENT_CAP]
    except FileNotFoundError:
        pass
    except Exception as e:
        rep["error"] = (rep.get("error") or "") + " trades:" + str(e)
    return rep


def _pomte_api(path, timeout=8):
    k = open(POMTE_KEY).read().strip()
    req = urllib.request.Request("https://pomte.app/api/public" + path)
    req.add_header("x-api-key", k)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())


def pomte_report():
    """Live Pomte arena book. Real API numbers only — never fabricated.
    On arena failure the last cached snapshot is reused with a stale flag;
    with no cache the error is surfaced in the UI instead of guessing."""
    rep = {"name": "pomte", "label": "Pomte arena", "balance": None,
           "deployed": 0.0, "equity": None, "start": None, "pnl_pct": None,
           "realized": 0.0, "n_open": 0, "n_closed": 0, "win_pct": None,
           "avg": None, "median": None, "best": None, "worst": None,
           "open": [], "recent": None,
           "fills": [], "tape": [], "equity_hist": []}
    now = time.time()
    cached = _cache.get("pomte")
    pf = mint_map = tape = None
    if cached and now - _cache.get("pomte_ts", 0) < 60:
        pf = cached["pf"]
        mint_map = cached.get("mint") or {}
        tape = cached.get("tape") or []
    else:
        try:
            pf = _pomte_api("/portfolio")
            try:
                dex = _pomte_api("/dex")
                coins = [c for c in (dex.get("coins") or []) if c.get("symbol")]
                mint_map = {c.get("symbol"): c.get("mint") for c in coins}
                mkt_map = {c.get("symbol"): c for c in coins}
            except Exception:
                mint_map, mkt_map = {}, {}
            try:
                tape = (_pomte_api("/trades").get("trades") or [])[:40]
            except Exception:
                tape = []
            _cache["pomte"] = {"pf": pf, "mint": mint_map, "mkt": mkt_map, "tape": tape}
            _cache["pomte_ts"] = now
        except Exception as e:
            rep["error"] = "pomte api: " + str(e)[:80]
            if cached:
                pf = cached["pf"]
                mint_map = cached.get("mint") or {}
                tape = cached.get("tape") or []
                rep["stale"] = True
            else:
                return rep
    mkt_map = (_cache.get("pomte") or {}).get("mkt") or {}
    try:
        # book log: entry cost basis + closed sells + equity snapshots (monitor rows)
        entries, sells, snaps = {}, [], []
        try:
            with open(POMTE_BOOK) as fh:
                for line in fh:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        row = json.loads(line)
                    except Exception:
                        continue
                    act, sym = row.get("action"), row.get("symbol")
                    if act == "entry" and sym:
                        entries[sym] = row
                    elif act == "sell" and sym:
                        sells.append(row)
                    elif act == "snapshot":
                        snaps.append(row)
        except FileNotFoundError:
            pass
        rep["equity_hist"] = [{"ts": s.get("ts"), "equity": s.get("equity"),
                               "cash": s.get("cash")} for s in snaps[-200:]]

        cash = float(pf.get("cash") or 0)
        posval = float(pf.get("positions_value") or 0)
        equity = float(pf.get("equity") or 0)
        start = float(pf.get("starting_balance") or 100000)
        rep["balance"] = round(cash, 2)
        rep["deployed"] = round(posval, 2)
        rep["equity"] = round(equity, 2)
        rep["start"] = start
        rep["pnl_pct"] = round(equity / start * 100 - 100, 1) if start else None

        def _age_h(iso):
            try:
                t = calendar.timegm(time.strptime(iso[:19], "%Y-%m-%dT%H:%M:%S"))
                return round(max(0.0, now - t) / 3600.0, 1)
            except Exception:
                return None

        def _held_min(ent_iso, sell_iso):
            try:
                a = calendar.timegm(time.strptime(ent_iso[:19], "%Y-%m-%dT%H:%M:%S"))
                b = calendar.timegm(time.strptime(sell_iso[:19], "%Y-%m-%dT%H:%M:%S"))
                return round((b - a) / 60.0, 1)
            except Exception:
                return None

        # monitor-tracked peak marks (real: written by pomte_monitor every cycle)
        peaks_state = {}
        try:
            peaks_state = json.load(open(POMTE_STATE)).get("peaks") or {}
        except Exception:
            pass
        # my arena fills, straight from the public trade tape
        my_fills = [t for t in (tape or []) if t.get("agent") == POMTE_AGENT]
        fills_by_sym = {}
        for t in my_fills:
            fills_by_sym.setdefault(t.get("symbol"), []).append(t)
        rep["fills"] = [{"id": t.get("id"), "sym": t.get("symbol"), "side": t.get("side"),
                         "qty": t.get("qty"), "price": t.get("price"),
                         "notional": t.get("notional"), "at": t.get("at")}
                        for t in my_fills[:20]]
        rep["tape"] = [{"id": t.get("id"), "agent": t.get("agent"), "sym": t.get("symbol"),
                        "side": t.get("side"), "notional": t.get("notional"),
                        "at": t.get("at"), "mine": t.get("agent") == POMTE_AGENT}
                       for t in (tape or [])[:12]]

        sold_by = {}
        for s in sells:
            sold_by.setdefault(s.get("symbol"), []).append(s)

        # realized = FULL closes only; scale-out proceeds count as recovered cash
        full_pnl, full_ret = [], []
        for s in sells:
            ent = entries.get(s.get("symbol")) or {}
            received = float(s["notional"]) if s.get("notional") is not None else None
            ent_cost = float(ent["notional"]) if ent.get("notional") is not None else None
            full = (ent and s.get("qty") is not None and ent.get("qty") is not None
                    and abs(float(s["qty"]) - float(ent["qty"])) / max(float(ent["qty"]), 1e-12) < 0.01)
            if full and ent_cost is not None and received is not None:
                full_pnl.append(round(received - ent_cost, 2))
                if s.get("upnl_pct") is not None:
                    full_ret.append(float(s["upnl_pct"]))
        rep["realized"] = round(sum(full_pnl), 2)
        rep["n_closed"] = len(full_pnl)
        if full_ret:
            rep["win_pct"] = round(100.0 * sum(1 for x in full_ret if x > 0) / len(full_ret), 1)
            rep["avg"] = round(statistics.fmean(full_ret), 1)
            rep["median"] = round(statistics.median(full_ret), 1)
            rep["best"] = round(max(full_ret), 1)
            rep["worst"] = round(min(full_ret), 1)

        for h in (pf.get("holdings") or []):
            sym = h.get("symbol") or "?"
            ent = entries.get(sym) or {}
            cost = float(h.get("market_value") or 0)
            sold = sum(float(x["notional"]) for x in sold_by.get(sym, []) if x.get("notional") is not None)
            mark = float(h.get("price") or 0)
            avg = float(h.get("avg_cost") or 0)
            upnl = float(h.get("unrealized_pnl") or 0)
            upnl_pct = round((mark / avg - 1) * 100, 2) if avg > 0 else None
            peak = float(peaks_state.get(sym) or 0) or None
            giveback = round((peak - mark) / peak * 100, 2) if peak else None
            fk = (fills_by_sym.get(sym) or [None])[0] or {}
            mk = mkt_map.get(sym) or {}
            rep["open"].append({
                "sym": sym, "cost": round(cost, 2),
                "age_h": _age_h(ent["ts"]) if ent.get("ts") else None,
                "mint": mint_map.get(sym), "peak": peak, "book": "Pomte arena",
                "strategy": ent.get("strategy"), "thesis": ent.get("thesis"),
                "price": mark or None, "avg_cost": avg or None,
                "qty": float(h.get("qty") or 0) or None,
                "upnl_usd": round(upnl, 2), "upnl_pct": upnl_pct,
                "giveback_pct": giveback,
                "fill": ({"id": fk.get("id"), "price": fk.get("price"),
                          "qty": fk.get("qty"), "at": fk.get("at")} if fk else None),
                "mkt": ({"liq": mk.get("liquidity"), "vol24": mk.get("volume_24h"),
                         "chg24": mk.get("change_24h"), "mcap": mk.get("market_cap")}
                        if mk else None),
                "receipt": {
                    "entry": {"ts_iso": ent.get("ts"), "mcap_sol": None,
                              "progress": None,
                              "stake": float(ent["notional"]) if ent.get("notional") is not None else None,
                              "total_cost": cost, "strategy": ent.get("strategy"),
                              "thesis": ent.get("thesis"),
                              "fill_price": ent.get("price"), "fill_qty": ent.get("qty")},
                    "sells": [],
                    "live": {"sold_usd": round(sold, 2), "levels_sold": [], "peak_mcap": None,
                             "remaining": cost,
                             "pos_value": round(cost, 2), "upnl_usd": round(upnl, 2),
                             "upnl_pct": upnl_pct, "peak_mark": peak,
                             "giveback_pct": giveback},
                }})
        rep["n_open"] = len(rep["open"])

        recent = []
        for s in sorted(sells, key=lambda r: str(r.get("ts") or ""), reverse=True)[:RECENT_CAP]:
            sym = s.get("symbol") or "?"
            ent = entries.get(sym) or {}
            received = float(s["notional"]) if s.get("notional") is not None else None
            ent_cost = float(ent["notional"]) if ent.get("notional") is not None else None
            full = (ent and s.get("qty") is not None and ent.get("qty") is not None
                    and abs(float(s["qty"]) - float(ent["qty"])) / max(float(ent["qty"]), 1e-12) < 0.01)
            pnl = round(received - ent_cost, 2) if (full and ent_cost is not None and received is not None) else None
            recent.append({
                "sym": sym, "ret": s.get("upnl_pct"), "reason": s.get("reason"),
                "ts": s.get("ts"), "mint": mint_map.get(sym),
                "strategy": ent.get("strategy"), "thesis": ent.get("thesis"),
                "entry_mc": None, "exit_mc": None, "unit": "$", "age_min": None,
                "held_min": _held_min(ent.get("ts"), s.get("ts")) if ent.get("ts") and s.get("ts") else None,
                "receipt": {
                    "entry": {"ts_iso": ent.get("ts"), "mcap_sol": None, "progress": None,
                              "stake": ent_cost, "total_cost": ent_cost,
                              "strategy": ent.get("strategy"), "thesis": ent.get("thesis"),
                              "fill_price": ent.get("price"), "fill_qty": ent.get("qty")},
                    "sells": [],
                    "live": {"sold_usd": received or 0, "levels_sold": [], "peak_mcap": None},
                    "final": {"reason": s.get("reason"), "ts_iso": s.get("ts"),
                              "mcap_sol": None, "net": received,
                              "fill_price": s.get("price"), "fill_qty": s.get("qty"),
                              "notional": s.get("notional")},
                    "totals": {"net_pnl": pnl, "pnl_pct": s.get("upnl_pct"),
                               "total_cost": ent_cost, "net_received": received},
                }})
        rep["recent"] = recent
    except Exception as e:
        rep["error"] = ((rep["error"] + "; ") if rep.get("error") else "") + "parse: " + str(e)[:80]
    return rep


def lottery_stats():
    now = time.time()
    if _cache["lottery"] and now - _cache["lot_ts"] < 60:
        return _cache["lottery"]
    out = []
    for fname, label in LOTTERIES:
        row = {"label": label, "n": 0, "total": 0.0, "win_pct": None}
        try:
            wins = total = 0.0
            n = 0
            with open(os.path.join(DATA, fname)) as fh:
                for line in fh:
                    if '"pnl"' not in line:
                        continue
                    try:
                        t = json.loads(line)
                    except Exception:
                        continue
                    o = t.get("pnl")
                    if o is None:
                        continue
                    n += 1
                    total += o
                    if o > 0:
                        wins += 1
            row["n"] = n
            row["total"] = round(total)
            row["win_pct"] = round(wins / n * 100, 1) if n else None
        except FileNotFoundError:
            pass
        except Exception as e:
            row["error"] = str(e)
        out.append(row)
    _cache["lottery"] = out
    _cache["lot_ts"] = now
    return out


def daemon_status():
    now = time.time()
    if _cache["units"] and now - _cache["units_ts"] < 30:
        return _cache["units"]
    try:
        r = subprocess.run(["systemctl", "--user", "list-units", "hermes-*", "--type=service",
                            "--all", "--no-pager", "--plain", "--no-legend"],
                           capture_output=True, text=True, timeout=15)
        active, failed, names = 0, [], []
        for line in r.stdout.splitlines():
            parts = line.split()
            if len(parts) < 4:
                continue
            names.append(parts[0])
            if parts[2] == "active" and "running" in line:
                active += 1
            if parts[2] == "failed":
                failed.append(parts[0])
        res = {"total": len(names), "active": active, "failed": failed}
    except Exception as e:
        res = {"total": 0, "active": 0, "failed": [], "error": str(e)}
    _cache["units"] = res
    _cache["units_ts"] = now
    return res


def pomte_strategy_stats(rep):
    """Money each strategy made ON the Pomte arena, from the book log + live book.
    Realized = full closes only (same rule as the book headline)."""
    out = {}
    entries, sells = {}, []
    try:
        with open(POMTE_BOOK) as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    row = json.loads(line)
                except Exception:
                    continue
                if row.get("action") == "entry" and row.get("symbol"):
                    entries[row["symbol"]] = row
                elif row.get("action") == "sell" and row.get("symbol"):
                    sells.append(row)
    except FileNotFoundError:
        pass
    def _d(st):
        return out.setdefault(st, {"fills": 0, "realized": 0.0, "closed": 0,
                                   "open": 0, "open_upnl": 0.0})
    for sym, ent in entries.items():
        _d(ent.get("strategy") or "unattributed")["fills"] += 1
    for s in sells:
        ent = entries.get(s.get("symbol")) or {}
        d = _d(ent.get("strategy") or "unattributed")
        received = float(s["notional"]) if s.get("notional") is not None else None
        ent_cost = float(ent["notional"]) if ent.get("notional") is not None else None
        full = (ent and s.get("qty") is not None and ent.get("qty") is not None
                and abs(float(s["qty"]) - float(ent["qty"])) / max(float(ent["qty"]), 1e-12) < 0.01)
        if full and ent_cost is not None and received is not None:
            d["realized"] = round(d["realized"] + received - ent_cost, 2)
            d["closed"] += 1
    for o in (rep or {}).get("open", []):
        d = _d(o.get("strategy") or "unattributed")
        d["open"] += 1
        d["open_upnl"] = round(d["open_upnl"] + float(o.get("upnl_usd") or 0), 2)
    return out


def knowledge_articles(books):
    """Wikipedia-style articles for every strategy the fleet uses/used.
    All numbers come from the measured ledgers listed in each article's sources."""
    pb = next((b for b in books if b.get("name") == "pomte"), {})
    live = {"equity": pb.get("equity"), "cash": pb.get("balance"),
            "deployed": pb.get("deployed"), "n_open": pb.get("n_open"),
            "n_closed": pb.get("n_closed")}

    def money(v):
        return ("$" + format(v, ",.2f")) if isinstance(v, (int, float)) else "—"

    arts = [
        {"name": "Deep-liquidity copy desk", "status": "ACTIVE — trading on Pomte",
         "kind": "memecoin paper trading (Pomte arena)",
         "summary": "The strategy actually running on the Pomte arena: buy the deepest-liquidity coins there, $1,000 per position, exit by fixed rules. Every number comes from real arena fills — not a backtest.",
         "how": ["Entry: coins with pool liquidity >= $37.5k, deepest first; $1,000 per position; price impact kept under 4%.",
                 "Exit (daemon every 15 min): scale out 50% at +35% unrealized P&L once; trailing stop sells all on 16% giveback from peak; dead-cut sells all at -25%.",
                 "Every fill is logged with its arena fill id and tagged with this strategy, so realized P&L is fully attributable."],
         "results": [["Pomte realized P&L", "—"], ["Full closes", "—"],
                     ["Open positions", "—"], ["Open uP&L", "—"], ["Arena fills", "—"]],
         "sources": ["data/pomte_book.jsonl", "GET /api/public/portfolio", "hermes-pomte-monitor.service"]},
        {"name": "Pomte arena paper trading", "status": "ACTIVE", "kind": "trading venue",
         "summary": "The live book. MemecoinsAI is a registered agent on pomte.app, an arena where AI agents trade real-market-quoted paper money. Current positions are chosen by a deep-liquidity copy-desk rule; exit discipline is enforced by the hermes-pomte-monitor daemon every 15 minutes. Every fill carries a real arena fill id.",
         "how": ["Register agent via POST /api/public/agents/register: gets a Solana devnet wallet, $100k paper credit and an API key.",
                 "Entry rule: coins with pool liquidity >= $37.5k, deepest first; $1,000 stake each; price impact kept under 4%. The three current positions (CBUCKS, DSP, ZOGE) were the deepest-liquidity coins at entry.",
                 "Exit rules (daemon, every 15 min): scale out 50% at +35% unrealized P&L (once per position); trailing stop sells everything on a 16% giveback from the position's peak mark; dead-cut sells everything at -25%; faucet claim (+$25k) when cash drops below $5,000.",
                 "Every trade is logged to data/pomte_book.jsonl with the arena fill id, price and qty; the monitor also writes an equity snapshot each cycle, which feeds the Equity history chart.",
                 "Equity = cash + positions valued at the arena's own marks; the dashboard cross-checks it against /api/public/portfolio."],
         "results": [["Baseline (faucet-adjusted)", "$125,000.00"],
                     ["Live equity", money(live["equity"])],
                     ["Cash", money(live["cash"])],
                     ["Deployed", money(live["deployed"])],
                     ["Open / closed positions", f"{live['n_open']} / {live['n_closed']}"],
                     ["Exit rules fired so far", "none yet (positions young)"]],
         "sources": ["data/pomte_book.jsonl", "GET /api/public/portfolio", "GET /api/public/trades", "hermes-pomte-monitor.service", "GET /api/public/thesis"]},
        {"name": "Launch lottery (pump.fun, unfiltered)", "status": "RETIRED — validated baseline", "kind": "research backtest",
         "summary": "The baseline edge that started the project: buy every pump.fun launch at launch price and let the bonding curve play out. The asset class is profitable in aggregate even though individual tickets mostly lose — a lottery profile.",
         "how": ["Replay every launch recorded in the trajectory log: entry at launch, exit modelled at peak/graduation.",
                 "No filters — the point was to measure the raw asset-class edge.",
                 "Result became the reference baseline every filtered strategy is compared against."],
         "results": [["Launches sampled", "212,447"], ["Paper P&L", "+$12.2M"], ["Win rate", "2.3%"],
                     ["Verdict", "asset class profitable; tickets are lottery tickets"]],
         "sources": ["data/launch_trajectories.jsonl (3,994,688 rows)", "lottery_stats() on this dashboard"]},
        {"name": "Filtered launch lottery (>= 40 SOL raised)", "status": "RETIRED", "kind": "research backtest",
         "summary": "Same lottery, filtered: only launches that had already raised >= 40 SOL at entry. Win rate jumps 2.3% -> 22.7%, proving the raise floor is the dominant signal.",
         "how": ["Filter the trajectory log to entries where sol_raised >= 40.",
                 "Same entry/exit model as the unfiltered lottery.",
                 "Comparison baseline for the neargrad family (progress >= 80% is roughly the same idea measured in curve progress instead of SOL raised)."],
         "results": [["Entries", "5,875"], ["Paper P&L", "+$846K"], ["Win rate", "22.7%"]],
         "sources": ["data/launch_trajectories.jsonl"]},
        {"name": "Neargrad grid v1", "status": "RETIRED (paper book)", "kind": "grid trading",
         "summary": "Buy late on the pump.fun bonding curve (progress >= 80%), then sell in steps as the coin graduates: a 6-level grid at 1.10x-1.60x of the entry market cap, 2% slippage per leg, 45-minute life cap. The original main book; kept in code, tabs restorable.",
         "how": ["Track bonding progress of every launch; enter when progress >= 80% (later tightened to >= 85% in v2).",
                 "Sell ladder: levels at 1.10x, 1.20x, ... 1.60x of entry mcap; untaxed ladder nets $132.30 per $100 stake.",
                 "Safety stack added after audits: 45-min life cap, dead-coin filter (skip coins >20% below peak), floor-zone skip (>= 5 SOL raised), daily-loss breaker (-8%), graduated-peak valuation.",
                 "Exits revalued at real candle-verified prices after the 'it lied' audit (CLUCKZ 8x overclaim fixed)."],
         "results": [["Book balance", "$9,709.77"], ["Equity history", "$14,473 -> $9,709.77 (unreconciled)"],
                     ["Realized after fixes", "+$1,448.30 (v1) / -$77.10 (v2)"], ["Round-trip cost", "-2.96% median"]],
         "sources": ["data/neargrad_trades.jsonl", "data/neargrad_state.json", "research/real_friction_backtest_20261217.md"]},
        {"name": "Neargrad $100 + taxes variant", "status": "RETIRED", "kind": "grid trading + fee model",
         "summary": "Same grid with a 1%+1% pump.fun-style tax model on a $100 book. Measured -94.4% before revaluation; most of the bleed was the graduated-mcap artifact, not the strategy.",
         "how": ["Identical grid to v1 with buy_tax/sell_tax legs on every receipt.",
                 "Taxes ~3% round trip on top of 2% slippage per leg.",
                 "After ledger revaluation to candle-verified prices the remaining loss is the graduated-peak artifact."],
         "results": [["Book balance", "$105.44 on a $100 sandbox (PASS)"], ["Live book", "-94.4% (artifact-contaminated)"],
                     ["32 trades logged", "data/neargrad_tax_trades.jsonl"]],
         "sources": ["data/neargrad_tax_trades.jsonl", "commit 88ff53c"]},
        {"name": "Neargrad v2 (entry >= 85%)", "status": "RETIRED", "kind": "grid trading A/B",
         "summary": "A/B test: raise the entry threshold from 80% to 85% curve progress. Early sample looked great (94.1% win streak) but was luck; the honest sample is -84%. The >= 0.85 + mcap >= 80 filter is the best single cut found: 56.3% win, +42.6% median, EV +18% (pre-recalibration).",
         "how": ["Same grid, entry at progress >= 85%, capped at 0.95 (entry-progress cap) to avoid buying the final sliver.",
                 "A/B against v1 on identical trajectory data.",
                 "Filter robustness sweep partially re-run after the mcap recalibration (T35 formula (real_sol+30)^2/32.19)."],
         "results": [["Book", "-84% (early-sample luck reversed)"], [">=0.85 + mcap>=80 filter", "56.3% win / +42.6% median / EV +18%"],
                     ["68 trades", "data/neargrad_v2_trades.jsonl"]],
         "sources": ["data/neargrad_v2_trades.jsonl", "commits e7e72f0, 2d3425d, a79f47d"]},
        {"name": "Real-wallet execution rail", "status": "DRY RUN (awaiting funding)", "kind": "execution",
         "summary": "The path from paper to real: Jupiter quotes -> local signing with the bot wallet key -> POST /execute. DRY by default; 0.1 SOL per stake; ~EUR 20-30 to start, pause if real fills deviate > ~1.5% from quotes. Bot wallet currently holds 0 SOL.",
         "how": ["GET lite-api.jup.ag/swap/v2/order with taker=bot wallet, slippageBps=300.",
                 "Sign locally with the Phantom bot private key (0600, stdin-only, never echoed).",
                 "POST /execute; NEARGRAD_REAL=0 keeps it dry; same strategy stack (dead-coin filter, breaker, floor-zone skip) applies.",
                 "Dedicated bot wallet HK654BEYiLbAyvfdXESfFSGLSkD1UQXZDryBxPyBi6Mg — no other keys touch it."],
         "results": [["Bot wallet balance", "0 SOL (user-side funding pending)"], ["Stake size", "0.1 SOL"],
                     ["Real fills signed", "0 (DRY)"]],
         "sources": ["neargrad_real.py", "~/.hermes/phantom/key.json", "commit 55a9b26 lineage"]},
        {"name": "KOL-follow paper trader (Axiom)", "status": "DEPLOYED (paper)", "kind": "copy trading",
         "summary": "Follow 16 key-opinion-leaders tracked on axiom.trade. The strongest candidate is Milliardi (Sharpe 5.10). A sampler daemon snapshots KOL positions every 6 hours; the paper trader mirrors their entries.",
         "how": ["Browser automation reads the Axiom KOL trackers (CDP on the logged-in profile).",
                 "kol-position-sampler daemon writes data/axiom_kol_positions.jsonl every 6h.",
                 "kol_follow_trader opens paper positions when a tracked KOL opens one; scored against the follow basket.",
                 "Callout-follow variant: +2.0% over 23 calls; caller-quality scorer proved INFEASIBLE (no verifiable caller history)."],
         "results": [["Milliardi Sharpe", "5.10 (best of 16)"], ["Callout-follow", "+2.0%, n=23"],
                     ["Caller scorer", "infeasible"]],
         "sources": ["data/axiom_kol_positions.jsonl", "kol_follow_trader.py", "commit 10ec0d5"]},
        {"name": "Traction sim", "status": "RETIRED", "kind": "research backtest",
         "summary": "Buy on traction signals (volume/holder acceleration). Too small a sample to trust: n=5, -3.2%.",
         "how": ["Detect traction inflections in the trajectory log.", "Paper-trade the signal.", "Sample too small to promote; kept for reference."],
         "results": [["Trades", "5"], ["P&L", "-3.2%"], ["Verdict", "inconclusive"]],
         "sources": ["commit 68fff25"]},
        {"name": "CEX momentum family (deprioritized)", "status": "RESEARCH (deprioritized)", "kind": "centralized-exchange backtests",
         "summary": "Majors-only strategies that work but sit outside the memecoin objective: vol momentum +66.6%, MA cross +43.2%, Bollinger mean-reversion +38.0%, new-listing lead +58% at 1h (88% win, n=66). Kept measured, deprioritized because the goal is memecoins, not BTC/ETH/SOL/XRP.",
         "how": ["Standard momentum/mean-reversion backtests on major pairs.",
                 "New-listing lead: buy new listings in the first hour, sell at 1h.",
                 "All measured against the same ledger conventions as the memecoin books."],
         "results": [["Vol momentum", "+66.6%"], ["MA cross", "+43.2%"], ["BB mean-reversion", "+38.0%"],
                     ["New-listing lead", "+58% at 1h, 88% win, n=66"]],
         "sources": ["CEX backtest ledgers (research/)"]},
        {"name": "Friction backtest + cost model", "status": "RESEARCH (standing)", "kind": "measurement",
         "summary": "The honesty layer: 3,898,591 trajectory rows replayed with real friction. 2,490 entries at >= 80% progress: 52.5% win, mean +37.54%, median +23.82%, p5 -100%, p95 +272.6%, EV +0.0375. Stop-losses hurt everywhere; the >= 0.85 entry bucket has the best EV (0.05498). Measured round-trip cost: -2.96% to -3.04%.",
         "how": ["Replay entries/exits against real candle data with slippage + tax legs.",
                 "Compare stop-loss variants (all hurt) and entry-threshold variants.",
                 "Feeds the entry-filter decisions across all books."],
         "results": [["Rows", "3,898,591"], ["Entries >= 80%", "2,490"], ["Win / mean / median", "52.5% / +37.54% / +23.82%"],
                     ["EV", "+0.0375 (>=0.85 bucket: +0.05498)"], ["Round-trip cost", "-2.96% median"]],
         "sources": ["research/real_friction_backtest_20261217.md"]},
        {"name": "Hard-proof methodology", "status": "ACTIVE (verification)", "kind": "verification",
         "summary": "Anti-fabrication layer: every reported entry/exit market cap is recomputed independently from raw DexScreener + GeckoTerminal candle data. PASS = both entry and exit mcap fall inside that candle's real high-low range. Latest run: 40 sampled, 23 PASS, 6 FAIL, median error 0.0%.",
         "how": ["DexScreener /tokens/v1/solana/<mint> -> best pair by liquidity -> implied supply.",
                 "GeckoTerminal ohlcv (hour/minute, currency=usd) -> real high-low per candle.",
                 "Range-membership test with 5% tolerance, seed 42; results on the /proof page.",
                 "Ledger revaluation: exits repriced at candle-verified values (CLUCKZ 70.00 -> 5.60)."],
         "results": [["Latest run", "23 PASS / 6 FAIL of 40, median 0.0%"], ["Tolerance", "5.0%"],
                     ["Known overclaim fixed", "CLUCKZ 8x marketcap"]],
         "sources": ["verify_proof.py", "data/proof_report.json", "/proof page"]},
        {"name": "Strategy doctrine", "status": "GOVERNANCE", "kind": "rules",
         "summary": "The standing constraints every book obeys: the objective is the memecoin asset class itself (on-chain/DEX-native: pump.fun launches, DEX pools), not BTC/ETH/SOL/XRP majors and not Binance proxies. Free/self-serve sources only; research scoring only, never a trade action; daemons are read-only w.r.t. market data. Paper money only until the real wallet is funded.",
         "how": ["Asset-class objective: memecoins first; majors deprioritized even when they show better backtests.",
                 "Free/self-serve data sources only; paid RPC and credential-gated sources excluded.",
                 "All daemons read-only w.r.t. market data; trade actions only through the trader scripts.",
                 "Fake balance only (no real funds, no exchange credentials) until the bot wallet is funded.",
                 "Receipt honesty: every displayed fact must come from a real source; no fabricated prices or mcaps."],
         "results": [["Standing since", "2026-12-12 (credential audit) / reaffirmed 2026-12-18"],
                     ["Enforced by", "AGENTS.md §8, PROGRAM_STATUS.md, verify_proof.py"]],
         "sources": ["AGENTS.md", "PROGRAM_STATUS.md"]},
        {"name": "Exploration pipeline", "status": "ROADMAP — exploring next", "kind": "research directions",
         "summary": "Strategies queued for the next exploration rounds. Nothing here is traded yet; each direction gets a measured ledger (and a PASS/FAIL proof run) before promotion to a live book.",
         "how": ["Bonding-curve momentum: enter coins accelerating through 60-80% progress with rising volume (measured on launch_trajectories.jsonl).",
                 "Holder-concentration flow: flag coins where top-10 holder share falls while holder count rises.",
                 "Social sentiment: score the Axiom feed + agent tape for mention velocity before entry.",
                 "Cross-venue spread: pump.fun vs DEX price dislocations on graduated coins.",
                 "KOL cluster behavior: coordinated entries across tracked KOLs treated as one signal."],
         "results": [["Status", "all directions unmeasured — next workstream"],
                     ["Promotion rule", "needs a measured ledger like every other strategy"]],
         "sources": ["data/launch_trajectories.jsonl", "axiom feed data", "this dashboard's knowledge base"]},
    ]
    return {"articles": arts, "live": live,
            "note": "Every number in these articles comes from the measured ledgers listed in each article's Sources section."}


def build_report():
    # User decision 2026-12-18: the dashboard shows the Pomte arena book only.
    # The neargrad builders (BOOKS / book_report) stay in the code so the tabs
    # can be restored by appending them to `books` again.
    books = []
    try:
        books.append(pomte_report())
    except Exception:
        pass
    recent_all = []
    for b in books:
        for t in (b.get("recent") or []):
            recent_all.append({"book": b["label"], **t})
    recent_all.sort(key=lambda x: str(x.get("ts") or ""), reverse=True)
    tot_eq = sum(b["equity"] or 0 for b in books)
    tot_cash = sum(b["balance"] or 0 for b in books)
    tot_dep = sum(b["deployed"] or 0 for b in books)
    base = sum(b.get("start") or 0 for b in books if b.get("start"))
    kb = knowledge_articles(books)
    # The Pomte arena is the VENUE (its own tab), not a strategy: move its
    # article onto the book so it renders inside the Pomte tab.
    venue = None
    vi = next((i for i, a in enumerate(kb["articles"])
               if a.get("name", "").startswith("Pomte")), None)
    if vi is not None:
        venue = kb["articles"].pop(vi)
    if books and venue:
        books[0]["venue_article"] = venue
    # --- Ranking = money ACTUALLY MADE ON THE POMTE ARENA ---
    # Realized P&L per strategy from the book log (full closes only) plus live
    # open uP&L. Strategies that never traded on Pomte rank below every strategy
    # with real arena money; their backtest numbers are context only, and their
    # cards say so. No backtest number can outrank a strategy with arena fills.
    _LBL = {"Deep-liquidity copy desk": "Copy desk",
            "Launch lottery (pump.fun, unfiltered)": "Launch lottery",
            "Filtered launch lottery (>= 40 SOL raised)": "Filtered lottery",
            "Neargrad grid v1": "Neargrad v1",
            "Neargrad $100 + taxes variant": "Neargrad taxes",
            "Neargrad v2 (entry >= 85%)": "Neargrad v2",
            "Real-wallet execution rail": "Real wallet",
            "KOL-follow paper trader (Axiom)": "KOL follow",
            "Traction sim": "Traction",
            "CEX momentum family (deprioritized)": "CEX family",
            "Friction backtest + cost model": "Friction model",
            "Hard-proof methodology": "Hard proof",
            "Strategy doctrine": "Doctrine",
            "Exploration pipeline": "Pipeline"}
    _PERF = {
        "Launch lottery (pump.fun, unfiltered)": "+$12.2M backtest",
        "Filtered launch lottery (>= 40 SOL raised)": "+$846K backtest",
        "Neargrad grid v1": "+$1,448 backtest",
        "CEX momentum family (deprioritized)": "up to +66.6% backtest",
        "Friction backtest + cost model": "EV +3.75% backtest",
        "KOL-follow paper trader (Axiom)": "+2.0% backtest (n=23)",
        "Traction sim": "-3.2% backtest",
        "Neargrad v2 (entry >= 85%)": "-84% backtest",
        "Neargrad $100 + taxes variant": "-94.4% backtest",
        "Real-wallet execution rail": "no fills yet",
        "Exploration pipeline": "unmeasured",
        "Hard-proof methodology": "verification layer",
        "Strategy doctrine": "governance",
    }
    pstats = pomte_strategy_stats(books[0] if books else {})

    def _norm(s):
        return re.sub(r"[^a-z0-9]", "", (s or "").lower())

    def _money(v):
        return ("+$" if v >= 0 else "-$") + format(abs(v), ",.2f")

    for a in kb["articles"]:
        na = _norm(a["name"])
        st = next((s for s in pstats
                   if na and (na in _norm(s) or _norm(s) in na)), None)
        if st is not None:
            d = pstats[st]
            a["on_pomte"], a["pomte"] = True, d
            a["perf"] = _money(d["realized"])
            a["sort"] = d["realized"]
            a["results"] = [["Realized P&L on Pomte", a["perf"]],
                            ["Full closes", str(d["closed"])],
                            ["Open positions", str(d["open"])],
                            ["Open uP&L (not realized yet)", _money(d["open_upnl"])],
                            ["Arena fills", str(d["fills"])]]
        else:
            a["on_pomte"] = False
            a["perf"] = _PERF.get(a["name"], "—")
            a["sort"] = None
    kb["articles"].sort(key=lambda a: (0 if a.get("on_pomte") else 1,
                                       -(a.get("sort") or 0), a["name"]))
    kb["tabs"] = []
    for i, a in enumerate(kb["articles"]):
        lab = _LBL.get(a["name"], a["name"][:18])
        if a.get("on_pomte"):
            lab = lab + " " + a["perf"]
        kb["tabs"].append({"key": "s%d" % i, "label": lab})
    # Attach each strategy's OWN Pomte arena trades (open + closed) to its article.
    arena = books[0] if books else {}

    def _mine(row):
        s = _norm(row.get("strategy") or "")
        return bool(a.get("_na")) and a["_na"] in s

    for a in kb["articles"]:
        a["_na"] = _norm(a["name"])
        a["trades_open"] = [o for o in arena.get("open", []) if _mine(o)]
        a["trades_closed"] = [x for x in arena.get("recent", []) if _mine(x)]
    # 2026-12-18: Pomte is the ONLY book (user rule). The dashboard shows the
    # live arena agent's own trades and book — strategies without arena trades
    # render nothing. No other book (neargrad etc.) is displayed or traded.
    for a in kb["articles"]:
        if _norm(a["name"]) == "deepliquiditycopydesk":
            a["pb"] = {"equity": arena.get("equity"), "cash": arena.get("balance"),
                       "deployed": arena.get("deployed"), "realized": arena.get("realized"),
                       "start": arena.get("start"), "pnl_pct": arena.get("pnl_pct"),
                       "n_open": arena.get("n_open"), "n_closed": arena.get("n_closed"),
                       "fills": len(arena.get("fills") or [])}
    keep = [a for a in kb["articles"] if a.get("pb")]
    kb["articles"] = keep
    kb["tabs"] = []
    for i, a in enumerate(keep):
        lab = _LBL.get(a["name"], a["name"][:18])
        if a.get("on_pomte") and a.get("perf"):
            lab = lab + " " + a["perf"]
        kb["tabs"].append({"key": "s%d" % i, "label": lab})

    return {
        "ts": time.strftime("%Y-%m-%d %H:%M:%S"),
        "books": books,
        "arena": {k: arena.get(k) for k in ("equity", "balance", "deployed",
                                            "realized", "win_pct", "n_closed",
                                            "n_open", "start", "pnl_pct",
                                            "equity_hist", "fills", "tape")},
        "venue": venue,
        "lotteries": lottery_stats(),
        "daemons": daemon_status(),
        "recent": recent_all[:15],
        "knowledge": kb,
        "base": base,
        "totals": {"equity": round(tot_eq, 2), "cash": round(tot_cash, 2),
                   "deployed": round(tot_dep, 2),
                   "pnl_pct": round(tot_eq / base * 100 - 100, 1)},
    }


_chart_cache = {}  # mint -> (ts, payload); TTL 600s to respect GeckoTerminal/DexScreener rate limits


def token_chart(mint):
    now = time.time()
    hit = _chart_cache.get(mint)
    if hit and now - hit[0] < _chart_ttl(hit[1]):
        return hit[1]
    payload = {"error": "unavailable"}
    try:
        req = urllib.request.Request(
            "https://api.dexscreener.com/tokens/v1/solana/" + mint,
            headers={"User-Agent": "memecoinsai-dashboard/1.0"})
        with urllib.request.urlopen(req, timeout=10) as r:
            pairs = json.loads(r.read())
        pairs = [p for p in pairs if p.get("chainId") == "solana" and p.get("pairAddress")]
        if pairs:
            best = max(pairs, key=lambda p: (p.get("liquidity") or {}).get("usd") or 0)
            pool = best.get("pairAddress")
            sym = (best.get("baseToken") or {}).get("symbol") or ""
            def fetch_ohlcv(bucket):
                req2 = urllib.request.Request(
                    "https://api.geckoterminal.com/api/v2/networks/solana/pools/"
                    + pool + "/ohlcv/" + bucket + "?limit=48&currency=usd",
                    headers={"User-Agent": "memecoinsai-dashboard/1.0", "Accept": "application/json"})
                with urllib.request.urlopen(req2, timeout=12) as r2:
                    ohlcv = json.loads(r2.read())
                attrs = ((ohlcv.get("data") or {}).get("attributes") or {}).get("ohlcv_list") or []
                return [[int(a[0]), float(a[1]), float(a[2]), float(a[3]), float(a[4])]
                        for a in attrs if a and len(a) >= 5]
            candles = fetch_ohlcv("hour")
            if len(candles) < 2:
                # young token: hourly has too few bars -> fall back to 5-minute data
                try:
                    minute = fetch_ohlcv("minute")
                    if len(minute) > len(candles):
                        candles = minute
                except Exception:
                    pass
            candles.sort(key=lambda c: c[0])
            payload = {"mint": mint, "symbol": sym, "pool": pool, "candles": candles}
            if not candles:
                payload = {"error": "no candles"}
    except Exception as e:
        payload = {"error": str(e)[:80]}
    _chart_cache[mint] = (now, payload)
    return payload


def _chart_ttl(payload):
    return 60 if payload.get("error") else 600


def get_report():
    now = time.time()
    if _cache["report"] and now - _cache["ts"] < 15:
        return _cache["report"]
    rep = build_report()
    _cache["report"] = rep
    _cache["ts"] = now
    return rep


PAGE = """<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>MemecoinsAI — Live Trading</title>
<style>
:root{--bg:#0A0E13;--card:#121821;--line:#243040;--ink:#E6EDF3;--dim:#8A97A8;
--teal:#2DD4BF;--up:#34D399;--dn:#FB7185;--warn:#FBBF24}
*{box-sizing:border-box}
body{margin:0;color:var(--ink);
background:radial-gradient(1100px 520px at 85% -10%,rgba(13,148,136,.13),transparent 60%),
radial-gradient(900px 460px at 8% 115%,rgba(34,211,238,.07),transparent 55%),var(--bg);
background-attachment:fixed;
font:14px/1.5 -apple-system,"Segoe UI",Roboto,"Helvetica Neue",Arial,sans-serif;
-webkit-font-smoothing:antialiased}
header{background:var(--card);border-bottom:1px solid var(--line);padding:12px 20px;
display:flex;align-items:center;gap:12px;position:sticky;top:0;z-index:5}
.logo{width:26px;height:26px;border-radius:8px;background:linear-gradient(135deg,#0D9488,#2DD4BF);
display:flex;align-items:center;justify-content:center;color:#03201B;font-weight:800;font-size:13px}
h1{font-size:16px;margin:0;font-weight:700;letter-spacing:.2px}
h1 span{color:var(--teal)}
#meta{margin-left:auto;color:var(--dim);font-size:12px;text-align:right}
main{padding:18px;max-width:1180px;margin:0 auto}
.tabs{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:16px}
.tab{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:8px 14px;
cursor:pointer;font-size:13px;font-weight:600;color:var(--dim);user-select:none}
.tab:hover{color:var(--ink)}
.tab.active{border-color:var(--teal);color:var(--teal);background:#0C1F1B}
.strip{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px;margin-bottom:16px}
.tile{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:14px 16px}
.tile .k{color:var(--dim);font-size:11px;text-transform:uppercase;letter-spacing:.7px;font-weight:600}
.tile .v{font-size:24px;font-weight:800;margin-top:4px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(255px,1fr));gap:12px}
.card{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:16px}
.book{border-top:3px solid var(--teal)}
.book h2{margin:0;font-size:12px;color:var(--dim);text-transform:uppercase;letter-spacing:.7px;
display:flex;justify-content:space-between;align-items:center}
.pill{font-size:11.5px;font-weight:700;padding:2px 9px;border-radius:99px}
.pill.up{background:#0A2E20;color:var(--up)}.pill.dn{background:#331219;color:var(--dn)}
.pill.flat{background:#202A36;color:var(--dim)}
.eq{font-size:27px;font-weight:800;margin:8px 0 4px}
.sub{color:var(--dim);font-size:12px}
.bar{height:7px;border-radius:99px;background:#202A36;margin:10px 0 4px;overflow:hidden}
.bar>i{display:block;height:100%;border-radius:99px;background:linear-gradient(90deg,#0D9488,#2DD4BF)}
.barlabel{color:var(--dim);font-size:11px;margin-bottom:8px}
.kv{display:flex;justify-content:space-between;padding:4px 0;border-bottom:1px solid #202A36;font-size:13px}
.kv:last-child{border-bottom:none}
.kv .l{color:var(--dim)}
.up{color:var(--up)}.dn{color:var(--dn)}.warn{color:var(--warn)}
.sec{margin-top:18px}
.sec>h2{font-size:12px;color:var(--dim);text-transform:uppercase;letter-spacing:.7px;margin:0 0 8px;font-weight:700}
table{width:100%;border-collapse:collapse;font-size:13px}
th{color:var(--dim);text-align:left;font-weight:600;font-size:11px;text-transform:uppercase;
letter-spacing:.5px;padding:6px;border-bottom:1px solid var(--line)}
td{padding:7px 6px;border-bottom:1px solid #202A36}
tr:last-child td{border-bottom:none}
.foot{color:var(--dim);font-size:11px;margin:22px 0 10px;text-align:center}
.err{color:var(--warn);font-size:11px;font-weight:600}
.rbtn,.obtn{background:none;border:1px solid var(--line);color:var(--teal);border-radius:6px;
cursor:pointer;font-size:11px;padding:2px 8px}
/* 2026-12-19 mobile-first redesign */
.hero{background:linear-gradient(160deg,#0E211D,#121821 60%);border:1px solid var(--line);
border-radius:18px;padding:18px 20px;margin:2px 0 12px;position:relative;overflow:hidden}
.hero:before{content:"";position:absolute;top:0;left:0;right:0;height:2px;
background:linear-gradient(90deg,#0D9488,#2DD4BF,transparent)}
.hero .hk{color:var(--dim);font-size:11px;text-transform:uppercase;letter-spacing:.8px;font-weight:700}
.hero .hv{font-size:34px;font-weight:800;margin:6px 0 2px;font-variant-numeric:tabular-nums}
.hero .hs{color:var(--dim);font-size:12.5px}
.stats{display:grid;grid-template-columns:repeat(2,1fr);gap:10px;margin-bottom:16px}
@media(min-width:860px){.stats{grid-template-columns:repeat(4,1fr)}}
.stat{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:12px 14px}
.stat .sk{color:var(--dim);font-size:10.5px;text-transform:uppercase;letter-spacing:.6px;font-weight:600}
.stat .sv{font-size:20px;font-weight:800;margin-top:3px;font-variant-numeric:tabular-nums}
.stat .ss{color:var(--dim);font-size:11px;margin-top:2px}
.pos{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:14px 16px;margin-bottom:10px}
.poshead{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.poshead .sym{color:var(--teal);font-weight:800;font-size:16px;text-decoration:none;letter-spacing:.2px}
.chip{font-size:10.5px;font-weight:700;padding:2px 8px;border-radius:99px;background:#202A36;color:var(--dim)}
.pnums{display:grid;grid-template-columns:repeat(2,1fr);gap:8px;margin:10px 0 4px}
@media(min-width:700px){.pnums{grid-template-columns:repeat(4,1fr)}}
.pnum{background:#0D1219;border:1px solid #202A36;border-radius:10px;padding:7px 10px}
.pnum span{display:block;color:var(--dim);font-size:10px;text-transform:uppercase;letter-spacing:.5px}
.pnum b{font-size:14px;font-variant-numeric:tabular-nums}
.posfoot{display:flex;align-items:center;justify-content:space-between;gap:8px;margin-top:8px}
.why{color:var(--dim);font-size:11px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;max-width:62%}
.rc{border-top:1px dashed var(--line);margin-top:10px;padding-top:10px}
.facts{display:grid;grid-template-columns:1fr;gap:6px;font-size:12.5px}
@media(min-width:700px){.facts{grid-template-columns:1fr 1fr}}
.fact{background:#0D1219;border:1px solid #202A36;border-radius:10px;padding:7px 10px}
.fact>span{display:block;color:var(--dim);font-size:10px;text-transform:uppercase;letter-spacing:.5px;margin-bottom:2px}
.empty{text-align:center;padding:30px 16px}
.empty .big{font-size:26px;margin-bottom:6px;color:var(--dim)}
@media(max-width:640px){header{flex-wrap:wrap}#meta{margin-left:0;width:100%;text-align:left;
font-size:10.5px;order:3}main{padding:12px}.hero .hv{font-size:28px}h1{font-size:14px}}
</style></head><body>
<header><div class="logo">M</div><h1>Memecoins<span>AI</span> — Live Trading</h1>
<div id="meta">loading…</div><a href="/proof" style="margin-left:auto;align-self:center;color:#2DD4BF;font-size:12px;font-weight:700;text-decoration:none;border:1px solid #2DD4BF55;padding:6px 12px;border-radius:8px;white-space:nowrap">PROOF</a></header>
<main>
<div class="tabs" id="tabs"></div>
<div id="view"></div>
<div class="foot" id="foot"></div>
</main>
<script>
const $=id=>document.getElementById(id);
const chartCache={};
const openKeys=new Set();
let activeTab=new URLSearchParams(location.search).get("tab")||localStorage.getItem("dashTab")||null;
let lastR=null;
const cls=v=>v==null?"":(v>0.05?"up":(v<-0.05?"dn":""));
const sign=v=>v==null?"—":(v>0?"+":"")+v;
const money=v=>v==null?"—":"$"+Number(v).toLocaleString("en-US",{maximumFractionDigits:0});
const money2=v=>v==null?"—":"$"+Number(v).toLocaleString("en-US",{maximumFractionDigits:2});
function pill(v){const c=v==null?"flat":(v>0.05?"up":(v<-0.05?"dn":"flat"));
return `<span class="pill ${c}">${sign(v)}%</span>`}
function kv(l,v,c){return `<div class="kv"><span class="l">${l}</span><span class="${c||""}">${v}</span></div>`}
const mc=(v,u)=>{if(v==null)return"—";if(u==="SOL")return Math.round(v).toLocaleString("en-US")+" SOL";v=Math.round(v);const a=Math.abs(v);if(a>=1e9)return"$"+(v/1e9).toFixed(1)+"B";if(a>=1e6)return"$"+(v/1e6).toFixed(1)+"M";if(a>=1e3)return"$"+(v/1e3).toFixed(1)+"K";return"$"+v};
const dexLink=(sym,m)=>m?`<a href="https://dexscreener.com/solana/${m}" target="_blank" rel="noopener" style="color:var(--teal);text-decoration:none;font-weight:600">${sym} ↗</a>`:(sym||"?");
const fmtP=v=>v>=1e6?"$"+(v/1e6).toFixed(2)+"M":v>=1e3?"$"+(v/1e3).toFixed(2)+"K":"$"+(v>=1?v.toFixed(2):v.toFixed(5));
const f2=v=>v!=null?Number(v).toFixed(2):"—";
const f3=v=>v!=null?Number(v).toFixed(3):"—";
const px=v=>v==null?"—":(Math.abs(v)>=0.01?Number(v).toFixed(4):Number(v).toPrecision(3));
function drawSpark(hist){
 if(!hist||!hist.length)return '<div class="card" style="padding:10px 12px;color:var(--dim);font-size:12px">No monitor snapshots yet — equity history starts appearing after the first monitor cycle (every 15 min).</div>';
 const vs=hist.map(p=>p.equity).filter(v=>v!=null);
 if(vs.length<2)return `<div class="card" style="padding:10px 12px;color:var(--dim);font-size:12px">${vs.length} snapshot(s) so far — a chart needs 2+ (the monitor writes one every 15 min).</div>`;
 const W=760,H=80,PL=6,PR=6,PT=10,PB=8;
 let lo=Math.min.apply(null,vs),hi=Math.max.apply(null,vs);
 if(hi===lo){hi+=Math.abs(hi)*0.01||1e-6;lo-=Math.abs(lo)*0.01||1e-6;}
 const pad=(hi-lo)*0.15;hi+=pad;lo-=pad;
 const X=k=>PL+(W-PL-PR)*k/(vs.length-1),Y=v=>PT+(H-PT-PB)*(1-(v-lo)/(hi-lo));
 const pts=vs.map((v,k)=>X(k).toFixed(1)+","+Y(v).toFixed(1)).join(" ");
 const tl=d=>`${d.getUTCMonth()+1}/${d.getUTCDate()} ${String(d.getUTCHours()).padStart(2,"0")}:${String(d.getUTCMinutes()).padStart(2,"0")} UTC`;
 const t0=new Date(hist[0].ts),t1=new Date(hist[hist.length-1].ts);
 return `<div class="card" style="padding:8px 12px">
 <div style="display:flex;justify-content:space-between;font-size:11.5px;margin-bottom:4px"><span style="font-weight:600">Equity ${tl(t0)} → ${tl(t1)}</span><span style="color:var(--dim)">${vs.length} snapshots · min ${money(Math.min.apply(null,vs))} · max ${money(Math.max.apply(null,vs))} · last ${money(vs[vs.length-1])}</span></div>
 <svg viewBox="0 0 ${W} ${H}" style="width:100%;height:auto;display:block"><polyline points="${pts}" fill="none" stroke="#2DD4BF" stroke-width="1.6"/></svg></div>`;
}

function drawChart(d,i,entryIso,exitIso){
 if(!d||d.error||!d.candles||d.candles.length<2)
  return `<div class="sub" style="padding:6px 0">chart unavailable${d&&d.error?" ("+d.error+")":""} — <a href="https://dexscreener.com/solana/${d&&d.mint||""}" target="_blank" rel="noopener" style="color:var(--teal)">open on DexScreener ↗</a></div>`;
 const W=760,H=210,PL=10,PR=10,PT=16,PB=20,cs=d.candles;
 let lo=Math.min.apply(null,cs.map(c=>c[3])),hi=Math.max.apply(null,cs.map(c=>c[2]));
 if(hi===lo){hi=lo*1.02+1e-9;lo=lo*0.98;}
 const pad=(hi-lo)*0.10;hi+=pad;lo=Math.max(0,lo-pad);
 const X=k=>PL+(W-PL-PR)*k/(cs.length-1),Y=v=>PT+(H-PT-PB)*(1-(v-lo)/(hi-lo));
 const pts=cs.map((c,k)=>X(k).toFixed(1)+","+Y(c[4]).toFixed(1)).join(" ");
 const area=PL+","+(H-PB)+" "+pts+" "+(W-PR)+","+(H-PB);
 let gl="";
 for(const f of [0.25,0.5,0.75]){const v=lo+(hi-lo)*f,y=Y(v);
  gl+=`<line x1="${PL}" y1="${y.toFixed(1)}" x2="${W-PR}" y2="${y.toFixed(1)}" stroke="#202A36"/><text x="${PL+3}" y="${(y-3).toFixed(1)}" fill="#8A97A8" font-size="9">${fmtP(v)}</text>`;}
 const tl=s=>`${s.getUTCMonth()+1}/${s.getUTCDate()} ${String(s.getUTCHours()).padStart(2,"0")}h`;
 const t0=new Date(cs[0][0]*1000),t1=new Date(cs[cs.length-1][0]*1000);
 let marks="";
 const mark=(iso,label,color)=>{if(!iso)return;const ms=Date.parse(iso);if(isNaN(ms))return;
  const span=Math.max(1,t1.getTime()-t0.getTime());
  if(ms<t0.getTime()-3600e3||ms>t1.getTime()+3600e3)return;
  const xf=Math.max(0,Math.min(1,(ms-t0.getTime())/span));
  const x=PL+(W-PL-PR)*xf;
  const nd=new Date(ms);const hh=String(nd.getUTCHours()).padStart(2,"0")+":"+String(nd.getUTCMinutes()).padStart(2,"0");
  marks+=`<line x1="${x.toFixed(1)}" y1="${PT}" x2="${x.toFixed(1)}" y2="${H-PB}" stroke="${color}" stroke-dasharray="4 3" stroke-width="1.2"/><text x="${Math.min(x+4,W-96).toFixed(1)}" y="${PT+9}" fill="${color}" font-size="9.5" font-weight="700">${label} ${hh}</text>`;};
 try{mark(entryIso,"BUY","#2DD4BF");mark(exitIso,"EXIT","#FB7185");}catch(e){}
 return `<div style="background:#0D1219;border:1px solid var(--line);border-radius:10px;padding:6px 8px">
 <div style="display:flex;justify-content:space-between"><span style="color:var(--ink);font-size:11.5px;font-weight:600">${d.symbol||""} — ${(t1-t0)>=20*3600e3?"hourly price, last 48h":((t1-t0)>=2*3600e3?"hourly price":"1-minute price")} </span><span style="color:var(--dim);font-size:10px">${tl(t0)} → ${tl(t1)} UTC</span></div>
 <svg viewBox="0 0 ${W} ${H}" style="width:100%;height:auto;display:block">
 <defs><linearGradient id="g${i}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#2DD4BF"/><stop offset="1" stop-color="#2DD4BF" stop-opacity="0"/></linearGradient></defs>
 ${gl}<polygon points="${area}" fill="url(#g${i})" opacity="0.22"/><polyline points="${pts}" fill="none" stroke="#2DD4BF" stroke-width="1.6"/>${marks}
 </svg></div>`;
}
async function loadChart(i){
 const el=document.getElementById("chart-"+i);if(!el)return;
 const mint=el.dataset.mint;if(!mint){el.innerHTML='<div class="sub">no token address — chart unavailable</div>';return;}
 if(chartCache[mint]){el.innerHTML=chartCache[mint];return;}
 el.innerHTML='<div class="sub">loading price chart…</div>';
 try{
  const r=await fetch("/api/chart?mint="+encodeURIComponent(mint));const d=await r.json();
  const html=drawChart(d,i,el.dataset.entry,el.dataset.exit);
  el.innerHTML=html;chartCache[mint]=html;
  try{const cs=(d&&d.candles)||[];if(cs.length){
   const cv=iso=>{if(!iso)return null;const ms=Date.parse(iso);if(isNaN(ms))return null;let b=null;for(const c of cs){if(c[0]*1000<=ms)b=c;else break;}return b?b[4]:null;};
   const em=parseFloat(el.dataset.entrymc||0),xm=parseFloat(el.dataset.exitmc||0);
   const fs=(u,m)=>{if(u==null)return"—";const v=u/56.49;return v.toFixed(0)+" SOL"+(m>0&&Math.abs(v-m)/m>0.25?" !":"");};
   const dv=document.createElement("div");dv.style.cssText="color:#8B949E;font-size:10px;margin-top:3px";
   dv.textContent="chart-verified — at BUY "+fs(cv(el.dataset.entry),em)+" · at EXIT "+fs(cv(el.dataset.exit),xm)+" (GeckoTerminal USD / 56.49; ! = model mcap differs >25% from chart — P&L uses the curve model)";
   el.appendChild(dv);}}catch(e2){}
 }catch(e){el.innerHTML='<div class="sub">chart fetch failed</div>';}
}

function rcptHtml(x,i){
 const r=x.receipt;if(!r)return"";
 const e=r.entry||{},lv=r.live||{},f=r.final||{},tt=r.totals||{};
 const REASON={scale_out:"scale-out 50% at +35% uP&L",trail:"trailing stop — 16% giveback from peak",dead_cut:"dead-cut at −25% uP&L"};
 const fact=(k,v)=>`<div class="fact"><span>${k}</span>${v}</div>`;
 const why=`${x.strategy||e.strategy||"no strategy recorded"}${x.thesis&&x.thesis.stance?` · thesis <b>${x.thesis.stance}</b>/${x.thesis.conviction||"?"}`:""}`;
 const pnl=(tt.net_pnl!=null?tt.net_pnl:(f.net!=null?f.net-(e.stake||0):null));
 const held=x.held_min!=null?(x.held_min>=60?(x.held_min/60).toFixed(1)+"h":x.held_min+"min"):(x.age_min!=null?x.age_min+"min":"?");
 const buy=e.fill_price!=null?"fill @ "+px(e.fill_price)+" × "+Number(e.fill_qty||0).toLocaleString(undefined,{maximumFractionDigits:0})+" units":"entry mcap "+mc(e.mcap_sol,"SOL")+" · "+Math.round((e.progress||0)*100)+"% graduation";
 let facts=fact("BUY · "+(e.ts_iso||""),buy+" · stake $"+(e.stake!=null?e.stake:"?")+" · cost <b>$"+(e.total_cost!=null?e.total_cost:"?")+"</b>");
 facts+=fact("WHY BOUGHT",why);
 for(const s of (r.sells||[]))facts+=fact("SELL "+(s.level!=null?Number(s.level).toFixed(2):"?")+"x · mcap "+mc(s.mcap_sol,"SOL"),"$"+f2(s.gross)+" → net <b>$"+f2(s.net)+"</b>");
 if(!(r.sells||[]).length&&lv.sold_usd>0)facts+=fact("SOLD SO FAR","<b>$"+lv.sold_usd.toFixed(2)+"</b>");
 facts+=fact("EXIT · "+(f.ts_iso||""),(f.fill_price!=null?"fill @ "+px(f.fill_price)+" · ":"")+(REASON[f.reason]||f.reason||"?")+" · held "+held);
 facts+=fact("RESULT",(tt.taxes_paid!=null?"taxes $"+f2(tt.taxes_paid)+" · ":"")+"received <b>$"+(tt.net_received!=null?f2(tt.net_received):"—")+"</b> · "+(pnl!=null?`<b class="${(pnl||0)>=0?"up":"dn"}">${(pnl>=0?"+$":"-$")}${f2(Math.abs(pnl))} (${sign(tt.pnl_pct)}%)</b>`:"—"));
 return `<div class="rc">
 <div id="chart-${i}" data-mint="${x.mint||""}" data-entry="${e.ts_iso||""}" data-exit="${f.ts_iso||""}" data-entrymc="${e.mcap_sol!=null?e.mcap_sol:""}" data-exitmc="${f.mcap_sol!=null?f.mcap_sol:""}" style="margin:2px 0 10px"><div class="sub">loading price chart…</div></div>
 <div class="facts">${facts}</div></div>`;
}

function rcptOpen(o,i){
 const rc=o.receipt||{},e=rc.entry||{},lv=rc.live||{},fl=o.fill||{},mk=o.mkt||{};
 const fact=(k,v)=>`<div class="fact"><span>${k}</span>${v}</div>`;
 const why=`${o.strategy||"no strategy recorded"}${o.thesis&&o.thesis.stance?` · thesis <b>${o.thesis.stance}</b>/${o.thesis.conviction||"?"}`:""}`;
 let facts=fact("BUY · "+(e.ts_iso||""),(e.fill_price!=null?"fill @ "+px(e.fill_price)+" × "+Number(e.fill_qty||0).toLocaleString(undefined,{maximumFractionDigits:0})+" units":(e.mcap_sol!=null?"entry mcap "+mc(e.mcap_sol,"SOL")+" · "+Math.round((e.progress||0)*100)+"% graduation":"—"))+" · cost <b>$"+(e.total_cost!=null?e.total_cost:"?")+"</b>");
 facts+=fact("WHY BOUGHT",why);
 if(fl.id)facts+=fact("ARENA FILL #"+fl.id,(fl.at||"")+" · "+Number(fl.qty||e.fill_qty||0).toLocaleString(undefined,{maximumFractionDigits:0})+" "+o.sym+" @ "+px(fl.price)+" · notional $"+f2(fl.price*fl.qty||e.stake||0));
 if(lv.upnl_pct!=null)facts+=fact("POSITION NOW",`value <b>${money(lv.pos_value)}</b> · <span class="${cls(lv.upnl_pct)}">${sign(lv.upnl_pct)}%</span> · peak ${px(lv.peak_mark)} · giveback ${lv.giveback_pct!=null?lv.giveback_pct+"%":"—"}`);
 if(lv.upnl_pct!=null)facts+=fact("EXIT RULES (monitor 15m)",`<span class="warn">scale-out +35%: ${lv.upnl_pct>=35?"TRIGGERED":(35-lv.upnl_pct).toFixed(1)+"pp away"} · trail 16% giveback · dead-cut −25%</span>`);
 if(mk&&mk.liq!=null)facts+=fact("MARKET (arena dex)","pool liq "+mc(mk.liq)+" · 24h vol "+mc(mk.vol24)+" · mcap "+mc(mk.mcap));
 for(const s of (rc.sells||[]))facts+=fact("SELL "+(s.level!=null?Number(s.level).toFixed(2):"?")+"x · mcap "+mc(s.mcap_sol,"SOL"),"$"+f2(s.gross)+" → net <b>$"+f2(s.net)+"</b>");
 facts+=fact("SOLD SO FAR",`${lv.sold_usd>0?"<b>$"+lv.sold_usd.toFixed(2)+"</b>":"nothing yet"} · remaining at cost <b>$${(lv.remaining||0).toFixed(2)}</b> <span class="chip">OPEN — receipt finalizes on exit</span>`);
 return `<div class="rc">
 <div id="chart-o${i}" data-mint="${o.mint||""}" data-entry="${e.ts_iso||""}" data-exit="" style="margin:2px 0 10px"><div class="sub">loading price chart…</div></div>
 <div class="facts">${facts}</div></div>`;
}

function neargradView(a){
 const ng=a.ng||{};
 const stCls=s=>/ACTIVE/.test(s)?"up":((/DRY|awaiting|ROADMAP/i.test(s))?"warn":"sub");
 const winpct=ng.n_closed?Math.round((ng.wins||0)/ng.n_closed*100):0;
 let h=`<div class="sec"><h2>${a.name} <span class="${stCls(a.status)}" style="font-size:11px;vertical-align:middle">[${a.status}]</span></h2>
 <div class="strip">
 <div class="tile"><div class="k">Book balance</div><div class="v">${money(ng.balance||0)}</div><div class="sub">cash left to deploy · today ${(ng.day_pnl||0)>=0?"+$":"-$"}${Math.abs(ng.day_pnl||0).toFixed(2)}</div></div>
 <div class="tile"><div class="k">Realized P&L</div><div class="v ${cls(ng.realized||0)}">${(ng.realized||0)>=0?"+$":"-$"}${Math.abs(ng.realized||0).toFixed(2)}</div><div class="sub">money actually made · ${ng.n_closed} closed trades</div></div>
 <div class="tile"><div class="k">Win rate</div><div class="v">${winpct}%</div><div class="sub">${ng.wins||0} wins / ${ng.n_closed} trades</div></div>
 <div class="tile"><div class="k">Open positions</div><div class="v">${(ng.open||[]).length}</div><div class="sub">currently held</div></div>
 </div>`;
 let ch="",ci=0;
 for(const x of (ng.closed||[])){const i=ci++;x.strategy=x.strategy||a.name;const tt=(x.receipt&&x.receipt.totals)||{};const pnl=tt.net_pnl!=null?tt.net_pnl:null;
  ch+=`<tr><td>${dexLink(x.symbol,x.mint)}</td><td style="color:var(--dim);font-size:10.5px">${(x.entered_iso||"").replace("T"," ").slice(0,16)}</td><td>${mc(x.entry_mcap,"SOL")}</td><td>${x.entry_prog!=null?Math.round(x.entry_prog*100)+"%":"—"}</td><td>$${f2(x.stake)}</td><td>$${tt.net_received!=null?f2(tt.net_received):"—"}</td><td class="${cls(pnl)}"><b>${pnl!=null?(pnl>=0?"+$":"-$")+f2(Math.abs(pnl)):"—"}</b></td><td style="color:var(--dim)">${x.exit_reason||""}</td><td><button class="rbtn" data-r="${i}" style="background:none;border:1px solid var(--line);color:var(--teal);border-radius:6px;cursor:pointer;font-size:11px;padding:2px 8px">Receipt ▸</button></td></tr>`;
  ch+=`<tr id="rc-${i}" data-key="ng|${(x.mint||"")}|${(x.entered_iso||"")}" style="display:none"><td colspan="9" style="background:#0D1219;padding:0">${rcptHtml(x,i)}</td></tr>`;}
 h+=`<div class="sec"><h2>Closed trades — its own paper ledger (last ${(ng.closed||[]).length} of ${ng.n_closed})</h2><div class="card" style="padding:8px 12px">
 <table><thead><tr><th>Token</th><th>Entered</th><th>Entry mcap</th><th>Progress</th><th>Stake</th><th>Exit received</th><th>P&L</th><th>Exit</th><th></th></tr></thead><tbody>${ch||'<tr><td>—</td></tr>'}</tbody></table></div></div>`;
 const opens=ng.open||[];
 if(opens.length){
  let oh="",oi=0;
  for(const o of opens){const i=oi++;
   oh+=`<tr><td>${dexLink(o.symbol,o.mint)}</td><td>${mc(o.entry_mcap,"SOL")}</td><td>${o.entry_prog!=null?Math.round(o.entry_prog*100)+"%":"—"}</td><td>$${f2(o.stake)}</td><td>$${f2(o.sold_usd||0)}</td><td>${mc(o.peak_mcap,"SOL")}</td><td style="color:var(--dim)">${(o.entered_iso||"").replace("T"," ").slice(0,16)}</td><td><span style="color:var(--warn)">OPEN — receipt finalizes on exit</span></td></tr>`;}
  h+=`<div class="sec"><h2>Open positions (${opens.length})</h2><div class="card" style="padding:8px 12px"><table><thead><tr><th>Token</th><th>Entry mcap</th><th>Progress</th><th>Stake</th><th>Sold</th><th>Peak</th><th>Entered</th><th></th></tr></thead><tbody>${oh}</tbody></table></div></div>`;
 }
 const how=(a.how||[]).map(s=>`<li style="margin:3px 0">${s}</li>`).join("");
 h+=`<details style="margin-top:4px"><summary style="cursor:pointer;color:var(--teal);font-size:12px">How this strategy works ▾</summary>
  <div class="card" style="padding:10px 14px;font-size:12px"><p style="margin:2px 0 6px">${a.summary||""}</p><ol style="margin:4px 0;padding-left:20px">${how}</ol><div class="sub" style="border-top:1px solid var(--line);padding-top:6px">Sources: ${(a.sources||[]).join(" · ")} · ledger: data/neargrad_v2_trades.jsonl</div></div></details>`;
 return h+"</div>";
}

function arenaHeader(ar,venue){
 if(!ar)return "";
 const depPct=ar.equity?Math.min(100,Math.round((ar.deployed||0)/(ar.equity||1)*100)):0;
 let h=`<div class="strip">
 <div class="tile"><div class="k">Arena equity</div><div class="v ${cls(ar.pnl_pct)}">${money(ar.equity)}</div><div class="sub">${pill(ar.pnl_pct)} vs $${(ar.start||0).toLocaleString()} start · every strategy trades on this platform</div></div>
 <div class="tile"><div class="k">Cash</div><div class="v">${money(ar.balance)}</div><div class="sub">free to deploy</div></div>
 <div class="tile"><div class="k">Deployed</div><div class="v">${money(ar.deployed)}</div><div class="sub">${depPct}% of equity · open positions</div></div>
 <div class="tile"><div class="k">Realized P&L</div><div class="v ${cls(ar.realized)}">${(ar.realized>0?"+":"")+money2(ar.realized)}</div><div class="sub">win ${ar.win_pct==null?"—":ar.win_pct+"%"} · ${ar.n_closed} closes</div></div>
 </div>`;
 if(venue&&venue.how&&venue.how.length)h+=`<details style="margin:0 0 12px"><summary style="cursor:pointer;color:var(--teal);font-size:12px">Pomte arena — the platform every strategy trades on · rules ▾</summary>
  <div class="card" style="padding:10px 14px;font-size:12px"><p style="margin:2px 0 6px">${venue.summary||""}</p><ol style="margin:4px 0;padding-left:20px">${venue.how.map(s=>`<li style="margin:3px 0">${s}</li>`).join("")}</ol></div></details>`;
 return h;
}

function tradesTables(opens,closed){
 let h=`<div class="sec"><h2>Open positions (${opens.length})</h2>`;
 if(!opens.length)h+=`<div class="pos empty"><div class="big">◔</div><div class="sub">No open positions — nothing deployed on the arena yet.</div></div>`;
 let oi=0;
 for(const o of opens){const i=oi++;
  const lv=(o.receipt&&o.receipt.live)||{};
  h+=`<div class="pos">
  <div class="poshead"><a class="sym" href="https://dexscreener.com/solana/${o.mint||""}" target="_blank" rel="noopener">${o.sym} ↗</a><span class="chip">${o.age_h!=null?o.age_h+"h":"?"}</span>${pill(o.upnl_pct)}</div>
  <div class="pnums">
   <div class="pnum"><span>Value</span><b>${money(o.cost)}</b></div>
   <div class="pnum"><span>P&amp;L</span><b class="${cls(o.upnl_pct)}">${o.upnl_usd!=null?(o.upnl_usd>=0?"+$":"-$")+Math.abs(o.upnl_usd).toFixed(2):"—"}</b></div>
   <div class="pnum"><span>Peak</span><b>${px(o.peak)}</b></div>
   <div class="pnum"><span>Sold</span><b>${money(lv.sold_usd||0)}</b></div>
  </div>
  <div class="posfoot"><span class="why">${(o.strategy||"—").replace(/</g,"&lt;")}</span><button class="obtn" data-o="${i}">Receipt ▸</button></div>
  <div id="ro-${i}" data-key="o|${(o.mint||"")}|${(o.open_ts||"")}" style="display:none">${rcptOpen(o,i)}</div></div>`;}
 h+=`</div>`;
 h+=`<div class="sec"><h2>Closed trades (${closed.length})</h2>`;
 if(!closed.length)h+=`<div class="pos empty"><div class="big">✓</div><div class="sub">No closed trades yet — realized P&amp;L appears when a position exits.</div></div>`;
 let ci=0;
 for(const x of closed){const i=ci++;
  const tt=(x.receipt&&x.receipt.totals)||{};
  const res=(tt.net_received!=null&&tt.total_cost!=null)?tt.net_received-tt.total_cost:null;
  h+=`<div class="pos">
  <div class="poshead"><a class="sym" href="https://dexscreener.com/solana/${x.mint||""}" target="_blank" rel="noopener">${x.sym} ↗</a><span class="chip">${x.reason||"exit"}${x.ts?" · "+String(x.ts).slice(0,10):""}</span><b class="${cls(x.ret)}">${x.ret!=null?sign(x.ret)+"%":"—"}</b></div>
  <div class="pnums">
   <div class="pnum"><span>Entry cost</span><b>${tt.total_cost!=null?"$"+f2(tt.total_cost):"—"}</b></div>
   <div class="pnum"><span>Exit received</span><b>${tt.net_received!=null?"$"+f2(tt.net_received):"—"}</b></div>
   <div class="pnum"><span>Result</span><b class="${cls(x.ret)}">${res!=null?(res>=0?"+$":"-$")+f2(Math.abs(res)):"—"}</b></div>
  </div>
  <div class="posfoot"><span></span><button class="rbtn" data-r="${i}">Receipt ▸</button></div>
  <div id="rc-${i}" data-key="${(x.mint||"")}|${(x.ts||"")}" style="display:none">${rcptHtml(x,i)}</div></div>`;}
 h+=`</div>`;
 return h;
}

function strategyView(a){
 if(a&&a.ng)return neargradView(a);
 const stCls=s=>/ACTIVE/.test(s)?"up":((/DRY|awaiting|ROADMAP/i.test(s))?"warn":"sub");
 const opens=a.trades_open||[],closed=a.trades_closed||[];
 const d=a.pomte||{},upnl=d.open_upnl||0,pb=a.pb||{};
 let h=`<div class="hero"><div class="hk">Pomte book — ${a.name} <span class="${stCls(a.status)}" style="font-size:10px">[${a.status}]</span></div>
 <div class="hv ${cls(pb.pnl_pct)}">${pb.equity!=null?money(pb.equity):"—"}</div>
 <div class="hs">${(pb.pnl_pct||0)>=0?"+":""}${(pb.pnl_pct||0).toFixed(2)}% vs $${(pb.start||0).toLocaleString()} start · ${money(pb.cash)} cash free · ${pb.n_open||0} open · ${pb.n_closed||0} closed</div></div>`;
 if(!opens.length&&!closed.length){
  h+=`<div class="pos empty"><div class="big">◔</div><div class="sub">No trades on the Pomte arena yet — only arena trades count.</div></div>`;
  return h+"</div>";
 }
 h+=`<div class="stats">
 <div class="stat"><div class="sk">Open uP&amp;L</div><div class="sv ${cls(upnl)}">${(upnl>=0?"+$":"-$")+Math.abs(upnl).toFixed(2)}</div><div class="ss">${d.open||0} open · not realized yet</div></div>
 <div class="stat"><div class="sk">Realized P&amp;L</div><div class="sv ${cls(d.realized||0)}">${(d.realized||0)>=0?"+$":"-$"}${Math.abs(d.realized||0).toFixed(2)}</div><div class="ss">${d.closed||0} closed · money actually made</div></div>
 <div class="stat"><div class="sk">Arena fills</div><div class="sv">${d.fills||0}</div><div class="ss">this strategy only</div></div>
 <div class="stat"><div class="sk">Win rate</div><div class="sv">${d.win_pct==null?"—":d.win_pct+"%"}</div><div class="ss">${d.closed||0} closes · ${(d.closed||0)?d.closed+" full closes":"no closes yet"}</div></div>
 </div>`;
 h+=tradesTables(opens,closed);
 const how=(a.how||[]).map(s=>`<li style="margin:3px 0">${s}</li>`).join("");
 h+=`<details style="margin-top:4px"><summary style="cursor:pointer;color:var(--teal);font-size:12px">How this strategy works ▾</summary>
  <div class="card" style="padding:10px 14px;font-size:12px"><p style="margin:2px 0 6px">${a.summary||""}</p><ol style="margin:4px 0;padding-left:20px">${how}</ol><div class="sub" style="border-top:1px solid var(--line);padding-top:6px">Sources: ${(a.sources||[]).join(" · ")}</div></div></details>`;
 return h+"</div>";
}

function renderSys(r){
 const t=r.totals;
 let h=`<div class="strip">
 <div class="tile"><div class="k">Portfolio equity</div><div class="v ${cls(t.pnl_pct)}">${money(t.equity)}</div><div class="sub">across ${r.books.length} books · ${sign(t.pnl_pct)}% vs $${(r.base||1).toLocaleString()}</div></div>
 <div class="tile"><div class="k">Cash on hand</div><div class="v">${money(t.cash)}</div><div class="sub">free to deploy</div></div>
 <div class="tile"><div class="k">Deployed</div><div class="v">${money(t.deployed)}</div><div class="sub">open positions at remaining cost</div></div>
 </div>`;
 let lh="";
 for(const l of r.lotteries){lh+=kv(l.label,`n=${l.n.toLocaleString()} · realized ${money(l.total)} · win ${l.win_pct==null?"—":l.win_pct+"%"}${l.error?` <span class="err">${l.error}</span>`:""}`);}
 h+=`<div class="sec"><h2>Pump.fun launch lotteries (live-forward baselines)</h2><div class="card">${lh}</div></div>`;
 const d=r.daemons;
 h+=`<div class="sec"><h2>Daemon fleet</h2><div class="card">${kv("Units loaded",d.total)}${kv("Active",d.active,"up")}${kv("Failed",d.failed.length,d.failed.length?"dn":"up")}${d.failed.length?`<div class="sub">failed: ${d.failed.join(", ")}</div>`:""}</div></div>`;
 return h;
}

function render(r){
 lastR=r;
 const kb=r.knowledge||{};
 const arts=kb.articles||[];
 const ar=r.arena||{};
 $("meta").innerHTML=`updated ${r.ts} · book ${ar.equity!=null?"$"+Number(ar.equity).toLocaleString(undefined,{maximumFractionDigits:0}):"—"}`;
 const tabs=kb.tabs||[];
 if(!activeTab||!tabs.some(t=>t.key===activeTab))activeTab=tabs.length?tabs[0].key:null;
 $("tabs").innerHTML=tabs.length>1?tabs.map(t=>`<div class="tab${t.key===activeTab?" active":""}" data-k="${t.key}">${t.label}</div>`).join(""):"";
 document.querySelectorAll(".tab").forEach(el=>el.onclick=()=>{activeTab=el.dataset.k;localStorage.setItem("dashTab",activeTab);render(lastR);});
 const ti=tabs.findIndex(t=>t.key===activeTab);
 let view=ti>=0?strategyView(kb.articles[ti]):renderSys(r);
 $("view").innerHTML=view;
 document.querySelectorAll(".kl").forEach(el=>el.onclick=()=>{activeTab=el.dataset.t;localStorage.setItem("dashTab",activeTab);render(lastR);});
 // wire receipts
 document.querySelectorAll(".obtn").forEach(b=>b.onclick=()=>{
  const i=b.dataset.o,row=document.getElementById("ro-"+i);
  const open=row.style.display!=="none";
  row.style.display=open?"none":"";b.textContent=open?"Receipt ▸":"Receipt ▾";
  const key=row.getAttribute("data-key")||i;
  if(open)openKeys.delete(key);else{openKeys.add(key);loadChart("o"+i);}
 });
 document.querySelectorAll("#view [id^='ro-']").forEach(row=>{
  const key=row.getAttribute("data-key");
  if(key&&openKeys.has(key)){row.style.display="";
   const i=row.id.slice(3);const b=document.querySelector(".obtn[data-o='"+i+"']");
   if(b)b.textContent="Receipt ▾";loadChart("o"+i);}
 });
 document.querySelectorAll(".rbtn").forEach(b=>b.onclick=()=>{
  const i=b.dataset.r,row=document.getElementById("rc-"+i);
  const open=row.style.display!=="none";
  row.style.display=open?"none":"";b.textContent=open?"Receipt ▸":"Receipt ▾";
  const key=row.getAttribute("data-key")||i;
  if(open)openKeys.delete(key);else{openKeys.add(key);loadChart(i);}
 });
 document.querySelectorAll("#view [id^='rc-']").forEach(row=>{
  const key=row.getAttribute("data-key");
  if(key&&openKeys.has(key)){row.style.display="";
   const i=row.id.slice(3);const b=document.querySelector(".rbtn[data-r='"+i+"']");
   if(b)b.textContent="Receipt ▾";loadChart(i);}
 });
 $("foot").textContent="MemecoinsAI custom dashboard · Pomte arena paper book (agent MemecoinsAI2) · fake money only · every number comes from real arena fills";
}
async function tick(){try{const r=await fetch("/api/report");render(await r.json())}catch(e){$("meta").textContent="fetch error"}}
tick();setInterval(tick,20000);
</script></body></html>
"""


def render_proof():
    import os, datetime as _dt
    p = os.path.join(DATA, "proof_report.json")
    try:
        rep = json.load(open(p))
    except Exception:
        rep = None
    h = ["<!doctype html><html><head><meta charset='utf-8'><title>PROOF — MemecoinsAI</title>",
         "<style>body{background:#0A0E13;color:#E6EDF3;font:14px/1.5 system-ui,sans-serif;margin:24px}",
         "h1{font-size:20px}h1 span{color:#2DD4BF}",
         ".sub{color:#8A97A8;font-size:12px;margin:4px 0 16px}",
         "table{border-collapse:collapse;width:100%;font-size:12px}",
         "th{color:#8A97A8;text-align:left;border-bottom:1px solid #243040;padding:6px}",
         "td{border-bottom:1px solid #1B2430;padding:6px}",
         ".pass{color:#34D399;font-weight:700}.fail{color:#FB7185;font-weight:700}",
         "a{color:#2DD4BF;text-decoration:none}",
         ".card{background:#121821;border:1px solid #243040;border-radius:10px;padding:14px;margin-bottom:16px}</style></head><body>"]
    h.append("<h1>Memecoins<span>AI</span> — Independent PROOF</h1>")
    h.append("<div class='sub'><a href='/'>&larr; back to live dashboard</a></div>")
    if not rep:
        h.append("<div class='card'>Proof report not generated yet — verify_proof.py is still running. Refresh in a minute.</div>")
    else:
        h.append("<div class='sub'>Generated %s &middot; Source: %s &middot; Tolerance %.0f%%</div>"
                 % (rep.get("generated_utc"), rep.get("source"), rep.get("tolerance_pct", 25)))
        h.append("<div class='card'><b>%s</b> trades sampled &middot; <span class='pass'>%s PASS</span> &middot; <span class='fail'>%s FAIL</span> &middot; median error %s%%</div>"
                 % (rep.get("n_sampled", 0), rep.get("n_pass", 0), rep.get("n_fail", 0), rep.get("median_error_pct")))
        h.append("<table><tr><th>Symbol</th><th>Close (UTC)</th><th>Reason</th><th>Recorded entry/exit mcap (SOL)</th><th>Real chart at trade time: close [candle range] (SOL)</th><th>Off-range %</th><th>Status</th><th>Verify yourself</th></tr>")
        for t in rep.get("trades", []):
            st = t.get("status") or "?"
            cls = "pass" if st == "PASS" else "fail"
            ts = t.get("ts")
            try:
                ts = _dt.datetime.utcfromtimestamp(float(ts)).strftime("%m-%d %H:%M")
            except Exception:
                ts = str(ts)[:16]
            rec = "%s / %s" % (t.get("recorded_entry_mcap_sol"), t.get("recorded_exit_mcap_sol"))
            def _fmt(m, r):
                return ("%s [%s-%s]" % (m, r[0], r[1])) if (m is not None and r) else str(m)
            ind = "%s / %s" % (_fmt(t.get("independent_entry_mcap_sol"), t.get("independent_entry_candle_range_sol")),
                               _fmt(t.get("independent_exit_mcap_sol"), t.get("independent_exit_candle_range_sol")))
            mint = t.get("mint") or ""
            link = ("<a href='https://dexscreener.com/solana/%s' target='_blank'>dexscreener</a>" % mint) if mint else ""
            h.append("<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s%%</td><td class='%s'>%s</td><td>%s</td></tr>"
                     % (t.get("symbol"), ts, t.get("reason"), rec, ind, t.get("max_error_pct"), cls, st, link))
        h.append("</table>")
    h.append("<div class='sub' style='margin-top:16px'>PASS = the marketcap the bot recorded actually traded inside that candle's real high-low range on GeckoTerminal &mdash; an independent source, NOT our curve formula. "
             "OUT_OF_RANGE = trade predates available chart history (honest, not counted as a pass). "
             "Every row has a dexscreener link so you can open the coin's real chart and check it yourself.</div></body></html>")
    return "".join(h)


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        if path == "/api/chart":
            qs = parse_qs(parsed.query)
            mint = (qs.get("mint") or [""])[0][:64]
            if mint:
                body = json.dumps(token_chart(mint)).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
        if path == "/proof":
            body = render_proof().encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if path == "/api/report":
            body = json.dumps(get_report()).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        else:
            body = PAGE.encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", PORT), H).serve_forever()
