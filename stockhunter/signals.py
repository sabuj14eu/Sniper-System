"""The signal's life: ACTIVE → (TP1) → COMPLETED | INVALIDATED | EXPIRED.

The id is deterministic from (session_date, symbol, family, direction,
trigger level): the same setup seen again is the same signal, and a
restart re-derives the same id, which is what makes the alert outbox
idempotent. Every change is an event with a sequence number; alerts
hang off events, never off the signal row.

Judged from CLOSED bars after the trigger bar. Inside one bar the stop
is checked first (the conservative order).
"""
from __future__ import annotations

import hashlib
from datetime import date, datetime, timedelta

from sqlalchemy.orm import Session

from stockhunter import SIGNAL_PREFIX
from stockhunter.clock import aware, session_bounds
from stockhunter.models import ShSignal, ShSignalEvent

ACTIVE, INVALIDATED, EXPIRED, COMPLETED = "ACTIVE", "INVALIDATED", "EXPIRED", "COMPLETED"
NEW, TP1, UPDATE = "NEW", "TP1", "UPDATE"


def signal_id(session_date: date, symbol: str, family: str, direction: str, trigger_level: float) -> str:
    key = f"{session_date.isoformat()}|{symbol}|{family}|{direction}|{round(trigger_level, 2):.2f}"
    h = hashlib.sha1(key.encode()).hexdigest()[:8]
    return f"{SIGNAL_PREFIX}-{session_date:%Y%m%d}-{symbol}-{family}-{direction}-{h}"


def _levels(sig: ShSignal) -> dict:
    return {"entry": sig.entry, "sl": sig.sl, "tp1": sig.tp1, "tp2": sig.tp2, "rr": sig.rr, "r": sig.r_value,
            "trigger": sig.trigger_level}


def add_event(db: Session, sig: ShSignal, kind: str, detail: str, bar_ts: datetime | None, run_id: str,
              now: datetime) -> ShSignalEvent:
    seq = db.query(ShSignalEvent).filter_by(signal_id=sig.signal_id).count() + 1
    ev = ShSignalEvent(signal_id=sig.signal_id, seq=seq, kind=kind, detail=detail[:240], levels=_levels(sig),
                       bar_ts=bar_ts, run_id=run_id, created_at=aware(now))
    db.add(ev)
    sig.updated_at = aware(now)
    db.flush()
    return ev


def open_signal(db: Session, cand, run_id: str, session_date: date, tier: str, eligible: bool, block_reason: str,
                data_source: str, delay_min: int, config_version: str, now: datetime,
                update_threshold_r: float) -> tuple[ShSignal, ShSignalEvent | None]:
    """Create the signal for a QUALIFIED candidate, or UPDATE the existing
    one when a level moved by more than the threshold. Returns the
    signal and the event that needs alerting (None when nothing changed)."""
    sid = signal_id(session_date, cand.symbol, cand.family, cand.direction, cand.evidence["family"]["trigger_level"])
    sig = db.query(ShSignal).filter_by(signal_id=sid).first()
    if sig is None:
        sig = ShSignal(
            signal_id=sid, symbol=cand.symbol, name=cand.name, family=cand.family, direction=cand.direction,
            session_date=session_date, session_tier=tier, status=ACTIVE, first_run_id=run_id, last_run_id=run_id,
            qualified_at=aware(cand.data_ts), trigger_level=cand.evidence["family"]["trigger_level"],
            entry=cand.entry, sl=cand.sl, tp1=cand.tp1, tp2=cand.tp2, rr=cand.rr, r_value=cand.r_value,
            atr_5m=cand.atr_5m, price_at_qualify=cand.price, rvol_at_qualify=cand.rvol,
            pct_change_at_qualify=cand.pct_change, score=cand.score, confirmed_1h=cand.confirmed_1h,
            confirmed_1d=cand.confirmed_1d, evidence=cand.evidence, data_source=data_source,
            provider_delay_min=delay_min, config_version=config_version, alert_eligible=eligible,
            alert_block_reason=block_reason, created_at=aware(now), updated_at=aware(now),
        )
        db.add(sig)
        db.flush()
        ev = add_event(db, sig, NEW, f"qualified by {cand.family} at {cand.price}", cand.data_ts, run_id, now)
        return sig, ev
    sig.last_run_id = run_id
    if sig.status != ACTIVE:
        return sig, None
    moved = max(abs((cand.entry or 0) - sig.entry), abs((cand.sl or 0) - sig.sl)) if cand.entry and cand.sl else 0.0
    if sig.r_value and moved > update_threshold_r * sig.r_value:
        old = _levels(sig)
        sig.entry, sig.sl, sig.tp1, sig.tp2, sig.rr, sig.r_value = cand.entry, cand.sl, cand.tp1, cand.tp2, cand.rr, cand.r_value
        sig.updates += 1
        ev = add_event(db, sig, UPDATE, f"levels moved: entry {old['entry']}→{sig.entry}, SL {old['sl']}→{sig.sl}",
                       cand.data_ts, run_id, now)
        return sig, ev
    return sig, None


def advance(db: Session, sig: ShSignal, bars_after: list, run_id: str, now: datetime,
            session_over: bool) -> ShSignalEvent | None:
    """Judge an ACTIVE signal from closed bars after its trigger bar."""
    if sig.status != ACTIVE:
        return None
    sign = 1 if sig.direction == "BUY" else -1
    buf = 0.1 * (sig.r_value or 0)   # a tenth of R past the trigger is a close back through it
    for b in bars_after:
        hit_sl = (b.low <= sig.sl) if sign > 0 else (b.high >= sig.sl)
        hit_tp2 = (b.high >= sig.tp2) if sign > 0 else (b.low <= sig.tp2)
        hit_tp1 = (b.high >= sig.tp1) if sign > 0 else (b.low <= sig.tp1)
        if hit_sl:
            sig.status, sig.status_reason, sig.status_bar_ts = COMPLETED, f"SL {sig.sl} hit (bar low/high)", aware(b.ts)
            sig.result_r = -1.0
            return add_event(db, sig, COMPLETED, sig.status_reason, b.ts, run_id, now)
        if hit_tp2:
            sig.status, sig.status_reason, sig.status_bar_ts = COMPLETED, f"TP2 {sig.tp2} hit", aware(b.ts)
            sig.result_r = round(abs(sig.tp2 - sig.entry) / sig.r_value, 3) if sig.r_value else None
            return add_event(db, sig, COMPLETED, sig.status_reason, b.ts, run_id, now)
        if hit_tp1 and not sig.tp1_reached:
            sig.tp1_reached = True
            return add_event(db, sig, TP1, f"TP1 {sig.tp1} reached", b.ts, run_id, now)
        back_through = (b.close < sig.trigger_level - buf) if sign > 0 else (b.close > sig.trigger_level + buf)
        if back_through and not sig.tp1_reached:
            sig.status = INVALIDATED
            sig.status_reason = f"closed back through the trigger level {sig.trigger_level} at {b.close}"
            sig.status_bar_ts = aware(b.ts)
            sig.result_r = round(sign * (b.close - sig.entry) / sig.r_value, 3) if sig.r_value else None
            return add_event(db, sig, INVALIDATED, sig.status_reason, b.ts, run_id, now)
    if session_over:
        last = bars_after[-1] if bars_after else None
        sig.status = EXPIRED
        sig.status_reason = "regular session ended with the setup still open"
        sig.status_bar_ts = aware(last.ts) if last else None
        if last and sig.r_value:
            sig.result_r = round(sign * (last.close - sig.entry) / sig.r_value, 3)
        return add_event(db, sig, EXPIRED, sig.status_reason, last.ts if last else None, run_id, now)
    return None


def session_is_over(session_date: date, now: datetime) -> bool:
    return aware(now) >= session_bounds(session_date)[1] + timedelta(minutes=0)


def active_signals(db: Session) -> list[ShSignal]:
    return db.query(ShSignal).filter_by(status=ACTIVE).order_by(ShSignal.created_at).all()
