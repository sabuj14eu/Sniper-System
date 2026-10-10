"""📰 NEWS STATE — a deterministic, fail-closed calendar reading the bots
may ASK (v5.43). A sensor, never a dispatch.

WHY THIS EXISTS. Shyam asked why the bot does not "understand news". The
answer on both constitutions is the same: no LLM on the live path, and
a calendar that is allowed to say UNKNOWN. v7's own gate (NEWS01) today
has two states and reads a dead feed as clear. This feed gives the bots
a SECOND CALENDAR WITNESS with three states, so their gate can be
"CLEAR only when both calendars say CLEAR". The platform decides
nothing here: the bot's gate reads this as one fact among its own.

THREE STATES, in the bot side's own words (their proposal of 15 Sep):
  CLEAR    a fresh calendar with no HIGH-impact event mapped to this
           symbol inside the window
  BLOCK    a HIGH-impact event mapped to this symbol within the window
           (before or after — post-release minutes are as violent)
  UNKNOWN  the calendar is empty, or its last post is older than the
           maximum age. UNKNOWN blocks exactly like BLOCK (Freshness
           Law: MISSING NEWS ≠ low risk).

EVERY NUMBER CARRIES ITS PROVENANCE (Freshness Law): source, timestamp,
freshness, authority, meaning, expiry. A reading older than EXPIRES_MIN
is not a reading; the bot re-asks.

NOT A GATE. This module changes no platform decision and no threshold;
the planner's own NEWS gate keeps reading `news_lens.symbol_news`.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.models.platform import WebhookLog
from app.models.trading import DEFAULT_SYMBOLS, EconomicEvent
from app.services.market_time import aware

RULE = "news-state-v1"
CLEAR, BLOCK, UNKNOWN = "CLEAR", "BLOCK", "UNKNOWN"
STATES = (CLEAR, BLOCK, UNKNOWN)

WINDOW_MIN = 30                 # minutes either side of a HIGH event
MAJOR_WINDOW_MIN = 45           # … for the major currencies' events
MAJOR_CCY = ("USD", "EUR", "GBP", "JPY", "CHF")
FEED_MAX_AGE_H = 3              # the feed re-posts hourly; older is a dead feed
EXPIRES_MIN = 5                 # a reading older than this is stale — re-ask
NEWS_ENDPOINT = "/webhooks/brain/news"
AUTHORITY = ("sensor — the platform's calendar read; the bot's own gate decides "
             "and may only ever use this to be MORE cautious; never a dispatch")


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def window_for(currency: str | None) -> int:
    return MAJOR_WINDOW_MIN if (currency or "").upper() in MAJOR_CCY else WINDOW_MIN


def calendar_facts(db: Session, now: datetime) -> dict:
    """WHEN the calendar last posted (the fetch clock, not the events'
    clock) and how much lies ahead. UNKNOWN reasons come from here."""
    last = (db.query(WebhookLog).filter(WebhookLog.endpoint == NEWS_ENDPOINT)
            .order_by(WebhookLog.id.desc()).first())
    last_at = aware(last.created_at) if last else None
    # v5.131 — the clock is the FETCH: a receipt that names feed_fetched_at
    # (the pusher re-posted a cached feed after a 429) is aged from that
    # stamp, never from the post, so a cached re-post cannot look fresher
    # than the calendar it carries.
    fetched_at = None
    if last and isinstance(last.payload, dict) and last.payload.get("feed_fetched_at"):
        try:
            fetched_at = aware(datetime.fromisoformat(str(last.payload["feed_fetched_at"]).replace("Z", "+00:00")))
        except (TypeError, ValueError):
            fetched_at = None
    if fetched_at is not None and last_at is not None and fetched_at < last_at:
        last_at = fetched_at
    age_min = round((now - last_at).total_seconds() / 60) if last_at else None
    ahead = (db.query(EconomicEvent)
             .filter(EconomicEvent.event_time >= now,
                     EconomicEvent.event_time <= now + timedelta(hours=24)).all())
    total = db.query(EconomicEvent).count()
    return {"last_post_at": last_at, "age_min": age_min, "max_age_min": FEED_MAX_AGE_H * 60,
            "events_24h_ahead": len(ahead),
            "high_24h_ahead": sum(1 for e in ahead if (e.impact or "").lower() == "high"),
            "rows_total": total, "fetched_at": fetched_at,
            "source": f"POST {NEWS_ENDPOINT} (bot-side hourly fetch)"}


def _event_dict(e: EconomicEvent, now: datetime) -> dict:
    ts = aware(e.event_time)
    return {"title": e.title, "impact": e.impact, "currency": e.currency,
            "event_time": ts, "minutes_to": round((ts - now).total_seconds() / 60),
            "window_min": window_for(e.currency), "affected_symbols": list(e.affected_symbols or [])}


def news_state(db: Session, symbol: str, now: datetime | None = None) -> dict:
    """Never raises; same keys in every branch."""
    now = aware(now) if now else _utcnow()
    symbol = (symbol or "").upper()
    base = {"rule": RULE, "symbol": symbol, "state": UNKNOWN, "reason": "",
            "as_of": now, "expires_at": now + timedelta(minutes=EXPIRES_MIN),
            "expires_min": EXPIRES_MIN, "event": None, "next_high": None,
            "window_rule": f"{WINDOW_MIN} min either side of a HIGH event mapped to the symbol; "
                           f"{MAJOR_WINDOW_MIN} min for {', '.join(MAJOR_CCY)} events",
            "authority": AUTHORITY, "calendar": {}, "fault": ""}
    try:
        cal = calendar_facts(db, now)
        base["calendar"] = cal
        if cal["rows_total"] == 0:
            base["reason"] = "calendar is EMPTY — no rows proves nothing about the world"
            return base
        if cal["last_post_at"] is None:
            base["reason"] = ("no calendar post has ever been logged — the fetch clock is unknown, "
                              "so the rows may be leftovers")
            return base
        if cal["age_min"] > cal["max_age_min"]:
            base["reason"] = (f"calendar last posted {cal['age_min']} min ago, older than the "
                              f"{cal['max_age_min']} min maximum — a dead feed reads UNKNOWN, never CLEAR")
            return base
        widest = max(WINDOW_MIN, MAJOR_WINDOW_MIN)
        rows = (db.query(EconomicEvent)
                .filter(EconomicEvent.impact == "high",
                        EconomicEvent.event_time >= now - timedelta(minutes=widest),
                        EconomicEvent.event_time <= now + timedelta(hours=24))
                .order_by(EconomicEvent.event_time.asc()).all())
        mine = [e for e in rows if symbol in (e.affected_symbols or [])]
        for e in mine:
            d = _event_dict(e, now)
            if abs(d["minutes_to"]) <= d["window_min"]:
                base.update(state=BLOCK, event=d,
                            reason=(f"HIGH {e.title[:60]} ({e.currency}) "
                                    f"{'in' if d['minutes_to'] >= 0 else 'released'} "
                                    f"{abs(d['minutes_to'])} min — inside the {d['window_min']} min window"))
                return base
        nxt = next((e for e in mine if aware(e.event_time) >= now), None)
        base["next_high"] = _event_dict(nxt, now) if nxt else None
        base.update(state=CLEAR,
                    reason=(f"next HIGH mapped to {symbol}: {nxt.title[:60]} in "
                            f"{base['next_high']['minutes_to']} min — outside the window" if nxt else
                            f"no HIGH event mapped to {symbol} in the next 24h "
                            f"(calendar fresh: posted {cal['age_min']} min ago, "
                            f"{cal['high_24h_ahead']} HIGH events ahead on any symbol)"))
        return base
    except Exception as exc:                    # noqa: BLE001 — a state, never a crash
        base["reason"] = "fault while reading the calendar — UNKNOWN"
        base["fault"] = f"{type(exc).__name__}: {str(exc)[:140]}"
        return base


def board(db: Session, symbols=None, now: datetime | None = None) -> dict:
    now = aware(now) if now else _utcnow()
    syms = [s.upper() for s in (symbols or DEFAULT_SYMBOLS)]
    rows = [news_state(db, s, now) for s in syms]
    return {"rule": RULE, "as_of": now, "calendar": calendar_facts(db, now), "rows": rows,
            "counts": {st: sum(1 for r in rows if r["state"] == st) for st in STATES},
            "authority": AUTHORITY, "window_rule": rows[0]["window_rule"] if rows else ""}


def as_json(state: dict) -> dict:
    """ISO timestamps for the wire; nothing else changes."""
    def conv(v):
        if isinstance(v, datetime):
            return v.isoformat()
        if isinstance(v, dict):
            return {k: conv(x) for k, x in v.items()}
        if isinstance(v, list):
            return [conv(x) for x in v]
        return v
    return conv(state)
