"""What happened after the alert — from CLOSED bars only.

For every signal: MAE / MFE in R at fixed horizons after the trigger bar
(15m, 1h, 4h in 5m bars; 1d, 5d in daily bars), first touch of TP1 /
TP2 / SL, and the result in R the lifecycle recorded. A horizon whose
bars are not stored yet is `pending`; nothing is estimated from a quote.
"""
from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from stockhunter.bars import load_bars, regular_only
from stockhunter.clock import ET, aware, previous_trading_day, session_bounds, trading_days_back
from stockhunter.models import ShOutcome, ShSignal

HORIZONS_5M = {"15m": 3, "1h": 12, "4h": 48}
HORIZONS_1D = {"1d": 1, "5d": 5}


def _r(sig: ShSignal, price: float) -> float | None:
    if not sig.r_value:
        return None
    sign = 1 if sig.direction == "BUY" else -1
    return round(sign * (price - sig.entry) / sig.r_value, 3)


def compute_for(db: Session, sig: ShSignal, now: datetime) -> ShOutcome:
    now = aware(now)
    out = db.query(ShOutcome).filter_by(signal_id=sig.signal_id).first()
    if out is None:
        out = ShOutcome(signal_id=sig.signal_id)
        db.add(out)
    start = aware(sig.qualified_at)
    bars = regular_only(load_bars(db, sig.symbol, "5m", start, now))
    bars = [b for b in bars if aware(b.ts) >= start]
    sign = 1 if sig.direction == "BUY" else -1
    horizons = dict(out.horizons or {})
    first = dict(out.first_touch or {})
    mae = mfe = None
    for i, b in enumerate(bars, start=1):
        adverse = _r(sig, b.low if sign > 0 else b.high)
        favour = _r(sig, b.high if sign > 0 else b.low)
        mae = adverse if mae is None else min(mae, adverse)
        mfe = favour if mfe is None else max(mfe, favour)
        for name, n in HORIZONS_5M.items():
            if i == n and name not in horizons:
                horizons[name] = {"price": b.close, "r": _r(sig, b.close), "pct": round((b.close - sig.entry) / sig.entry * 100, 3),
                                  "mae_r": mae, "mfe_r": mfe, "bar_ts": aware(b.ts).isoformat()}
        for level, key in ((sig.sl, "sl"), (sig.tp1, "tp1"), (sig.tp2, "tp2")):
            if key in first:
                continue
            touched = (b.low <= level if key == "sl" else b.high >= level) if sign > 0 else \
                      (b.high >= level if key == "sl" else b.low <= level)
            if touched:
                first[key] = aware(b.ts).isoformat()
    # Daily horizons: the close of the Nth trading day after the session.
    sd = sig.session_date
    daily = load_bars(db, sig.symbol, "1d", session_bounds(sd)[0], now)
    after = [b for b in daily if b.ts.astimezone(ET).date() > sd]
    for name, n in HORIZONS_1D.items():
        if name not in horizons and len(after) >= n:
            b = after[n - 1]
            horizons[name] = {"price": b.close, "r": _r(sig, b.close), "pct": round((b.close - sig.entry) / sig.entry * 100, 3),
                              "bar_ts": aware(b.ts).isoformat()}
    out.horizons = horizons
    out.first_touch = first
    out.mae_r = mae if mae is not None else out.mae_r
    out.mfe_r = mfe if mfe is not None else out.mfe_r
    out.bars_used = len(bars)
    if sig.result_r is not None and sig.entry_state == "TRIGGERED":
        out.result_r = sig.result_r
        out.result_kind = {"COMPLETED": "TP2" if sig.result_r > 0 else "SL", "INVALIDATED": "INVALIDATED_MTM",
                           "EXPIRED": "EXPIRED_MTM"}.get(sig.status, "pending")
    elif sig.status != "ACTIVE":
        # 5.178: never entered → UNFILLED; entered but no result (stop and target in one bar) → AMBIGUOUS
        out.result_r = None
        out.result_kind = "AMBIGUOUS" if sig.entry_state == "TRIGGERED" else "UNFILLED"
    want = set(HORIZONS_5M) | set(HORIZONS_1D)
    if want <= set(horizons):
        out.status = "complete"
    elif bars or after:
        out.status = "partial"
    elif now - start > timedelta(days=7):
        out.status = "no_data"
    else:
        out.status = "pending"
    out.computed_at = now
    return out


def compute_outcomes(db: Session, now: datetime, limit: int = 300) -> dict:
    """Every signal whose outcome is not complete, oldest first."""
    done = {r.signal_id for r in db.query(ShOutcome.signal_id).filter(ShOutcome.status == "complete").all()}
    sigs = [s for s in db.query(ShSignal).order_by(ShSignal.created_at).all() if s.signal_id not in done][:limit]
    counts = {"computed": 0, "complete": 0, "partial": 0, "pending": 0, "no_data": 0}
    for s in sigs:
        o = compute_for(db, s, now)
        counts["computed"] += 1
        counts[o.status] = counts.get(o.status, 0) + 1
    db.commit()
    return counts


def ensure_bars_for_outcomes(db: Session, provider, now: datetime, max_symbols: int = 100, record=None) -> dict:
    """Fetch the bars the recorder needs for signals of EARLIER sessions
    (today's are stored by the scanner). Bounded per call."""
    from stockhunter.bars import fetch_and_store
    from stockhunter.provider.base import ProviderError

    now = aware(now)
    today = now.astimezone(ET).date()
    done = {r.signal_id for r in db.query(ShOutcome.signal_id).filter(ShOutcome.status == "complete").all()}
    syms: dict[str, datetime] = {}
    for s in db.query(ShSignal).order_by(ShSignal.created_at).all():
        if s.signal_id in done or s.session_date >= today:
            continue
        syms[s.symbol] = min(syms.get(s.symbol, aware(s.qualified_at)), aware(s.qualified_at))
    fetched, failed = 0, 0
    for sym, start in list(syms.items())[:max_symbols]:
        try:
            fetch_and_store(db, provider, sym, "5m", start, now, now)
            d0 = previous_trading_day(start.astimezone(ET).date() + timedelta(days=1))
            fetch_and_store(db, provider, sym, "1d", session_bounds(d0)[0], now, now)
            fetched += 1
        except ProviderError as exc:
            failed += 1
            if record:
                record(exc.kind, exc.endpoint, exc.detail, exc.http_status)
    db.commit()
    return {"symbols": len(syms), "fetched": fetched, "failed": failed}
