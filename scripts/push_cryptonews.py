#!/usr/bin/env python3
"""Fetch crypto news from VERIFIED feeds and post it to the platform.

    docker compose exec -T app python scripts/push_cryptonews.py

**IT FETCHES ONLY WHAT THE BOX VERIFIED.** `feed_registry.usable_feeds`
requires enabled + status OK + a verification newer than 30 days, so a
route nobody has checked this month is not fetched at all. Run
`scripts/verify_feeds.py --write` first; with nothing verified this exits
non-zero and says so, because a fetcher that reports success on zero
feeds is how a dead pipe becomes "no news".

IT CLASSIFIES NOTHING. Headlines go to the existing ingest and the one
classifier decides event type, asset relevance, mechanism and polarity.
A second parser here would be a second answer — and it is the only thing
that can tell a Bitcoin-ETF piece from a Chainlink one, which is why a
feed scoped ALL_CRYPTO can never make an article LINK DIRECT.

A RUN WHERE EVERY FEED FAILED EXITS NON-ZERO. A silent fetcher makes a
dead feed look exactly like a quiet world.
"""
import os
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.services import feed_registry as reg            # noqa: E402

UA = "SignalMesh-CryptoNews/1.0 (+https://signalmesh.dev)"
DEFAULT_TARGET = "http://localhost:8000"
MAX_PER_FEED = 25


def _when(text: str, fallback: datetime) -> datetime:
    for parse in (parsedate_to_datetime,
                  lambda t: datetime.fromisoformat(t.strip().replace("Z", "+00:00"))):
        try:
            when = parse(text)
            if when is not None:
                return when if when.tzinfo else when.replace(tzinfo=timezone.utc)
        except (TypeError, ValueError, IndexError):
            continue
    return fallback


def _text(node, *tags) -> str:
    for tag in tags:
        el = node.find(tag)
        if el is not None:
            if (el.text or "").strip():
                return el.text.strip()
            href = el.get("href")
            if href:
                return href.strip()
    return ""


def fetch(feed: dict, timeout: int, now: datetime) -> tuple[list[dict], str]:
    """(items, error). A MALFORMED ITEM IS SKIPPED, NOT FATAL — one bad
    entry must not cost the other twenty-four in the same feed."""
    try:
        req = urllib.request.Request(feed["url"], headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            root = ET.fromstring(r.read())
    except Exception as exc:                     # noqa: BLE001
        return [], f"{type(exc).__name__}: {str(exc)[:90]}"

    atom = "{http://www.w3.org/2005/Atom}"
    nodes = root.findall(".//item") or root.findall(f".//{atom}entry")
    out = []
    for node in nodes[:MAX_PER_FEED]:
        try:
            headline = _text(node, "title", f"{atom}title")
            if not headline:
                continue
            out.append({
                "headline": headline[:300],
                "source": feed["source"],
                "url": _text(node, "link", "guid", f"{atom}link"),
                "published_at": _when(
                    _text(node, "pubDate", "published", "updated",
                          f"{atom}published", f"{atom}updated"), now).isoformat(),
            })
        except Exception:                        # noqa: BLE001 — skip the item
            continue
    return out, ""


def main() -> int:
    secret = os.environ.get("BB_BRAIN_WEBHOOK_SECRET", "").strip()
    if not secret:
        print("REFUSING: BB_BRAIN_WEBHOOK_SECRET is not set.")
        return 2

    now = datetime.now(timezone.utc)
    feeds = reg.usable_feeds(now)
    health = reg.health(now)
    if not feeds:
        print(f"NOT RUNNABLE: {health['note']}")
        print(f"  registry: {health['total']} feed(s) · {health['failed']} failed "
              f"· {health['unverified']} unverified")
        print("  Verify them from THIS box first:")
        print("    docker compose exec -T app python scripts/verify_feeds.py --write")
        return 2

    target = os.environ.get("BB_PUSH_TARGET", DEFAULT_TARGET).rstrip("/")
    items, failures = [], []
    for feed in feeds:
        got, err = fetch(feed, reg.thresholds()["timeout_seconds"], now)
        if err:
            failures.append(f"{feed['source']}: {err}")
        else:
            print(f"  {feed['source']:26} {len(got):3} item(s)")
            items.extend(got)

    if failures:
        for f in failures:
            print(f"  FAILED {f}")
    if not items:
        print(f"NO ITEMS from {len(feeds)} verified feed(s) — every one failed. "
              f"This is a dead pipe, not a quiet market.")
        return 1

    import json
    body = json.dumps({"items": items}).encode()
    req = urllib.request.Request(f"{target}/webhooks/brain/geonews", data=body,
                                 headers={"Content-Type": "application/json",
                                          "X-Brain-Secret": secret})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            print(f"posted {len(items)} item(s) -> {r.read().decode()[:200]}")
    except Exception as exc:                     # noqa: BLE001
        print(f"POST FAILED: {type(exc).__name__}: {str(exc)[:120]}")
        return 1

    print(f"feeds: {len(feeds)} verified · {len(failures)} failed this run")
    return 1 if len(failures) == len(feeds) else 0


if __name__ == "__main__":
    raise SystemExit(main())
