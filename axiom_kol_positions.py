#!/usr/bin/env python3
"""Sample KOL drawer History (closed trades) + Performance block. v1.
Usage: python3 axiom_kol_positions.py '@handle' ['@handle2' ...]
Appends one record per KOL to data/axiom_kol_positions.jsonl (MemecoinsAI repo).
Drawer recipe = scanner v4: JS-click 52px row, wait stats, click History leaf, parse.
"""
import asyncio, json, os, re, sys, time, urllib.request
import websockets

REPO = "/home/nikiy/Documents/AI WORK/Projects/MemecoinsAI"
OUT = os.path.join(REPO, "data", "axiom_kol_positions.jsonl")
LOCK = os.path.expanduser("~/.hermes/axiom_browser.lock")


def lock_wait(max_wait=300):
    """Same protocol as axiom_edge_monitor: PID file, stale after 120 s."""
    waited = 0
    while waited < max_wait:
        try:
            age = time.time() - os.path.getmtime(LOCK)
            if age >= 120:
                break
            with open(LOCK) as fh:
                pid = fh.read().strip()
            if not pid or not os.path.exists("/proc/" + pid):
                break
        except FileNotFoundError:
            break
        time.sleep(10)
        waited += 10
    with open(LOCK, "w") as fh:
        fh.write(str(os.getpid()))


def lock_release():
    try:
        with open(LOCK) as fh:
            if fh.read().strip() == str(os.getpid()):
                os.unlink(LOCK)
    except OSError:
        pass

CLICK_ROW = """((h)=>{const bare=h.replace(/^@/,'');const want=[h,'@'+bare,bare];const els=[...document.querySelectorAll('div,span')].filter(x=>{const t=(x.textContent||'').trim();return want.includes(t)&&x.children.length===0&&x.offsetParent!==null});if(!els.length)return 'no-handle';let n=els[0];for(let i=0;i<8;i++){n=n.parentElement;if(!n)break;const c=(n.className||'')+'';if(/hover:bg-se/.test(c)||/height: 52px/.test(n.getAttribute('style')||'')){n.click();return 'clicked';}}return 'no-row';})("""

WAIT_STATS = """(()=>{const t=document.body.innerText;const m=t.match(/Total Pnl\\s*\\n?\\s*([+-]\\$?[\\d.,]+[KMB]*)/i);if(!m)return 'no-stats';return m[0]})()"""

NAV = "(()=>{try{localStorage.setItem('walletTrackerPageTab','\"smartMoney\"');localStorage.setItem('trackersPageLeftPane','\"wallet\"')}catch(e){}location.href='/trackers?chains=sol';return 1})()"

SCROLL_BOTTOM = "(()=>{const sc=[...document.querySelectorAll('*')].filter(e=>e.scrollHeight>e.clientHeight+200&&e.clientHeight>300).sort((a,b)=>b.scrollHeight-a.scrollHeight)[0];if(sc)sc.scrollTop=sc.scrollHeight;return sc?1:0})()"

CLICK_HISTORY = """(()=>{const els=[...document.querySelectorAll('div,span,button')].filter(x=>(x.textContent||'').trim()==='History'&&x.children.length===0&&x.offsetParent!==null);if(!els.length)return 'no-leaf';els[0].click();return 'clicked'})()"""

GRAB = """(()=>{const t=document.body.innerText;const i=t.indexOf('Total Pnl');if(i<0)return 'NO_STATS';return t.slice(Math.max(0,i-400),i+9000)})()"""

def stats_fields(s):
    """Pull totalPnl + sharpe out of the WAIT_STATS text string."""
    out = {}
    if not s or s == "no-stats":
        return out
    m = re.search(r"Total Pnl\s*([+-]\$?[\d.,]+[KMB]*)", s)
    if m: out["totalPnl"] = m.group(1)
    m = re.search(r"Sharpe\s*([\d.]+)", s)
    if m: out["sharpe"] = float(m.group(1))
    return out


def parse(text):
    """Parse drawer text dump into performance + history rows."""
    out = {}
    m = re.search(r"Total Pnl\s*\n?\s*([+-]\$?[\d.,]+[KMB]*)", text)
    out["totalPnl"] = m.group(1) if m else None
    m = re.search(r"Realized PNL\s*\n?\s*([+-][\d.,]+[KMB]?)", text)
    out["realizedPnl"] = m.group(1) if m else None
    m = re.search(r"Sharpe\s*\n?\s*([\d.]+)", text)
    out["sharpe"] = float(m.group(1)) if m else None
    m = re.search(r"Total TXNS\s*\n?\s*([\d.,K]+)\s*\n?\s*([\d.,K]+)\s*\n?\s*/\s*\n?\s*([\d.,K]+)", text)
    out["txns"] = {"total": m.group(1), "a": m.group(2), "b": m.group(3)} if m else None
    # win distribution: >500% / 200~500 / 0~200 / 0~-50 / < -50 counts
    dist = {}
    for pat, key in [(r">\s*500%\s*\n?\s*(\d+)", "gt500"),
                     (r"200%\s*~\s*500%\s*\n?\s*(\d+)", "200to500"),
                     (r"0%\s*~\s*200%\s*\n?\s*(\d+)", "0to200"),
                     (r"0%\s*~\s*-50%\s*\n?\s*(\d+)", "0to-50"),
                     (r"<\s*-50%\s*\n?\s*(\d+)", "lt-50")]:
        m = re.search(pat, text)
        if m: dist[key] = int(m.group(1))
    out["winDist"] = dist or None
    # history rows: PNL-anchored scan. Row block in innerText is:
    #   SYM \n age \n FullName \n $BUY \n qty SYM \n $SOLD \n qty SYM \n [PNL] \n opened \n lastTX
    # (History tab: no Remaining column). Anchor on the PNL line, walk UP for
    # the first $ amount (buy) and the first non-duration line (symbol).
    rows = []
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    PNL_RE = re.compile(r"^[+-]\$[\d.,]+[KMB]?\s*(\(-?[\d.,]+%\))?$")
    MONEY_RE = re.compile(r"^\$[\d.,]+[KMB]?$")
    AGO_RE = re.compile(r"(ago|\d+[smhdmy]( ago)?)$", re.I)
    SKIP_SYMS = ("Wallet not resolved", "Unrealized PNL", "Total Pnl", "Realized PNL",
                 "Sharpe", "Win distribution", "Tradeable Balance", "Wallet Funding",
                 "Stable Coin Balance", "Total TXNS")
    for idx, ln in enumerate(lines):
        if not PNL_RE.match(ln):
            continue
        # walk UP: collect money lines (closest = Sold, topmost = Bought),
        # and the first plausible symbol/name line above them
        moneys = []; sym = None
        for up in range(idx - 1, max(idx - 12, -1), -1):
            u = lines[up]
            if MONEY_RE.match(u):
                moneys.append(u)
            elif sym is None and not AGO_RE.search(u) and not PNL_RE.match(u) \
                    and u not in ("Opened", "Bought", "Sold", "PNL", "Token", "Action", "USD"):
                if re.match(r"^[\w$@.\- ]{2,40}$", u) and not re.match(r"^\d+$", u):
                    sym = u
        buy = moneys[-1] if moneys else None   # topmost $ amount = BOUGHT
        if sym:
            if sym.startswith("@") or sym in SKIP_SYMS:
                continue                        # leaderboard sidebar / stats block
            # strip a leading badge ("1.87M Max" -> "Max", "0.217 TTWO" -> "TTWO")
            m = re.match(r"^[\d.,]+[KMB]?\s+(.+)$", sym)
            if m:
                sym = m.group(1)
        opened = None
        for dn in range(idx + 1, min(idx + 5, len(lines))):
            if AGO_RE.search(lines[dn]):
                opened = lines[dn]; break
        if sym is None and buy is None:
            continue
        rows.append({"sym": sym, "buy": buy, "pnl": ln, "opened": opened})
    out["history"] = rows[:40]
    return out

def top_handles(limit=6):
    """From the latest edge snapshot, pick Demon/Champion KOLs (the follow set)."""
    try:
        lines = open(os.path.join(REPO, "data", "axiom_kol_edges.jsonl")).read().splitlines()
        rec = json.loads(lines[-1])
        hs = [k["handle"] for k in rec.get("kols", [])
              if k.get("tag") in ("Demon", "Champion") and k.get("handle")]
        if hs:
            return hs[:limit]
    except Exception:
        pass
    return ["@surveillor", "@DumbCrayonEater", "@Milliardi", "@kalameet28"]


async def main(handles):
    tabs = json.load(urllib.request.urlopen("http://localhost:9222/json"))
    tgt = next((t for t in tabs if "axiom.trade" in t.get("url", "")), tabs[0])
    async with websockets.connect(tgt["webSocketDebuggerUrl"], max_size=20*1024*1024) as ws:
        async def ev(expr):
            await ws.send(json.dumps({"id": 1, "method": "Runtime.evaluate",
                                      "params": {"expression": expr, "returnByValue": True}}))
            while True:
                m = json.loads(await ws.recv())
                if m.get("id") == 1:
                    return m.get("result", {}).get("result", {}).get("value")
        results = []
        for h in handles:
            # fresh navigation closes any open drawer (same recipe as scanner v4)
            try:
                await ev(NAV)
            except Exception:
                pass
            await asyncio.sleep(6)
            for _ in range(3):
                try:
                    has = await ev("(()=>((/Followers/.test(document.body.innerText))&&(/PnL/.test(document.body.innerText))?1:0))()")
                except Exception:
                    has = None
                if has == 1:
                    break
                # the callout sampler may have left the page on Manager/Callouts:
                # force the KOLs sub-tab, then re-check
                try:
                    await ev("(()=>{const f=(re)=>[...document.querySelectorAll('button,a,[role=tab],div,span')].find(e=>re.test((e.textContent||'').trim())&&e.children.length===0&&e.offsetParent!==null);const b=f(/^KOLs$/i)||f(/^kols/i);if(b)b.click();return b?1:0})()")
                except Exception:
                    pass
                await asyncio.sleep(3)
            await ev(SCROLL_BOTTOM)
            await asyncio.sleep(2)
            r = "no-handle"
            for attempt in range(3):
                r = await ev(CLICK_ROW + "'" + h.replace("'", "") + "')")
                if r == "clicked":
                    break
                if r == "no-handle":
                    # virtualized lists unmount rows; the callout sampler may have
                    # stolen the tab mid-cycle — re-verify, then try other scroll depths
                    try:
                        has = await ev("(()=>((/Followers/.test(document.body.innerText))?1:0))()")
                    except Exception:
                        has = None
                    if has != 1:
                        try:
                            await ev(NAV)
                        except Exception:
                            pass
                        await asyncio.sleep(6)
                        for _ in range(3):
                            try:
                                has = await ev("(()=>((/Followers/.test(document.body.innerText))&&(/PnL/.test(document.body.innerText))?1:0))()")
                            except Exception:
                                has = None
                            if has == 1:
                                break
                            try:
                                await ev("(()=>{const f=(re)=>[...document.querySelectorAll('button,a,[role=tab],div,span')].find(e=>re.test((e.textContent||'').trim())&&e.children.length===0&&e.offsetParent!==null);const b=f(/^KOLs$/i)||f(/^kols/i);if(b)b.click();return b?1:0})()")
                            except Exception:
                                pass
                            await asyncio.sleep(3)
                        await ev(SCROLL_BOTTOM)
                        await asyncio.sleep(2)
                    else:
                        # nudge scroll up (row just above the fold) or re-bottom
                        off = 500 * (attempt + 1)
                        await ev("(()=>{const sc=[...document.querySelectorAll('*')].filter(e=>e.scrollHeight>e.clientHeight+200&&e.clientHeight>300).sort((a,b)=>b.scrollHeight-a.scrollHeight)[0];if(sc)sc.scrollTop=Math.max(0,sc.scrollHeight-sc.clientHeight-%d);return 1})()" % off)
                        await asyncio.sleep(2)
            print(h, "row:", r, "(attempt %d)" % (attempt + 1), flush=True)
            if r != "clicked":
                results.append({"handle": h, "error": r}); continue
            stats_ok = False
            last_stats = None
            for _ in range(8):
                await asyncio.sleep(2)
                s = await ev(WAIT_STATS)
                if s and s != "no-stats":
                    stats_ok = True; last_stats = s; break
            sf = stats_fields(last_stats)
            if not stats_ok:
                results.append({"handle": h, "error": "stats-timeout", **sf}); continue
            # grab the drawer's default view = ACTIVE POSITIONS (open positions
            # are the better follow signal: KOL is still in the trade)
            text_active = await ev(GRAB)
            active = parse(text_active).get("history", []) if text_active and text_active != "NO_STATS" else []
            ch = await ev(CLICK_HISTORY)
            print(h, "history tab:", ch, flush=True)
            await asyncio.sleep(4)
            text = await ev(GRAB)
            if not text or text == "NO_STATS":
                results.append({"handle": h, "error": "grab-failed", "active": active, **sf}); continue
            rec = parse(text)
            rec["active"] = active
            rec.update({"handle": h, "ts": __import__("datetime").datetime.now().isoformat(timespec="seconds"),
                        "raw": text[:9000], **{k: v for k, v in sf.items() if rec.get(k) is None}})
            results.append(rec)
            print(h, "totalPnl", rec.get("totalPnl"), "sharpe", rec.get("sharpe"),
                  "winDist", rec.get("winDist"), "active", len(active),
                  "history rows", len(rec.get("history", [])), flush=True)
        with open(OUT, "a") as fh:
            for rec in results:
                fh.write(json.dumps(rec) + "\n")
        print("saved", len(results), "->", OUT)

if __name__ == "__main__":
    args = sys.argv[1:]
    daemon = "--daemon" in args
    if daemon:
        args.remove("--daemon")
    if not args or "--top" in args:
        args = [a for a in args if a != "--top"] or None
    if args:
        asyncio.run(main(args))
    elif daemon:
        # 6 h cadence: the drawer history moves slowly; edge scans run every 30 min
        while True:
            hs = top_handles()
            print("sampling top KOLs:", hs, flush=True)
            lock_wait()
            try:
                asyncio.run(main(hs))
            except Exception as e:
                print("cycle error:", e, flush=True)
            finally:
                lock_release()
            time.sleep(21600)
    else:
        print(__doc__)
