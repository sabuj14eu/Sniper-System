"""Candle storage — CLOSED candles from the provider into ch_candles,
keyed (symbol, tf, open_time). A stored candle is never updated; a
second delivery of the same key is a no-op counted as a duplicate. The
source is written on every row.

Integrity at ingest: high < low, a non-positive price, open/close
outside the range, an open time off the timeframe's UTC grid, a close
time that is not open + tf, or a zero-volume candle are REFUSED and the
refusal is returned as the sentence the symbol will be rejected with.
Nothing is repaired or interpolated. Gaps are FOUND (and recorded),
never filled.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from cryptohunter.clock import aware, candle_close, is_closed, on_grid, tf_minutes
from cryptohunter.models import ChCandle, ChCoverage
from cryptohunter.provider.base import Candle


def check_candle(c: Candle) -> str | None:
    """None when sound; otherwise the sentence the rejection will carry."""
    t = aware(c.open_time)
    if c.high < c.low:
        return f"candle integrity: high {c.high} < low {c.low} at {t.isoformat()}"
    if min(c.open, c.high, c.low, c.close) <= 0:
        return f"candle integrity: non-positive price at {t.isoformat()}"
    if not (c.low <= c.open <= c.high and c.low <= c.close <= c.high):
        return f"candle integrity: open/close outside high-low at {t.isoformat()}"
    if not on_grid(t, c.tf):
        return f"candle integrity: {c.tf} candle off the UTC grid at {t.isoformat()}"
    exp_close = candle_close(t, c.tf)
    got_close = aware(c.close_time)
    if abs((got_close - exp_close).total_seconds()) > 1.0:
        return f"candle integrity: close time {got_close.isoformat()} is not open + {c.tf} at {t.isoformat()}"
    if c.volume is None or c.volume < 0:
        return f"candle integrity: negative or missing volume at {t.isoformat()}"
    if c.volume == 0 and c.tf in ("5m", "15m"):
        return f"candle integrity: zero volume on a {c.tf} candle at {t.isoformat()} (a 24/7 market printed nothing)"
    return None


def _insert_ignore(db: Session, rows: list[dict]) -> int:
    if not rows:
        return 0
    dialect = db.get_bind().dialect.name
    if dialect == "postgresql":
        from sqlalchemy.dialects.postgresql import insert as _insert

        stmt = _insert(ChCandle).on_conflict_do_nothing(constraint="uq_ch_candle")
    elif dialect == "sqlite":
        from sqlalchemy.dialects.sqlite import insert as _insert

        stmt = _insert(ChCandle).on_conflict_do_nothing(index_elements=["symbol", "tf", "open_time"])
    else:  # pragma: no cover
        from sqlalchemy import insert as _insert

        stmt = _insert(ChCandle)
    inserted = 0
    conn = db.connection()
    for i in range(0, len(rows), 1000):
        res = conn.execute(stmt, rows[i:i + 1000])
        n = res.rowcount
        inserted += n if n is not None and n >= 0 else len(rows[i:i + 1000])
    return inserted


def upsert_candles(db: Session, candles: list[Candle], source: str, now: datetime | None = None) -> dict:
    """Insert CLOSED, SOUND candles missing from the store. Returns counts: inserted, duplicates, refused
    (with the first sentences), forming (dropped — never stored)."""
    now = aware(now) if now else datetime.now(timezone.utc)
    problems: list[str] = []
    sound: list[Candle] = []
    forming = 0
    for c in candles:
        if not is_closed(c.open_time, c.tf, now):
            forming += 1
            continue
        why = check_candle(c)
        if why:
            problems.append(why)
        else:
            sound.append(c)
    out = {"inserted": 0, "duplicates": 0, "refused": len(problems), "problems": problems[:5], "forming_dropped": forming}
    if not sound:
        return out
    by_key: dict[tuple[str, str], list[Candle]] = {}
    for c in sound:
        by_key.setdefault((c.symbol, c.tf), []).append(c)
    rows: list[dict] = []
    seen_dupes = 0
    for (symbol, tf), group in by_key.items():
        lo = min(aware(c.open_time) for c in group)
        hi = max(aware(c.open_time) for c in group)
        have = {aware(r.open_time) for r in db.query(ChCandle.open_time).filter(
            ChCandle.symbol == symbol, ChCandle.tf == tf, ChCandle.open_time >= lo, ChCandle.open_time <= hi).all()}
        for c in group:
            t = aware(c.open_time)
            if t in have:
                seen_dupes += 1
                continue
            have.add(t)
            rows.append({"symbol": symbol, "tf": tf, "open_time": t, "close_time": aware(c.close_time), "open": c.open,
                         "high": c.high, "low": c.low, "close": c.close, "volume": c.volume, "quote_volume": c.quote_volume,
                         "n_trades": c.n_trades, "taker_buy_base": c.taker_buy_base, "taker_buy_quote": c.taker_buy_quote,
                         "source": source, "ingested_at": now})
    out["inserted"] = _insert_ignore(db, rows)
    out["duplicates"] = seen_dupes + (len(rows) - out["inserted"])
    db.flush()
    return out


def load_candles(db: Session, symbol: str, tf: str, start: datetime | None = None, end: datetime | None = None,
                 limit: int | None = None) -> list[ChCandle]:
    q = db.query(ChCandle).filter(ChCandle.symbol == symbol, ChCandle.tf == tf)
    if start is not None:
        q = q.filter(ChCandle.open_time >= aware(start))
    if end is not None:
        q = q.filter(ChCandle.open_time <= aware(end))
    if limit:
        rows = q.order_by(ChCandle.open_time.desc()).limit(limit).all()
        rows.reverse()
    else:
        rows = q.order_by(ChCandle.open_time).all()
    for r in rows:
        r.open_time = aware(r.open_time)
        r.close_time = aware(r.close_time)
    return rows


def closed_only(rows: list, tf: str, now: datetime) -> list:
    return [r for r in rows if is_closed(r.open_time, tf, now)]


def last_open_time(db: Session, symbol: str, tf: str) -> datetime | None:
    r = db.query(ChCandle.open_time).filter(ChCandle.symbol == symbol, ChCandle.tf == tf).order_by(ChCandle.open_time.desc()).first()
    return aware(r[0]) if r else None


def find_gaps(candles: list, tf: str, max_report: int = 50) -> tuple[int, list[dict]]:
    """Missing open times on the grid between the first and the last candle. Returns (count, first gaps)."""
    step = timedelta(minutes=tf_minutes(tf))
    n_missing = 0
    gaps: list[dict] = []
    for prev, cur in zip(candles, candles[1:]):
        delta = aware(cur.open_time) - aware(prev.open_time)
        if delta > step:
            missing = int(delta / step) - 1
            n_missing += missing
            if len(gaps) < max_report:
                gaps.append({"after": aware(prev.open_time).isoformat(), "missing": missing})
    return n_missing, gaps


def find_duplicates(candles: list) -> int:
    seen = set()
    d = 0
    for c in candles:
        k = aware(c.open_time)
        if k in seen:
            d += 1
        seen.add(k)
    return d


def fetch_and_store(db: Session, provider, symbol: str, tf: str, start: datetime, now: datetime,
                    limit: int = 1000) -> tuple[list[ChCandle], dict]:
    """Provider → store (closed only) → the stored closed candles from `start`. Incremental: only candles
    after the newest stored open time are requested."""
    now = aware(now)
    last = last_open_time(db, symbol, tf)
    req_start = max(aware(start), last + timedelta(minutes=tf_minutes(tf))) if last else aware(start)
    report = {"inserted": 0, "duplicates": 0, "refused": 0, "problems": [], "forming_dropped": 0, "requested": 0}
    if req_start < now:
        got = provider.klines(symbol, tf, req_start, now, limit)
        report["requested"] = len(got)
        report.update(upsert_candles(db, got, provider.name, now))
    rows = closed_only(load_candles(db, symbol, tf, start, now), tf, now)
    return rows, report


def validate_coverage(db: Session, symbol: str, tf: str, source: str, now: datetime) -> ChCoverage:
    rows = load_candles(db, symbol, tf)
    cov = db.query(ChCoverage).filter_by(symbol=symbol, tf=tf).first()
    if cov is None:
        cov = ChCoverage(symbol=symbol, tf=tf)
        db.add(cov)
    cov.source = source
    cov.validated_at = aware(now)
    if not rows:
        cov.status, cov.n_candles, cov.expected_n, cov.n_gaps, cov.gaps = "EMPTY", 0, 0, 0, []
        cov.first_open = cov.last_open = None
        return cov
    cov.first_open, cov.last_open = rows[0].open_time, rows[-1].open_time
    cov.n_candles = len(rows)
    step = tf_minutes(tf)
    cov.expected_n = int((rows[-1].open_time - rows[0].open_time).total_seconds() // (step * 60)) + 1
    cov.n_gaps, cov.gaps = find_gaps(rows, tf)
    cov.duplicates_refused = find_duplicates(rows)
    cov.status = "VALIDATED" if cov.n_gaps == 0 and cov.duplicates_refused == 0 else "GAPPED"
    return cov


def prune(db: Session, tf: str, days: int, now: datetime) -> int:
    if days <= 0:
        return 0
    cutoff = aware(now) - timedelta(days=days)
    n = db.query(ChCandle).filter(ChCandle.tf == tf, ChCandle.open_time < cutoff).delete(synchronize_session=False)
    db.commit()
    return n


def reconcile_ws_candle(ws: Candle, rest: Candle | None, tol_pct: float = 0.0) -> dict:
    """REST/WebSocket reconciliation: a WS-closed candle is accepted only when REST later serves the same key
    with the same OHLCV (REST is the source of truth; a disagreement is recorded as WS_DISAGREE and the REST
    candle is the one stored)."""
    if rest is None:
        return {"state": "UNCONFIRMED", "why": "REST has not served this candle yet — WS candle not stored"}
    diffs = []
    for k in ("open", "high", "low", "close", "volume"):
        a, b = getattr(ws, k), getattr(rest, k)
        if b and abs(a - b) / abs(b) > tol_pct:
            diffs.append(f"{k} ws={a} rest={b}")
    if diffs:
        return {"state": "WS_DISAGREE", "why": "; ".join(diffs), "stored": "rest"}
    return {"state": "AGREE", "why": "", "stored": "rest"}
