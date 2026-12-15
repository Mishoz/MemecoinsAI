# More pump.fun-native strategies — dip / breakout / near-graduation (2026-12-15)

**Question.** The launch lottery (buy at a market-cap threshold early, exit at the
peak) is the flagship DEX-side edge. Do OTHER pump.fun-native entry strategies —
distinct from early momentum/threshold buying — offer a realizable edge on the
dense launch-trajectory corpus (34,142 mints)?

**Method.** `pumpfun_strategy_test.py` + `neargrad_validation.py`, read-only on
`data/launch_trajectories.jsonl`. Every entry/exit is on an OBSERVED trajectory
point; constant-product slippage `D·ln(1+P/D)` with `D = sol_raised` at the exit
point; 20-SOL stake; 1% fee allowance; exit must occur within 1h of entry. Three
new strategy families, each entered on its signal then exited at the max-mcap
point within 1h (oracle), plus a set of REALIZABLE exits for the winner.

## Results — nine new strategies (oracle peak exit)

| strategy | n | EV/stake | win% | med payoff |
|---|---|---|---|---|
| dip 20% (retrace from running peak) | 2,028 | −48.0% | 40.7% | 1.00x |
| dip 30% | 1,622 | −43.2% | 42.7% | 1.00x |
| dip 40% | 1,077 | −38.6% | 43.0% | 1.00x |
| breakout 1.5x initial | 2,505 | −5.2% | 50.7% | 1.00x |
| breakout 2.0x initial | 1,438 | +0.7% | 51.3% | 1.08x |
| breakout 3.0x initial | 524 | +9.4% | 50.2% | 1.27x |
| **neargrad progress ≥70%** | 2,602 | **+125.6%** | 65.8% | 1.47x |
| **neargrad progress ≥80%** | 1,676 | **+128.2%** | 70.1% | 1.47x |
| neargrad progress ≥90% | 937 | +98.4% | 68.4% | 1.47x |

- **Dip-buying (mean-reversion) FAILS** — retraced tokens keep dying; median
  payoff 1.00x, EV −38% to −48%. The opposite of the momentum lottery.
- **Breakout continuation is ~flat** — −5% to +9%; the first pump rarely continues
  enough to pay after slippage.
- **Near-graduation entry is the standout** — buying tokens at ≥70–80% bonding-curve
  progress gives the highest win rate found on this corpus (66–70%) and a median
  peak of ~1.5x entry.

## The neargrad edge is EXIT-CRITICAL (the honest part)

`neargrad_validation.py` + follow-up runs test realizable exits for neargrad ≥80%:

| exit | EV/stake | win% |
|---|---|---|
| oracle peak (= graduation) | +128.2% | 70.1% |
| path-based gradual-8 (semi-oracle) | +90.1% | 66.7% |
| **grid-sell orders (TRULY realizable)** | **+7 to +10%** | 32–42% |
| limit target 1.3–3x + trailing | −8% to +3% | 29–46% |
| fixed hold 30–60 min | −80.6% | 7.4% |
| fixed-interval tranches (time-based) | −6% to −74% | 7–32% |

Why: **graduation IS the peak** (the oracle and at-graduation exits are identical),
and `complete=True` is rare corpus-wide (744/34,142 mints) — only 31% of neargrad
entries carry a graduation marker. The peak lands ~6 snapshots (~9 min) after a
progress-80% entry, then the post-graduation collapse (94% lose >90%) begins. Any
exit that holds past the peak (fixed hold, long fixed-interval tranches) sells into
the collapse and goes negative; only exits AT the graduation moment capture the value.

**Entry depth is adequate:** median `sol_raised` at entry 41.2 SOL; 89.9% of entries
can absorb a 20-SOL stake.

## Verdict

- **No new family beats the launch lottery on truly-realizable EV.** Neargrad's
  headline +128% is oracle-bound; its realizable grid-sell form is **+7 to +10%
  EV/stake at a 32–42% win rate** — comparable to the lottery one-shot (+10%, 21%
  win) but with a higher win rate and a different (late-entry, quick-flip) profile.
- **Neargrad is worth keeping as a complementary, higher-win-rate sleeve**, not a
  replacement: it diversifies the entry timing (late vs the lottery's early) and
  its grid-sell realization is modestly positive net of slippage.
- **Meta-finding reinforced:** pump.fun value is concentrated at the graduation
  moment; oracle EV overstates what simple order types realize. The lottery's
  gradual/chunked exit and neargrad's grid-sell are the two realizable mechanics;
  both underperform the oracle, and both are exit-critical.
- Dip-buying and breakout continuation are CLOSED on this corpus.

## Reproduce
```
./venv/bin/python pumpfun_strategy_test.py     # nine strategies, oracle exit
./venv/bin/python neargrad_validation.py       # realizable-exit comparison
```