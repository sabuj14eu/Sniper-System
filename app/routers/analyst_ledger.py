"""📒 ANALYST LEDGER (v5.208) — `/analyst-ledger`: outside analysts' calls, recorded before their outcome.

GET shows the ledger and writes nothing. Two POSTs exist, both audit-logged with their actor: record a call
(the server stamps the time and reads the reference price itself) and void a still-pending call with a reason.
There is no edit and no delete. Nothing here reaches an executor, a gate, a lane or an engine (Iron Rule 1).
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from urllib.parse import quote_plus

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import current_user
from app.models.trading import AnalystCall
from app.models.user import User, utcnow
from app.services import analyst_ledger as ledger
from app.services.audit import audit
from app.templating import templates

router = APIRouter(tags=["analyst-ledger"])


def _price(text: str) -> float | None:
    """'3,370' and ' 3370.5 ' are prices; '' is no price; anything else is None with the caller refusing."""
    t = (text or "").replace(",", "").strip()
    if not t:
        return None
    try:
        return float(t)
    except ValueError:
        return float("nan")


def _when(text: str, end_of_day: bool = False) -> datetime | None:
    """A date (2026-12-31) or a date-time (2026-11-20T14:30), read as UTC."""
    t = (text or "").strip()
    if not t:
        return None
    try:
        d = datetime.fromisoformat(t)
    except ValueError:
        return None
    d = d.replace(tzinfo=timezone.utc) if d.tzinfo is None else d.astimezone(timezone.utc)
    return d + timedelta(days=1) if end_of_day and len(t) <= 10 else d


def _back(msg: str, ok: bool = False) -> RedirectResponse:
    return RedirectResponse(f"/analyst-ledger?{'ok' if ok else 'err'}={quote_plus(msg)}", status_code=302)


@router.get("/analyst-ledger")
def analyst_ledger_page(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return templates.TemplateResponse(request, "dash/analyst_ledger.html",
                                      {"user": user, "active": "analyst_ledger", "p": ledger.view(db, user.id, utcnow()),
                                       "ok": request.query_params.get("ok", ""),
                                       "err": request.query_params.get("err", "")})


@router.post("/analyst-ledger/record")
def analyst_ledger_record(request: Request, analyst: str = Form(""), symbol: str = Form(""),
                          direction: str = Form(""), target: str = Form(""), invalidation: str = Form(""),
                          expires: str = Form(""), said_at: str = Form(""), source_url: str = Form(""),
                          quote: str = Form(""), db: Session = Depends(get_db),
                          user: User = Depends(current_user)):
    from app.routers.webhooks import canonical_symbol

    tgt, inv = _price(target), _price(invalidation)
    if tgt is None or tgt != tgt:
        return _back("the target must be a price, for example 3370")
    if inv is not None and inv != inv:
        return _back("the invalidation must be a price, or left empty if the analyst gave none")
    if said_at.strip() and _when(said_at) is None:
        return _back("'posted at' must be a date or a date and time")
    row, reason = ledger.record(db, user.id, analyst=analyst, symbol=canonical_symbol(symbol or ""),
                                direction=direction.strip().upper(), target=tgt, invalidation=inv,
                                expires_at=_when(expires, end_of_day=True), said_at=_when(said_at),
                                source_url=source_url, quote=quote, now=utcnow())
    if row is None:
        return _back(reason)
    audit(db, "analyst_call_recorded",
          f"call {row.id}: {row.analyst} {row.symbol} {row.direction} target {row.target:g} "
          f"invalidation {row.invalidation if row.invalidation is not None else 'none'} "
          f"ref {row.ref_price:g} expires {row.expires_at:%Y-%m-%d}", user_id=user.id, request=request)
    return _back(f"recorded: {row.analyst} · {row.symbol} {row.direction} to {row.target:g}, measured from "
                 f"{row.ref_price:g}", ok=True)


@router.post("/analyst-ledger/{call_id}/void")
def analyst_ledger_void(call_id: int, request: Request, reason: str = Form(""), db: Session = Depends(get_db),
                        user: User = Depends(current_user)):
    row = db.query(AnalystCall).filter(AnalystCall.id == call_id, AnalystCall.user_id == user.id).first()
    if row is None:
        return _back("no such call in your ledger")
    why = ledger.void(db, row, reason, utcnow())
    if why:
        return _back(why)
    audit(db, "analyst_call_voided", f"call {row.id} ({row.analyst} {row.symbol}): {row.void_reason}",
          user_id=user.id, request=request)
    return _back(f"call {row.id} is void; it stays on the page and is counted nowhere", ok=True)
