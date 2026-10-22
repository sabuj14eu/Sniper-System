"""Service health as a HEARTBEAT READ MODEL — the platform ages the rows
the service wrote; it never asks the service (health endpoints lie; the
ledger tells the truth). Seven things, kept apart on every page:
SERVICE HEALTH · LAST SCAN STATUS · MARKET-DATA FRESHNESS · LATEST SIGNAL
TIME · LAST COMPLETED CANDLE · ORDER-BOOK FRESHNESS · CONFIGURATION VERSION.
"""
from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import func
from sqlalchemy.orm import Session

from cryptohunter import WITNESSES
from cryptohunter.clock import aware, candle_close, last_closed_open
from cryptohunter.models import ChAlert, ChBookSnapshot, ChCandle, ChControl, ChHeartbeat, ChProviderEvent, ChScanRun, ChSignal

LIVE, STALE, UNKNOWN, PAUSED = "LIVE", "STALE", "UNKNOWN", "PAUSED"


def heartbeat_start(db: Session, job: str, now: datetime, run_id: str = "") -> ChHeartbeat:
    hb = ChHeartbeat(job=job, started_at=aware(now), status="RUNNING", run_id=run_id)
    db.add(hb)
    db.commit()
    return hb


def heartbeat_finish(db: Session, hb: ChHeartbeat, now: datetime, status: str, counts: dict | None = None, note: str = "",
                     run_id: str | None = None) -> None:
    hb.finished_at, hb.status, hb.counts, hb.note = aware(now), status, counts or {}, note[:240]
    if run_id:
        hb.run_id = run_id
    db.commit()


def _latest(db: Session, job: str) -> ChHeartbeat | None:
    return db.query(ChHeartbeat).filter_by(job=job).order_by(ChHeartbeat.started_at.desc()).first()


def _state(hb: ChHeartbeat | None, limit_min: float, now: datetime) -> dict:
    if hb is None:
        return {"state": UNKNOWN, "age_min": None, "limit_min": limit_min, "last": None, "status": None, "detail": "never ran"}
    ref = aware(hb.finished_at or hb.started_at)
    age = round((aware(now) - ref).total_seconds() / 60, 1)
    state = LIVE if age <= limit_min else STALE
    return {"state": state, "age_min": age, "limit_min": limit_min, "last": ref.isoformat(), "status": hb.status, "run_id": hb.run_id,
            "counts": hb.counts, "note": hb.note, "detail": "" if state == LIVE else f"last cycle {age} min ago, limit {limit_min}"}


def service_health(db: Session, now: datetime, settings=None, cfg: dict | None = None) -> dict:
    from cryptohunter.settings import get_ch_settings

    s = settings or get_ch_settings()
    now = aware(now)
    fcfg = (cfg or {}).get("freshness") or {}
    grace = float(fcfg.get("candle_grace_min", 3))
    jobs = {"scan": _state(_latest(db, "scan"), s.scan_every_min * 2 + 2, now), "deliver": _state(_latest(db, "deliver"), 5, now),
            "outcomes": _state(_latest(db, "outcomes"), s.outcomes_every_min * 2, now),
            "universe": _state(_latest(db, "universe"), s.universe_every_h * 60 * 2, now), "history": _state(_latest(db, "history"), 10_000_000, now)}
    since = now - timedelta(hours=24)
    events = {k: n for k, n in db.query(ChProviderEvent.kind, func.count(ChProviderEvent.id)).filter(ChProviderEvent.ts >= since).group_by(ChProviderEvent.kind).all()}
    last_err = db.query(ChProviderEvent).order_by(ChProviderEvent.ts.desc()).first()
    outbox = {k: n for k, n in db.query(ChAlert.status, func.count(ChAlert.id)).group_by(ChAlert.status).all()}
    run = db.query(ChScanRun).filter(ChScanRun.job == "scan").order_by(ChScanRun.started_at.desc()).first()
    ran_provider = (run.provider or {}).get("name") if run else None
    # MARKET-DATA FRESHNESS and LAST COMPLETED CANDLE: the newest stored closed 5m candle of each witness, aged against now
    candles = {}
    for w in WITNESSES:
        r = db.query(ChCandle.open_time, ChCandle.source).filter(ChCandle.symbol == w, ChCandle.tf == "5m").order_by(ChCandle.open_time.desc()).first()
        if r is None:
            candles[w] = {"state": UNKNOWN, "last_open": None, "close": None, "age_min": None, "source": None}
            continue
        close = candle_close(aware(r[0]), "5m")
        age = round((now - close).total_seconds() / 60, 1)
        candles[w] = {"state": LIVE if age <= 5 + grace + s.scan_every_min else STALE, "last_open": aware(r[0]).isoformat(), "close": close.isoformat(),
                      "age_min": age, "source": r[1], "expected_last_open": last_closed_open(now, "5m").isoformat()}
    data_state = UNKNOWN if all(c["state"] == UNKNOWN for c in candles.values()) else (LIVE if all(c["state"] == LIVE for c in candles.values()) else STALE)
    book = db.query(ChBookSnapshot).order_by(ChBookSnapshot.fetched_at.desc()).first()
    book_age = round((now - aware(book.fetched_at)).total_seconds(), 1) if book else None
    book_limit = float(((cfg or {}).get("gates") or {}).get("max_book_age_s", 120))   # the gate's own limit, not a display number
    last_sig = db.query(ChSignal).filter(ChSignal.data_source != "synthetic").order_by(ChSignal.created_at.desc()).first()
    last_syn = db.query(ChSignal).filter(ChSignal.data_source == "synthetic").order_by(ChSignal.created_at.desc()).first()
    controls = {c.key: c.value for c in db.query(ChControl).all()}
    overall = jobs["scan"]["state"]
    if controls.get("scanner_paused") == "on":
        overall = PAUSED
    elif overall == UNKNOWN and any(j["state"] != UNKNOWN for j in jobs.values()):
        overall = STALE
    cfg_version = (cfg or {}).get("version") if cfg else None
    return {
        "rule": "crypto_hunter-health-v1", "as_of": now.isoformat(),
        "service": {"state": overall, "enabled": bool(s.enabled), "detail": jobs["scan"]["detail"]},
        "jobs": jobs,
        "last_scan": None if run is None else {"run_id": run.run_id, "status": run.status, "reason": run.reason, "session": run.session,
                                                "started_at": aware(run.started_at).isoformat(),
                                                "finished_at": aware(run.finished_at).isoformat() if run.finished_at else None,
                                                "data_ts": aware(run.data_ts).isoformat() if run.data_ts else None, "witness": run.witness,
                                                "counts": run.counts, "provider": run.provider, "config_version": run.config_version,
                                                "universe_snapshot_id": run.universe_snapshot_id},
        "market_data": {"state": data_state, "witnesses": candles, "provider": ran_provider or s.provider, "configured_setting": s.provider,
                        "configured": s.provider in ("synthetic", "binance") or (s.provider == "fixture" and bool(s.fixture_dir)),
                        "events_24h": events, "last_event": None if last_err is None else {"ts": aware(last_err.ts).isoformat(), "kind": last_err.kind,
                                                                                          "endpoint": last_err.endpoint, "detail": last_err.detail}},
        "latest_signal": {"real": aware(last_sig.created_at).isoformat() if last_sig else None, "synthetic": aware(last_syn.created_at).isoformat() if last_syn else None,
                          "real_id": last_sig.signal_id if last_sig else None},
        "last_completed_candle": max((c["close"] for c in candles.values() if c["close"]), default=None),
        "order_book": {"state": UNKNOWN if book is None else (LIVE if 0 <= book_age <= book_limit else STALE), "age_s": book_age, "limit_s": book_limit,
                       "fetched_at": aware(book.fetched_at).isoformat() if book else None, "symbol": book.symbol if book else None,
                       "note": "newest STORED depth snapshot; a setup is gated on a snapshot fetched for it in the same cycle"},
        "config_version": cfg_version, "controls": controls, "alerts_enabled": bool(s.alerts_enabled) and controls.get("alerts_paused") != "on",
        "operator_channel": bool(s.telegram_bot_token and s.telegram_chat_id), "operator_channel_source": getattr(s, "telegram_source", ""), "outbox": outbox,
    }
