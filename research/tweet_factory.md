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
new artifact is the factory filter: tweet-URL reuse ≥5 mints/≤30 min. Next step
(content join) will test whether factory tweets are templated — if yes, a
real-time "factory batch" detector becomes possible from metadata alone, before
any price action.
