"""LANE CELLS (v5.206, rule `lane-cells-v1`) — the history cells of every lane engine, computed OFF the
request path and shared through one snapshot row.

WHY THIS EXISTS. 5.202 gave each desk lane its own engine's measured history (`desk.lane_history`) and 5.203
put eight such cells in a box under the lanes. Each cell read `lane_observations` on the request. On
2026-11-20 Shyam ran `page_timing` on the box: `/desk?symbol=BTC` took 31.8 s (14 s on 2026-10-10), and the
profile named it — `lane_history` 8 calls, 22.7 s of 51 profiled, up to 6.8 s for one cell. Cheap under test,
because the test table is small; that is the v5.12 and v5.128 lesson a third time. A number that changes only
when the resolver sweeps has no business being read from a table on every page load.

WHAT IT IS. One grouped read of the resolved FILLS (TP1 / SL / TIMEOUT with an R — the cell every other
table uses), per engine × structure × side × symbol: n, the sum of R, the sum of R squared, wins, losses.
Those five numbers give every figure a cell prints — the mean, the SAMPLE deviation and so the 90% interval —
for the symbol's own cell and for the all-symbols cell it backs off to, without a row leaving the database.
It is a `snapshots.Snapshot`: the sweeper computes it, four workers serve one compute from one
`system_settings` row, a restart or a deploy starts COLD and says COMPUTING until the first compute lands.

WHAT IT MUST NEVER DO. Say n=0 while it is still computing: "never measured" and "not loaded yet" are two
facts, and the second is a state on every cell (`state`: FRESH / STALE / RECOMPUTING / COMPUTING / COLD /
FAILED), printed on the page. And nothing here is a gate; no engine reads a snapshot (tested).
"""
from __future__ import annotations

from sqlalchemy import case, func
from sqlalchemy.orm import Session

from app.services import snapshots as S

RULE = "lane-cells-v1"
TTL_S = 600                                   # the resolver sweeps far less often than this
# v5.212 — HOW OLD A CELL MAY BE BEFORE IT IS CALLED STALE. The snapshot's own word STALE means "a refresh
# is due" — it turns on the second the cells reach TTL_S, and off when the next compute lands. That is a
# SCHEDULING word. Printed on a cell it read as a DATA word ("do not trust this"), and because the fresh
# window equalled the refresh interval, every cell on the box read STALE for a part of every ten-minute
# cycle (the Terminal window, 2026-11-20 23:30 UTC: 248 of 248 cells STALE beside "computed 10 min ago").
# A cell's word is now decided by its AGE alone: FRESH up to three refresh intervals; STALE only when the
# background refresh has evidently missed two in a row, which is a fault worth the word. The numbers under
# it change only when the resolver scores a new fill, so thirty minutes costs nothing.
FRESH_FOR_S = 3 * TTL_S


def cell_state(age_s) -> str:
    """FRESH or STALE for a LOADED cell, from its age. (Not loaded is COMPUTING / COLD / FAILED, said
    elsewhere — a different fact.)"""
    return "FRESH" if age_s is not None and age_s <= FRESH_FOR_S else "STALE"
FILLED = ("TP1", "SL", "TIMEOUT")             # evidence_integrity.FILLED_OUTCOMES


def cell_key(engine: str, structure: str, direction: str) -> str:
    return f"{engine}|{structure}|{direction}"


def compute(db: Session) -> dict:
    """One grouped read. Returns {cells: {engine|structure|side: {symbol: [n, sum, sumsq, wins, losses]}}}."""
    from app.models.trading import LaneObservation as L

    rows = (db.query(L.engine, L.structure, L.decision, L.symbol, func.count(L.id), func.sum(L.outcome_r),
                     func.sum(L.outcome_r * L.outcome_r),
                     func.sum(case((L.outcome_r > 0, 1), else_=0)),
                     func.sum(case((L.outcome_r < 0, 1), else_=0)))
            .filter(L.decision.in_(("BUY", "SELL")), L.outcome.in_(FILLED), L.outcome_r.isnot(None))
            .group_by(L.engine, L.structure, L.decision, L.symbol).all())
    cells: dict = {}
    total = 0
    for engine, structure, decision, symbol, n, s, ss, w, lo in rows:
        cells.setdefault(cell_key(engine, structure, decision), {})[symbol] = [
            int(n or 0), float(s or 0.0), float(ss or 0.0), int(w or 0), int(lo or 0)]
        total += int(n or 0)
    return {"rule": RULE, "cells": cells, "fills": total, "groups": len(rows)}


CELLS = S.get_or_create("lane-cells", compute, ttl_s=TTL_S, warm_in_sweep=True)


def read(db: Session) -> dict | None:
    """The snapshot with its age, or None when there is none anywhere yet."""
    return CELLS.cached(db)


def status() -> dict:
    return CELLS.status()


def stats(parts: list) -> dict:
    """n, mean and SAMPLE sd from summed [n, sum, sumsq, wins, losses] groups — the same figures
    `verdict.spread_of` gives from the rows themselves (tested against it)."""
    n = sum(p[0] for p in parts)
    if n == 0:
        return {"n": 0, "mean": None, "sd": None, "wins": 0, "losses": 0}
    s, ss = sum(p[1] for p in parts), sum(p[2] for p in parts)
    mean = s / n
    sd = (max(0.0, (ss - n * mean * mean) / (n - 1)) ** 0.5) if n >= 2 else None
    return {"n": n, "mean": mean, "sd": sd, "wins": sum(p[3] for p in parts), "losses": sum(p[4] for p in parts)}
