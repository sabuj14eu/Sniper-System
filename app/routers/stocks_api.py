"""STOCK HUNTER API — /api/v1/stocks/*, GET only, API-key READ scope.

Every response carries the envelope: rule, as_of, data_source,
provider_delay_min, executable: false. Nothing here computes a second
truth: every endpoint calls the same read models the pages call.
Documented in docs/STOCK_HUNTER_API.md.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import api_user
from app.models.user import User

router = APIRouter(prefix="/api/v1/stocks", tags=["stocks-api"])


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _env(db: Session, **extra) -> dict:
    from stockhunter.readmodel import envelope
    from stockhunter.settings import get_sh_settings

    s = get_sh_settings()
    return envelope(_now(), s.provider_delay_min, s.provider, **extra)


@router.get("/health")
def health(db: Session = Depends(get_db), user: User = Depends(api_user)):
    from stockhunter.health import service_health

    return {**_env(db), "health": service_health(db, _now())}


@router.get("/runs")
def runs(limit: int = Query(50, ge=1, le=500), db: Session = Depends(get_db), user: User = Depends(api_user)):
    from stockhunter.readmodel import runs as _runs

    return {**_env(db), "runs": _runs(db, limit)}


@router.get("/runs/{run_id}")
def run(run_id: str, db: Session = Depends(get_db), user: User = Depends(api_user)):
    from stockhunter.models import ShScanRun
    from stockhunter.readmodel import dashboard_counts, run_dict, top_reject_reasons

    r = db.query(ShScanRun).filter_by(run_id=run_id).first()
    if r is None:
        raise HTTPException(404, "run not found")
    return {**_env(db), "run": run_dict(r), "status_counts": dashboard_counts(db, r),
            "top_reject_reasons": top_reject_reasons(db, r, 10)}


@router.get("/candidates")
def candidates(run: str = "latest", direction: str = "", family: str = "", status: str = "",
               min_score: float | None = None, min_rvol: float | None = None, min_pct: float | None = None,
               min_dollar: float | None = None, min_rr: float | None = None, tier: str = "",
               confirmed_only: bool = False, q: str = "", sort: str = "score", order: str = "desc",
               limit: int = Query(100, ge=1, le=500), offset: int = Query(0, ge=0),
               db: Session = Depends(get_db), user: User = Depends(api_user)):
    from stockhunter.readmodel import candidates as _cands, run_dict

    rows, total, r = _cands(db, _now(), run_id=run, direction=direction, family=family, status=status,
                            min_score=min_score, min_rvol=min_rvol, min_pct=min_pct, min_dollar=min_dollar,
                            min_rr=min_rr, tier=tier, confirmed_only=confirmed_only, q=q, sort=sort, order=order,
                            limit=limit, offset=offset)
    return {**_env(db), "run": run_dict(r) if r else None, "total": total, "limit": limit, "offset": offset,
            "candidates": rows}


@router.get("/candidates/{run_id}/{symbol}/{family}")
def candidate(run_id: str, symbol: str, family: str, db: Session = Depends(get_db), user: User = Depends(api_user)):
    from stockhunter.readmodel import candidate_detail

    d = candidate_detail(db, run_id, symbol.upper(), family, _now())
    if d is None:
        raise HTTPException(404, "candidate not found")
    return {**_env(db), "candidate": d}


@router.get("/signals")
def signals(status: str = "", since: str | None = None, days: int | None = None, direction: str = "", family: str = "",
            session_date: str | None = None, q: str = "", limit: int = Query(100, ge=1, le=500),
            offset: int = Query(0, ge=0), db: Session = Depends(get_db), user: User = Depends(api_user)):
    from stockhunter.readmodel import signals as _signals

    since_dt = None
    if since:
        try:
            since_dt = datetime.fromisoformat(since.replace("Z", "+00:00"))
        except ValueError:
            raise HTTPException(422, "since must be ISO-8601")
    elif days:
        since_dt = _now() - timedelta(days=days)
    sd = date.fromisoformat(session_date) if session_date else None
    rows, total = _signals(db, _now(), status=status, since=since_dt, direction=direction, family=family,
                           session_date=sd, q=q, limit=limit, offset=offset)
    return {**_env(db), "total": total, "limit": limit, "offset": offset, "signals": rows}


@router.get("/signals/{signal_id}")
def signal(signal_id: str, db: Session = Depends(get_db), user: User = Depends(api_user)):
    from stockhunter.readmodel import signal_detail

    d = signal_detail(db, signal_id, _now(), viewer_user_id=user.id, is_admin=False)
    if d is None:
        raise HTTPException(404, "signal not found")
    return {**_env(db), "signal": d}


@router.get("/signals/{signal_id}/outcomes")
def signal_outcomes(signal_id: str, db: Session = Depends(get_db), user: User = Depends(api_user)):
    from stockhunter.models import ShOutcome, ShSignal
    from stockhunter.readmodel import outcome_dict

    sg = db.query(ShSignal).filter_by(signal_id=signal_id).first()
    if sg is None:
        raise HTTPException(404, "signal not found")
    o = db.query(ShOutcome).filter_by(signal_id=signal_id).first()
    return {**_env(db), "signal_id": signal_id, "status": sg.status, "result_r": sg.result_r,
            "outcome": outcome_dict(o) or {"status": "pending", "note": "not computed yet"}}


@router.get("/alerts")
def alerts(status: str = "", since: str | None = None, limit: int = Query(100, ge=1, le=500),
           offset: int = Query(0, ge=0), db: Session = Depends(get_db), user: User = Depends(api_user)):
    """The caller's OWN delivery ledger, never another user's and never the operator's."""
    from stockhunter.readmodel import alerts_for, cap_usage
    from stockhunter.settings import get_sh_settings

    since_dt = datetime.fromisoformat(since.replace("Z", "+00:00")) if since else None
    rows, total = alerts_for(db, user.id, False, status=status, since=since_dt, recipient="me", limit=limit, offset=offset)
    return {**_env(db), "total": total, "alerts": rows, "cap": cap_usage(db, user.id, _now(), get_sh_settings().daily_cap)}


@router.get("/universe")
def universe(date_: str | None = Query(None, alias="date"), admitted: str = "", q: str = "",
             limit: int = Query(500, ge=1, le=3000), offset: int = Query(0, ge=0),
             db: Session = Depends(get_db), user: User = Depends(api_user)):
    from stockhunter.readmodel import universe_rows, universe_summary

    d = date.fromisoformat(date_) if date_ else None
    rows, total, d = universe_rows(db, d, admitted=admitted, q=q, limit=limit, offset=offset)
    return {**_env(db), "session_date": d.isoformat() if d else None, "total": total,
            "summary": universe_summary(db, d) if d else None, "universe": rows}


@router.get("/config")
def config(db: Session = Depends(get_db), user: User = Depends(api_user)):
    from stockhunter.config import ConfigError, load_universe_rule
    from stockhunter.readmodel import config_effective

    try:
        cfg = config_effective()
        rule = load_universe_rule()
    except ConfigError as exc:
        raise HTTPException(503, f"config unreadable: {exc}")
    return {**_env(db), "thresholds": cfg, "universe_rule": rule,
            "note": "every family is UNTESTED until the harness writes validated_by_run"}


@router.get("/performance")
def performance(from_: str | None = Query(None, alias="from"), to: str | None = None,
                db: Session = Depends(get_db), user: User = Depends(api_user)):
    from stockhunter.readmodel import performance as _perf

    d_from = date.fromisoformat(from_) if from_ else None
    d_to = date.fromisoformat(to) if to else None
    return {**_env(db), **_perf(db, d_from, d_to)}
