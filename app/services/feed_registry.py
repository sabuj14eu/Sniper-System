"""📡 FEED REGISTRY — which routes exist, and which were verified (v5.68).

`config/crypto_feeds.yaml` holds the feeds. **This module names no URL**
and a test asserts it: adding a feed is an edit to the data file and a
verification run, never a change to Python.

A TIER IS NOT A FEED. `crypto_sources.yaml` rates a publisher when an
item arrives from it; this file is where items come from. Reuters is
TIER 3 with no route: a rating does not provide one.

**A FEED IS DISABLED UNTIL THE BOX SAYS OTHERWISE.** `verify_feeds.py`
runs in production and writes the result back. The session that wrote
this registry could not reach a single one of those hosts — including
the BBC feed that works in production — which is exactly why a URL that
works on a laptop proves nothing.

FEED HEALTH IS VISIBLE, AND THAT IS THE WHOLE OPERATIONAL POINT. If
every crypto feed dies the desk must say **NO COVERAGE**, never
"BTC: NEUTRAL". A broken pipe and a quiet market produce the same empty
table, and only one of them is news.
"""
from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path

import yaml

RULE = "feed-registry-v1"
_ROOT = Path(__file__).resolve().parents[2]
CONFIG = _ROOT / "config" / "crypto_feeds.yaml"
# ── CONFIGURATION IS WHAT WE INTEND; STATE IS WHAT A MACHINE FOUND ────
# Verification outcomes are per-box runtime state and live here,
# gitignored. The first version wrote them back into the TRACKED
# candidate list, so the next `git merge` on the box would have
# conflicted with its own verifier's output. They are different kinds of
# fact and only one of them is anybody else's business.
STATE = Path(os.environ.get("BB_FEED_STATE", _ROOT / "config" / "feed_state.yaml"))

UNVERIFIED, OK = "UNVERIFIED", "OK"
HTTP_ERROR, PARSE_ERROR = "HTTP_ERROR", "PARSE_ERROR"
EMPTY, STALE, NO_TIMESTAMPS = "EMPTY", "STALE", "NO_TIMESTAMPS"
STATUSES = (UNVERIFIED, OK, HTTP_ERROR, PARSE_ERROR, EMPTY, STALE, NO_TIMESTAMPS)

# A verification older than this is not a verification any more. Feeds
# rot: a route that answered last month may 404 today, and an `OK` with
# no date behind it is the "health endpoints lie" failure (Iron Rule 5).
VERIFICATION_MAX_AGE_DAYS = 30


@lru_cache(maxsize=1)
def _raw() -> dict:
    try:
        return yaml.safe_load(CONFIG.read_text()) or {}
    except FileNotFoundError:
        return {"fault": f"feed registry not found at {CONFIG} — it is "
                         f"probably missing from the container image",
                "feeds": [], "verify": {}}
    except Exception as exc:                     # noqa: BLE001 — state, not crash
        return {"fault": f"feed registry unreadable: {type(exc).__name__}",
                "feeds": [], "verify": {}}


@lru_cache(maxsize=1)
def _state() -> dict:
    """{source: {verification_status, last_verified, failure_reason}}."""
    try:
        return (yaml.safe_load(STATE.read_text()) or {}).get("feeds") or {}
    except FileNotFoundError:
        return {}
    except Exception:                            # noqa: BLE001 — state, not crash
        return {}


def state_fault() -> str:
    if not STATE.exists():
        return (f"no verification state at {STATE} — no feed has been "
                f"verified on this machine yet. Run "
                f"scripts/verify_feeds.py --write")
    return ""


def write_state(results: dict, now: datetime) -> None:
    """Record what THIS machine found. Called only by the verifier."""
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(yaml.safe_dump(
        {"written_at": now.isoformat(), "feeds": results},
        sort_keys=False, width=100, allow_unicode=True))
    reload()


def reload() -> None:
    """Drop the caches — used by the verifier after it writes."""
    _raw.cache_clear()
    _state.cache_clear()


def thresholds() -> dict:
    v = _raw().get("verify") or {}
    return {"max_age_hours": int(v.get("max_age_hours", 48)),
            "min_items": int(v.get("min_items", 3)),
            "timeout_seconds": int(v.get("timeout_seconds", 20))}


def all_feeds() -> list[dict]:
    """Candidates, each merged with whatever this machine found."""
    st = _state()
    out = []
    for f in (_raw().get("feeds") or []):
        row = dict(f)
        found = st.get(row.get("source")) or {}
        row["verification_status"] = found.get("verification_status", UNVERIFIED)
        row["last_verified"] = found.get("last_verified")
        row["failure_reason"] = found.get("failure_reason", "")
        # A feed is never enabled by configuration. It is usable only
        # because a run on THIS machine said so.
        row["enabled"] = row["verification_status"] == OK and not row.get("disabled")
        row["max_age_hours"] = int(row.get("max_age_hours")
                                   or thresholds()["max_age_hours"])
        out.append(row)
    return out


def _verification_age_days(feed: dict, now: datetime) -> float | None:
    stamp = feed.get("last_verified")
    if not stamp:
        return None
    try:
        return (now - datetime.fromisoformat(str(stamp))).total_seconds() / 86400
    except (TypeError, ValueError):
        return None


def usable_feeds(now: datetime | None = None) -> list[dict]:
    """Feeds that may actually be fetched.

    THREE CONDITIONS, ALL REQUIRED: enabled, verified OK, and verified
    RECENTLY. An `enabled: true` with a stale verification is a claim
    nobody has checked this month, and this repository's fifth rule is
    that health endpoints lie.
    """
    now = now or datetime.now(timezone.utc)
    out = []
    for f in all_feeds():
        if not f.get("enabled") or f.get("verification_status") != OK:
            continue
        if not str(f.get("url") or "").strip():
            continue
        age = _verification_age_days(f, now)
        if age is None or age > VERIFICATION_MAX_AGE_DAYS:
            continue
        out.append(f)
    return out


def health(now: datetime | None = None) -> dict:
    """What the desk renders when it asks whether crypto news can arrive.

    NO COVERAGE AND NO NEWS ARE DIFFERENT STATES. `usable == 0` means
    nothing can arrive; it must never be rendered as a quiet market.
    """
    now = now or datetime.now(timezone.utc)
    feeds = all_feeds()
    usable = usable_feeds(now)
    failed = [f for f in feeds
              if f.get("verification_status") not in (OK, UNVERIFIED)]
    unverified = [f for f in feeds if f.get("verification_status") == UNVERIFIED]
    stale_verification = [
        f for f in feeds
        if f.get("verification_status") == OK and f.get("enabled")
        and (_verification_age_days(f, now) or 1e9) > VERIFICATION_MAX_AGE_DAYS]

    return {
        "rule": RULE, "as_of": now,
        "total": len(feeds),
        "healthy": len(usable),
        "failed": len(failed),
        "unverified": len(unverified),
        "stale_verification": len(stale_verification),
        "healthy_sources": sorted(f["source"] for f in usable),
        "failed_sources": sorted(
            f"{f['source']} ({f.get('verification_status')})" for f in failed),
        "unverified_sources": sorted(f["source"] for f in unverified),
        # THE STATE THE DESK BRANCHES ON.
        "coverage": "NO_COVERAGE" if not usable else "COVERED",
        "note": ("no crypto feed is verified and enabled, so no crypto news "
                 "can arrive. This is NO COVERAGE — a broken pipe, not a "
                 "quiet market, and never NEUTRAL evidence."
                 if not usable else
                 f"{len(usable)} verified feed(s) may deliver crypto news"),
        "fault": _raw().get("fault", "") or state_fault(),
    }


def scopes(symbol: str, now: datetime | None = None) -> list[dict]:
    """Usable feeds whose publisher covers this asset.

    SCOPE IS ABOUT THE PUBLISHER, NEVER THE ARTICLE. A feed scoped
    ALL_CRYPTO says the outlet writes about crypto; it says nothing
    about what any one article is for. Asset relevance is decided
    downstream by the classifier, which is the only thing that can tell
    a Bitcoin-ETF piece from a Chainlink one — and the only reason a
    broad feed cannot make an article LINK DIRECT.
    """
    symbol = (symbol or "").upper()
    return [f for f in usable_feeds(now)
            if symbol in (f.get("asset_scope") or [])
            or "ALL_CRYPTO" in (f.get("asset_scope") or [])]
