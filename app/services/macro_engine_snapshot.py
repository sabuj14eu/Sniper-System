"""v5.136 — the macro engine is a SNAPSHOT, never a request (HANDOFF §11):
~35 official series and four candle histories are read once per TTL by
the sweeper; every worker serves the shared row with its age printed.
Under pytest the snapshot computes inline (snapshots.py)."""
from __future__ import annotations

from app.services import snapshots as S
from app.services.macro_engine import as_json, board

ENGINE_TTL_S = 600


def _compute(db) -> dict:
    return as_json(board(db))


ENGINE = S.get_or_create("macro-engine", _compute, ttl_s=ENGINE_TTL_S, warm_in_sweep=True)


def engine_context(db) -> dict:
    """The snapshot plus the words a template needs (COMPUTING / FAILED / age)."""
    snap = ENGINE.cached(db)
    return S.page_context(snap, ENGINE.status(), ENGINE_TTL_S)
