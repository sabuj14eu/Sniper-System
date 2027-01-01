"""INVESTMENT PLAN — the message when a saved plan TURNS (5.323), and when the price comes to a buying step (5.324).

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
is not told, and DUE is not told for a plan whose review is recorded. A plan that is not yet due and whose newest bar is too
old reads NOT KNOWN and is told nothing; DUE is a fact of the clock and is told with the age of the bars it counts. A
series that itself reads NOT USABLE (an unsound bar, a step that reads as a split, too many missing days) tells nothing:
a message cannot be taken back. A try that failed leaves no note in the app; the note is written once, with the try
that ends it.

NEAR A BUYING STEP (5.324). His word of 1 Jan 2027, after his first saved plan: "this massage should go when price near
plan and that time also this plan valid then send is it . if now send then we will forget is it?" For a plan that still
stands — it reads OPEN on fresh bars (no daily close under its wrong-below price, the target not reached, the review day
not passed) and he has recorded no review — the job tells the owner when the price comes to a step AFTER the first
(step 1 is at the close the plan was made on): REACHED when the newest counted daily bar went to the step, NEAR when
its close is within one ordinary day of the asset above it, UNDER when its close is under a step an older bar had reached
(`investplan.judge.near`; a touch of an older day is not sent as news, and a step that started within one ordinary day of
the price is told when it is reached, not before). Once per step, whichever comes first; steps that come together and
have failed equally often go in one message; its row is of kind NEAR. Every rule above holds for it too (three tries,
"no answer" not repeated, nothing from a series that reads NOT USABLE), and what is remembered of a send is kept per
STEP, so one step's fault does not silence the next. It is read from CLOSED daily bars and says so: the price at the
moment of the message is not read anywhere.

What is NOT guarded: two sweeper processes on one database could both send (there is one sweeper); and if the row
cannot be written after a message WAS sent, a restart of the sweeper sends it once more.
"""
from __future__ import annotations

import logging
import time
from collections import Counter
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.services.audit import audit
from app.services.investplan_message import send_card
from investplan import card
from investplan.models import IpPlan, IpPlanRevision
from investplan.page import card_of, data_sound, judge_plan, near_steps
from investplan.rules import RULES, RULES_HASH

log = logging.getLogger("investplan_watch")

EVERY_S = 1800            # the bars are daily: half an hour is soon enough, and it is one small query when no plan exists
MAX_TRIES = 3             # messages per plan and state (or buying step) when the Bot API answers with a failure
MAX_PLANS = 2000          # the newest plans read in one run
MAX_TOLD = 20             # messages in one run: the sweep must not wait on the Bot API for long
TOLD = ("PROVEN WRONG", "TARGET REACHED", "DUE")
FINAL = ("PROVEN WRONG", "TARGET REACHED")          # the bars cannot take these back: after them the plan is read no more
DAY_OF = {"PROVEN WRONG": "proven_wrong_day", "TARGET REACHED": "target_day", "DUE": "marked_day"}
_last_run = {"at": -1e12}
_unrecorded: set[tuple] = set()                     # sent but the row could not be written: never sent again by this process
_attempts: dict[tuple, int] = {}                    # sends this process tried and could NOT record, per plan and state — (plan, "NEAR", step) for a buying step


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
    out = {"plans": 0, "told": 0, "finished": 0, "unreadable": 0, "unsound": 0, "faults": 0}
    plans = db.query(IpPlan).order_by(IpPlan.id.desc()).limit(MAX_PLANS).all()
    cache: dict = {}
    sends = 0
    for p in plans:
        out["plans"] += 1
        try:
            db.refresh(p)                                         # a review recorded a moment ago counts
            hist = [(k, j or {}) for k, j in db.query(IpPlanRevision.kind, IpPlanRevision.judgement).filter(
                IpPlanRevision.plan_id == p.id, IpPlanRevision.kind.in_(("STATE", "REVIEW", "NEAR"))).all()]
            told = [j for k, j in hist if k == "STATE"]
            if any(j.get("state") in FINAL and _settled(j) for j in told):
                out["finished"] += 1
                continue
            first = db.query(IpPlanRevision).filter(IpPlanRevision.plan_id == p.id).order_by(IpPlanRevision.seq).first()
            j = judge_plan(db, p, first, now, cache)
            state = j["state"]
            if state == "OPEN":                                   # the plan still stands: is the price at a buying step?
                if p.state == "REVIEWED":
                    continue                                      # a review is his own end of the plan
                rows = [r for k, r in hist if k == "NEAR"]
                done = {n for r in rows if _settled(r) for n in r.get("steps") or []}
                failed = Counter(n for r in rows if not _settled(r) for n in r.get("steps") or [])
                count = lambda n: failed[n] + _attempts.get((p.id, "NEAR", n), 0)  # noqa: E731
                events = [e for e in near_steps(db, p, first, j, now, cache)
                          if e["n"] not in done and (p.id, "NEAR", e["n"]) not in _unrecorded and count(e["n"]) < MAX_TRIES]
                if not events:
                    continue
                most = max(count(e["n"]) for e in events)          # one message for steps tried equally often: the oldest first
                events = [e for e in events if count(e["n"]) == most]
                keys = [(p.id, "NEAR", e["n"]) for e in events]
                kind = "NEAR"
                what, tried, reason = card.near_title(events), max(failed[e["n"]] for e in events), "the price came to a buying step"
                row = {"state": "NEAR", "steps": [e["n"] for e in events], "what": what, "day": str(events[-1]["day"])}
            else:
                key = (p.id, state)
                keys = [key]
                if state not in TOLD or (state == "DUE" and p.state == "REVIEWED") or key in _unrecorded:
                    continue
                if any(k == "REVIEW" and r.get("state") == state for k, r in hist):
                    continue                                      # he has seen it: a review recorded this very state
                tries = [r for r in told if r.get("state") == state]
                if any(_settled(r) for r in tries) or len(tries) + _attempts.get(key, 0) >= MAX_TRIES:
                    continue
                events, day = [], j.get(DAY_OF[state])
                kind = "STATE"
                what, tried, reason = state, len(tries), f"the plan turned {state}"
                row = {"state": state, "day": str(day) if day else ""}
            if not data_sound(db, p.market, p.symbol, now, cache):
                out["unsound"] += 1                               # the series itself reads NOT USABLE: nothing is told from it
                continue
            if sends >= MAX_TOLD:
                continue                                          # the next run takes it
            c = card_of(first.steps, symbol=p.symbol, market=p.market, hold_days=p.hold_days, made=p.created_at, review_at=p.review_at, grade=first.data_grade)
            review_day = c["duration"]["review_day"]
            c["lead"] = (card.near_words(events, wrong_below=first.steps["wrong_below"], target=j.get("target"), review_day=review_day, window=RULES["near_window"])
                         if kind == "NEAR" else card.state_words(j, wrong_below=first.steps["wrong_below"], review_day=review_day))
            plain, html, user_id, last_try = card.text(c), card.html(c), p.user_id, tried + 1 >= MAX_TRIES
        except (KeyError, TypeError, ValueError, AttributeError, IndexError):
            out["unreadable"] += 1
            continue
        try:
            sends += 1
            for k in keys:
                _attempts[k] = _attempts.get(k, 0) + 1            # counted before the send; forgotten once its row is written
            got = send_card(db, p.user_id, f"Investment Plan — {p.symbol}: {what}", plain, html)
            if got["telegram"] == "sent":
                for k in keys:
                    _unrecorded.add(k)                            # taken out again below, once the row is written
            elif got["telegram"] == "failed" and not _settled(got) and not last_try:
                db.rollback()                                     # the note in the app is kept ONCE, with the try that ends it
            db.refresh(p, with_for_update=True)                   # as in the router: one number per row
            p.current_seq += 1
            db.add(IpPlanRevision(plan_id=p.id, seq=p.current_seq, kind=kind, inputs={}, steps={}, research={},
                                  judgement={**row, "telegram": got["telegram"], "why": got["why"]},
                                  rules_hash=RULES_HASH, data_grade="", note="", reason=reason, actor="sweeper", created_at=now))
            audit(db, "investplan.near" if kind == "NEAR" else "investplan.state",
                  f"plan {p.id} {p.market} {p.symbol} {'— ' + what if kind == 'NEAR' else 'turned ' + what}: message to the owner's Telegram {got['telegram']}"
                  f"{' (' + got['why'] + ')' if got['why'] else ''}", user_id=user_id, actor="system", commit=False)
            db.commit()
            for k in keys:
                _unrecorded.discard(k)
                _attempts.pop(k, None)                            # the row carries the count from here on
            out["told"] += 1
        except Exception:  # noqa: BLE001 — one plan's fault must not stop the others, and never the sweep
            db.rollback()
            out["faults"] += 1
            log.exception("investment plan %s: the message could not be recorded", keys[0][0])
    return out
