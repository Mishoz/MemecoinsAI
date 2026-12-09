# Ticker / symbol reuse as a "factory" signal (F36) - refuted as stated, mild serial-deployer proxy

**Status:** research - T8. Internal project data only. Historical window
2026-06-05 -> 2026-07-14 (outside the <=1-month freshness rule).

**Provenance.** Numbers from the project's own `pumpfun_corpus/tokens.parquet`
(798,430 mints) via read-only DuckDB. No external sources; nothing added to the
citation ledger. Tests Orangie's "repeating tickers = scam factory team" claim
[48] - the one part of that claim not yet tested (wallet reuse across mints was
tested separately in `bundle_detection.md`, F28/F29).

## Test 1 - corpus-wide symbol frequency: NO signal

If repeated tickers marked factory teams, mints whose symbol appears many times
should graduate worse. They do not - graduation is flat and non-monotonic:

| symbol reuse (corpus-wide) | n | graduation | lift |
|---|---|---|---|
| unique (appears once) | 90,927 | 0.660% | 0.93x |
| 2-4 mints | 84,874 | 0.853% | 1.20x |
| 5-9 mints | 67,184 | 0.865% | 1.21x |
| 10-49 mints | 201,629 | 0.799% | 1.12x |
| 50+ mints | 353,451 | 0.615% | 0.86x |

Baseline 0.713%. Symbol reuse is also universal, not a distinctive signature:
707,138 of 798,065 mints (88.6%) use a symbol seen >=2 times. The high-reuse
symbols are generic/popular tickers ('READ' 4,469 mints, 'ANSEM' 4,323, 'GG',
'SOL', 'ELON', 'PUMP'), not a team's repeated launches. Corpus-wide frequency
conflates "generic ticker" with "factory ticker" and isolates nothing.

## Test 2 - (creator, symbol) pair reuse: mild inverse signal, but a volume proxy

The faithful test of Orangie's claim is the SAME creator reusing the SAME symbol
across their OWN mints. That shows a mild gradient:

| (creator,symbol) pair reuse | n | graduation | lift |
|---|---|---|---|
| unique pair (creator used symbol once) | 353,893 | 0.943% | 1.32x |
| 2-4 mints | 152,409 | 0.586% | 0.82x |
| 5-9 mints | 73,882 | 0.464% | 0.65x |
| 10+ mints | 217,881 | 0.512% | 0.72x |

Reused-ticker deployers graduate ~0.65-0.82x vs 1.32x for one-off deployers - a
real but modest inverse signal. **However it is not Orangie's mechanism.** The
top pairs are single wallets launching thousands of generic-symbol mints
('at' x2,981, 'GG' x2,316, '50' x2,076, 'METHEREUM' x2,020, then short/emoji
symbols '9', '1st', 'tree', 'pill', up-arrow). These are high-volume spam/bot
deployers, not a team reusing distinctive tickers (Orangie's "SLG group" reused
Gua/Bob/etc.). The signal is therefore a proxy for **serial-deployer volume**,
consistent with the creator-reputation finding (F18-F20) and the wallet-reuse
result (F28), not a new ticker-factory edge.

## Verdict

Orangie's "repeating tickers" claim is **refuted as a distinctive factory
signature** (corpus-wide frequency is flat and dominated by generic tickers) and
**not actionable** even in its precise (creator,symbol) form (mild inverse signal
that is a serial-deployer-volume proxy, already covered by creator reputation).
No buy-side edge; at most a weak avoid-filter already subsumed by F18-F20/F28.

Read-only. No orders.

## Sources

[48] https://www.youtube.com/watch?v=gi-qv-Q19d8 — Orangie: How To Find INSIDER Wallets Trading SOLANA MEMECOINS
