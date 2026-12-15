#!/usr/bin/env python3
"""CEX new-listing pump test.

For each genuine "Binance Will List X (TICKER)" announcement, anchor to the
first trading candle of TICKERUSDT and measure post-listing returns at
+1h / +4h / +24h / +72h from the listing open. Tests the CEX-listing-pump
lead: do new listings rise from the open, pump-then-dump, or drift?

Free/keyless (Binance public REST). Read-only. Appends to
data/listing_pump.jsonl (dedup by ticker, keeps latest).
"""
import json, os, re, time, urllib.request, datetime

DATA = os.path.join(os.path.dirname(__file__), "data")
OUT = os.path.join(DATA, "listing_pump.jsonl")
UA = {"User-Agent": "Mozilla/5.0"}


def get(url):
    req = urllib.request.Request(url, headers=UA)
    return json.load(urllib.request.urlopen(req, timeout=25))


def fetch_announcements(max_pages=20):
    """Collect genuine new spot-listing announcements from catalog 48."""
    RE = re.compile(r"Binance Will List\s+(?:\d+\s+)?([A-Za-z0-9 .]+?)\s*\(([A-Z0-9]{2,10})\)")
    out, seen = [], set()
    for pg in range(1, max_pages + 1):
        try:
            d = get("https://www.binance.com/bapi/apex/v1/public/apex/cms/article/"
                    "list/query?type=1&pageNo=%d&pageSize=20" % pg)
        except Exception:
            break
        cats = (d.get("data") or {}).get("catalogs") or []
        c48 = [c for c in cats if c.get("catalogId") == 48]
        if not c48:
            break
        arts = c48[0].get("articles") or []
        if not arts:
            break
        ids = tuple(a.get("id") for a in arts)
        if ids in seen:
            break
        seen.add(ids)
        for a in arts:
            t = a.get("title") or ""
            m = RE.search(t)
            if m and "Resume" not in t:
                out.append({"ticker": m.group(2), "name": m.group(1).strip(),
                            "ann_ts": a.get("releaseDate"), "title": t})
    return out


def first_candles(ticker, n=200):
    """Earliest 1h candles for TICKERUSDT (listing-start anchored)."""
    for quote in ("USDT", "USD", "FDUSD", "BTC"):
        sym = ticker + quote
        try:
            d = get("https://api.binance.com/api/v3/klines?symbol=%s&interval=1h"
                    "&startTime=0&limit=%d" % (sym, n))
            if isinstance(d, list) and d:
                return sym, d
        except Exception:
            continue
    return None, None


def main():
    anns = fetch_announcements(max_pages=60)
    print("genuine new-listing announcements:", len(anns))
    results = []
    skipped_anchor = 0
    for a in anns:
        sym, kl = first_candles(a["ticker"])
        if not kl or len(kl) < 5:
            print("  %-10s no/short kline data" % a["ticker"])
            continue
        open0 = float(kl[0][1])
        if open0 <= 0:
            continue
        # ANCHOR GUARD: kl[0] must be the actual listing candle, i.e. its
        # timestamp must sit in a sane window around the announcement. If the
        # kline history is truncated (old listing) or kl[0] predates the
        # announcement (delist/relist), we are NOT anchored to the listing.
        ann_ts = a.get("ann_ts")
        list_ts = kl[0][0]
        if ann_ts:
            gap_days = (list_ts - ann_ts) / 86400000.0
            if gap_days < -7 or gap_days > 90:
                skipped_anchor += 1
                continue
        row = {"ticker": a["ticker"], "symbol": sym, "name": a["name"],
               "ann_ts": a["ann_ts"],
               "list_ts": list_ts,
               "list_open": open0}
        # returns at horizons (close of the candle at/after horizon)
        for h in (1, 4, 24, 72):
            # kl[h-1][4] = close of the candle ending at t0 + h hours
            if len(kl) >= h:
                row["ret_%dh" % h] = float(kl[h - 1][4]) / open0 - 1.0
            else:
                row["ret_%dh" % h] = None
        # peak in first 72h and max drawdown after
        hi72 = max(float(k[2]) for k in kl[:72]) if len(kl) >= 72 else max(float(k[2]) for k in kl)
        row["peak_72h"] = hi72 / open0 - 1.0
        # REALIZABLE variant: enter at the first hourly close (a price a retail
        # trader can actually get, after the opening-auction chaos), then hold.
        close0 = float(kl[0][4])
        if close0 > 0:
            row["real_entry"] = close0
            for hold in (4, 24, 72, 168):
                idx = hold  # kl[hold][4] = price at t0+(hold+1)h == hold hours after close0
                if len(kl) > idx:
                    row["real_hold_%dh" % hold] = float(kl[idx][4]) / close0 - 1.0
                else:
                    row["real_hold_%dh" % hold] = None
        results.append(row)
        ann = datetime.datetime.fromtimestamp(a["ann_ts"]/1000, datetime.UTC).strftime("%Y-%m-%d") if a["ann_ts"] else "?"
        r24 = row["ret_24h"]; r72 = row["ret_72h"]; pk = row["peak_72h"]
        print("  %-10s %s list_open %.6f  +24h %s  +72h %s  peak72 %s" % (
            a["ticker"], ann, open0,
            ("%+.1f%%" % (100*r24)) if r24 is not None else "n/a",
            ("%+.1f%%" % (100*r72)) if r72 is not None else "n/a",
            ("%+.1f%%" % (100*pk)) if pk is not None else "n/a"))

    # persist (dedup by ticker, keep latest)
    if skipped_anchor:
        print("  anchor-skipped (truncated history / relist):", skipped_anchor)
    existing = {}
    if os.path.exists(OUT):
        for l in open(OUT):
            try:
                r = json.loads(l); existing[r["ticker"]] = r
            except Exception:
                pass
    for r in results:
        existing[r["ticker"]] = r
    with open(OUT, "w") as f:
        for r in existing.values():
            f.write(json.dumps(r) + "\n")

    # aggregate
    import statistics
    print("\n=== aggregate (n=%d) ===" % len(results))
    for h in (1, 4, 24, 72):
        vals = [r["ret_%dh" % h] for r in results if r["ret_%dh" % h] is not None]
        if not vals:
            continue
        pos = sum(1 for v in vals if v > 0)
        print("  +%-2dh: median %+.1f%%  mean %+.1f%%  positive %d/%d (%.0f%%)" % (
            h, 100*statistics.median(vals), 100*statistics.mean(vals),
            pos, len(vals), 100*pos/len(vals)))
    peaks = [r["peak_72h"] for r in results if r["peak_72h"] is not None]
    if peaks:
        print("  peak-72h: median %+.1f%%  (tokens that touched a high before dumping)" % (100*statistics.median(peaks)))
    print("  --- REALIZABLE (buy at first hourly close, then hold) ---")
    for hold in (4, 24, 72, 168):
        vals = [r.get("real_hold_%dh" % hold) for r in results]
        vals = [v for v in vals if v is not None]
        if not vals:
            continue
        pos = sum(1 for v in vals if v > 0)
        print("  buy+%-3dh hold: median %+.1f%%  mean %+.1f%%  positive %d/%d (%.0f%%)" % (
            hold, 100*statistics.median(vals), 100*statistics.mean(vals),
            pos, len(vals), 100*pos/len(vals)))
    print("saved ->", OUT)


if __name__ == "__main__":
    main()