"""📏 SPREAD HISTORY — regular and after-hours SIDE BY SIDE (v5.29, A5).

WHY THIS EXISTS. v5.09/A5 labelled the one stored spread with the tier
it was sampled in and stated the limitation: only the newest sample is
kept, so a regular-session figure and an overnight figure could never
be shown together — "a schema change, not a rendering change". This is
the schema and its read model.

WHAT IT SAYS. Per bucket — the New York liquidity tier for a single
stock (REGULAR / PRE_MARKET / AFTER_MARKET / OVERNIGHT / WEEKEND), the
platform session for everything else (ASIA / LONDON / NEW YORK /
WEEKEND) — the count, median, min, max and newest sample inside the
window. Each bucket is its own measurement; the page never averages
across them, because 0.02 at 15:00 New York and 0.02 at 03:00 are not
the same fact. MEASURED needs samples; with none the state is
NO_HISTORY and UNKNOWN stays the honest fallback (never "tight").

NOT A GATE. The lanes still record `spread` from `current_spread` at
observation time; this module reads history and decides nothing.
"""
from __future__ import annotations

from datetime import datetime, timedelta
from statistics import median

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.trading import SpreadSample
from app.models.user import utcnow
from app.services.market_time import aware, is_single_stock, liquidity_tier, session_of

RULE = "spread-history-v1"
WINDOW_DAYS = 7
MEASURED, NO_HISTORY = "MEASURED", "NO_HISTORY"
TIER_ORDER = ("REGULAR", "PRE_MARKET", "AFTER_MARKET", "OVERNIGHT", "WEEKEND")
SESSION_ORDER = ("ASIA", "LONDON", "NEW YORK", "WEEKEND")


def bucket_of(symbol: str, at: datetime) -> tuple[str, str]:
    """(tier, session) at the SAMPLE moment. Tier is NOT_APPLICABLE for
    anything that is not a single stock — an FX pair has sessions, not
    an exchange bell."""
    at = aware(at)
    tier = liquidity_tier(symbol, at)["tier"] if is_single_stock(symbol) else "NOT_APPLICABLE"
    return tier, session_of(at)


def record_sample(db: Session, symbol: str, spread: float, points, source: str,
                  at: datetime) -> bool:
    """Append one sample; a re-posted (symbol, spread_at) is one row.
    Returns True when a row was written."""
    at = aware(at)
    if db.query(SpreadSample.id).filter_by(symbol=symbol, spread_at=at).first():
        return False
    tier, session = bucket_of(symbol, at)
    # Audit DB-02 — a SAVEPOINT, never `db.rollback()`: the caller
    # (/brain/bias) holds every earlier symbol of the batch pending in this
    # transaction, and a whole-session rollback discarded them while the
    # reply still counted them as updated. Only this sample is undone.
    try:
        with db.begin_nested():
            db.add(SpreadSample(symbol=symbol, spread=float(spread),
                                spread_points=points, spread_source=(source or "")[:32],
                                spread_at=at, tier=tier, session=session))
            db.flush()
    except IntegrityError:
        return False
    return True


def spread_history(db: Session, symbol: str, days: int = WINDOW_DAYS,
                   now: datetime | None = None) -> dict:
    """Never raises. Same keys in every branch."""
    now = now or utcnow()
    since = now - timedelta(days=days)
    single = is_single_stock(symbol)
    base = {"rule": RULE, "symbol": symbol, "days": days, "state": NO_HISTORY,
            "by": "tier" if single else "session",
            "order": list(TIER_ORDER if single else SESSION_ORDER),
            "buckets": [], "n": 0, "newest": None,
            "note": ("no spread samples stored in the window — UNKNOWN, not "
                     "tight; the bot box's sampler posts them to "
                     "/webhooks/brain/bias")}
    try:
        rows = (db.query(SpreadSample)
                .filter(SpreadSample.symbol == symbol, SpreadSample.spread_at >= since)
                .order_by(SpreadSample.spread_at.asc()).all())
    except Exception as exc:                     # noqa: BLE001 — a state, never a crash
        return {**base, "state": "FAULT", "note": f"{type(exc).__name__}: {str(exc)[:120]}"}
    if not rows:
        return base
    groups: dict[str, list[SpreadSample]] = {}
    for r in rows:
        key = r.tier if single else (r.session or "?")
        groups.setdefault(key, []).append(r)
    order = [k for k in base["order"] if k in groups] + sorted(k for k in groups if k not in base["order"])
    buckets = []
    for key in order:
        g = groups[key]
        vals = [float(r.spread) for r in g]
        newest = g[-1]
        buckets.append({"bucket": key, "n": len(g), "median": round(median(vals), 5),
                        "min": round(min(vals), 5), "max": round(max(vals), 5),
                        "newest": float(newest.spread), "newest_at": aware(newest.spread_at),
                        "source": newest.spread_source})
    newest = rows[-1]
    return {**base, "state": MEASURED, "buckets": buckets, "n": len(rows),
            "newest": {"spread": float(newest.spread), "at": aware(newest.spread_at),
                       "bucket": newest.tier if single else newest.session},
            "note": (f"{len(rows)} sample(s) in {days}d, bucketed by "
                     f"{'New York liquidity tier' if single else 'platform session'} "
                     f"AT THE SAMPLE MOMENT — each bucket is its own measurement, "
                     f"never averaged across buckets")}
