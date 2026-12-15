#!/usr/bin/env python3
"""Fast CEX listing-pump trader (paper, fake balance).

Settles the open question from research/listing_pump_20261215.md: what does a
FAST poller actually capture on a new Binance listing, versus the unrealistic
"buy at the very first trade" benchmark?

Mechanism:
  1. Poll the Binance CMS announcement feed for genuine "Binance Will List X
     (TICKER)" events (catalog 48, excludes Resume/bStocks/options noise).
  2. Each new listing becomes PENDING; poll its TICKERUSDT 1m klines to detect
     the opening bell (first candle).
  3. On the first candle, BUY at the latest observed close (a realistic fast
     fill, not the perfect first trade). Record first_trade_price as the
     benchmark and exec_gap = fill/first_trade - 1.
  4. HOLD_SEC later, SELL at the latest close. capture = sell/fill - 1 is the
     REALIZABLE return; pnl = STAKE * capture.
  5. Track paper equity.

Free/keyless (Binance public REST + CMS). Read-only w.r.t. market data; the
balance is fake. State in data/listing_pump_state.json; trades and equity in
data/listing_pump_trades.jsonl / data/listing_pump_equity.jsonl.
"""
import json, os, re, time, urllib.request, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
STATE = DATA / "listing_pump_state.json"
TRADES = DATA / "listing_pump_trades.jsonl"
EQUITY = DATA / "listing_pump_equity.jsonl"

BANKROLL = 2000.0          # fake paper balance (SOL notional)
STAKE = 100.0              # paper stake per listing
HOLD_SEC = 3600            # sell 1h after fill (the ~1.7x stabilization level)
POLL_ANNOUNCE_SEC = 120    # announcement-feed cadence
POLL_PENDING_SEC = 20      # cadence for watching pending listings open
MAX_PENDING = 12           # cap simultaneous watched listings
LISTED_FRESH_SEC = 4 * 3600  # only trade a listing whose open is <4h old; else backfill
UA = {"User-Agent": "Mozilla/5.0"}
RE_LIST = re.compile(r"Binance Will List\s+(?:\d+\s+)?([A-Za-z0-9 .]+?)\s*\(([A-Z0-9]{2,10})\)")


def log(msg):
    print("[%s] %s" % (datetime.datetime.now(datetime.UTC).strftime("%H:%M:%S"), msg), flush=True)


def http_json(url):
    req = urllib.request.Request(url, headers=UA)
    return json.load(urllib.request.urlopen(req, timeout=25))


def load_state():
    if STATE.exists():
        try:
            return json.loads(STATE.read_text())
        except Exception:
            pass
    return {"equity": BANKROLL, "seen": [], "pending": [], "open": {}}


def save_state(st):
    STATE.write_text(json.dumps(st))


def append_jsonl(path, obj):
    with open(path, "a") as f:
        f.write(json.dumps(obj) + "\n")


def fetch_new_listings(seen):
    """Genuine 'Will List' announcements not yet seen. Returns list of dicts."""
    out, seen_ids = [], set(seen)
    for pg in range(1, 8):
        try:
            d = http_json("https://www.binance.com/bapi/apex/v1/public/apex/cms/"
                          "article/list/query?type=1&pageNo=%d&pageSize=20" % pg)
        except Exception:
            break
        cats = (d.get("data") or {}).get("catalogs") or []
        c48 = [c for c in cats if c.get("catalogId") == 48]
        if not c48:
            break
        arts = c48[0].get("articles") or []
        if not arts:
            break
        for a in arts:
            aid = a.get("id")
            t = a.get("title") or ""
            m = RE_LIST.search(t)
            if m and "Resume" not in t and aid not in seen_ids:
                out.append({"ann_id": aid, "ticker": m.group(2),
                            "name": m.group(1).strip(), "ann_ts": a.get("releaseDate")})
    return out


def latest_price(ticker):
    """Return (first_trade_open, first_ts_ms, latest_close, sym) for TICKERUSDT."""
    sym = ticker + "USDT"
    try:
        d = http_json("https://api.binance.com/api/v3/klines?symbol=%s&interval=1m"
                      "&startTime=0&limit=5" % sym)
    except Exception:
        return None, None, None, sym
    if isinstance(d, list) and d:
        return float(d[0][1]), int(d[0][0]), float(d[-1][4]), sym
    return None, None, None, sym


def main():
    st = load_state()
    log("listing-pump trader start: bankroll %.0f stake %.0f hold %dh" %
        (BANKROLL, STAKE, HOLD_SEC // 3600))
    last_announce = 0.0
    while True:
        now = time.time()

        # 1) refresh announcement feed -> new pending listings
        if now - last_announce >= POLL_ANNOUNCE_SEC:
            last_announce = now
            try:
                new = fetch_new_listings(st["seen"])
                for n in new:
                    if len(st["pending"]) >= MAX_PENDING:
                        break
                    st["pending"].append({"ticker": n["ticker"], "name": n["name"],
                                          "ann_id": n["ann_id"], "added": int(now)})
                    st["seen"].append(n["ann_id"])
                st["seen"] = st["seen"][-500:]
                if new:
                    log("new listings detected: %s" % ", ".join(n["ticker"] for n in new))
            except Exception as e:
                log("announce poll error: %s" % str(e)[:80])

        # 2) watch pending listings for the opening bell
        still_pending = []
        for p in st["pending"]:
            first_open, first_ts, latest, sym = latest_price(p["ticker"])
            if first_open is None or latest is None or first_open <= 0:
                still_pending.append(p)          # not trading yet
                continue
            age = now - first_ts / 1000.0
            if age > LISTED_FRESH_SEC:
                # listed long ago -> backfill, skip (the pump already elapsed)
                log("BACKFILL %s: listed ~%.0fh ago, skipping" % (p["ticker"], age / 3600.0))
                continue
            # fresh listing -> buy at the latest observed close (fast-poller fill)
            fill = latest
            exec_gap = fill / first_open - 1.0
            st["open"][p["ticker"]] = {"symbol": sym, "first_trade": first_open,
                                       "fill": fill, "exec_gap": exec_gap,
                                       "buy_ts": int(now), "stake": STAKE}
            log("LISTED %s (age %.0f min): first_trade %.8g fill %.8g exec_gap %+.1f%% -> bought" %
                (p["ticker"], age / 60.0, first_open, fill, 100 * exec_gap))
        st["pending"] = still_pending

        # 3) manage open positions -> sell after HOLD_SEC
        for ticker in list(st["open"].keys()):
            pos = st["open"][ticker]
            if now - pos["buy_ts"] < HOLD_SEC:
                continue
            _, _, latest, sym = latest_price(ticker)
            if latest is None or latest <= 0:
                continue
            sell = latest
            capture = sell / pos["fill"] - 1.0
            pnl = pos["stake"] * capture
            st["equity"] += pnl
            append_jsonl(TRADES, {
                "ts": int(now), "ticker": ticker, "symbol": sym,
                "first_trade_price": pos["first_trade"], "fill_price": pos["fill"],
                "sell_price": sell, "exec_gap": round(pos["exec_gap"], 5),
                "capture": round(capture, 5), "pnl": round(pnl, 3),
                "hold_hours": HOLD_SEC // 3600})
            log("SOLD %s: fill %.8g -> sell %.8g capture %+.1f%% exec_gap %+.1f%% pnl %+.1f" %
                (ticker, pos["fill"], sell, 100 * capture, 100 * pos["exec_gap"], pnl))
            del st["open"][ticker]

        # 4) equity line
        total_open = len(st["open"])
        append_jsonl(EQUITY, {"ts": int(now), "equity": round(st["equity"], 2),
                              "open_positions": total_open,
                              "pending": len(st["pending"])})
        save_state(st)
        time.sleep(POLL_PENDING_SEC)


if __name__ == "__main__":
    main()