"""5.324 — his word of 1 Jan 2027, after he saved his first plan and its card was not sent: "this massage should go
when price near plan and that time also this plan valid then send is it . if now send then we will forget is it?"

The sweeper's job now also tells the plan's OWNER when the price comes to a buying step AFTER the first (step 1 is at
the close the plan was made on), and only while the plan still stands (it reads OPEN: fresh bars, no daily close under
the wrong-below price, the target not reached, the review day not passed, no review recorded):
- NEAR STEP n: the newest counted daily close is within one ORDINARY DAY of the asset above the step (the median
  close-to-close change of its newest 90 closed bars; no number is made up under 30 of them);
- STEP n REACHED: a counted daily low was at or under the step.
Once per step, whichever comes first. It is read from CLOSED daily bars: the message says the price now is NOT KNOWN.
"""
from datetime import date, datetime, timedelta, timezone

import pytest

from tests.test_investplan_auto_5323 import _drop_the_newest_days, _saved_plan, _yesterday, sent  # noqa: F401
from tests.test_investplan_card_5322 import _no_message_leaves_a_test  # noqa: F401
from tests.test_investplan_page_5321 import SYM, _content, _db, _seed, _wipe_plans

UTC = timezone.utc


@pytest.fixture(autouse=True)
def _the_job_remembers_nothing_of_another_test():
    from app.services import investplan_watch

    investplan_watch._attempts.clear()
    investplan_watch._unrecorded.clear()


def _bars(closes, lows=None):
    from investplan.rules import Bar

    d0 = date(2026, 1, 1)
    return [Bar(day=d0 + timedelta(days=i), closed_at=datetime(2026, 1, 1, tzinfo=UTC) + timedelta(days=i + 1), open=c, high=c * 1.01,
                low=(lows[i] if lows else c * 0.99), close=c, money=None) for i, c in enumerate(closes)]


# ---------------------------------------------------------------- the rule and the arithmetic
def test_the_rules_carry_the_ordinary_day_and_a_new_version():
    from investplan.rules import RULES, RULES_VERSION

    assert (RULES["near_window"], RULES["near_least"]) == (90, 30)
    assert RULES_VERSION == "ip-v4" and RULES["version"] == "ip-v4"


def test_the_ordinary_day_is_the_median_daily_change_and_is_not_made_up_from_few_bars():
    from investplan.judge import day_move

    closes = [100.0]
    for i in range(40):
        closes.append(closes[-1] * (1.02 if i % 2 else 0.99))          # changes of 1 % and 2 %, twenty each
    m = day_move(_bars(closes), 90, 30)
    assert 0.0099 < m < 0.0201
    assert day_move(_bars(closes[:20]), 90, 30) is None, "19 changes: no number"
    wild = closes + [closes[-1] * 3]                                     # one wild day does not move a median
    assert abs(day_move(_bars(wild), 90, 30) - m) < 0.011
    assert day_move(_bars(closes), 10, 5) == pytest.approx(day_move(_bars(closes[-11:]), 90, 5)), "only the newest `window` changes are read"


def _steps():
    return [{"n": 1, "price": 100.0, "units": 1.0, "money": 100.0}, {"n": 2, "price": 90.0, "units": 1.0, "money": 90.0}, {"n": 3, "price": 80.0, "units": 1.0, "money": 80.0}]


def _judge(closes, lows, fresh=True, due=False, target=None):
    from investplan.judge import judge

    made = datetime(2025, 12, 31, 12, tzinfo=UTC)
    return judge(_steps(), 75.0, made, date(2025, 12, 31), due, _bars(closes, lows), fresh, target=target)


def test_the_judgement_says_on_which_day_a_later_step_was_reached():
    j = _judge([99.0, 95.0, 96.0], [98.0, 89.5, 95.0])
    assert j["state"] == "OPEN" and j["steps_reached"] == 2
    assert j["reached"] == [{"n": 2, "day": date(2026, 1, 2), "at": 89.5}]
    assert _judge([99.0, 98.0], [98.0, 97.0])["reached"] == []


def test_near_is_told_only_for_a_plan_that_still_stands():
    from investplan.judge import near

    j = _judge([99.0, 95.0, 90.8], [98.0, 94.0, 90.5])                   # the close 90.8 is 0.9 % above step 2 at 90
    ev = near(_steps(), j, 0.01)
    assert [(e["n"], e["what"]) for e in ev] == [(2, "NEAR")]
    assert ev[0]["price"] == 90.0 and ev[0]["at"] == 90.8 and ev[0]["day"] == date(2026, 1, 3) and ev[0]["above_pct"] == pytest.approx(0.8889, abs=1e-3)
    assert ev[0]["move_pct"] == pytest.approx(1.0)
    assert near(_steps(), j, 0.005) == [], "0.9 % away is not within an ordinary day of 0.5 %"
    assert near(_steps(), j, None) == [], "no ordinary day is known: NEAR is not told, no number is made up"
    j = _judge([99.0, 95.0, 96.0], [98.0, 89.5, 95.0])
    assert [(e["n"], e["what"], e["day"], e["at"]) for e in near(_steps(), j, None)] == [(2, "REACHED", date(2026, 1, 2), 89.5)], "a step that was reached is told without an ordinary day"
    j = _judge([99.0, 95.0, 80.5], [98.0, 94.0, 80.4])
    assert [(e["n"], e["what"]) for e in near(_steps(), j, 0.01)] == [(2, "REACHED"), (3, "NEAR")]
    for other in (_judge([99.0, 95.0, 90.8], [98.0, 94.0, 90.5], fresh=False), _judge([99.0, 95.0, 90.8], [98.0, 94.0, 90.5], due=True),
                  _judge([99.0, 95.0, 70.0], [98.0, 94.0, 69.0]), _judge([99.0, 120.0, 90.8], [98.0, 94.0, 90.5], target=110.0)):
        assert other["state"] != "OPEN" and near(_steps(), other, 0.05) == [], other["state"]


def test_the_line_of_a_near_message_says_what_it_read_and_what_it_does_not_know():
    from investplan.card import near_title, near_words

    ev = [{"n": 2, "what": "REACHED", "price": 90.0, "day": date(2026, 1, 2), "at": 89.5},
          {"n": 3, "what": "NEAR", "price": 80.0, "day": date(2026, 1, 3), "at": 80.5, "above_pct": 0.625, "move_pct": 1.0}]
    t = near_words(ev, wrong_below=75.0, target=110.0, review_day="2026-01-30", window=90)
    for w in ("STEP 2 REACHED on 2026-01-02", "89.5", "at or under step 2 at 90", "NEAR STEP 3", "daily close of 2026-01-03", "80.5", "0.6 % above step 3 at 80",
              "one ordinary day", "1.0 %", "newest 90 closed", "still stands", "no daily close under 75", "target 110 is not reached", "2026-01-30 has not passed",
              "CLOSED daily bars", "NOT KNOWN", "Nothing was bought for you"):
        assert w in t, w
    assert "target" not in near_words(ev[:1], wrong_below=75.0, target=None, review_day="2026-01-30", window=90), "a plan saved without a target names none"
    assert near_title(ev) == "STEP 2 REACHED · NEAR STEP 3" and near_words([], wrong_below=75.0, target=None, review_day="x", window=90) == ""


# ---------------------------------------------------------------- the job
def _step(db, plan_id, n):
    from investplan.models import IpPlanRevision

    first = db.query(IpPlanRevision).filter(IpPlanRevision.plan_id == plan_id).order_by(IpPlanRevision.seq).first()
    return next(s["price"] for s in first.steps["steps"] if s["n"] == n)


def _near_rows(db, plan_id):
    from investplan.models import IpPlanRevision

    db.expire_all()
    return [(r.judgement.get("steps"), r.judgement.get("telegram")) for r in
            db.query(IpPlanRevision).filter(IpPlanRevision.plan_id == plan_id, IpPlanRevision.kind == "NEAR").order_by(IpPlanRevision.seq).all()]


def _yesterday_at(db, low, close):
    c = _yesterday(db)
    c.low, c.close = low, close
    db.commit()


def test_a_close_within_an_ordinary_day_of_step_two_is_told_once(user_client, sent):
    from app.models.user import AuditLog
    from app.services import investplan_watch
    from investplan.models import IpPlan

    db = _db()
    p, lc = _saved_plan(user_client, db)
    s2 = _step(db, p.id, 2)
    assert s2 < lc * 0.95
    n0, a0 = len(sent["calls"]), db.query(AuditLog).filter(AuditLog.action == "investplan.near").count()
    assert investplan_watch.run(db, datetime.now(UTC))["told"] == 0 and len(sent["calls"]) == n0, "far from every step: nothing"
    _yesterday_at(db, low=s2 * 1.0005, close=s2 * 1.001)
    out = investplan_watch.run(db, datetime.now(UTC))
    assert out["told"] == 1 and _near_rows(db, p.id) == [([2], "sent")]
    call = sent["calls"][-1]
    assert len(sent["calls"]) == n0 + 1 and call["user_id"] == p.user_id and call["event"] == "investment_plan" and call["commit"] is False
    assert "NEAR STEP 2" in call["title"] and SYM in call["title"]
    for form in (call["body"], call["html"]):
        for w in ("NEAR STEP 2", "still stands", "NOT KNOWN", "ENTRY", "SL", "DURATION"):
            assert w in form, w
    assert db.query(AuditLog).filter(AuditLog.action == "investplan.near").count() == a0 + 1
    assert investplan_watch.run(db, datetime.now(UTC))["told"] == 0 and len(sent["calls"]) == n0 + 1, "the same step is told once"
    _yesterday_at(db, low=s2 * 0.99, close=s2 * 1.001)                  # ... and not again when it is then reached
    assert investplan_watch.run(db, datetime.now(UTC))["told"] == 0 and len(sent["calls"]) == n0 + 1
    db.expire_all()
    assert db.query(IpPlan).get(p.id).state == "OPEN", "the job never changes the plan"
    t = _content(user_client.get("/investment").text)
    assert "NEAR" in t and "the price came to a buying step" in t and "Telegram: sent" in t
    _wipe_plans(db)
    _seed(db)
    db.close()


def test_a_step_that_was_reached_and_the_next_one_near_go_in_one_message(user_client, sent):
    from app.services import investplan_watch

    db = _db()
    p, lc = _saved_plan(user_client, db)
    s3 = _step(db, p.id, 3)
    _yesterday_at(db, low=s3 * 1.0005, close=s3 * 1.001)
    n0 = len(sent["calls"])
    assert investplan_watch.run(db, datetime.now(UTC))["told"] == 1 and len(sent["calls"]) == n0 + 1
    assert _near_rows(db, p.id) == [([2, 3], "sent")]
    assert "STEP 2 REACHED" in sent["calls"][-1]["title"] and "NEAR STEP 3" in sent["calls"][-1]["title"]
    assert "STEP 2 REACHED on" in sent["calls"][-1]["body"]
    _wipe_plans(db)
    _seed(db)
    db.close()


def test_a_step_reached_far_from_the_close_is_told_as_reached(user_client, sent):
    from app.services import investplan_watch

    db = _db()
    p, lc = _saved_plan(user_client, db)
    _yesterday_at(db, low=_step(db, p.id, 2) * 0.995, close=lc)
    investplan_watch.run(db, datetime.now(UTC))
    assert _near_rows(db, p.id) == [([2], "sent")] and "STEP 2 REACHED" in sent["calls"][-1]["title"] and "NEAR" not in sent["calls"][-1]["title"]
    _wipe_plans(db)
    _seed(db)
    db.close()


def test_a_plan_that_no_longer_stands_gets_no_near_message(user_client, sent):
    from app.services import investplan_watch
    from investplan.models import IpPlan

    db = _db()
    # due: the holding time is over
    p, lc = _saved_plan(user_client, db, due=True)
    s2 = _step(db, p.id, 2)
    _yesterday_at(db, low=s2 * 1.0005, close=s2 * 1.001)
    investplan_watch.run(db, datetime.now(UTC))
    assert _near_rows(db, p.id) == [] and "NEAR" not in sent["calls"][-1]["title"]
    _wipe_plans(db)
    # reviewed by him: he closed it
    p, lc = _saved_plan(user_client, db)
    s2 = _step(db, p.id, 2)
    _yesterday_at(db, low=s2 * 1.0005, close=s2 * 1.001)
    db.query(IpPlan).filter(IpPlan.id == p.id).update({"state": "REVIEWED"})
    db.commit()
    n0 = len(sent["calls"])
    assert investplan_watch.run(db, datetime.now(UTC))["told"] == 0 and len(sent["calls"]) == n0 and _near_rows(db, p.id) == []
    _wipe_plans(db)
    # old bars: where the price stands today is NOT KNOWN, and stale data is never a positive statement
    p, lc = _saved_plan(user_client, db, days_ago=9)
    s2 = _step(db, p.id, 2)
    _drop_the_newest_days(db, 4)
    from cryptohunter.models import ChCandle

    last = db.query(ChCandle).filter(ChCandle.symbol == SYM, ChCandle.tf == "1d").order_by(ChCandle.open_time.desc()).first()
    last.low, last.close = s2 * 1.0005, s2 * 1.001
    db.commit()
    n0 = len(sent["calls"])
    assert investplan_watch.run(db, datetime.now(UTC))["told"] == 0 and len(sent["calls"]) == n0 and _near_rows(db, p.id) == []
    _wipe_plans(db)
    _seed(db)
    db.close()


def test_a_near_message_that_failed_is_tried_three_times_and_a_skipped_one_once(user_client, sent):
    from app.services import investplan_watch

    db = _db()
    p, lc = _saved_plan(user_client, db)
    s2 = _step(db, p.id, 2)
    _yesterday_at(db, low=s2 * 1.0005, close=s2 * 1.001)
    sent["answer"] = {"telegram": "failed", "why": "HTTP 500"}
    for _ in range(5):
        investplan_watch.run(db, datetime.now(UTC))
    assert _near_rows(db, p.id) == [([2], "failed")] * 3
    _wipe_plans(db)
    _seed(db)
    p, lc = _saved_plan(user_client, db)
    s2 = _step(db, p.id, 2)
    _yesterday_at(db, low=s2 * 1.0005, close=s2 * 1.001)
    sent["answer"] = {"telegram": "skipped", "why": ""}
    for _ in range(3):
        investplan_watch.run(db, datetime.now(UTC))
    assert _near_rows(db, p.id) == [([2], "skipped")], "no bot, or the switch is off: written once, not tried again"
    _wipe_plans(db)
    _seed(db)
    db.close()


def test_a_series_that_is_not_usable_tells_no_near_message(user_client, sent):
    from app.services import investplan_watch
    from cryptohunter.models import ChCandle

    db = _db()
    p, lc = _saved_plan(user_client, db)
    s2 = _step(db, p.id, 2)
    _yesterday_at(db, low=s2 * 1.0005, close=s2 * 1.001)
    rows = db.query(ChCandle).filter(ChCandle.symbol == SYM, ChCandle.tf == "1d").order_by(ChCandle.open_time).all()
    for r in rows[100:300]:                                             # 200 of 1200 days missing: NOT USABLE
        db.delete(r)
    db.commit()
    n0 = len(sent["calls"])
    out = investplan_watch.run(db, datetime.now(UTC))
    assert out["told"] == 0 and out["unsound"] == 1 and len(sent["calls"]) == n0 and _near_rows(db, p.id) == []
    _wipe_plans(db)
    _seed(db)
    db.close()


def test_the_page_and_the_switch_name_the_near_message(user_client):
    from pathlib import Path

    db = _db()
    _seed(db)
    db.close()
    t = _content(user_client.get("/investment?market=CRYPTO&symbol=" + SYM + "&hold=1m").text)
    assert "comes near a buying step" in t
    label = Path("app/templates/dash/telegram.html").read_text(encoding="utf-8")
    assert "near a buying step" in label[label.index("'investment_plan'"):][:500]
