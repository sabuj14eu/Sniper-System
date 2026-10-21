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
NEW, TP1, UPDATE, TRIGGERED, RECLASSIFIED = "NEW", "TP1", "UPDATE", "TRIGGERED", "RECLASSIFIED"
# entry states (5.175): a signal is a PLAN until a later closed bar reaches its entry
WAITING, ENTERED, UNFILLED_LEGACY = "WAITING_FOR_ENTRY", "TRIGGERED", "UNFILLED_LEGACY"


def order_kind(sig: ShSignal) -> str:
    """STOP (breakout families) or LIMIT (the pullback at the retest, 5.182) — from the signal's own levels record."""
    return str(((sig.evidence or {}).get("levels") or {}).get("order_type") or "STOP").upper()


def order_type_label(sig: ShSignal) -> str:
    return f"{sig.direction} {order_kind(sig)}"


def _crossed(sig: ShSignal, b) -> bool:
    if order_kind(sig) == "LIMIT":           # a BUY LIMIT fills when the price trades DOWN to it
        return (b.low <= sig.entry) if sig.direction == "BUY" else (b.high >= sig.entry)
    return (b.high >= sig.entry) if sig.direction == "BUY" else (b.low <= sig.entry)


def _gap_fill(sig: ShSignal, b) -> tuple[float, bool]:
    """A STOP fills at the entry, or at the open when the bar opened past it (a gap, worse). A LIMIT fills at the
    entry, or at the open when the bar opened beyond it (a gap, better)."""
    if order_kind(sig) == "LIMIT":
        if sig.direction == "BUY" and b.open < sig.entry:
            return b.open, True
        if sig.direction == "SELL" and b.open > sig.entry:
            return b.open, True
        return sig.entry, False
    if sig.direction == "BUY" and b.open > sig.entry:
        return b.open, True
    if sig.direction == "SELL" and b.open < sig.entry:
        return b.open, True
    return sig.entry, False


def _set_entry_state(sig: ShSignal, state: str, reason: str, now: datetime) -> None:
    sig.entry_state, sig.entry_state_at, sig.entry_state_reason = state, aware(now), reason[:240]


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
                update_threshold_r: float, data_label: str = "UNKNOWN", entry_window_min: int = 60) -> tuple[ShSignal, ShSignalEvent | None]:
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
            data_label=data_label,
            data_age_min=round((aware(now) - aware(cand.data_ts)).total_seconds() / 60, 1) if cand.data_ts else None,
            expires_at=min(aware(cand.data_ts) + timedelta(minutes=int(entry_window_min)), session_bounds(session_date)[1])
            if cand.data_ts else session_bounds(session_date)[1],
        )
        kind = str(((cand.evidence or {}).get("levels") or {}).get("order_type") or "STOP").upper()
        _set_entry_state(sig, WAITING, (f"price {cand.price} is beyond the {cand.direction} LIMIT {cand.entry}; a later closed bar must "
                                        f"pull back to it" if kind == "LIMIT" else
                                        f"price {cand.price} is on the near side of the {cand.direction} STOP entry {cand.entry}; "
                                        f"a later closed bar must reach it"), now)
        db.add(sig)
        db.flush()
        ev = add_event(db, sig, NEW, f"qualified by {cand.family} at {cand.price} — WAITING FOR ENTRY ({cand.direction} {kind} "
                                     f"{cand.entry}, window to {aware(sig.expires_at):%H:%M}Z)", cand.data_ts, run_id, now)
        return sig, ev
    sig.last_run_id = run_id
    if sig.status != ACTIVE:
        return sig, None
    moved = max(abs((cand.entry or 0) - sig.entry), abs((cand.sl or 0) - sig.sl)) if cand.entry and cand.sl else 0.0
    if sig.r_value and moved > update_threshold_r * sig.r_value:
        # 5.183 (Shyam, release C): the ORIGINAL entry, stop and targets are immutable. A later cycle's recomputation
        # is recorded as a REVISION event carrying the proposed levels; the plan itself never moves after the fact.
        sig.updates += 1
        ev = add_event(db, sig, UPDATE, f"revision proposed (NOT applied — the plan is frozen at writing): entry {sig.entry}→{cand.entry}, "
                                        f"SL {sig.sl}→{cand.sl}, TP2 {sig.tp2}→{cand.tp2}", cand.data_ts, run_id, now)
        ev.levels = {"proposed": {"entry": cand.entry, "sl": cand.sl, "tp1": cand.tp1, "tp2": cand.tp2, "rr": cand.rr, "r": cand.r_value},
                     "frozen": _levels(sig)}
        return sig, ev
    return sig, None


def _close_unfilled(db: Session, sig: ShSignal, status: str, entry_state: str, reason: str, bar_ts, run_id: str,
                    now: datetime) -> ShSignalEvent:
    sig.status, sig.status_reason, sig.status_bar_ts = status, reason[:240], aware(bar_ts) if bar_ts else None
    sig.result_r = None                      # never entered: no R, no win, no loss
    _set_entry_state(sig, entry_state, reason, now)
    return add_event(db, sig, status, reason, bar_ts, run_id, now)


def _classify_legacy_active(db: Session, sig: ShSignal, bars_after: list, run_id: str, now: datetime) -> ShSignalEvent:
    """A signal created before 5.175 has no entry state. Classify it from the stored bars, say so in an
    event, and never touch its levels or its recorded observations."""
    for b in bars_after:
        if _crossed(sig, b):
            fill, gap = _gap_fill(sig, b)
            sig.triggered_at, sig.fill_price = aware(b.ts), fill
            _set_entry_state(sig, ENTERED, f"classified at 5.175 from stored bars: entry {sig.entry} reached at "
                                           f"{aware(b.ts):%H:%M}Z (simulated fill {fill})", now)
            return add_event(db, sig, RECLASSIFIED, sig.entry_state_reason, b.ts, run_id, now)
    _set_entry_state(sig, WAITING, "classified at 5.175 from stored bars: entry not reached yet — WAITING FOR ENTRY", now)
    return add_event(db, sig, RECLASSIFIED, sig.entry_state_reason, bars_after[-1].ts if bars_after else None, run_id, now)


def reclassify_closed_legacy(db: Session, now: datetime, run_id: str, limit: int = 200) -> int:
    """Closed signals from before 5.175 reported an R-multiple whether or not the entry was ever
    reached (FTAI "COMPLETED −1.00 R", 2026-10-21). The ORIGINAL rows are preserved verbatim; an
    entry state is added beside them from the stored bars and an event says so. The page shows the
    R only when the entry was reached."""
    from stockhunter.bars import load_bars, regular_only

    rows = (db.query(ShSignal).filter(ShSignal.entry_state.is_(None), ShSignal.status != ACTIVE)
            .order_by(ShSignal.created_at).limit(limit).all())
    n = 0
    for sig in rows:
        end = aware(sig.status_bar_ts) if sig.status_bar_ts else aware(now)
        bars = regular_only(load_bars(db, sig.symbol, "5m", aware(sig.qualified_at), end))
        hit = next((b for b in bars if _crossed(sig, b)), None)
        if hit is not None:
            fill, _gap = _gap_fill(sig, hit)
            sig.triggered_at, sig.fill_price = aware(hit.ts), fill
            _set_entry_state(sig, ENTERED, f"reclassified at 5.175: entry {sig.entry} was reached at {aware(hit.ts):%H:%M}Z "
                                           f"(simulated fill {fill}); the recorded result stands", now)
        else:
            _set_entry_state(sig, UNFILLED_LEGACY, f"reclassified at 5.175: entry {sig.entry} was never reached before the setup "
                                                   f"closed ({sig.status}); the recorded R is not a trade result — UNFILLED", now)
        add_event(db, sig, RECLASSIFIED, sig.entry_state_reason, sig.status_bar_ts, run_id, now)
        n += 1
    if n:
        db.commit()
    return n


def advance(db: Session, sig: ShSignal, bars_after: list, run_id: str, now: datetime,
            session_over: bool) -> ShSignalEvent | None:
    """Judge an ACTIVE signal from closed bars after its trigger bar. A WAITING signal first needs a
    bar that REACHES its entry (5.175: a setup is never a trade merely because it was created); only
    then are stop and targets judged, from the bars after the trigger bar."""
    if sig.status != ACTIVE:
        return None
    sign = 1 if sig.direction == "BUY" else -1
    if sig.entry_state is None:
        return _classify_legacy_active(db, sig, bars_after, run_id, now)
    if sig.entry_state == WAITING:
        for b in bars_after:
            if sig.expires_at and aware(b.ts) >= aware(sig.expires_at):
                return _close_unfilled(db, sig, EXPIRED, EXPIRED, f"entry window ended at {aware(sig.expires_at):%H:%M}Z without "
                                                                   f"the entry {sig.entry} being reached — UNFILLED", b.ts, run_id, now)
            if _crossed(sig, b):
                fill, gap = _gap_fill(sig, b)
                sig.triggered_at, sig.fill_price = aware(b.ts), fill
                _set_entry_state(sig, ENTERED, f"entry {sig.entry} reached at {aware(b.ts):%H:%M}Z — simulated fill {fill}"
                                               f"{' (gapped past the entry: filled at the open)' if gap else ''}", now)
                ev = add_event(db, sig, TRIGGERED, sig.entry_state_reason, b.ts, run_id, now)
                hit_sl = (b.low <= sig.sl) if sign > 0 else (b.high >= sig.sl)
                if hit_sl:
                    sig.status = COMPLETED
                    sig.status_reason = f"AMBIGUOUS — the bar that reached the entry also reached the stop {sig.sl}; no result claimed"
                    sig.status_bar_ts, sig.result_r = aware(b.ts), None
                    return add_event(db, sig, COMPLETED, sig.status_reason, b.ts, run_id, now)
                return ev
            back = (b.close < sig.trigger_level - 0.1 * (sig.r_value or 0)) if sign > 0 else \
                   (b.close > sig.trigger_level + 0.1 * (sig.r_value or 0))
            if back:
                return _close_unfilled(db, sig, INVALIDATED, INVALIDATED, f"closed back through the trigger level {sig.trigger_level} "
                                                                           f"at {b.close} before the entry was reached — UNFILLED", b.ts, run_id, now)
        if session_over:
            last = bars_after[-1] if bars_after else None
            return _close_unfilled(db, sig, EXPIRED, EXPIRED, "regular session ended without the entry being reached — UNFILLED",
                                   last.ts if last else None, run_id, now)
        return None
    # TRIGGERED: judge from the bars AFTER the trigger bar; the stop is checked first inside a bar
    buf = 0.1 * (sig.r_value or 0)   # a tenth of R past the trigger is a close back through it
    bars_after = [b for b in bars_after if sig.triggered_at is None or aware(b.ts) > aware(sig.triggered_at)]
    for b in bars_after:
        hit_sl = (b.low <= sig.sl) if sign > 0 else (b.high >= sig.sl)
        hit_tp2 = (b.high >= sig.tp2) if sign > 0 else (b.low <= sig.tp2)
        hit_tp1 = (b.high >= sig.tp1) if sign > 0 else (b.low <= sig.tp1)
        if hit_sl and (hit_tp2 or (hit_tp1 and not sig.tp1_reached)):
            # 5.178: a 5-minute bar that touched both the stop and a target cannot say which came first
            sig.status = COMPLETED
            sig.status_reason = f"AMBIGUOUS — stop {sig.sl} and a target inside the same 5m bar; no result claimed"
            sig.status_bar_ts, sig.result_r = aware(b.ts), None
            return add_event(db, sig, COMPLETED, sig.status_reason, b.ts, run_id, now)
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
