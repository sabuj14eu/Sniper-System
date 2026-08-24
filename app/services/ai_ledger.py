"""🧾 AI SPEND LEDGER + BUDGET GUARD (v4.5, user decision).

THE ONLY PLACE IN THIS REPO THAT MAY CALL THE MODEL API. Every lane goes
through `call_messages`, so every cent this platform spends leaves a row
in `ai_calls` — lane, model, tokens, duration, estimated cost — and every
REFUSED or FAILED attempt leaves one too. A money path with no audit trail
is exactly how an unexplained bill takes four days to attribute.

BUDGET GUARD (user: "10 dollar week ok because this is demo"): before each
call the rolling 7-day estimate is compared with `BB_AI_WEEKLY_BUDGET_USD`.
Over the cap, the call is NOT made, a BUDGET_STOPPED row is written, and
the caller receives an exception it already knows how to handle — so the
brief falls back to its template and the research round records an honest
error. Running out of budget must never take a *trading* feature down;
nothing here touches the deterministic pipeline.

Costs are ESTIMATES from configured prices (`BB_AI_PRICE_IN_PER_MTOK` /
`BB_AI_PRICE_OUT_PER_MTOK`). The provider's console is the authority; this
ledger measures OUR share, which is the question it exists to answer.
"""
from __future__ import annotations

import time
from datetime import timedelta

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import SessionLocal
from app.models.trading import AICall
from app.models.user import utcnow

API_URL = "https://api.anthropic.com/v1/messages"
API_VERSION = "2023-06-01"
WINDOW_DAYS = 7


class BudgetExceeded(RuntimeError):
    """Raised INSTEAD of spending. Callers treat it like any AI failure."""


def estimate_cost(tokens_in: int, tokens_out: int) -> float:
    s = get_settings()
    return round(tokens_in / 1e6 * s.ai_price_in_per_mtok
                 + tokens_out / 1e6 * s.ai_price_out_per_mtok, 6)


def _record(lane: str, symbol: str, model: str, prompt_version: str,
            status: str, **kw) -> None:
    """Ledger writes use their OWN session: the caller's transaction may be
    rolled back by the failure we are recording, and losing the evidence of
    a failed spend is how this whole investigation started."""
    db = SessionLocal()
    try:
        db.add(AICall(lane=lane, symbol=symbol or "", model=model,
                      prompt_version=prompt_version, status=status,
                      price_note=f"in {get_settings().ai_price_in_per_mtok}"
                                 f"/out {get_settings().ai_price_out_per_mtok} per Mtok",
                      **kw))
        db.commit()
    except Exception:
        db.rollback()
    finally:
        db.close()


def _window_start(db: Session, days: int):
    """v4.60 — the accounting window opens at (now − days) OR at the
    newest BUDGET_RESET marker, whichever is later. A reset is an
    explicit, audited human decision recorded as its own ledger row —
    the history is never deleted, the window just stops counting it."""
    since = utcnow() - timedelta(days=days)
    last_reset = (db.query(func.max(AICall.created_at))
                  .filter(AICall.status == "BUDGET_RESET").scalar())
    if last_reset is not None:
        from app.services.market_time import aware
        if aware(last_reset) > since:
            since = aware(last_reset)
    return since


def reset_budget(db: Session, actor: str) -> dict:
    """Explicit human reset of the budget ACCOUNTING WINDOW (v4.60,
    Shyam's ask: 'if AI cap limit then I can reset'). The cap itself
    does not change and no history is deleted — a BUDGET_RESET row is
    appended with its actor, and spend counting restarts from it. Iron
    Rule 3: an explicit decision, written down with who made it."""
    db.add(AICall(lane="budget", status="BUDGET_RESET",
                  error=f"budget window reset by {actor}"[:300]))
    db.commit()
    return budget_state(db)


def spend_since(db: Session, days: int = WINDOW_DAYS) -> dict:
    """What THIS platform has spent, by lane, since the accounting
    window opened (7 days back, or the newest human BUDGET_RESET).
    Counts successful calls only — a refused or failed call costs
    nothing."""
    since = _window_start(db, days)
    rows = (db.query(AICall.lane, func.count(AICall.id),
                     func.coalesce(func.sum(AICall.tokens_in), 0),
                     func.coalesce(func.sum(AICall.tokens_out), 0),
                     func.coalesce(func.sum(AICall.est_cost_usd), 0.0))
            .filter(AICall.created_at >= since, AICall.status == "OK")
            .group_by(AICall.lane).all())
    lanes = [{"lane": r[0], "calls": r[1], "tokens_in": int(r[2]),
              "tokens_out": int(r[3]), "usd": round(float(r[4]), 4)}
             for r in rows]
    return {"days": days, "lanes": sorted(lanes, key=lambda x: -x["usd"]),
            "usd": round(sum(x["usd"] for x in lanes), 4),
            "calls": sum(x["calls"] for x in lanes)}


def budget_state(db: Session) -> dict:
    """Read model for the page: spent, cap, what remains, and what happens
    when it runs out (which is never 'a trading feature stops')."""
    s = get_settings()
    spent = spend_since(db)
    cap = s.ai_weekly_budget_usd or 0.0
    since = _window_start(db, WINDOW_DAYS)
    blocked = (db.query(func.count(AICall.id))
               .filter(AICall.created_at >= since,
                       AICall.status == "BUDGET_STOPPED").scalar() or 0)
    failed = (db.query(func.count(AICall.id))
              .filter(AICall.created_at >= since,
                      AICall.status == "ERROR").scalar() or 0)
    return {**spent, "cap": cap, "capped": bool(cap),
            "remaining": round(cap - spent["usd"], 4) if cap else None,
            "pct": min(100, round(spent["usd"] / cap * 100)) if cap else None,
            "over": bool(cap and spent["usd"] >= cap),
            "blocked_calls": blocked, "failed_calls": failed,
            "model": s.ai_model, "configured": bool(s.ai_api_key),
            "note": "estimated from configured prices — the provider console "
                    "is the authority; failed and refused calls cost nothing"}


def _over_budget() -> tuple[bool, float, float]:
    s = get_settings()
    cap = s.ai_weekly_budget_usd or 0.0
    if not cap:
        return False, 0.0, 0.0
    db = SessionLocal()
    try:
        spent = spend_since(db)["usd"]
    finally:
        db.close()
    return spent >= cap, spent, cap


def call_messages(prompt: str, *, lane: str, symbol: str = "",
                  max_tokens: int = 800, prompt_version: str = "") -> str:
    """Make one metered model call. Raises on refusal or failure — every
    caller already isolates AI errors, so a dead key, a dead network and a
    spent budget all degrade the same honest way."""
    import httpx

    s = get_settings()
    model = s.ai_model
    if not s.ai_api_key:
        _record(lane, symbol, model, prompt_version, "NOT_CONFIGURED")
        raise RuntimeError("no API key configured")

    over, spent, cap = _over_budget()
    if over:
        _record(lane, symbol, model, prompt_version, "BUDGET_STOPPED",
                error=f"weekly cap reached: ${spent:.2f} of ${cap:.2f} "
                      f"in {WINDOW_DAYS} days")
        raise BudgetExceeded(
            f"AI weekly budget reached (${spent:.2f} / ${cap:.2f}) — no call "
            f"made. Deterministic output is unaffected.")

    t0 = time.time()
    try:
        resp = httpx.post(
            API_URL,
            headers={"x-api-key": s.ai_api_key, "anthropic-version": API_VERSION,
                     "content-type": "application/json"},
            json={"model": model, "max_tokens": max_tokens,
                  "messages": [{"role": "user", "content": prompt}]},
            timeout=45)
        ms = int((time.time() - t0) * 1000)
        resp.raise_for_status()
    except Exception as exc:
        code = getattr(getattr(exc, "response", None), "status_code", None)
        _record(lane, symbol, model, prompt_version, "ERROR",
                http_status=code, error=str(exc)[:300],
                duration_ms=int((time.time() - t0) * 1000))
        raise
    body = resp.json()
    u = body.get("usage") or {}
    tin = int(u.get("input_tokens") or 0)
    tout = int(u.get("output_tokens") or 0)
    _record(lane, symbol, model, prompt_version, "OK", http_status=200,
            tokens_in=tin, tokens_out=tout,
            cache_read=int(u.get("cache_read_input_tokens") or 0),
            duration_ms=ms, est_cost_usd=estimate_cost(tin, tout))
    return "".join(b.get("text", "") for b in body.get("content", []))
