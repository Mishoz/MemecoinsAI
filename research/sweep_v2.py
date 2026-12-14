"""
Robustness sweep for volume-confirmed momentum (v2 engine).
Tests the strategy family, not one point: momentum threshold x volume
multiplier x SL/TP, across 3 symbols and 3 windows (180/365/730 days).
Reports how much of the grid is positive IS and OOS — robustness evidence.
"""
import itertools
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import backtest_v2 as bt  # noqa: E402
from data_layer import get_klines, SYMBOLS  # noqa: E402

WINDOWS = [180, 365, 730]
MOM_THRS = [0.03, 0.05, 0.07]
VOL_MULTS = [1.2, 1.5, 2.0]
SLTP = [(0.02, 0.08), (0.03, 0.10), (0.05, 0.15)]


def main():
    results = []
    for sym in SYMBOLS:
        bars_all = get_klines(sym)
        for window in WINDOWS:
            if len(bars_all) < window:
                continue
            bars = bars_all[-window:]
            oos_start = int(len(bars) * 0.6)
            for thr, mult, (sl, tp) in itertools.product(
                    MOM_THRS, VOL_MULTS, SLTP):
                bt.SL_LEVELS = {"sl": sl, "tp": tp}
                sig = bt.vol_momentum_signals(bars, 10, 10, thr, mult)
                r = bt.run_engine(bars, sig, 1.0, oos_start)
                results.append({
                    "sym": sym, "window": window, "thr": thr, "mult": mult,
                    "sl": sl, "tp": tp,
                    "ret": r["total_ret"], "dd": r["max_dd"],
                    "trades": r["n_trades"], "win": r["win_rate"],
                    "oos": r["oos_ret"], "oos_dd": r["oos_dd"],
                })

    # summary
    pos_is = sum(1 for r in results if r["ret"] > 0)
    pos_oos = sum(1 for r in results if r["oos"] is not None and r["oos"] > 0)
    print(f"grid: {len(results)} runs | positive IS {pos_is} "
          f"({pos_is / len(results) * 100:.0f}%) | "
          f"positive OOS {pos_oos} "
          f"({pos_oos / max(1, sum(1 for r in results if r['oos'] is not None)) * 100:.0f}%)")

    # per-symbol breakdown
    for sym in SYMBOLS:
        sub = [r for r in results if r["sym"] == sym]
        if not sub:
            continue
        pi = sum(1 for r in sub if r["ret"] > 0)
        po = sum(1 for r in sub if r["oos"] is not None and r["oos"] > 0)
        print(f"  {sym}: {len(sub)} runs, {pi} positive IS, {po} positive OOS, "
              f"median IS {sorted(r['ret'] for r in sub)[len(sub)//2] * 100:+.1f}%")

    # top configs by OOS return (min 3 trades)
    ranked = sorted([r for r in results if r["oos"] is not None and r["trades"] >= 3],
                    key=lambda r: -r["oos"])
    print("\nTOP 10 by OOS return (>=3 trades):")
    for r in ranked[:10]:
        print(f"  {r['sym']} {r['window']}d thr={r['thr']:.0%} mult={r['mult']} "
              f"sl/tp={r['sl']:.0%}/{r['tp']:.0%} | IS {r['ret'] * 100:+.1f}% "
              f"OOS {r['oos'] * 100:+.1f}% (dd {r['oos_dd'] * 100:.1f}%) "
              f"{r['trades']}tr win {r['win'] * 100:.0f}%")

    # worst configs
    print("\nBOTTOM 5 by OOS return:")
    for r in ranked[-5:]:
        print(f"  {r['sym']} {r['window']}d thr={r['thr']:.0%} mult={r['mult']} "
              f"sl/tp={r['sl']:.0%}/{r['tp']:.0%} | IS {r['ret'] * 100:+.1f}% "
              f"OOS {r['oos'] * 100:+.1f}% {r['trades']}tr")

    # consistency: same config positive across all symbols/windows?
    from collections import defaultdict
    by_cfg = defaultdict(list)
    for r in results:
        by_cfg[(r["thr"], r["mult"], r["sl"], r["tp"])].append(r)
    print("\nconfigs positive in ALL runs (true robustness):")
    n_robust = 0
    for cfg, runs in by_cfg.items():
        if all(r["ret"] > 0 and (r["oos"] or -1) > 0 for r in runs):
            n_robust += 1
            print(f"  thr={cfg[0]:.0%} mult={cfg[1]} sl/tp={cfg[2]:.0%}/{cfg[3]:.0%} "
                  f"({len(runs)} runs, min IS {min(r['ret'] for r in runs) * 100:+.1f}%, "
                  f"min OOS {min((r['oos'] or 0) for r in runs) * 100:+.1f}%)")
    if n_robust == 0:
        print("  none — edge is parameter-sensitive, not family-robust")


if __name__ == "__main__":
    main()