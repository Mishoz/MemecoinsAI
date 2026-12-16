#!/usr/bin/env python3
"""Axiom KOL edge monitor.

Every CYCLE seconds:
  1. ensure the :20 chromium + CDP 9222 is up (relaunch via launch_axiom.sh)
  2. best-effort re-login if the session expired (landing page detected)
  3. run ~/.hermes/axiom_kol_scan.py 8 -> latest snapshot JSON
  4. append a compact record to data/axiom_kol_edges.jsonl
  5. log edge sign flips / tag / qualifier changes vs the previous snapshot
"""
import json, os, subprocess, time, urllib.request, datetime, glob, sys

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "data")
JSONL = os.path.join(DATA, "axiom_kol_edges.jsonl")
CHANGES = os.path.join(DATA, "axiom_edge_changes.log")
LOCK = os.path.expanduser("~/.hermes/axiom_browser.lock")
HERMES = os.path.expanduser("~/.hermes")
CYCLE = int(os.environ.get("AXIOM_SCAN_CYCLE", "1800"))


def log(msg):
    print("[%s] %s" % (datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), msg), flush=True)


def cdp_up():
    try:
        urllib.request.urlopen("http://localhost:9222/json/version", timeout=5)
        return True
    except Exception:
        return False


def cdp(js, timeout=40):
    try:
        r = subprocess.run([sys.executable, os.path.join(HERMES, "cdp_eval.py"), js],
                           capture_output=True, text=True, timeout=timeout)
        return (r.stdout or "").strip()
    except Exception:
        return ""


def click(x, y, settle=4):
    subprocess.run([sys.executable, os.path.join(HERMES, "click_xy.py"), str(x), str(y), str(settle)],
                   capture_output=True, text=True, timeout=60)


def ensure_browser():
    if cdp_up():
        return True
    log("CDP down -> launching :20 chromium")
    subprocess.Popen([os.path.join(HERMES, "scripts", "launch_axiom.sh")],
                     stdout=open(os.path.join(HERMES, "cache", "scratch", "axiom_launch.log"), "a"),
                     stderr=subprocess.STDOUT, start_new_session=True)
    for _ in range(6):
        time.sleep(10)
        if cdp_up():
            return True
    return False


def logged_in():
    t = cdp("document.body?document.body.innerText.slice(0,400):''")
    return ("Trackers" in t) or ("Discover" in t and "Log in" not in t)


def try_relogin():
    log("session expired? attempting re-login")
    r = cdp("(()=>{const b=[...document.querySelectorAll('button,a')].find(e=>/^log in$/i.test((e.textContent||'').trim())&&e.offsetParent!==null);if(!b)return 'none';const q=b.getBoundingClientRect();return Math.round(q.x+q.width/2)+' '+Math.round(q.y+q.height/2)})()")
    if not r or r == "none" or " " not in r:
        log("relogin: no Log in button"); return
    x, y = [float(v) for v in r.split()]
    click(x, y, 3)
    pw = open(os.path.join(HERMES, "axiom_pw.txt")).read().strip()
    cdp("(()=>{const setV=(el,v)=>{const s=Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype,'value').set;s.call(el,v);el.dispatchEvent(new Event('input',{bubbles:true}));el.dispatchEvent(new Event('change',{bubbles:true}))};const em=[...document.querySelectorAll('input')].find(i=>/enter email/i.test(i.placeholder||'')&&i.offsetParent!==null);if(em)setV(em,'safawsej@guerrillamailblock.com');const ps=[...document.querySelectorAll('input[type=password]')].filter(i=>i.offsetParent!==null);ps.forEach(el=>setV(el,%s));return ps.length})()" % json.dumps(pw))
    time.sleep(1)
    r = cdp("(()=>{const b=[...document.querySelectorAll('button')].filter(x=>/^(log in|continue)$/i.test((x.textContent||'').trim())&&x.offsetParent!==null);if(!b.length)return 'none';const q=b[b.length-1].getBoundingClientRect();return Math.round(q.x+q.width/2)+' '+Math.round(q.y+q.height/2)})()")
    if r and r != "none":
        x, y = [float(v) for v in r.split()]
        click(x, y, 6)
    log("relogin done; logged_in=%s" % logged_in())


def scan_running():
    """True if another process is executing axiom_kol_scan.py as its script arg.
    pgrep -f alone false-positives on shell wrappers whose command string merely
    mentions the filename; compare argv basenames exactly instead."""
    try:
        for p in glob.glob("/proc/[0-9]*/cmdline"):
            try:
                parts = open(p, "rb").read().split(b"\0")
            except OSError:
                continue
            if not parts or not parts[0].endswith(b"python"):
                continue
            for x in parts[1:]:
                if os.path.basename(x.decode("utf-8", "replace")) == "axiom_kol_scan.py":
                    return True
        return False
    except Exception:
        return False


def run_scan():
    r = subprocess.run([sys.executable, os.path.join(HERMES, "axiom_kol_scan.py"), "20"],
                       capture_output=True, text=True, timeout=1500)
    out = (r.stdout or "") + (r.stderr or "")
    lines = [l for l in out.splitlines() if l.strip()]
    log("scan exit=%s; %s" % (r.returncode, lines[-1][:160] if lines else "no output"))
    fs = sorted(glob.glob(os.path.join(HERMES, "cache", "scratch", "axiom_kol_edges_*.json")))
    return fs[-1] if fs else None


def lock_wait(max_wait=180):
    """Wait for the callout sampler to release the browser lock."""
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


def sign(v):
    try:
        f = float(str(v).replace("+", "").replace(",", ""))
        return 1 if f > 0 else (-1 if f < 0 else 0)
    except Exception:
        return None


def main():
    os.makedirs(DATA, exist_ok=True)
    last = {}
    while True:
        try:
            if ensure_browser():
                if not logged_in():
                    try_relogin()
                lock_wait()
                try:
                    if scan_running():
                        log("another axiom_kol_scan.py is alive; skipping cycle")
                        time.sleep(CYCLE)
                        continue
                    f = run_scan()
                finally:
                    lock_release()
                if f:
                    d = json.load(open(f))
                    rec = {"ts": datetime.datetime.now().isoformat(timespec="seconds"), "kols": []}
                    for e in d:
                        ed = e.get("edge") or {}
                        rec["kols"].append({"rank": e.get("rank"), "handle": e.get("handle"),
                                            "pnl": e.get("pnl"), "perTrade": ed.get("perTrade"),
                                            "tag": ed.get("tag"), "pf": ed.get("pf"),
                                            "winRate": ed.get("winRate"), "maxDD": ed.get("maxDD"),
                                            "qualifier": ed.get("qualifier"),
                                            "drawerStats": e.get("drawerStats"),
                                            "error": e.get("error")})
                    with open(JSONL, "a") as fh:
                        fh.write(json.dumps(rec) + "\n")
                    for k in rec["kols"]:
                        h = k.get("handle")
                        if not h:
                            continue
                        prev = last.get(h)
                        if prev:
                            sp, sk = sign(prev.get("perTrade")), sign(k.get("perTrade"))
                            real_change = (
                                (sp is not None and sk is not None and sp != sk)
                                or (prev.get("tag") and k.get("tag") and prev.get("tag") != k.get("tag"))
                                or (prev.get("qualifier") and k.get("qualifier") and prev.get("qualifier") != k.get("qualifier"))
                            )
                            if real_change:
                                with open(CHANGES, "a") as fh:
                                    fh.write("%s %s perTrade %s->%s tag %s->%s qualifier %s->%s\n" % (
                                        rec["ts"], h, prev.get("perTrade"), k.get("perTrade"),
                                        prev.get("tag"), k.get("tag"),
                                        prev.get("qualifier"), k.get("qualifier")))
                        last[h] = k
                    log("snapshot saved: %d kols -> %s" % (len(rec["kols"]), JSONL))
            else:
                log("browser not up; skipping cycle")
        except Exception as ex:
            log("ERROR %r" % (ex,))
        time.sleep(CYCLE)


if __name__ == "__main__":
    main()