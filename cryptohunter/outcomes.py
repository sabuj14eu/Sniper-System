"""What happened after — from CLOSED 5m candles only, measured from the
simulated fill. MAE / MFE in R, horizons (15m · 1h · 4h · 1d after the
fill), first touch of SL / TP1 / TP2, the trade record (gross R, cost
ESTIMATE in R, net R, time to entry, time to outcome, final word). An
unfilled plan has no excursion and no R; an AMBIGUOUS one has no result.
"""
from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from cryptohunter.candles import load_candles
from cryptohunter.clock import aware
from cryptohunter.models import ChOutcome, ChSignal
from cryptohunter.signals import TERMINAL

HORIZONS_5M = {"15m": 3, "1h": 12, "4h": 48, "1d": 288}


def exit_kind(sig: ChSignal) -> str:
    """How a closed, entered signal closed: TP2 / SL (prices the plan named) or EXPIRED_MTM (marked to a close) / AMBIGUOUS."""
    if sig.status == "COMPLETED":
        return "TP2" if "TP2" in (sig.status_reason or "") else "SL" if (sig.status_reason or "").startswith("SL") else "OTHER"
    if sig.status == "EXPIRED":
        return "EXPIRED_MTM"
    if sig.status == "AMBIGUOUS":
        return "AMBIGUOUS"
    return sig.status


def compute_for(db: Session, sig: ChSignal, now: datetime) -> ChOutcome:
    now = aware(now)
    out = db.query(ChOutcome).filter_by(signal_id=sig.signal_id).first()
    if out is None:
        out = ChOutcome(signal_id=sig.signal_id)
        db.add(out)
    entered = sig.entry_state == "TRIGGERED" and sig.triggered_at is not None
    horizons = {k: v for k, v in (out.horizons or {}).items() if k != "trade"}
    first = dict(out.first_touch or {})
    sign = 1 if sig.direction == "BUY" else -1
    fill = sig.fill_price if (entered and sig.fill_price) else sig.entry
    r_val = sig.r_value or None

    def r_of(price: float) -> float | None:
        return round(sign * (price - fill) / r_val, 3) if r_val else None

    mae = mfe = None
    rows = []
    if entered:
        start = aware(sig.triggered_at)
        end = aware(sig.status_candle_ts) if (sig.status in TERMINAL and sig.status_candle_ts) else now
        rows = [c for c in load_candles(db, sig.symbol, "5m", start, end) if aware(c.open_time) > start]
        for i, c in enumerate(rows, start=1):
            adverse = r_of(c.low if sign > 0 else c.high)
            favour = r_of(c.high if sign > 0 else c.low)
            if adverse is not None:
                mae = adverse if mae is None else min(mae, adverse)
            if favour is not None:
                mfe = favour if mfe is None else max(mfe, favour)
            for name, n in HORIZONS_5M.items():
                if i == n and name not in horizons:
                    horizons[name] = {"price": c.close, "r": r_of(c.close), "pct": round((c.close - fill) / fill * 100, 3), "mae_r": mae, "mfe_r": mfe,
                                      "candle_ts": aware(c.open_time).isoformat()}
            for level, key in ((sig.sl, "sl"), (sig.tp1, "tp1"), (sig.tp2, "tp2")):
                if key in first:
                    continue
                touched = (c.low <= level if key == "sl" else c.high >= level) if sign > 0 else (c.high >= level if key == "sl" else c.low <= level)
                if touched:
                    first[key] = aware(c.open_time).isoformat()
    cost_r = sig.cost_r
    t_entry = round((aware(sig.triggered_at) - aware(sig.qualified_at)).total_seconds() / 60, 1) if entered else None
    t_out = (round((aware(sig.status_candle_ts) - aware(sig.triggered_at)).total_seconds() / 60, 1)
             if (entered and sig.status_candle_ts and sig.status in TERMINAL) else None)
    gross = sig.result_r if (entered and sig.status in TERMINAL) else None
    net = round(gross - cost_r, 3) if (gross is not None and cost_r is not None) else None
    final = ("OPEN" if (sig.status not in TERMINAL and entered) else "WAITING" if sig.status not in TERMINAL else "UNFILLED" if not entered
             else "AMBIGUOUS" if gross is None else "WIN" if gross > 0.05 else "LOSS" if gross < -0.05 else "BREAKEVEN")
    horizons["trade"] = {"entered": entered, "fill_price": fill if entered else None, "cost_r": cost_r,
                         "cost_kind": "ESTIMATE" if cost_r is not None else "UNKNOWN", "gross_r": gross, "net_r": net,
                         "time_to_entry_min": t_entry, "time_to_outcome_min": t_out, "final": final, "exit_kind": exit_kind(sig) if sig.status in TERMINAL else None}
    out.horizons, out.first_touch = horizons, first
    out.mae_r = mae if mae is not None else (out.mae_r if entered else None)
    out.mfe_r = mfe if mfe is not None else (out.mfe_r if entered else None)
    out.candles_used = len(rows)
    if gross is not None:
        out.result_r, out.result_kind = gross, exit_kind(sig)
    elif sig.status in TERMINAL:
        out.result_r, out.result_kind = None, ("AMBIGUOUS" if entered else "UNFILLED")
    else:
        out.result_r, out.result_kind = None, "pending"
    want = set(HORIZONS_5M)
    if sig.status in TERMINAL and not entered:
        out.status = "complete"
    elif sig.status in TERMINAL and want <= set(horizons):
        out.status = "complete"
    elif sig.status in TERMINAL and now - aware(sig.status_candle_ts or sig.qualified_at) > timedelta(days=2):
        out.status = "complete"          # the horizons after the close are not measured further than the stored candles allow
    elif rows:
        out.status = "partial"
    elif now - aware(sig.qualified_at) > timedelta(days=7):
        out.status = "no_data"
    else:
        out.status = "pending"
    out.computed_at = now
    return out


def compute_outcomes(db: Session, now: datetime, limit: int = 300) -> dict:
    done = {r.signal_id for r in db.query(ChOutcome.signal_id).filter(ChOutcome.status == "complete").all()}
    sigs = [s for s in db.query(ChSignal).order_by(ChSignal.created_at).all() if s.signal_id not in done][:limit]
    counts = {"computed": 0, "complete": 0, "partial": 0, "pending": 0, "no_data": 0}
    for s in sigs:
        o = compute_for(db, s, now)
        counts["computed"] += 1
        counts[o.status] = counts.get(o.status, 0) + 1
    db.commit()
    return counts
