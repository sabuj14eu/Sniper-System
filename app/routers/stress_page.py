"""🌡️ STRESS MONITOR (v5.268) — `/stress`, under EVIDENCE: the six modules, each word with the readings behind it.

Read-only by the constitution: one GET, no form, no button, no parameter. The page prints what
`services/stress_monitor.answer` says — every reading with its source, date, age, percentile and the size of the
record it was ranked against, and every indicator with no source by name with the reason. It is a DISPLAY:
nothing here sets a gate, arms an engine or reaches a bot or an executor (Iron Rule 1).
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import current_user
from app.models.user import User
from app.services import stress_monitor
from app.templating import templates

router = APIRouter(tags=["stress-monitor"])


@router.get("/stress")
def stress_page(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return templates.TemplateResponse(request, "dash/stress.html",
                                      {"user": user, "active": "stress", "p": stress_monitor.answer(db)})
