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
STATUSES = ("QUALIFIED", "WAITING_CONFIRMATION", "BLOCKED_DATA", "GATE_FAIL", "CONFLICT_REVIEW", "EVENT_RISK", "MISSED", "CANDIDATE",
            "DUPLICATE_SETUP", "REJECTED", "STALE_DATA")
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
        if es == "WAITING_FOR_ENTRY" and ((sg.evidence or {}).get("gates") or {}).get("verdict") == "READY":
            return "READY FOR REVIEW"            # 5.182: every gate A–F passed at creation — a complete plan for a human to inspect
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
        "order_type": f"{sg.direction} {str(((sg.evidence or {}).get('levels') or {}).get('order_type') or 'STOP').upper()}",
        "gates": (sg.evidence or {}).get("gates"),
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
    hz = dict(o.horizons or {})
    trade = hz.pop("trade", None)                    # 5.183: the trade record is not a price horizon
    return {"status": o.status, "horizons": hz, "trade": trade, "first_touch": o.first_touch, "mae_r": o.mae_r, "mfe_r": o.mfe_r,
            "result_r": o.result_r, "result_kind": o.result_kind, "bars_used": o.bars_used, "computed_at": _iso(o.computed_at),
            "note": "from closed bars only; paper; measured from the simulated fill; net = gross − cost ESTIMATE"}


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


def _news_status(sg: ShSignal) -> str:
    j = (sg.evidence or {}).get("catalysts")
    if not j:
        return "NEWS NOT VERIFIED · EARNINGS DATA UNAVAILABLE (signal created before the event gate, 5.179)"
    e = j.get("earnings") or {}
    return (f"class {j.get('class')} — {j['news']['status']} ({j['news']['n']} in {j['news'].get('window_h')} h) · "
            f"{j['filings']['status']} ({j['filings']['n']}) · upcoming earnings: {e.get('upcoming', '?')[:28]} · "
            f"released: {e.get('released') or 'none in window'} · gate {j.get('decision')} — {j.get('decision_reason')}")


def trade_card(db: Session, signal_id: str, now: datetime, cfg: dict | None = None) -> dict | None:
    """One page a human reads before placing a PENDING order by hand (5.176, Shyam): SIGNAL ·
    PENDING-ORDER PLAN · DECISION. Every number is the signal's own, immutable; the broker symbol is a
    HINT from config; nothing here places, routes or instructs an order."""
    sg = db.query(ShSignal).filter_by(signal_id=signal_id).first()
    if sg is None:
        return None
    cfg = cfg or load_thresholds()
    d = signal_dict(sg, now)
    u = db.query(ShUniverse).filter_by(symbol=sg.symbol).order_by(ShUniverse.session_date.desc()).first()
    disp = cfg.get("display") or {}
    exch = (u.exchange if u else "") or ""
    suffix = (disp.get("broker_suffix_by_exchange") or {}).get(exch)
    sign = 1 if sg.direction == "BUY" else -1
    m = (sg.evidence or {}).get("metrics") or {}
    atr = m.get("atr_1d")
    risk = abs(sg.entry - sg.sl)
    is_limit = d["order_type"].endswith("LIMIT")
    to_entry = sign * (sg.price_at_qualify - sg.entry) if is_limit else sign * (sg.entry - sg.price_at_qualify)
    age_now = round((aware(now) - aware(sg.qualified_at)).total_seconds() / 60, 1)
    live_limit = sg.provider_delay_min + 5 + 3
    d.update({
        "card": {
            "broker_name": disp.get("broker_name", ""),
            "broker_symbol": f"{sg.symbol}{suffix}" if suffix else None,
            "broker_symbol_note": "" if suffix else f"exchange {exch or '?'}: confirm the symbol in MT5 Market Watch",
            "exchange": exch, "company": sg.name,
            "timeframe": "5m closed bars · daily ATR levels",
            "order_type": d["order_type"],
            "risk_per_share": round(risk, 4), "risk_r": 1.0,
            "tp1_distance": round(abs(sg.tp1 - sg.entry), 4), "tp1_r": round(abs(sg.tp1 - sg.entry) / risk, 2) if risk else None,
            "tp2_distance": round(abs(sg.tp2 - sg.entry), 4), "tp2_r": round(abs(sg.tp2 - sg.entry) / risk, 2) if risk else None,
            "rr_before_costs": sg.rr, "rr_after_costs": None, "rr_after_costs_note": "cost model arrives with release B — UNKNOWN until then",
            "distance_to_entry": round(to_entry, 4),
            "distance_to_entry_pct": round(to_entry / sg.price_at_qualify * 100, 3) if sg.price_at_qualify else None,
            "distance_to_entry_atr": round(to_entry / atr, 3) if atr else None,
            "atr_1d": atr, "chase_guard_atr1d": (cfg.get("levels") or {}).get("chase_guard_atr1d"),
            "trend_1d": m.get("trend_1d") or "UNKNOWN", "confirmed_1h": sg.confirmed_1h, "confirmed_1d": sg.confirmed_1d,
            "high_20d": m.get("high_20d"), "low_20d": m.get("low_20d"), "vwap": m.get("vwap"),
            "rvol": sg.rvol_at_qualify, "rvol_basis": m.get("rvol_basis", ""), "pct_change": sg.pct_change_at_qualify,
            "reason": ((sg.evidence or {}).get("family") or {}).get("conditions", []),
            "expiry": d["expires_at_et"],
            "cancel_if": [f"a 5m bar CLOSES back through the {'level' if is_limit else 'trigger level'} {sg.trigger_level} before the entry is reached",
                          f"the entry window ends ({d['expires_at_et']}) or the regular session closes",
                          "the data label is not DELAYED/REAL-TIME, or the bar behind the plan is older than "
                          f"{live_limit} min at the time you look"],
            "news_status": _news_status(sg),
            "catalysts": (sg.evidence or {}).get("catalysts"),
            "age_now_min": age_now, "stale_now": age_now > live_limit, "live_limit_min": live_limit,
            "decision": d["decision"] if age_now <= live_limit or sg.status != "ACTIVE" or sg.entry_state != "WAITING_FOR_ENTRY"
            else "BLOCKED — DATA NOT RELIABLE (the bar behind this plan is too old to place a fresh entry now)",
        }})
    return d


PENDING_LABELS = ("DELAYED", "REAL-TIME (IEX only)")


def pending_check(c: dict, now: datetime, run_ok: bool, run_reason: str) -> str:
    """Why a card is NOT a pending opportunity right now — '' when it is (5.178, Shyam's eight findings).
    A card must pass every check; 'the signal record says ACTIVE' is never enough."""
    k = c["card"]
    if not run_ok:
        return f"refresh failure — {run_reason}"
    if c["status"] != "ACTIVE":
        return f"{c['status']} — {c.get('status_reason') or 'closed'}"
    if c["entry_state"] == "TRIGGERED":
        return "entry already reached (simulated) — in progress, not pending"
    if c["entry_state"] != "WAITING_FOR_ENTRY":
        return f"entry state {c['entry_state'] or 'unclassified'} — not a waiting plan"
    if c.get("tp1_reached"):
        return "a target was already reached — not a fresh opportunity"
    if (c.get("data_label") or "UNKNOWN") not in PENDING_LABELS:
        return f"data label {c.get('data_label') or 'UNKNOWN'} — the feed behind this plan is not verified"
    if not c.get("expires_at"):
        return "no expiry window — a plan without a window cannot be pending"
    if aware(now) >= datetime.fromisoformat(c["expires_at"]):
        return f"window ended {c['expires_at_et']}"
    if k["stale_now"]:
        return f"bar behind the plan is {k['age_now_min']} min old (limit {k['live_limit_min']}) — too stale to act on"
    return ""


def session_cards(db: Session, now: datetime, cfg: dict | None = None, limit: int = 60, show_all: bool = False) -> dict:
    """The SESSION page (5.177, reworked 5.178 after Shyam's review of the first real day): PENDING holds at
    most `display.max_pending_cards` plans that pass EVERY check now (waiting for entry, fresh, windowed,
    labelled, no target reached, last scan healthy); IN PROGRESS holds plans whose entry was reached
    (simulated — never a broker fill) with the last bar that judged them; everything else is GONE and
    stays in the ledger. The scan strip counts ONE run; this page counts the SESSION."""
    from stockhunter.clock import calendar_state

    now = aware(now)
    cal = calendar_state(now)
    sd = cal.session_date
    cfg = cfg or load_thresholds()
    disp = cfg.get("display") or {}
    max_pending = int(disp.get("max_pending_cards", 4))
    # the last scan STARTED BEFORE this reading and its data: a COMPLETE run is not current quotes — its data_ts is
    recent = (db.query(ShScanRun).filter(ShScanRun.job == "scan", ShScanRun.started_at <= now)
              .order_by(ShScanRun.started_at.desc()).limit(2).all())
    run = recent[0] if recent else None
    # 5.181: a scan still RUNNING (young) is not a failure — judge by the one before it; an old RUNNING row is abandoned
    if run is not None and run.status == "RUNNING":
        age_s = (now - aware(run.started_at)).total_seconds()
        if age_s < 600 and len(recent) > 1:
            run = recent[1]
    run_ok, run_reason = True, ""
    if run is None:
        run_ok, run_reason = False, "no scan has run"
    elif run.status == "RUNNING":
        run_ok, run_reason = False, f"last scan {run.run_id} has been RUNNING since {_et(run.started_at)} — abandoned or stuck"
    elif run.status != "COMPLETE":
        run_ok, run_reason = False, f"last scan {run.run_id} is {run.status}: {run.reason or ''}"[:160]
    else:
        delay = int((run.provider or {}).get("delay_min") or 0)
        limit_min = delay + 5 + 3 + 10          # delay + one bar + grace + two scan cadences
        d_age = round((now - aware(run.data_ts)).total_seconds() / 60, 1) if run.data_ts else None
        if d_age is None or d_age > limit_min:
            run_ok, run_reason = False, f"last scan's data is {d_age} min old (limit {limit_min})"
    base_q = db.query(ShSignal).filter(ShSignal.session_date == sd, ShSignal.data_source != "synthetic")
    session_total = base_q.count()                       # 5.182: the header counts the whole session, not the display limit
    sigs = base_q.order_by(ShSignal.created_at.desc()).limit(limit).all()
    alerted = {a.signal_id for a in db.query(ShAlert.signal_id).filter(ShAlert.kind == "NEW", ShAlert.status.in_(("PENDING", "SENDING", "SENT")),
                                                                      ShAlert.signal_id.in_([s.signal_id for s in sigs] or [""])).all()}
    cards = []
    for sg in sigs:
        d = trade_card(db, sg.signal_id, now, cfg)
        d["alerted"] = sg.signal_id in alerted
        d["chain"] = [event_dict(e) for e in db.query(ShSignalEvent).filter_by(signal_id=sg.signal_id).order_by(ShSignalEvent.seq).all()]
        last_bar = next((e["bar_ts_et"] for e in reversed(d["chain"]) if e["bar_ts_et"]), None)
        d["last_judged_bar_et"] = last_bar
        d["pending_block"] = pending_check(d, now, run_ok, run_reason)
        d["valid"] = d["pending_block"] == ""
        cards.append(d)
    pending = sorted([c for c in cards if c["valid"]], key=lambda c: (not c["alerted"], -(c.get("score") or 0)))
    overflow = pending[max_pending:]
    for c in overflow:
        c["valid"], c["pending_block"] = False, f"beyond the best {max_pending} pending cards by score (ordering only)"
    pending = pending[:max_pending]
    in_progress = [c for c in cards if c["status"] == "ACTIVE" and c["entry_state"] == "TRIGGERED"]
    gone = [c for c in cards if c not in pending and c not in in_progress]
    alerted_total = (db.query(func.count(func.distinct(ShAlert.signal_id)))
                     .filter(ShAlert.kind == "NEW", ShAlert.status.in_(("PENDING", "SENDING", "SENT")),
                             ShAlert.signal_id.in_(db.query(ShSignal.signal_id).filter(ShSignal.session_date == sd))).scalar() or 0)
    counts = {"session_signals": session_total, "shown": len(cards), "alerted": alerted_total,
              "pending": len(pending), "in_progress": len(in_progress), "gone": len(gone),
              "run_qualified": (run.counts or {}).get("qualified") if run else None}
    return {"session_date": sd.isoformat(), "tier": cal.state, "tier_reason": cal.reason, "written_at": _iso(now),
            "written_at_et": _et(now), "max_pending": max_pending,
            "run": None if run is None else {"run_id": run.run_id, "status": run.status, "started_at_et": _et(run.started_at),
                                             "data_ts_et": _et(run.data_ts), "ok": run_ok, "reason": run_reason},
            "pending": pending, "in_progress": in_progress, "gone": gone if show_all else [],
            "cards": pending, "all_cards": cards, "show_all": show_all, "counts": counts, "rule": "stock-session-cards-v2"}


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
    # 5.183: a result counts only when the ENTRY was reached (an UNFILLED plan has no R); synthetic rows never count
    qry = db.query(ShSignal).filter(ShSignal.result_r.isnot(None), ShSignal.entry_state == "TRIGGERED",
                                    ShSignal.data_source != "synthetic")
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


def performance_7d(db: Session, now: datetime, days: int = 7) -> dict:
    """The seven-day report (5.183, Shyam's §6): every number beside its n; resolved trades apart from open,
    unfilled, expired and ambiguous ones; PRELIMINARY under the Evidence Law floor; synthetic rows excluded."""
    import statistics

    now = aware(now)
    d_to = now.astimezone(ET).date()
    d_from = d_to - timedelta(days=days - 1)
    sigs = (db.query(ShSignal).filter(ShSignal.session_date >= d_from, ShSignal.session_date <= d_to,
                                      ShSignal.data_source != "synthetic").order_by(ShSignal.created_at).all())
    runs = db.query(ShScanRun).filter(ShScanRun.job == "scan", ShScanRun.session_date >= d_from, ShScanRun.session_date <= d_to).all()
    run_ids = [r.run_id for r in runs]
    cand_by_status = {}
    reject_by_gate = {}
    if run_ids:
        for st, n in db.query(ShCandidate.status, func.count(ShCandidate.id)).filter(ShCandidate.run_id.in_(run_ids)).group_by(ShCandidate.status).all():
            cand_by_status[st] = n
        # 5.184: keyed by the GATE or the kind of miss, never by the sentence (a sentence carries the price, so every
        # row was its own key and the line printed "price 48.21 already 1.08 4"). Grouped in SQL by a CASE so a week
        # of rows costs one query.
        key_expr = rejection_key_expr()
        for key, n in (db.query(key_expr.label("k"), func.count(ShCandidate.id))
                       .filter(ShCandidate.run_id.in_(run_ids), ShCandidate.status.notin_(("QUALIFIED", "CANDIDATE")))
                       .group_by("k").order_by(func.count(ShCandidate.id).desc()).all()):
            reject_by_gate[key] = n
    outcomes = {o.signal_id: o for o in db.query(ShOutcome).filter(ShOutcome.signal_id.in_([s_.signal_id for s_ in sigs] or [""])).all()}
    alerted = {a.signal_id for a in db.query(ShAlert.signal_id).filter(ShAlert.kind == "NEW", ShAlert.status == "SENT", ShAlert.recipient == "operator",
                                                                       ShAlert.signal_id.in_([s_.signal_id for s_ in sigs] or [""])).all()}
    entered = [s_ for s_ in sigs if s_.entry_state == "TRIGGERED"]
    unfilled = [s_ for s_ in sigs if s_.entry_state in ("INVALIDATED", "EXPIRED", "UNFILLED_LEGACY")]
    waiting = [s_ for s_ in sigs if s_.entry_state == "WAITING_FOR_ENTRY" and s_.status == "ACTIVE"]
    open_trades = [s_ for s_ in entered if s_.status == "ACTIVE"]
    resolved = [s_ for s_ in entered if s_.status != "ACTIVE" and s_.result_r is not None]
    ambiguous = [s_ for s_ in entered if s_.status != "ACTIVE" and s_.result_r is None]
    rs = [s_.result_r for s_ in resolved]
    nets = [((outcomes.get(s_.signal_id).horizons or {}).get("trade") or {}).get("net_r") for s_ in resolved if outcomes.get(s_.signal_id)]
    nets = [x for x in nets if x is not None]
    wins = [r for r in rs if r > 0.05]
    losses = [r for r in rs if r < -0.05]
    be = [r for r in rs if -0.05 <= r <= 0.05]
    gross_w, gross_l = sum(wins), -sum(losses)
    pf = round(gross_w / gross_l, 2) if (gross_l > 0 and len(rs) >= 20) else None
    peak = cum = dd = 0.0
    for r in rs:
        cum += r
        peak = max(peak, cum)
        dd = min(dd, cum - peak)
    hits = {"TP1": sum(1 for s_ in entered if s_.tp1_reached), "TP2": sum(1 for s_ in resolved if "TP2" in (s_.status_reason or "")),
            "SL": sum(1 for s_ in resolved if (s_.status_reason or "").startswith("SL"))}
    # 5.184: HOW a closed trade closed is its own column. A stop or a target is a price the plan named; an
    # INVALIDATED (close back through the trigger) or EXPIRED (session end) exit is marked to the bar's close — a
    # different population, kept apart and never pooled silently with the stop/target exits.
    by_exit = {}
    for s_ in resolved:
        k = exit_kind(s_)
        by_exit[k] = by_exit.get(k, 0) + 1
    st_rows = [s_.result_r for s_ in resolved if exit_kind(s_) in ("TP2", "SL")]
    st_w = sum(1 for r in st_rows if r > 0.05)
    stop_target_only = {"n": len(st_rows), "wins": st_w, "losses": sum(1 for r in st_rows if r < -0.05),
                        "win_rate_pct": round(st_w / len(st_rows) * 100, 1) if st_rows else None,
                        "mean_r": round(sum(st_rows) / len(st_rows), 3) if st_rows else None, "label": evidence_label(len(st_rows))}
    t_entry = [((outcomes.get(s_.signal_id).horizons or {}).get("trade") or {}).get("time_to_entry_min") for s_ in entered if outcomes.get(s_.signal_id)]
    t_out = [((outcomes.get(s_.signal_id).horizons or {}).get("trade") or {}).get("time_to_outcome_min") for s_ in resolved if outcomes.get(s_.signal_id)]
    t_entry = [x for x in t_entry if x is not None]
    t_out = [x for x in t_out if x is not None]

    def cell(rows):
        rr = [x.result_r for x in rows if x.entry_state == "TRIGGERED" and x.status != "ACTIVE" and x.result_r is not None]
        return {"signals": len(rows), "resolved": len(rr), "wins": sum(1 for r in rr if r > 0.05), "losses": sum(1 for r in rr if r < -0.05),
                "mean_r": round(sum(rr) / len(rr), 3) if rr else None, "label": evidence_label(len(rr))}

    by = {}
    for key, fn in (("family", lambda s_: s_.family), ("direction", lambda s_: s_.direction), ("session", lambda s_: s_.session_tier)):
        groups = {}
        for s_ in sigs:
            groups.setdefault(fn(s_), []).append(s_)
        by[key] = {k: cell(v) for k, v in sorted(groups.items())}
    n = len(rs)
    return {"rule": "performance-7d-v1", "from": d_from.isoformat(), "to": d_to.isoformat(), "written_at": _iso(now),
            "label": "PRELIMINARY — n below the Evidence Law floor; no edge is claimed" if n < 20 else
                     ("EARLY — judge at ~100; no edge is claimed" if n < 100 else "SAMPLE OK — still research, no harness verdict"),
            "candidates": {"runs": len(runs), "by_status": cand_by_status, "rejections_by_gate": reject_by_gate},
            "signals": {"qualified": len(sigs), "alerted_operator_sent": len(alerted), "entered": len(entered), "waiting": len(waiting),
                        "unfilled": len(unfilled), "open": len(open_trades), "resolved": n, "ambiguous": len(ambiguous),
                        "by_entry_state": {k: sum(1 for s_ in sigs if (s_.entry_state or "NONE") == k) for k in sorted({(s_.entry_state or "NONE") for s_ in sigs})}},
            "resolved": {"n": n, "wins": len(wins), "losses": len(losses), "breakeven": len(be),
                         "win_rate_pct": round(len(wins) / n * 100, 1) if n else None, "win_rate_denominator": n,
                         "mean_r": round(sum(rs) / n, 3) if n else None, "median_r": round(statistics.median(rs), 3) if n else None,
                         "expectancy_net_r": round(sum(nets) / len(nets), 3) if nets else None, "n_with_cost_model": len(nets),
                         "profit_factor": pf, "profit_factor_note": "needs ≥ 20 resolved and a losing side" if pf is None else "",
                         "max_drawdown_r": round(dd, 2) if n >= 20 else None, "max_drawdown_note": "" if n >= 20 else "sequence too short for a valid drawdown",
                         "hits": hits, "by_exit": dict(sorted(by_exit.items())), "stop_target_only": stop_target_only,
                         "avg_time_to_entry_min": round(sum(t_entry) / len(t_entry), 1) if t_entry else None,
                         "avg_time_to_outcome_min": round(sum(t_out) / len(t_out), 1) if t_out else None},
            "by": by,
            "data_quality": {"blocked_data_candidates": cand_by_status.get("BLOCKED_DATA", 0), "stale_candidates": cand_by_status.get("STALE_DATA", 0),
                             "stale_or_incomplete_runs": sum(1 for r in runs if r.status in ("STALE", "INCOMPLETE")), "ambiguous_outcomes": len(ambiguous)},
            "notes": ["unfilled plans are neither wins nor losses", "synthetic rows are excluded", "costs are ESTIMATES (gate E)",
                      "INVALIDATED / EXPIRED exits are marked to the bar close (MTM) and counted apart from stop/target exits",
                      "thresholds UNTESTED; the harness has not run"]}


def exit_kind(s_: ShSignal) -> str:
    """How a closed, entered signal closed: TP2 / SL (a price the plan named) or <STATUS>_MTM (marked to a bar close)."""
    if s_.status == "COMPLETED":
        return "TP2" if "TP2" in (s_.status_reason or "") else "SL" if (s_.status_reason or "").startswith("SL") else "OTHER"
    return f"{s_.status}_MTM"


def rejection_key_expr():
    """The report's rejection key as a SQL CASE: the gate that failed, or the kind of miss, or the status (5.184)."""
    from sqlalchemy import case

    rr = ShCandidate.reject_reason
    return case(
        (rr.like("gate A%"), "gate A data"), (rr.like("gate B%"), "gate B context"), (rr.like("gate C%"), "gate C confirmation"),
        (rr.like("gate D%"), "gate D volume/liquidity"), (rr.like("gate E%"), "gate E levels/costs"), (rr.like("gate F%"), "gate F event risk"),
        # ATR before R: "daily-ATR past entry" also contains "R past entry"
        (ShCandidate.status == "MISSED", case((rr.like("%ATR past entry%"), "MISSED: past entry (ATR)"),
                                              (rr.like("%R past entry%"), "MISSED: past entry (R)"),
                                              (rr.like("%beyond TP1%"), "MISSED: target passed"), else_="MISSED: other")),
        else_=ShCandidate.status)


def report_as_of(d: date) -> datetime:
    """The instant a seven-day report ending on session date `d` is read: the end of that New York day (5.184)."""
    return datetime(d.year, d.month, d.day, 23, 59, 59, tzinfo=ET)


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
