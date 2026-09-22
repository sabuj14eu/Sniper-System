#!/usr/bin/env python3
"""Verify crypto feeds FROM THE DEPLOYMENT BOX, and record the result.

    docker compose exec -T app python scripts/verify_feeds.py
    docker compose exec -T app python scripts/verify_feeds.py --write

**ONLY THE BOX CAN VERIFY THE BOX.** A URL that answers from a laptop
and 404s from the server is not a usable feed, and the session that
proposed these candidates could reach none of those hosts — including the
BBC feed that works in production. So every feed ships disabled and this
script is the only thing that may enable one.

SIX CHECKS, IN ORDER, EACH WITH ITS OWN FAILURE NAME:

    HTTP_ERROR      the request did not return 200
    PARSE_ERROR     the body is not parseable XML
    EMPTY           fewer than `min_items` items
    NO_TIMESTAMPS   items carry no usable publication date
    STALE           nothing newer than `max_age_hours`
    OK              all of the above passed

A single word like "failed" would have hidden which of those it was, and
they have completely different fixes: a 404 needs a new URL, a STALE
needs a different publisher, a NO_TIMESTAMPS needs a parser change.

`--write` records status, timestamp, reason and enablement. Without it
the script only reports, which is the safe default for a first run.

IT WRITES STATE, NOT CONFIG, AND THE TWO LIVE APART. The candidate list
in `config/crypto_feeds.yaml` is what we INTEND and is tracked in git;
what this box FOUND goes to `BB_FEED_STATE`, on a docker volume, so a
rebuild does not erase it. It did once: nine verified feeds silently
became NO COVERAGE on the next deploy because the state file sat in the
image's writable layer (v5.73). Run this after any deploy that reports
NO_COVERAGE with nothing failed — that combination means no feed was
ever tried here, not that any feed broke.
"""
import argparse
import json
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.services import feed_registry as reg            # noqa: E402

UA = "SignalMesh-FeedVerifier/1.0 (+https://signalmesh.dev)"


def _parse_when(text: str):
    if not text:
        return None
    try:
        return parsedate_to_datetime(text)
    except (TypeError, ValueError, IndexError):
        pass
    try:
        cleaned = text.strip().replace("Z", "+00:00")
        return datetime.fromisoformat(cleaned)
    except (TypeError, ValueError):
        return None


def check(feed: dict, th: dict, now: datetime) -> dict:
    url = str(feed.get("url") or "").strip()
    # PER-FEED CADENCE. A wire quiet for two days is broken; a regulator
    # quiet for five days is a Tuesday. The first run failed the SEC, the
    # Fed, the Ethereum Foundation and Bitcoin Core on one shared 48h
    # window, and not one of those feeds was broken.
    th = dict(th)
    th["max_age_hours"] = int(feed.get("max_age_hours") or th["max_age_hours"])
    out = {"source": feed["source"], "url": url, "items": 0,
           "newest_age_h": None, "status": reg.UNVERIFIED, "reason": ""}
    if not url:
        out["status"] = reg.HTTP_ERROR
        out["reason"] = "no URL recorded — nothing to verify"
        return out

    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=th["timeout_seconds"]) as r:
            code, body = r.getcode(), r.read()
    except urllib.error.HTTPError as exc:
        out["status"] = reg.HTTP_ERROR
        out["reason"] = f"HTTP {exc.code} from this box"
        return out
    except Exception as exc:                     # noqa: BLE001
        out["status"] = reg.HTTP_ERROR
        out["reason"] = f"{type(exc).__name__} from this box: {str(exc)[:80]}"
        return out

    if code != 200:
        out["status"] = reg.HTTP_ERROR
        out["reason"] = f"HTTP {code} from this box"
        return out

    try:
        root = ET.fromstring(body)
    except ET.ParseError as exc:
        out["status"] = reg.PARSE_ERROR
        out["reason"] = f"body is not parseable XML: {str(exc)[:80]}"
        return out

    items = root.findall(".//item") or root.findall(
        ".//{http://www.w3.org/2005/Atom}entry")
    out["items"] = len(items)
    if len(items) < th["min_items"]:
        out["status"] = reg.EMPTY
        out["reason"] = (f"{len(items)} item(s), fewer than the "
                         f"{th['min_items']} required")
        return out

    stamps = []
    for it in items:
        for tag in ("pubDate", "published", "updated",
                    "{http://purl.org/dc/elements/1.1/}date",
                    "{http://www.w3.org/2005/Atom}published",
                    "{http://www.w3.org/2005/Atom}updated"):
            el = it.find(tag)
            if el is not None and (el.text or "").strip():
                when = _parse_when(el.text)
                if when is not None:
                    if when.tzinfo is None:
                        when = when.replace(tzinfo=timezone.utc)
                    stamps.append(when)
                    break
    if not stamps:
        out["status"] = reg.NO_TIMESTAMPS
        out["reason"] = ("items carry no parseable publication date — a feed "
                         "without timestamps cannot be aged, and freshness is "
                         "the whole contract")
        return out

    newest = max(stamps)
    age_h = (now - newest).total_seconds() / 3600
    out["newest_age_h"] = round(age_h, 1)
    if age_h > th["max_age_hours"]:
        out["status"] = reg.STALE
        out["reason"] = (f"newest item is {round(age_h)}h old, beyond the "
                         f"{th['max_age_hours']}h limit — the route answers "
                         f"but the publisher has gone quiet here")
        return out

    out["status"] = reg.OK
    out["reason"] = (f"{len(items)} items, newest {round(age_h, 1)}h old, "
                     f"timestamps parse")
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true",
                    help="record results in config/crypto_feeds.yaml and "
                         "enable the feeds that passed")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    now = datetime.now(timezone.utc)
    th = reg.thresholds()
    feeds = reg.all_feeds()
    if not feeds:
        # SAY WHICH. "empty or unreadable" covers a missing file, a
        # broken file and an empty list, and they have different fixes.
        fault = reg._raw().get("fault", "")
        print(f"NOT RUNNABLE: {fault or 'the feed registry has no feeds in it'}")
        if "container image" in fault:
            print("  Rebuild so config/ ships with the code:")
            print("    docker compose up -d --build app")
        return 2

    results = [check(f, th, now) for f in feeds]
    if args.json:
        print(json.dumps(results, indent=2, default=str))
    else:
        print(f"Verifying {len(feeds)} feed(s) FROM THIS BOX "
              f"({now.isoformat(timespec='seconds')})\n")
        for r in results:
            mark = "OK  " if r["status"] == reg.OK else "FAIL"
            print(f"  [{mark}] {r['source']:26} {r['status']:14} {r['reason'][:70]}")
        ok = [r for r in results if r["status"] == reg.OK]
        print(f"\n  {len(ok)} of {len(results)} verified from this box.")
        if not ok:
            print("  NO CRYPTO FEED VERIFIED — the desk will read NO COVERAGE,")
            print("  which is correct: a broken pipe is not a quiet market.")

    if not args.write:
        print("\n(report only — re-run with --write to record and enable)")
        return 0

    # WRITTEN TO THE STATE FILE, NOT THE CANDIDATE LIST. The candidate
    # list is tracked in git; writing results into it meant the box's own
    # verifier output would conflict with the next merge.
    reg.write_state({r["source"]: {
        "verification_status": r["status"],
        "last_verified": now.isoformat(),
        "failure_reason": "" if r["status"] == reg.OK else r["reason"],
        "items": r["items"], "newest_age_h": r["newest_age_h"],
    } for r in results}, now)
    print(f"\nrecorded in {reg.STATE} (per-machine state, not tracked in git)")
    h = reg.health()
    print(f"feed health: {h['healthy']} healthy · {h['failed']} failed · "
          f"{h['unverified']} unverified · coverage {h['coverage']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
