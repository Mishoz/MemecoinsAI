#!/usr/bin/env python3
"""Pulse firehose tracker: live forward-test of the traction-confirmation edge.

Backtest result (2026-12-16, launch corpus n=27k): tokens whose MC reaches
>=2x their first-observed MC within ~2 minutes peak at +24% median (entry at
the confirmation point), 51% win >20%, 8% graduate. This daemon samples the
Axiom /pulse?chains=sol firehose (new pump.fun pairs at 5-150s age), records
each token's MC over time, and when a token CONFIRMS (MC >= CONFIRM_T x first
MC within CONFIRM_MAX_AGE) it starts DexScreener outcome tracking at
+30m / +2h / +24h.

Outputs:
  data/pulse_confirmed.jsonl  one row per confirmed token
  data/pulse_outcomes.jsonl   outcome rows as they mature
State:  data/pulse_tracker_state.json

Shares the :20 browser lock with the other Axiom daemons (live-holder-wins).
"""
import json
import os
import re
import time
import urllib.request
from datetime import datetime, timezone

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
CONFIRMED = os.path.join(DATA_DIR, "pulse_confirmed.jsonl")
OUTCOMES = os.path.join(DATA_DIR, "pulse_outcomes.jsonl")
STATE = os.path.join(DATA_DIR, "pulse_tracker_state.json")
LOCK = os.path.expanduser("~/.hermes/axiom_browser.lock")

PULSE_CYCLE = int(os.environ.get("PULSE_CYCLE", "60"))
CONFIRM_T = float(os.environ.get("PULSE_CONFIRM_T", "2.0"))
CONFIRM_MAX_AGE = float(os.environ.get("PULSE_CONFIRM_MAX_AGE", "180"))
FIRST_OBS_MAX_AGE = float(os.environ.get("PULSE_FIRST_OBS_MAX_AGE", "150"))
OUTCOME_AT_H = [0.5, 2.0, 24.0]
MAX_OPEN = 600


def log(msg):
    print("[%s] %s" % (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), msg), flush=True)


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def lock_acquire():
    try:
        age = time.time() - os.path.getmtime(LOCK)
        if age < 600:
            with open(LOCK) as fh:
                pid = fh.read().strip()
            if pid and os.path.exists("/proc/" + pid):
                return False
    except FileNotFoundError:
        pass
    with open(LOCK, "w") as fh:
        fh.write(str(os.getpid()))
    return True


def lock_release():
    try:
        with open(LOCK) as fh:
            if fh.read().strip() == str(os.getpid()):
                os.remove(LOCK)
    except OSError:
        pass


def cdp_eval(expr, timeout=25):
    """Evaluate JS in the first CDP page target; returns string result."""
    import asyncio
    import websockets

    async def run():
        # find a page target
        req = urllib.request.Request("http://127.0.0.1:9222/json")
        with urllib.request.urlopen(req, timeout=5) as r:
            targets = json.loads(r.read().decode())
        page = next((t for t in targets if t.get("type") == "page"), None)
        if not page:
            return None
        ws_url = page["webSocketDebuggerUrl"]
        async with websockets.connect(ws_url, max_size=20 * 1024 * 1024) as ws:
            await ws.send(json.dumps({"id": 1, "method": "Runtime.evaluate",
                                      "params": {"expression": expr, "returnByValue": True,
                                                 "timeout": timeout * 1000}}))
            while True:
                msg = json.loads(await asyncio.wait_for(ws.recv(), timeout=timeout + 5))
                if msg.get("id") == 1:
                    res = msg.get("result", {}).get("result", {})
                    return res.get("value")
    try:
        return asyncio.run(asyncio.wait_for(run(), timeout=timeout + 8))
    except Exception as e:
        log("cdp error: %r" % (e,))
        return None


def extract_pulse():
    """Return list of {mint, symbol, mc, tx, age_s} from the Pulse page."""
    js = r"""
(() => {
  const out = [];
  const links = [...document.querySelectorAll('a[href*="pump.fun/coin/"]')];
  const seen = new Set();
  for (const a of links) {
    const m = (a.getAttribute('href') || '').match(/pump\.fun\/coin\/([1-9A-HJ-NP-Za-km-z]{30,50})/);
    if (!m || seen.has(m[1])) continue;
    seen.add(m[1]);
    // walk up to the card container, then read its text
    let card = a;
    for (let i = 0; i < 6 && card.parentElement; i++) card = card.parentElement;
    const t = (card.innerText || '').replace(/[ \t]+/g, ' ').replace(/\n+/g, ' | ');
    out.push({ mint: m[1], text: t.slice(0, 400) });
  }
  return JSON.stringify(out);
})()
"""
    raw = cdp_eval(js)
    if not raw:
        return []
    try:
        cards = json.loads(raw)
    except Exception:
        return []
    rows = []
    for c in cards:
        t = c.get("text", "")
        mc = None
        m = re.search(r"MC \| \$([\d.,]+)\s*([KMB]?)", t)
        if m:
            val = float(m.group(1).replace(",", ""))
            mc = val * {"": 1, "K": 1e3, "M": 1e6, "B": 1e9}[m.group(2)]
        tx = None
        m = re.search(r"TX \| (\d+)", t)
        if m:
            tx = int(m.group(1))
        age = None
        m = re.search(r"\| (\d+)s \|", t)
        if m:
            age = int(m.group(1))
        sym = c.get("mint", "")[:6]
        m = re.search(r"\| ([A-Za-z0-9$._-]{2,20}) \| [\d.]+% \|", t)
        if m:
            sym = m.group(1)
        rows.append({"mint": c["mint"], "symbol": sym, "mc": mc, "tx": tx, "age_s": age})
    return rows


def fetch_fdv(mint):
    url = "https://api.dexscreener.com/tokens/v1/solana/" + mint
    req = urllib.request.Request(url, headers={"User-Agent": "MemecoinsAI/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            data = json.loads(r.read().decode())
        if isinstance(data, list) and data:
            return data[0].get("fdv") or data[0].get("marketCap")
    except Exception:
        pass
    return None


def load_state():
    if os.path.exists(STATE):
        try:
            with open(STATE) as fh:
                return json.load(fh)
        except Exception:
            pass
    return {"open": {}, "confirmed": [], "outcome_pending": {}}


def save_state(s):
    tmp = STATE + ".tmp"
    with open(tmp, "w") as fh:
        json.dump(s, fh)
    os.replace(tmp, STATE)


def main():
    os.makedirs(DATA_DIR, exist_ok=True)
    state = load_state()
    # prune confirmed list memory (keep last 5000 ids)
    state["confirmed"] = state.get("confirmed", [])[-5000:]
    conf_set = set(state["confirmed"])
    log("pulse tracker up: confirm>=%.1fx within %.0fs, first-obs<=%.0fs, cycle=%ds"
        % (CONFIRM_T, CONFIRM_MAX_AGE, FIRST_OBS_MAX_AGE, PULSE_CYCLE))
    while True:
        try:
            if lock_acquire():
                try:
                    cdp_eval("(()=>{location.href='/pulse?chains=sol';return 1})()")
                    time.sleep(6)
                    rows = extract_pulse()
                finally:
                    lock_release()
            else:
                rows = []
                log("lock busy; skip cycle")
            now = time.time()
            new = 0
            for r in rows:
                mint = r["mint"]
                if not r.get("mc") or r["mc"] < 200:
                    continue
                if mint in conf_set:
                    continue
                o = state["open"].get(mint)
                if o is None:
                    age = r.get("age_s")
                    if age is not None and age > FIRST_OBS_MAX_AGE:
                        continue  # too old to be a first observation
                    state["open"][mint] = {"symbol": r.get("symbol"), "first_mc": r["mc"],
                                           "first_ts": now_iso(), "first_seen": now,
                                           "last_mc": r["mc"], "sightings": 1,
                                           "conf_mc": None, "conf_ts": None}
                    new += 1
                else:
                    o["last_mc"] = r["mc"]
                    o["sightings"] += 1
                    if o["conf_mc"] is None and now - o["first_seen"] <= CONFIRM_MAX_AGE:
                        if r["mc"] >= CONFIRM_T * o["first_mc"]:
                            o["conf_mc"] = r["mc"]
                            o["conf_ts"] = now_iso()
                            conf_set.add(mint)
                            state["confirmed"].append(mint)
                            with open(CONFIRMED, "a") as fh:
                                fh.write(json.dumps({
                                    "ts": now_iso(), "mint": mint, "symbol": o["symbol"],
                                    "first_mc": o["first_mc"], "conf_mc": r["mc"],
                                    "ratio": round(r["mc"] / o["first_mc"], 3),
                                    "conf_age_s": round(now - o["first_seen"], 1),
                                    "tx": r.get("tx"),
                                }) + "\n")
                            log("CONFIRM %s (%s) %.1fx in %.0fs (first $%.0f -> $%.0f)"
                                % (o["symbol"], mint[:8], r["mc"] / o["first_mc"],
                                   now - o["first_seen"], o["first_mc"], r["mc"]))
            # evict stale open tokens (older than 30 min without confirmation)
            for mint in [m for m, o in state["open"].items() if now - o["first_seen"] > 1800]:
                state["open"].pop(mint, None)
            if len(state["open"]) > MAX_OPEN:
                # evict oldest unconfirmed
                by_age = sorted(state["open"].items(), key=lambda kv: kv[1]["first_seen"])
                for mint, o in by_age[: len(state["open"]) - MAX_OPEN]:
                    if o["conf_mc"] is None:
                        state["open"].pop(mint, None)
            save_state(state)
            if new:
                log("cycle: %d cards, %d new tracked, open=%d confirmed_total=%d"
                    % (len(rows), new, len(state["open"]), len(state["confirmed"])))

            # outcome tracking for confirmed tokens (survives open-eviction)
            pend = state.setdefault("outcome_pending", {})
            conf_mc_by_mint = {}
            if os.path.exists(CONFIRMED):
                with open(CONFIRMED) as fh:
                    for line in fh:
                        try:
                            r = json.loads(line)
                            conf_mc_by_mint[r["mint"]] = r.get("conf_mc")
                        except Exception:
                            pass
            for mint in list(conf_set):
                o = state["open"].get(mint)
                if o and o.get("conf_ts") and mint not in pend:
                    conf_ts = datetime.fromisoformat(
                        o["conf_ts"].replace("Z", "+00:00")).timestamp()
                    pend[mint] = {"conf_ts": conf_ts, "conf_mc": o.get("conf_mc"),
                                  "done": []}
                rec = pend.get(mint)
                if not rec or "conf_ts" not in rec:
                    continue
                conf_mc = rec.get("conf_mc") or conf_mc_by_mint.get(mint)
                for h in OUTCOME_AT_H:
                    if h in rec["done"]:
                        continue
                    age_h = (now - rec["conf_ts"]) / 3600.0
                    if age_h >= h:
                        fdv = fetch_fdv(mint)
                        if fdv:
                            rec["done"].append(h)
                            with open(OUTCOMES, "a") as fh:
                                fh.write(json.dumps({
                                    "ts": now_iso(), "mint": mint, "conf_mc": conf_mc,
                                    "fdv": fdv, "at_h": h,
                                    "ratio": round(fdv / conf_mc, 4) if conf_mc else None,
                                }) + "\n")
                            log("OUTCOME %s @+%.0fh conf_mc=%s fdv=%s ratio=%s"
                                % (mint[:8], h, conf_mc, fdv,
                                   round(fdv / conf_mc, 3) if conf_mc else None))
                        break  # one fetch per cycle per token
            if len(pend) > 3000:
                for m in list(pend)[: len(pend) - 3000]:
                    if all(h in pend[m]["done"] for h in OUTCOME_AT_H):
                        pend.pop(m, None)
            save_state(state)
        except Exception as e:
            log("cycle error: %r" % (e,))
        time.sleep(PULSE_CYCLE)


if __name__ == "__main__":
    main()