"""
Call Analyser capture daemon — polls the public web preview of the
@CallAnalyser Telegram channel (t.me/s/CallAnalyser, plain curl, no login,
free per §8) and logs structured call data.

Each channel post contains: token ticker, chain, composite Score (0-100),
contract address, and a numbered list of KOL callers with the market cap
at call time and their realized ROI. This is the "Call Analyzer" tool from
the Vic Laranja video — the only one with no local equivalent.

Output: data/call_analyser.jsonl (one record per post, deduped by post id).
State: data/call_analyser_state.json. One cycle per run; wrapper loops.
"""
import html as htmllib
import json
import os
import re
import time
import urllib.request

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
STATE_PATH = os.path.join(DATA_DIR, "call_analyser_state.json")
OUT_PATH = os.path.join(DATA_DIR, "call_analyser.jsonl")
URL = "https://t.me/s/CallAnalyser"
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64)"}

RE_MSG_SPLIT = "tgme_widget_message_text js-message_text"
RE_DATETIME = re.compile(r'datetime="([^"]+)"')
RE_POST_ID = re.compile(r'data-post="([^"]+)"')
RE_SCORE_PAT = re.compile(r'Score\s*:\s*(\d+)\s*/\s*100')
# header: $TOKEN on #CHAIN (token = uppercase, not purely digits)
RE_HEADER = re.compile(r"\$([A-Z][A-Z0-9]{1,11})\s+on\s+#([A-Z]{2,8})")
RE_NCALLS = re.compile(r"\+(\d+)\s*calls?")
RE_CONTRACT = re.compile(
    r"(0x[a-fA-F0-9]{32,42}|[1-9A-HJ-NP-Za-km-z]{32,44})")
RE_CALLER = re.compile(
    r"\d+\.\s*(.+?)\s+at\s+\$([\d.,]+)\s*([KMB]?)\s*mc", re.IGNORECASE)
RE_ROI = re.compile(r"ROI:\s*(-?[\d.,]+)\s*%")


def fetch_html():
    req = urllib.request.Request(URL, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read().decode("utf-8", "replace")


def strip_tags(s):
    s = re.sub(r"<br\s*/?>", "\n", s)
    s = re.sub(r"<[^>]+>", " ", s)
    return htmllib.unescape(s)


def parse_page(page_html):
    """Return list of post dicts parsed from the t.me/s/ page."""
    # split messages by the text-container marker; datetimes and post ids
    # appear in the same order as their message blocks
    datetimes = RE_DATETIME.findall(page_html)
    post_ids = RE_POST_ID.findall(page_html)
    chunks = page_html.split(RE_MSG_SPLIT)[1:]
    posts = []
    for i, chunk in enumerate(chunks):
        # cut at the end of this message's text div
        end = chunk.find("</div>")
        seg = chunk[:end] if end > 0 else chunk[:3000]
        text = strip_tags(seg)
        # drop the leading attribute remnant (" dir="auto">")
        gt = text.find(">")
        if 0 <= gt < 40:
            text = text[gt + 1:]
        text = re.sub(r"\s+", " ", text).strip()
        post = {
            "post_id": post_ids[i] if i < len(post_ids) else None,
            "ts": datetimes[i] if i < len(datetimes) else None,
            "raw": text[:1200],
        }
        m = RE_SCORE_PAT.search(text)
        if m:
            post["score"] = int(m.group(1))
        m = RE_HEADER.search(text)
        if m:
            post["token"] = m.group(1)
            post["chain"] = m.group(2)
        m = RE_NCALLS.search(text)
        if m:
            post["n_calls"] = int(m.group(1))
        m = RE_CONTRACT.search(text)
        if m:
            post["contract"] = m.group(1)
        # callers: name / mc-at-call / roi
        callers = []
        caller_matches = list(RE_CALLER.finditer(text))
        roi_matches = list(RE_ROI.finditer(text))
        for j, cm in enumerate(caller_matches):
            entry = {"name": cm.group(1).strip()[:60],
                     "mc_at_call": float(cm.group(2).replace(",", "")) *
                     ({"K": 1e3, "M": 1e6, "B": 1e9}.get(cm.group(3), 1.0))}
            # ROI on the line following the caller line (nearest after)
            tail = text[cm.end():cm.end() + 300]
            rm = RE_ROI.search(tail)
            if rm:
                entry["roi_pct"] = float(rm.group(1).replace(",", ""))
            callers.append(entry)
        if callers:
            post["callers"] = callers
        posts.append(post)
    return posts


def load_state():
    if os.path.exists(STATE_PATH):
        with open(STATE_PATH) as f:
            return json.load(f)
    return {"seen_ids": []}


def main():
    os.makedirs(DATA_DIR, exist_ok=True)
    state = load_state()
    seen = set(state.get("seen_ids", []))
    page = fetch_html()
    posts = parse_page(page)
    new = [p for p in posts if p.get("post_id") and p["post_id"] not in seen]
    if new:
        with open(OUT_PATH, "a") as f:
            for p in new:
                f.write(json.dumps(p) + "\n")
        seen.update(p["post_id"] for p in new)
        state["seen_ids"] = sorted(seen)[-2000:]  # cap state growth
        state["last_run"] = int(time.time())
        tmp = STATE_PATH + ".tmp"
        with open(tmp, "w") as f:
            json.dump(state, f)
        os.replace(tmp, STATE_PATH)
    print(f"cycle complete: {len(posts)} posts on page, {len(new)} new, "
          f"{len(seen)} total seen")


if __name__ == "__main__":
    main()