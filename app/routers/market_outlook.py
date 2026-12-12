"""🧭 MARKET OUTLOOK (v5.209) — `/market-outlook`: three questions per asset, from closed daily candles.

Read-only by the constitution: one GET, no form, no state. The daily read is `market_scenarios.daily_read`;
the EMA-200 context and its counts are fetched HERE and handed to the template, because nothing under
app/services may import `trend_context` (context reaches a page through its router and can never become a
gate). The brain's own weekly and monthly outlook is shown beside it, named as the brain's. Nothing here
reaches an executor, a gate, a lane or an engine (Iron Rule 1).
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import current_user
from app.models.user import User, utcnow
from app.services import market_scenarios as ms
from app.templating import templates

router = APIRouter(tags=["market-outlook"])


def _guard(fn, *a):
    """A context read that fails is a named fault on the page, never a 500 and never a silent blank."""
    try:
        return fn(*a)
    except Exception as exc:                      # noqa: BLE001
        return {"fault": f"{type(exc).__name__}: {str(exc)[:140]}"}


@router.get("/market-outlook")
def market_outlook(request: Request, symbol: str = "", db: Session = Depends(get_db),
                   user: User = Depends(current_user)):
    from app.routers.scanner_page import CORE_UNIVERSE
    from app.routers.webhooks import canonical_symbol
    from app.services.analyst_ledger import system_summary
    from app.services.market_facts import bias_fact
    from app.services.outlook import board
    from app.services.trend_context import context_counts, ema200_context

    now = utcnow()
    sym = canonical_symbol(symbol) if symbol.strip() else CORE_UNIVERSE[0]
    symbols = list(CORE_UNIVERSE) + ([sym] if sym not in CORE_UNIVERSE else [])
    return templates.TemplateResponse(request, "dash/market_outlook.html", {
        "user": user, "active": "market_outlook", "now": now, "sym": sym, "symbols": symbols,
        "rule": ms.RULE, "authority": ms.AUTHORITY,
        "r": ms.daily_read(db, sym, now), "rows": ms.overview(db, symbols, now),
        "ema": _guard(ema200_context, db, sym, "1d"), "counts": _guard(context_counts, db, sym),
        "bias": _guard(bias_fact, db, sym, now), "brain": _guard(board, db, sym),
        "track": _guard(system_summary, db, sym, now)})
