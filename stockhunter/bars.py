"""Bar storage — closed bars from the provider into sh_bars, keyed
(symbol, tf, ts). A stored bar is never updated; a second delivery of
the same key is a no-op. The source is written on every row.

Integrity is checked at ingest: a bar with high < low, a non-positive
price, a timestamp off the 5-minute grid, or a zero-volume REGULAR bar
is refused and the refusal is returned to the caller as the reason the
symbol will be REJECTED. Nothing is repaired or interpolated.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from stockhunter.clock import ET, aware, calendar_state, is_closed, slot_of
from stockhunter.models import ShBar
from stockhunter.provider.base import Bar


def tier_of(ts: datetime) -> str:
    """The session tier of a bar START (the same words as the clock)."""
    return calendar_state(aware(ts)).state


def check_bar(b: Bar) -> str | None:
    """None when sound; otherwise the sentence the rejection will carry."""
    if b.high < b.low:
        return f"bar integrity: high {b.high} < low {b.low} at {b.ts.isoformat()}"
    if min(b.open, b.high, b.low, b.close) <= 0:
        return f"bar integrity: non-positive price at {b.ts.isoformat()}"
    if not (b.low <= b.open <= b.high and b.low <= b.close <= b.high):
        return f"bar integrity: open/close outside high-low at {b.ts.isoformat()}"
    if b.tf == "5m":
        t = aware(b.ts)
        if t.minute % 5 != 0 or t.second != 0:
            return f"bar integrity: 5m bar off the grid at {t.isoformat()}"
        if b.volume <= 0 and tier_of(t) == "REGULAR":
            return f"bar integrity: zero volume in the regular session at {t.isoformat()}"
    return None


def _insert_ignore(db: Session, rows: list[dict]) -> int:
    """INSERT the rows, skipping any whose (symbol, tf, ts) already exists —
    at the DATABASE, not in Python. Two processes write this table (the
    service's universe backfill and a verification scan started from the
    shell); a row the other one inserted between our existence check and
    our flush used to fault the whole cycle (5.171: `uq_sh_bar` on BRZE
    5m, run INCOMPLETE). A duplicate bar is a no-op by this module's own
    contract, so the dialect's ON CONFLICT DO NOTHING is the contract
    stated where it is enforced."""
    if not rows:
        return 0
    dialect = db.get_bind().dialect.name
    if dialect == "postgresql":
        from sqlalchemy.dialects.postgresql import insert as _insert

        stmt = _insert(ShBar).on_conflict_do_nothing(constraint="uq_sh_bar")
    elif dialect == "sqlite":
        from sqlalchemy.dialects.sqlite import insert as _insert

        stmt = _insert(ShBar).on_conflict_do_nothing(index_elements=["symbol", "tf", "ts"])
    else:  # pragma: no cover — no such deployment; the Python-side check above is the only guard
        from sqlalchemy import insert as _insert

        stmt = _insert(ShBar)
    inserted = 0
    conn = db.connection()      # Core execution: the ORM's bulk path returns no rowcount
    for i in range(0, len(rows), 1000):
        res = conn.execute(stmt, rows[i:i + 1000])
        n = res.rowcount
        inserted += n if n is not None and n >= 0 else len(rows[i:i + 1000])
    return inserted


def upsert_bars(db: Session, bars: list[Bar], source: str) -> tuple[int, list[str]]:
    """Insert bars missing from the store. Returns (inserted, problems).
    A bar already stored — by this process or another — is skipped, never
    updated and never a fault."""
    problems: list[str] = []
    sound: list[Bar] = []
    for b in bars:
        why = check_bar(b)
        if why:
            problems.append(why)
        else:
            sound.append(b)
    if not sound:
        return 0, problems
    by_key: dict[tuple[str, str], list[Bar]] = {}
    for b in sound:
        by_key.setdefault((b.symbol, b.tf), []).append(b)
    rows: list[dict] = []
    for (symbol, tf), group in by_key.items():
        lo = min(aware(b.ts) for b in group)
        hi = max(aware(b.ts) for b in group)
        have = {aware(r.ts) for r in db.query(ShBar.ts).filter(ShBar.symbol == symbol, ShBar.tf == tf,
                                                               ShBar.ts >= lo, ShBar.ts <= hi).all()}
        for b in group:
            t = aware(b.ts)
            if t in have:
                continue
            have.add(t)
            rows.append({"symbol": symbol, "tf": tf, "ts": t, "open": b.open, "high": b.high, "low": b.low,
                         "close": b.close, "volume": b.volume, "vwap": b.vwap, "n_trades": b.n_trades,
                         "session_tier": tier_of(t) if tf == "5m" else "REGULAR", "source": source,
                         "ingested_at": datetime.now(timezone.utc)})
    inserted = _insert_ignore(db, rows)
    db.flush()
    return inserted, problems


def load_bars(db: Session, symbol: str, tf: str, start: datetime, end: datetime) -> list[ShBar]:
    rows = (db.query(ShBar).filter(ShBar.symbol == symbol, ShBar.tf == tf,
                                   ShBar.ts >= aware(start), ShBar.ts <= aware(end))
            .order_by(ShBar.ts).all())
    for r in rows:
        r.ts = aware(r.ts)
    return rows


def closed_only(rows: list, tf: str, now: datetime) -> list:
    return [r for r in rows if is_closed(r.ts, tf, now)]


def regular_only(rows: list) -> list:
    return [r for r in rows if (r.session_tier or tier_of(r.ts)) == "REGULAR"]


def fetch_and_store(db: Session, provider, symbol: str, tf: str, start: datetime, end: datetime,
                    now: datetime) -> tuple[list[ShBar], list[str]]:
    """Provider → store → return the stored CLOSED bars in [start, end]."""
    bars = provider.aggregates(symbol, tf, aware(start), aware(end))
    bars = [b for b in bars if is_closed(b.ts, tf, now)]
    _, problems = upsert_bars(db, bars, provider.name)
    return closed_only(load_bars(db, symbol, tf, start, end), tf, now), problems


def day_window(session_date) -> tuple[datetime, datetime]:
    """UTC bounds of a trading day's extended session (04:00-20:00 New York)."""
    o = datetime(session_date.year, session_date.month, session_date.day, 4, 0, tzinfo=ET)
    c = datetime(session_date.year, session_date.month, session_date.day, 20, 0, tzinfo=ET)
    return o.astimezone(timezone.utc), c.astimezone(timezone.utc)


def prune_5m(db: Session, days: int, now: datetime) -> int:
    if days <= 0:
        return 0
    cutoff = aware(now) - timedelta(days=days)
    n = db.query(ShBar).filter(ShBar.tf == "5m", ShBar.ts < cutoff).delete(synchronize_session=False)
    db.commit()
    return n


def slot_index(ts: datetime, session_date) -> int | None:
    return slot_of(ts, session_date)
