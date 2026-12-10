# Mayhem Mode: platform-engineered attention injection (F42)

**Data provenance.** The graduation-lift numbers below are computed from this
project's own `pumpfun_corpus/tokens.parquet` (798,430 launches, window
2026-06-05 → 2026-07-14, DuckDB read-only) — internal data; no external source
backs those figures. Mayhem Mode feature description and risk language cite the
pump.fun official documentation [51][52]. Dataset caveats come from the corpus's
own `KNOWN_ISSUES.md` (§1.1, §5.2).

**Window note.** The corpus window (Jun–Jul 2026) is OUT-OF-SAMPLE relative to
the ~1-month recency gate, so every figure here is out-of-sample replication
only, not a live signal.

## What Mayhem Mode is

Mayhem Mode is a pump.fun token-launch setting in which an autonomous AI trading
agent actively trades eligible coins during their first 24 hours [51]. When it is
enabled the agent mints 1,000,000,000 additional tokens (2,000,000,000 total
supply) and trades the coin "by buying and selling the coin with equal
probabilities in a random walk"; unsold tokens are burned after 24 hours [51].
The setting "can only be enabled during coin creation, never after coin creation"
[51]. pump.fun states the goal explicitly: inject volume and price variance to
attract traders and visibility, because "this increased attention should increase
the odds that coins reach higher market caps" [51]. The disclaimer adds that the
bot "is not attempting to earn gains from token trading" and that users accept the
risk that the reported price "is inaccurate with respect to the execution price"
[52].

## Observability at launch

Because Mayhem Mode can only be enabled at coin creation [51], the flag is a
launch-time attribute and is observable at the decision point. Our live scanner
already parses it (`pumpfun_scanner.py` reads `is_mayhem_mode` from the PumpPortal
feed) and tags mayhem launches with a `mayhem_mode(high_risk)` flag (no score
change). The "is it observable at launch?" gate is therefore YES.

## Graduation lift (internal data)

In `tokens.parquet`, mayhem tokens (`is_mayhem_mode=True`, n=109,561) graduate at
2.2754% vs 0.4639% for non-mayhem (n=688,869) — a raw 4.9× lift. But mayhem
adoption ramps across the window (6.6% of June launches → 29.7% of July), so the
pooled lift is era-inflated. Controlling for month, the ORGANIC graduation lift
(graduated AND ≥60 s to graduation, which excludes instant/bundled "graduations")
is:

| month | mayhem organic | non-mayhem organic | lift | n (mayhem vs non) |
|---|---|---|---|---|
| Jun | 0.0684% | 0.0147% | 4.65× | 36,565 vs 515,956 (~25 vs ~76 organic grads) |
| Jul | 2.0344% | 0.3314% | 6.14× | 72,996 vs 172,913 (~1,485 vs ~573) |

The raw all-graduation lift INVERTS in June (0.43×) because ~93% of June's
non-mayhem graduations are instant bundles (grad_all 0.2188% vs grad_org 0.0147%);
the organic measure is the honest one. The June organic cell is tiny (~25
graduates), so only the July figure is robust.

Re-running the `dev_buy_pct` stratification on the CORRECTED column
(`dev_buy_pct_corrected`, per `KNOWN_ISSUES.md` §1.1) shows the lift is positive
in every bucket and strongest for low-dev-involvement mayhem tokens:

| dev_buy_pct (corrected) | mayhem organic | non-mayhem organic | lift |
|---|---|---|---|
| <1% | 1.83% | 0.026% | 69× |
| 1–5% | 0.57% | 0.071% | 8.0× |
| 5–15% | 0.30% | 0.156% | 1.94× |
| 15+% | 0.41% | 0.161% | 2.52× |

The earlier stratification that showed a "weak" lift in the 5–15% bucket (1.45×)
was an artifact of the uncorrected column, which is inflated ~2× for mayhem
tokens — confirmed here: the original/corrected mean ratio is exactly 2.0.

## Mechanism resolution: platform engineering, not an edge

The organic graduation lift is pump.fun's stated design goal working as intended.
pump.fun built Mayhem Mode to "inject volume and price variance" and raise "the
odds that coins reach higher market caps" [51] — which is precisely what a
graduation-rate lift is. The lift is therefore synthetic attention injection, not
an emergent signal of token quality or smart-money activity. Two further facts
kill any "follow the boost" trade: the agent trades in a random walk with equal
buy/sell probability, so there is no directionality to front-run [51]; and the bot
"is not attempting to earn gains from token trading" [52].

## Corroboration from the dataset's own audit

The corpus's `KNOWN_ISSUES.md` independently documents both key facts. §5.2
records the Mayhem Mode rollout as a dated regime break — "A new token type (2B
supply) did not exist before this date, and ramped to ~28-30% of new launches
within three weeks" — confirming the adoption ramp I measured is a real platform
change, not noise. §1.1 documents the 2B-supply concentration bug at a scale of
109,561 tokens, exactly matching the mayhem count, and mandates the `*_corrected`
columns used above.

## Caveats

- **Out-of-sample window.** Jun–Jul 2026 corpus; the recency gate makes this
  replication only.
- **Graduation ≠ profit.** F37 showed post-graduation dumps are the norm; a higher
  graduation rate does not imply a positive return from buying.
- **Synthetic, non-directional attention.** The agent random-walks with equal
  buy/sell probability [51]; there is no directional flow to trade.
- **Execution-price risk.** pump.fun warns the reported price may be inaccurate vs
  the execution price for mayhem tokens [52].
- **Trade-data corruption.** `KNOWN_ISSUES.md` §3.1 (3.38% of `sol_amount` rows
  corrupted), §3.2 (7.03% null prices) and §3.3 (System Program wallet = 19.92% of
  trades) make any SOL-denominated P&L on this corpus unreliable, so no
  profitability kill-test was run here — it would be misleading.
- **June organic cell is tiny** (~25 graduates); the June lift is directional only.

## What this changes

Mayhem Mode is a **risk marker, not a buy signal** — the scanner's existing
`mayhem_mode(high_risk)` treatment is correct and should stay. This note resolves
the "platform mechanics vs edge" question definitively: the mayhem graduation lift
is the platform's engineered attention injection, so it is NOT an offensive-edge
candidate. T16 closes as a NEGATIVE (mechanism-explained) result. The one durable,
actionable takeaway is that `is_mayhem_mode` is a clean, launch-time-observable
flag the scanner already carries — useful as an AVOIDANCE/risk filter, not an
entry signal.

## Sources

[51] https://pump.fun/docs/mayhem-mode — Introducing Mayhem Mode - pump.fun
[52] https://pump.fun/docs/mayhem-mode-disclaimer — Mayhem Mode Disclaimer - pump.fun
