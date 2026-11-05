"""Regime L — the ledger as a dataset. Every record is a signal the live scanner actually wrote, with the
closed bars it could have been judged on, its gate E cost estimate and its recorded outcome. Nothing is
written back; the ORM objects are read and dropped."""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from sqlalchemy import func
from sqlalchemy.orm import Session

from stockhunter.bars import day_window, load_bars, regular_only
from stockhunter.clock import ET, aware, session_bounds
from stockhunter.models import ShBar, ShSignal, ShUniverse
from stockhunter.research.simulate import Plan


@dataclass
class TradeRecord:
    signal_id: str
    symbol: str
    family: str
    direction: str
    order_kind: str
    session_date: date
    tier: str
    qualified_at: datetime
    expires_at: datetime | None
    plan: Plan
    price_at_qualify: float
    atr_5m: float | None
    atr_1d: float | None
    rvol: float | None
    trend_1d: str
    hour_et: int
    # the ledger's own record
    entry_state: str | None
    status: str
    status_reason: str
    result_r_ledger: float | None
    cost_per_share_gate_e: float | None
    bars: list = field(default_factory=list)      # closed regular 5m bars from the qualifying bar's end
    session_over: bool = True

    @property
    def distance_atr5m(self) -> float | None:
        if not self.atr_5m:
            return None
        return round(abs(self.plan.entry - self.price_at_qualify) / self.atr_5m, 3)


def _gate_e_cost(sig: ShSignal) -> float | None:
    gates = ((sig.evidence or {}).get("gates") or {}).get("gates") or []
    e = next((g for g in gates if str(g.get("gate", "")).startswith("E")), None)
    v = (e or {}).get("values", {}).get("cost_per_share")
    return float(v) if v is not None else None


def _plan_of(sig: ShSignal) -> Plan:
    kind = str(((sig.evidence or {}).get("levels") or {}).get("order_type") or "STOP").upper()
    return Plan(direction=sig.direction, order_kind=kind, entry=sig.entry, sl=sig.sl, tp1=sig.tp1, tp2=sig.tp2,
                r_value=sig.r_value or abs(sig.entry - sig.sl), trigger_level=sig.trigger_level,
                expires_at=aware(sig.expires_at) if sig.expires_at else None)


def load_records(db: Session, d_from: date, d_to: date, as_of: datetime, with_bars: bool = True) -> list[TradeRecord]:
    """Non-synthetic signals with session_date in [d_from, d_to]; bars loaded from the store the scanner wrote."""
    as_of = aware(as_of)
    sigs = (db.query(ShSignal).filter(ShSignal.session_date >= d_from, ShSignal.session_date <= d_to,
                                      ShSignal.data_source != "synthetic").order_by(ShSignal.created_at).all())
    out: list[TradeRecord] = []
    for s in sigs:
        m = (s.evidence or {}).get("metrics") or {}
        q = aware(s.qualified_at)
        rec = TradeRecord(signal_id=s.signal_id, symbol=s.symbol, family=s.family, direction=s.direction,
                          order_kind=str(((s.evidence or {}).get("levels") or {}).get("order_type") or "STOP").upper(),
                          session_date=s.session_date, tier=s.session_tier or "", qualified_at=q,
                          expires_at=aware(s.expires_at) if s.expires_at else None, plan=_plan_of(s),
                          price_at_qualify=s.price_at_qualify, atr_5m=s.atr_5m, atr_1d=m.get("atr_1d"), rvol=s.rvol_at_qualify,
                          trend_1d=str(m.get("trend_1d") or ""), hour_et=q.astimezone(ET).hour,
                          entry_state=s.entry_state, status=s.status, status_reason=s.status_reason or "",
                          result_r_ledger=s.result_r, cost_per_share_gate_e=_gate_e_cost(s))
        if with_bars:
            lo, hi = day_window(s.session_date)
            bars = regular_only(load_bars(db, s.symbol, "5m", lo, min(hi, as_of)))
            rec.bars = [b for b in bars if aware(b.ts) >= q and aware(b.ts) + timedelta(minutes=5) <= as_of]
            rec.session_over = as_of >= session_bounds(s.session_date)[1]
        out.append(rec)
    return out


def session_dates(records: list[TradeRecord]) -> list[date]:
    return sorted({r.session_date for r in records})


def split_sessions(dates: list[date], splits: dict) -> dict:
    """Chronological train / validation / holdout by session date with an embargo of whole sessions between
    slices. Returns the date lists and the boundaries, so the report can print them."""
    dates = sorted(dates)
    n = len(dates)
    emb = int(splits.get("embargo_sessions", 1))
    n_train = int(n * float(splits.get("train", 0.6)))
    n_val = int(n * float(splits.get("validation", 0.2)))
    train = dates[:n_train]
    val = dates[n_train + emb:n_train + emb + n_val]
    hold = dates[n_train + emb + n_val + emb:]
    return {"train": train, "validation": val, "holdout": hold, "embargo_sessions": emb, "sessions": n,
            "boundaries": {"train": (train[0].isoformat(), train[-1].isoformat()) if train else None,
                           "validation": (val[0].isoformat(), val[-1].isoformat()) if val else None,
                           "holdout": (hold[0].isoformat(), hold[-1].isoformat()) if hold else None}}


def populations(records: list[TradeRecord]) -> dict:
    entered = [r for r in records if r.entry_state == "TRIGGERED"]
    return {"qualified": len(records), "filled": len(entered),
            "resolved": sum(1 for r in entered if r.status != "ACTIVE" and r.result_r_ledger is not None),
            "ambiguous": sum(1 for r in entered if r.status != "ACTIVE" and r.result_r_ledger is None),
            "open": sum(1 for r in entered if r.status == "ACTIVE"),
            "unfilled": sum(1 for r in records if r.entry_state in ("INVALIDATED", "EXPIRED", "UNFILLED_LEGACY")),
            "waiting": sum(1 for r in records if r.entry_state == "WAITING_FOR_ENTRY" and r.status == "ACTIVE")}


def data_fingerprint(db: Session) -> dict:
    """What the data looked like when the run read it — counts and bounds, hashed. A result is only as
    reproducible as the data it names."""
    out = {}
    for tf in ("5m", "1d"):
        n, lo, hi = db.query(func.count(ShBar.id), func.min(ShBar.ts), func.max(ShBar.ts)).filter(ShBar.tf == tf).one()
        out[f"bars_{tf}"] = {"n": int(n or 0), "min_ts": lo.isoformat() if lo else None, "max_ts": hi.isoformat() if hi else None}
    n, lo, hi = db.query(func.count(ShSignal.id), func.min(ShSignal.session_date), func.max(ShSignal.session_date)) \
        .filter(ShSignal.data_source != "synthetic").one()
    out["signals"] = {"n": int(n or 0), "from": lo.isoformat() if lo else None, "to": hi.isoformat() if hi else None}
    out["universe_rows"] = int(db.query(func.count(ShUniverse.id)).scalar() or 0)
    out["hash"] = hashlib.sha1(json.dumps(out, sort_keys=True).encode()).hexdigest()[:12]
    return out
