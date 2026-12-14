"""
Video Monitor Daemon Worker
================================
Monitors the Vic Laranja YouTube channel (@VicLaranja, UCPPELbQ_VE1qsouLA8DnR2A)
for new uploads — the channel of the memecoin-playbook video opXqRruYDTw
("How to find Memecoins BEFORE they 100x"). The original playlist
(TLPQMTMxMjIwMjbNMykdwfBOqA) no longer resolves, so the channel feed is
the robust monitoring target.

For each NEW video it:
1. Fetches the transcript (youtube_transcript_api).
2. Saves it to research/video_transcripts/<videoId>.txt.
3. Keyword-scans for trading/strategy relevance.
4. Appends a summary line to data/video_monitor.jsonl.

State: data/video_monitor_state.json (processed video ids).
Free/self-serve only (public RSS + public transcripts). Read-only w.r.t.
market data. One cycle per run; the wrapper script loops it.
"""
import json
import os
import re
import sys
import time
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

BASE = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE, "data")
TRANSCRIPT_DIR = os.path.join(BASE, "research", "video_transcripts")
FEED_URL = ("https://www.youtube.com/feeds/videos.xml"
            "?channel_id=UCPPELbQ_VE1qsouLA8DnR2A")
STATE_PATH = os.path.join(DATA_DIR, "video_monitor_state.json")
LOG_PATH = os.path.join(DATA_DIR, "video_monitor.jsonl")

ATOM = {"a": "http://www.w3.org/2005/Atom",
        "yt": "http://www.youtube.com/xml/schemas/2015",
        "media": "http://search.yahoo.com/mrss/"}

UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")

# Seed: already-analyzed video from this channel (see
# research/video_triple_bounce_test.md). Prevents reprocessing if the
# channel feed ever surfaces it.
SEED_PROCESSED = {"opXqRruYDTw"}

TRADING_TERMS = [
    "memecoin", "meme coin", "triple bounce", "rsi", "ema", "moving average",
    "volume", "market cap", "liquidity", "arbitrage", "funding rate",
    "momentum", "mean reversion", "stop loss", "take profit", "drawdown",
    "backtest", "edge", "alpha", "sniper", "bundler", "insider", "rug",
    "graduation", "pump.fun", "pump", "dexscreener", "photon", "airdrop",
    "staking", "yield", "passive income", "bitcoin", "ethereum", "solana",
    "crypto", "token", "trading", "portfolio", "profit", "loss", "roi",
    "bull", "bear", "market maker", "spread", "slippage", "fees",
]


def log(msg):
    print(f"[{datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S')} UTC] {msg}",
          flush=True)


def load_state():
    if os.path.exists(STATE_PATH):
        try:
            with open(STATE_PATH) as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError):
            pass
    return {"processed": {vid: {"seed": True} for vid in SEED_PROCESSED}}


def save_state(state):
    tmp = STATE_PATH + ".tmp"
    with open(tmp, "w") as f:
        json.dump(state, f, indent=1)
    os.replace(tmp, STATE_PATH)


def fetch_feed():
    req = urllib.request.Request(FEED_URL, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as resp:
        raw = resp.read()
    root = ET.fromstring(raw)
    entries = []
    for e in root.findall("a:entry", ATOM):
        try:
            vid_el = e.find("yt:videoId", ATOM)
            title_el = e.find("a:title", ATOM)
            pub_el = e.find("a:published", ATOM)
            vid = vid_el.text if vid_el is not None else None
            title = (title_el.text or "") if title_el is not None else ""
            published = ((pub_el.text or "")[:10]) if pub_el is not None else ""
        except AttributeError:
            continue
        if vid:
            entries.append({"videoId": vid, "title": title, "published": published})
    return entries


def fetch_transcript(video_id):
    """Return transcript text or None. Uses youtube_transcript_api."""
    from youtube_transcript_api import YouTubeTranscriptApi
    try:
        api = YouTubeTranscriptApi()
        try:
            fetched = api.fetch(video_id, languages=["en", "en-US", "en-GB"])
        except Exception:
            fetched = api.fetch(video_id)
        return " ".join(snippet.text for snippet in fetched)
    except Exception as exc:  # noqa: BLE001 — daemon must not crash
        log(f"  transcript failed for {video_id}: {type(exc).__name__}: {exc}")
        return None


def keyword_scan(text):
    low = text.lower()
    hits = {}
    for term in TRADING_TERMS:
        # word-boundary match to avoid substring false positives (e.g. "ema" in "scheme")
        n = len(re.findall(r"(?<![a-z])" + re.escape(term) + r"(?![a-z])", low))
        if n:
            hits[term] = n
    total = sum(hits.values())
    top = sorted(hits.items(), key=lambda kv: -kv[1])[:8]
    return {
        "term_hits": total,
        "trading_relevant": total >= 3,
        "top_terms": [t for t, _ in top],
    }


def process_video(entry):
    vid = entry["videoId"]
    log(f"NEW VIDEO {vid}: {entry['title']} ({entry['published']})")
    record = {
        "videoId": vid,
        "title": entry["title"],
        "published": entry["published"],
        "processed_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "trading_relevant": False,
        "term_hits": 0,
        "top_terms": [],
        "transcript_path": None,
        "error": None,
    }
    text = fetch_transcript(vid)
    if text:
        os.makedirs(TRANSCRIPT_DIR, exist_ok=True)
        path = os.path.join(TRANSCRIPT_DIR, f"{vid}.txt")
        with open(path, "w") as f:
            f.write(text)
        record["transcript_path"] = path
        scan = keyword_scan(text)
        record.update(scan)
        log(f"  transcript saved ({len(text)} chars), "
            f"term_hits={scan['term_hits']}, relevant={scan['trading_relevant']}, "
            f"top={scan['top_terms']}")
    else:
        record["error"] = "no_transcript"
        log("  no transcript available")
    return record


def main():
    os.makedirs(DATA_DIR, exist_ok=True)
    state = load_state()
    try:
        entries = fetch_feed()
    except Exception as exc:  # noqa: BLE001
        log(f"feed fetch failed: {type(exc).__name__}: {exc}")
        return 0
    log(f"feed ok: {len(entries)} entries, {len(state['processed'])} already processed")
    new = [e for e in entries if e["videoId"] not in state["processed"]]
    if not new:
        log("no new videos")
        return 0
    log(f"{len(new)} new video(s) to process")
    for entry in new:
        record = process_video(entry)
        state["processed"][entry["videoId"]] = record
        with open(LOG_PATH, "a") as f:
            f.write(json.dumps(record) + "\n")
        time.sleep(2)  # be polite to YouTube
    save_state(state)
    log("cycle complete")
    return 0


if __name__ == "__main__":
    sys.exit(main())