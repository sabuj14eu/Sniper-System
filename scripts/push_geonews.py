#!/usr/bin/env python3
"""🌍 Fetch geopolitical headlines and post them to the platform.

Runs on the box from cron, exactly as the calendar push does:

    */15 * * * * cd /srv/brotherbot && .venv/bin/python scripts/push_geonews.py >> /var/log/geonews.log 2>&1

WHY A SCRIPT AND NOT THE APP. The app serves pages; a page render must
never wait on somebody else's web server. The same reason the calendar is
pushed rather than pulled.

WHAT IT WILL NOT DO. It reads a FIXED list of publishers (geo_news.feeds,
overridable with BB_GEO_FEEDS) and posts what they said. It follows no
link, fetches no article body, and sends nothing but headline, source, URL
and timestamp. It classifies nothing — that is the platform's job, so the
rules live in one place and are testable.

IT REPORTS WHAT EACH FEED DID. A feed that failed is named with its error;
a run where every feed failed exits non-zero. A silent fetcher is how a
dead feed looks exactly like a quiet world, and that failure is the whole
reason this exists.
"""
from __future__ import annotations

import os
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

import httpx

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.services.geo_news import feeds  # noqa: E402

TIMEOUT = 20.0
PER_FEED = 25
UA = "brotherbot-geonews/1 (+platform ingest; headlines only)"


def _text(node, *names) -> str:
    for n in names:
        el = node.find(n)
        if el is not None and (el.text or "").strip():
            return el.text.strip()
    return ""


def _when(raw: str) -> str:
    """RSS dates arrive in several shapes. Unparseable → empty, and the
    platform stamps it with now rather than inventing a publication time."""
    if not raw:
        return ""
    try:
        return parsedate_to_datetime(raw).astimezone(timezone.utc).isoformat()
    except (TypeError, ValueError):
        pass
    try:
        return datetime.fromisoformat(raw.replace("Z", "+00:00")).astimezone(
            timezone.utc).isoformat()
    except ValueError:
        return ""


def fetch(name: str, url: str) -> tuple[list[dict], str]:
    try:
        r = httpx.get(url, timeout=TIMEOUT, follow_redirects=True,
                      headers={"user-agent": UA, "accept": "application/rss+xml,application/xml,text/xml"})
        if r.status_code != 200:
            return [], f"HTTP {r.status_code}"
        root = ET.fromstring(r.content)
    except ET.ParseError as exc:
        return [], f"not XML ({str(exc)[:60]})"
    except httpx.HTTPError as exc:
        return [], type(exc).__name__

    items = root.findall(".//item") or root.findall(
        ".//{http://www.w3.org/2005/Atom}entry")
    out = []
    for it in items[:PER_FEED]:
        title = _text(it, "title", "{http://www.w3.org/2005/Atom}title")
        link = _text(it, "link", "guid")
        if not link:
            el = it.find("{http://www.w3.org/2005/Atom}link")
            link = el.get("href", "") if el is not None else ""
        if not title:
            continue
        out.append({"headline": title, "source": name, "url": link,
                    "published_at": _when(_text(
                        it, "pubDate", "published",
                        "{http://www.w3.org/2005/Atom}published",
                        "{http://www.w3.org/2005/Atom}updated"))})
    return out, ""


# This script ships INSIDE the platform's own image (Dockerfile COPYs
# scripts/), so when nothing says otherwise it posts to the app beside it.
# The brain-side calendar push needs PLATFORM_WEBHOOK_URL because it runs on
# a different box; this one does not, and demanding it would make the cron
# line carry an address for a service running in the same container.
DEFAULT_TARGET = "http://localhost:8000"


def main() -> int:
    target = os.environ.get("PLATFORM_WEBHOOK_URL", "").strip() or DEFAULT_TARGET
    secret = os.environ.get("BB_BRAIN_WEBHOOK_SECRET", "").strip()
    if not secret:
        # The secret has no safe default. Without it the post is rejected,
        # and guessing one would be worse than stopping.
        print("REFUSED: BB_BRAIN_WEBHOOK_SECRET unset", file=sys.stderr)
        return 2
    base = target.split("/webhooks/")[0].rstrip("/")
    print(f"posting to {base}")

    items, report, ok_feeds = [], [], 0
    for name, url in feeds():
        got, err = fetch(name, url)
        if err:
            report.append(f"  {name}: FAILED — {err}")
            continue
        ok_feeds += 1
        items.extend(got)
        report.append(f"  {name}: {len(got)} headlines")

    print(f"{datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC · "
          f"{ok_feeds}/{len(feeds())} feeds answered, {len(items)} headlines")
    print("\n".join(report))
    if not ok_feeds:
        # Every feed failed. Loud and non-zero: a silent fetcher makes a
        # dead feed look exactly like a quiet world.
        print("ALL FEEDS FAILED — nothing posted", file=sys.stderr)
        return 1
    if not items:
        print("no headlines to post")
        return 0

    try:
        r = httpx.post(f"{base}/webhooks/brain/geonews", json={"items": items},
                       headers={"X-Brain-Secret": secret, "user-agent": UA},
                       timeout=TIMEOUT)
        print(f"posted → HTTP {r.status_code} {r.text[:200]}")
        return 0 if r.status_code == 200 else 1
    except httpx.HTTPError as exc:
        print(f"POST failed: {type(exc).__name__}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
