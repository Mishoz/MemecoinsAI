"""
Data layer: real OHLCV from Binance public klines (no API key, free tier).
Caches to data/klines_<symbol>_<interval>.json with TTL refresh.
Replaces the CoinGecko price-only source that caused 429s and fake highs.
"""
import json
import os
import time
import urllib.request

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
BASE = "https://api.binance.com/api/v3/klines"
UA = {"User-Agent": "Mozilla/5.0 (paper-trading research)"}
CACHE_TTL_SEC = 12 * 3600  # refresh daily data every 12h

SYMBOLS = {"BTC": "BTCUSDT", "ETH": "ETHUSDT", "SOL": "SOLUSDT",
           "XRP": "XRPUSDT", "DOGE": "DOGEUSDT", "ADA": "ADAUSDT",
           "AVAX": "AVAXUSDT", "LINK": "LINKUSDT", "BNB": "BNBUSDT",
           "DOT": "DOTUSDT", "LTC": "LTCUSDT", "ATOM": "ATOMUSDT",
           "UNI": "UNIUSDT"}


def fetch_klines(symbol, interval="1d", limit=1000):
    url = f"{BASE}?symbol={SYMBOLS[symbol]}&interval={interval}&limit={limit}"
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as resp:
        raw = json.loads(resp.read())
    # [openTime, open, high, low, close, volume, closeTime, ...]
    out = []
    for k in raw:
        out.append({
            "t": int(k[0]) // 1000,
            "o": float(k[1]), "h": float(k[2]),
            "l": float(k[3]), "c": float(k[4]),
            "v": float(k[5]),
        })
    return out


def cache_path(symbol, interval):
    return os.path.join(DATA_DIR, f"klines_{symbol}_{interval}.json")


def get_klines(symbol, interval="1d", limit=1000, max_age=CACHE_TTL_SEC):
    """Cached fetch. Returns list of bar dicts sorted by time."""
    os.makedirs(DATA_DIR, exist_ok=True)
    path = cache_path(symbol, interval)
    if os.path.exists(path):
        age = time.time() - os.path.getmtime(path)
        if age < max_age:
            with open(path) as f:
                return json.load(f)
    bars = fetch_klines(symbol, interval, limit)
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(bars, f)
    os.replace(tmp, path)
    return bars


if __name__ == "__main__":
    for sym in SYMBOLS:
        bars = get_klines(sym)
        print(f"{sym}: {len(bars)} daily bars, "
              f"{time.strftime('%Y-%m-%d', time.gmtime(bars[0]['t']))} -> "
              f"{time.strftime('%Y-%m-%d', time.gmtime(bars[-1]['t']))}, "
              f"last close {bars[-1]['c']}")