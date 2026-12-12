# Multi-source trend evaluation — feasibility note (2026-12-11)

Idea (operator): when a coin trends, search news sites + X + "everywhere" for a better
trend evaluation. Tested feasibility under the program constraint (free/self-serve
sources only; read-only; no credential-gated sources).

## What was built
`trend_scan.py` — probes free sources by token: DEXScreener (on-chain pairs),
CoinGecko search, Google News RSS. Read-only, no credentials.

## Findings
1. **Symbol search is misleading.** A generic symbol ("MONKE") matches dozens of
   unrelated pairs + ~100 generic news items. Only the exact **mint** is a reliable key.
2. **Free news/CoinGecko coverage of pump.fun micro-caps is ~zero.** Scanned 4 graduates
   + 3 dead tokens by mint: graduates scored 0–1/3 sources, dead tokens 0/3. No separation
   — trend breadth from free sources does NOT discriminate graduates from duds. These tokens
   live on DEXScreener (on-chain) and X (social), not on news sites or CoinGecko.
3. **CoinGecko free tier rate-limits** heavily (None responses mid-batch).
4. **X/Twitter is the only real social-trend venue but is NOT free:** xurl requires a
   one-time user-run OAuth setup (credentials I must not handle) and the X API is
   pay-per-use (min ~$5 credits). Credential-gated → excluded by the standing constraint.

## Verdict
Free-source multi-news/CoinGecko trend scanning adds no signal for pump.fun tokens.
The on-chain trend data that does exist is already captured by the tracker; the social
trend signal lives on X, which requires operator-authorized setup + payment. Not pursued
further without operator decision.

## ADDENDUM (operator pushback — news-driven launches are real, wrong direction tested)
Operator noted a real case: a killed-donkey news article ("Justice for ...") drove a token
crazy. Confirmed this is a documented pattern — "Justice for Poppy" (tragic animal story,
millions in volume, days ago), "Justice for Iryna" (viral video), Charlie Kirk token
(+85,000% then rapid collapse). The mechanism is REVERSED from what I tested:
  - I tested: do EXISTING pump.fun tokens get news coverage? -> ~no (correct, 0/3).
  - Reality: NEWS EVENTS SPAWN new themed tokens that pump on the attention.
Crucial caveats that keep this from being a simple buy edge:
  1. TIMING: the pump happens in the first seconds-to-minutes, generally BEFORE or as the
     news article publishes. The article is a LAGGING signal — buying after you read it is
     usually buying the top.
  2. These are typically coordinated pump-and-dumps (see "hall of shame" write-ups): early
     snipers/insiders profit; late readers of the news lose. "Went crazy" != "buying on the
     news was +EV."
  3. Catching them = a speed race (match a breaking-news keyword to a brand-new pump.fun
     launch in real time), not a news-reading exercise. +EV unproven and likely negative for
     anything but the earliest snipers.
Net: the phenomenon is real and worth naming, but it does not overturn the -EV verdict for
the late/average buyer; it reinforces it (the news is the last to know).