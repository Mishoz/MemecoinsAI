"""
Perp funding-rate carry test — does delta-neutral carry pay on Binance?
Public fapi endpoints, no key, free per §8.

For each symbol: paginate funding history back to 2024-01-01, then report
mean 8h funding rate, annualized carry (rate x 3 x 365), % positive
periods, and cumulative carry. Carry = funding collected by SHORT holders
when rate is positive (longs pay shorts), by LONG holders when negative.
"""
import json
import os
import time
import urllib.request
from datetime import datetime, timezone

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
UA = {"User-Agent": "Mozilla/5.0"}
SYMBOLS = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "XRPUSDT", "DOGEUSDT"]
START_MS = int(datetime(2024, 1, 1, tzinfo=timezone.utc).timestamp() * 1000)


def fetch_funding(symbol):
    path = os.path.join(DATA_DIR, f"funding_{symbol}.json")
    if os.path.exists(path) and time.time() - os.path.getmtime(path) < 12 * 3600:
        return json.load(open(path))
    rows = []
    start = START_MS
    while True:
        url = (f"https://fapi.binance.com/fapi/v1/fundingRate"
               f"?symbol={symbol}&startTime={start}&limit=1000")
        req = urllib.request.Request(url, headers=UA)
        batch = json.loads(urllib.request.urlopen(req, timeout=30).read())
        if not batch:
            break
        rows.extend(batch)
        if len(batch) < 1000:
            break
        start = batch[-1]["fundingTime"] + 1
        time.sleep(0.25)
    # dedupe by fundingTime
    seen = {}
    for r in rows:
        seen[r["fundingTime"]] = float(r["fundingRate"])
    out = [{"t": t // 1000, "rate": r} for t, r in sorted(seen.items())]
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(out, f)
    os.replace(tmp, path)
    return out


def main():
    print(f"{'symbol':10} {'n':>6} {'mean8h':>10} {'ann%':>8} "
          f"{'%pos':>6} {'cum%':>8} {'span'}")
    for sym in SYMBOLS:
        try:
            rows = fetch_funding(sym)
        except Exception as exc:  # noqa: BLE001
            print(f"{sym:10} fetch error: {exc}")
            continue
        if not rows:
            continue
        rates = [r["rate"] for r in rows]
        mean = sum(rates) / len(rates)
        ann = mean * 3 * 365 * 100  # 8h periods -> annualized %
        pos = sum(1 for r in rates if r > 0) / len(rates) * 100
        cum = sum(rates) * 100
        t0 = datetime.fromtimestamp(rows[0]["t"], timezone.utc).strftime("%Y-%m-%d")
        t1 = datetime.fromtimestamp(rows[-1]["t"], timezone.utc).strftime("%Y-%m-%d")
        print(f"{sym:10} {len(rows):6d} {mean*100:9.4f}% {ann:7.1f}% "
              f"{pos:5.1f}% {cum:7.1f}% {t0}..{t1}")
        time.sleep(0.3)


if __name__ == "__main__":
    main()