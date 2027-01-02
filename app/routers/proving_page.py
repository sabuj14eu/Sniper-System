"""🧭 PROVING GROUND (v5.326) — `/proving`, under STRATEGY LAB: where each strategy stands by its own record.

One GET for every signed-in user: the stored verdicts of `services/proving`, read from two tables the sweeper
fills. One POST for an ADMINISTRATOR: set or lift a hold on one unit. A hold can only STOP a unit; lifting it
never makes a unit pass (it comes back by the recovery rule or not at all). Both are written to the audit log
with the actor (Iron Rule 3). Nothing here plans, gates or sends an order, and no unit is eligible to trade
under rule proving-v2.
"""
from __future__ import annotations

from urllib.parse import quote

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import admin_user, current_user
from app.models.user import User
from app.services import proving
from app.templating import templates

router = APIRouter(tags=["proving-ground"])


@router.get("/proving")
def proving_page(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return templates.TemplateResponse(request, "dash/proving.html",
                                      {"user": user, "active": "proving", "p": proving.board(db),
                                       "said": request.query_params.get("said", "")[:200]})


@router.post("/proving/hold")
def proving_hold(request: Request, unit_id: int = Form(...), on: int = Form(...), note: str = Form(""),
                 db: Session = Depends(get_db), admin: User = Depends(admin_user)):
    ok, said = proving.set_hold(db, unit_id, bool(on), admin.id, f"admin #{admin.id}", note.strip(), request)
    return RedirectResponse("/proving?said=" + quote(("done: " if ok else "refused: ") + said), status_code=303)
