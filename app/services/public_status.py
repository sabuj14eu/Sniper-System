"""Read model of the PUBLIC /status page (audit UI-01, v5.239).

WHY THIS EXISTS. The page printed `ServerNode.status` and `Broker.health`
— two stored words — under "driven by service heartbeats". Nothing on the
platform writes either word after the row is created (there is no node or
broker heartbeat door), so five seed nodes and three seed brokers read
"ok" forever, to anyone on the internet. Iron Rule 5 and the Freshness
Law: a status is a reported heartbeat inside a staleness window, or it is
not a status. STALE SERVER ≠ healthy, UNKNOWN ≠ ok.

THE RULE, one place:
  no heartbeat on the row          -> UNKNOWN  "no heartbeat reported"
  heartbeat older than the window  -> STALE    with its age; the stored word is NOT shown
  heartbeat stamped in the future  -> INVALID  (a wrong clock is not a fresh one)
  heartbeat inside the window      -> LIVE     and only then the stored word is shown

The window is `engineering.HEARTBEAT_STALE_MIN` — the number the
engineering board already uses to judge a heartbeat — not a second one.
The vocabulary is `services/freshness` (LIVE / STALE / UNKNOWN / INVALID).

BROKERS. `Broker` has no heartbeat column at all, so no broker row can
carry evidence of anything: every broker reads UNKNOWN and its stored
latency (a seed-random number) is not shown. That stays true until a
broker heartbeat exists; inventing one here would be the same lie.

Read-only. This module writes nothing and edits no row.
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy.orm import Session

from app.models.platform import Broker, ServerNode
from app.models.user import utcnow
from app.services.engineering import HEARTBEAT_STALE_MIN
from app.services.freshness import INVALID, LIVE, STALE, UNKNOWN, from_age
from app.services.market_time import aware

# A reporter's clock may run a little ahead of ours; beyond this a "future"
# heartbeat is a wrong clock, not a fresh report.
FUTURE_TOLERANCE_MIN = 2

NO_HEARTBEAT = "no heartbeat reported"


def age_text(age_min: float) -> str:
    """15 -> '15 min', 130 -> '2 h 10 min', 3 days -> '3 d 0 h'."""
    m = int(max(0, age_min))
    if m < 60:
        return f"{m} min"
    h, m = divmod(m, 60)
    if h < 48:
        return f"{h} h {m} min"
    d, h = divmod(h, 24)
    return f"{d} d {h} h"


def judge(stored: str | None, heartbeat_at: datetime | None, now: datetime | None = None) -> dict:
    """One row's truth: {state, label, tone, detail, healthy}.

    `label` is the word on the badge. The stored word reaches the badge
    ONLY in the LIVE branch; `healthy` is True only for a LIVE "ok".
    """
    now = aware(now) if now else utcnow()
    if heartbeat_at is None:
        return {"state": UNKNOWN, "label": UNKNOWN, "tone": "slate",
                "detail": NO_HEARTBEAT, "healthy": False}
    hb = aware(heartbeat_at)
    stamp = hb.strftime("%Y-%m-%d %H:%M UTC")
    age = (now - hb).total_seconds() / 60
    if age < -FUTURE_TOLERANCE_MIN:
        return {"state": INVALID, "label": INVALID, "tone": "slate",
                "detail": f"heartbeat stamped in the future ({stamp}) — health unknown",
                "healthy": False}
    age = max(0.0, age)
    if from_age(age, HEARTBEAT_STALE_MIN, "heartbeat").state == STALE:
        return {"state": STALE, "label": STALE, "tone": "yellow",
                "detail": f"last heartbeat {age_text(age)} ago ({stamp}) — health unknown",
                "healthy": False}
    word = (stored or "unknown").lower()
    tone = {"ok": "green", "degraded": "yellow", "down": "red"}.get(word, "slate")
    return {"state": LIVE, "label": word, "tone": tone,
            "detail": f"heartbeat {age_text(age)} ago", "healthy": word == "ok"}


def judge_rows(rows, now: datetime | None = None) -> dict:
    """The operator pages' read model (audit UI-02, v5.240): the SAME
    `judge`, keyed by row id, for /admin, /admin/servers, /admin/brokers.

    `rows` are ServerNode or Broker objects. A Broker has no heartbeat
    column, so `getattr(..., None)` hands judge() None and it reads
    UNKNOWN — the public page's rule, not a second one. `summary` is
    counted from the JUDGED states, never from the stored words.
    """
    now = aware(now) if now else utcnow()
    by_id = {r.id: judge(getattr(r, "status", None) or getattr(r, "health", None),
                         getattr(r, "last_heartbeat_at", None), now) for r in rows}
    states = [j["state"] for j in by_id.values()]
    summary = {"total": len(states),
               "healthy": sum(1 for j in by_id.values() if j["healthy"]),
               "live": states.count(LIVE), "stale": states.count(STALE),
               "unknown": states.count(UNKNOWN), "invalid": states.count(INVALID)}
    return {"by_id": by_id, "summary": summary, "window_min": HEARTBEAT_STALE_MIN,
            "as_of": now.strftime("%Y-%m-%d %H:%M UTC")}


def build(db: Session, now: datetime | None = None) -> dict:
    now = aware(now) if now else utcnow()
    nodes = [{"name": n.name, "role": n.role, **judge(n.status, n.last_heartbeat_at, now)}
             for n in db.query(ServerNode).order_by(ServerNode.role).all()]
    # No heartbeat column on Broker -> judge() with None -> UNKNOWN, always.
    brokers = [{"name": b.name, **judge(b.health, None, now)}
               for b in db.query(Broker).filter_by(active=True).all()]
    return {"nodes": nodes, "brokers": brokers, "window_min": HEARTBEAT_STALE_MIN,
            "as_of": now.strftime("%Y-%m-%d %H:%M UTC")}
