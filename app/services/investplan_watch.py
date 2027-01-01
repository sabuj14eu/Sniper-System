"""INVESTMENT PLAN — the message when a saved plan TURNS (5.323).

Shyam's word of 1 Jan 2027: "build the Telegram message when a plan turns DUE or TARGET REACHED". A small job of the
sweeper reads each saved plan against the closed daily bars stored since it was made — the same judgement the page
prints — and tells the plan's OWNER once when it reads DUE, TARGET REACHED or PROVEN WRONG. The third was not in his
sentence: a plan that is proven wrong and says nothing would be the worst silence of the three.

What it is NOT: a signal. Nothing reads these messages; no account, lane, executor or service is told anything; no other
user receives them; the plan itself is never changed (a review stays the user's own act). It sends through the same one
file as the card of 5.322 (`investplan_message.send_card`), so the user's own switch `investment_plan` stops it.

ONCE means: one message per plan and state. What came back is appended to the plan's history as a row of kind STATE.
"sent" and "skipped" (no verified bot, or the switch is off) end it. "failed" is tried again on a later run, three times
in all — except "no answer", which may have arrived: a second one could be a double. A state a review already recorded
is not told, and DUE is not told for a plan whose review is recorded. NOT KNOWN (the newest bar is too old) tells nothing.
"""
from __future__ import annotations

import logging
import time
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.services.audit import audit
from app.services.investplan_message import send_card
from investplan import card
from investplan.models import IpPlan, IpPlanRevision
from investplan.page import card_of, judge_plan
from investplan.rules import RULES_HASH

log = logging.getLogger("investplan_watch")

EVERY_S = 1800            # the bars are daily: half an hour is soon enough, and it is one small query when no plan exists
MAX_TRIES = 3             # messages per plan and state when the Bot API answers with a failure
MAX_PLANS = 2000          # the newest plans read in one run
MAX_TOLD = 20             # messages in one run: the sweep must not wait on the Bot API for long
TOLD = ("PROVEN WRONG", "TARGET REACHED", "DUE")
FINAL = ("PROVEN WRONG", "TARGET REACHED")          # the bars cannot take these back: after them the plan is read no more
DAY_OF = {"PROVEN WRONG": "proven_wrong_day", "TARGET REACHED": "target_day", "DUE": "marked_day"}
_last_run = {"at": -1e12}
_unrecorded: set[tuple[int, str]] = set()           # sent but the row could not be written: never sent again by this process


def _settled(row: dict) -> bool:
    """A row after which the same state is not sent again."""
    return row.get("telegram") in ("sent", "skipped") or str(row.get("why") or "").startswith("no answer")


def maybe_run(db: Session, now: datetime | None = None) -> dict | None:
    if time.monotonic() - _last_run["at"] < EVERY_S:
        return None
    _last_run["at"] = time.monotonic()
    return run(db, now)


def run(db: Session, now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    out = {"plans": 0, "told": 0, "finished": 0, "unreadable": 0, "faults": 0}
    plans = db.query(IpPlan).order_by(IpPlan.id.desc()).limit(MAX_PLANS).all()
    if not plans:
        return out
    seen: dict[int, list[tuple[str, dict]]] = {}
    for pid, kind, j in db.query(IpPlanRevision.plan_id, IpPlanRevision.kind, IpPlanRevision.judgement).filter(
            IpPlanRevision.kind.in_(("STATE", "REVIEW")), IpPlanRevision.plan_id.in_([p.id for p in plans])).all():
        seen.setdefault(pid, []).append((kind, j or {}))
    cache: dict = {}
    for p in plans:
        out["plans"] += 1
        hist = seen.get(p.id, [])
        told = [j for k, j in hist if k == "STATE"]
        if any(j.get("state") in FINAL and _settled(j) for j in told):
            out["finished"] += 1
            continue
        try:
            first = db.query(IpPlanRevision).filter(IpPlanRevision.plan_id == p.id).order_by(IpPlanRevision.seq).first()
            j = judge_plan(db, p, first, now, cache)
            state = j["state"]
            if state not in TOLD or (state == "DUE" and p.state == "REVIEWED") or (p.id, state) in _unrecorded:
                continue
            if any(k == "REVIEW" and r.get("state") == state for k, r in hist):
                continue                                          # he has seen it: a review recorded this very state
            tries = [r for r in told if r.get("state") == state]
            if any(_settled(r) for r in tries) or len(tries) >= MAX_TRIES:
                continue
            if out["told"] >= MAX_TOLD:
                continue                                          # the next run takes it
            c = card_of(first.steps, symbol=p.symbol, market=p.market, hold_days=p.hold_days, made=p.created_at, review_at=p.review_at, grade=first.data_grade)
            c["lead"] = card.state_words(j, wrong_below=first.steps["wrong_below"], review_day=c["duration"]["review_day"])
            plain, html, day = card.text(c), card.html(c), j.get(DAY_OF[state])
        except (KeyError, TypeError, ValueError, AttributeError, IndexError):
            out["unreadable"] += 1
            continue
        try:
            got = send_card(db, p.user_id, f"Investment Plan — {p.symbol}: {state}", plain, html)
            if got["telegram"] == "sent":
                _unrecorded.add((p.id, state))                    # taken out again below, once the row is written
            db.refresh(p, with_for_update=True)                   # as in the router: one number per row
            p.current_seq += 1
            db.add(IpPlanRevision(plan_id=p.id, seq=p.current_seq, kind="STATE", inputs={}, steps={}, research={},
                                  judgement={"state": state, "day": str(day) if day else "", "telegram": got["telegram"], "why": got["why"]},
                                  rules_hash=RULES_HASH, data_grade="", note="", reason=f"the plan turned {state}", actor="sweeper", created_at=now))
            audit(db, "investplan.state", f"plan {p.id} {p.market} {p.symbol} turned {state}: message to the owner's Telegram {got['telegram']}"
                                          f"{' (' + got['why'] + ')' if got['why'] else ''}", user_id=p.user_id, actor="system", commit=False)
            db.commit()
            _unrecorded.discard((p.id, state))
            out["told"] += 1
        except Exception:  # noqa: BLE001 — one plan's fault must not stop the others, and never the sweep
            db.rollback()
            out["faults"] += 1
            log.exception("investment plan %s: the state message could not be recorded", p.id)
    return out
