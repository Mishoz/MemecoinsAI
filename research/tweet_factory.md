# Tweet Factory Pattern & Social-Presence Join (live data, Dec 6–9, 2026)

Data: our own read-only daemons — `data/social_metadata.jsonl` (17,773 launch
records, 4,010 with a twitter link, 2,538 distinct tweet URLs) joined against
`data/launch_outcomes.jsonl` (4,474 unique mints, 2,589 joined) on 2026-12-09.
All numbers measured 2026-12-09 07:2x EET; window 2026-12-06 → 2026-12-09.

## Finding F14 — tweet factories exist and are trivially detectable

457 of 2,538 tweet URLs (18%) are attached to MORE THAN ONE mint. The tail is
extreme:

- `x.com/carrypools/status/2130460099265044708` — 167 mints in a 20-minute
  window (2026-12-09 02:35 → 02:55 UTC+2)
- `x.com/carrypools/status/2130448524626014209` — 121 mints in 8 minutes
- `x.com/InfiniteCallout/status/2130318828358033657` — 58 mints in 32 minutes
- `x.com/Innocent_Mike_` (profile URL, no status) — 27 mints in 9 minutes
- six more URLs at 23–24 mints each within ≤15-minute windows

Mints-per-URL distribution: 2,081 URLs used once (organic), 291 twice, 72
three times, …, max 167. A single tweet sprayed across 100+ launches inside
minutes is a bundler/factory operation, not organic promotion. This yields a
concrete, testable filter: **a tweet URL reused across ≥5 mints within ≤30
minutes marks a factory batch** — and factory batches should be treated as
negative signal (or at minimum excluded from any "socials present" positive
weight). Not yet outcome-tested; n per URL is short-window.

## Finding F15 — twitter presence shifts outcomes from dead toward rug, not toward graduation

Presence-level join (n=2,589):

| cohort | n | dead | rug/dump | graduated |
|---|---|---|---|---|
| twitter link present | 541 | 67.7% | 22.9% | 0.7% |
| no twitter link | 2,048 | 82.7% | 12.2% | 1.1% |

Launches with a twitter link are less likely to be instantly dead (−15 pp) but
nearly twice as likely to rug/dump, and their graduation rate is slightly LOWER
(0.7% vs 1.1%, 4 vs 2 graduates — n far too small for significance). Median
peak mcap is modestly higher with a link (0.023 vs 0.013 SOL). Reading: social
presence adds activity/volatility, not quality — consistent with the fresh-window
negative result (FRESH tweets graduated at 0.08% vs 0.24% for NONE, F11 in
`fresh_window_features.md`).

## Finding F16 — recycled-tweet mints: directionally worse graduation, n too small

Mints carrying a recycled URL (used by ≥2 mints): 205 joined, 4 graduated (2.0%).
Mints carrying a unique URL: 367 joined, 2 graduated (0.5%). The factory signal
would predict the opposite (worse); with 6 total graduates this is noise, not a
result. Recorded for the content-join follow-up: when `tweet_fetch.py` completes
(2,147 tweets), we can test whether factory-batch tweets differ in content
(templated text, same author across mints) from organic single-use tweets.

## Finding F17 — factory batches are 87% dead: a clean NEGATIVE filter (outcome-tested)

Joining the tweet-reuse classes to live outcomes (graduated / dead / rug-dump
labels from `patterns`):

| class | n | graduated | dead | rug/dump |
|---|---|---|---|---|
| organic (1 unique tweet) | 370 | 0.5% | 58.1% | 33.5% |
| recycled (2–4 mints) | 113 | 2.7% | 73.5% | 15.9% |
| **factory (≥5 mints share a tweet)** | **92** | **1.1%** | **87.0%** | **0.0%** |
| no tweet | 3,915 | 0.8% | 81.6% | 12.1% |

A launch whose tweet is sprayed across ≥5 mints is **87% dead** — the worst
outcome of any class, and 0% rug/dump (they are dead on arrival, so they never
trade enough to rug). 65 distinct factory URLs cover 1,023 mints; the largest
are carrypools (167 and 121 mints), InfiniteCallout (58), pumpchydotfun (29).
This is a clean, cheap **negative filter**: tweet-URL reuse ≥5 mints marks a
bundler/factory batch that is almost certainly instantly dead. It is NOT an
offensive edge (factory graduation is 1.1%, n=1).

The sharper reading is the inverse: **organic (unique-tweet) launches are the
LEAST dead (58.1%) but the MOST rug-prone (33.5%)** — consistent with the
postmortem's "followers were the exit." A real social presence means the coin
stays alive long enough to be rugged, while factory/no-social coins die
immediately. So social presence trades instant-death risk for rug risk; it does
not predict graduation (organic grad 0.5% vs no-tweet 0.8%).

## T28b — content join (2026-12-10): the pre-registered follow-up, answered at content level

**Renumbered 2026-12-10 (T24 follow-up):** the T28b findings were first drafted
as F18–F20, colliding with `creator_reputation.md`'s F18–F20 (committed earlier;
cross-referenced from `early_window_microstructure.md`, `ticker_reuse.md`,
`creator_history.py`, and `pump_sniffer.py`, which keep those numbers). They now
carry F46–F48, continuing the repo-wide series after F45. The F14–F17 series
elsewhere in this note predates the repo-wide numbering and is unchanged.

`tweet_fetch.py` completed: 2,164 tweet ids from the metadata URLs — 1,628
fetched, 529 deleted/404, 7 transient errors. Joined against
`launch_outcomes.jsonl` (4,697 mints, launches 2026-12-06 12:07 → 2026-12-09
19:30 UTC): **455 tweet→mint pairs, 455 unique mints**. Probe:
`Datasets/t28b_tweet_content_join.py` (EXIT=0, output `t28b_out.txt`).
Pre-registered flag rule: a cohort counts only if n≥30 AND a >2× or <0.5× lift
on grad/strong/dead vs the joined baseline; everything else is directional.

### Finding F46 — tweet presence: graduation flat, SOL inflow ~11–16× (adequate n, observational)

| cohort | n | graduated | dead | strong_buying | med max_sol_raised |
|---|---|---|---|---|---|
| tweet link present | 455 | 0.9% | 62.2% | 9.5% | 0.159 SOL |
| no tweet link | 4,242 | 0.8% | 81.0% | 6.5% | 0.010 SOL |

Excluding migration+graduated rows the inflow gap survives: 0.0988 vs 0.0089
SOL median (11.1×, n=415/4,132). Median observation age is 0.5 h in both
cohorts — no age confound. The `migration_event` lift (8.4% vs 1.7%, 4.9×) is
NOT a quality signal: migration_event is a raw on-chain label — of 112 such
rows only 4 are migration-only, 50 co-occur with dump patterns and 58 with
dead(no_buying). Reading: tweet links mark launches that attract real SOL
inflow and are less likely to be instantly dead, but graduation does not move.
Consistent with F15/F17 (presence ≠ graduation) and F11 in
`fresh_window_features.md`. Identification/capital-attraction signal, not an
offensive edge; observational — professionalized launches likely attract both
the link and the capital (no causal claim, no tradeability claim).

### Finding F47 — factory/recycled replication at content level; big-account and stale-link markers (all directional)

- Tweet on exactly 3 mints: 90.6% dead, strong 1.9%, medMSR 0.001 SOL (n=53)
  — replicates F17's factory-dead pattern at tweet-id granularity (F17 used
  URL reuse ≥5 mints; same direction, different cut).
- Tweet on 1 mint: medMSR 0.443 SOL (n=319) — the highest-inflow cohort.
- Author followers 1K–10K: grad 2.8% (2/71), strong 21.1%, medMSR 1.086 —
  best cell, directional (grad_n=2).
- Authors 100K+ followers: 38 pairs, grad 0, dead 70–94%, strong ≤10% —
  big-account links (incl. elonmusk ×24, viral unrelated tweets) mark dead
  mints; consistent with a fake-association reading.
- Tweet age: 270/455 fetched tweets were posted 0–1 h before launch (true
  launch tweets); links >6 h old: 33 pairs, dead 78.8%, strong 0% — stale or
  recycled links mark dead mints (directional; consistent with F16/F17).

### Finding F48 — deletion is not a marker; engagement bimodal; text features directional only

- Deleted/404 tweets (145 pairs) vs fetched (310): grad 0.7% vs 1.0%, dead
  62.8% vs 61.9%, medMSR 0.115 vs 0.230 — no discrimination; the "rug-deletion"
  hypothesis is NOT supported in this window.
- Engagement rate: ER<1% (n=91) strong 2.2% vs ER>5% (n=219) strong 13.2%; no
  1–5% cell exists (bimodal) — ignored tweets mark low-activity launches.
- Text length 50–150 chars: worst cell (dead 80.8%, strong 2.7%, medMSR 0.002,
  n=73); <50 chars: grad 2.8%, medMSR 0.667 (n=36); $cashtag present: strong
  17.6% (n=51) — directional only.

### T28b verdict

**No content cohort passes the pre-registered flag rule.** The content-join
follow-up closes NEGATIVE at the content level: within tweet-attached launches,
no fetched content feature (author size, engagement, text, deletion, age)
separates winners from losers at n=455 / 4 graduates. The only adequate-n
observation is F46 (capital inflow, not graduation). F17's factory URL-reuse
filter remains the only outcome-tested social artifact, and it is a negative
filter. Offensive candidate #2 in `fresh_window_features.md` is answered:
negative.

### Caveats (T28b)

- 4 graduates in the joined subset: every cell except the F46 presence
  comparison (n=455 vs 4,242) is directional.
- F46 is observational; no causal or tradeability claim (T26/T27 discipline:
  identification ≠ profit).
- Follower counts and engagement are as of fetch (2026-12-09), not launch time;
  "deleted" = fxtwitter 404 and may include platform-side takedowns of
  legitimate tweets.
- Join coverage: 455 of 19,728 captures carry outcome labels; the tracker
  catches ≈0.4% of the launch universe (F14 caveat applies).

## Caveats

- Graduation counts are tiny (4 vs 22); presence differences are directional.
- The join covers only mints our scanner caught post-launch (≈0.4% capture of
  the ~43k/day launch universe per pumpdata.fun); factory batches may be
  undercounted.
- 27 of the top recycled "URLs" are bare profile links (no status id) — those
  carry no tweet and will not resolve via fxtwitter; the fetcher extracts only
  status ids (2,147 of 2,538 URLs).

## What this changes

Social presence is not a buy trigger and probably a mild negative. The actionable
new artifact is the factory filter: tweet-URL reuse ≥5 mints/≤30 min. The
content join that F16 pre-registered is now DONE (T28b section above): factory
tweets are NOT distinguishable by fetched content beyond URL reuse — templated
text, author size, engagement, and deletion status all fail the flag rule — so
the metadata-only URL-reuse detector remains the actionable artifact, and the
content-level offensive candidate is closed negative. One adequate-n observation
survives (F46): tweet-attached launches draw ~11× median SOL inflow without a
graduation lift — an attention/capital marker, not a trade signal.
