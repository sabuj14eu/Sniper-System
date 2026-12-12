"""🔮 TURNING POINT — TEST RECORD (v5.204) — `/turning-points`: the stored skill-test rows and their verdict.

Read-only by the constitution: one GET, no form, no state. It shows what `tp_calls` holds, scored by the
harness's own pure report. It is NOT the forecast card: that card's spec ended at P1 with NO ROBUST EDGE
(2026-11-06), and this page shows no direction for today's market. Nothing here reaches an executor, a
gate, a lane or an engine (Iron Rule 1).
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import current_user
from app.models.user import User, utcnow
from app.services.turning_point_record import record
from app.templating import templates

router = APIRouter(tags=["turning-points"])


@router.get("/turning-points")
def turning_points(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return templates.TemplateResponse(request, "dash/turning_points.html",
                                      {"user": user, "active": "turning_points", "p": record(db, utcnow())})
