"""📡 NEWS PULL — the headline feeds fetched by the app itself, every 15 min,
so a wiped crontab on the box cannot silence the news (v5.81, INC-0014).

WHY. `push_geonews.py` and `push_cryptonews.py` run from the box crontab
"exactly as the calendar push does" — and INC-0014 wiped that crontab,
so the desk read "0 current · 6 stale" through a weekend of escalation.
The app already runs a background sweeper every minute; a fetch there,
on its own thread with a hard timeout, is not a page render waiting on
somebody else's server (the rule the scripts were written to keep).

WHAT IT DOES. Every PULL_EVERY_MIN it calls the SAME fetchers the scripts
use (no second parser), stores through the SAME `geo_news.store` (one
classifier), and writes a WebhookLog row on the geonews endpoint with
source "app" so every freshness reader sees the pull like a post. The
scripts still work from cron or a timer; a duplicate delivery is a
duplicate (dedupe by URL / same_event) and never a second row.

OFF SWITCH. `BB_NEWS_PULL_IN_APP=false`.
"""
from __future__ import annotations

import logging
import threading
from datetime import datetime, timedelta, timezone

log = logging.getLogger("brotherbot.news_pull")

RULE = "news-pull-v1"
PULL_EVERY_MIN = 15
_lock = threading.Lock()
_state = {"last_started": None, "last_result": None, "running": False}


def geo_fetch_all() -> tuple[list[dict], list[str]]:
    from app.services.geo_news import feeds
    from scripts.push_geonews import fetch

    items, failed = [], []
    for name, url in feeds():
        got, err = fetch(name, url)
        if err:
            failed.append(f"{name}: {err}")
        else:
            items.extend(got)
    return items, failed


def crypto_fetch_all(now: datetime) -> tuple[list[dict], list[str]]:
    from app.services import feed_registry as reg
    from scripts.push_cryptonews import fetch

    items, failed = [], []
    for feed in reg.usable_feeds(now):
        got, err = fetch(feed, reg.thresholds()["timeout_seconds"], now)
        if err:
            failed.append(f"{feed.get('source')}: {err}")
        else:
            items.extend(got)
    return items, failed


def pull_all(db, now: datetime | None = None) -> dict:
    """One pull, synchronous. Returns counts; never raises."""
    from app.models.platform import WebhookLog
    from app.services.geo_news import store

    now = now or datetime.now(timezone.utc)
    out = {"rule": RULE, "as_of": now, "geo_items": 0, "crypto_items": 0, "failed": [], "stored": {}}
    try:
        g_items, g_failed = geo_fetch_all()
        c_items, c_failed = crypto_fetch_all(now)
        out.update(geo_items=len(g_items), crypto_items=len(c_items), failed=g_failed + c_failed)
        items = g_items + c_items
        if items:
            out["stored"] = store(db, items[:400], now=now)
        db.add(WebhookLog(source="app", endpoint="/webhooks/brain/geonews",
                          payload={"rule": RULE, "batch": len(items), "geo": len(g_items),
                                   "crypto": len(c_items), "failed": len(out["failed"]), **out["stored"]}))
        db.commit()
        if not items and out["failed"]:
            log.warning("news pull: every feed failed (%d) — a dead pipe, not a quiet market", len(out["failed"]))
    except Exception as exc:                     # noqa: BLE001 — a log line, never the sweeper down
        db.rollback()
        out["fault"] = f"{type(exc).__name__}: {str(exc)[:160]}"
        log.warning("news pull fault: %s", out["fault"])
    return out


def _run_in_thread():
    from app.database import SessionLocal

    db = SessionLocal()
    try:
        _state["last_result"] = pull_all(db)
    finally:
        db.close()
        with _lock:
            _state["running"] = False


def maybe_pull(now: datetime | None = None, run: bool = True) -> str:
    """Called by the sweeper every minute; pulls on its own thread every
    PULL_EVERY_MIN, never overlapping. Returns what it did."""
    from app.config import get_settings

    if not getattr(get_settings(), "news_pull_in_app", True):
        return "disabled"
    now = now or datetime.now(timezone.utc)
    with _lock:
        if _state["running"]:
            return "running"
        last = _state["last_started"]
        if last is not None and now - last < timedelta(minutes=PULL_EVERY_MIN):
            return "skipped"
        _state["last_started"] = now
        _state["running"] = True
    if run:
        threading.Thread(target=_run_in_thread, name="news-pull", daemon=True).start()
    else:
        with _lock:
            _state["running"] = False
    return "started"


def status() -> dict:
    return {"rule": RULE, "every_min": PULL_EVERY_MIN, **_state}
