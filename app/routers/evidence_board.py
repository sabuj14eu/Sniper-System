"""🧾 EVIDENCE BOARD (v5.197) — `/evidence-board`: macro and geopolitical evidence, kept apart, on one page.

Read-only by the constitution: one GET, no form, no state. It renders what the scorecard, the engine snapshot,
the sources and the news pipeline already say, and the summary word `evidence_board.summarize` computes from
released figures only. Nothing here reaches an executor, a gate, a lane or an engine (Iron Rule 1).
v5.202: the same panel is also handed out, verbatim, by `GET /api/v1/evidence/board` for the bot side's
read-only research layer, which records it and acts on nothing.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import current_user
from app.models.user import User, utcnow
from app.services.evidence_board import panel
from app.templating import templates

router = APIRouter(tags=["evidence-board"])


@router.get("/evidence-board")
def evidence_board(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    p = panel(db, utcnow())
    # v5.233 — the long-term position cards (context, not a forecast). Cached per asset; never raises.
    from app.services.position_card import cards as position_cards

    # v5.325 — four more boxes and one reading per asset, with its test record. Built HERE and not inside the panel:
    # the panel is handed verbatim to the bot side's research layer, and a reading that has not been tested is
    # not something to hand anybody. The page must still answer when it faults, and the fault is said.
    try:
        from app.services import asset_reading

        reading = asset_reading.readings(db, p["as_of"], engine=p["engine"], news=p["news"])
        reading["boxes"] = asset_reading.boxes(db, reading)
    except Exception as exc:                            # noqa: BLE001
        db.rollback()
        reading = {"rule": "asset-reading-v1", "rows": [], "boxes": [], "coverage": [], "faults": [],
                   "fault": f"the four more boxes and the asset readings are unavailable ({type(exc).__name__}: {str(exc)[:120]})"}
    return templates.TemplateResponse(request, "dash/evidence_board.html",
                                      {"user": user, "active": "evidence_board", "p": p, "b": p["scorecard"],
                                       "news": p["news"], "now": p["as_of"], "positions": position_cards(db),
                                       "reading": reading})
