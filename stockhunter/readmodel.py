"""Read models shared by the dashboard pages and /api/v1/stocks/*, so a
page and an API reader can never disagree about the same row. Every
object says its freshness, its data timestamp, the provider delay and
that it is not executable.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta

from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from stockhunter import RULE
from stockhunter.clock import ET, aware
from stockhunter.config import family_label, load_thresholds
from stockhunter.models import (ShAlert, ShBar, ShCandidate, ShOutcome, ShScanRun, ShSignal, ShSignalEvent,
                                ShSubscription, ShUniverse)

SORT_KEYS = {"score": ShCandidate.score, "rvol": ShCandidate.rvol, "pct_change": ShCandidate.pct_change,
             "dollar_volume": ShCandidate.dollar_volume_today, "avg_dollar_volume": ShCandidate.avg_dollar_volume,
             "rr": ShCandidate.rr, "symbol": ShCandidate.symbol, "data_ts": ShCandidate.data_ts,
             "atr_5m": ShCandidate.atr_5m, "day_range_atr": ShCandidate.day_range_atr, "price": ShCandidate.price,
             "status": ShCandidate.status, "family": ShCandidate.family}
STATUSES = ("QUALIFIED", "MISSED", "CANDIDATE", "DUPLICATE_SETUP", "REJECTED", "STALE_DATA")
SIGNAL_STATUSES = ("ACTIVE", "COMPLETED", "INVALIDATED", "EXPIRED")
EVIDENCE_LUCK, EVIDENCE_EARLY, EVIDENCE_OK = "LUCK — n<20", "EARLY — judge at ~100", "SAMPLE OK"
VALIDATION_NOTE = ("UNVALIDATED RESEARCH — paper outcomes from closed bars, before costs; not a backtest; "
                   "thresholds UNTESTED until the harness writes a run id")


def _iso(dt: datetime | None) -> str | None:
    return aware(dt).isoformat() if dt else None


def _et(dt: datetime | None) -> str | None:
    return aware(dt).astimezone(ET).strftime("%Y-%m-%d %H:%M ET") if dt else None


def freshness_of(data_ts: datetime | None, now: datetime, delay_min: int, tf_min: int = 5, grace: float = 3.0) -> dict:
    if data_ts is None:
        return {"state": "UNKNOWN", "age_min": None, "limit_min": delay_min + tf_min + grace}
    age = round((aware(now) - aware(data_ts)).total_seconds() / 60, 1)
    limit = delay_min + tf_min + grace
    return {"state": "LIVE" if age <= limit else "STALE", "age_min": age, "limit_min": limit}


def evidence_label(n: int) -> str:
    return EVIDENCE_LUCK if n < 20 else EVIDENCE_EARLY if n < 100 else EVIDENCE_OK


def envelope(now: datetime, delay_min: int, source: str, **extra) -> dict:
    return {"rule": RULE, "as_of": aware(now).isoformat(), "data_source": source, "provider_delay_min": delay_min,
            "executable": False, "system": "stockhunter", **extra}


# ── runs ────────────────────────────────────────────────────────────────

def latest_run(db: Session, job: str = "scan") -> ShScanRun | None:
    return db.query(ShScanRun).filter_by(job=job).order_by(ShScanRun.started_at.desc()).first()


def latest_complete_run(db: Session) -> ShScanRun | None:
    return (db.query(ShScanRun).filter(ShScanRun.job == "scan", ShScanRun.status == "COMPLETE")
            .order_by(ShScanRun.started_at.desc()).first())


def run_dict(r: ShScanRun) -> dict:
    return {"run_id": r.run_id, "job": r.job, "tier": r.tier, "session_date": r.session_date.isoformat() if r.session_date else None,
            "started_at": _iso(r.started_at), "finished_at": _iso(r.finished_at), "data_ts": _iso(r.data_ts),
            "status": r.status, "reason": r.reason, "witness": r.witness, "counts": r.counts, "provider": r.provider,
            "config_version": r.config_version,
            "duration_s": round((aware(r.finished_at) - aware(r.started_at)).total_seconds(), 1) if r.finished_at else None}


def runs(db: Session, limit: int = 50) -> list[dict]:
    return [run_dict(r) for r in db.query(ShScanRun).order_by(ShScanRun.started_at.desc()).limit(limit).all()]


# ── candidates ──────────────────────────────────────────────────────────

def candidate_dict(c: ShCandidate, now: datetime) -> dict:
    return {
        "run_id": c.run_id, "symbol": c.symbol, "name": c.name, "family": c.family, "direction": c.direction,
        "test_data": (c.evidence.get("bars") or {}).get("source") == "synthetic",
        "status": c.status, "reject_reason": c.reject_reason, "session_tier": c.session_tier,
        "price": c.price, "data_ts": _iso(c.data_ts), "data_ts_et": _et(c.data_ts),
        "freshness": c.freshness, "age_min": c.age_min,
        "pct_change": c.pct_change, "rvol": c.rvol, "rvol_basis": c.rvol_basis,
        "avg_dollar_volume": c.avg_dollar_volume, "dollar_volume_today": c.dollar_volume_today,
        "atr_5m": c.atr_5m, "atr_1d": c.atr_1d, "day_range_atr": c.day_range_atr,
        "trend_1d": c.trend_1d, "confirmed_1h": c.confirmed_1h, "confirmed_1d": c.confirmed_1d, "vwap": c.vwap,
        "levels": {"entry": c.entry, "sl": c.sl, "tp1": c.tp1, "tp2": c.tp2, "rr": c.rr, "r": c.r_value,
                   "from_bars": (c.evidence.get("levels") or {}).get("from_bars")},
        "score": c.score, "score_label": "ORDERING ONLY", "signal_id": c.signal_id, "catalyst": c.catalyst,
        "evidence": {"family": c.evidence.get("family"), "all_families": c.evidence.get("all_families"),
                     "bars": c.evidence.get("bars"), "universe": c.evidence.get("universe"),
                     "problems": c.evidence.get("problems"), "config_version": c.evidence.get("config_version")},
        "created_at": _iso(c.created_at),
    }


def candidates(db: Session, now: datetime, run_id: str | None = None, direction: str = "", family: str = "",
               status: str = "", min_score: float | None = None, min_rvol: float | None = None,
               min_pct: float | None = None, min_dollar: float | None = None, min_rr: float | None = None,
               tier: str = "", confirmed_only: bool = False, q: str = "", sort: str = "score", order: str = "desc",
               limit: int = 100, offset: int = 0) -> tuple[list[dict], int, ShScanRun | None]:
    run = None
    if not run_id or run_id == "latest":
        run = latest_complete_run(db) or latest_run(db)
    else:
        run = db.query(ShScanRun).filter_by(run_id=run_id).first()
    if run is None:
        return [], 0, None
    qry = db.query(ShCandidate).filter(ShCandidate.run_id == run.run_id)
    if direction in ("BUY", "SELL"):
        qry = qry.filter(ShCandidate.direction == direction)
    if family:
        qry = qry.filter(ShCandidate.family == family)
    if status:
        wanted = [s_ for s_ in status.split(",") if s_ in STATUSES]
        if wanted:
            qry = qry.filter(ShCandidate.status.in_(wanted))
    if min_score is not None:
        qry = qry.filter(ShCandidate.score >= min_score)
    if min_rvol is not None:
        qry = qry.filter(ShCandidate.rvol >= min_rvol)
    if min_pct is not None:
        qry = qry.filter(func.abs(ShCandidate.pct_change) >= min_pct)
    if min_dollar is not None:
        qry = qry.filter(ShCandidate.avg_dollar_volume >= min_dollar)
    if min_rr is not None:
        qry = qry.filter(ShCandidate.rr >= min_rr)
    if tier:
        qry = qry.filter(ShCandidate.session_tier == tier)
    if confirmed_only:
        qry = qry.filter(ShCandidate.confirmed_1h.is_(True), ShCandidate.confirmed_1d.is_(True))
    if q:
        like = f"%{q.strip().upper()}%"
        qry = qry.filter(or_(ShCandidate.symbol.like(like), func.upper(ShCandidate.name).like(like)))
    total = qry.count()
    col = SORT_KEYS.get(sort, ShCandidate.score)
    qry = qry.order_by(col.asc().nulls_last() if order == "asc" else col.desc().nulls_last(), ShCandidate.symbol)
    rows = qry.offset(max(offset, 0)).limit(min(max(limit, 1), 500)).all()
    return [candidate_dict(c, now) for c in rows], total, run


def bars_for_chart(db: Session, symbol: str, session_date: date, daily_n: int = 40) -> dict:
    from stockhunter.bars import day_window, regular_only
    from stockhunter.clock import session_bounds, trading_days_back

    lo, hi = day_window(session_date)
    intra = regular_only(db.query(ShBar).filter(ShBar.symbol == symbol, ShBar.tf == "5m", ShBar.ts >= lo, ShBar.ts <= hi)
                         .order_by(ShBar.ts).all())
    dlo = session_bounds(trading_days_back(session_date, daily_n)[0])[0]
    daily = (db.query(ShBar).filter(ShBar.symbol == symbol, ShBar.tf == "1d", ShBar.ts >= dlo)
             .order_by(ShBar.ts).all())
    return {"5m": [{"ts": _iso(b.ts), "et": aware(b.ts).astimezone(ET).strftime("%H:%M"), "o": b.open, "h": b.high,
                    "l": b.low, "c": b.close, "v": b.volume} for b in intra],
            "1d": [{"ts": _iso(b.ts), "d": aware(b.ts).astimezone(ET).strftime("%m-%d"), "o": b.open, "h": b.high,
                    "l": b.low, "c": b.close, "v": b.volume} for b in daily],
            "source": intra[0].source if intra else (daily[0].source if daily else "")}


def candidate_detail(db: Session, run_id: str, symbol: str, family: str, now: datetime) -> dict | None:
    c = db.query(ShCandidate).filter_by(run_id=run_id, symbol=symbol, family=family).first()
    if c is None:
        return None
    run = db.query(ShScanRun).filter_by(run_id=run_id).first()
    d = candidate_dict(c, now)
    d["evidence"] = c.evidence
    d["run"] = run_dict(run) if run else None
    if run and run.session_date:
        d["chart"] = bars_for_chart(db, symbol, run.session_date)
    return d


# ── signals ─────────────────────────────────────────────────────────────

DECISIONS = {"WAITING_FOR_ENTRY": "WAIT FOR ENTRY", "TRIGGERED": "ENTRY REACHED (simulated)",
             "INVALIDATED": "INVALIDATED", "EXPIRED": "EXPIRED", "UNFILLED_LEGACY": "CLOSED — ENTRY NEVER VERIFIED"}


def decision_of(sg: ShSignal) -> str:
    """The one line a human reads (5.175). READY FOR REVIEW and WAIT FOR CONFIRMATION arrive with the gates (release B)."""
    es = sg.entry_state
    if sg.status == "ACTIVE":
        return DECISIONS.get(es or "", "UNCLASSIFIED (created before 5.175)")
    if es == "TRIGGERED":
        return {"COMPLETED": "COMPLETED", "INVALIDATED": "INVALIDATED AFTER ENTRY", "EXPIRED": "EXPIRED AFTER ENTRY"}.get(sg.status, sg.status)
    if es in ("INVALIDATED", "EXPIRED"):
        return f"{sg.status} — UNFILLED"
    if es == "UNFILLED_LEGACY":
        return DECISIONS[es]
    return f"{sg.status} (entry not classified)"


def signal_dict(sg: ShSignal, now: datetime) -> dict:
    result_valid = sg.entry_state == "TRIGGERED" and sg.result_r is not None
    return {
        "entry_state": sg.entry_state, "entry_state_at": _iso(sg.entry_state_at), "entry_state_reason": sg.entry_state_reason,
        "triggered_at": _iso(sg.triggered_at), "fill_price": sg.fill_price, "expires_at": _iso(sg.expires_at),
        "expires_at_et": _et(sg.expires_at), "decision": decision_of(sg),
        "data_label": sg.data_label or "UNKNOWN", "data_age_min": sg.data_age_min,
        "order_type": ("BUY STOP" if sg.direction == "BUY" else "SELL STOP"),
        "result_valid": result_valid,
        "result_note": ("" if result_valid else ("UNFILLED — entry never reached; no R" if sg.result_r is not None and sg.entry_state != "TRIGGERED"
                                                 else "")),
        "signal_id": sg.signal_id, "system": sg.system, "executable": False, "symbol": sg.symbol, "name": sg.name,
        "test_data": sg.data_source == "synthetic",
        "family": sg.family, "direction": sg.direction, "session_date": sg.session_date.isoformat(),
        "session_tier": sg.session_tier, "status": sg.status, "status_reason": sg.status_reason,
        "status_bar_ts": _iso(sg.status_bar_ts), "qualified_at": _iso(sg.qualified_at), "qualified_at_et": _et(sg.qualified_at),
        "freshness_at_read": freshness_of(sg.qualified_at, now, sg.provider_delay_min),
        "trigger_level": sg.trigger_level,
        "levels": {"entry": sg.entry, "sl": sg.sl, "tp1": sg.tp1, "tp2": sg.tp2, "rr": sg.rr, "r": sg.r_value},
        "atr_5m": sg.atr_5m, "price_at_qualify": sg.price_at_qualify, "rvol_at_qualify": sg.rvol_at_qualify,
        "pct_change_at_qualify": sg.pct_change_at_qualify, "score": sg.score, "score_label": "ORDERING ONLY",
        "confirmed_1h": sg.confirmed_1h, "confirmed_1d": sg.confirmed_1d, "updates": sg.updates,
        "tp1_reached": sg.tp1_reached, "result_r": sg.result_r, "data_source": sg.data_source,
        "provider_delay_min": sg.provider_delay_min, "config_version": sg.config_version,
        "alert_eligible": sg.alert_eligible, "alert_block_reason": sg.alert_block_reason,
        "first_run_id": sg.first_run_id, "last_run_id": sg.last_run_id,
        "created_at": _iso(sg.created_at), "updated_at": _iso(sg.updated_at),
    }


def signals(db: Session, now: datetime, status: str = "", since: datetime | None = None, direction: str = "",
            family: str = "", session_date: date | None = None, q: str = "", limit: int = 100, offset: int = 0) -> tuple[list[dict], int]:
    qry = db.query(ShSignal)
    if status:
        wanted = [s_ for s_ in status.split(",") if s_ in SIGNAL_STATUSES]
        if wanted:
            qry = qry.filter(ShSignal.status.in_(wanted))
    if since is not None:
        qry = qry.filter(ShSignal.created_at >= aware(since))
    if direction in ("BUY", "SELL"):
        qry = qry.filter(ShSignal.direction == direction)
    if family:
        qry = qry.filter(ShSignal.family == family)
    if session_date:
        qry = qry.filter(ShSignal.session_date == session_date)
    if q:
        qry = qry.filter(ShSignal.symbol.like(f"%{q.strip().upper()}%"))
    total = qry.count()
    rows = qry.order_by(ShSignal.created_at.desc()).offset(max(offset, 0)).limit(min(max(limit, 1), 500)).all()
    return [signal_dict(s_, now) for s_ in rows], total


def event_dict(e: ShSignalEvent) -> dict:
    return {"seq": e.seq, "kind": e.kind, "detail": e.detail, "levels": e.levels, "bar_ts": _iso(e.bar_ts),
            "bar_ts_et": _et(e.bar_ts), "run_id": e.run_id, "created_at": _iso(e.created_at)}


def alert_dict(a: ShAlert) -> dict:
    return {"id": a.id, "signal_id": a.signal_id, "event_seq": a.event_seq, "kind": a.kind, "recipient": a.recipient,
            "channel": a.channel, "status": a.status, "attempts": a.attempts, "last_error": a.last_error,
            "next_attempt_at": _iso(a.next_attempt_at), "sent_at": _iso(a.sent_at), "sent_at_et": _et(a.sent_at),
            "cap_day": a.cap_day.isoformat() if a.cap_day else None, "created_at": _iso(a.created_at),
            "created_at_et": _et(a.created_at), "text": a.text}


def outcome_dict(o: ShOutcome | None) -> dict | None:
    if o is None:
        return None
    return {"status": o.status, "horizons": o.horizons, "first_touch": o.first_touch, "mae_r": o.mae_r, "mfe_r": o.mfe_r,
            "result_r": o.result_r, "result_kind": o.result_kind, "bars_used": o.bars_used, "computed_at": _iso(o.computed_at),
            "note": "from closed bars only; paper; before costs"}


def _visible_alerts(db: Session, signal_id: str, viewer_user_id: int | None, is_admin: bool) -> list[ShAlert]:
    qry = db.query(ShAlert).filter(ShAlert.signal_id == signal_id)
    if is_admin:
        return qry.order_by(ShAlert.event_seq, ShAlert.recipient).all()
    if viewer_user_id is None:
        return []
    return qry.filter(ShAlert.user_id == viewer_user_id).order_by(ShAlert.event_seq).all()


def signal_detail(db: Session, signal_id: str, now: datetime, viewer_user_id: int | None = None,
                  is_admin: bool = False) -> dict | None:
    sg = db.query(ShSignal).filter_by(signal_id=signal_id).first()
    if sg is None:
        return None
    d = signal_dict(sg, now)
    d["evidence"] = sg.evidence
    d["events"] = [event_dict(e) for e in db.query(ShSignalEvent).filter_by(signal_id=signal_id).order_by(ShSignalEvent.seq).all()]
    d["alerts"] = [alert_dict(a) for a in _visible_alerts(db, signal_id, viewer_user_id, is_admin)]
    d["outcome"] = outcome_dict(db.query(ShOutcome).filter_by(signal_id=signal_id).first())
    d["chart"] = bars_for_chart(db, sg.symbol, sg.session_date)
    return d


# ── alerts ledger ───────────────────────────────────────────────────────

def alerts_for(db: Session, viewer_user_id: int | None, is_admin: bool, status: str = "", since: datetime | None = None,
               recipient: str = "me", limit: int = 100, offset: int = 0) -> tuple[list[dict], int]:
    qry = db.query(ShAlert)
    if recipient == "me" or not is_admin:
        if viewer_user_id is None:
            return [], 0
        qry = qry.filter(ShAlert.user_id == viewer_user_id)
    elif recipient == "operator":
        qry = qry.filter(ShAlert.recipient == "operator")
    if status:
        qry = qry.filter(ShAlert.status.in_(status.split(",")))
    if since is not None:
        qry = qry.filter(ShAlert.created_at >= aware(since))
    total = qry.count()
    rows = qry.order_by(ShAlert.created_at.desc()).offset(max(offset, 0)).limit(min(max(limit, 1), 500)).all()
    return [alert_dict(a) for a in rows], total


def cap_usage(db: Session, user_id: int, now: datetime, ceiling: int) -> dict:
    sub = db.query(ShSubscription).filter_by(user_id=user_id).first()
    day = aware(now).astimezone(ET).date()
    used = db.query(ShAlert).filter(ShAlert.user_id == user_id, ShAlert.kind == "NEW", ShAlert.cap_day == day,
                                    ShAlert.status != "CAPPED").count()
    capped = db.query(ShAlert).filter(ShAlert.user_id == user_id, ShAlert.cap_day == day, ShAlert.status == "CAPPED").count()
    cap = min(int(sub.max_per_day), ceiling) if sub else ceiling
    return {"day": day.isoformat(), "used": used, "cap": cap, "capped_today": capped,
            "resets": "midnight America/New_York", "counts": "NEW-setup alerts only; follow-ups ride free"}


# ── universe ────────────────────────────────────────────────────────────

def universe_dates(db: Session, limit: int = 30) -> list[date]:
    return [r[0] for r in db.query(ShUniverse.session_date).distinct().order_by(ShUniverse.session_date.desc()).limit(limit).all()]


def universe_rows(db: Session, session_date: date | None, admitted: str = "", q: str = "", limit: int = 500,
                  offset: int = 0) -> tuple[list[dict], int, date | None]:
    if session_date is None:
        dates = universe_dates(db, 1)
        session_date = dates[0] if dates else None
    if session_date is None:
        return [], 0, None
    qry = db.query(ShUniverse).filter(ShUniverse.session_date == session_date)
    if admitted == "yes":
        qry = qry.filter(ShUniverse.admitted.is_(True))
    elif admitted == "no":
        qry = qry.filter(ShUniverse.admitted.is_(False))
    if q:
        like = f"%{q.strip().upper()}%"
        qry = qry.filter(or_(ShUniverse.symbol.like(like), func.upper(ShUniverse.name).like(like)))
    total = qry.count()
    rows = qry.order_by(ShUniverse.admitted.desc(), ShUniverse.avg_dollar_volume_20d.desc().nulls_last(), ShUniverse.symbol) \
        .offset(max(offset, 0)).limit(min(max(limit, 1), 3000)).all()
    return [{"symbol": u.symbol, "name": u.name, "exchange": u.exchange, "type": u.type, "last_close": u.last_close,
             "avg_dollar_volume_20d": u.avg_dollar_volume_20d, "avg_shares_20d": u.avg_shares_20d, "n_days": u.n_days,
             "admitted": u.admitted, "reason": u.reason, "witness": u.witness, "rule": u.rule} for u in rows], total, session_date


def universe_summary(db: Session, session_date: date) -> dict:
    total = db.query(ShUniverse).filter_by(session_date=session_date).count()
    admitted = db.query(ShUniverse).filter_by(session_date=session_date, admitted=True).count()
    reasons = {}
    for reason, n in (db.query(ShUniverse.reason, func.count(ShUniverse.id))
                      .filter(ShUniverse.session_date == session_date, ShUniverse.admitted.is_(False))
                      .group_by(ShUniverse.reason).all()):
        key = reason.split(" — ")[0].split(" below")[0].split(" not in")[0]
        reasons[key] = reasons.get(key, 0) + n
    return {"session_date": session_date.isoformat(), "total": total, "admitted": admitted, "excluded_by": reasons}


# ── performance ─────────────────────────────────────────────────────────

def performance(db: Session, date_from: date | None = None, date_to: date | None = None) -> dict:
    qry = db.query(ShSignal).filter(ShSignal.result_r.isnot(None))
    if date_from:
        qry = qry.filter(ShSignal.session_date >= date_from)
    if date_to:
        qry = qry.filter(ShSignal.session_date <= date_to)
    sigs = qry.order_by(ShSignal.created_at).all()
    cells: dict[tuple[str, str], list[ShSignal]] = {}
    for sg in sigs:
        cells.setdefault((sg.family, sg.direction), []).append(sg)

    def stats(rows: list[ShSignal]) -> dict:
        n = len(rows)
        rs = [r.result_r for r in rows]
        wins = [r for r in rs if r > 0]
        losses = [r for r in rs if r <= 0]
        gross_w = sum(wins)
        gross_l = -sum(losses)
        pf = (gross_w / gross_l) if gross_l > 0 else (None if not wins else float("inf"))
        peak = cum = 0.0
        dd = 0.0
        for r in rs:
            cum += r
            peak = max(peak, cum)
            dd = min(dd, cum - peak)
        kinds = {}
        for r in rows:
            k = {"COMPLETED": "TP2" if r.result_r > 0 else "SL", "INVALIDATED": "INVALIDATED", "EXPIRED": "EXPIRED"}.get(r.status, r.status)
            kinds[k] = kinds.get(k, 0) + 1
        return {"n": n, "win_rate": round(len(wins) / n * 100, 1) if n else None,
                "profit_factor": (round(pf, 2) if pf not in (None, float("inf")) else ("inf" if pf == float("inf") else None)),
                "expectancy_r": round(sum(rs) / n, 3) if n else None, "max_drawdown_r": round(dd, 2) if n else None,
                "net_r": round(sum(rs), 2) if n else None, "by_kind": kinds, "evidence_label": evidence_label(n),
                "verdict": "CANNOT SEPARATE — n below the Evidence Law floor" if n < 20 else "research only — no harness verdict"}

    out_cells = []
    for (fam, dirn), rows in sorted(cells.items()):
        out_cells.append({"family": fam, "direction": dirn, **stats(rows)})
    by_dir = {}
    for dirn in ("BUY", "SELL"):
        rows = [s_ for s_ in sigs if s_.direction == dirn]
        by_dir[dirn] = stats(rows) if rows else {"n": 0, "evidence_label": evidence_label(0), "verdict": "no resolved signals"}
    total = stats(sigs) if sigs else {"n": 0, "evidence_label": evidence_label(0), "verdict": "no resolved signals"}
    pending = db.query(ShSignal).filter(ShSignal.result_r.is_(None)).count()
    return {"validation": VALIDATION_NOTE, "harness_run": None, "holdout": "not spent (no harness run yet)",
            "cells": out_cells, "by_direction": by_dir, "total": total, "pending_signals": pending,
            "from": date_from.isoformat() if date_from else None, "to": date_to.isoformat() if date_to else None}


def config_effective(cfg: dict | None = None) -> dict:
    cfg = cfg or load_thresholds()
    fams = {}
    for name, f in (cfg.get("families") or {}).items():
        fams[name] = {**f, "label": family_label(cfg, name)}
    return {"version": cfg["version"], "rule": cfg.get("rule"), "validated": bool(cfg.get("validated")),
            "validated_by_run": cfg.get("validated_by_run") or "", "families": fams, "coarse": cfg.get("coarse"),
            "levels": cfg.get("levels"), "freshness": cfg.get("freshness"), "score": cfg.get("score"), "alerts": cfg.get("alerts")}


def dashboard_counts(db: Session, run: ShScanRun | None) -> dict:
    if run is None:
        return {}
    out = {}
    for status, n in (db.query(ShCandidate.status, func.count(ShCandidate.id)).filter(ShCandidate.run_id == run.run_id)
                      .group_by(ShCandidate.status).all()):
        out[status] = n
    return out


def top_reject_reasons(db: Session, run: ShScanRun | None, limit: int = 5) -> list[tuple[str, int]]:
    if run is None:
        return []
    rows = (db.query(ShCandidate.reject_reason, func.count(ShCandidate.id))
            .filter(ShCandidate.run_id == run.run_id, ShCandidate.status != "QUALIFIED", ShCandidate.reject_reason != "")
            .group_by(ShCandidate.reject_reason).order_by(func.count(ShCandidate.id).desc()).limit(limit).all())
    return [(r, n) for r, n in rows]
