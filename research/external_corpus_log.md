

---

## Run 2026-12-12T16:29:22+00:00

# External-corpus replication — Slinky21 Pumpfun corpus (798,430 launches)

Independent pre-block0 window (Jun 5 – Jul 14 2026). MIT licence, free/self-serve.

## R4-REFINE — dev concentration x launch-time buy size
Base graduation (suspect-excluded): 0.832% (n=661243). Flow cut q66 = 1.00 SOL.

| flow | dev cell | n | k | rate | lift |
|---|---|---|---|---|---|
| low+mid | dev<=0.5 | 263237 | 2469 | 0.938% | 1.13x |
| low+mid | 0.5-5 | 187117 | 818 | 0.437% | 0.53x |
| low+mid | 5-10 | 0 | 0 | 0.000% | 0.00x |
| low+mid | >10 | 1 | 0 | 0.000% | 0.00x |
| high | dev<=0.5 | 0 | 0 | 0.000% | 0.00x |
| high | 0.5-5 | 22486 | 131 | 0.583% | 0.70x |
| high | 5-10 | 102126 | 372 | 0.364% | 0.44x |
| high | >10 | 86276 | 1711 | 1.983% | 2.38x |

## F58-EXT — clean creator history gradient
- creator_past_rugs: rugs==0 1.213% (n=169956), rugs>=1 0.579% (n=626975)
- creator_past_tokens: past==0 1.149% (n=165595), past1-10 0.567% (n=169863), past11-100 0.554% (n=194983), past>100 0.654% (n=266490)

## T25-CLOSE — post-graduation value (n=5669 graduates)
- failed (dead/pump_dump/slow_bleed): 4548 (80.2%)
- sustained: 194 (3.4%)
- price_change_1h_pct: median -58.95%, mean 59.13%, frac>0 0.207
- price_change_6h_pct: median -81.73%, mean 32.23%, frac>0 0.146
- price_change_24h_pct: median -86.68%, mean 25.78%, frac>0 0.122
- price_change_36h_pct: median -94.03%, mean 22.79%, frac>0 0.109
- liquidity/rug: {"still_liquid_at_24h": 1758, "still_liquid_at_48h": 6, "rug_detected": 181}

## SUSTAINED-PROFILE — ex-ante identification of the only value-retaining cell

Join postgard labels onto tokens (798,430 rows; 5,669 graduated labelled). Ex-ante
feature medians by outcome label (pre-graduation columns only):

| label | n | dev% | initialBuy SOL | top10% | ttg s | peakMC | mayhem% | rugs==0% |
|---|---|---|---|---|---|---|---|---|
| sustained | 194 | 9.75 | 2.96 | 46.7 | 21 | 411 | 2.6 | 64.9 |
| major_pump | 607 | 0.74 | 0.28 | 46.1 | 65 | 401 | 46.6 | 34.8 |
| minor_pump | 320 | 1.74 | 0.50 | 46.2 | 79 | 404 | 37.2 | 40.0 |
| pump_dump | 1072 | 0.74 | 0.30 | 43.8 | 115 | 72 | 47.9 | 39.7 |
| slow_bleed | 784 | 15.17 | 4.00 | 43.8 | 3 | 188 | 3.1 | 48.6 |
| dead | 2692 | 0.35 | 0.14 | 42.5 | 50 | 37 | 57.1 | 29.2 |

The sustained winners (the ONLY 100%-positive-at-24h cell) share a coherent profile:
clean creator history, high dev concentration, large launch buy, fast graduation, and
almost never mayhem mode.

### Leakage-free ex-ante rule + ablation
Rule (pre-graduation features only): `creator_past_rugs==0 AND dev%>5 AND
initial_buy_sol>1 AND not mayhem`.

- Matches 32,512 / 798,430 launches (4.07%).
- Graduation rate of matches: **2.34%** (3.3× base 0.71%).
- Of rule graduates, sustained: 63/760 = **8.29%** (2.4× base sustained-among-grads 3.41%).
- Sustained recall: 63/194 = **32.5%** (the rule misses ~2/3 of sustained winners).

Ablation (sustained recall / graduation rate of matches):
- not-mayhem only: recall **97.4%**, grad 0.46% (below base — mayhem is the graduation mill)
- ibs>1 only: recall 68.0%, grad 1.02%
- rugs==0 only: recall 64.9%, grad 1.21%
- dev>5 only: recall 62.4%, grad 1.10%
- rugs0+dev>5: recall 33.0%, grad 2.33%
- FULL rule: recall 32.5%, grad 2.34%

### Mayhem insight
Mayhem-mode tokens graduate at ~5× the non-mayhem rate (2.28% vs 0.46%) but are only
**2.6% of sustained winners** vs **57% of dead graduates** — mayhem is a pump-dump
graduation mill, not a value signal. This externally validates the scanner's existing
`mayhem_mode(high_risk)` flag (pumpfun_scanner.py:352) as an avoidance input.

### Scanner convergence (no new code needed)
Every ex-ante feature of the sustained profile is ALREADY captured live:
clean creator → serial_rug_score / F58 first-launch; dev>5% → R4 holder capture
(`dev_share`, shipped 33eef87); initialBuy>1 → `initialBuy` (scanner:13); not-mayhem
→ `mayhem` flag (scanner:310/352). The 798K corpus independently confirms that today's
R4 capture supplies the exact missing feature (dev concentration) for the only
value-retaining cell.

### Caveats (monetization stays closed)
Sustained = 3.4% of graduates; graduates = 0.71% of launches; sustained tokens are
**0.1% liquid at 48h** (6/5,669). Even a perfect ex-ante profile addresses a vanishing
universe with no exit liquidity. Identification is possible; monetization is not.
This refines the avoidance/ranking stack only — consistent with the −EV verdict and
AGENTS.md §8 (research scoring, never a trade action).