"""The signal's life, judged from CLOSED 5m candles only:

  NEW → ACTIVE (waiting for entry) → TRIGGERED → (TP1) → COMPLETED
  terminal without a fill:  INVALIDATED (a 5m close through the invalidation level) · UNFILLED (window ended)
  terminal after a fill:    COMPLETED (TP2 or SL) · EXPIRED (max hold, marked to the close — kept apart)
                            · AMBIGUOUS (entry+stop, or stop+target, inside one candle: no result claimed)

The id is deterministic from (UTC day, symbol, family, direction, level):
the same setup seen again is the same signal; a restart re-derives the
same id, which is what makes the outbox idempotent.

THE PLAN IS FROZEN AT WRITING. A later recomputation that moves a level
by more than the threshold is a REVISION event carrying the proposed
levels beside the frozen ones; it is never applied and never messaged.

Fill assumptions (OHLCV-only replay; documented in docs/CRYPTO_HUNTER_PLAN.md §7):
  STOP   fills at the entry; if the candle OPENED beyond it (a gap), at the open — worse.
  LIMIT  fills only when the candle traded THROUGH the limit by at least one tick (a touch is not a fill);
         at the limit price (never at a better open — conservative).
  A candle that reaches the entry AND the stop → AMBIGUOUS. After the fill, a candle that reaches the stop
  and a target → AMBIGUOUS. The stop is checked before the targets inside a candle.
"""
from __future__ import annotations

import hashlib
from datetime import date, datetime, timedelta

from sqlalchemy.orm import Session

from cryptohunter import SIGNAL_PREFIX
from cryptohunter.clock import aware, candle_close
from cryptohunter.models import ChSignal, ChSignalEvent

NEW, ACTIVE, TRIGGERED, COMPLETED = "NEW", "ACTIVE", "TRIGGERED", "COMPLETED"
INVALIDATED, UNFILLED, EXPIRED, AMBIGUOUS = "INVALIDATED", "UNFILLED", "EXPIRED", "AMBIGUOUS"
TP1, REVISION = "TP1", "REVISION"
TERMINAL = (COMPLETED, INVALIDATED, UNFILLED, EXPIRED, AMBIGUOUS)
WAITING, ENTERED = "WAITING_FOR_ENTRY", "TRIGGERED"


def signal_id(utc_day: date, symbol: str, family: str, direction: str, level: float) -> str:
    key = f"{utc_day.isoformat()}|{symbol}|{family}|{direction}|{level:.8g}"
    h = hashlib.sha1(key.encode()).hexdigest()[:8]
    return f"{SIGNAL_PREFIX}-{utc_day:%Y%m%d}-{symbol}-{family}-{direction}-{h}"


def _levels(sig: ChSignal) -> dict:
    return {"entry": sig.entry, "sl": sig.sl, "tp1": sig.tp1, "tp2": sig.tp2, "rr": sig.rr, "rr_net": sig.rr_net, "r": sig.r_value,
            "level": sig.level, "invalidation": sig.invalidation, "order_type": sig.order_type}


def add_event(db: Session, sig: ChSignal, kind: str, detail: str, candle_ts: datetime | None, run_id: str, now: datetime) -> ChSignalEvent:
    seq = db.query(ChSignalEvent).filter_by(signal_id=sig.signal_id).count() + 1
    ev = ChSignalEvent(signal_id=sig.signal_id, seq=seq, kind=kind, detail=detail[:240], levels=_levels(sig),
                       candle_ts=aware(candle_ts) if candle_ts else None, run_id=run_id, created_at=aware(now))
    db.add(ev)
    sig.updated_at = aware(now)
    db.flush()
    return ev


def open_signal(db: Session, cand, run_id: str, utc_day: date, session: str, eligible: bool, block_reason: str, data_source: str,
                data_label: str, config_version: str, universe_snapshot_id: str, now: datetime, fcfg: dict, lcfg: dict,
                tick_size: float | None, book_age_s: float | None) -> tuple[ChSignal, ChSignalEvent | None]:
    """Create the signal for a QUALIFIED candidate, or record a REVISION when its levels moved. Returns the
    signal and the event that needs alerting (None when nothing changed)."""
    fam = (cand.evidence or {}).get("family") or {}
    lv = (cand.evidence or {}).get("levels") or {}
    level = float(fam.get("level") if fam.get("level") is not None else cand.entry)
    sid = signal_id(utc_day, cand.symbol, cand.family, cand.direction, level)
    sig = db.query(ChSignal).filter_by(signal_id=sid).first()
    now = aware(now)
    if sig is None:
        window_h = float(fcfg.get("entry_window_h", 4))
        hold_h = float(fcfg.get("max_hold_h", 12))
        cost = ((cand.evidence or {}).get("cost") or {})
        sig = ChSignal(
            signal_id=sid, symbol=cand.symbol, family=cand.family, direction=cand.direction, order_type=cand.order_type or lv.get("order_type") or "LIMIT",
            utc_day=utc_day, session=session, status=NEW, entry_state=WAITING, first_run_id=run_id, last_run_id=run_id,
            qualified_at=aware(cand.data_ts), created_at=now, updated_at=now,
            expires_at=aware(cand.data_ts) + timedelta(hours=window_h), level=level,
            invalidation=float(fam.get("invalidation") if fam.get("invalidation") is not None else cand.sl),
            entry=cand.entry, sl=cand.sl, tp1=cand.tp1, tp2=cand.tp2, rr=cand.rr, rr_net=cand.rr_net, r_value=cand.r_value,
            cost_r=cost.get("cost_r"), tick_size=tick_size, price_at_qualify=cand.price, atr_1h=cand.atr_1h, atr_15m=cand.atr_15m,
            rvol_at_qualify=cand.rvol, spread_bps_at_qualify=cand.spread_bps, market_regime=cand.market_regime, trend_4h=cand.trend_4h,
            trend_1h=cand.trend_1h, score=cand.score, evidence=cand.evidence, data_source=data_source, data_label=data_label,
            data_age_min=round((now - aware(cand.data_ts)).total_seconds() / 60, 1) if cand.data_ts else None, book_age_s=book_age_s,
            config_version=config_version, universe_snapshot_id=universe_snapshot_id, alert_eligible=eligible, alert_block_reason=block_reason)
        sig.evidence = {**(sig.evidence or {}), "max_hold_h": hold_h}
        sig.entry_state_reason = (f"price {cand.price} is beyond the {cand.direction} LIMIT {cand.entry}; a later closed 5m candle must trade through it"
                                  if sig.order_type == "LIMIT" else
                                  f"price {cand.price} is on the near side of the {cand.direction} STOP {cand.entry}; a later closed 5m candle must reach it")[:240]
        db.add(sig)
        db.flush()
        ev = add_event(db, sig, NEW, f"qualified by {cand.family} at {cand.price} — WAIT FOR ENTRY ({cand.direction} {sig.order_type} {cand.entry}, "
                                     f"window to {aware(sig.expires_at):%Y-%m-%d %H:%M}Z, invalid on a 5m close through {sig.invalidation})",
                       cand.data_ts, run_id, now)
        return sig, ev
    sig.last_run_id = run_id
    if sig.status in TERMINAL:
        return sig, None
    moved = max(abs((cand.entry or 0) - sig.entry), abs((cand.sl or 0) - sig.sl)) if (cand.entry and cand.sl) else 0.0
    if sig.r_value and moved > float(lcfg.get("revision_threshold_r", 0.25)) * sig.r_value:
        sig.revisions += 1
        ev = add_event(db, sig, REVISION, f"revision proposed (NOT applied — the plan is frozen at writing): entry {sig.entry}→{cand.entry}, "
                                          f"SL {sig.sl}→{cand.sl}, TP2 {sig.tp2}→{cand.tp2}; reason: levels recomputed from newer candles",
                       cand.data_ts, run_id, now)
        ev.levels = {"original": _levels(sig), "proposed": {"entry": cand.entry, "sl": cand.sl, "tp1": cand.tp1, "tp2": cand.tp2, "rr": cand.rr, "r": cand.r_value},
                     "accepted": False, "active_plan": "original", "reason": "levels recomputed from newer candles", "revised_at": now.isoformat()}
        db.flush()
        return sig, ev
    return sig, None


def _crossed(sig: ChSignal, c) -> bool:
    tick = sig.tick_size or 0.0
    if sig.order_type == "LIMIT":
        # a touch is not a fill: the candle must trade THROUGH the limit by at least one tick
        return (c.low <= sig.entry - tick) if sig.direction == "BUY" else (c.high >= sig.entry + tick)
    return (c.high >= sig.entry) if sig.direction == "BUY" else (c.low <= sig.entry)


def _fill(sig: ChSignal, c) -> tuple[float, bool]:
    if sig.order_type == "LIMIT":
        return sig.entry, False                         # at the limit, never better (conservative)
    if sig.direction == "BUY" and c.open > sig.entry:
        return c.open, True                             # gapped past the stop entry: filled at the open, worse
    if sig.direction == "SELL" and c.open < sig.entry:
        return c.open, True
    return sig.entry, False


def _close(db: Session, sig: ChSignal, status: str, entry_state: str | None, reason: str, candle_ts, run_id: str, now: datetime,
           result_r: float | None) -> ChSignalEvent:
    sig.status, sig.status_reason = status, reason[:240]
    sig.status_candle_ts = aware(candle_ts) if candle_ts else None
    sig.result_r = result_r
    if entry_state:
        sig.entry_state, sig.entry_state_reason = entry_state, reason[:240]
    return add_event(db, sig, status, reason, candle_ts, run_id, now)


def advance(db: Session, sig: ChSignal, candles_after: list, run_id: str, now: datetime) -> ChSignalEvent | None:
    """Judge a non-terminal signal from the closed 5m candles after its trigger candle. Returns the last event
    written this pass (None when nothing changed)."""
    if sig.status in TERMINAL:
        return None
    sign = 1 if sig.direction == "BUY" else -1
    now = aware(now)
    last_ev = None
    candles_after = [c for c in candles_after if aware(c.open_time) >= aware(sig.qualified_at)]
    if sig.entry_state == WAITING:
        if sig.status == NEW and candles_after:
            sig.status = ACTIVE
            last_ev = add_event(db, sig, ACTIVE, "first closed 5m candle after the plan judged — ACTIVE, waiting for entry", candles_after[0].open_time, run_id, now)
        for c in candles_after:
            if sig.expires_at and aware(c.open_time) >= aware(sig.expires_at):
                return _close(db, sig, UNFILLED, UNFILLED, f"entry window ended at {aware(sig.expires_at):%Y-%m-%d %H:%M}Z without the entry {sig.entry} "
                                                           f"being reached — UNFILLED, no win, no loss", c.open_time, run_id, now, None)
            if _crossed(sig, c):
                fill, gap = _fill(sig, c)
                sig.triggered_at, sig.fill_price, sig.status = aware(c.open_time), fill, TRIGGERED
                sig.entry_state = ENTERED
                sig.entry_state_reason = (f"entry {sig.entry} reached in the 5m candle opening {aware(c.open_time):%H:%M}Z — simulated fill {fill}"
                                          f"{' (opened past the entry: filled at the open)' if gap else ''}")[:240]
                hold_h = float((sig.evidence or {}).get("max_hold_h") or 12)
                sig.max_hold_until = aware(c.open_time) + timedelta(hours=hold_h)
                ev = add_event(db, sig, TRIGGERED, sig.entry_state_reason, c.open_time, run_id, now)
                hit_sl = (c.low <= sig.sl) if sign > 0 else (c.high >= sig.sl)
                if hit_sl:
                    return _close(db, sig, AMBIGUOUS, None, f"AMBIGUOUS — the candle that reached the entry also reached the stop {sig.sl}; "
                                                            f"the intrabar sequence cannot be established; no result claimed", c.open_time, run_id, now, None)
                last_ev = ev
                break                      # the candles after the fill are judged below, in this same pass
            through = (c.close <= sig.invalidation) if sign > 0 else (c.close >= sig.invalidation)
            if through:
                return _close(db, sig, INVALIDATED, UNFILLED, f"a 5m candle CLOSED through the invalidation level {sig.invalidation} at {c.close} before the "
                                                              f"entry was reached — INVALIDATED, UNFILLED", c.open_time, run_id, now, None)
        if sig.entry_state == WAITING:
            if sig.expires_at and now >= aware(sig.expires_at) + timedelta(minutes=5) and candles_after:
                last = candles_after[-1]
                return _close(db, sig, UNFILLED, UNFILLED, f"entry window ended at {aware(sig.expires_at):%Y-%m-%d %H:%M}Z without the entry being reached — UNFILLED",
                              last.open_time, run_id, now, None)
            return last_ev
    # TRIGGERED: judge from the candles AFTER the trigger candle
    after = [c for c in candles_after if sig.triggered_at is None or aware(c.open_time) > aware(sig.triggered_at)]
    for c in after:
        if sig.status in TERMINAL:
            break
        hit_sl = (c.low <= sig.sl) if sign > 0 else (c.high >= sig.sl)
        hit_tp2 = (c.high >= sig.tp2) if sign > 0 else (c.low <= sig.tp2)
        hit_tp1 = (c.high >= sig.tp1) if sign > 0 else (c.low <= sig.tp1)
        if hit_sl and (hit_tp2 or (hit_tp1 and not sig.tp1_reached)):
            return _close(db, sig, AMBIGUOUS, None, f"AMBIGUOUS — stop {sig.sl} and a target inside the same 5m candle; no result claimed",
                          c.open_time, run_id, now, None)
        if hit_sl:
            return _close(db, sig, COMPLETED, None, f"SL {sig.sl} hit", c.open_time, run_id, now,
                          round(-abs(sig.fill_price - sig.sl) / sig.r_value, 3) if sig.r_value else -1.0)
        if hit_tp2:
            sig.tp1_reached = True                       # the price went through TP1 on its way
            return _close(db, sig, COMPLETED, None, f"TP2 {sig.tp2} hit", c.open_time, run_id, now,
                          round(abs(sig.tp2 - sig.fill_price) / sig.r_value, 3) if sig.r_value else None)
        if hit_tp1 and not sig.tp1_reached:
            sig.tp1_reached = True
            last_ev = add_event(db, sig, TP1, f"TP1 {sig.tp1} reached (simulated)", c.open_time, run_id, now)
        if sig.max_hold_until and aware(c.open_time) >= aware(sig.max_hold_until):
            r = round(sign * (c.close - sig.fill_price) / sig.r_value, 3) if sig.r_value else None
            return _close(db, sig, EXPIRED, None, f"max holding time reached with the trade still open — EXPIRED, marked to the close {c.close} "
                                                   f"(an administrative exit, kept apart from stop/target exits)", c.open_time, run_id, now, r)
    return last_ev


def open_signals(db: Session) -> list[ChSignal]:
    return db.query(ChSignal).filter(ChSignal.status.notin_(TERMINAL)).order_by(ChSignal.created_at).all()


def new_setups_today(db: Session, utc_day: date, exclude_synthetic: bool = True) -> int:
    q = db.query(ChSignal).filter(ChSignal.utc_day == utc_day)
    if exclude_synthetic:
        q = q.filter(ChSignal.data_source != "synthetic")
    return q.count()
