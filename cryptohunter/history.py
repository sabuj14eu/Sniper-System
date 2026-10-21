"""Historical retrieval and coverage — what is ACTUALLY stored and
validated, never what could be downloaded. Binance serves at most 1000
klines per request; history pages forward from `start`, stores closed
candles only, and the coverage row records first/last/count/gaps.
"""
from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from cryptohunter.candles import upsert_candles, validate_coverage
from cryptohunter.clock import aware, tf_minutes
from cryptohunter.models import ChCoverage
from cryptohunter.provider.base import ProviderError


def page_klines(provider, symbol: str, tf: str, start: datetime, end: datetime, page_limit: int = 1000, max_pages: int = 200) -> list:
    """Page forward from `start` (the exchange serves the OLDEST `limit` candles from startTime) until `end`."""
    out = []
    cur = aware(start)
    step = timedelta(minutes=tf_minutes(tf))
    for _ in range(max_pages):
        if cur >= aware(end):
            break
        page = provider.klines(symbol, tf, cur, end, page_limit)
        if not page:
            break
        out.extend(page)
        nxt = aware(page[-1].open_time) + step
        if nxt <= cur:
            break
        cur = nxt
        if len(page) < page_limit:
            break
    return out


def fetch_history(db: Session, provider, symbols: list[str], tfs: list[str], days: int, now: datetime, record=None,
                  max_pages: int = 200) -> dict:
    now = aware(now)
    start = now - timedelta(days=days)
    out = {"symbols": len(symbols), "fetched": {}, "coverage": {}, "failed": []}
    for sym in symbols:
        for tf in tfs:
            try:
                got = page_klines(provider, sym, tf, start, now, max_pages=max_pages)
                rep = upsert_candles(db, got, provider.name, now)
                db.commit()
                out["fetched"][f"{sym}:{tf}"] = {"served": len(got), **{k: rep[k] for k in ("inserted", "duplicates", "refused", "forming_dropped")}}
            except ProviderError as exc:
                db.rollback()
                out["failed"].append(f"{sym}:{tf} {exc.kind}: {exc.detail[:80]}")
                if record:
                    record(exc.kind, exc.endpoint, exc.detail, exc.http_status)
                continue
            cov = validate_coverage(db, sym, tf, provider.name, now)
            db.commit()
            out["coverage"][f"{sym}:{tf}"] = {"status": cov.status, "n": cov.n_candles, "expected": cov.expected_n, "gaps": cov.n_gaps,
                                              "first": cov.first_open.isoformat() if cov.first_open else None,
                                              "last": cov.last_open.isoformat() if cov.last_open else None}
    return out


def coverage_rows(db: Session) -> list[dict]:
    rows = db.query(ChCoverage).order_by(ChCoverage.symbol, ChCoverage.tf).all()
    return [{"symbol": r.symbol, "tf": r.tf, "status": r.status, "n": r.n_candles, "expected": r.expected_n, "gaps": r.n_gaps,
             "first": aware(r.first_open).isoformat() if r.first_open else None, "last": aware(r.last_open).isoformat() if r.last_open else None,
             "days": round((aware(r.last_open) - aware(r.first_open)).total_seconds() / 86400, 1) if (r.first_open and r.last_open) else 0,
             "source": r.source, "validated_at": aware(r.validated_at).isoformat() if r.validated_at else None,
             "step_min": tf_minutes(r.tf)} for r in rows]
