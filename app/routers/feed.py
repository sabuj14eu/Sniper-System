"""SIGNAL FEED (v5.186) — one page, every verdict the arms mirrored, newest first, in the words the
Telegram line uses: who sent it (the sensor), through which door (the route), the asset, grade, tf,
entry / SL / TP, and what the arm decided (status · gate · reason).

READ-ONLY by the constitution: the platform renders what v7 and the brain SAID; it computes no level,
clears no switch, widens no limit and reaches no executor (Iron Rule 1). Every absent field renders
UNKNOWN, never a default (Freshness Law). Shyam's ask, 2026-10-24: "where can I see the list — make it
one page".
"""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import current_user
from app.models.trading import DecisionEvent
from app.models.user import User, utcnow
from app.templating import templates

router = APIRouter(tags=["feed"])

ARMS = ("v7", "v18", "mt5")
# The sender, in the words v7's own Telegram line uses (bot.py TG_SENDER) — never invented here.
SENDER_WORDS = {
    "BSV18": "Pine (TradingView) BSv18", "BSV17": "Pine (TradingView) BSv17",
    "BSMT5": "MT5 sensor EA (BSmt5)", "BS-MT5": "MT5 twin EA (BS-MT5)",
    "AUTOLIVE": "v7 auto-live engine (no Pine)", "V18": "v18 brain (council)", "NQ-EA": "NRTR EA",
}
DOOR_WORDS = {
    "pine_mirror": "nginx mirror of the Pine alert",
    "council_forward": "brain council APPROVED, forwarded",
    "independent_bot": "v7 found it itself, no alert",
    # v5.256 — a v18 row is the brain's decision; WHICH path decided (council, grade path, manage, a gate) is the
    # row's own `decision_path`, printed beside it. The door word no longer says "council" for all of them.
    "council": "decided by the brain",
    "no door": "EA journal posted straight to the platform",
    "brain": "decided by the brain (its mirror row) — an EA18 alert, not a TradingView one",
}
STANCE_TONE = {"TRADE": "emerald", "WAIT": "amber", "REJECT": "rose", "ERROR": "rose"}


def _num(v):
    try:
        return float(v) if v not in (None, "") else None
    except (TypeError, ValueError):
        return None


def _aware(dt):
    if dt is None:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def card(e: DecisionEvent, now: datetime) -> dict:
    """One verdict row -> the fields the page shows. Only facts the row carries."""
    p = e.raw_payload if isinstance(e.raw_payload, dict) else {}
    # v5.256 — `sender_system`: the sender's own word on the brain's closed-trade rows, whose `system` is fixed "v18"
    sensor = (p.get("sender_system") or p.get("sensor_system") or p.get("pine_system")
              or (p.get("system") if e.system != "v7" else None))
    door = p.get("route") or p.get("council_route") or ("council" if e.system == "v18" else None)
    if not door and e.system == "mt5":
        # v5.255 (brain-door-v1) — two doors share the arm: the brain's mirror of an EA18 alert, and the twin
        # EA's own journal line. Read from the row; a row that is neither shape says so.
        from app.services.brain_door import BRAIN, SELF_POSTED, door as _door

        d = _door(e.system, p)
        door = "brain" if d == BRAIN else "no door" if d == SELF_POSTED else None
    from app.services import brain_door as _bd

    path, shadow = _bd.decision_path(p), _bd.is_shadow(p)
    stance = p.get("stance") or ("TRADE" if e.status in ("accepted", "executed", "approved") else None)
    ts = _aware(e.event_time or e.created_at)
    age_min = int((now - ts).total_seconds() // 60) if ts else None
    return {
        "id": e.id, "arm": e.system, "symbol": e.symbol or "UNKNOWN",
        "direction": (e.direction or p.get("direction") or p.get("signal") or "UNKNOWN").upper(),
        "tf": e.tf or p.get("tf") or "?",
        "status": e.status or "UNKNOWN", "stance": stance or "UNKNOWN",
        "gate": p.get("gate") or "UNKNOWN",
        "reason": e.reason or p.get("reason") or p.get("gate_detail") or "",
        "sensor": sensor or "UNKNOWN",
        "sensor_words": SENDER_WORDS.get(str(sensor or "").upper(), sensor or "UNKNOWN"),
        "door": door or "UNKNOWN",
        "door_words": DOOR_WORDS.get(str(door or ""), "unregistered door" if door else "UNKNOWN"),
        # the brain's own word, verbatim; None = the row carries none (older than the key, or not the brain's)
        "decision_path": path, "shadow": shadow, "shadow_words": _bd.SHADOW_WORDS if shadow else "",
        "grade": p.get("grade") or "—",
        "entry": _num(p.get("entry")), "sl": _num(p.get("sl")),
        "tp": _num(p.get("tp") if p.get("tp") not in (None, "") else p.get("tp1")), "rr": _num(p.get("rr")),
        "signal_id": p.get("signal_id") or e.signal_ref or "?",
        "decision_id": p.get("council_decision_id") or p.get("decision_id") or p.get("independent_decision_id"),
        "executed": bool(p.get("executed")) or e.status in ("accepted", "executed"),
        "order_id": p.get("order_id"), "stage": p.get("stage"), "executor_http": p.get("executor_http"),
        "ts": ts, "age_min": age_min,
        # A NEGATIVE age is a clock fault, not a future event: the sender stamped broker time as UTC
        # (the twin EA's fired_at is TimeTradeServer, +2h/+3h). Said in words, never hidden (clock law).
        "clock_ahead_min": (-age_min if age_min is not None and age_min < 0 else None),
        "tone": STANCE_TONE.get(stance or "", "slate"),
    }


@router.get("/feed")
def signal_feed(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user),
                arm: str = "all", symbol: str = "", door: str = "", sensor: str = "", n: int = 100):
    n = max(10, min(int(n or 100), 300))
    q = db.query(DecisionEvent).filter(DecisionEvent.system.in_(ARMS))
    if arm in ARMS:
        q = q.filter(DecisionEvent.system == arm)
    if symbol.strip():
        q = q.filter(DecisionEvent.symbol == symbol.strip().upper())
    now = utcnow()
    rows = q.order_by(DecisionEvent.created_at.desc(), DecisionEvent.id.desc()).limit(n * 4).all()
    cards = [card(e, now) for e in rows]
    doors = sorted({c["door"] for c in cards})
    sensors = sorted({str(c["sensor"]) for c in cards})
    if door.strip():
        cards = [c for c in cards if c["door"] == door.strip()]
    if sensor.strip():
        cards = [c for c in cards if str(c["sensor"]).upper() == sensor.strip().upper()]
    cards = cards[:n]
    counts: dict = {"stance": {}, "door": {}, "sensor": {}}
    for c in cards:
        for k in counts:
            counts[k][str(c[k])] = counts[k].get(str(c[k]), 0) + 1
    return templates.TemplateResponse(request, "dash/feed.html", {
        "user": user, "active": "feed", "now": now, "cards": cards, "n": n,
        "filters": {"arm": arm, "symbol": symbol.strip().upper(), "door": door.strip(), "sensor": sensor.strip()},
        "doors": doors, "sensors": sensors, "counts": counts, "arms": ARMS,
    })
