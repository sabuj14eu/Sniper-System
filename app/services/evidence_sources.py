"""🧾 EVIDENCE SOURCES — per symbol, the five explicit states Shyam's
architecture order (2026-10-14, §4) requires, so the system never silently
loses its primary evidence:

  pine_alert      RECEIVED (last at, age) · MISSING (the EA fired on a bar
                  Pine did not, or Pine silent beyond its window while the
                  alerts are recorded EXPIRED/EXPIRING) · SILENT (nothing
                  from either on this symbol) · NEVER
  ea18            AVAILABLE (last MT5 EA post, age) · SILENT · NEVER
  v7_analysis     AVAILABLE (last independent-engine / v7 decision, age) ·
                  SILENT · NEVER
  parity          VERIFIED n · UNVERIFIED n · DIVERGENT · NOT COMPARABLE ·
                  NO DATA (from source_parity)
  primary         the word for what the evidence rests on right now:
                  PINE · EA18 (labelled, parity <word>) · NONE — an EA18
                  signal is never relabelled as a Pine signal

Read-only; display and the shadow record only.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.models.trading import DecisionEvent, Signal
from app.services.market_time import aware

RULE = "evidence-sources-v1"
SYMBOLS = ("GOLD", "SILVER", "US100")
PINE_WINDOW_H = 48           # Pine silent longer than this while the EA speaks = MISSING
UNKNOWN = "UNKNOWN"


def _age_h(now: datetime, ts: datetime | None) -> float | None:
    return None if ts is None else round((now - aware(ts)).total_seconds() / 3600, 1)


def report(db: Session, symbols=SYMBOLS, now: datetime | None = None, parity: dict | None = None) -> dict:
    from app.services.routes import _is_pine, alerts_expiry
    from app.services.source_parity import audit

    now = aware(now) if now else datetime.now(timezone.utc)
    par = parity or audit(db, symbols=symbols, now=now)
    alerts = alerts_expiry(db, now)
    rows = (db.query(Signal).filter(Signal.created_at >= now - timedelta(days=30), Signal.symbol.in_(symbols))
            .order_by(Signal.created_at.desc()).limit(4000).all())
    last_pine, last_ea = {}, {}
    for s in rows:
        rp = s.raw_payload or {}
        if str(rp.get("origin") or "").lower() == "session_caller":
            continue
        if (s.system or "") == "mt5":
            last_ea.setdefault(s.symbol, s)
        elif _is_pine(rp, s.system or ""):
            last_pine.setdefault(s.symbol, s)
    dec = (db.query(DecisionEvent).filter(DecisionEvent.created_at >= now - timedelta(days=30),
                                           DecisionEvent.symbol.in_(symbols))
           .order_by(DecisionEvent.created_at.desc()).limit(4000).all())
    last_v7 = {}
    for d in dec:
        last_v7.setdefault(d.symbol, d)
    out = {}
    for sym in symbols:
        p, e, v = last_pine.get(sym), last_ea.get(sym), last_v7.get(sym)
        pa, ea_, va = _age_h(now, p.created_at if p else None), _age_h(now, e.created_at if e else None), _age_h(now, v.created_at if v else None)
        pv = par["verdicts"].get(sym, {})
        if p is None and e is None:
            pine_state, pine_why = "NEVER", "no Pine alert and no EA post for this symbol in 30 days"
        elif p is None:
            pine_state, pine_why = "MISSING", "the EA has posted, Pine never has — alert not created, capped or expired"
        elif e is not None and pa is not None and pa > PINE_WINDOW_H and (ea_ or 0) < pa:
            pine_state, pine_why = "MISSING", f"Pine silent {pa} h while the EA posted {ea_} h ago"
        elif alerts.get("state") == "EXPIRED":
            pine_state, pine_why = "MISSING", "TradingView alerts recorded EXPIRED — every Pine alert is dead until recreated"
        elif pa is not None and pa > PINE_WINDOW_H:
            pine_state, pine_why = "SILENT", f"last Pine alert {pa} h ago; no EA witness to say whether a bar fired"
        else:
            pine_state, pine_why = "RECEIVED", f"last Pine alert {pa} h ago ({(p.raw_payload or {}).get('pine_ver') or '?'})"
        ea_state = "NEVER" if e is None else ("AVAILABLE" if (ea_ or 0) <= PINE_WINDOW_H else "SILENT")
        v7_state = "NEVER" if v is None else ("AVAILABLE" if (va or 0) <= PINE_WINDOW_H else "SILENT")
        if pine_state == "RECEIVED":
            primary = "PINE"
        elif ea_state == "AVAILABLE":
            primary = f"EA18 (labelled EA18, parity {pv.get('word', UNKNOWN)})"
        elif v7_state == "AVAILABLE":
            primary = "V7 ANALYSIS (independent engine; no sensor)"
        else:
            primary = "NONE"
        out[sym] = {
            "pine_alert": {"state": pine_state, "why": pine_why, "age_h": pa,
                           "signal_id": p.signal_id if p else None, "version": (p.raw_payload or {}).get("pine_ver") if p else None},
            "ea18": {"state": ea_state, "age_h": ea_, "signal_id": e.signal_id if e else None,
                     "version": (e.raw_payload or {}).get("pine_ver") if e else None,
                     "note": "the EA reports Pine's version string, not its own — a sensor version is still owed (ROUTE_API_CONTRACT §MT5)"},
            "v7_analysis": {"state": v7_state, "age_h": va, "status": v.status if v else None,
                            "route": ((v.raw_payload or {}).get("route") or UNKNOWN) if v else None},
            "parity": {"word": pv.get("word", "NO DATA"), "why": pv.get("why", ""), "paired": pv.get("paired", 0),
                       "pine_only": pv.get("pine_only", 0), "mt5_only": pv.get("mt5_only", 0), "classes": pv.get("classes", {})},
            "primary": primary,
        }
    return {"rule": RULE, "as_of": now, "alerts": alerts, "symbols": out,
            "law": ("a missing Pine alert is said, never manufactured; an EA18 signal is never labelled Pine; "
                    "parity is VERIFIED only on ≥20 paired bars with no class A/C/F mismatch")}
