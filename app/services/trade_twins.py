"""👯 TRADE TWINS — one broker ticket, two rows, and which one is real (v5.23)

MEASURED BY THE BOT SIDE, 2026-09-03. trades rows 155 and 156 were the
same position (user 4, account 3, ticket 1900277473), created 70 ms
apart, both "open". Five reporter processes were running on 1
September; two of them posted the same open position at the same
instant, and the heartbeat's read-then-insert had nothing to collide
with. The close from deal history updated 155. 156 was never touched
again, and for two days the desk managed a ghost: EXIT_WARNING, then
STOP_THROUGH, on a position the broker had closed at 4330.18.

A TWIN IS NOT HISTORY. 156 records nothing that 155 does not; it is an
artefact of a race, not a fact about the market. So it is removed —
with every one of its fields written to the audit log first, so the
removal itself is history.

THE KEEP RULE, in order:
  1. the row that carries the close (status closed) — the only row the
     broker's history ever touched;
  2. else the lowest id — the first writer.
Rows that DISAGREE on symbol or direction are NOT twins, whatever the
ticket says, and are refused with the reason: a mismatch is a finding,
never a cleanup.

DRY-RUN BY DEFAULT. Nothing is deleted unless `apply=True`, and the
report is identical either way, so what will happen is what is shown.
"""
from __future__ import annotations

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.trading import Trade

RULE = "trade-twins-v1"
_FACTS = ("id", "user_id", "account_id", "ticket", "symbol", "direction",
          "lots", "entry_price", "exit_price", "sl", "tp", "status",
          "profit", "open_time", "close_time", "signal_id")


def _facts(t: Trade) -> dict:
    return {k: (str(v) if v is not None else None)
            for k, v in ((k, getattr(t, k, None)) for k in _FACTS)}


def find_twins(db: Session) -> list[list[Trade]]:
    """Groups of rows sharing (user_id, account_id, ticket), ticket non-empty."""
    keys = (db.query(Trade.user_id, Trade.account_id, Trade.ticket)
            .filter(Trade.ticket != "")
            .group_by(Trade.user_id, Trade.account_id, Trade.ticket)
            .having(func.count(Trade.id) > 1).all())
    out = []
    for uid, aid, tk in keys:
        rows = (db.query(Trade)
                .filter(Trade.user_id == uid, Trade.account_id == aid,
                        Trade.ticket == tk)
                .order_by(Trade.id).all())
        if len(rows) > 1:
            out.append(rows)
    return out


def choose_keeper(rows: list[Trade]) -> Trade:
    closed = [r for r in rows if r.status == "closed"]
    pool = closed or rows
    return min(pool, key=lambda r: r.id)


def dedupe(db: Session, apply: bool = False, actor: str = "trade-twins-v1") -> dict:
    """Same keys in every branch. `removed` lists what was (or would be)
    deleted, each with its full facts; `refused` lists groups that are
    not twins, with why. Never raises on a bad group — it refuses it."""
    from app.services.audit import audit

    report = {"rule": RULE, "apply": apply, "groups": 0, "removed": [],
              "kept": [], "refused": []}
    for rows in find_twins(db):
        report["groups"] += 1
        syms = {r.symbol for r in rows}
        dirs = {(r.direction or "").upper() for r in rows}
        if len(syms) > 1 or len(dirs) > 1:
            report["refused"].append({
                "ticket": rows[0].ticket, "ids": [r.id for r in rows],
                "why": f"not twins — symbol {sorted(syms)} / direction "
                       f"{sorted(dirs)} disagree; a mismatch is a finding, "
                       f"not a cleanup"})
            continue
        keep = choose_keeper(rows)
        report["kept"].append(_facts(keep))
        for r in rows:
            if r.id == keep.id:
                continue
            facts = _facts(r)
            report["removed"].append({**facts, "kept_id": keep.id})
            if apply:
                audit(db, "trade_twin_removed",
                      detail=(f"{RULE}: removed trades.id={r.id} (twin of "
                              f"id={keep.id}, ticket {r.ticket}, "
                              f"{r.symbol} {r.direction}, status {r.status}) "
                              f"— facts {facts}"),
                      user_id=r.user_id, actor=actor, commit=False)
                db.delete(r)
    if apply:
        db.commit()
    return report
