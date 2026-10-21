"""CRYPTO HUNTER API — /api/v1/crypto-hunter/*, GET only, API-key READ scope. Every response carries the
envelope: rule, as_of, data_source, market, executable: false. Every endpoint calls the same read models
the pages call."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import api_user
from app.models.user import User

router = APIRouter(prefix="/api/v1/crypto-hunter", tags=["crypto-hunter-api"])


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _env(**extra) -> dict:
    from cryptohunter.readmodel import envelope
    from cryptohunter.settings import get_ch_settings

    return envelope(_now(), get_ch_settings().provider, **extra)


@router.get("/health")
def health(db: Session = Depends(get_db), user: User = Depends(api_user)):
    from cryptohunter.config import ConfigError, load_thresholds
    from cryptohunter.health import service_health

    try:
        cfg = load_thresholds()
    except ConfigError as exc:
        cfg = {"version": f"UNREADABLE: {exc}"}
    return {**_env(), "health": service_health(db, _now(), cfg=cfg)}


@router.get("/runs")
def runs(limit: int = Query(50, ge=1, le=500), db: Session = Depends(get_db), user: User = Depends(api_user)):
    from cryptohunter.readmodel import runs as _runs

    return {**_env(), "runs": _runs(db, limit)}


@router.get("/candidates")
def candidates(run: str = "latest", direction: str = "", family: str = "", status: str = "", min_score: float | None = None, min_rvol: float | None = None,
               min_rr_net: float | None = None, q: str = "", sort: str = "score", order: str = "desc", limit: int = Query(100, ge=1, le=500),
               offset: int = Query(0, ge=0), db: Session = Depends(get_db), user: User = Depends(api_user)):
    from cryptohunter.readmodel import candidates as _c, run_dict

    rows, total, r = _c(db, _now(), run_id=run, direction=direction, family=family, status=status, min_score=min_score, min_rvol=min_rvol,
                        min_rr_net=min_rr_net, q=q, sort=sort, order=order, limit=limit, offset=offset)
    return {**_env(), "run": run_dict(r) if r else None, "total": total, "candidates": rows}


@router.get("/cards")
def cards(db: Session = Depends(get_db), user: User = Depends(api_user)):
    from cryptohunter.readmodel import session_cards

    page = session_cards(db, _now())
    return {**_env(), **{k: v for k, v in page.items() if k != "all_cards"}}


@router.get("/signals")
def signals(status: str = "", since: str | None = None, days: int | None = None, direction: str = "", family: str = "", session: str = "", q: str = "",
            synthetic: bool = True, limit: int = Query(100, ge=1, le=500), offset: int = Query(0, ge=0), db: Session = Depends(get_db), user: User = Depends(api_user)):
    from cryptohunter.readmodel import signals as _s

    since_dt = None
    if since:
        try:
            since_dt = datetime.fromisoformat(since.replace("Z", "+00:00"))
        except ValueError:
            raise HTTPException(422, "since must be ISO-8601")
    elif days:
        since_dt = _now() - timedelta(days=days)
    rows, total = _s(db, _now(), status=status, since=since_dt, direction=direction, family=family, session=session, q=q, include_synthetic=synthetic,
                     limit=limit, offset=offset)
    return {**_env(), "total": total, "signals": rows}


@router.get("/signals/{signal_id}")
def signal(signal_id: str, db: Session = Depends(get_db), user: User = Depends(api_user)):
    from cryptohunter.readmodel import signal_detail

    d = signal_detail(db, signal_id, _now(), viewer_user_id=user.id, is_admin=False)
    if d is None:
        raise HTTPException(404, "signal not found")
    return {**_env(), "signal": d}


@router.get("/alerts")
def alerts(status: str = "", limit: int = Query(100, ge=1, le=500), offset: int = Query(0, ge=0), db: Session = Depends(get_db), user: User = Depends(api_user)):
    from cryptohunter.readmodel import alerts_for, cap_usage
    from cryptohunter.settings import get_ch_settings

    s = get_ch_settings()
    rows, total = alerts_for(db, user.id, False, status=status, recipient="me", limit=limit, offset=offset)
    return {**_env(), "total": total, "alerts": rows, "cap": cap_usage(db, user.id, _now(), s.daily_cap, s.new_per_day_scanner)}


@router.get("/universe")
def universe(snapshot: str | None = None, admitted: str = "", q: str = "", limit: int = Query(500, ge=1, le=3000), offset: int = Query(0, ge=0),
             db: Session = Depends(get_db), user: User = Depends(api_user)):
    from cryptohunter.readmodel import universe_rows, universe_summary

    rows, total, sid = universe_rows(db, snapshot, admitted=admitted, q=q, limit=limit, offset=offset)
    return {**_env(), "snapshot_id": sid, "total": total, "summary": universe_summary(db, sid) if sid else None, "universe": rows}


@router.get("/config")
def config(db: Session = Depends(get_db), user: User = Depends(api_user)):
    from cryptohunter.config import ConfigError, load_universe_rule
    from cryptohunter.readmodel import config_changes, config_effective

    try:
        cfg = config_effective()
        rule = load_universe_rule()
    except ConfigError as exc:
        raise HTTPException(503, f"config unreadable: {exc}")
    return {**_env(), "thresholds": cfg, "universe_rule": rule, "changes": config_changes(db), "note": "every family is UNTESTED until the harness writes validated_by_run"}


@router.get("/performance")
def performance(from_: str | None = Query(None, alias="from"), to: str | None = None, db: Session = Depends(get_db), user: User = Depends(api_user)):
    from cryptohunter.readmodel import performance as _perf, performance_7d, report_as_of

    d_from = date.fromisoformat(from_) if from_ else None
    d_to = date.fromisoformat(to) if to else None
    return {**_env(), **_perf(db, d_from, d_to), "seven_day": performance_7d(db, report_as_of(d_to) if d_to else _now())}
