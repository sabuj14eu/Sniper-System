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


# v5.234 — WHOSE PLAN IS IT. Until 25 Nov 2026 `_plan` took the newest signal of ANY sender and the page called
# it "Latest brain plan". The NRTR EAs post several hundred plans a day under system `NQ-EA`, the MT5 EA sensor
# posts under `mt5`, and neither goes through the council — so the "brain plan" was the EA's nearly always
# (Shyam, 25 Nov: "Live brain trading it is not generate signalmash brain. it is come from EA"). One sender's
# fact under another sender's name. The brain's plan is a row the BRAIN mirrored (system `v18`); the newest plan
# of every other sender is shown beside it under its own name, never in its place.
BRAIN_SYSTEM = "v18"
PLAN_STATUSES = ("pending", "approved", "executed")
# "decided by the brain", not "judged by the council": the bot side read its journal on 25 Nov and found dispatch
# modes council_live AND pinetrust_live (the brain's grade path, no council). Which one decided a row is the
# brain's to say per row; this label does not guess it.
SENDER_NAMES = {"v18": "Pine v18 alert — decided by the brain",
                # v5.255 — the bare arm no longer answers for an `mt5` row (two doors share it): `sender_name`
                # reads the row. This entry is what a caller WITHOUT the row gets, and it claims neither door.
                "mt5": "MT5 EA (BSmt5 / BS-MT5) — whose decision it is depends on the row; see its door",
                "NQ-EA": "NRTR EA (NQ-EA) — the EA's own plan, not judged by the council",
                "v7": "v7 bot — its own gates, not the council"}
# The session caller's calls are mirrored by the brain under v18 with ids `SC-…`. The first draft of this release
# printed PAPER beside them, on the strength of the constitution's own line ("session_caller (paper, 3x daily)").
# The box says otherwise (block U2b, 25 Nov): 24 `SC-` signals carry the EXECUTOR's own closed-trade reports. A
# document says what was true when it was written — so the label says whose call it is and claims nothing about
# paper or money.
SESSION_CALLER_PREFIX = "SC-"


# v5.255 (brain-door-v1) — an `mt5` row is named by the door it came through, read from the row itself.
MT5_SENDER_NAMES = {
    "BRAIN": "EA18 on MT5 (BSmt5) — decided by the brain; not a TradingView alert, never counted with the Pine rows",
    "SELF_POSTED": "MT5 EA journal (BS-MT5) — the EA's own record, posted straight to the platform; not decided by the brain",
    "UNKNOWN": "MT5 EA row — door UNKNOWN: neither the brain's mirror keys nor the EA's journal shape",
}
_NO_PAYLOAD = object()


def sender_tag(system: str, signal_id: str = "", raw_payload=None) -> str:
    """Three or four words for a table cell: whose alert a brain row decided. The long form is `sender_name`."""
    from app.services.brain_door import BRAIN, SELF_POSTED, door, is_shadow

    wit = " · shadow witness" if is_shadow(raw_payload) else ""          # v5.256 — witnessed, not decided
    if system == BRAIN_SYSTEM:
        return ("session caller" if str(signal_id or "").startswith(SESSION_CALLER_PREFIX) else "TradingView Pine v18") + wit
    if system == "mt5":
        d = door(system, raw_payload)
        return ("EA18 on MT5 (BSmt5)" + wit) if d == BRAIN else "MT5 EA journal" if d == SELF_POSTED else "MT5 EA · door UNKNOWN"
    return f"sender {system or 'UNKNOWN'}"


def sender_name(system: str, signal_id: str = "", raw_payload=_NO_PAYLOAD) -> str:
    if system == BRAIN_SYSTEM and str(signal_id or "").startswith(SESSION_CALLER_PREFIX):
        return "session caller (id SC-) — decided by the brain; not a Pine alert"
    if system == "mt5" and raw_payload is not _NO_PAYLOAD:
        from app.services.brain_door import door

        return MT5_SENDER_NAMES[door(system, raw_payload)]
    return SENDER_NAMES.get(system, f"sender {system or 'UNKNOWN'} — not the brain")


def _plan(db: Session, symbol: str) -> dict:
    from app.models.trading import Signal

    # v5.255 — the brain's newest row is a `v18` row OR an EA18 row the brain decided (brain-door-v1); the
    # sender is named on it, so an EA18 plan is never read as a TradingView one.
    from app.services.brain_door import newest_brain_signal

    sig = newest_brain_signal(db, symbol, Signal.status.in_(PLAN_STATUSES))
    if sig is None:
        return {"state": "NEVER_POSTED",
                "note": "no brain plan has been mirrored for this symbol (rows of the EAs are not the brain's "
                        "and are shown under their own name)"}
    # A fire time AHEAD of the platform clock is a clock fault, never a young plan: the age is then counted from
    # receipt (signal_integrity.birth — the v5.124 rule of market_facts, shared). A plan heard 30 h ago with a
    # stamp two hours ahead read "-2.0h", LIVE.
    from app.services.signal_integrity import birth, flags

    born, age_h, ahead = birth(sig)
    return {"state": "STALE" if age_h > SIGNAL_TTL_H else "LIVE",
            "clock_ahead_h": ahead, "integrity_flags": flags(sig),
            "signal_id": sig.signal_id, "system": sig.system,
            "direction": sig.direction, "grade": sig.grade or "",
            "entry": sig.entry, "sl": sig.sl, "tp1": sig.tp1, "tp2": sig.tp2,
            "rr": sig.rr, "status": sig.status,
            "age_h": round(age_h, 1), "ttl_h": SIGNAL_TTL_H,
            "fired_at": sig.fired_at, "seen_at": sig.created_at,
            "tf": sig.tf or "",
            "source": f"{sig.system} mirror", "sender": sender_name(sig.system, sig.signal_id, sig.raw_payload),
            "door_rule": "brain-door-v1",
            "note": (f"EXPIRED — {age_h:.0f}h old against a {SIGNAL_TTL_H}h "
                     f"lifecycle; shown as history, never as a current plan"
                     if age_h > SIGNAL_TTL_H else "")}


def _other_plans(db: Session, symbol: str) -> dict:
    """The newest plan of each OTHER sender for this symbol — one row a sender, each under its own name. One
    indexed read a sender; the senders are found among the newest rows of the symbol, so a sender silent for
    longer than those rows is simply not listed (and the note says how far back was read)."""
    from app.models.trading import Signal

    look = 400
    recent = (db.query(Signal.system).filter(Signal.symbol == symbol, Signal.system != BRAIN_SYSTEM,
                                             Signal.status.in_(PLAN_STATUSES))
              .order_by(Signal.created_at.desc()).limit(look).all())
    rows = []
    for system in sorted({r[0] for r in recent}):
        # v5.255 — a row the brain decided is the brain's plan above, never "another sender's" here
        from app.services.brain_door import newest_other_signal

        sig = newest_other_signal(db, symbol, Signal.status.in_(PLAN_STATUSES), system=system)
        if sig is None:
            continue
        from app.services.signal_integrity import birth, flags

        _born, age_h, ahead = birth(sig)
        risk = abs(sig.entry - sig.sl) if sig.entry is not None and sig.sl is not None else None
        reward = abs(sig.tp1 - sig.entry) if sig.entry is not None and sig.tp1 is not None else None
        rows.append({"system": system, "sender": sender_name(system, sig.signal_id, sig.raw_payload),
                     "signal_id": sig.signal_id,
                     "state": "STALE" if age_h > SIGNAL_TTL_H else "LIVE", "direction": sig.direction,
                     "entry": sig.entry, "sl": sig.sl, "tp1": sig.tp1, "tp2": sig.tp2, "rr": sig.rr,
                     # reward to the FIRST target over the risk, from the three prices themselves
                     "rr_tp1": round(reward / risk, 2) if risk and reward is not None else None,
                     "status": sig.status, "tf": sig.tf or "", "age_h": round(age_h, 1), "ttl_h": SIGNAL_TTL_H,
                     "clock_ahead_h": ahead, "integrity_flags": flags(sig)})
    return {"rows": rows, "note": (f"the newest plan of each sender that is NOT the brain, among this symbol's newest "
                                   f"{look} rows — shown beside the brain's plan, never as it")}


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
        "other_plans": _section(_other_plans, db, symbol),
        "position": _section(_position, db, symbol, user_id),
        "outlook": _section(outlook_board, db, symbol),
        "note": ("EYES ONLY — every value above is an existing read model "
                 "rendered beside its source, timestamp and freshness. No "
                 "threshold, no gate, no advice: STALE stays STALE and "
                 "UNKNOWN stays UNKNOWN, and neither becomes a direction."),
    }
