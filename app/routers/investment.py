"""INVESTMENT PLAN (5.321) — one page for crypto, stocks and the broker's own daily bars, at /investment.

READ-ONLY over stored closed daily bars (`ch_candles`, `sh_bars`, `candles`, through `investplan.adapters`),
except audited writes to the user's OWN rows: saving a plan, recording a review of it, and (5.322) the row that
says what came back when its card was sent to his own Telegram.

There is no POST here that touches a scan, a signal, an exchange, a broker, an executor or an account. The page
describes the past and does arithmetic on the user's numbers; he places every order himself. The one thing that
leaves the platform is the card of his own plan, to his own bot (`app/services/investplan_message.py`).
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import current_user
from app.models.user import User
from app.services.audit import audit
from app.services.investplan_message import send_card
from app.templating import templates

router = APIRouter(tags=["investment"])
PREFIX = "/investment"
_SYMBOL = re.compile(r"^[A-Z0-9._#\-]{1,32}$")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _symbol(v) -> str:
    s = str(v or "").upper().strip()
    return s if _SYMBOL.match(s) else ""


def _back(**q) -> RedirectResponse:
    return RedirectResponse(PREFIX + "?" + urlencode({k: v for k, v in q.items() if v not in (None, "")}), status_code=302)


RESEND_WAIT_S = 60          # a card is not sent again inside this many seconds: a double click sends one message


def _result_words(got: dict | None) -> str:
    """What came back from the sender, in words. "sent" is the Bot API's answer. No answer at all (a timeout) is NOT
    "not sent": the message may have arrived, and the page says so."""
    if not got:
        return "nothing is recorded for this plan: no message is known to have gone"
    if got.get("telegram") == "sent":
        return "sent"
    why = str(got.get("why") or "")
    if got.get("telegram") == "failed" and why.startswith("no answer"):
        return f"NOT CONFIRMED — {why}; it may have arrived"
    return f"NOT sent ({got.get('telegram')}{': ' + why if why else ''})"


def _tg_words(row: dict) -> str:
    """What came back from the sender for this plan's card, from the stored row — never from the address."""
    return "Telegram: " + _result_words(row.get("sent"))


def _flash(plans: list[dict], saved, reviewed, sent=None) -> str:
    """The green line says "saved" only for a plan that IS among this user's plans: the address alone proves nothing."""
    mine = {str(w["id"]): w for w in plans}
    if saved and str(saved) in mine:
        return f"Plan {saved} is saved (append-only) · {_tg_words(mine[str(saved)])}"
    if sent and str(sent) in mine:
        return f"The card of plan {sent} · {_tg_words(mine[str(sent)])}"
    if reviewed and str(reviewed) in mine and mine[str(reviewed)]["state"] == "REVIEWED":
        return f"The review of plan {reviewed} is recorded"
    return ""


@router.get(PREFIX, response_class=HTMLResponse)
def investment_page(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    from investplan import card
    from investplan.page import auto_fill, auto_note, card_of, page_context, preview

    p = request.query_params
    ctx = page_context(db, user.id, p.get("market", "CRYPTO"), _symbol(p.get("symbol")), p.get("hold", "1m"), p.get("days", ""), _now())
    ctx.update({"plan": None, "plan_error": None, "defaults": [], "default_note": "", "form": {k: p.get(k, "") for k in ("amount", "loss_pct", "steps", "wrong_below", "target", "note")}, "card": None, "result_words": _result_words,
                "flash_ok": _flash(ctx["plans"], p.get("saved"), p.get("reviewed"), p.get("sent")), "flash_err": str(p.get("err") or "")[:300]})
    res = ctx["research"]
    ctx["review_day"] = (ctx["now"] + timedelta(days=ctx["hold_days"])).strftime("%Y-%m-%d") if ctx["hold_days"] else ""
    if res and not res["quality"]["stop"]:
        # 5.323: a card without typing anything. An empty field takes its default and the page names it; with too little
        # history there is no default wrong-below price, and then there is no plan until he types one.
        filled, used, how, why = auto_fill(res, p)
        ctx["form"].update(filled)
        ctx["defaults"], ctx["default_note"] = used, auto_note(filled, used) + (f" — {how}" if how else "")
        if why:
            ctx["plan_error"] = why
        else:
            ctx["plan"], ctx["plan_error"] = preview(res, filled["amount"], filled["loss_pct"], filled["steps"], filled["wrong_below"], p.get("target", ""), how)
        if ctx["plan"]:
            ctx["card"] = card.lines(card_of(ctx["plan"], symbol=res["symbol"], market=res["market"], hold_days=ctx["hold_days"], made=ctx["now"],
                                             review_at=ctx["now"] + timedelta(days=ctx["hold_days"]), grade=res["quality"]["grade"]))
    return templates.TemplateResponse(request, "dash/investment/index.html", {"user": user, "active": "investment", "prefix": PREFIX, **ctx})


@router.post(PREFIX + "/plan")
async def investment_save(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    from investplan.models import IpPlan, IpPlanRevision
    from investplan.page import AUTO_FIELDS, auto_claimed, auto_fill, jsonable, preview, research
    from investplan.rules import MARKETS, RULES_HASH, hold_days

    f = await request.form()
    market, symbol, hold, days = str(f.get("market") or ""), _symbol(f.get("symbol")), str(f.get("hold") or ""), str(f.get("days") or "")
    where = {"market": market, "symbol": symbol, "hold": hold, "days": days}
    hd = hold_days(hold, days)
    if market not in MARKETS or not symbol or hd is None:
        return _back(**where, err="pick a source, an asset and a holding time first")
    now = _now()
    res = research(db, market, symbol, hd, now)
    if res["quality"]["stop"]:
        return _back(**where, err="the data is NOT USABLE for this asset")
    filled, used, how, why = auto_fill(res, f)                   # an empty field takes its default here too (5.323)
    if why:
        return _back(**where, err=why)
    claimed, how2 = auto_claimed(res, f)                          # a number the form calls a default counts only when it IS the default
    defaults = [k for k in AUTO_FIELDS if k in used or k in claimed]
    plan, err = preview(res, filled["amount"], filled["loss_pct"], filled["steps"], filled["wrong_below"], f.get("target") or "", how or how2)
    if plan is None:
        return _back(**where, err=str(err))
    item = IpPlan(user_id=user.id, market=market, symbol=symbol, hold_days=hd, created_at=now, review_at=now + timedelta(days=hd), state="OPEN", current_seq=1)
    db.add(item)
    db.flush()
    inputs = {"amount": plan["amount"], "loss_pct": plan["loss_pct"], "steps": len(plan["steps"]), "wrong_below": plan["wrong_below"], "hold_days": hd,
              "defaults": defaults}
    db.add(IpPlanRevision(plan_id=item.id, seq=1, kind="CREATE", inputs=inputs, steps=jsonable(plan),
                          research=jsonable({k: res[k] for k in ("market", "symbol", "hold_days", "source", "as_of", "quality", "position", "table", "notes")}),
                          judgement={}, rules_hash=RULES_HASH, data_grade=res["quality"]["grade"], note=str(f.get("note") or "")[:4000], reason="the plan as first made",
                          actor=f"user:{user.id}", created_at=now))
    audit(db, "investplan.create", f"plan {item.id} {market} {symbol} hold {hd}d amount {plan['amount']:g} accepted loss {plan['loss_pct']:g}% steps {len(plan['steps'])} "
                                   f"wrong below {plan['wrong_below']:g} grade {res['quality']['grade']} rules {RULES_HASH}" + (f" defaults {','.join(defaults)}" if defaults else ""), user_id=user.id, request=request, commit=False)
    db.commit()                                                   # the plan is saved BEFORE anything is sent: a message that fails must not undo it
    try:
        await run_in_threadpool(_send, db, item, request, user)   # a blocking call to the Bot API: never on the worker's event loop
    except Exception:  # noqa: BLE001 — the plan is saved; whatever broke after it is shown as "nothing is recorded", not as a lost plan
        db.rollback()
    return _back(**where, saved=item.id)


def _send(db: Session, item, request: Request, user: User, again: bool = False) -> dict:
    """Send the card of a saved plan to its owner's own Telegram and append what came back (a new row; nothing is changed).
    A card sent AGAIN carries the time and what the plan reads that day: the card is the plan as first made, and weeks
    later it must not read as fresh."""
    from investplan import card
    from investplan.models import IpPlanRevision
    from investplan.page import card_of, judge_plan
    from investplan.rules import RULES_HASH

    first = db.query(IpPlanRevision).filter(IpPlanRevision.plan_id == item.id).order_by(IpPlanRevision.seq).first()
    now = _now()
    try:
        line = ""
        if again:
            try:
                j = judge_plan(db, item, first, now)
                line = f"sent again {now:%Y-%m-%d %H:%M} UTC — state today: {j['state']}" + (f" (daily bars read up to {j['marked_day']})" if j.get("marked_day") else "")
            except (KeyError, TypeError, ValueError, AttributeError):
                line = f"sent again {now:%Y-%m-%d %H:%M} UTC — state today: NOT KNOWN (the plan could not be read against the stored bars)"
        c = card_of(first.steps, symbol=item.symbol, market=item.market, hold_days=item.hold_days, made=item.created_at, review_at=item.review_at,
                    grade=first.data_grade, state_line=line)
        got = send_card(db, user.id, f"Investment Plan — {item.symbol}", card.text(c), card.html(c))
    except (KeyError, TypeError, ValueError, AttributeError) as exc:
        got = {"telegram": "failed", "why": f"the stored plan row is not readable ({type(exc).__name__})"}
    db.refresh(item, with_for_update=True)                        # two workers must not give two rows the same number
    item.current_seq += 1
    db.add(IpPlanRevision(plan_id=item.id, seq=item.current_seq, kind="SEND", inputs={}, steps={}, research={}, judgement=got, rules_hash=RULES_HASH, data_grade="",
                          note="", reason="the card, to the owner's own Telegram" + (", again" if again else ""), actor=f"user:{user.id}", created_at=now))
    audit(db, "investplan.message", f"plan {item.id} {item.market} {item.symbol} card to the owner's Telegram{' again' if again else ''}: "
                                    f"{got['telegram']}{' (' + got['why'] + ')' if got['why'] else ''}", user_id=user.id, request=request, commit=False)
    db.commit()
    return got


@router.post(PREFIX + "/plan/{plan_id}/send")
async def investment_send(plan_id: int, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    from investplan.models import IpPlan
    from investplan.page import last_card_age_s

    item = db.query(IpPlan).filter(IpPlan.id == plan_id, IpPlan.user_id == user.id).first()
    if item is None:
        raise HTTPException(status_code=404, detail="No such plan")
    age = last_card_age_s(db, item.id, _now())
    if age is not None and age < RESEND_WAIT_S:
        return _back(err=f"The card of plan {item.id} was sent less than a minute ago; nothing was sent now")
    try:
        await run_in_threadpool(_send, db, item, request, user, True)
    except Exception:  # noqa: BLE001
        db.rollback()
        return _back(err=f"The card of plan {item.id}: what happened could not be recorded; it is NOT KNOWN whether a message went")
    return _back(sent=item.id)


@router.post(PREFIX + "/plan/{plan_id}/review")
async def investment_review(plan_id: int, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    from investplan.models import IpPlan, IpPlanRevision
    from investplan.page import jsonable, judge_plan
    from investplan.rules import RULES_HASH

    item = db.query(IpPlan).filter(IpPlan.id == plan_id, IpPlan.user_id == user.id).first()
    if item is None:
        raise HTTPException(status_code=404, detail="No such plan")
    first = db.query(IpPlanRevision).filter(IpPlanRevision.plan_id == item.id).order_by(IpPlanRevision.seq).first()
    f = await request.form()
    now = _now()
    try:
        verdict = jsonable(judge_plan(db, item, first, now)) if first else {}
    except (KeyError, TypeError, ValueError, AttributeError) as exc:
        verdict = {"state": "CANNOT BE JUDGED", "why": f"the stored plan row is not readable ({type(exc).__name__})"}
    db.refresh(item, with_for_update=True)                        # as in _send: one number per row
    item.current_seq += 1
    item.state = "REVIEWED"
    db.add(IpPlanRevision(plan_id=item.id, seq=item.current_seq, kind="REVIEW", inputs={}, steps={}, research={}, judgement=verdict, rules_hash=RULES_HASH,
                          data_grade="", note=str(f.get("note") or "")[:4000], reason="review recorded", actor=f"user:{user.id}", created_at=now))
    audit(db, "investplan.review", f"plan {item.id} {item.market} {item.symbol} review seq {item.current_seq} state {verdict.get('state', '—')} "
                                   f"steps {verdict.get('steps_reached', '—')}/{verdict.get('steps_total', '—')}", user_id=user.id, request=request, commit=False)
    db.commit()
    return _back(reviewed=item.id)
