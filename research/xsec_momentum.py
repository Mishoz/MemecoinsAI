"""
Cross-sectional momentum test: rank assets by trailing momentum, hold the
top-N leaders, rebalance weekly. Different structure from per-asset timing
— this is the "rank assets by recent gain and hold the leaders" family
tickfloor tested. Free Binance data, no lookahead (rank on closed bars,
execute next open).
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import backtest_v2 as bt  # noqa: E402
from data_layer import get_klines  # noqa: E402

SYMS = ["BTC", "ETH", "SOL", "XRP", "DOGE"]
MOM_P = 10
FEE = bt.FEE
SLIP = bt.SLIP
INITIAL = bt.INITIAL


def align(bars_by_sym):
    """Return (dates, close_matrix, open_matrix, vol_matrix) aligned by day."""
    # use BTC dates as the calendar
    cal = [b["t"] for b in bars_by_sym["BTC"]]
    idx = {t: i for i, t in enumerate(cal)}
    n, k = len(cal), len(SYMS)
    C = [[None] * k for _ in range(n)]
    O = [[None] * k for _ in range(n)]
    V = [[None] * k for _ in range(n)]
    for j, sym in enumerate(SYMS):
        for b in bars_by_sym[sym]:
            i = idx.get(b["t"])
            if i is not None:
                C[i][j] = b["c"]
                O[i][j] = b["o"]
                V[i][j] = b["v"]
    return cal, C, O, V


def run_xsec(cal, C, O, V, top_n, rebal_every, mom_p=MOM_P,
             exit_on_neg=True):
    n = len(cal)
    k = len(SYMS)
    cash = INITIAL
    holdings = [0.0] * k       # qty per symbol
    equity = []
    peak = INITIAL
    max_dd = 0.0
    trades = 0
    for i in range(n):
        # rebalance decided on close of i-1, executed at open of i
        if i > 0 and (i - 1) % rebal_every == 0 and i - 1 >= mom_p:
            j_prev = i - 1
            mom = []
            for j in range(k):
                if C[j_prev][j] and C[j_prev - mom_p][j]:
                    mom.append(((C[j_prev][j] - C[j_prev - mom_p][j])
                                / C[j_prev - mom_p][j], j))
                else:
                    mom.append((-999, j))
            mom.sort(reverse=True)
            targets = set(j for _, j in mom[:top_n])
            px = [O[i][j] for j in range(k)]
            # sell everything not in targets
            for j in range(k):
                if holdings[j] > 0 and j not in targets:
                    proceeds = holdings[j] * px[j] * (1 - SLIP)
                    cash += proceeds - proceeds * FEE
                    holdings[j] = 0.0
                    trades += 1
            # total equity, then buy targets equal-weight from cash
            equity_now = cash + sum(holdings[j] * px[j] for j in range(k))
            cash_per = equity_now / len(targets) if targets else 0.0
            for j in targets:
                if holdings[j] > 0:
                    continue
                spend = min(cash_per, cash)
                if spend <= 0:
                    continue
                fee = spend * FEE
                qty = (spend - fee) / (px[j] * (1 + SLIP))
                holdings[j] = qty
                cash -= spend
                trades += 1
        # mark to market at close
        eq = cash + sum(holdings[j] * (C[i][j] or 0) for j in range(k))
        equity.append(eq)
        peak = max(peak, eq)
        if peak > 0:
            max_dd = max(max_dd, (peak - eq) / peak)
    final = cash + sum(holdings[j] * (C[-1][j] or 0) for j in range(k))
    ret = (final - INITIAL) / INITIAL
    return ret, max_dd, trades, equity


def main():
    bars = {s: get_klines(s)[-365:] for s in SYMS}
    cal, C, O, V = align(bars)
    oos = int(len(cal) * 0.6)
    print("Cross-sectional momentum (rank top-N by 10d mom, weekly rebal):")
    print(f"{'config':22} {'ret':>8} {'DD':>7} {'trades':>7}")
    for top_n in [1, 2, 3]:
        for rebal in [5, 7, 14]:
            ret, dd, tr, eq = run_xsec(cal, C, O, V, top_n, rebal)
            # OOS-only: equity from oos index
            oos_ret = (eq[-1] / eq[oos] - 1) if eq[oos] > 0 else 0
            print(f"top{top_n} rebal{rebal:<2}      {ret*100:+7.1f}% "
                  f"{dd*100:6.1f}% {tr:7d}  OOS{oos_ret*100:+7.1f}%")
    # benchmark: buy&hold equal-weight all 5
    bh = (C[-1][0] and 0)
    eq_bh = []
    for j in range(len(SYMS)):
        pass
    # equal-weight buy and hold
    port = []
    for i in range(len(cal)):
        vals = [C[i][j] / C[0][j] for j in range(len(SYMS)) if C[0][j]]
        port.append(sum(vals) / len(vals))
    bh_ret = port[-1] - 1
    print(f"{'buy&hold equal-wt':22} {bh_ret*100:+7.1f}%")


if __name__ == "__main__":
    main()