"""
Two robustness extensions for the verified volume-momentum edge:
1. Symbol expansion: 27-config grid on 10 additional Binance symbols
   (365d window) — is SOL's strength generic to alts or SOL-specific?
2. Walk-forward: 4 folds per symbol; pick best config on fold i,
   trade fold i+1 — does online parameter selection survive?
"""
import itertools
import json
import os
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import backtest_v2 as bt  # noqa: E402
from data_layer import get_klines  # noqa: E402

NEW_SYMBOLS = ["ADAUSDT", "DOGEUSDT", "AVAXUSDT", "LINKUSDT", "XRPUSDT",
               "BNBUSDT", "DOTUSDT", "LTCUSDT", "ATOMUSDT", "UNIUSDT"]
THRS = [0.03, 0.05, 0.07]
MULTS = [1.2, 1.5, 2.0]
SLTP = [(0.02, 0.08), (0.03, 0.10), (0.05, 0.15)]
DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")


def fetch_symbol_klines(symbol, interval="1d", limit=1000):
    path = os.path.join(DATA_DIR, f"klines_{symbol}_{interval}.json")
    if os.path.exists(path) and time.time() - os.path.getmtime(path) < 12 * 3600:
        return json.load(open(path))
    url = (f"https://api.binance.com/api/v3/klines?symbol={symbol}"
           f"&interval={interval}&limit={limit}")
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    raw = json.loads(urllib.request.urlopen(req, timeout=30).read())
    bars = [{"t": int(k[0]) // 1000, "o": float(k[1]), "h": float(k[2]),
             "l": float(k[3]), "c": float(k[4]), "v": float(k[5])} for k in raw]
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(bars, f)
    os.replace(tmp, path)
    return bars


def grid_for(bars, oos_start):
    """Run the 27-config grid; return list of (config, result)."""
    out = []
    for thr, mult, (sl, tp) in itertools.product(THRS, MULTS, SLTP):
        bt.SL_LEVELS = {"sl": sl, "tp": tp}
        sig = bt.vol_momentum_signals(bars, 10, 10, thr, mult)
        r = bt.run_engine(bars, sig, 1.0, oos_start)
        out.append(((thr, mult, sl, tp), r))
    return out


def main():
    import statistics

    # ---- 1. symbol expansion ----
    print("=== symbol expansion (365d, 27-config grid each) ===")
    all_medians = {}
    for sym in NEW_SYMBOLS:
        try:
            bars = fetch_symbol_klines(sym)
        except Exception as exc:  # noqa: BLE001
            print(f"  {sym}: fetch failed ({exc})")
            continue
        if len(bars) < 365:
            print(f"  {sym}: only {len(bars)} bars, skip")
            continue
        bars = bars[-365:]
        oos_start = int(len(bars) * 0.6)
        results = grid_for(bars, oos_start)
        rets = [r["total_ret"] for _, r in results]
        oos = [r["oos_ret"] for _, r in results if r["oos_ret"] is not None]
        buyhold = bt.run_engine(bars, bt.buy_hold_signals(bars), 1.0, oos_start)
        all_medians[sym] = statistics.median(oos) if oos else 0.0
        print(f"  {sym}: median IS {statistics.median(rets) * 100:+.1f}%, "
              f"median OOS {statistics.median(oos) * 100:+.1f}%, "
              f"beat-flat {sum(1 for v in oos if v > 0)}/{len(oos)}, "
              f"buy&hold {buyhold['total_ret'] * 100:+.1f}%")
        time.sleep(0.3)

    if all_medians:
        pos = sum(1 for v in all_medians.values() if v > 0)
        print(f"  symbols with positive median OOS: {pos}/{len(all_medians)}")

    # ---- 2. walk-forward on the original three ----
    print("\n=== walk-forward (4 folds, pick best IS config, trade next fold) ===")
    for sym in ["BTC", "ETH", "SOL"]:
        bars = get_klines(sym)[-365:]
        n = len(bars)
        fold = n // 4
        wf_cash = bt.INITIAL
        wf_trades = 0
        picks = []
        for i in range(3):  # 3 selection->trade cycles
            train = bars[:fold * (i + 1)]
            test = bars[fold * (i + 1):fold * (i + 2)]
            oos_start = len(train)
            results = grid_for(train, oos_start)
            best_cfg, best_r = max(results, key=lambda cr: cr[1]["total_ret"])
            picks.append(best_cfg)
            # trade the test fold with the picked config
            bt.SL_LEVELS = {"sl": best_cfg[2], "tp": best_cfg[3]}
            sig_full = bt.vol_momentum_signals(bars[:fold * (i + 2)], 10, 10,
                                               best_cfg[0], best_cfg[1])
            # map to test-fold execution: run engine on full prefix, take equity delta
            r = bt.run_engine(bars[:fold * (i + 2)], sig_full, 1.0,
                              fold * (i + 1))
            eq_before = None
            # recompute: equity at fold boundary vs end
            # simple approach: run engine on test fold alone starting at wf_cash
            sig_test = {k - fold * (i + 1): v for k, v in sig_full.items()
                        if k >= fold * (i + 1)}
            bt.SL_LEVELS = {"sl": best_cfg[2], "tp": best_cfg[3]}
            r_test = bt.run_engine(test, sig_test, 1.0, None)
            wf_cash = wf_cash * (1 + r_test["total_ret"])
            wf_trades += r_test["n_trades"]
        print(f"  {sym}: walk-forward final {wf_cash:.0f} "
              f"({(wf_cash / bt.INITIAL - 1) * 100:+.1f}%), "
              f"{wf_trades} trades, picks {picks}")


if __name__ == "__main__":
    main()