#!/usr/bin/env python3
"""Scan Axiom KOL leaderboard -> per-KOL Edge Analysis panels via CDP. v4.
Recipe per KOL: /trackers?chains=sol -> KOLs tab -> JS-click the 52px row
element (coordinate clicks mis-hit rows when the live board re-sorts) ->
wait for drawer stats (Total Pnl/TXNS/Value fingerprint = attribution anchor)
-> JS-click the leaf "Edge" toggle -> read Edge Analysis panel.
Stale-drawer guard: if a KOL's fingerprint equals the previous KOL's, re-click once.
Usage: python3 ~/.hermes/axiom_kol_scan.py [max_kols]
Writes: ~/.hermes/cache/scratch/axiom_kol_edges_<ts>.json
"""
import sys, json, re, asyncio, urllib.request, datetime
import websockets

MAX_KOLS = int(sys.argv[1]) if len(sys.argv) > 1 else 8
OUT = "/home/nikiy/.hermes/cache/scratch/axiom_kol_edges_%s.json" % datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
FLAT = 'document.body.innerText.replace(/[ \\t]+/g," ").replace(/\\n+/g," | ")'


async def main():
    d = json.load(urllib.request.urlopen("http://localhost:9222/json", timeout=10))
    pages = [t for t in d if t.get("type") == "page"]
    ws_url = None
    for t in pages:
        if "axiom.trade" in (t.get("url") or ""):
            ws_url = t["webSocketDebuggerUrl"]; break
    if not ws_url and pages:
        ws_url = pages[0]["webSocketDebuggerUrl"]
    if not ws_url:
        raise SystemExit("no page target")
    results = []
    async with websockets.connect(ws_url, max_size=None) as ws:
        mid = [0]
        async def ev(js, timeout=25):
            mid[0] += 1
            await ws.send(json.dumps({"id": mid[0], "method": "Runtime.evaluate",
                "params": {"expression": js, "returnByValue": True, "awaitPromise": True}}))
            while True:
                m = json.loads(await asyncio.wait_for(ws.recv(), timeout))
                if m.get("id") == mid[0]:
                    r = m.get("result", {})
                    if "exceptionDetails" in r:
                        return "EXC:" + json.dumps(r["exceptionDetails"])[:200]
                    return r.get("result", {}).get("value")
        async def click(x, y):
            mid[0] += 1
            for typ in ("mousePressed", "mouseReleased"):
                await ws.send(json.dumps({"id": mid[0], "method": "Input.dispatchMouseEvent",
                    "params": {"type": typ, "x": x, "y": y, "button": "left", "clickCount": 1,
                               "buttons": 1 if typ == "mousePressed" else 0, "pointerType": "mouse"}}))
                while True:
                    m = json.loads(await asyncio.wait_for(ws.recv(), 15))
                    if m.get("id") == mid[0]:
                        break
        async def open_trackers_kols():
            # The app persists the selected tab in localStorage; if a previous
            # visitor (e.g. the callout sampler) left it on another tab, the
            # KOLs element may not exist after navigation. Force the smart-money
            # (KOL leaderboard) view, then verify the leaderboard actually rendered.
            await ev("(()=>{try{localStorage.setItem('walletTrackerPageTab','\"smartMoney\"');localStorage.setItem('trackersPageLeftPane','\"wallet\"')}catch(e){}location.href='/trackers?chains=sol';return 1})()")
            await asyncio.sleep(6)
            for _ in range(3):
                has = await ev("(()=>((/Followers/.test(document.body.innerText))&&(/PnL/.test(document.body.innerText))?1:0))()")
                if has:
                    return
                await ev("(()=>{const f=(re)=>[...document.querySelectorAll('button,a,[role=tab]')].find(e=>re.test((e.textContent||'').trim())&&e.offsetParent!==null);const b=f(/^kols/i)||f(/^wallet/i);if(b)b.click();return b?1:0})()")
                await asyncio.sleep(3)
        async def find_handle(handle):
            return await ev("(()=>{const els=[...document.querySelectorAll('span,div,a')].filter(x=>{const t=(x.textContent||'').trim();return t===%s&&x.offsetParent!==null&&x.children.length===0});if(!els.length)return 'none';const b=els[0].getBoundingClientRect();return JSON.stringify({x:Math.round(b.x+b.width/2),y:Math.round(b.y+b.height/2)})})()" % json.dumps(handle))
        async def click_row(handle):
            # JS-click the leaderboard ROW element (ancestor with hover:bg-se / 52px height).
            # Coordinate clicks on the handle mis-hit when the live board re-sorts
            # between rect measurement and click; the element click cannot drift.
            # Handle leaves render inconsistently: some spans carry "@handle", others
            # a bare "handle" (the @ is a sibling node) — match both forms.
            return await ev("(()=>{const H=%s;const bare=H.replace(/^@/,'');const want=[H,'@'+bare,bare];"
                "const els=[...document.querySelectorAll('span,div,a')].filter(x=>{const t=(x.textContent||'').trim();return want.includes(t)&&x.offsetParent!==null&&x.children.length===0});"
                "if(!els.length)return 'no-handle';"
                "let el=els[0];let row=null;"
                "for(let k=0;k<8&&el.parentElement;k++){el=el.parentElement;"
                "if(/hover:bg-se/.test(String(el.className))||/height:\\s*52px/.test(el.getAttribute('style')||'')){row=el;break;}}"
                "if(!row)return 'no-row';row.click();return 'clicked';})()" % json.dumps(handle))
        async def wait_drawer_stats():
            # The drawer stats panel loads seconds after the positions table;
            # poll until "Total Pnl" renders. The {pnl,txns,val} fingerprint is
            # the attribution anchor: the drawer has no handle/wallet text.
            js = ("(()=>{const divs=[...document.querySelectorAll('div')].filter(e=>{const t=e.innerText||'';return /Total Pnl/.test(t)&&e.offsetParent!==null});"
                "if(!divs.length)return null;"
                "divs.sort((a,b)=>(a.innerText||'').length-(b.innerText||'').length);"
                "let el=divs[0];for(let i=0;i<8&&el.parentElement;i++)el=el.parentElement;"
                "const t=el.innerText||'';if(!/Total Pnl/.test(t))return null;"
                "const g=(re)=>{const m=t.match(re);return m?m[1].trim().slice(0,20):null};"
                "return JSON.stringify({pnl:g(/Total Pnl\\s*\\n?\\s*([^\\n]+)\\n/),txns:g(/Total TXNS\\s*\\n?\\s*([^\\n]+)\\n/),val:g(/Total Value\\s*\\n?\\s*([^\\n]+)\\n/)});})()")
            for _ in range(8):
                r = await ev(js)
                if r:
                    return r
                await asyncio.sleep(2)
            return "TIMEOUT"
        EDGE_LEAF = ("(()=>{const els=[...document.querySelectorAll('span,div,button')].filter(x=>(x.textContent||'').trim()==='Edge'&&x.offsetParent!==null&&x.children.length===0);"
            "if(!els.length)return 'none';els[0].click();return 'clicked';})()")
        EXTRACT = ("(()=>{const t=" + FLAT + ";const g=(re)=>{const m=t.match(re);return m?(m[1]||m[0]):null};"
            "const q=t.match(/\\|\\s*·\\s*\\|\\s*([^|]+?)\\s*\\|\\s*·/);"
            "const tag=t.match(/\\|\\s*·\\s*\\|\\s*[^|]+?\\s*\\|\\s*·\\s*\\|\\s*([^|]+?)\\s*\\|\\s*Style/);"
            "const act=[...document.querySelectorAll('button')].filter(b=>/^(1d|7d|30d|Max)$/i.test((b.textContent||'').trim())&&b.offsetParent!==null).map(b=>{const s=b.querySelector('span');const op=s?(s.getAttribute('style')||''):'';return {t:b.textContent.trim(),active:/opacity:\\s*1/.test(op)}}).filter(x=>x.active);"
            "const i=t.search(/Edge Analysis/i);"
            "return JSON.stringify({wallet:(t.match(/([1-9A-HJ-NP-Za-km-z]{4,8}\\.\\.\\.[1-9A-HJ-NP-Za-km-z]{4})/)||[])[1],"
            "perTrade:g(/([\\+\\-][\\d.,]+)\\s*\\|\\s*per trade/),qualifier:q?q[1]:null,"
            "tag:tag?tag[1]:(t.match(/\\b(Demon|Angel|Whale|Shark|Fish|Degen|Wood|Pro)\\b/)||[])[1]||null,"
            "pf:g(/Profit Factor\\s*\\|\\s*([\\d.]+×)/),winRate:g(/Win Rate\\s*\\|\\s*([\\d.]+%)/),payoff:g(/Payoff[^|]*\\|\\s*([\\d.]+×)/),"
            "var95:g(/Value at Risk[^|]*\\|\\s*([\\-\\d.]+%)/),cvar:g(/CVaR[^|]*\\|\\s*([\\-\\d.]+%)/),maxDD:g(/Max Drawdown\\s*\\|\\s*([\\-\\d.$KM]+)/),"
            "bestHold:g(/Best hold\\s*\\|\\s*([^|]+?)\\s*\\|/),worstHold:g(/Worst hold\\s*\\|\\s*([^|]+?)\\s*\\|/),activeRanges:act,"
            "panelRaw:i<0?null:t.slice(i,i+380)})})()")
        await open_trackers_kols()
        # scroll the leaderboard scroller to the bottom so lazy rows render, then parse
        await ev("(()=>{const sc=[...document.querySelectorAll('*')].filter(e=>e.scrollHeight>e.clientHeight+200&&e.clientHeight>300).sort((a,b)=>b.scrollHeight-a.scrollHeight)[0];if(sc)sc.scrollTop=sc.scrollHeight;return sc?1:0})()")
        await asyncio.sleep(2)
        lbraw = await ev("(()=>{const t=" + FLAT + ";const i=t.search(/PnL/i);return i<0?'NO_LB':t.slice(i,i+6000)})()")
        entries = []
        if lbraw and lbraw != "NO_LB":
            for m in re.finditer(r"(\d+)\s*\|\s*([^|]+?)\s*\|\s*(@[\w]+)\s*\|\s*([1-9A-HJ-NP-Za-km-z]{4,8}\.\.\.[1-9A-HJ-NP-Za-km-z]{4})\s*\|\s*([\+\-]\$?[\d.,KMB]+)\s*\|\s*([\d.,KMB]+)\s*\|\s*([\d.,$KMB]+)\s*\|\s*([\d.,KMB]+)", lbraw):
                entries.append({"rank": int(m.group(1)), "name": m.group(2).strip(), "handle": m.group(3), "wallet": m.group(4), "pnl": m.group(5), "trades": m.group(6), "volume": m.group(7), "followers": m.group(8)})
        if not entries and lbraw and lbraw != "NO_LB":
            for m in re.finditer(r"(@[\w]+)\s*\|\s*([1-9A-HJ-NP-Za-km-z]{4,8}\.\.\.[1-9A-HJ-NP-Za-km-z]{4})", lbraw):
                entries.append({"rank": len(entries) + 1, "name": m.group(1), "handle": m.group(1), "wallet": m.group(2)})
        if not entries:
            print("PARSE FAIL lbraw:", str(lbraw)[:300], flush=True)
        print("leaderboard entries:", len(entries), flush=True)
        last_stats = None
        for e in entries[:MAX_KOLS]:
            handle = e["handle"]
            eg = {"perTrade": None}
            stats = None
            for attempt in range(3):
                await open_trackers_kols()
                cr = await click_row(handle)
                if cr != "clicked":
                    e["error"] = cr
                    e["edgeAttempts"] = attempt + 1
                    await asyncio.sleep(3)
                    continue
                stats = await wait_drawer_stats()
                if stats == "TIMEOUT":
                    e["error"] = "stats-timeout"
                    e["edgeAttempts"] = attempt + 1
                    continue
                if last_stats is not None and stats == last_stats:
                    # stale-drawer guard: fingerprint identical to previous KOL's —
                    # the click may have missed (board re-sort). Re-click once.
                    await click_row(handle)
                    stats2 = await wait_drawer_stats()
                    if stats2 != "TIMEOUT":
                        stats = stats2
                        e["staleSuspect"] = True
                e["drawerStats"] = json.loads(stats)
                # toggle the Edge view via JS click; re-click the row once if the leaf is missing
                et = "none"
                for wait in range(3):
                    await asyncio.sleep(2)
                    et = await ev(EDGE_LEAF)
                    if et == "clicked":
                        break
                    if wait == 1:
                        await click_row(handle)
                if et == "clicked":
                    # poll for the Edge Analysis panel to render (up to 8s)
                    for _ in range(4):
                        await asyncio.sleep(2)
                        if await ev("(()=>/Edge Analysis/i.test(document.body.innerText)?1:0)()"):
                            break
                edge = await ev(EXTRACT)
                eg = json.loads(edge) if edge and not str(edge).startswith("EXC") else {"raw": str(edge)[:150]}
                if eg.get("perTrade") is not None:
                    last_stats = stats
                    break
                e["edgeAttempts"] = attempt + 1
                await asyncio.sleep(3)
            e["edge"] = eg
            results.append(e)
            print("KOL", e.get("rank"), handle, ":", json.dumps({k: eg.get(k) for k in ("perTrade", "qualifier", "tag", "pf", "winRate", "maxDD")}), "drawer:", e.get("drawerStats"), flush=True)
        json.dump(results, open(OUT, "w"), indent=1)
        print("SAVED", OUT)


asyncio.run(main())