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


def _cost_r(sig: ShSignal) -> float | None:
    """Round-trip cost in R from the gate E ESTIMATE recorded on the signal (5.182), else None — never invented."""
    gates = ((sig.evidence or {}).get("gates") or {}).get("gates") or []
    e = next((g for g in gates if str(g.get("gate", "")).startswith("E")), None)
    cost = (e or {}).get("values", {}).get("cost_per_share")
    if cost is None or not sig.r_value:
        return None
    return round(float(cost) / sig.r_value, 4)


def compute_for(db: Session, sig: ShSignal, now: datetime) -> ShOutcome:
    """5.183 — judged from the ENTRY, not from the alert: MAE / MFE and the horizons start at the simulated fill
    (`triggered_at`, `fill_price`); a signal whose entry was never reached is UNFILLED with no excursion and no R;
    a TRIGGERED signal closed without a result is AMBIGUOUS. Net result = gross R − the cost estimate in R."""
    now = aware(now)
    out = db.query(ShOutcome).filter_by(signal_id=sig.signal_id).first()
    if out is None:
        out = ShOutcome(signal_id=sig.signal_id)
        db.add(out)
    entered = sig.entry_state == "TRIGGERED" and sig.triggered_at is not None
    horizons = dict(out.horizons or {})
    first = dict(out.first_touch or {})
    sign = 1 if sig.direction == "BUY" else -1
    fill = sig.fill_price if (entered and sig.fill_price) else sig.entry
    r_val = sig.r_value or None

    def r_of(price: float) -> float | None:
        return round(sign * (price - fill) / r_val, 3) if r_val else None

    mae = mfe = None
    bars = []
    if entered:
        start = aware(sig.triggered_at)
        bars = regular_only(load_bars(db, sig.symbol, "5m", start, now))
        bars = [b for b in bars if aware(b.ts) >= start]
        for i, b in enumerate(bars, start=1):
            adverse = r_of(b.low if sign > 0 else b.high)
            favour = r_of(b.high if sign > 0 else b.low)
            if adverse is not None:
                mae = adverse if mae is None else min(mae, adverse)
            if favour is not None:
                mfe = favour if mfe is None else max(mfe, favour)
            for name, n in HORIZONS_5M.items():
                if i == n and name not in horizons:
                    horizons[name] = {"price": b.close, "r": r_of(b.close), "pct": round((b.close - fill) / fill * 100, 3),
                                      "mae_r": mae, "mfe_r": mfe, "bar_ts": aware(b.ts).isoformat()}
            for level, key in ((sig.sl, "sl"), (sig.tp1, "tp1"), (sig.tp2, "tp2")):
                if key in first:
                    continue
                touched = (b.low <= level if key == "sl" else b.high >= level) if sign > 0 else \
                          (b.high >= level if key == "sl" else b.low <= level)
                if touched:
                    first[key] = aware(b.ts).isoformat()
        sd = sig.session_date
        daily = load_bars(db, sig.symbol, "1d", session_bounds(sd)[0], now)
        after = [b for b in daily if b.ts.astimezone(ET).date() > sd]
        for name, n in HORIZONS_1D.items():
            if name not in horizons and len(after) >= n:
                b = after[n - 1]
                horizons[name] = {"price": b.close, "r": r_of(b.close), "pct": round((b.close - fill) / fill * 100, 3),
                                  "bar_ts": aware(b.ts).isoformat()}
    else:
        after = []
    # the trade record (release C): fill, costs, times, gross and net result — nothing estimated from a quote
    cost_r = _cost_r(sig)
    t_entry = (round((aware(sig.triggered_at) - aware(sig.qualified_at)).total_seconds() / 60, 1) if entered else None)
    t_out = (round((aware(sig.status_bar_ts) - aware(sig.triggered_at)).total_seconds() / 60, 1)
             if (entered and sig.status_bar_ts and sig.status != "ACTIVE") else None)
    gross = sig.result_r if (entered and sig.status != "ACTIVE") else None
    net = round(gross - cost_r, 3) if (gross is not None and cost_r is not None) else None
    horizons["trade"] = {"entered": entered, "fill_price": fill if entered else None, "cost_r": cost_r,
                         "cost_kind": "ESTIMATE" if cost_r is not None else "UNKNOWN (signal created before the cost model)",
                         "gross_r": gross, "net_r": net, "time_to_entry_min": t_entry, "time_to_outcome_min": t_out,
                         "final": ("OPEN" if sig.status == "ACTIVE" and entered else "UNFILLED" if not entered else
                                   "AMBIGUOUS" if gross is None else "WIN" if gross > 0.05 else "LOSS" if gross < -0.05 else "BREAKEVEN")}
    out.horizons = horizons
    out.first_touch = first
    out.mae_r = mae if mae is not None else (out.mae_r if entered else None)
    out.mfe_r = mfe if mfe is not None else (out.mfe_r if entered else None)
    out.bars_used = len(bars)
    if gross is not None:
        out.result_r = gross
        out.result_kind = {"COMPLETED": "TP2" if gross > 0 else "SL", "INVALIDATED": "INVALIDATED_MTM",
                           "EXPIRED": "EXPIRED_MTM"}.get(sig.status, "pending")
    elif sig.status != "ACTIVE":
        out.result_r = None
        out.result_kind = "AMBIGUOUS" if entered else "UNFILLED"
    want = set(HORIZONS_5M) | set(HORIZONS_1D)
    if not entered and sig.status != "ACTIVE":
        out.status = "complete"                      # nothing more will ever be measured for an unfilled plan
    elif want <= set(horizons):
        out.status = "complete"
    elif bars or after:
        out.status = "partial"
    elif now - aware(sig.qualified_at) > timedelta(days=7):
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
