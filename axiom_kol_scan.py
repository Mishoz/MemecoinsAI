#!/usr/bin/env python3
"""Scan Axiom KOL leaderboard -> per-KOL Edge Analysis panels via CDP. v3.
Recipe per KOL: /trackers?chains=sol -> KOLs tab -> trusted-click handle ->
trusted-click the leaf "Edge" chart toggle -> read Edge Analysis panel.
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
        for e in entries[:MAX_KOLS]:
            handle = e["handle"]
            eg = {"perTrade": None}
            for attempt in range(3):
                await open_trackers_kols()
                loc = await find_handle(handle)
                if loc == "none":
                    e["error"] = "handle-not-found"
                    break
                lp = json.loads(loc)
                await click(lp["x"], lp["y"])
                # wait for the drawer's Edge toggle (renders late sometimes); re-click once if absent
                ep = None
                for wait in range(3):
                    await asyncio.sleep(2)
                    et = await ev("(()=>{const els=[...document.querySelectorAll('span,div,button')].filter(x=>{const t=(x.textContent||'').trim();return t==='Edge'&&x.offsetParent!==null&&x.children.length===0});if(!els.length)return 'none';const b=els[0].getBoundingClientRect();return JSON.stringify({x:Math.round(b.x+b.width/2),y:Math.round(b.y+b.height/2),n:els.length})})()")
                    if et != "none":
                        ep = json.loads(et)
                        break
                    if wait == 1:
                        await click(lp["x"], lp["y"])
                if ep:
                    await click(ep["x"], ep["y"])
                    # poll for the Edge Analysis panel to render (up to 8s)
                    for _ in range(4):
                        await asyncio.sleep(2)
                        if await ev("(()=>/Edge Analysis/i.test(document.body.innerText)?1:0)()"):
                            break
                # last wallet match on the page = the open drawer's wallet (leaderboard row wallets come first)
                e["drawerWallet"] = await ev("(()=>{const t=" + FLAT + ";const m=t.match(/([1-9A-HJ-NP-Za-km-z]{4,8}\\.\\.[1-9A-HJ-NP-Za-km-z]{4})/g);return m?m[m.length-1]:'NOWALLET'})()")
                edge = await ev(EXTRACT)
                eg = json.loads(edge) if edge and not str(edge).startswith("EXC") else {"raw": str(edge)[:150]}
                if eg.get("perTrade") is not None:
                    break
                e["edgeAttempts"] = attempt + 1
                await asyncio.sleep(3)
            e["edge"] = eg
            results.append(e)
            print("KOL", e.get("rank"), handle, ":", json.dumps({k: eg.get(k) for k in ("perTrade", "qualifier", "tag", "pf", "winRate", "maxDD")}), flush=True)
        json.dump(results, open(OUT, "w"), indent=1)
        print("SAVED", OUT)


asyncio.run(main())