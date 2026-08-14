"""🎛️ Trade Desk — ask any asset for its levels, on demand (v3.19).

The user's problem: the Autonomous Bot's levels appear on scheduled pages
and are easy to miss. This service answers "what are the nearest levels
for THIS asset, right now?" for any tracked symbol, in two horizons:

    INTRADAY  15m — the SAME auto-v1 candidate every other lane sees
                    (composed from the frozen DecisionSnapshot, never
                    recomputed here, so the desk can never disagree with
                    /three-lane about the same instant)
    SWING     4h  — the SAME disclosed rules applied to the higher
                    timeframe (engine swing-v1), for position-style setups

Constitutional position, unchanged: both lanes are PAPER RESEARCH. They
are not production plans, never become READY, never reach an executor.
The validated production plan remains planner.build_plan alone, and it is
shown beside these so the two can never be confused.

Every level is a stored structural level or fixed ATR arithmetic — the
desk invents nothing, and a stale feed produces NO levels (Freshness Law).
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.models.trading import Candle
from app.models.user import utcnow
from app.services.autonomous import MIN_RR, SL_ATR
from app.services.market_time import (TF_MINUTES, aware, closed_only,
                                      market_reference_time)
from app.services.precision import px_round
from app.services.scanner import STALE_BARS, atr, structure_state

SWING_TF = "4h"
SWING_VERSION = "swing-v1"
SWING_LOOKBACK = 40      # bars used for the structural high/low
MIN_BARS = 60            # below this the structure read is not trustworthy

# How close price must be to call an entry "reachable now" — in ATR, so it
# scales with the instrument instead of a fake universal pip distance.
AT_ZONE_ATR = 0.25
NEAR_ATR = 1.0


def distance_note(last: float | None, entry: float | None,
                  atr_val: float | None) -> dict:
    """How far price is from the entry, in ATR and percent. This is the
    'nearest entry' answer: a limit 4 ATR away is not actionable today,
    and saying so is more useful than printing the number alone."""
    if last is None or entry is None or not atr_val:
        return {"state": "UNKNOWN", "atr_away": None, "pct_away": None,
                "note": "no price or ATR — distance unknown"}
    diff = abs(last - entry)
    a = round(diff / atr_val, 2)
    pct = round(diff / last * 100, 3) if last else None
    if a <= AT_ZONE_ATR:
        state, note = "AT ZONE", "price is sitting at the level right now"
    elif a <= NEAR_ATR:
        state, note = "NEAR", "within 1 ATR — could be reached this session"
    elif a <= 3:
        state, note = "APPROACHING", "1-3 ATR away — likely needs a pullback"
    else:
        state, note = "FAR", "more than 3 ATR away — not a today setup"
    return {"state": state, "atr_away": a, "pct_away": pct, "note": note}


def _rules(structure, r_high, r_low, atr_val, symbol):
    """The auto-v1 setup arithmetic, shared by both horizons so the swing
    lane can never drift from the intraday one."""
    if structure == "HH/HL":
        entry = r_low
        return ("BUY", "BUY LIMIT", entry, entry - SL_ATR * atr_val,
                r_high, r_high + atr_val)
    if structure == "LH/LL":
        entry = r_high
        return ("SELL", "SELL LIMIT", entry, entry + SL_ATR * atr_val,
                r_low, r_low - atr_val)
    return (None, None, None, None, None, None)


def swing_candidate(db: Session, symbol: str) -> dict:
    """The 4h structural pullback candidate — same rules, slower horizon.
    WAIT with explicit reason codes whenever a gate fails; never a
    manufactured entry."""
    now = utcnow()
    base = {"engine": SWING_VERSION, "symbol": symbol, "tf": SWING_TF,
            "ts": now.isoformat()}
    rows = (db.query(Candle).filter(Candle.symbol == symbol,
                                    Candle.tf == SWING_TF)
            .order_by(Candle.ts.desc()).limit(240).all())
    rows.reverse()
    rows = closed_only(rows, SWING_TF)          # a forming bar never counts
    if len(rows) < MIN_BARS:
        return {**base, "decision": "WAIT", "reasons": ["NO_HISTORY"],
                "note": f"only {len(rows)} closed 4h bars stored — "
                        f"{MIN_BARS} needed before structure is trustworthy"}

    last_bar = rows[-1]
    age_min = int((market_reference_time(symbol, now)
                   - aware(last_bar.ts)).total_seconds() // 60)
    fresh = age_min <= TF_MINUTES[SWING_TF] * STALE_BARS
    atr_val = atr(rows)
    structure = structure_state(rows)
    window = rows[-SWING_LOOKBACK:]
    r_high = px_round(max(c.high for c in window), symbol)
    r_low = px_round(min(c.low for c in window), symbol)
    last = last_bar.close

    reasons = []
    if not fresh:
        reasons.append("DATA_STALE")
    if not atr_val:
        reasons.append("NO_ATR")
    if structure not in ("HH/HL", "LH/LL"):
        reasons.append("STRUCTURE_MIXED")
    common = {**base, "structure": structure, "atr": round(atr_val, 5) if atr_val else None,
              "recent_high": r_high, "recent_low": r_low,
              "last_close": px_round(last, symbol), "bars": len(rows),
              "age_min": age_min, "freshness": "LIVE" if fresh else "STALE"}
    if reasons:
        return {**common, "decision": "WAIT", "reasons": reasons}

    direction, order_type, entry, sl, tp1, tp2 = _rules(
        structure, r_high, r_low, atr_val, symbol)
    risk = abs(entry - sl)
    rr1 = round(abs(tp1 - entry) / risk, 2) if risk else None
    if not rr1 or rr1 < MIN_RR:
        return {**common, "decision": "WAIT", "reasons": ["RR_TOO_LOW"],
                "rr1": rr1}
    return {**common, "decision": direction, "order_type": order_type,
            "entry": px_round(entry, symbol), "sl": px_round(sl, symbol),
            "tp1": px_round(tp1, symbol), "tp2": px_round(tp2, symbol),
            "rr1": rr1, "rr2": round(abs(tp2 - entry) / risk, 2) if risk else None,
            "why": f"{structure} pullback on 4h: {order_type} at the 40-bar "
                   f"structural level, SL {SL_ATR} ATR beyond it, TP at the "
                   f"opposite structural level",
            "distance": distance_note(last, entry, atr_val)}


def desk_view(db: Session, symbol: str, user_id: int | None = None) -> dict:
    """Everything the platform knows about ONE asset's levels right now:
    the production plan (authority), the intraday paper candidate, the
    swing paper candidate, and how far price sits from each entry."""
    from app.services.autonomous import autonomous_candidate
    from app.services.decision_snapshot import build_decision_snapshot

    ds = build_decision_snapshot(db, symbol, user_id=user_id)
    intraday = autonomous_candidate(ds)
    levels = (ds["market"].get("levels") or {})
    last = ds["market"].get("last_close")
    if intraday.get("decision") in ("BUY", "SELL"):
        intraday["distance"] = distance_note(last, intraday.get("entry"),
                                             levels.get("atr"))
    plan = ds["decision"]
    if plan.get("entry"):
        plan = {**plan, "distance": distance_note(last, plan.get("entry"),
                                                  levels.get("atr"))}
    return {"symbol": symbol, "snapshot": ds, "plan": plan,
            "intraday": intraday, "swing": swing_candidate(db, symbol),
            "last_close": last, "atr": levels.get("atr"),
            "freshness": {k: ds["freshness"][k]["state"] for k in ds["freshness"]},
            "news": ds["news"]["risk"], "fingerprint": ds.get("fingerprint")}


def tracked_symbols(db: Session) -> list[str]:
    """Every symbol with stored candles — the desk covers more than the
    8-asset core universe, because OIL/XRPUSD signals exist too."""
    rows = db.query(Candle.symbol).distinct().all()
    return sorted({r[0] for r in rows})
