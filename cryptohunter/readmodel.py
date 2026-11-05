"""Read models shared by the dashboard pages and /api/v1/crypto-hunter/*,
so a page and an API reader can never disagree about the same row.
Every object says its data timestamp, its freshness, its source and
that it is not executable. All times are UTC.
"""
from __future__ import annotations

import statistics
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from cryptohunter import MARKET, RULE, SYSTEM
from cryptohunter.clock import aware, session_of, utc_day
from cryptohunter.config import family_label, load_thresholds
from cryptohunter.models import (ChAlert, ChCandidate, ChCandle, ChConfigChange, ChConfigVersion, ChOutcome, ChScanRun, ChSignal,
                                 ChSignalEvent, ChSubscription, ChUniverse, ChWatchlist)
from cryptohunter.outcomes import exit_kind
from cryptohunter.signals import TERMINAL

SORT_KEYS = {"score": ChCandidate.score, "rvol": ChCandidate.rvol, "pct_change": ChCandidate.pct_change_24h, "quote_volume": ChCandidate.quote_volume_24h,
             "spread": ChCandidate.spread_bps, "rr": ChCandidate.rr, "rr_net": ChCandidate.rr_net, "symbol": ChCandidate.symbol, "data_ts": ChCandidate.data_ts,
             "atr_1h": ChCandidate.atr_1h, "price": ChCandidate.price, "status": ChCandidate.status, "family": ChCandidate.family}
STATUSES = ("QUALIFIED", "WAITING_CONFIRMATION", "BLOCKED_DATA", "GATE_FAIL", "CONFLICT_REVIEW", "DAY_LIMIT", "MISSED", "WAIT_ENTRY", "CANDIDATE",
            "DUPLICATE_SETUP", "REJECTED", "STALE_DATA")
SIGNAL_STATUSES = ("NEW", "ACTIVE", "TRIGGERED", "COMPLETED", "INVALIDATED", "UNFILLED", "EXPIRED", "AMBIGUOUS")
EVIDENCE_LUCK, EVIDENCE_EARLY, EVIDENCE_OK = "LUCK — n<20", "EARLY — judge at ~100", "SAMPLE OK"
VALIDATION_NOTE = ("UNVALIDATED RESEARCH — paper outcomes from closed candles; costs are ESTIMATES; not a backtest; thresholds UNTESTED until the "
                   "harness writes a run id; no edge is claimed")


def _iso(dt: datetime | None) -> str | None:
    return aware(dt).isoformat() if dt else None


def _z(dt: datetime | None) -> str | None:
    return aware(dt).strftime("%Y-%m-%d %H:%M") + "Z" if dt else None


def evidence_label(n: int) -> str:
    return EVIDENCE_LUCK if n < 20 else EVIDENCE_EARLY if n < 100 else EVIDENCE_OK


def envelope(now: datetime, source: str, **extra) -> dict:
    return {"rule": RULE, "as_of": aware(now).isoformat(), "data_source": source, "market": MARKET, "executable": False, "system": SYSTEM, **extra}


def freshness_of(data_ts: datetime | None, now: datetime, tf_min: int = 5, grace: float = 3.0) -> dict:
    if data_ts is None:
        return {"state": "UNKNOWN", "age_min": None, "limit_min": tf_min + grace}
    age = round((aware(now) - aware(data_ts)).total_seconds() / 60, 1)
    return {"state": "LIVE" if age <= tf_min + grace else "STALE", "age_min": age, "limit_min": tf_min + grace}


# ── runs ────────────────────────────────────────────────────────────────

def latest_run(db: Session, job: str = "scan") -> ChScanRun | None:
    return db.query(ChScanRun).filter_by(job=job).order_by(ChScanRun.started_at.desc()).first()


def latest_complete_run(db: Session) -> ChScanRun | None:
    return db.query(ChScanRun).filter(ChScanRun.job == "scan", ChScanRun.status == "COMPLETE").order_by(ChScanRun.started_at.desc()).first()


def run_dict(r: ChScanRun) -> dict:
    return {"run_id": r.run_id, "job": r.job, "session": r.session, "utc_day": r.utc_day.isoformat() if r.utc_day else None, "started_at": _iso(r.started_at),
            "finished_at": _iso(r.finished_at), "data_ts": _iso(r.data_ts), "status": r.status, "reason": r.reason, "witness": r.witness, "counts": r.counts,
            "provider": r.provider, "config_version": r.config_version, "universe_snapshot_id": r.universe_snapshot_id,
            "duration_s": round((aware(r.finished_at) - aware(r.started_at)).total_seconds(), 1) if r.finished_at else None}


def runs(db: Session, limit: int = 50) -> list[dict]:
    return [run_dict(r) for r in db.query(ChScanRun).order_by(ChScanRun.started_at.desc()).limit(limit).all()]


# ── candidates ──────────────────────────────────────────────────────────

def candidate_dict(c: ChCandidate, now: datetime) -> dict:
    ev = c.evidence or {}
    return {"run_id": c.run_id, "symbol": c.symbol, "family": c.family, "direction": c.direction, "test_data": ev.get("source") == "synthetic",
            "status": c.status, "reject_reason": c.reject_reason, "session": c.session, "price": c.price, "data_ts": _iso(c.data_ts), "data_ts_z": _z(c.data_ts),
            "freshness": c.freshness, "age_min": c.age_min, "pct_change_24h": c.pct_change_24h, "rvol": c.rvol, "rvol_basis": c.rvol_basis,
            "quote_volume_24h": c.quote_volume_24h, "spread_bps": c.spread_bps, "atr_1h": c.atr_1h, "atr_15m": c.atr_15m, "atr_4h": c.atr_4h,
            "trend_4h": c.trend_4h, "trend_1h": c.trend_1h, "structure_15m": c.structure_15m, "market_regime": c.market_regime, "taker_buy_ratio": c.taker_buy_ratio,
            "order_type": c.order_type, "levels": {"entry": c.entry, "sl": c.sl, "tp1": c.tp1, "tp2": c.tp2, "rr": c.rr, "rr_net": c.rr_net, "r": c.r_value},
            "score": c.score, "score_label": "ORDERING ONLY", "signal_id": c.signal_id, "gates": ev.get("gates"), "cost": ev.get("cost"), "book": ev.get("book"),
            "evidence": {"family": ev.get("family"), "all_families": ev.get("all_families"), "candles": ev.get("candles"), "universe": ev.get("universe"),
                         "problems": ev.get("problems"), "config_version": ev.get("config_version"), "source": ev.get("source"), "data_label": ev.get("data_label")},
            "created_at": _iso(c.created_at)}


def candidates(db: Session, now: datetime, run_id: str | None = None, direction: str = "", family: str = "", status: str = "", min_score=None,
               min_rvol=None, min_rr_net=None, q: str = "", sort: str = "score", order: str = "desc", limit: int = 100, offset: int = 0):
    run = (latest_complete_run(db) or latest_run(db)) if (not run_id or run_id == "latest") else db.query(ChScanRun).filter_by(run_id=run_id).first()
    if run is None:
        return [], 0, None
    qry = db.query(ChCandidate).filter(ChCandidate.run_id == run.run_id)
    if direction in ("BUY", "SELL"):
        qry = qry.filter(ChCandidate.direction == direction)
    if family:
        qry = qry.filter(ChCandidate.family == family)
    if status:
        wanted = [s_ for s_ in status.split(",") if s_ in STATUSES]
        if wanted:
            qry = qry.filter(ChCandidate.status.in_(wanted))
    if min_score is not None:
        qry = qry.filter(ChCandidate.score >= min_score)
    if min_rvol is not None:
        qry = qry.filter(ChCandidate.rvol >= min_rvol)
    if min_rr_net is not None:
        qry = qry.filter(ChCandidate.rr_net >= min_rr_net)
    if q:
        qry = qry.filter(ChCandidate.symbol.like(f"%{q.strip().upper()}%"))
    total = qry.count()
    col = SORT_KEYS.get(sort, ChCandidate.score)
    qry = qry.order_by(col.asc().nulls_last() if order == "asc" else col.desc().nulls_last(), ChCandidate.symbol)
    rows = qry.offset(max(offset, 0)).limit(min(max(limit, 1), 500)).all()
    return [candidate_dict(c, now) for c in rows], total, run


def candles_for_chart(db: Session, symbol: str, end: datetime, n5: int = 288, n1h: int = 120) -> dict:
    c5 = db.query(ChCandle).filter(ChCandle.symbol == symbol, ChCandle.tf == "5m", ChCandle.open_time <= aware(end)).order_by(ChCandle.open_time.desc()).limit(n5).all()
    c1 = db.query(ChCandle).filter(ChCandle.symbol == symbol, ChCandle.tf == "1h", ChCandle.open_time <= aware(end)).order_by(ChCandle.open_time.desc()).limit(n1h).all()
    c5.reverse()
    c1.reverse()
    return {"5m": [{"ts": _iso(c.open_time), "t": aware(c.open_time).strftime("%H:%M"), "o": c.open, "h": c.high, "l": c.low, "c": c.close, "v": c.quote_volume} for c in c5],
            "1h": [{"ts": _iso(c.open_time), "t": aware(c.open_time).strftime("%m-%d %H"), "o": c.open, "h": c.high, "l": c.low, "c": c.close, "v": c.quote_volume} for c in c1],
            "source": c5[0].source if c5 else (c1[0].source if c1 else "")}


def candidate_detail(db: Session, run_id: str, symbol: str, family: str, now: datetime) -> dict | None:
    c = db.query(ChCandidate).filter_by(run_id=run_id, symbol=symbol, family=family).first()
    if c is None:
        return None
    run = db.query(ChScanRun).filter_by(run_id=run_id).first()
    d = candidate_dict(c, now)
    d["evidence"] = c.evidence
    d["run"] = run_dict(run) if run else None
    d["chart"] = candles_for_chart(db, symbol, c.data_ts or now)
    return d


# ── signals ─────────────────────────────────────────────────────────────

def decision_of(sg: ChSignal) -> str:
    if sg.status in ("NEW", "ACTIVE"):
        return "WAIT FOR ENTRY"
    if sg.status == "TRIGGERED":
        return "ENTRY REACHED (simulated) — in progress"
    if sg.status == "COMPLETED":
        return f"COMPLETED — {exit_kind(sg)}"
    if sg.status in ("INVALIDATED", "UNFILLED"):
        return f"{sg.status} — UNFILLED, no result"
    if sg.status == "EXPIRED":
        return "EXPIRED after entry — marked to the close (kept apart)"
    if sg.status == "AMBIGUOUS":
        return "AMBIGUOUS — no result claimed"
    return sg.status


def signal_dict(sg: ChSignal, now: datetime) -> dict:
    result_valid = sg.entry_state == "TRIGGERED" and sg.result_r is not None and sg.status in ("COMPLETED", "EXPIRED")
    ev = sg.evidence or {}
    cost = ev.get("cost") or {}
    return {"signal_id": sg.signal_id, "system": sg.system, "executable": False, "symbol": sg.symbol, "market": sg.market, "family": sg.family,
            "direction": sg.direction, "order_type": f"{sg.direction} {sg.order_type}", "order_kind": sg.order_type, "utc_day": sg.utc_day.isoformat(),
            "session": sg.session, "status": sg.status, "status_reason": sg.status_reason, "status_candle_ts": _iso(sg.status_candle_ts),
            "entry_state": sg.entry_state, "entry_state_reason": sg.entry_state_reason, "triggered_at": _iso(sg.triggered_at), "fill_price": sg.fill_price,
            "decision": decision_of(sg), "test_data": sg.data_source == "synthetic", "qualified_at": _iso(sg.qualified_at), "qualified_at_z": _z(sg.qualified_at),
            "created_at": _iso(sg.created_at), "created_at_z": _z(sg.created_at), "updated_at": _iso(sg.updated_at), "expires_at": _iso(sg.expires_at),
            "expires_at_z": _z(sg.expires_at), "max_hold_until": _iso(sg.max_hold_until), "freshness_at_read": freshness_of(sg.qualified_at, now),
            "level": sg.level, "invalidation": sg.invalidation,
            "levels": {"entry": sg.entry, "sl": sg.sl, "tp1": sg.tp1, "tp2": sg.tp2, "rr": sg.rr, "rr_net": sg.rr_net, "r": sg.r_value, "cost_r": sg.cost_r},
            "cost": cost, "tick_size": sg.tick_size, "price_at_qualify": sg.price_at_qualify, "atr_1h": sg.atr_1h, "atr_15m": sg.atr_15m,
            "rvol_at_qualify": sg.rvol_at_qualify, "spread_bps_at_qualify": sg.spread_bps_at_qualify, "market_regime": sg.market_regime,
            "trend_4h": sg.trend_4h, "trend_1h": sg.trend_1h, "score": sg.score, "score_label": "ORDERING ONLY", "revisions": sg.revisions,
            "tp1_reached": sg.tp1_reached, "result_r": sg.result_r, "result_valid": result_valid,
            "result_note": "" if result_valid else ("UNFILLED — entry never reached; no R" if sg.entry_state == "UNFILLED" else
                                                     "AMBIGUOUS — no result" if sg.status == "AMBIGUOUS" else ""),
            "exit_kind": exit_kind(sg) if sg.status in TERMINAL else None, "data_source": sg.data_source, "data_label": sg.data_label,
            "data_age_min": sg.data_age_min, "book_age_s": sg.book_age_s, "config_version": sg.config_version, "universe_snapshot_id": sg.universe_snapshot_id,
            "alert_eligible": sg.alert_eligible, "alert_block_reason": sg.alert_block_reason, "gates": ev.get("gates"), "first_run_id": sg.first_run_id,
            "last_run_id": sg.last_run_id}


def signals(db: Session, now: datetime, status: str = "", since: datetime | None = None, until: datetime | None = None, direction: str = "", family: str = "",
            session: str = "", data_label: str = "", regime: str = "", q: str = "", include_synthetic: bool = True, limit: int = 100, offset: int = 0):
    qry = db.query(ChSignal)
    if status:
        wanted = [s_ for s_ in status.split(",") if s_ in SIGNAL_STATUSES]
        if wanted:
            qry = qry.filter(ChSignal.status.in_(wanted))
    if since is not None:
        qry = qry.filter(ChSignal.created_at >= aware(since))
    if until is not None:
        qry = qry.filter(ChSignal.created_at <= aware(until))
    if direction in ("BUY", "SELL"):
        qry = qry.filter(ChSignal.direction == direction)
    if family:
        qry = qry.filter(ChSignal.family == family)
    if session:
        qry = qry.filter(ChSignal.session == session)
    if data_label:
        qry = qry.filter(ChSignal.data_label == data_label)
    if regime:
        qry = qry.filter(ChSignal.market_regime == regime)
    if q:
        qry = qry.filter(ChSignal.symbol.like(f"%{q.strip().upper()}%"))
    if not include_synthetic:
        qry = qry.filter(ChSignal.data_source != "synthetic")
    total = qry.count()
    rows = qry.order_by(ChSignal.created_at.desc()).offset(max(offset, 0)).limit(min(max(limit, 1), 500)).all()
    out = []
    outcomes = {o.signal_id: o for o in db.query(ChOutcome).filter(ChOutcome.signal_id.in_([r.signal_id for r in rows] or [""])).all()}
    alerted = {a.signal_id: a.status for a in db.query(ChAlert).filter(ChAlert.kind == "NEW", ChAlert.recipient == "operator",
                                                                     ChAlert.signal_id.in_([r.signal_id for r in rows] or [""])).all()}
    for r in rows:
        d = signal_dict(r, now)
        o = outcomes.get(r.signal_id)
        trade = ((o.horizons or {}).get("trade") or {}) if o else {}
        d["trade"] = trade
        d["alert_status"] = alerted.get(r.signal_id, "not alerted" if not r.alert_eligible else "no outbox row")
        out.append(d)
    return out, total


def event_dict(e: ChSignalEvent) -> dict:
    return {"seq": e.seq, "kind": e.kind, "detail": e.detail, "levels": e.levels, "candle_ts": _iso(e.candle_ts), "candle_ts_z": _z(e.candle_ts),
            "run_id": e.run_id, "created_at": _iso(e.created_at), "created_at_z": _z(e.created_at)}


def alert_dict(a: ChAlert) -> dict:
    return {"id": a.id, "signal_id": a.signal_id, "event_seq": a.event_seq, "kind": a.kind, "recipient": a.recipient, "channel": a.channel, "status": a.status,
            "attempts": a.attempts, "last_error": a.last_error, "next_attempt_at": _iso(a.next_attempt_at), "sent_at": _iso(a.sent_at), "sent_at_z": _z(a.sent_at),
            "cap_day": a.cap_day.isoformat() if a.cap_day else None, "created_at": _iso(a.created_at), "created_at_z": _z(a.created_at), "text": a.text}


def outcome_dict(o: ChOutcome | None) -> dict | None:
    if o is None:
        return None
    hz = dict(o.horizons or {})
    trade = hz.pop("trade", None)
    return {"status": o.status, "horizons": hz, "trade": trade, "first_touch": o.first_touch, "mae_r": o.mae_r, "mfe_r": o.mfe_r, "result_r": o.result_r,
            "result_kind": o.result_kind, "candles_used": o.candles_used, "computed_at": _iso(o.computed_at),
            "note": "from closed 5m candles only; paper; measured from the simulated fill; net = gross − cost ESTIMATE"}


def _visible_alerts(db: Session, signal_id: str, viewer_user_id: int | None, is_admin: bool) -> list[ChAlert]:
    qry = db.query(ChAlert).filter(ChAlert.signal_id == signal_id)
    if is_admin:
        return qry.order_by(ChAlert.event_seq, ChAlert.recipient).all()
    if viewer_user_id is None:
        return []
    return qry.filter(ChAlert.user_id == viewer_user_id).order_by(ChAlert.event_seq).all()


def signal_detail(db: Session, signal_id: str, now: datetime, viewer_user_id: int | None = None, is_admin: bool = False) -> dict | None:
    sg = db.query(ChSignal).filter_by(signal_id=signal_id).first()
    if sg is None:
        return None
    d = signal_dict(sg, now)
    d["evidence"] = sg.evidence
    d["events"] = [event_dict(e) for e in db.query(ChSignalEvent).filter_by(signal_id=signal_id).order_by(ChSignalEvent.seq).all()]
    d["alerts"] = [alert_dict(a) for a in _visible_alerts(db, signal_id, viewer_user_id, is_admin)]
    d["outcome"] = outcome_dict(db.query(ChOutcome).filter_by(signal_id=signal_id).first())
    d["chart"] = candles_for_chart(db, sg.symbol, now)
    return d


# ── cards ───────────────────────────────────────────────────────────────

def trade_card(db: Session, signal_id: str, now: datetime, cfg: dict | None = None) -> dict | None:
    sg = db.query(ChSignal).filter_by(signal_id=signal_id).first()
    if sg is None:
        return None
    cfg = cfg or load_thresholds()
    now = aware(now)
    d = signal_dict(sg, now)
    disp = cfg.get("display") or {}
    sign = 1 if sg.direction == "BUY" else -1
    ev = sg.evidence or {}
    m = ev.get("metrics") or {}
    cost = ev.get("cost") or {}
    book = ev.get("book") or {}
    risk = abs(sg.entry - sg.sl)
    is_limit = sg.order_type == "LIMIT"
    to_entry = sign * (sg.price_at_qualify - sg.entry) if is_limit else sign * (sg.entry - sg.price_at_qualify)
    age_now = round((now - aware(sg.qualified_at)).total_seconds() / 60, 1)   # the PLAN's age — information, never a block
    grace = float((cfg.get("freshness") or {}).get("candle_grace_min", 3))
    live_limit = 5 + grace + 2 * 5          # one candle + grace + two scan cadences — for the pair's NEWEST stored candle
    # the newest stored closed 5m candle of this pair, for "distance from the current verified reference price"
    last5 = db.query(ChCandle).filter(ChCandle.symbol == sg.symbol, ChCandle.tf == "5m").order_by(ChCandle.open_time.desc()).first()
    ref_price = last5.close if last5 else None
    ref_ts = aware(last5.open_time) + timedelta(minutes=5) if last5 else None
    ref_age = round((now - ref_ts).total_seconds() / 60, 1) if ref_ts else None
    # 2026-10-22 (production, QNTUSDT): the card judged the TRIGGER candle's age against the data limit, so every pending
    # card vanished 18 min after creation while its 4 h window was open and the lifecycle kept judging it. "Is the data
    # current now?" is a question about the pair's NEWEST stored closed candle; the plan's own age is displayed, not judged.
    stale_now = ref_age is None or ref_age > live_limit
    d.update({"card": {
        "market": "Binance SPOT", "broker_name": disp.get("broker_name", ""), "broker_symbol": (disp.get("broker_symbol_map") or {}).get(sg.symbol),
        "broker_note": disp.get("broker_note", ""), "timeframes": "4h structure · 1h context · 15m setup · 5m confirmation (closed candles)",
        "order_type": d["order_type"], "risk_distance": round(risk, 10), "risk_pct": round(risk / sg.entry * 100, 3) if sg.entry else None, "risk_r": 1.0,
        "tp1_distance": round(abs(sg.tp1 - sg.entry), 10), "tp1_r": round(abs(sg.tp1 - sg.entry) / risk, 2) if risk else None,
        "tp2_distance": round(abs(sg.tp2 - sg.entry), 10), "tp2_r": round(abs(sg.tp2 - sg.entry) / risk, 2) if risk else None,
        "rr_before_costs": sg.rr, "rr_after_costs": sg.rr_net, "cost": cost, "cost_label": cost.get("fee_label") or "costs UNKNOWN",
        "distance_to_entry_at_writing": round(to_entry, 10), "distance_to_entry_pct": round(to_entry / sg.price_at_qualify * 100, 3) if sg.price_at_qualify else None,
        "distance_to_entry_atr1h": round(to_entry / sg.atr_1h, 3) if sg.atr_1h else None,
        "reference_price_now": ref_price, "reference_price_ts": _z(ref_ts), "reference_age_min": ref_age,
        "distance_now": round((sign * (ref_price - sg.entry) if is_limit else sign * (sg.entry - ref_price)), 10) if ref_price else None,
        "atr_1h": sg.atr_1h, "atr_15m": sg.atr_15m, "atr_4h": m.get("atr_4h"), "extension_atr1h": m.get("extension_atr1h"),
        "rvol": sg.rvol_at_qualify, "rvol_basis": m.get("rvol_basis", ""), "taker_buy_ratio": m.get("taker_buy_ratio"),
        "regime": sg.market_regime, "trend_4h": sg.trend_4h, "trend_1h": sg.trend_1h, "structure_15m": m.get("structure_15m"),
        "spread_bps": sg.spread_bps_at_qualify, "book": book, "book_age_s": sg.book_age_s,
        "reason": ((ev.get("family") or {}).get("conditions") or []), "gates": ev.get("gates"),
        "expiry": d["expires_at_z"], "max_hold_until": _z(sg.max_hold_until),
        "cancel_if": [f"a 5m candle CLOSES through the invalidation level {sg.invalidation:.8g} before the entry is reached",
                      f"the entry window ends ({d['expires_at_z']})",
                      f"the pair's newest closed 5m candle is older than {live_limit:.0f} min when you look, or the last scan is not COMPLETE",
                      "the live spread is wider than the one recorded here, or the book has thinned"],
        "age_now_min": age_now, "plan_age_min": age_now, "stale_now": stale_now, "live_limit_min": live_limit,
        "decision": d["decision"] if (not stale_now or sg.status not in ("NEW", "ACTIVE")) else
        "BLOCKED — DATA NOT RELIABLE (this pair's newest closed candle is too old to act on now)",
        "position_hint": cost.get("position") or {},
    }})
    return d


def pending_check(c: dict, now: datetime, run_ok: bool, run_reason: str) -> str:
    k = c["card"]
    if not run_ok:
        return f"refresh failure — {run_reason}"
    if c["status"] not in ("NEW", "ACTIVE"):
        return f"{c['status']} — {c.get('status_reason') or 'not waiting for entry'}"
    if c["entry_state"] != "WAITING_FOR_ENTRY":
        return f"entry state {c['entry_state']} — not a waiting plan"
    if (c.get("data_label") or "UNKNOWN") not in ("LIVE", "SYNTHETIC", "FIXTURE"):
        return f"data label {c.get('data_label')} — not verified"
    if not c.get("expires_at"):
        return "no expiry window"
    if aware(now) >= datetime.fromisoformat(c["expires_at"]):
        return f"window ended {c['expires_at_z']}"
    if k["stale_now"]:
        return f"newest closed 5m candle of this pair is {k['reference_age_min']} min old (limit {k['live_limit_min']}) — too stale to act on"
    if k.get("distance_now") is not None and k["distance_now"] < 0:
        return "MISSED — DO NOT CHASE: the price has passed the entry since the plan was written"
    return ""


def session_cards(db: Session, now: datetime, cfg: dict | None = None, limit: int = 60, show_all: bool = False) -> dict:
    now = aware(now)
    cfg = cfg or load_thresholds()
    max_pending = int((cfg.get("limits") or {}).get("max_pending_cards", 4))
    recent = db.query(ChScanRun).filter(ChScanRun.job == "scan", ChScanRun.started_at <= now).order_by(ChScanRun.started_at.desc()).limit(2).all()
    run = recent[0] if recent else None
    if run is not None and run.status == "RUNNING" and (now - aware(run.started_at)).total_seconds() < 600 and len(recent) > 1:
        run = recent[1]
    run_ok, run_reason = True, ""
    if run is None:
        run_ok, run_reason = False, "no scan has run"
    elif run.status == "RUNNING":
        run_ok, run_reason = False, f"last scan {run.run_id} has been RUNNING since {_z(run.started_at)} — abandoned or stuck"
    elif run.status != "COMPLETE":
        run_ok, run_reason = False, f"last scan {run.run_id} is {run.status}: {run.reason or ''}"[:160]
    else:
        grace = float((cfg.get("freshness") or {}).get("candle_grace_min", 3))
        limit_min = 5 + grace + 10
        d_age = round((now - aware(run.data_ts)).total_seconds() / 60, 1) if run.data_ts else None
        if d_age is None or d_age > limit_min:
            run_ok, run_reason = False, f"last scan's data is {d_age} min old (limit {limit_min})"
    day = utc_day(now)
    base_q = db.query(ChSignal).filter(or_(ChSignal.status.notin_(TERMINAL), ChSignal.utc_day >= day - timedelta(days=1)))
    sigs = base_q.order_by(ChSignal.created_at.desc()).limit(limit).all()
    alerted = {a.signal_id for a in db.query(ChAlert.signal_id).filter(ChAlert.kind == "NEW", ChAlert.status.in_(("PENDING", "SENDING", "SENT")),
                                                                      ChAlert.signal_id.in_([s.signal_id for s in sigs] or [""])).all()}
    cards = []
    for sg in sigs:
        d = trade_card(db, sg.signal_id, now, cfg)
        d["alerted"] = sg.signal_id in alerted
        d["chain"] = [event_dict(e) for e in db.query(ChSignalEvent).filter_by(signal_id=sg.signal_id).order_by(ChSignalEvent.seq).all()]
        d["last_judged_candle_z"] = next((e["candle_ts_z"] for e in reversed(d["chain"]) if e["candle_ts_z"]), None)
        d["pending_block"] = pending_check(d, now, run_ok, run_reason)
        d["valid"] = d["pending_block"] == ""
        cards.append(d)
    pending = sorted([c for c in cards if c["valid"]], key=lambda c: (not c["alerted"], -(c.get("score") or 0)))
    for c in pending[max_pending:]:
        c["valid"], c["pending_block"] = False, f"beyond the best {max_pending} pending cards by score (ordering only)"
    pending = pending[:max_pending]
    in_progress = [c for c in cards if c["status"] == "TRIGGERED"]
    gone = [c for c in cards if c not in pending and c not in in_progress]
    today_new = db.query(ChSignal).filter(ChSignal.utc_day == day, ChSignal.data_source != "synthetic").count()
    today_alerted = (db.query(func.count(func.distinct(ChAlert.signal_id))).filter(ChAlert.kind == "NEW", ChAlert.cap_day == day,
                                                                                  ChAlert.status.in_(("PENDING", "SENDING", "SENT"))).scalar() or 0)
    counts = {"shown": len(cards), "pending": len(pending), "in_progress": len(in_progress), "gone": len(gone), "today_new_setups": today_new,
              "today_alerted": today_alerted, "day_limit": int((cfg.get("limits") or {}).get("max_new_setups_per_utc_day", 0) or 0),
              "alert_cap": int((cfg.get("limits") or {}).get("max_new_alerts_per_utc_day", 5)), "run_qualified": (run.counts or {}).get("qualified") if run else None}
    return {"utc_day": day.isoformat(), "session": session_of(now, cfg.get("sessions")), "written_at": _iso(now), "written_at_z": _z(now), "max_pending": max_pending,
            "run": None if run is None else {"run_id": run.run_id, "status": run.status, "started_at_z": _z(run.started_at), "data_ts_z": _z(run.data_ts),
                                             "ok": run_ok, "reason": run_reason, "market": (run.witness or {}).get("market", {}).get("regime")},
            "pending": pending, "in_progress": in_progress, "gone": gone if show_all else [], "all_cards": cards, "show_all": show_all, "counts": counts,
            "rule": "crypto-session-cards-v1"}


# ── alerts ──────────────────────────────────────────────────────────────

def alerts_for(db: Session, viewer_user_id: int | None, is_admin: bool, status: str = "", since: datetime | None = None, recipient: str = "me",
               limit: int = 100, offset: int = 0):
    qry = db.query(ChAlert)
    if recipient == "me" or not is_admin:
        if viewer_user_id is None:
            return [], 0
        qry = qry.filter(ChAlert.user_id == viewer_user_id)
    elif recipient == "operator":
        qry = qry.filter(ChAlert.recipient == "operator")
    if status:
        qry = qry.filter(ChAlert.status.in_(status.split(",")))
    if since is not None:
        qry = qry.filter(ChAlert.created_at >= aware(since))
    total = qry.count()
    rows = qry.order_by(ChAlert.created_at.desc()).offset(max(offset, 0)).limit(min(max(limit, 1), 500)).all()
    return [alert_dict(a) for a in rows], total


def cap_usage(db: Session, user_id: int | None, now: datetime, ceiling: int, scanner_cap: int) -> dict:
    day = utc_day(now)
    used_global = (db.query(func.count(func.distinct(ChAlert.signal_id))).filter(ChAlert.kind == "NEW", ChAlert.cap_day == day,
                                                                                ChAlert.status.notin_(("CAPPED", "SUPPRESSED"))).scalar() or 0)
    capped_global = db.query(ChAlert).filter(ChAlert.cap_day == day, ChAlert.status == "CAPPED").count()
    suppressed = db.query(ChAlert).filter(ChAlert.cap_day == day, ChAlert.status == "SUPPRESSED").count()
    out = {"day": day.isoformat(), "scanner_used": used_global, "scanner_cap": scanner_cap, "capped_today": capped_global, "suppressed_today": suppressed,
           "resets": "midnight UTC", "counts": "NEW-setup alerts only; lifecycle follow-ups ride free"}
    if user_id is not None:
        sub = db.query(ChSubscription).filter_by(user_id=user_id).first()
        out["used"] = db.query(ChAlert).filter(ChAlert.user_id == user_id, ChAlert.kind == "NEW", ChAlert.cap_day == day,
                                               ChAlert.status.notin_(("CAPPED", "SUPPRESSED"))).count()
        out["cap"] = min(int(sub.max_per_day), ceiling, scanner_cap) if sub else min(ceiling, scanner_cap)
    return out


# ── universe ────────────────────────────────────────────────────────────

def universe_snapshots(db: Session, limit: int = 30) -> list[dict]:
    rows = (db.query(ChUniverse.snapshot_id, func.min(ChUniverse.built_at), func.count(ChUniverse.id), func.sum(func.cast(ChUniverse.admitted, __import__("sqlalchemy").Integer)))
            .group_by(ChUniverse.snapshot_id).order_by(func.min(ChUniverse.built_at).desc()).limit(limit).all())
    return [{"snapshot_id": r[0], "built_at": _iso(r[1]), "rows": r[2], "admitted": int(r[3] or 0)} for r in rows]


def universe_rows(db: Session, snapshot_id: str | None, admitted: str = "", q: str = "", limit: int = 500, offset: int = 0):
    if not snapshot_id:
        snaps = universe_snapshots(db, 1)
        snapshot_id = snaps[0]["snapshot_id"] if snaps else None
    if not snapshot_id:
        return [], 0, None
    qry = db.query(ChUniverse).filter(ChUniverse.snapshot_id == snapshot_id)
    if admitted == "yes":
        qry = qry.filter(ChUniverse.admitted.is_(True))
    elif admitted == "no":
        qry = qry.filter(ChUniverse.admitted.is_(False))
    if q:
        qry = qry.filter(ChUniverse.symbol.like(f"%{q.strip().upper()}%"))
    total = qry.count()
    rows = qry.order_by(ChUniverse.admitted.desc(), ChUniverse.quote_volume_24h.desc().nulls_last(), ChUniverse.symbol).offset(max(offset, 0)).limit(min(max(limit, 1), 3000)).all()
    return [{"symbol": u.symbol, "base": u.base, "quote": u.quote, "market": u.market, "status": u.status, "spot_allowed": u.spot_allowed, "tick_size": u.tick_size,
             "last_price": u.last_price, "quote_volume_24h": u.quote_volume_24h, "base_volume_24h": u.base_volume_24h, "n_trades_24h": u.n_trades_24h,
             "spread_bps": u.spread_bps, "volatility_24h_pct": u.volatility_24h_pct, "history_days": u.history_days, "last_data_ts": _iso(u.last_data_ts),
             "last_data_ts_z": _z(u.last_data_ts), "data_quality": u.data_quality, "admitted": u.admitted, "reason": u.reason, "witness": u.witness,
             "rule": u.rule, "rule_version": u.rule_version, "built_at": _iso(u.built_at)} for u in rows], total, snapshot_id


def rejection_key(reason: str) -> str:
    """The RULE that excluded a pair, never the pair's own numbers (so the summary line reads 'spread 41', not 41 keys)."""
    r = reason or ""
    if r.startswith("base ") and "(" in r:
        return r[r.index("(") + 1:r.rindex(")")].split(" — ")[0]       # stablecoin / fiat / wrapped twin · tokenized stock
    if r.startswith("status "):
        return "status not TRADING"
    if r.startswith("only ") and "history" in r:
        return "history under the minimum"
    if r.startswith("beyond the"):
        return "beyond the liquidity rank"
    if r.startswith("ticker data"):
        return "ticker stale"
    for word in ("24h quote volume", "spread", "leveraged token", "no 24h ticker", "no book ticker", "history not checked", "spot trading not allowed",
                 "symbol outside Binance", "symbol on the exclusion list"):
        if r.startswith(word):
            return word
    return r.split(" — ")[0][:40]


def universe_summary(db: Session, snapshot_id: str) -> dict:
    total = db.query(ChUniverse).filter_by(snapshot_id=snapshot_id).count()
    admitted = db.query(ChUniverse).filter_by(snapshot_id=snapshot_id, admitted=True).count()
    reasons: dict[str, int] = {}
    for reason, n in db.query(ChUniverse.reason, func.count(ChUniverse.id)).filter(ChUniverse.snapshot_id == snapshot_id, ChUniverse.admitted.is_(False)).group_by(ChUniverse.reason).all():
        reasons[rejection_key(reason)] = reasons.get(rejection_key(reason), 0) + n
    built = db.query(func.min(ChUniverse.built_at)).filter(ChUniverse.snapshot_id == snapshot_id).scalar()
    return {"snapshot_id": snapshot_id, "built_at": _iso(built), "total": total, "admitted": admitted, "excluded_by": reasons}


# ── performance ─────────────────────────────────────────────────────────

def _resolved(sigs: list[ChSignal]) -> list[ChSignal]:
    return [s_ for s_ in sigs if s_.entry_state == "TRIGGERED" and s_.status in ("COMPLETED", "EXPIRED") and s_.result_r is not None]


def _stats(rows: list[ChSignal], outcomes: dict) -> dict:
    n = len(rows)
    rs = [r.result_r for r in rows]
    nets = [((outcomes.get(r.signal_id).horizons or {}).get("trade") or {}).get("net_r") for r in rows if outcomes.get(r.signal_id)]
    nets = [x for x in nets if x is not None]
    costs = [r.cost_r for r in rows if r.cost_r is not None]
    wins = [r for r in rs if r > 0.05]
    losses = [r for r in rs if r < -0.05]
    gl = -sum(losses)
    pf = round(sum(wins) / gl, 2) if (gl > 0 and n >= 20) else None
    peak = cum = dd = 0.0
    for r in rs:
        cum += r
        peak = max(peak, cum)
        dd = min(dd, cum - peak)
    by_exit: dict[str, int] = {}
    for r in rows:
        k = exit_kind(r)
        by_exit[k] = by_exit.get(k, 0) + 1
    st = [r.result_r for r in rows if exit_kind(r) in ("TP2", "SL")]
    st_w = sum(1 for r in st if r > 0.05)
    return {"n": n, "wins": len(wins), "losses": len(losses), "breakeven": n - len(wins) - len(losses),
            "win_rate_pct": round(len(wins) / n * 100, 1) if n else None, "win_rate_denominator": n,
            "mean_r": round(sum(rs) / n, 3) if n else None, "median_r": round(statistics.median(rs), 3) if n else None,
            "gross_r": round(sum(rs), 2) if n else None, "cost_r_total": round(sum(costs), 3) if costs else None, "n_with_cost_model": len(nets),
            "net_r": round(sum(nets), 2) if nets else None, "expectancy_gross_r": round(sum(rs) / n, 3) if n else None,
            "expectancy_net_r": round(sum(nets) / len(nets), 3) if nets else None,
            "profit_factor": pf, "profit_factor_note": "" if pf is not None else "needs ≥ 20 resolved and a losing side",
            "max_drawdown_r": round(dd, 2) if n >= 20 else None, "max_drawdown_note": "" if n >= 20 else "sequence too short for a valid drawdown",
            "by_exit": dict(sorted(by_exit.items())),
            "stop_target_only": {"n": len(st), "wins": st_w, "losses": sum(1 for r in st if r < -0.05), "win_rate_pct": round(st_w / len(st) * 100, 1) if st else None,
                                 "mean_r": round(sum(st) / len(st), 3) if st else None, "label": evidence_label(len(st))},
            "label": evidence_label(n), "verdict": "CANNOT SEPARATE — n below the Evidence Law floor" if n < 20 else "research only — no harness verdict"}


def performance(db: Session, date_from: date | None = None, date_to: date | None = None, include_synthetic: bool = False) -> dict:
    qry = db.query(ChSignal)
    if not include_synthetic:
        qry = qry.filter(ChSignal.data_source != "synthetic")
    if date_from:
        qry = qry.filter(ChSignal.utc_day >= date_from)
    if date_to:
        qry = qry.filter(ChSignal.utc_day <= date_to)
    sigs = qry.order_by(ChSignal.created_at).all()
    outcomes = {o.signal_id: o for o in db.query(ChOutcome).filter(ChOutcome.signal_id.in_([s_.signal_id for s_ in sigs] or [""])).all()}
    resolved = _resolved(sigs)
    cells = []
    groups: dict[tuple[str, str], list[ChSignal]] = {}
    for sg in resolved:
        groups.setdefault((sg.family, sg.direction), []).append(sg)
    for (fam, dirn), rows in sorted(groups.items()):
        cells.append({"family": fam, "direction": dirn, **_stats(rows, outcomes)})
    by_dir = {d: _stats([s_ for s_ in resolved if s_.direction == d], outcomes) for d in ("BUY", "SELL")}
    return {"validation": VALIDATION_NOTE, "harness_run": None, "holdout": "not spent (no harness run yet)", "cells": cells, "by_direction": by_dir,
            "total": _stats(resolved, outcomes), "signals": len(sigs), "open": sum(1 for s_ in sigs if s_.status not in TERMINAL),
            "unfilled": sum(1 for s_ in sigs if s_.entry_state == "UNFILLED"), "ambiguous": sum(1 for s_ in sigs if s_.status == "AMBIGUOUS"),
            "from": date_from.isoformat() if date_from else None, "to": date_to.isoformat() if date_to else None}


def performance_7d(db: Session, now: datetime, days: int = 7, include_synthetic: bool = False) -> dict:
    now = aware(now)
    d_to = utc_day(now)
    d_from = d_to - timedelta(days=days - 1)
    q = db.query(ChSignal).filter(ChSignal.utc_day >= d_from, ChSignal.utc_day <= d_to)
    if not include_synthetic:
        q = q.filter(ChSignal.data_source != "synthetic")
    sigs = q.order_by(ChSignal.created_at).all()
    runs_ = db.query(ChScanRun).filter(ChScanRun.job == "scan", ChScanRun.utc_day >= d_from, ChScanRun.utc_day <= d_to).all()
    run_ids = [r.run_id for r in runs_]
    cand_by_status: dict[str, int] = {}
    reject_by_gate: dict[str, int] = {}
    if run_ids:
        for st, n in db.query(ChCandidate.status, func.count(ChCandidate.id)).filter(ChCandidate.run_id.in_(run_ids)).group_by(ChCandidate.status).all():
            cand_by_status[st] = n
        for key, n in (db.query(rejection_key_expr().label("k"), func.count(ChCandidate.id))
                       .filter(ChCandidate.run_id.in_(run_ids), ChCandidate.status.notin_(("QUALIFIED", "CANDIDATE"))).group_by("k")
                       .order_by(func.count(ChCandidate.id).desc()).all()):
            reject_by_gate[key] = n
    outcomes = {o.signal_id: o for o in db.query(ChOutcome).filter(ChOutcome.signal_id.in_([s_.signal_id for s_ in sigs] or [""])).all()}
    ids = [s_.signal_id for s_ in sigs] or [""]
    alerted = {a.signal_id for a in db.query(ChAlert.signal_id).filter(ChAlert.kind == "NEW", ChAlert.status == "SENT", ChAlert.recipient == "operator", ChAlert.signal_id.in_(ids)).all()}
    capped = db.query(ChAlert).filter(ChAlert.kind == "NEW", ChAlert.status == "CAPPED", ChAlert.signal_id.in_(ids)).count()
    suppressed = db.query(ChAlert).filter(ChAlert.kind == "NEW", ChAlert.status == "SUPPRESSED", ChAlert.signal_id.in_(ids)).count()
    entered = [s_ for s_ in sigs if s_.entry_state == "TRIGGERED"]
    unfilled = [s_ for s_ in sigs if s_.entry_state == "UNFILLED"]
    waiting = [s_ for s_ in sigs if s_.status in ("NEW", "ACTIVE")]
    open_trades = [s_ for s_ in entered if s_.status == "TRIGGERED"]
    resolved = _resolved(sigs)
    ambiguous = [s_ for s_ in sigs if s_.status == "AMBIGUOUS"]
    st = _stats(resolved, outcomes)
    hits = {"TP1": sum(1 for s_ in entered if s_.tp1_reached), "TP2": sum(1 for s_ in resolved if exit_kind(s_) == "TP2"),
            "SL": sum(1 for s_ in resolved if exit_kind(s_) == "SL"), "EXPIRED_MTM": sum(1 for s_ in resolved if exit_kind(s_) == "EXPIRED_MTM")}
    t_entry = [x for x in (((outcomes.get(s_.signal_id).horizons or {}).get("trade") or {}).get("time_to_entry_min") for s_ in entered if outcomes.get(s_.signal_id)) if x is not None]
    t_out = [x for x in (((outcomes.get(s_.signal_id).horizons or {}).get("trade") or {}).get("time_to_outcome_min") for s_ in resolved if outcomes.get(s_.signal_id)) if x is not None]

    def cell(rows):
        rr = _resolved(rows)
        return {"signals": len(rows), "resolved": len(rr), "wins": sum(1 for r in rr if r.result_r > 0.05), "losses": sum(1 for r in rr if r.result_r < -0.05),
                "mean_r": round(sum(r.result_r for r in rr) / len(rr), 3) if rr else None, "label": evidence_label(len(rr))}

    by = {}
    for key, fn in (("family", lambda s_: s_.family), ("direction", lambda s_: s_.direction), ("pair", lambda s_: s_.symbol), ("session", lambda s_: s_.session or "?"),
                    ("regime", lambda s_: s_.market_regime or "?")):
        groups: dict[str, list] = {}
        for s_ in sigs:
            groups.setdefault(fn(s_), []).append(s_)
        by[key] = {k: cell(v) for k, v in sorted(groups.items())}
    n = st["n"]
    return {"rule": "crypto-performance-7d-v1", "from": d_from.isoformat(), "to": d_to.isoformat(), "written_at": _iso(now),
            "label": "PRELIMINARY — n below the Evidence Law floor; no edge is claimed" if n < 20 else ("EARLY — judge at ~100; no edge is claimed" if n < 100 else
                                                                                                        "SAMPLE OK — still research, no harness verdict"),
            "candidates": {"runs": len(runs_), "total": sum(cand_by_status.values()), "by_status": cand_by_status, "rejections_by_gate": reject_by_gate},
            "signals": {"qualified": len(sigs), "alerted_operator_sent": len(alerted), "alerts_capped": capped, "alerts_suppressed": suppressed, "entered": len(entered),
                        "waiting": len(waiting), "unfilled": len(unfilled), "open": len(open_trades), "resolved": n, "ambiguous": len(ambiguous),
                        "invalidated": sum(1 for s_ in sigs if s_.status == "INVALIDATED"), "expired_unfilled": sum(1 for s_ in sigs if s_.status == "UNFILLED"),
                        "expired_after_entry": sum(1 for s_ in sigs if s_.status == "EXPIRED"),
                        "by_status": {k: sum(1 for s_ in sigs if s_.status == k) for k in sorted({s_.status for s_ in sigs})}},
            "resolved": {**st, "hits": hits, "avg_time_to_entry_min": round(sum(t_entry) / len(t_entry), 1) if t_entry else None,
                         "avg_time_to_outcome_min": round(sum(t_out) / len(t_out), 1) if t_out else None},
            "by": by,
            "data_quality": {"blocked_data_candidates": cand_by_status.get("BLOCKED_DATA", 0), "stale_candidates": cand_by_status.get("STALE_DATA", 0),
                             "rejected_integrity": sum(1 for r in runs_ for k, v in ((r.counts or {}).get("rejected_by") or {}).items() if k == "candle integrity" for _ in range(v)),
                             "stale_or_incomplete_runs": sum(1 for r in runs_ if r.status in ("STALE", "INCOMPLETE")),
                             "skipped_runs": sum(1 for r in runs_ if r.status == "SKIPPED"), "ambiguous_outcomes": len(ambiguous)},
            "notes": ["unfilled plans are neither wins nor losses", "synthetic rows are excluded", "costs are ESTIMATES (fees + live spread + slippage)",
                      "EXPIRED exits after entry are marked to the candle close (MTM) and counted apart from stop/target exits",
                      "thresholds UNTESTED; the harness has not run; no edge is claimed"]}


def rejection_key_expr():
    from sqlalchemy import case

    rr = ChCandidate.reject_reason
    return case((rr.like("gate A%"), "gate A data"), (rr.like("gate B%"), "gate B context"), (rr.like("gate C%"), "gate C confirmation"),
                (rr.like("gate D%"), "gate D volume/liquidity"), (rr.like("gate E%"), "gate E levels/costs"),
                (ChCandidate.status == "MISSED", case((rr.like("%past the STOP%"), "MISSED: past entry"), (rr.like("%beyond the LIMIT%"), "MISSED: through the limit"),
                                                      (rr.like("%beyond TP1%"), "MISSED: target passed"), else_="MISSED: other")),
                (rr.like("candle integrity%"), "candle integrity"), (rr.like("%missing candle%"), "candle gap"), else_=ChCandidate.status)


def report_as_of(d: str | date) -> datetime:
    d = date.fromisoformat(d) if isinstance(d, str) else d
    return datetime(d.year, d.month, d.day, 23, 59, 59, tzinfo=timezone.utc)


# ── config ──────────────────────────────────────────────────────────────

def config_effective(cfg: dict | None = None) -> dict:
    cfg = cfg or load_thresholds()
    fams = {name: {**f, "label": family_label(cfg, name)} for name, f in (cfg.get("families") or {}).items()}
    return {"version": cfg["version"], "rule": cfg.get("rule"), "validated": bool(cfg.get("validated")), "validated_by_run": cfg.get("validated_by_run") or "",
            "market": cfg.get("market"), "timeframes": cfg.get("timeframes"), "families": fams, "context": cfg.get("context"), "gates": cfg.get("gates"),
            "costs": cfg.get("costs"), "levels": cfg.get("levels"), "freshness": cfg.get("freshness"), "sessions": cfg.get("sessions"),
            "trading_windows": cfg.get("trading_windows"), "limits": cfg.get("limits"), "score": cfg.get("score"), "display": cfg.get("display"),
            "investment": cfg.get("investment")}


def config_changes(db: Session, limit: int = 50) -> list[dict]:
    rows = db.query(ChConfigChange).order_by(ChConfigChange.created_at.desc()).limit(limit).all()
    return [{"created_at": _iso(r.created_at), "created_at_z": _z(r.created_at), "key": r.key, "old": r.old_value, "new": r.new_value, "reason": r.reason,
             "actor": r.actor, "from_version": r.from_version, "to_version": r.to_version} for r in rows]


def config_versions(db: Session, limit: int = 10) -> list[dict]:
    return [{"version": v.version, "loaded_at": _iso(v.loaded_at), "validated_by_run": v.validated_by_run, "note": v.note}
            for v in db.query(ChConfigVersion).order_by(ChConfigVersion.loaded_at.desc()).limit(limit).all()]


def dashboard_counts(db: Session, run: ChScanRun | None) -> dict:
    if run is None:
        return {}
    return {st: n for st, n in db.query(ChCandidate.status, func.count(ChCandidate.id)).filter(ChCandidate.run_id == run.run_id).group_by(ChCandidate.status).all()}


def top_reject_reasons(db: Session, run: ChScanRun | None, limit: int = 5) -> list[tuple[str, int]]:
    if run is None:
        return []
    rows = (db.query(ChCandidate.reject_reason, func.count(ChCandidate.id)).filter(ChCandidate.run_id == run.run_id, ChCandidate.status != "QUALIFIED",
                                                                                    ChCandidate.reject_reason != "").group_by(ChCandidate.reject_reason)
            .order_by(func.count(ChCandidate.id).desc()).limit(limit).all())
    return [(r, n) for r, n in rows]


# ── investment ──────────────────────────────────────────────────────────

def watchlist_rows(db: Session, user_id: int, now: datetime) -> list[dict]:
    from cryptohunter.investment import revisions

    out = []
    for w in db.query(ChWatchlist).filter_by(user_id=user_id).order_by(ChWatchlist.updated_at.desc()).all():
        revs = revisions(db, w)
        cur = revs[-1] if revs else None
        out.append({"id": w.id, "asset": w.asset, "symbol": w.symbol, "horizon": w.horizon, "verdict": w.verdict, "review_every_days": w.review_every_days,
                    "next_review_at": _iso(w.next_review_at), "next_review_z": _z(w.next_review_at), "due": bool(w.next_review_at and aware(w.next_review_at) <= aware(now)),
                    "current_seq": w.current_seq, "created_at_z": _z(w.created_at), "updated_at_z": _z(w.updated_at),
                    "thesis": cur.thesis if cur else "", "risks": cur.risks if cur else "", "invalidation": cur.invalidation if cur else "", "evidence": cur.evidence if cur else "",
                    "research": (cur.research if cur else {}) or {},
                    "revisions": [{"seq": r.seq, "created_at_z": _z(r.created_at), "reason": r.reason, "verdict": r.verdict, "horizon": r.horizon, "actor": r.actor,
                                   "thesis": r.thesis, "risks": r.risks, "invalidation": r.invalidation, "evidence": r.evidence,
                                   "data_confidence": (r.research or {}).get("data_confidence")} for r in revs]})
    return out
