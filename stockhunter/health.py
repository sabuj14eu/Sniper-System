"""Service health as a HEARTBEAT READ MODEL — the platform ages the
rows the service wrote; it never asks the service (Iron Rule 5: health
endpoints lie, the ledger tells the truth).

State words are the platform's: LIVE · STALE · UNKNOWN, plus IDLE when
the market is closed and the last cycle ended well.
"""
from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import func
from sqlalchemy.orm import Session

from stockhunter.clock import CLOSED, REGULAR, aware, calendar_state
from stockhunter.models import ShAlert, ShHeartbeat, ShProviderEvent, ShScanRun

LIVE, STALE, UNKNOWN, IDLE = "LIVE", "STALE", "UNKNOWN", "IDLE"


def heartbeat_start(db: Session, job: str, now: datetime, run_id: str = "") -> ShHeartbeat:
    hb = ShHeartbeat(job=job, started_at=aware(now), status="RUNNING", run_id=run_id)
    db.add(hb)
    db.commit()
    return hb


def heartbeat_finish(db: Session, hb: ShHeartbeat, now: datetime, status: str, counts: dict | None = None,
                     note: str = "", run_id: str | None = None) -> None:
    hb.finished_at = aware(now)
    hb.status = status
    hb.counts = counts or {}
    hb.note = note[:240]
    if run_id:
        hb.run_id = run_id
    db.commit()


def _latest(db: Session, job: str) -> ShHeartbeat | None:
    return db.query(ShHeartbeat).filter_by(job=job).order_by(ShHeartbeat.started_at.desc()).first()


def _state(hb: ShHeartbeat | None, limit_min: float, now: datetime, closed: bool) -> dict:
    if hb is None:
        return {"state": UNKNOWN, "age_min": None, "limit_min": limit_min, "last": None, "status": None,
                "detail": "never ran"}
    ref = aware(hb.finished_at or hb.started_at)
    age = round((aware(now) - ref).total_seconds() / 60, 1)
    if closed:
        state = IDLE if age <= 24 * 60 else STALE
        detail = "market closed — last cycle " + (hb.status or "?")
    else:
        state = LIVE if age <= limit_min else STALE
        detail = "" if state == LIVE else f"last cycle {age} min ago, limit {limit_min}"
    return {"state": state, "age_min": age, "limit_min": limit_min, "last": ref.isoformat(),
            "status": hb.status, "run_id": hb.run_id, "counts": hb.counts, "note": hb.note, "detail": detail}


def service_health(db: Session, now: datetime, settings=None) -> dict:
    from stockhunter.settings import get_sh_settings

    s = settings or get_sh_settings()
    now = aware(now)
    cal = calendar_state(now)
    closed = cal.state == CLOSED
    scan_limit = (s.scan_every_min_regular if cal.state == REGULAR else s.scan_every_min_extended) * 2 + s.provider_delay_min / 3
    jobs = {
        "scan": _state(_latest(db, "scan"), scan_limit, now, closed),
        "deliver": _state(_latest(db, "deliver"), 5, now, closed),
        "outcomes": _state(_latest(db, "outcomes"), s.outcomes_every_min * 2, now, closed),
        "universe": _state(_latest(db, "universe"), 36 * 60, now, False),
    }
    since = now - timedelta(hours=24)
    events = {k: n for k, n in db.query(ShProviderEvent.kind, func.count(ShProviderEvent.id))
              .filter(ShProviderEvent.ts >= since).group_by(ShProviderEvent.kind).all()}
    last_err = db.query(ShProviderEvent).order_by(ShProviderEvent.ts.desc()).first()
    outbox = {k: n for k, n in db.query(ShAlert.status, func.count(ShAlert.id)).group_by(ShAlert.status).all()}
    run = db.query(ShScanRun).filter(ShScanRun.job == "scan").order_by(ShScanRun.started_at.desc()).first()
    # The provider the strip names is the one the LAST RUN used, from its
    # row — not the app container's own setting, which lags a .env edit
    # until the app restarts (5.166: the box said "synthetic" for twenty
    # minutes after the service had moved to alpaca).
    ran_provider = (run.provider or {}).get("name") if run else None
    ran_delay = (run.provider or {}).get("delay_min") if run else None
    ran_feed = (run.provider or {}).get("feed") if run else None
    ran_note = (run.provider or {}).get("feed_note") if run else None
    overall = jobs["scan"]["state"]
    if overall == UNKNOWN and any(j["state"] != UNKNOWN for j in jobs.values()):
        overall = STALE
    return {
        "rule": "stock_hunter-health-v1",
        "as_of": now.isoformat(),
        "state": overall,
        "enabled": bool(s.enabled),
        "calendar": cal.as_dict(),
        "jobs": jobs,
        "provider": {"name": ran_provider or s.provider,
                     "delay_min": ran_delay if ran_delay is not None else s.provider_delay_min,
                     "feed": ran_feed, "feed_note": ran_note,
                     "configured_setting": s.provider,
                     "configured": (s.provider == "synthetic") or (s.provider == "massive" and bool(s.massive_api_key))
                     or (s.provider == "alpaca" and bool(s.alpaca_key and s.alpaca_secret)) or (s.provider == "fixture" and bool(s.fixture_dir)),
                     "events_24h": events,
                     "last_event": None if last_err is None else {"ts": aware(last_err.ts).isoformat(), "kind": last_err.kind,
                                                                   "endpoint": last_err.endpoint, "detail": last_err.detail}},
        "operator_channel": bool(s.telegram_bot_token and s.telegram_chat_id),
        "outbox": outbox,
        "latest_run": None if run is None else {
            "run_id": run.run_id, "status": run.status, "reason": run.reason, "tier": run.tier,
            "started_at": aware(run.started_at).isoformat(),
            "finished_at": aware(run.finished_at).isoformat() if run.finished_at else None,
            "data_ts": aware(run.data_ts).isoformat() if run.data_ts else None,
            "witness": run.witness, "counts": run.counts, "provider": run.provider,
            "config_version": run.config_version},
    }
