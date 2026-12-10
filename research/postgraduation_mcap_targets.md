# Post-migration $300K-mcap coins → $1M target: transient pumps, -96.8% median hold, no ex-ante signal (F72)

**Status:** research — T54. Internal project data only. Historical window
2026-06-05 → 2026-07-14 (outside the ≤1-month freshness rule; background/OOS).

**Hypothesis tested.** User proposal: find coins that have migrated (graduated)
and sit at ~$300K market cap, expected to reach $1M+. Is that a better plan than
launch-window analysis?

**Provenance.** Numbers from the project's own
`pumpfun_corpus/postgard_snapshots.parquet` (1,392,085 clean snapshots across
5,701 graduated mints, 0–48h after graduation) via read-only DuckDB. Same
substrate as F37 (`postgraduation_lottery.md`). No external sources; nothing
added to the citation ledger.

## The funnel is narrow

Of 5,701 graduates, only **5.1% (290)** ever peak at ≥$300K mcap, and only
**1.19% (68)** ever peak at ≥$1M, within the 0–48h window. Reaching $300K is
already top ~5%; $1M is top ~1%.

## The $300K → $1M continuation is real but transient

Of the 290 mints that touched $300K, **23.4% (68)** went on to touch $1M within
the window (55.2% reached $500K). So the hit rate is not negligible — but it is
a maximum-favorable-excursion, not an ending value.

## Buying at $300K is buying the top

From the first $300K touch to the window's last snapshot (n=290):

| metric | value |
|---|---|
| median return | **-96.8%** |
| mean return | -91.8% |
| ended above entry | **0.0%** |
| ended down >50% | 98.6% |

Not one mint ended above its $300K entry. The $1M pumps are purely transient
windows; every pumper then dumped below entry. This is F37's "graduation is a
milestone/top, not a bottom," entered even later.

## No clean ex-ante discriminator at the $300K point

At the first $300K touch, reach_1M (n=68) vs no_1M (n=222):

| feature | reach_1M | no_1M |
|---|---|---|
| buy_pressure_1h | 0.630 | 0.627 |
| volume_1h | $222K | $255K |
| volume_24h | $1.16M | $605K |
| liquidity_usd | $130K | $44K |

Buy pressure — the cleanest microstructure predictor — is **identical**. The only
gap (liquidity 2.9×, volume_24h 1.9×) is confounded: deeper liquidity and
cumulative volume are partly a *consequence* of the pump already underway, not a
prior predictor, and even those mints dump (0.0% positive). This re-confirms
T12/F38: pumpers are only weakly predictable ex-ante. (`price_change_*` columns
are anomalous in this parquet and were not used.)

## Verdict

**Not a better plan.** Buying migrated coins at ~$300K expecting $1M is the same
exit-liquidity lottery as F37, entered later and measurably worse: median hold
return -96.8% with 0.0% positive, the $1M pumps are transient and not ex-ante
predictable, and the funnel is narrow (5.1% reach $300K). A 23.4% transient hit
rate is not an edge when you cannot (a) predict which mints pump and (b) exit
near the peak before the dump.

## Caveats

- Historical window (June–July 2026), ~5 months old; the current market may
  differ. Background/OOS, not a fresh-window discovery.
- The 0–48h window caps observation; mints needing longer to reach $1M are not
  counted (23.4% is window-bounded).
- No live post-migration mcap capture exists (the tracker resolves at graduation
  and never prices the migrated pool), so a fresh-window replication would need a
  new data pipeline (DEX API / RPC pool state).
- n=68 winners is a small sample; the liquidity gap is directional.

Read-only. No orders.