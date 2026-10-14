"""👁 LIVE TRADING BRAIN — one page per symbol (v5.00, milestone Part 2).

EYES ONLY. This module assembles read models that already exist and adds
NO intelligence: no thresholds, no gates, no advice, no new number. If a
value is not already computed and stored somewhere else, it does not
appear here.

Every field carries SOURCE → TIMESTAMP → FRESHNESS, and the three
honest absences are rendered as themselves:
  LIVE          the value is current on its own clock
  STALE         it exists and is too old to use (Freshness Law)
  NEVER_POSTED  nobody has ever sent one — not the same as stale
UNKNOWN and STALE never become a direction, here or anywhere.

FAULT-not-raise: a section that cannot be computed says so; the page
must never go blank, because an absent panel is indistinguishable from
a broken one (the v4.33 lesson).
"""
from __future__ import annotations

import logging
from datetime import timedelta

from sqlalchemy.orm import Session

from app.models.user import utcnow
from app.services.market_time import aware

log = logging.getLogger("brotherbot.brain_view")

SIGNAL_TTL_H = 12          # the same lifecycle every other page enforces


def _section(fn, *a, **kw):
    """Never let one dead section blank the page."""
    try:
        return fn(*a, **kw)
    except Exception as exc:                     # noqa: BLE001
        log.exception("brain_view section failed")
        return {"fault": f"{type(exc).__name__}: {str(exc)[:160]}"}


def _price(db: Session, symbol: str) -> dict:
    from app.services.scanner import build_snapshot

    snap = build_snapshot(db, symbol, "15m")
    return {"last_close": snap.get("last_close"),
            "fresh": bool(snap.get("candle_fresh")),
            "age_min": snap.get("candle_age_min"),
            "structure": snap.get("structure"),
            "atr": snap.get("atr"),
            "source": "platform's own stored CLOSED 15m candles",
            "state": "LIVE" if snap.get("candle_fresh") else "STALE"}


def _bias(db: Session, symbol: str) -> dict:
    from app.models.trading import MarketBias
    from app.routers.webhooks import NEVER_POSTED
    from app.services.market_facts import bias_authority
    from app.services.scanner import bias_freshness

    row = db.query(MarketBias).filter_by(symbol=symbol).first()
    if row is None:
        return {"state": "NEVER_POSTED", "source": "brain push_bias (no row)",
                "note": "no bias row exists for this symbol"}
    # v4.99's sentinel: a row created by a spread-only push has never
    # carried an opinion, and that is a different fact from "stale".
    if row.updated_at is not None and aware(row.updated_at) <= NEVER_POSTED + timedelta(days=1):
        return {"state": "NEVER_POSTED", "source": "brain push_bias (spread only)",
                "note": "row exists for its spread only — no bias has ever "
                        "been posted for this symbol"}
    valid, stale_h = bias_freshness(row, symbol)
    return {"state": "LIVE" if valid else "STALE",
            "trend": row.trend, "strength": row.trend_strength,
            "confidence": row.confidence,
            "council": row.council_decision or "",
            "council_as_of": row.council_as_of,
            "stale_h": stale_h, "as_of": row.updated_at,
            "source": bias_authority(row.source),
            "note": ("INVALID, not neutral — a stale bias is never a "
                     "direction" if not valid else "")}


def _plan(db: Session, symbol: str) -> dict:
    from app.models.trading import Signal

    sig = (db.query(Signal)
           .filter(Signal.symbol == symbol,
                   Signal.status.in_(("pending", "approved", "executed")))
           .order_by(Signal.created_at.desc()).first())
    if sig is None:
        return {"state": "NEVER_POSTED",
                "note": "no brain plan has been mirrored for this symbol"}
    born = aware(sig.fired_at or sig.created_at)
    age_h = (utcnow() - born).total_seconds() / 3600
    return {"state": "STALE" if age_h > SIGNAL_TTL_H else "LIVE",
            "signal_id": sig.signal_id, "system": sig.system,
            "direction": sig.direction, "grade": sig.grade or "",
            "entry": sig.entry, "sl": sig.sl, "tp1": sig.tp1, "tp2": sig.tp2,
            "rr": sig.rr, "status": sig.status,
            "age_h": round(age_h, 1), "ttl_h": SIGNAL_TTL_H,
            "fired_at": sig.fired_at, "seen_at": sig.created_at,
            "tf": sig.tf or "",
            "source": f"{sig.system} mirror",
            "note": (f"EXPIRED — {age_h:.0f}h old against a {SIGNAL_TTL_H}h "
                     f"lifecycle; shown as history, never as a current plan"
                     if age_h > SIGNAL_TTL_H else "")}


def _position(db: Session, symbol: str, user_id: int | None) -> dict:
    from app.models.trading import Trade

    if not user_id:
        return {"state": "NONE", "note": "no user context"}
    t = (db.query(Trade)
         .filter_by(user_id=user_id, symbol=symbol, status="open")
         .order_by(Trade.open_time.desc()).first())
    if t is None:
        return {"state": "NONE",
                "note": "no open broker position — the panel never invents one"}
    price = _price(db, symbol).get("last_close")
    dist = None
    if price is not None and t.tp is not None:
        dist = round(abs(t.tp - price), 5)
    return {"state": "OPEN", "ticket": t.ticket, "side": t.direction,
            "entry": t.entry_price, "sl": t.sl, "tp": t.tp,
            "lots": t.lots, "opened": t.open_time, "price_now": price,
            "to_tp": dist, "source": "MT5 heartbeat mirror",
            "note": "execution truth — the broker's, not this desk's"}


def _no_trend(db: Session, symbol: str) -> dict:
    """The honest answer when no context reader was supplied."""
    return {"authority": "CONTEXT ONLY", "tfs": [],
            "fault": "no context reader supplied by the display layer"}


def brain_view(db: Session, symbol: str, user_id: int | None = None,
               trend=None) -> dict:
    """Everything the platform KNOWS about one symbol, each fact beside
    its own clock. No verdict is computed here — by design.

    `trend` is the MTF context READER, handed in by the router rather
    than imported here. That is not ceremony: the context module carries
    a standing guard that NOTHING under app/services may name it, so
    context can never quietly become a gate inside an engine. This
    module is display, but it lives among the engines — so the display
    layer passes the reader down, and the guard keeps its teeth. (The
    guard greps file text, which is why the module is not named here
    even in prose: an exception written for a good reason is still an
    exception, and the next one arrives citing this one.)
    """
    from app.services.outlook import board as outlook_board
    from app.services.market_time import current_session

    return {
        "rule": "brain-view-v1", "symbol": symbol, "as_of": utcnow(),
        "session": current_session(),
        "price": _section(_price, db, symbol),
        "bias": _section(_bias, db, symbol),
        "trend": _section(trend or _no_trend, db, symbol),
        "plan": _section(_plan, db, symbol),
        "position": _section(_position, db, symbol, user_id),
        "outlook": _section(outlook_board, db, symbol),
        "note": ("EYES ONLY — every value above is an existing read model "
                 "rendered beside its source, timestamp and freshness. No "
                 "threshold, no gate, no advice: STALE stays STALE and "
                 "UNKNOWN stays UNKNOWN, and neither becomes a direction."),
    }
