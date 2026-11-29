"""TERMINAL v18 SIGNALS (v5.235) — the SignalMesh Terminal's recalculated Pine v18.12 fires, recorded here, and what
this platform's own closed candles did to them. READ-ONLY page and read route: nothing is computed but the outcome,
nothing is dispatched (Iron Rule 1). Shyam, 2026-11-28: "signalmesh record that … after a week we can check
performance". See services/terminal_v18.py for the scoring rule."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import current_user
from app.models.user import User, utcnow
from app.services import terminal_v18 as tv
from app.templating import templates

router = APIRouter(tags=["terminal-signals"])


@router.get("/terminal-signals")
def terminal_signals_page(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user),
                          days: int = 30, symbol: str = "", kind: str = ""):
    b = tv.board(db, days=days, symbol=symbol.strip(), kind=kind.strip().upper())
    return templates.TemplateResponse(request, "dash/terminal_signals.html", {
        "user": user, "active": "terminal_signals", "now": utcnow(), "b": b, "horizon": tv.HORIZON_BARS,
        "filters": {"days": b["days"], "symbol": symbol.strip().upper(), "kind": kind.strip().upper()}})
