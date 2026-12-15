#!/usr/bin/env python3
"""Axiom Callouts scraper — live KOL call feed -> jsonl.

Navigates the logged-in :20 Chromium (CDP 9222) to /trackers, clicks the
Callouts tab, and extracts every callout card:
  token CA + callout id (from the pump.fun link), caller X handle, ticker,
  call text, MC at call, live PnL, age.
Appends deduplicated records to data/axiom_callouts.jsonl (MemecoinsAI repo).

Usage: python3 axiom_callout_scraper.py [samples] [interval_s]
  samples=1 -> single pass (exit). The edge monitor runs it in a loop.
"""
import json
import os
import re
import subprocess
import sys
import time

HERMES = os.path.expanduser("~/.hermes")
REPO = os.path.expanduser("~/Documents/AI WORK/Projects/MemecoinsAI")
OUT = os.path.join(REPO, "data", "axiom_callouts.jsonl")
CDP = "http://localhost:9222"

JS_NAV = "(() => { location.href = '/trackers?chains=sol'; return 'NAV'; })()"
JS_CLICK_CALLOUTS = """
(() => {
  const els = [...document.querySelectorAll('button,a,div,span')]
    .filter(e => e.children.length === 0 && (e.textContent || '').trim() === 'Callouts' && e.offsetParent);
  if (!els.length) return 'NO_TAB';
  els[0].click();
  return 'CLICKED';
})()"""
JS_CARD_COUNT = "(() => document.querySelectorAll('a[href*=\"pump.fun/callouts/\"]').length)()"
JS_EXTRACT = """
(() => {
  const rows = [...document.querySelectorAll('div[role="button"]')]
    .filter(d => /trackerrow/.test(d.className || ''));
  const out = [];
  for (const row of rows) {
    const link = row.querySelector('a[href*="pump.fun/callouts/"], a[href*="fomo.family/tokens/"]');
    if (!link) continue;
    const href = link.getAttribute('href') || '';
    let ca = '', callId = '';
    const m = href.match(/callouts\\/([A-Za-z0-9]{30,50})\\/([0-9a-f-]{20,40})/);
    if (m) { ca = m[1]; callId = m[2]; }
    else {
      const m2 = href.match(/tokens\\/solana\\/([A-Za-z0-9]{30,50})/);
      if (m2) ca = m2[1];
    }
    if (!ca) continue;
    const img = row.querySelector('img[alt]');
    const ticker = img ? img.getAttribute('alt') : '';
    const xl = row.querySelector('a[href*="x.com/"]') || row.closest('div')?.querySelector?.('a[href*="x.com/"]');
    const caller = xl ? (xl.getAttribute('href') || '').replace('https://x.com/', '@') : '';
    const txt = (row.innerText || '').replace(/\\s+/g, ' ').trim();
    const mcM = txt.match(/MC \\$?([\\d.,]+[KMB]?)/);
    const pnlM = txt.match(/PnL ([+\\-][\\d.,]+%)/);
    const ageM = txt.match(/^(\\d+)s/);
    out.push({
      ca, callId, ticker: ticker.slice(0, 20), caller: caller.slice(0, 30),
      mc: mcM ? mcM[1] : null, pnl: pnlM ? pnlM[1] : null,
      ageS: ageM ? parseInt(ageM[1]) : null, text: txt.slice(0, 220),
    });
  }
  return JSON.stringify(out);
})()"""


def cdp_eval(expr, timeout=25):
    r = subprocess.run([sys.executable, os.path.join(HERMES, "cdp_eval.py"), expr],
                       capture_output=True, text=True, timeout=timeout)
    return (r.stdout or "").strip()


def scrape_once():
    cdp_eval(JS_NAV)
    time.sleep(3.0)
    for _ in range(8):
        cdp_eval(JS_CLICK_CALLOUTS)
        time.sleep(1.5)
        n = cdp_eval(JS_CARD_COUNT)
        try:
            if int((n or "0").strip()) > 0:
                break
        except ValueError:
            pass
        time.sleep(1.0)
    raw = cdp_eval(JS_EXTRACT)
    try:
        start = raw.index("[")
        return json.loads(raw[start:raw.rindex("]") + 1])
    except Exception:
        return []


def main():
    samples = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    interval = int(sys.argv[2]) if len(sys.argv) > 2 else 300
    loop = samples <= 0
    if loop:
        samples = 10 ** 9
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    seen = set()
    if os.path.exists(OUT):
        with open(OUT) as f:
            for line in f:
                try:
                    r = json.loads(line)
                    seen.add(r.get("callId") or r.get("ca"))
                except Exception:
                    pass
    for i in range(samples):
        rows = scrape_once()
        new = [r for r in rows if (r.get("callId") or r.get("ca")) not in seen]
        ts = time.strftime("%Y-%m-%dT%H:%M:%S%z")
        with open(OUT, "a") as f:
            for r in new:
                r["seenAt"] = ts
                f.write(json.dumps(r) + "\n")
        print("sample %d: %d cards, %d new (total seen %d)" % (i + 1, len(rows), len(new), len(seen)), flush=True)
        seen.update(r.get("callId") or r.get("ca") for r in rows)
        if i + 1 < samples:
            time.sleep(interval)


if __name__ == "__main__":
    main()