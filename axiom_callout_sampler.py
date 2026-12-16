#!/usr/bin/env python3
"""Axiom callouts feed sampler -> data/axiom_callouts.jsonl.

Samples the public KOL callout feed on /trackers (Callouts tab) every
CALLOUT_CYCLE seconds (default 180). Each card carries:
  ticker, age, caller, comment, MC at call time, position size, PnL,
  and a pump.fun/callouts/<TOKEN_MINT>/<callout_id> link -> the mint.
Dedupes on (mint, callout_id) and appends new calls with a timestamp.

Browser arbiter: ~/.hermes/axiom_browser.lock (mtime TTL 120s) so the
callout sampler and the KOL edge monitor never navigate :20 at once.
"""
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timezone

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
OUT = os.path.join(DATA_DIR, "axiom_callouts.jsonl")
LOCK = os.path.expanduser("~/.hermes/axiom_browser.lock")
CDP = os.path.expanduser("~/.hermes/cdp_eval.py")
CYCLE = int(os.environ.get("CALLOUT_CYCLE", "180"))


def log(msg):
    print("[%s] %s" % (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), msg), flush=True)


def cdp(js, timeout=40):
    try:
        p = subprocess.run([sys.executable, CDP, js], capture_output=True, text=True, timeout=timeout)
        return p.stdout.strip()
    except subprocess.TimeoutExpired:
        return ""


def acquire_lock():
    now = time.time()
    try:
        age = now - os.path.getmtime(LOCK)
        if age < 600:
            with open(LOCK) as fh:
                pid = fh.read().strip()
            # A live holder always wins (the edge monitor releases in finally;
            # a dead pid means it crashed -> safe to steal).
            if pid and os.path.exists("/proc/" + pid):
                return False
    except FileNotFoundError:
        pass
    with open(LOCK, "w") as fh:
        fh.write(str(os.getpid()))
    return True


def release_lock():
    try:
        with open(LOCK) as fh:
            if fh.read().strip() == str(os.getpid()):
                os.unlink(LOCK)
    except OSError:
        pass


JS_EXTRACT = r"""
(() => {
  const anchors = [...document.querySelectorAll('a[href*="pump.fun/callouts/"]')];
  const out = [];
  for (const a of anchors) {
    let card = a;
    for (let i = 0; i < 6 && card; i++) {
      if ((card.textContent || "").includes("MC")) break;
      card = card.parentElement;
    }
    if (!card) continue;
    const t = (card.innerText || "").replace(/[ \t]+/g, " ").replace(/\n+/g, " | ");
    const href = a.getAttribute("href") || "";
    const m = href.match(/pump\.fun\/callouts\/([1-9A-HJ-NP-Za-km-z]{32,44})\/([0-9a-f-]{36})/);
    out.push({
      mint: m ? m[1] : null,
      call_id: m ? m[2] : null,
      href,
      text: t.slice(0, 320),
    });
  }
  return JSON.stringify(out);
})()
"""


def parse_card(rec):
    """Pull structured fields from the card's text line."""
    t = rec["text"]
    parts = [p.strip() for p in t.split("|") if p.strip()]
    if not parts:
        return None
    ticker = parts[0]
    age_s = None
    for p in parts[:3]:
        m = re.match(r"^(\d+)s$", p)
        if m:
            age_s = int(m.group(1))
            break
    mc = pos = pnl = None
    m = re.search(r"MC \| \$([\d.,]+)\s*([KMB]?)", t)
    if m:
        val = float(m.group(1).replace(",", ""))
        mult = {"": 1, "K": 1e3, "M": 1e6, "B": 1e9}[m.group(2)]
        mc = val * mult
        # Sanity: a pump.fun callout MC below ~$500 almost certainly means the
        # suffix was dropped or the field is not a token MC at all.
        if mc < 500:
            mc = None
    m = re.search(r"Position \| \$([\d.,]+)", t)
    if m:
        pos = float(m.group(1).replace(",", ""))
    m = re.search(r"PnL \| ([+\-]?\$?[\d.,]+%?)", t)
    if m:
        pnl = m.group(1)
    caller = None
    if age_s is not None:
        idx = parts.index(str(age_s) + "s") if str(age_s) + "s" in parts else None
        if idx is not None and idx + 1 < len(parts):
            caller = parts[idx + 1].split(" ")[0]
    comment = None
    if "MC |" in t:
        comment = t.split("MC |")[0]
        comment = re.sub(r"^.*?\|\s*", "", comment)
        comment = comment.strip(" |")[:140]
    return {
        "ticker": ticker[:24],
        "caller": caller,
        "age_s": age_s,
        "mc_usd": mc,
        "pos_usd": pos,
        "pnl": pnl,
        "comment": comment,
    }


def main():
    os.makedirs(DATA_DIR, exist_ok=True)
    seen = set()
    if os.path.exists(OUT):
        with open(OUT) as fh:
            for line in fh:
                try:
                    r = json.loads(line)
                    seen.add((r.get("mint"), r.get("call_id")))
                except Exception:
                    pass
    log("sampler up; %d calls already seen; cycle=%ds" % (len(seen), CYCLE))
    while True:
        if not acquire_lock():
            time.sleep(15)
            continue
        try:
            # navigate + open Callouts tab
            cdp("(()=>{location.href='/trackers?chains=sol';return 'nav'})()")
            time.sleep(5)
            cdp("""(()=>{const b=[...document.querySelectorAll('button,a,[role=tab]')].find(e=>/^callouts$/i.test((e.textContent||'').trim())&&e.offsetParent!==null);if(b){b.click();return 'clicked'}return 'notfound'})()""")
            time.sleep(4)
            raw = cdp(JS_EXTRACT)
            try:
                cards = json.loads(raw)
            except Exception:
                cards = []
            new = 0
            ts = datetime.now(timezone.utc).isoformat(timespec="seconds")
            with open(OUT, "a") as fh:
                for c in cards:
                    key = (c.get("mint"), c.get("call_id"))
                    if not c.get("mint") or key in seen:
                        continue
                    seen.add(key)
                    row = dict(parse_card(c) or {})
                    row["ts"] = ts
                    row["mint"] = c["mint"]
                    row["call_id"] = c["call_id"]
                    fh.write(json.dumps(row) + "\n")
                    new += 1
            log("sampled %d cards; %d new; total seen %d" % (len(cards), new, len(seen)))
        finally:
            release_lock()
        time.sleep(CYCLE)


if __name__ == "__main__":
    main()