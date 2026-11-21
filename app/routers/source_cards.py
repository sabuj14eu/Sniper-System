"""🪪 SOURCE CARDS (v5.217) — `/sources`: one card per trade source, its name and its win rate beside its
break-even; DEMO, PAPER and NOT A SOURCE kept apart.

Read-only by the constitution: one GET, no form, no state, no parameter. Nothing here sets a gate, arms an
engine, changes a lot size or reaches a bot or an executor (Iron Rule 1). The OFF switch of the 10 November
spec is NOT on this page and is not built: it is its own decision and its own release.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import current_user
from app.models.user import User, utcnow
from app.services.source_cards import page
from app.templating import templates

router = APIRouter(tags=["source-cards"])


@router.get("/sources")
def source_cards(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return templates.TemplateResponse(request, "dash/source_cards.html",
                                      {"user": user, "active": "sources", "p": page(db, utcnow())})
