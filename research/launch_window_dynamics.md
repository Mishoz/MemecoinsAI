# Launch-Window Dynamics — Rug vs Hold (observational)

Status: MEASURED (observational, post-fix clean data). NOT a trading rule and
NOT a buy signal. Small sample — directional only, do not generalize.

Sample: ~44 active pump.fun launches (>=2 SOL raised on the bonding curve),
tracked across the 30-minute launch window on 2026-12-06, AFTER the graduation
sanity-floor fix (commit 4b2aaee). 262 mints were tracked in total, but most
never raised >=2 SOL (dead / unbought) and are excluded here.

Data source: launch_tracker.py bonding-curve reads (real SOL raised + mcap
proxy) fed by PumpPortal `subscribeNewToken`. Clean dataset:
`data/launch_trajectories.jsonl` (~17k rows), `data/launch_outcomes.jsonl`
(169 rows after quarantining 4 false-graduation anomalies).

Coverage check (2026-12-06): these ARE fresh pairs, caught at birth. Of 316
tracked mints, the median first-snapshot age is 0s and the max is 20s — 96%
were caught within 15s of launch, 100% within 60s. Zero tokens were observed
after the fact (0/316 first seen older than 300s), and fresh launches keep
arriving continuously (newest seen ~3 min prior, at age 0s). So every finding
below is measured from launch on truly fresh pairs, not stale tokens.

## Findings

1. **Rug rate is very high.** 33 of 44 active tokens (~75%) lost >=70% of their
   peak SOL-raised within the 30-min window.

2. **Collapse timing — a 5-min watch is not enough.** Of the 33 rugs, the 50%+
   collapse from peak happened: within the first 5 min → 20 (61%); 5–15 min → 11
   (33%); after 15 min → 2 (6%). A ~15-minute continuous watch would flag ~94%
   of rugs; a 5-minute-only watch misses ~39% of them (the mid/late dumpers).

3. **Early drawdown is a strong rug predictor.** Tokens that drop >=60% within
   the first 5 minutes rug at ~95% (20 of 21). Minimal early drawdown (<10%) is
   better (~33% hold) but still ~60% rug — late dumpers exist, so "no early
   crash" is necessary, not sufficient.

4. **Clean holds are rare (~10%).** DIMBULL, CHIMGUEST and "the three" never
   collapsed 50%+ and held their SOL across the full window. GLOOP is NOT a clean
   hold: it crashed ~77% at 163s then recovered (volatile, bad entry despite a
   good final kept%).

5. **Launch size does NOT predict outcome.** Rugs raised anywhere from 0.03 to
   67.6 SOL; holds raised 2–20 SOL. The biggest raiser (PQSB, 67.6 SOL) went to
   0. The predictive signal is post-launch collapse behaviour, not how much was
   raised at launch.

6. **Serial launchers rug 100% of the time (creator concentration).** Creators
   were recovered from live + archived outcomes (457 mints). Of 30 active tokens
   with a known creator, 4 creators had launched >=2 tokens each — 10 tokens
   total, and ALL 10 rug (0 holds): EPzy7jrUmcvy (GREEN/BOUNCE/WASB),
   32ksQ3ncccyP (bro/chuchu/chuchu), EWowkVWKpxQA (fomo x2), BRzx5juYNWZL
   (Baxter/Tony). Single-token creators rug at 65% (n=20). So creator history
   adds signal on top of the base rug rate. Note: these repeat-launch tokens are
   all small (peak 2.2–5.1 SOL) — consistent with a "serial small-token farmer"
   pattern rather than big-token ruggers.

7. **A crash is almost always fatal; "never crashed" is the cleanest hold
   signal.** Of tokens that dropped >=50% from peak at any point: only 2 of 26
   early crashers (within the first 5 min) recovered to a hold (8%) — GLOOP and
   GREG; 0 of 16 late crashers recovered (0%). Conversely, all 8 tokens that
   never crashed 50%+ across the whole window ended as holds (100%): DIMBULL,
   CHIMGUEST, "the three", Rockstar, USAGI (plus COMB/Kaonashi, which are
   under-sampled artefacts, and L=ARP, which is mcap-ambiguous). Caveat: "never
   crashed" is only knowable at the END of the window, so it is a clean
   classifier, not an early trigger — the strongest real-time signal remains
   early drawdown, which is weaker.

8. **First confirmed graduation — and it validates the sanity floor.** After
   ~3.5 h / 332 mints, exactly ONE token graduated: Miller "The Miner"
   (3dvngysxuPsTA3CYmWymQ5WP88U4hHWznchsAi4Bpump). It raised 77.49 SOL,
   climbed to bonding-curve progress 0.98, then flipped to complete=True with
   reserves drained to 0 (curve bought out, SOL moved to the DEX pool) ~306 s
   (~5 min) after launch. DexScreener confirms the migration — it now trades on
   PumpSwap and Meteora with liquidity. This is the opposite profile from the
   four false graduations (0.00–0.03 SOL, never held reserves): Miller held
   real reserves before completing, so the MIN_GRADUATION_SOL=10.0 floor
   correctly let it through and correctly rejected the anomalies. Note: the
   mcap proxy explodes near graduation (peak read 3957 SOL as real_token -> 0),
   so mcap is unreliable in the final seconds — but SOL raised, progress, and
   complete=True are unambiguous, and DexScreener corroborates. Graduation is
   rare in this sample: 1 of ~332 (~0.3%).

## Caveats

- n is small (~44 active) and the dataset is live/growing; counts shift as the
  tracker runs.
- The serial-launcher finding rests on only 4 repeat creators (10 tokens) and
  18 active tokens still lack a known creator (unresolved / not yet in any
  outcome file). Treat the 100% figure as a strong hint, not a proven rate.
- 4 of the 9 "holds" (kept>70%) are under-sampling artefacts — only 1–4
  snapshots, so kept=100% is unverified: COMB, Kaonashi, Miller, JACK.
- **Metric disagreement:** L=ARP held 78.5% of peak SOL-raised but its mcap proxy
  fell ~83%. SOL-raised and price-based "hold" metrics can diverge; treat such
  cases as ambiguous, not clean holds.
- mcap here is a bonding-curve proxy (~6% calibration against PumpPortal), not a
  DEX price. Pre-graduation tokens are not indexed on DexScreener.
- "held" means no 50%+ collapse was observed in the window — not a prediction,
  not an endorsement, not financial advice.

## Actionable (research only)

- Watch the first ~15 minutes continuously. A >=60% drop inside the first 5
  minutes is a strong AVOID signal (~95% rug). A token that never collapses and
  holds steady SOL is a rare (~10%) clean hold, identifiable only after the fact.
- Check the creator's launch history before considering a token. A creator who
  has already rug-pulled recent launches is a strong avoid signal (10/10 rugs in
  this sample vs 65% for first-time creators) — but the sample is tiny.