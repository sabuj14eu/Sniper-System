"""🗺️ OUTLOOK BOARD — the read model for Row 2 (v4.39).

Renders the latest weekly and monthly outlook per symbol against live
price. Three laws, all inherited, all enforced here rather than hoped
for:

EXPIRED IS LOUD. `valid_until` is checked on every render and an
expired outlook keeps rendering — greyed, tagged, with its age — so the
screen says "this lapsed" instead of quietly showing Monday's view on
Friday. Absence is also named: "no weekly outlook recorded" is a state,
not a blank.

SCENARIOS ARE MEASURED, NEVER PREDICTED. Each scenario is a level, a
side and a reading; the only thing this module adds is whether the
condition is TRUE against the last CLOSED price right now. No
probability, no adjective, no ranking. When there are no closed candles
the flag is None and the board says why.

READ-ONLY. SELECTs and dicts. The ingest lives in the webhook router;
no engine imports this module and it imports no engine. Counted context
(the arithmetic that replaces "confidence") lives in the trend-context
module's `context_counts` and travels beside the board via the router —
deliberately NOT imported here, so the structural rule "only routers
consume trend context" stays one sentence with no exception list (and
its blunt string-match guard stays blunt).
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.models.trading import Candle, Outlook
from app.models.user import utcnow
from app.services.market_time import aware, closed_only

RULE = "outlook-v1"
HORIZONS = ("weekly", "monthly")
# Envelope defaults when the author names no lifetime, in hours.
DEFAULT_VALID_H = {"weekly": 168, "monthly": 720}
_PRICE_TFS = ("15m", "5m", "1h", "4h", "1d")  # finest fresh source wins


def last_closed_price(db: Session, symbol: str) -> tuple[float | None, str]:
    """Newest CLOSED close for the symbol, plus where it came from."""
    for tf in _PRICE_TFS:
        rows = (db.query(Candle)
                .filter(Candle.symbol == symbol, Candle.tf == tf)
                .order_by(Candle.ts.desc()).limit(3).all())
        rows = closed_only(list(reversed(rows)), tf)
        if rows:
            age_min = int((utcnow() - aware(rows[-1].ts)).total_seconds() // 60)
            return float(rows[-1].close), f"last closed {tf} bar, {age_min}m old"
    return None, "no closed candles stored for this symbol"


def _render(row: Outlook | None, horizon: str, price: float | None,
            price_note: str, now) -> dict:
    if row is None:
        return {"present": False, "horizon": horizon,
                "note": f"no {horizon} outlook recorded — the desk never "
                        f"invents one"}
    valid_until = aware(row.valid_until)
    expired = now > valid_until
    scenarios = []
    for s in (row.scenarios or []):
        level = s.get("level")
        when = s.get("when")
        active = None
        if price is not None and isinstance(level, (int, float)):
            active = price > level if when == "above" else price < level
        scenarios.append({"when": when, "level": level,
                          "reading": s.get("reading", ""), "active": active})
    lapsed_h = int((now - valid_until).total_seconds() // 3600)
    return {
        "present": True, "horizon": horizon, "thesis": row.thesis,
        "source": row.source, "evidence": row.evidence, "rule": row.rule,
        "created_at": aware(row.created_at), "valid_until": valid_until,
        "age_h": int((now - aware(row.created_at)).total_seconds() // 3600),
        "expired": expired,
        "expired_note": (f"lapsed {lapsed_h}h ago — this described the "
                         f"market when it was written, not now") if expired else "",
        "scenarios": scenarios, "price": price, "price_note": price_note,
    }


def board(db: Session, symbol: str) -> dict:
    """The Row-2 read model: latest weekly + monthly outlook, rendered
    against the same measured price so the two never disagree about
    'now'."""
    now = utcnow()
    price, price_note = last_closed_price(db, symbol)
    out = {"rule": RULE, "symbol": symbol}
    for horizon in HORIZONS:
        row = (db.query(Outlook)
               .filter(Outlook.symbol == symbol, Outlook.horizon == horizon)
               .order_by(Outlook.created_at.desc(), Outlook.id.desc())
               .first())
        out[horizon] = _render(row, horizon, price, price_note, now)
    return out
