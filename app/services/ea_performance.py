"""v5.106 — the NQ-EA performance read model.

The Gold/Silver EA (NRTR_QML_MetalScalper) journals every plan event to
``/webhooks/brain/signal`` under ``system: "NQ-EA"`` with a stable
``signal_id`` per plan. The Signal row therefore holds each plan's FINAL
state (its raw_payload is the last event, verbatim) and WebhookLog holds
every event that ever arrived. This module folds both into the matrix the
performance page will render: per plan kind, how many were armed, placed,
filled, and how those fills ended.

Laws it keeps:

* **Evidence Law.** Every cell carries n and the label (n<20 = luck,
  n<100 = early). Nothing here ranks kinds; a reader with n=7 sees "luck",
  not a win rate in bold.
* **It computes nothing the EA did not state.** Outcomes come from the
  EA's own status vocabulary (tp1 / sl / false_break / expired ...), never
  re-derived from prices here. A row whose payload does not say is UNKNOWN,
  not zero.
* **Read-only.** Nothing here writes, dispatches or routes (Iron Rule 1).
"""
from __future__ import annotations

from collections import defaultdict
from datetime import timedelta

from sqlalchemy.orm import Session

from app.models.platform import WebhookLog
from app.models.trading import Signal
from app.models.user import utcnow

EA_SYSTEM = "NQ-EA"
KINDS = ("QML", "PULLBACK", "NY TRAP", "SWING QML", "SWING PB", "RADAR", "SCALP")

# the EA's plan_status vocabulary -> how the matrix counts it
_TERMINAL_WIN = {"reached TP1", "reached TP"}
_TERMINAL_LOSS = {"hit SL", "FALSE BREAK"}
_TERMINAL_NOFILL = {"expired unfilled", "cancelled - regime turned", "replaced by newer", "time stop"}
_RUNNING = {"FILLED - RUNNING", "active"}


def evidence_label(n: int) -> str:
    if n < 20:
        return "n<20 = luck"
    if n < 100:
        return "n<100 = early"
    return "n>=100"


def kind_of(payload: dict) -> str:
    """Plan kind as the EA spells it. Swing plans carry tf 15 with the
    same kind word, so the timeframe splits them the way the board does."""
    kind = str(payload.get("plan_kind") or payload.get("grade") or "").upper()
    tf = str(payload.get("tf") or "")
    if kind == "QML" and tf == "15":
        return "SWING QML"
    if kind == "PULLBACK" and tf == "15":
        return "SWING PB"
    return kind or "UNKNOWN"


def _empty_cell() -> dict:
    return {"armed": 0, "placed": 0, "filled": 0, "win": 0, "loss": 0, "false_break": 0,
            "no_fill": 0, "running": 0, "unknown": 0, "rr_sum": 0.0, "rr_n": 0}


def _fold_final(cell: dict, payload: dict) -> None:
    cell["armed"] += 1
    st = str(payload.get("plan_status") or "")
    if st in _TERMINAL_WIN:
        cell["filled"] += 1
        cell["win"] += 1
    elif st in _TERMINAL_LOSS:
        cell["filled"] += 1
        cell["loss"] += 1
        if st == "FALSE BREAK":
            cell["false_break"] += 1
    elif st in _RUNNING and str(payload.get("outcome") or "") == "open":
        cell["filled"] += 1
        cell["running"] += 1
    elif st in _TERMINAL_NOFILL or str(payload.get("status") or "") == "cancelled":
        cell["no_fill"] += 1
    elif str(payload.get("status") or "") == "pending":
        cell["no_fill"] += 0  # still armed: counted in armed only
    else:
        cell["unknown"] += 1
    try:
        rr = float(payload.get("rr"))
        if rr > 0:
            cell["rr_sum"] += rr
            cell["rr_n"] += 1
    except (TypeError, ValueError):
        pass


def _finish(cell: dict) -> dict:
    closed = cell["win"] + cell["loss"]
    out = dict(cell)
    out["closed"] = closed
    out["win_rate"] = round(100.0 * cell["win"] / closed, 1) if closed else None
    out["fill_rate"] = round(100.0 * cell["filled"] / cell["armed"], 1) if cell["armed"] else None
    out["avg_rr"] = round(cell["rr_sum"] / cell["rr_n"], 2) if cell["rr_n"] else None
    out["evidence"] = evidence_label(closed)
    out.pop("rr_sum")
    out.pop("rr_n")
    return out


def performance_matrix(db: Session, days: int = 30, symbol: str | None = None) -> dict:
    """The matrix: kind × (armed, placed, filled, win, loss, false_break,
    no_fill, running, unknown, win_rate, fill_rate, avg_rr, evidence), plus
    the same split by symbol and by account mode, over the last `days`."""
    since = utcnow() - timedelta(days=max(1, min(days, 365)))
    q = (db.query(Signal)
         .filter(Signal.system == EA_SYSTEM, Signal.created_at >= since)
         .order_by(Signal.created_at.desc()))
    rows = q.all()
    if symbol:
        want = symbol.upper()
        rows = [r for r in rows if str((r.raw_payload or {}).get("symbol", r.symbol)).upper() == want
                or r.symbol.upper() == want]
    by_kind: dict[str, dict] = defaultdict(_empty_cell)
    by_symbol: dict[str, dict] = defaultdict(_empty_cell)
    by_mode: dict[str, dict] = defaultdict(_empty_cell)
    for r in rows:
        p = r.raw_payload or {}
        k = kind_of(p)
        _fold_final(by_kind[k], p)
        _fold_final(by_symbol[str(p.get("symbol") or r.symbol or "?")], p)
        _fold_final(by_mode[str(p.get("account_mode") or "?")], p)

    # "placed" is an intermediate event: only the log has it
    ids_in_window = {r.signal_id for r in rows}
    placed_ids: dict[str, set] = defaultdict(set)
    logs = (db.query(WebhookLog)
            .filter(WebhookLog.endpoint == "/webhooks/brain/signal", WebhookLog.created_at >= since)
            .order_by(WebhookLog.created_at.desc()).limit(20000).all())
    for lg in logs:
        p = lg.payload or {}
        if str(p.get("system") or "") != EA_SYSTEM or p.get("event") != "placed":
            continue
        sid = str(p.get("signal_id") or "")
        if sid in ids_in_window:
            placed_ids[kind_of(p)].add(sid)
    for k, ids in placed_ids.items():
        by_kind[k]["placed"] = len(ids)

    total = _empty_cell()
    for cell in by_kind.values():
        for key in ("armed", "placed", "filled", "win", "loss", "false_break", "no_fill", "running", "unknown", "rr_sum", "rr_n"):
            total[key] += cell[key]

    return {
        "system": EA_SYSTEM,
        "window_days": days,
        "since": since.isoformat(),
        "symbol": symbol.upper() if symbol else None,
        "plans": len(rows),
        "kinds": {k: _finish(by_kind[k]) for k in sorted(by_kind)},
        "symbols": {k: _finish(v) for k, v in sorted(by_symbol.items())},
        "account_modes": {k: _finish(v) for k, v in sorted(by_mode.items())},
        "total": _finish(total),
        "notes": [
            "outcomes are the EA's own words (tp1 / sl / false_break / expired ...), never re-derived from prices here",
            "win_rate is over CLOSED fills only; running and unfilled plans are shown, not judged",
            "evidence per Evidence Law: n<20 = luck, n<100 = early — nothing here ranks kinds",
            "read-only mirror: nothing on this page dispatches, routes or changes a risk input",
        ],
    }
