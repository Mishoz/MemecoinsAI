#!/usr/bin/env python3
"""Batch-fetch transcripts for Orangie's YouTube videos (research corpus).

Read-only w.r.t. market data; public content only. Uses youtube_transcript_api
(yt-dlp subtitle route hit YouTube 429 / impersonation walls). Caches each video
to data/orangie/transcripts/<id>.txt and writes a _manifest.json.

Error handling is deliberately broad + string-based: the youtube_transcript_api
exception class names vary by version (RequestError does not exist; it is
YouTubeRequestFailed/RequestBlocked/IpBlocked), so we inspect type(e).__name__
instead of importing fragile symbols.

Run:  ./venv/bin/python fetch_orangie.py
"""
import os
import json
import time
import sys

from youtube_transcript_api import YouTubeTranscriptApi

HERE = os.path.dirname(os.path.abspath(__file__))
VIDEOS_TSV = os.path.join(HERE, "data", "orangie", "videos.tsv")
OUT_DIR = os.path.join(HERE, "data", "orangie", "transcripts")
os.makedirs(OUT_DIR, exist_ok=True)

api = YouTubeTranscriptApi()

# Error-class-name substrings that mean "this video has no usable transcript" ->
# do not retry; move on to the next language option / skip.
NON_RETRYABLE = (
    "NoTranscript", "TranscriptsDisabled", "VideoUnavailable", "VideoUnplayable",
    "InvalidVideoId", "NotTranslatable", "TranslationLanguageNotAvailable",
    "AgeRestricted",
)


def _extract(t):
    try:
        return " ".join(s.text for s in t)
    except TypeError:
        return " ".join(d["text"] for d in t)


def fetch_transcript(vid):
    """Try English first, then any language. Returns (text|None, lang|errstr)."""
    last_err = "no transcript"
    for langs in (["en"], None):
        for attempt in range(3):
            try:
                t = api.fetch(vid, languages=langs) if langs else api.fetch(vid)
                return _extract(t), (langs[0] if langs else "any")
            except Exception as e:  # noqa: BLE001  (broad on purpose)
                ename = type(e).__name__
                if any(k in ename for k in NON_RETRYABLE):
                    last_err = ename
                    break  # non-retryable -> next language option
                last_err = "%s:%s" % (ename, str(e)[:60])
                time.sleep(4 * (attempt + 1))  # backoff on network/429/block
    return None, last_err


def main():
    rows = []
    with open(VIDEOS_TSV) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            parts = line.split("|", 3)
            if len(parts) < 4:
                continue
            rows.append(parts)  # [vid, dur, views, title]
    print("videos to process:", len(rows), flush=True)

    manifest = []
    ok = fail = cached = 0
    for i, (vid, dur, views, title) in enumerate(rows):
        outpath = os.path.join(OUT_DIR, vid + ".txt")
        if os.path.exists(outpath) and os.path.getsize(outpath) > 50:
            manifest.append({"id": vid, "title": title, "status": "cached"})
            cached += 1
            continue
        text, lang = fetch_transcript(vid)
        if text:
            with open(outpath, "w") as f:
                f.write("# %s\n# video_id: %s | duration_s: %s | views: %s | lang: %s\n\n"
                        % (title, vid, dur, views, lang))
                f.write(text)
            manifest.append({"id": vid, "title": title, "status": "ok",
                             "lang": lang, "chars": len(text)})
            ok += 1
            print("[%d/%d] OK  %s %dc  %s" % (i + 1, len(rows), vid, len(text), title[:55]), flush=True)
        else:
            manifest.append({"id": vid, "title": title, "status": "fail", "error": lang})
            fail += 1
            print("[%d/%d] FAIL %s  %s : %s" % (i + 1, len(rows), vid, title[:55], lang), flush=True)
        time.sleep(1.2)  # courtesy delay

    with open(os.path.join(OUT_DIR, "_manifest.json"), "w") as f:
        json.dump(manifest, f, indent=1)
    print("\nDONE ok=%d cached=%d fail=%d" % (ok, cached, fail), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())