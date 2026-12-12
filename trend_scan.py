#!/usr/bin/env python3
"""Trend-breadth scanner — checks FREE, self-serve sources for a token's trend presence.

Read-only w.r.t. market data (AGENTS.md §8 — research scoring only, never a trade).
Free endpoints only; no credentials. NOTE: X/Twitter is deliberately NOT included —
it requires user-set OAuth + paid API credits, which are credential-gated and excluded
by the program's standing constraint. If X access is ever authorized, add it here.

Sources probed:
  - DEXScreener  (on-chain pair listings — the realistic venue for pump.fun tokens)
  - CoinGecko    (search; low coverage for micro-caps)
  - Google News  (RSS search; low coverage for micro-caps)

Usage:
  trend_scan.py <SYMBOL_OR_MINT> [--json]
"""
import sys
import json
import argparse
import urllib.request
import urllib.parse

UA = {"User-Agent": "Mozilla/5.0 (MemecoinsAI research trend scanner)"}


def get(url, timeout=15):
    req = urllib.request.Request(url, headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read()
    except Exception as e:  # noqa: BLE001
        return None, str(e).encode()


def dexscreener_pairs(query):
    s, b = get("https://api.dexscreener.com/latest/dex/search?q=" + urllib.parse.quote(query))
    if s != 200:
        return None
    try:
        return len(json.loads(b).get("pairs") or [])
    except Exception:  # noqa: BLE001
        return None


def coingecko_results(query):
    s, b = get("https://api.coingecko.com/api/v3/search?query=" + urllib.parse.quote(query))
    if s != 200:
        return None
    try:
        return len(json.loads(b).get("coins") or [])
    except Exception:  # noqa: BLE001
        return None


def google_news_items(query):
    s, b = get(
        "https://news.google.com/rss/search?q=" + urllib.parse.quote(query)
        + "&hl=en-US&gl=US&ceid=US:en"
    )
    if s != 200:
        return None
    try:
        return b.decode("utf-8", "ignore").count("<item>")
    except Exception:  # noqa: BLE001
        return None


def scan(query):
    result = {
        "query": query,
        "dexscreener_pairs": dexscreener_pairs(query),
        "coingecko_results": coingecko_results(query),
        "google_news_items": google_news_items(query),
    }
    counts = [result["dexscreener_pairs"], result["coingecko_results"], result["google_news_items"]]
    result["sources_present"] = sum(1 for v in counts if v)
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("query", help="token symbol or mint address")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    result = scan(args.query)
    if args.json:
        print(json.dumps(result, indent=1))
    else:
        print("trend scan: %s" % result["query"])
        for k in ("dexscreener_pairs", "coingecko_results", "google_news_items"):
            print("  %-18s %s" % (k + ":", result[k]))
        print("  sources present: %d/3" % result["sources_present"])
    return 0


if __name__ == "__main__":
    sys.exit(main())