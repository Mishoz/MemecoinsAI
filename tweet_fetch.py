#!/usr/bin/env python3
"""Fetch tweet content for captured launch metadata via fxtwitter (keyless, read-only).

Resumable: skips tweet ids already present in data/tweet_content.jsonl.
Polite rate (~1.1 s/request). Research tooling only — never trade signals.
"""
from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
META = ROOT / "data" / "social_metadata.jsonl"
OUT = ROOT / "data" / "tweet_content.jsonl"
UA = "MemecoinsAI-research/1.0 (read-only social research)"
RATE_SEC = 1.1
MAX_FAILS = 25


def extract_ids() -> dict[str, list]:
    """tweet_id -> list of mints that carried it (metadata file may grow)."""
    ids: dict[str, list] = {}
    if not META.exists():
        return ids
    with META.open() as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                continue
            tw = r.get("twitter")
            if not tw:
                continue
            m = re.search(r"(?:status|/)(\d{15,20})", str(tw))
            if m:
                ids.setdefault(m.group(1), [])
                mint = r.get("mint")
                if mint and mint not in ids[m.group(1)]:
                    ids[m.group(1)].append(mint)
    return ids


def loaded() -> set[str]:
    done: set[str] = set()
    if OUT.exists():
        with OUT.open() as f:
            for line in f:
                try:
                    done.add(json.loads(line)["tweet_id"])
                except (json.JSONDecodeError, KeyError):
                    pass
    return done


def fetch(tid: str) -> dict:
    """Return one record. A 404 (deleted/unavailable tweet) is a VALID outcome
    recorded as {"error": "deleted"} — NOT a transient failure. Transient errors
    (timeout, 429, 5xx, connection) raise so the caller can count them."""
    url = "https://api.fxtwitter.com/status/" + tid
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            j = json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return {"tweet_id": tid, "error": "deleted", "http": 404}
        raise  # transient — caller counts it toward MAX_FAILS
    if j.get("code") != 200:
        raise RuntimeError(f"api_{j.get('code')}")
    t = j.get("tweet") or {}
    u = t.get("author") or {}  # fxtwitter nests author under "author", not "user"
    media = t.get("media") or {}
    return {
        "tweet_id": tid,
        "user": u.get("screen_name"),
        "followers": u.get("followers"),
        "text": t.get("text"),
        "created_at": t.get("created_at"),
        "likes": t.get("likes"),
        "retweets": t.get("retweets"),
        "replies": t.get("replies"),
        "views": t.get("views"),
        "is_note": bool(t.get("is_note_tweet")),
        "media": bool(media.get("all") or media.get("photos") or media.get("videos")),
    }


def main(argv: list[str] | None = None) -> None:
    import argparse

    ap = argparse.ArgumentParser(description="Fetch tweet content via fxtwitter (keyless, read-only research tool).")
    ap.add_argument("--limit", type=int, default=0, help="max tweets to fetch this run (0 = all pending)")
    ap.add_argument("--dry-run", action="store_true", help="report pending count without fetching")
    args = ap.parse_args(argv)

    ids = extract_ids()
    done = loaded()
    todo = [t for t in ids if t not in done]
    print(f"{len(ids)} distinct ids, {len(done)} done, {len(todo)} to fetch", flush=True)
    if args.dry_run:
        return
    if not todo:
        return
    if args.limit:
        todo = todo[: args.limit]
    fails = 0
    with OUT.open("a") as out:
        for i, tid in enumerate(todo):
            stop = False
            try:
                rec = fetch(tid)
                rec["mints"] = ids[tid][:3]
            except Exception as e:  # noqa: BLE001 — research tool, keep going
                fails += 1
                rec = {"tweet_id": tid, "error": type(e).__name__}
                stop = fails > MAX_FAILS
            out.write(json.dumps(rec, ensure_ascii=False) + "\n")
            if (i + 1) % 50 == 0:
                out.flush()
                print(f"{i + 1}/{len(todo)} fetched ({fails} transient fails)", flush=True)
            if stop:
                print(f"too many transient failures ({fails}), stopping", flush=True)
                break
            time.sleep(RATE_SEC)
        out.flush()
    print("done", flush=True)


if __name__ == "__main__":
    main()
