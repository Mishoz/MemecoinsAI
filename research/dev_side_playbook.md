# Dev-side launch playbook & fee economics (content analysis)

**Source:** [55] https://www.youtube.com/watch?v=BrUcHYAXo3U — @climber.Crypto,
"how us teenagers make $50k/month by creating crypto memecoins" (99K views, 25min).
Transcript: `data/orangie/transcripts_browser/BrUcHYAXo3U.txt` (196 segments, 22.9K chars,
fetched 2026-12-12 via the hidden-button browser route; NOT an Orangie channel video, so
not in CORPUS_INDEX.tsv). Analysis date 2026-12-12. All P&L figures below are the
speaker's unaudited claims; the mechanics are consistent with the program's own data.

This is the supply-side mirror of the program's core verdict: the video is a public
manual for the side of the market that earns FROM buyer losses. Useful content below;
hype explicitly quarantined in "What to discard".

## 1. Dev-side revenue model (the useful core)

- **Creator fees are the product, not appreciation.** On pawns (Robin Hood chain) the
  dev sets a creator fee "around 1 to 2%, we normally do 1.5%" — 1.5% of EVERY buy and
  sell routes to the dev wallet. Claimed example: "text me" made $8.2K purely from fees
  ("easiest AK ever made... 1.5% of every single buy went to my dev wallet").
- **Chinapad example:** friend (age 15) made $93K "in under 24 hours"; coin reached
  ~$1.5M mcap; "1% goes to pawns, the launchpad" and the dev fee stream went to his
  wallet. Stockcraft ~$490K mcap, $31K made. All unaudited.
- **pump.fun is worse for devs:** 1.25% tax, of which devs receive ~50% (speaker's
  claim) — "definitely not ideal... suboptimal if you want to make money off of fees."
- **Fee revenue scales with volume, not graduation.** A coin can be a flop for buyers
  and still pay the dev. This is exactly the asymmetry the program measured from the
  buy side: launches are −EV (7+ confirmations, forward validation still running);
  the dev fee stream is the collection layer on top of that −EV.

## 2. Launch cost structure (why mass production works)

Marginal cost per launch is near zero, which is the factory-wallet economics the
program already measured (F50: 7 wallets with 100+ mints = 13% of window mints,
0/1,120 graduates; F58/F59 creator-reputation signals):

- Site: vibe-coded with ROR/Quad/Claude/Cursor — "literally like less than 10 prompts."
  Prompt trick he shares: include "glass morphism" for a clean-looking UI.
- Socials: AI banner/PFP (ChatGPT/Gemini/Grok), X Premium at ~$4/month for the blue
  check, one warm-up post (thread/article/AI video). No Telegram needed at launch —
  "you can do like a Telegram group later... if the coin actually gets emotion."
- Listing: deck screener marketplace entry, $2.99, for credibility ("people really
  like it when dev screener is paid").
- Capital: dev buy 0.01–0.3 SOL; optional bundler fees. He claims "no downside at all
  except... your Claude subscription and your ChatGPT Plus subscription" — false as
  stated (launches can and do cost the dev buy + fees), but directionally the cost
  floor is ~tens of dollars.

## 3. Distribution / anti-detection playbook

- Split buys across wallets, each holding <3%, avoid "exact wallet" bundles, keep
  top-10 holder optics clean (bundler-assisted).
- But: "bundling isn't even that big of a thing, cuz we make most of our bread with
  just like fees" — his Chinapad/Stockcraft friend "didn't even bundle" and still hit
  $1.5M / $490K. Consistent with the program's bundle-detection findings: bundle
  structure is not what determines launch outcomes.

## 4. Demand-side mechanics (who actually buys)

- "You don't even need Kols or influencers" — the buyer base is trenchers live on
  GMGN/Axiom terminals ("literally hundreds of thousands of people 24/7 on terminals").
- Names two infamous buyers who "will get a lot of buyers in pretty much every single
  one of these trades" and create the "weirdass candles": **Frank the Gods** and
  **Cupsy**. Both also appear in the Orangie corpus (e.g. the Cupsey debate video) —
  the ecosystem maps are consistent.
- Timing pattern: at ~20–30K mcap the dev has typically made ~$2K in fees, then buys
  the deck-screener listing. Works only "on a day where volume is high" with a
  "killer narrative"; low-volume days produce flops ("you'll probably get some flops
  at the start").

## 5. Meta-timing claims (his own "patched" admission)

- pawns/Robin Hood ecosystem "kind of just died": he claims pawns down ~72%
  (~$1B → $250M daily volume), few runners on the chain.
- The current wave he's selling: **agentic trading / agentic launch automation** —
  candle.tv "agent terminal + launchpad", Grockbot/Claude/Cursor agents that launch
  coins from plain-text prompts ("launch sticker gold launcher, no socials, no banner,
  dev buy 0.1 SOL"), with a live buy+sell demo on stream. He claims upcoming
  "mass launch, mass distribute" from group-chat bots and configurable ~2% dev tax.
- Treat the candle.tv segment as promotion (he names it, demos it, tells viewers to
  "get some rolls in the discord"), but the direction is a real supply-side signal:
  if launch creation becomes prompt-driven and multi-agent, launch SUPPLY grows while
  the buy side stays −EV. That strengthens the case for the program's identification
  signals (F58/F59/F50/F21/F70) as scanner AVOIDANCE inputs (R1+R2), which is exactly
  how they are deployed.

## 6. What to discard (hype, not signal)

- Income claims: $93K/24h (Chinapad), $40K/month at 16, $50K at 15 (Hood IRL dev),
  $200K/month at 15 (Chinapad/Stockcraft dev), "up 60k on the random thing" — all
  unaudited, no wallet evidence shown beyond one fee-claim screenshot mention.
- Framing: "infinite money glitch", "best way in all of human history to get rich"
  (with a caveman→Jesus→Genghis Khan→Columbus→Hitler comparison), "money flying from
  the sky." Survivorship packaging; the flops are mentioned once and moved past.
- "Nobody can say nothing" style uncopyable-win claims (cf. the V2rjTf5LBnY challenge
  video analysis — same genre move).

## 7. Mapping to program findings

| Video claim | Program evidence | Status |
|---|---|---|
| Devs earn from 1.5% fee stream on every tx | Buy side −EV, 7+ confirmations; fee layer unmeasured (no dev-wallet revenue data) | Consistent, supply side |
| Mass production via cheap AI tooling | F50 factory wallets: 100+ mints → 0/1,120 grads; dose-response 2.45%→0% | Directly corroborated |
| Bundles don't matter, fees do | Bundle-detection family: bundle structure not outcome-determining | Consistent |
| Frank/Cupsy bring buyer flow to every trade | Orangie corpus: same names, "infamous", hedge-fund-style buyers | Consistent ecosystem map |
| pawns/Robin Hood volume collapsed ~72% | Not independently checked (no Robin Hood chain data in program) | UNVERIFIED claim |
| Agentic mass-launching is the next wave | candle.tv promo; direction plausible, monetization of buying remains closed | Watch item, no action |

## Bottom line

The video's value is confirmatory, not generative: it is field evidence that the
profitable side of the memecoin launch market is the dev/fee side, that launch
supply is being industrialized with AI tooling, and that the buy side keeps losing —
the exact structure the program converged on. One genuinely new watch item: prompt-
driven multi-agent mass launching (candle.tv/Grockbot class tooling). No new
executable signal; the scanner's R1+R2 avoidance/ranking inputs remain the correct
terminal form.

## UPDATE (2026-12-12): second agentic-tooling data point — the watch item becomes a product category

uyer_2gFYzo — "How I Use Grok ai to Trade Memecoins in 2026 (GrokBot Setup)"
(Tyrelle Anderson-Brown, 2026-10-15, 8:23, [56]) is an independent retail setup
tutorial for Grokbot-class multi-agent tooling. It corroborates the candle.tv
watch item above from the demand side:

- **Off-the-shelf agent stacks for trenchers**: a "chief of staff" coordinator
  agent relaying to specialists; agents connected to Phantom wallets, Railway,
  Supabase, and a GMGN backend ("my bots also can trade on the open market").
- **Smart-money automation**: daily agent reports on tokens smart money is
  accumulating; the agent logs into Nansen to verify accumulation/distribution
  tracking across smart-money Discords. (Nansen is credential-gated → outside
  the program's data constraints, but the retail demand for it is real.)
- **Rug-due-diligence agents**: anecdote — the agent audits a "hooked
  launchpad" coin mid-trade, flags wrong hooks and a fragile key ("this might
  be a rug"); speaker sells and claims it "rugged 2 seconds later." One
  unverifiable anecdote; directionally consistent with our rug/avoidance findings.
- **Shill automation**: agents "log into its own account, own complete separate
  account, and get it to shill coins for you" — on a $200/mo max plan.
- His earlier OpenClaw setup (two Mac Minis, a Discord full of agents bridged
  via Tailscale) was "complicated, but it wasn't productive" — and he claims the
  YouTube OpenClaw crowd were "just shilling affiliate links" without building.

**Assessment**: no new executable signal. What changed is the watch item's
status: prompt-driven agentic tooling is no longer a single promo but a
recurring retail product category (two independent videos; uyer_2gFYzo dated
2026-10-15, climber's publish date not extracted), spanning launch automation
(candle.tv), trading/smart-money agents, and shill agents. Program implications,
all confirmatory: (1) shill/KOL-family signals stay dead — shill supply is
being industrialized (F46–F49 already closed); (2) the supply-industrialization
watch item upgrades from "promo observed" to "paid product category"; (3) retail
agents doing rug DD confirm rug-avoidance tooling is itself a selling point —
consistent with the R1+R2 avoidance inputs being the right terminal form.
Hype quarantined ("blew my mind", "cracked" ×4, no verifiable tickers or P&L).