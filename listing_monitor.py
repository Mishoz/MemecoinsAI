#!/usr/bin/env python3
"""listing_monitor.py — CEX new-listing event capture.

Recovered lead (untested): CEX listings produce a predictable announcement pump.
This daemon polls the Binance announcements "New Cryptocurrency Listing" catalog
(free, keyless), logs each new listing event (ticker, title, announcement time),
and marks the listed symbol so a follow-on price study can measure the pump.
Builds the listing-event dataset that did not exist before. Read-only, no orders.
Output: data/cex_listings.jsonl
"""
from __future__ import annotations
import json
import os
import re
import time
import urllib.request

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "data")
OUT = os.path.join(DATA, "cex_listings.jsonl")
SEEN_PATH = os.path.join(DATA, "cex_listings_seen.json")
UA = {"User-Agent": "Mozilla/5.0 (listing research)"}
# type=1 announcement feed; we then pick the "New Cryptocurrency Listing"
# catalog (catalogId 48) out of the response.
URL = ("https://www.binance.com/bapi/apex/v1/public/apex/cms/article/list/query"
       "?type=1&pageNo=1&pageSize=20")
LISTING_CATALOG_ID = 48
RE_TICKER = re.compile(r"\(([A-Z0-9]{2,10})\)")


def http_json(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=25) as r:
        return json.loads(r.read())


def main():
    os.makedirs(DATA, exist_ok=True)
    seen = set()
    if os.path.exists(SEEN_PATH):
        try:
            seen = set(json.load(open(SEEN_PATH)))
        except Exception:
            seen = set()
    try:
        d = http_json(URL)
    except Exception as exc:  # noqa: BLE001
        print(f"announcement fetch failed: {exc}")
        return
    cats = (d.get("data") or {}).get("catalogs") or []
    arts = []
    for c in cats:
        if c.get("catalogId") == LISTING_CATALOG_ID:
            arts = c.get("articles") or []
            break
    if not arts and cats:
        # fallback: first catalog that actually carries articles
        for c in cats:
            if c.get("articles"):
                arts = c.get("articles") or []
                break
    new = 0
    for a in arts:
        aid = str(a.get("id"))
        if aid in seen:
            continue
        title = a.get("title") or ""
        m = RE_TICKER.search(title)
        ticker = m.group(1) if m else None
        release = a.get("releaseDate")
        rec = {
            "ts": int(time.time()), "article_id": aid, "ticker": ticker,
            "title": title, "release_ts": (release / 1000 if release else None),
            "exchange": "binance",
        }
        with open(OUT, "a") as f:
            f.write(json.dumps(rec) + "\n")
        seen.add(aid)
        new += 1
        print(f"new listing: {ticker or '?'} :: {title[:70]}")
    # cap the seen-set to the most recent 5000 ids
    seen = set(list(seen)[-5000:])
    with open(SEEN_PATH, "w") as f:
        json.dump(sorted(seen), f)
    print(f"listing cycle: {new} new, {len(seen)} total seen")


if __name__ == "__main__":
    main()