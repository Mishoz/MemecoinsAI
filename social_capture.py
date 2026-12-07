#!/usr/bin/env python3
"""Social-metadata capture for fresh pump.fun launches.

Logs each launch's social links (twitter / telegram / website) straight from the
token's own on-chain metadata URI. NO X API or j7tracker credentials needed --
this reads the metadata the deployer published at creation, so it is fully
self-serve. Read-only research output; nothing here is a buy signal.

Why this exists: tweet CONTENT is account-gated (X API / j7tracker need a paid
login only the user can open), but the per-launch social metadata is not. This
captures the one social signal we can collect end-to-end without keys, so it can
be cross-referenced against launch outcomes to measure whether "has socials"
correlates with survival.

Rebuilt 2026-12-07 after the scratch copy was lost to the 24h prune. Two fixes
over the original: (1) an auto-reconnect loop with WS keepalive pings -- the
original died on every `ConnectionClosedError: no close frame received or sent`;
(2) metadata fetches run in threads so a slow IPFS gateway can never stall the
subscription.
"""
import argparse
import asyncio
import json
import threading
import time
import urllib.request

import websockets

WS = "wss://pumpportal.fun/api/data"
GATEWAYS = ["https://ipfs.io", "https://cloudflare-ipfs.com",
            "https://dweb.link", "https://ipfs.fleek.co"]
DEFAULT_OUT = "data/social_metadata.jsonl"
UA = "MemecoinsAI-research/1.0 (social-metadata capture; read-only)"


def log(msg):
    print("[%s] %s" % (time.strftime("%Y-%m-%d %H:%M:%S"), msg), flush=True)


def fetch_meta(uri):
    """Fetch token metadata JSON, rotating IPFS gateways on failure."""
    if not uri:
        return None
    candidates = [uri]
    if "/ipfs/" in uri:
        cid_path = "/ipfs/" + uri.split("/ipfs/", 1)[1]
        for gw in GATEWAYS:
            candidates.append(gw + cid_path)
    for url in candidates:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=8) as r:
                data = r.read(250_000)
            return json.loads(data)
        except Exception:
            continue
    return None


def extract_socials(meta):
    """Pull twitter/telegram/website from a metadata JSON.

    Handles the pump.fun layout (top-level keys) and the generic
    `links`/`extensions` dict layouts used by other launchpads.
    """
    out: dict[str, str | None] = {"twitter": None, "telegram": None, "website": None}
    if not isinstance(meta, dict):
        return out
    sources = [meta]
    for key in ("links", "extensions", "properties"):
        sub = meta.get(key)
        if isinstance(sub, dict):
            sources.append(sub)
    for src in sources:
        for key in ("twitter", "telegram", "website"):
            if out[key]:
                continue
            v = src.get(key)
            if isinstance(v, str) and v.strip():
                out[key] = v.strip()
    return out


def handle_event(raw, out_path, lock, counter):
    """Parse one WS message, fetch metadata, append one JSONL record."""
    try:
        ev = json.loads(raw)
    except Exception:
        return
    if not isinstance(ev, dict) or ev.get("txType") not in (None, "create"):
        return
    mint = ev.get("mint")
    if not mint:
        return
    uri = ev.get("uri") or ev.get("metadataUri")
    meta = fetch_meta(uri) if uri else None
    socials = extract_socials(meta)
    rec = {
        "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "mint": mint,
        "symbol": ev.get("symbol") or "",
        "name": ev.get("name") or "",
        "has_uri": bool(uri),
        "twitter": socials["twitter"],
        "telegram": socials["telegram"],
        "website": socials["website"],
        "meta_fetched": meta is not None,
    }
    try:
        with lock:
            with open(out_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(rec) + "\n")
    except OSError as e:
        log("write failed: %s" % e)
        return
    counter["n"] += 1
    counter["fetched"] += int(rec["meta_fetched"])
    counter["social"] += int(any(socials.values()))
    if rec["meta_fetched"] and any(socials.values()):
        log("socials: %s %s -> %s" % (rec["symbol"], mint[:8],
                                       {k: v for k, v in socials.items() if v}))


async def run(out_path, duration):
    lock = threading.Lock()
    counter = {"n": 0, "fetched": 0, "social": 0}
    start = time.time()
    last_report = start
    backoff = 1.0
    while True:
        try:
            async with websockets.connect(WS, open_timeout=20,
                                          ping_interval=20, ping_timeout=20,
                                          max_size=2 ** 20) as ws:
                await ws.send(json.dumps({"method": "subscribeNewToken"}))
                backoff = 1.0
                log("subscribed to subscribeNewToken; capturing socials -> %s" % out_path)
                async for msg in ws:
                    asyncio.ensure_future(
                        asyncio.to_thread(handle_event, msg, out_path, lock, counter))
                    now = time.time()
                    if now - last_report >= 600:
                        last_report = now
                        log("captured %d launches, %d metas fetched, %d with socials"
                            % (counter["n"], counter["fetched"], counter["social"]))
                    if duration and now - start >= duration:
                        log("duration reached; stopping")
                        return
        except asyncio.CancelledError:
            raise
        except Exception as e:
            log("ws dropped (%s: %s); reconnecting in %.0fs" % (type(e).__name__, e, backoff))
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, 60)


def main():
    ap = argparse.ArgumentParser(
        description="Capture social metadata for fresh pump.fun launches "
                    "(read-only research; not a buy signal).")
    ap.add_argument("--out", default=DEFAULT_OUT,
                    help="JSONL output path (default: %(default)s)")
    ap.add_argument("--duration", type=float, default=0,
                    help="stop after N seconds (0 = run forever)")
    args = ap.parse_args()
    try:
        asyncio.run(run(args.out, args.duration))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()