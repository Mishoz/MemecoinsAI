# Axiom Callouts — live KOL call feed (new edge surface)

Date: 2026-12-15 ~23:55 EET

## What was found

`axiom.trade/trackers` → **Callouts** tab is a LIVE stream of KOL token calls.
Cards churn fast (ages of 2–12 s observed); there is no history/pagination in
the UI — the feed only shows current calls. Each card exposes:

- **token CA** — via the card link `https://pump.fun/callouts/<CA>/<callout-uuid>`
  (or a fomo.family token link for some callers)
- **caller** — X handle (`https://x.com/<handle>` link on the card)
- ticker (img alt), call text, **MC at call time**, **live PnL** since the call
- "Added ↓ / Caller / Source / Last Active" follow list (0 followed at capture)

## Why it matters

The CA is joinable with our existing pump.fun outcome corpus
(`data/launch_outcomes.jsonl`, 35,928 mints). **Join verified on first sample:
2 of the first 8 called CAs were already in the corpus.**

Hypothesis to test once enough history accumulates: **"KOL-called + low MC"
as an entry filter for the pump.fun launch lottery** — i.e. does a card at
MC < $50K from a high-edge caller (surveillor-class PF) raise the hit rate vs
the unfiltered baseline (12.9% win / 20-SOL tier)?

Because the feed is live-only, the dataset must be accumulated by sampling:
`hermes-axiom-callouts.service` scrapes every 300 s and appends dedup'd
records (key: callout uuid) to `data/axiom_callouts.jsonl`:

```json
{"ca": "...", "callId": "...", "ticker": "...", "caller": "@...",
 "mc": "23.3K", "pnl": "+4.0%", "ageS": null, "text": "...", "seenAt": "..."}
```

Known gaps: `ageS` parses null on "Update to an earlier callout" cards (the
age token isn't at text position 0); caller handle empty when the card's X
link is outside the row container (fallback: parse from card text).

## Scraper

`~/.hermes/axiom_callout_scraper.py` (repo copy: `axiom_callout_scraper.py`)
— CDP-driven: navigate `/trackers?chains=sol` → click "Callouts" → extract
`div[role=button].group/trackerrow` rows. Loop mode: `samples<=0` runs
forever with `interval` between passes. Unit:
`~/.config/systemd/user/hermes-axiom-callouts.service` (300 s, Restart=always).
First daemon cycle hit 3 transient cdp_eval exceptions while the browser was
mid-navigation; self-heals next cycle (idempotent dedup).

## Same-session dashboard work

Hermes webui **v13.6**: `/screen` endpoint (background capture thread:
`import -window root` on :20 every 2.5 s → ImageMagick JPEG q72 →
`.screencap/screen.jpg`, served `image/jpeg`, no-store) + a "screen" page
(scrBtn in #dfoot → full-screen live view polling every 2.5 s). Verified:
112 KB frames, live-refreshing, 200 OK. NOTE: ImageMagick keys format off the
FILE EXTENSION — temp captures must end in `.png`, not `.png.tmp`.