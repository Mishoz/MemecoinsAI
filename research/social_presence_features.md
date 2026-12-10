# Launch-time social presence (live capture) — F64

**Sources:** internal capture only (`data/social_metadata.jsonl`, `data/launch_outcomes.jsonl`).
No external sources; nothing added to the citations ledger (internal-only note). Probe
`Datasets/t38_social_presence.py` (read-only, local data only, no RPC); output
`Datasets/t38_out.txt`.

**Window:** live capture, 2026-12-06 → 2026-12-10 UTC (the current accumulating window). This is a
fresh-window result, distinct from the historical red_pump window (2026-05-08 → 06-10) behind
F25–F27 in `redpump_social_presence.md`.

## Provenance — why this needs a `meta_fetched` restriction

`social_capture.py` (`handle_event`) records two different kinds of field:

- `has_uri`, `symbol`, `name` come from the PumpPortal **create-event payload** (true ex-ante).
- `website`, `twitter`, `telegram` come from `extract_socials(fetch_meta(uri))` — fetched from the
  deployer's metadata URI **after** creation. The *content* is a deployer launch-time choice, but
  *observability* is confounded by `meta_fetched`: only ~23% of joined mints fetch successfully, so
  a `None` here conflates "deployer attached no social" with "fetch failed."

A clean test therefore restricts to `meta_fetched=True` (socials genuinely observed) and drops
`anomalous_complete` mints (the F60 filter rule). **Caveat:** that subset is itself selected — it
is markedly less dead than the full cohort (dead 63.6% vs ~77%) — so conclusions apply only to the
observable subset, not to launches as a whole.

## Cohort

- joined mints: 3,328
- `meta_fetched=True`: 784
- clean cohort (meta_fetched & not anomalous_complete): **n = 778**
- baseline: grad 9/778 (1.16%), dead 495/778 (63.6%), strong 78/778 (10.0%).

## Pre-registered cells and decision rule

Cells: website present/absent, twitter present/absent, telegram present/absent (report only — too
rare), any-social vs no-social, and a #socials dose-response (0/1/2/3). FLAG requires n≥30 AND a
>2× or <0.5× lift AND expected_count≥1 (the T36 false-flag guard: a zero/low cell whose expected
count is <1 is UNDERPOWERED and never a flag). Power is on the dead/strong contrasts; graduation
(1.16%, 9 events) is too rare to adjudicate and is reported only.

## Results — no cell clears the rule

| cell | n | dead | dead lift | P | strong | strong lift | verdict |
|---|---|---|---|---|---|---|---|
| website=present | 469 | 59.5% | 0.93× | 0.036 | 10.0% | 1.00× | directional |
| website=absent | 309 | 69.9% | 1.10× | 0.012 | 10.0% | 1.00× | directional |
| twitter=present | 708 | 62.3% | 0.98× | 0.24 | 10.5% | 1.04× | directional |
| twitter=absent | 70 | 77.1% | 1.21× | 0.011 | 5.7% | 0.57× | directional |
| any-social | 719 | 62.3% | 0.98× | 0.24 | 10.4% | 1.04× | directional |
| no-social | 59 | 79.7% | 1.25× | 0.006 | 5.1% | 0.51× | directional |
| telegram=present | 6 | 83.3% | 1.31× | 0.29 | 0.0% | 0.00× | UNDERPOWERED |

#socials dose-response (dead rate): 0 → 79.7%, 1 → 67.4%, 2 → 59.1%, 3 → 83.3% (n=6) — mildly
monotone to 2 socials, then the 3-social cell is tiny and noisy. No dead-contrast lift exceeds 2×
and no strong-contrast lift drops below 0.5× with enough events (the 0.51× no-social strong lift
rests on 3 events; twitter-absent 0.57× on 4).

## The closest cell does not survive scrutiny

The most notable cell is **no-social** (dead 79.7% vs 63.6% baseline, lift 1.25×, P=0.0060):

- **Below the effect-size rule** (1.25× < 2×).
- **Marginally fails multiplicity** (P=0.0060 against a Bonferroni α'≈0.005 over ~10 pre-registered
  cells).
- **Not window-stable**: split at the window midpoint, dead is 86.7% in the early half but 72.4% in
  the late half (n=30/29) — the "avoidance" reading does not hold across the window.
- **Creator concentration is modest** (top creator holds 8/59, 14%; minus-top-creator still 76.5%
  dead), so it is not a single-creator artifact — but it is still only directional.

twitter=absent behaves the same way (dead 81.6% early → 71.9% late; not stable).

## Contrast with red_pump F25–F27 (not a clean refutation)

`redpump_social_presence.md` (historical window, n=860,194) found a STRONG social-presence effect:
telegram a 6.5–8.3× graduation lift, n_social=3 at 13.7× the zero-social graduation rate, and
"no-socials = the most reliable avoidance marker." This live-capture window does **not** replicate
that strength — but it is not a clean refutation either:

- red_pump tested **graduation** on the full population (huge n); this window is **underpowered on
  graduation** (9 events) and restricted to the selected `meta_fetched` subset.
- red_pump's strongest effects were on graduation and the 3-social bundle; the live-capture dead/
  strong contrasts are too weak and too small to test those claims.

So F25–F27 stands as the historical (stronger) finding; the current window neither confirms nor
refutes it. Treat "skip zero-social coins" as a red_pump-based heuristic, not a live-confirmed one.

## Finding F64 — NEGATIVE: no robust live-capture social-presence discriminator

Within the live-capture `meta_fetched=True` cohort (n=778, window 2026-12-06 → 10), no
website/twitter/telegram presence cell exceeds the >2×/<0.5× lift rule on dead or strong outcomes;
the closest (no-social, dead 1.25×) is below the effect-size rule, fails multiplicity, and is not
window-stable. The only coherent signal is a weak directional trend (any/more social → slightly
less dead), far below what would be needed to act on. Graduation is underpowered, so the red_pump
F25 graduation claim is left open rather than refuted.

## Caveats

- **Selection bias:** the `meta_fetched=True` cohort is not representative (dead 63.6% vs ~77% full
  cohort); results apply only to launches whose metadata fetched.
- **Observability confound:** "no social" includes fetch failures, so the no-social cell is a
  mixture of true-no-social and unobservable; the bias direction is unknown.
- **Underpowered on graduation:** 9 graduate events; cannot test F25's graduation claim.
- **Single ~4-day window**; pre-registered but small cell set.
- **Identification-only:** no tradeability claim; profitability already closed (T30/T30b, F51–F52).

## What this changes

- Social presence joins has_uri (F62) and name/symbol text (F63) as a **closed launch-metadata
  family** with no robust ex-ante discriminator in the current window.
- F18 (prior-launch volume) remains the only surviving ex-ante predictor.
- red_pump F25–F27 "avoid zero-social coins" is retained as a historical heuristic, explicitly
  labeled as not live-confirmed and not a clean refutation.