"""v5.136 — the macro engine is a SNAPSHOT, never a request (HANDOFF §11):
~35 official series and four candle histories are read once per TTL by
the sweeper; every worker serves the shared row with its age printed.
Under pytest the snapshot computes inline (snapshots.py)."""
from __future__ import annotations

from app.services import snapshots as S
from app.services.macro_engine import as_json, board

ENGINE_TTL_S = 600


def _compute(db) -> dict:
    from app.services.macro_reactions import analysis, coverage_report, summary

    b = board(db)
    try:
        b["reactions"] = {"summary": summary(db), "coverage": coverage_report(db),
                          "assets": {a: analysis(db, a) for a in ("GOLD", "SILVER", "US100")}}
    except Exception as exc:                       # noqa: BLE001 — the evidence panel says FAULT, the engine still serves
        b["reactions"] = {"fault": f"{type(exc).__name__}: {str(exc)[:120]}"}
    try:                                           # v5.152 — walk-forward with baselines, FINAL holdout sealed
        from app.services.macro_validation import walk_forward

        b["validation"] = walk_forward(db)
    except Exception as exc:                       # noqa: BLE001
        b["validation"] = {"fault": f"{type(exc).__name__}: {str(exc)[:120]}"}
    return as_json(b)


ENGINE = S.get_or_create("macro-engine", _compute, ttl_s=ENGINE_TTL_S, warm_in_sweep=True)


def engine_context(db) -> dict:
    """The snapshot plus the words a template needs (COMPUTING / FAILED / age)."""
    snap = ENGINE.cached(db)
    return S.page_context(snap, ENGINE.status(), ENGINE_TTL_S)
