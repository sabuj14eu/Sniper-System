"""v5.98 — INSTRUMENT SPECS ARE WITNESSED (rule `instrument-spec-v1`).

Lots (real) on the trade page was sized from a constant in code
(GOLD 100, SILVER 5000). The bot session then read the broker's own
symbol specification from an ICMarketsEU-Demo terminal: XAGUSD contract
size 1000, not 5000 — a five-times lot error waiting for the first real
order. A contract size is a broker fact with a source and a date, so it
lives in a table with both, and a symbol with no row is NOT sized.

Two ways a row is born, both named in `source`:
  - the MT5 reporter pushes `symbol_info` on its account heartbeat
    (append-only optional key `specs`; older reporters send nothing and
    change nothing);
  - a human-relayed probe is recorded by `scripts/instrument_specs.py`.

Sizing: lots = risk_usd / (stop_points × contract_size × usd_per_quote),
rounded DOWN to the broker's lot step (refuse more, never less). Below
the broker's minimum lot the answer is "cannot size at this risk", never
the minimum — the minimum would risk MORE than the user's setting.
"""
from __future__ import annotations

import math
from datetime import datetime

from sqlalchemy.orm import Session

from app.models.trading import InstrumentSpec
from app.models.user import utcnow

RULE = "instrument-spec-v1"


def upsert(db: Session, symbol: str, contract_size: float, *, server: str = "", broker_symbol: str = "",
           volume_min: float | None = None, volume_step: float | None = None, digits: int | None = None,
           quote_ccy: str = "", source: str = "", witnessed_at: datetime | None = None) -> InstrumentSpec:
    """One row per (symbol, server); a new witness replaces the old one and
    keeps its own date. Never silently merges two servers."""
    symbol, server = symbol.upper(), (server or "").strip()
    row = db.query(InstrumentSpec).filter_by(symbol=symbol, server=server).first()
    if row is None:
        row = InstrumentSpec(symbol=symbol, server=server, contract_size=float(contract_size))
        db.add(row)
    row.contract_size = float(contract_size)
    row.broker_symbol = (broker_symbol or row.broker_symbol or "").upper()
    row.volume_min = float(volume_min) if volume_min is not None else row.volume_min
    row.volume_step = float(volume_step) if volume_step is not None else row.volume_step
    row.digits = int(digits) if digits is not None else row.digits
    row.quote_ccy = (quote_ccy or row.quote_ccy or "").upper()
    row.source = source or row.source
    row.witnessed_at = witnessed_at or utcnow()
    row.recorded_at = utcnow()
    db.flush()
    return row


def as_dict(row: InstrumentSpec) -> dict:
    return {"rule": RULE, "symbol": row.symbol, "broker_symbol": row.broker_symbol, "server": row.server,
            "contract_size": row.contract_size, "volume_min": row.volume_min, "volume_step": row.volume_step,
            "digits": row.digits, "quote_ccy": row.quote_ccy, "source": row.source,
            "witnessed_at": row.witnessed_at, "recorded_at": row.recorded_at}


def specs_for(db: Session, symbols: list[str], server: str | None = None) -> dict[str, dict]:
    """The spec per symbol: the named server's row when it exists, else the
    newest witnessed row for that symbol (its server is shown, so a
    mismatch is visible, never hidden)."""
    rows = db.query(InstrumentSpec).filter(InstrumentSpec.symbol.in_([s.upper() for s in symbols])).all()
    by: dict[str, list] = {}
    for r in rows:
        by.setdefault(r.symbol, []).append(r)
    out: dict[str, dict] = {}
    for sym, rs in by.items():
        pick = next((r for r in rs if server and r.server == server), None)
        if pick is None:
            pick = max(rs, key=lambda r: (r.witnessed_at.isoformat() if r.witnessed_at else ""))
        out[sym] = as_dict(pick)
    return out


def usd_per_quote(symbol: str, spec: dict, price: float | None) -> tuple[float | None, str]:
    """USD value of one unit of the profit currency. USD → 1. A USD-based
    pair quoted in its own counter (USDJPY in JPY) → 1/price. Anything
    else is not converted here — refused with the reason."""
    q = (spec.get("quote_ccy") or "").upper()
    if q in ("USD", ""):
        return (1.0, "") if q == "USD" else (None, "profit currency not on record")
    if symbol.upper().startswith("USD") and symbol.upper()[3:] == q and price:
        return 1.0 / float(price), f"{q} converted at {price:g}"
    return None, f"profit currency {q} — conversion not on record"


def size_lots(symbol: str, risk_usd: float | None, stop_points: float, spec: dict | None,
              price: float | None = None) -> dict:
    """The real lot size for this risk, or the reason there is none."""
    if not risk_usd or stop_points <= 1e-9:
        return {"lots": None, "why": "no risk budget or no stop distance"}
    if not spec or not spec.get("contract_size"):
        return {"lots": None, "why": "no contract size on record for this symbol"}
    fx, fx_note = usd_per_quote(symbol, spec, price)
    if fx is None:
        return {"lots": None, "why": fx_note}
    per_lot = stop_points * float(spec["contract_size"]) * fx        # USD lost per lot if the stop is hit
    raw = risk_usd / per_lot
    step = float(spec.get("volume_step") or 0.01)
    vmin = float(spec.get("volume_min") or step)
    lots = math.floor(raw / step + 1e-9) * step
    lots = round(lots, 4)
    if lots + 1e-9 < vmin:
        return {"lots": None, "raw": round(raw, 4), "per_lot_usd": round(per_lot, 2),
                "why": f"below min lot {vmin:g} at this risk — {vmin:g} lot would risk {vmin * per_lot:.2f}"}
    return {"lots": lots, "raw": round(raw, 4), "per_lot_usd": round(per_lot, 2), "step": step, "min": vmin,
            "why": f"rounded DOWN to step {step:g}" + (f" · {fx_note}" if fx_note else "")}
