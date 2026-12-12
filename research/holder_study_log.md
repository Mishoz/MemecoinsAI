# R4 holder study — run log

Pre-registered design + gates: holder_study.py docstring and
research/PATTERN_INDEX.md section 1. Claims only on gate-clearing runs.

## Run 2026-12-12T17:49:53+0200

- joined 412 mints (pending 154), 5 graduates, base 1.214%
- median dev_share: graduated 0.17699 vs not 0.00176
- C0 dev_share==0: n=86 k=0 rate=0.0% lift=0.0x p_corr=1.0 -> near-miss
- C1 (0,1%]: n=193 k=0 rate=0.0% lift=0.0x p_corr=0.379 -> near-miss
- C2 (1%,5%]: n=57 k=1 rate=1.754% lift=1.446x p_corr=1.0 -> no
- C3 >5%: n=76 k=4 rate=5.263% lift=4.337x p_corr=0.0557 -> near-miss
- VERDICT: none. Near-miss (NOT claims): C0 dev_share==0, C1 (0,1%], C3 >5%

## Run 2026-12-12T17:54:29+0200

- joined 435 mints (pending 152), 6 graduates, base 1.379%
- median dev_share: graduated 0.13593 vs not 0.00176
- C0 dev_share==0: n=88 k=0 rate=0.0% lift=0.0x p_corr=1.0 -> near-miss
- C1 (0,1%]: n=207 k=0 rate=0.0% lift=0.0x p_corr=0.2257 -> near-miss
- C2 (1%,5%]: n=63 k=1 rate=1.587% lift=1.151x p_corr=1.0 -> no
- C3 >5%: n=77 k=5 rate=6.494% lift=4.708x p_corr=0.0173 -> survivor
- VERDICT: survivor(s): C3 >5%

## Run 2026-12-12T17:57:05+0200

- joined 442 mints (pending 152), 6 graduates, base 1.357%
- median dev_share: graduated 0.13593 vs not 0.00176
- C0 dev_share==0: n=88 k=0 rate=0.0% lift=0.0x p_corr=1.0 -> near-miss
- C1 (0,1%]: n=212 k=0 rate=0.0% lift=0.0x p_corr=0.2206 -> near-miss
- C2 (1%,5%]: n=64 k=1 rate=1.562% lift=1.151x p_corr=1.0 -> no
- C3 >5%: n=78 k=5 rate=6.41% lift=4.722x p_corr=0.0171 -> survivor
- strat sol>=50: dev>5% 5/8 (62.5%) | dev<=5% 1/2 (50.0%)
- strat sol<50: dev>5% 0/70 (0.0%) | dev<=5% 0/362 (0.0%)
- VERDICT: survivor(s): C3 >5%

## Run 2026-12-12T20:59:24+0200

- joined 1038 mints (pending 176), 15 graduates, base 1.445%
- median dev_share: graduated 0.10619 vs not 0.00176
- C0 dev_share==0: n=233 k=1 rate=0.429% lift=0.297x p_corr=0.5945 -> near-miss
- C1 (0,1%]: n=444 k=0 rate=0.0% lift=0.0x p_corr=0.0062 -> survivor
- C2 (1%,5%]: n=167 k=2 rate=1.198% lift=0.829x p_corr=1.0 -> no
- C3 >5%: n=194 k=12 rate=6.186% lift=4.28x p_corr=0.0001 -> survivor
- strat sol>=50: dev>5% 12/19 (63.2%) | dev<=5% 3/5 (60.0%)
- strat sol<50: dev>5% 0/175 (0.0%) | dev<=5% 0/839 (0.0%)
- VERDICT: survivor(s): C1 (0,1%], C3 >5%
