# KOL Reputation Research — memecoin key opinion leaders

Researched 2026-12-05 from public sources (Ethos reviews, ZachXBT/BeInCrypto reporting,
Galaxy Research, CoinGecko/DexScreener on-chain data). This is a monitoring document,
NOT investment advice. Reputation ratings are synthesized from public record.

## The big picture (Galaxy Research, Oct 2025)

KOLs "play an outsize role in amplifying or killing memecoins". The mechanics that
recur across every profile below: shill bags you already hold, followers become exit
liquidity, copycat ("vamping") tokens split attention, and regulatory attention grows
after each collapse ($LIBRA / Milei being the canonical case).

---

## 1. Ansem (@blknoiz06) — "The Memecoin King", ~1.1M followers

- Track record: early SOL call (2020, reportedly $300 -> millions); dogwifhat (WIF)
  promotion at ~$100k market cap before it ran to ~$3B — one of the most celebrated
  memecoin calls in history.
- Reputation: MIXED / CONTROVERSIAL.
  - Late 2024: ZachXBT accused Ansem of pump-and-dump-style promotion (paid shilling).
    Ansem denied it. (CoinDesk/ZachXBT, Nov 2024)
  - June 2026: "The Black Bull" ($ANSEM) launched on pump.fun. Ansem did NOT create it,
    and has disavowed several copycats — but 65% of supply was sent to his confirmed
    wallet and all trading fees redirected to him (codex.io scan). FDV went $200k ->
    $8.7M -> $100M+ on a $7M airdrop; then fell 76.5% (Jul 27 -> Nov 27) while
    BTC/SOL/WIF rose. He is not accused of dumping his own bag, but the fee flow and
    supply concentration make "KOL-adjacent" exposure a real risk factor.
- Their coins (verified):
  - WIF — already in watcher.py allowlist (WIF/USDT, Binance).
  - ANSEM (The Black Bull) — mint 9cRCn9rGT8V2imeM2BaKs13yhMEais3ruM3rPvTGpump,
    CoinGecko-confirmed. Many copycats exist — ONLY this mint is the graduated one.

## 2. Murad (@MustStopMurad) — MetaRef founder, SPX6900 evangelist

- Track record: articulated the "memecoins as culture" thesis well; SPX6900 went from
  nothing to ~$1B FDV in 2025 while he held 30M SPX (~97% of his portfolio).
- Reputation: POOR / UNTRUSTED.
  - Ethos network: 24% positive of 377 reviews; credibility rank 54,978 of 55,403;
    labeled "Untrusted". Top reviewer comments: "pumps his own bags", "followers as
    exit liquidity", "many of his promoted coins down 80%+".
  - ZachXBT (Oct 2024): exposed 11 wallets concealing ~$24M in memecoin holdings he
    promoted to followers; SPX purchases grew 61x during his own bullish coverage.
  - Round-tripped $35M+ (portfolio $67M peak -> $10M, Arkham). Still publicly calls
    SPX to $1,000. Mitigating fact his defenders cite: wallets are doxed and funds
    have not moved; he says he never rugged his own coins.
- Their coins (verified):
  - SPX6900 — mint J3NKxxXZcnNiMjKw9hYb2K4LUxgwB6t1FtPtQVsv3KFr (CoinGecko-confirmed;
    also exists on Ethereum/Base/Avalanche). ~$27M mcap now — down ~97% from peak.
    Treat any "SPX6900"-ticked token that is NOT this mint as a copycat.

## 3. Ben Armstrong ("BitBoy") — retired, cautionary tale

- Reputation: BAD. Caught on record accepting payment to promote tokens without
  disclosure (Yahoo Finance); the channel itself documents his fall. Used here only
  as the reference case for undisclosed paid promotion — do not trade on his old calls.

## 4. Bonkguy — the BONK degen

- Track record: turned ~$16k into ~$20M on BONK (2024); known for high-leverage
  high-risk memecoin trades that followers copy at their own peril.
- Reputation: NEUTRAL — no scandal found, but style is leverage gambling, not advice.
- Their coins:
  - BONK — already in watcher.py allowlist (BONK/USDT, Binance).

## 5. Javier Milei (President of Argentina) — the regulatory cautionary tale

- $LIBRA token he promoted collapsed shortly after launch; insiders including Hayden
  Davis netted millions while traders lost millions (Galaxy Research). Fuelled the
  "KOL exploitation" regulatory narrative. LIBRA is effectively dead — monitor only
  as a historical case, not a trade.

## 6. Others on the influencer lists (less verifiable, monitor with suspicion)

- Threadguy, FaZe Banks, Orangie, Frank — appear on "top memecoin KOL 2026" lists
  (airdropalert); influence-driven promotion, no independent track record found.
- Iggy Azalea — MOTHER token faced scrutiny; rapper-KOL launches are high-risk.
- Pump.fun streamers (Project Ascend era) — streamers tying live streams to token
  launches; early-stream participation is rewarded, but the model's durability is
  unproven (Galaxy Research).

---

## Monitoring plan (implemented in kol_monitor.py)

- DEX mints polled from DexScreener every 60s (watchlist: research/kol_watchlist.json):
  ANSEM, SPX6900, PUMP (pump.fun's own token — Ansem-linked narrative, $749M mcap).
- CEX-listed KOL coins (WIF, BONK, TRUMP) are already covered by watcher.py's
  memecoin allowlist on Binance websocket.
- Alert rule: >= 10% price move within the monitoring window, or >= 10% API-reported
  1h change, per coin. Alerts log to data/kol_monitor.log (+ Telegram if configured).
- Rule of thumb from this research: a KOL's endorsement is a VOLATILITY event, not a
  quality signal. Every "reputable" KOL above has a documented bag-pumping incident or
  accusation. The market study (reports/MEMECOIN_MARKET_STUDY.md) independently shows
  pumps give back -2.6% on average within 24h.

## Sources

- CoinDesk — ZachXBT accuses Ansem of pump-and-dump (Nov 2024)
- FinanceFeeds/TradingView — Ansem ANSEM token coverage; -76.5% drawdown Jul-Nov 2026
- Ethos network — Murad profile, 377 reviews, 24% positive, "Untrusted"
- BeInCrypto — ZachXBT exposes Murad's 11 wallets ($24M); SPX $67M->$42M drawdown
- Galaxy Research — "The State of Memecoins" (Oct 2025): KOL role, vamping, $LIBRA case
- Yahoo Finance — BitBoy paid-promotion scandal
- CoinGecko — SPX6900 / The Black Bull platform addresses (verification)
- DexScreener API — live mints, mcap, liquidity for watchlist coins