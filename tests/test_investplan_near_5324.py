"""5.324 — his word of 1 Jan 2027, after he saved his first plan and its card was not sent: "this massage should go
when price near plan and that time also this plan valid then send is it . if now send then we will forget is it?"

The sweeper's job now also tells the plan's OWNER when the price comes to a buying step AFTER the first (step 1 is at
the close the plan was made on), and only while the plan still stands (it reads OPEN: fresh bars, no daily close under
the wrong-below price, the target not reached, the review day not passed, no review recorded):
- NEAR STEP n: the newest counted daily close is within one ORDINARY DAY of the asset above the step (the median
  close-to-close change of its newest 90 closed bars; no number is made up under 30 of them);
- STEP n REACHED: the newest counted daily bar went to the step.
Once per step, whichever comes first. It is read from CLOSED daily bars: the message says the price now is NOT KNOWN.

After the review of this release (three faults, each with a test below): a step that lies within one ordinary day of
the plan's own starting close is never NEAR from the start (the message would go "now", which is what he did not want);
a step reached on an OLDER day is not sent as news — it is told only when the newest close is still near it or under
it, and the message says both days; and what the job remembers of a send is kept per step, so one step's fault does
not silence the next.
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
    assert j["reached"] == [{"n": 2, "day": date(2026, 1, 2), "at": 89.5, "by": "low"}]
    assert _judge([99.0, 98.0], [98.0, 97.0])["reached"] == []
    again = _judge([99.0, 95.0, 96.0, 95.0], [98.0, 89.5, 95.0, 88.0])
    assert again["reached"] == [{"n": 2, "day": date(2026, 1, 2), "at": 89.5, "by": "low"}], "the FIRST day a step was reached, not the last"


def test_the_bar_that_was_forming_when_the_plan_was_made_counts_by_its_close():
    from investplan.card import near_words
    from investplan.judge import judge, near

    made = datetime(2026, 1, 1, 12, tzinfo=UTC)                          # the bar of 1 Jan 2026 closes after this
    j = judge(_steps(), 75.0, made, date(2026, 1, 1), False, _bars([85.0], [80.0]), True)
    assert j["reached"] == [{"n": 2, "day": date(2026, 1, 1), "at": 85.0, "by": "close"}], "its low may have come before the plan"
    ev = near(_steps(), j, 0.01)
    assert [(e["n"], e["what"], e["by"]) for e in ev] == [(2, "REACHED", "close")]
    t = near_words(ev, wrong_below=75.0, target=None, review_day="2026-01-30", window=90)
    assert "the daily close, 85, was at or under step 2 at 90" in t and "forming" in t and "daily low" not in t


def test_near_is_told_only_for_a_plan_that_still_stands():
    from investplan.judge import near

    j = _judge([99.0, 95.0, 90.8], [98.0, 94.0, 90.5])                   # the close 90.8 is 0.9 % above step 2 at 90
    ev = near(_steps(), j, 0.01)
    assert [(e["n"], e["what"]) for e in ev] == [(2, "NEAR")]
    assert ev[0]["price"] == 90.0 and ev[0]["at"] == 90.8 and ev[0]["day"] == date(2026, 1, 3) and ev[0]["above_pct"] == pytest.approx(0.8889, abs=1e-3)
    assert ev[0]["move_pct"] == pytest.approx(1.0)
    assert near(_steps(), j, 0.005) == [], "0.9 % away is not within an ordinary day of 0.5 %"
    assert near(_steps(), j, None) == [], "no ordinary day is known: NEAR is not told, no number is made up"
    j = _judge([99.0, 95.0, 96.0], [98.0, 94.0, 89.5])
    assert [(e["n"], e["what"], e["day"], e["at"]) for e in near(_steps(), j, None)] == [(2, "REACHED", date(2026, 1, 3), 89.5)], "a step reached on the newest day is told without an ordinary day"
    edge = _judge([99.0, 95.0, 90.9], [98.0, 94.0, 90.5])
    assert [(e["n"], e["what"]) for e in near(_steps(), edge, 0.01)] == [(2, "NEAR")], "exactly one ordinary day away is near"
    j = _judge([99.0, 95.0, 80.5], [98.0, 94.0, 80.4])
    assert [(e["n"], e["what"]) for e in near(_steps(), j, 0.01)] == [(2, "REACHED"), (3, "NEAR")]
    for other in (_judge([99.0, 95.0, 90.8], [98.0, 94.0, 90.5], fresh=False), _judge([99.0, 95.0, 90.8], [98.0, 94.0, 90.5], due=True),
                  _judge([99.0, 95.0, 70.0], [98.0, 94.0, 69.0]), _judge([99.0, 120.0, 90.8], [98.0, 94.0, 90.5], target=110.0)):
        assert other["state"] != "OPEN" and near(_steps(), other, 0.05) == [], other["state"]


def test_the_line_of_a_near_message_says_what_it_read_and_what_it_does_not_know():
    from investplan.card import near_title, near_words

    ev = [{"n": 2, "what": "REACHED", "price": 90.0, "day": date(2026, 1, 2), "at": 89.5, "by": "low"},
          {"n": 3, "what": "NEAR", "price": 80.0, "day": date(2026, 1, 3), "at": 80.5, "above_pct": 0.625, "move_pct": 1.0}]
    t = near_words(ev, wrong_below=75.0, target=110.0, review_day="2026-01-30", window=90)
    for w in ("STEP 2 REACHED on 2026-01-02", "89.5", "at or under step 2 at 90", "NEAR STEP 3", "daily close of 2026-01-03", "80.5", "0.6 % above step 3 at 80",
              "one ordinary day", "1.0 %", "newest closed bars, 90 at most", "the daily low, 89.5, was at or under step 2 at 90", "still stands", "no daily close under 75", "target 110 is not reached", "2026-01-30 has not passed",
              "CLOSED daily bars", "NOT KNOWN", "Nothing was bought for you"):
        assert w in t, w
    assert "target" not in near_words(ev[:1], wrong_below=75.0, target=None, review_day="2026-01-30", window=90), "a plan saved without a target names none"
    assert near_title(ev) == "STEP 2 REACHED · NEAR STEP 3" and near_words([], wrong_below=75.0, target=None, review_day="x", window=90) == ""


def test_a_step_that_starts_within_an_ordinary_day_of_the_price_is_not_near_from_the_start():
    """Review of 5.324, fault 1: with steps closer than one ordinary day the message went on the first bar, even when the
    price ROSE — "if now send then we will forget". Such a step is told when it is reached, not before."""
    from investplan.judge import judge, near

    tight = [{"n": 1, "price": 100.0, "units": 1.0, "money": 100.0}, {"n": 2, "price": 99.7, "units": 1.0, "money": 99.7}, {"n": 3, "price": 97.0, "units": 1.0, "money": 97.0}]
    made = datetime(2025, 12, 31, 12, tzinfo=UTC)
    up = judge(tight, 95.0, made, date(2025, 12, 31), False, _bars([100.1], [99.9]), True)
    assert up["state"] == "OPEN" and near(tight, up, 0.005) == [], "step 2 was 0.3 % under the starting close: within an ordinary day of 0.5 % from the start"
    touched = judge(tight, 95.0, made, date(2025, 12, 31), False, _bars([100.1, 99.9], [99.9, 99.6]), True)
    assert [(e["n"], e["what"]) for e in near(tight, touched, 0.005)] == [(2, "REACHED")], "... and it is told when the price comes to it"
    far = judge(tight, 95.0, made, date(2025, 12, 31), False, _bars([100.1, 97.4], [99.9, 97.2]), True)
    assert [(e["n"], e["what"]) for e in near(tight, far, 0.005)] == [(2, "REACHED"), (3, "NEAR")], "step 3 started 3 % away, so it can be near"


def test_a_step_reached_on_an_older_day_is_not_sent_as_news():
    """Review of 5.324, fault 2 (Freshness): a low of fifteen days ago was sent today as "STEP 2 REACHED" while the price
    stood far above. An older touch is told only when the newest close is still near the step or under it, with both days."""
    from investplan.card import near_title, near_words
    from investplan.judge import near

    away = _judge([99.0, 95.0, 99.0], [98.0, 89.5, 98.0])               # reached on 2 Jan, back at 99 on 3 Jan
    assert away["reached"] and near(_steps(), away, 0.01) == [] and near(_steps(), away, None) == []
    back = _judge([99.0, 95.0, 90.5], [98.0, 89.5, 90.2])               # ... and the newest close is 0.6 % above the step
    ev = near(_steps(), back, 0.01)
    assert [(e["n"], e["what"], e["day"], e["first_day"]) for e in ev] == [(2, "NEAR", date(2026, 1, 3), date(2026, 1, 2))]
    t = near_words(ev, wrong_below=75.0, target=None, review_day="2026-01-30", window=90)
    assert "NEAR STEP 2: the daily close of 2026-01-03" in t and "first reached on 2026-01-02" in t
    under = _judge([99.0, 88.0, 87.0, 87.5], [98.0, 87.5, 86.5, 87.2])  # reached on 2 Jan and never told; the close of 4 Jan is under the step
    ev = [e for e in near(_steps(), under, None) if e["n"] == 2]
    assert [(e["what"], e["day"], e["at"], e["first_day"]) for e in ev] == [("UNDER", date(2026, 1, 4), 87.5, date(2026, 1, 2))], "told without an ordinary day: the close is under the step"
    assert ev[0]["under_pct"] == pytest.approx(2.7778, abs=1e-3)
    t = near_words(ev, wrong_below=75.0, target=None, review_day="2026-01-30", window=90)
    assert "UNDER STEP 2: the daily close of 2026-01-04, 87.5, is 2.8 % under step 2 at 90" in t and "first reached on 2026-01-02" in t
    assert near_title(ev) == "UNDER STEP 2"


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
    from investplan.models import IpPlanRevision

    row = db.query(IpPlanRevision).filter(IpPlanRevision.plan_id == p.id, IpPlanRevision.kind == "NEAR").one()
    assert row.judgement["day"] == str((datetime.now(UTC) - timedelta(days=1)).date()) and row.judgement["what"] == "NEAR STEP 2" and row.actor == "sweeper"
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


def _day_bar(db, days_ago):
    from cryptohunter.models import ChCandle

    d = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=days_ago)
    return db.query(ChCandle).filter(ChCandle.symbol == SYM, ChCandle.tf == "1d", ChCandle.open_time == d).one()


def test_an_old_touch_is_told_by_the_job_only_when_the_price_is_back_at_the_step(user_client, sent):
    from app.services import investplan_watch

    db = _db()
    p, lc = _saved_plan(user_client, db, days_ago=9)
    s2 = _step(db, p.id, 2)
    _day_bar(db, 5).low = s2 * 0.99                                      # five days ago a low under step 2; the closes stayed far above
    db.commit()
    n0 = len(sent["calls"])
    assert investplan_watch.run(db, datetime.now(UTC))["told"] == 0 and len(sent["calls"]) == n0 and _near_rows(db, p.id) == [], "an old touch is not news"
    _yesterday_at(db, low=s2 * 1.0005, close=s2 * 1.001)
    assert investplan_watch.run(db, datetime.now(UTC))["told"] == 1 and _near_rows(db, p.id) == [([2], "sent")]
    assert "NEAR STEP 2" in sent["calls"][-1]["title"] and "first reached on" in sent["calls"][-1]["body"]
    _wipe_plans(db)
    _seed(db)
    db.close()


def test_one_steps_fault_does_not_silence_the_next_step(user_client, sent, monkeypatch):
    """Review of 5.324, fault 3: what the job remembers of a send was kept per PLAN, so a message for step 2 whose row could
    not be written stopped every later step until the sweeper restarted."""
    from app.services import investplan_watch

    db = _db()
    p, lc = _saved_plan(user_client, db)
    s2, s3 = _step(db, p.id, 2), _step(db, p.id, 3)
    _yesterday_at(db, low=s2 * 0.995, close=lc)
    real, n0 = investplan_watch.audit, len(sent["calls"])
    monkeypatch.setattr(investplan_watch, "audit", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("the database is gone")))
    for _ in range(3):
        investplan_watch.run(db, datetime.now(UTC))
    assert len(sent["calls"]) == n0 + 1 and _near_rows(db, p.id) == [], "sent once; its row could not be written; not sent again"
    monkeypatch.setattr(investplan_watch, "audit", real)
    _yesterday_at(db, low=s3 * 1.0005, close=s3 * 1.001)
    investplan_watch.run(db, datetime.now(UTC))
    assert len(sent["calls"]) == n0 + 2 and _near_rows(db, p.id) == [([3], "sent")], "step 3 is told; step 2 is not told a second time"
    assert "NEAR STEP 3" in sent["calls"][-1]["title"] and "STEP 2" not in sent["calls"][-1]["title"]
    _wipe_plans(db)
    _seed(db)
    db.close()


def test_a_near_send_that_cannot_be_recorded_is_not_repeated_without_end(user_client, sent, monkeypatch):
    from app.services import investplan_watch

    db = _db()
    p, lc = _saved_plan(user_client, db)
    s2 = _step(db, p.id, 2)
    _yesterday_at(db, low=s2 * 1.0005, close=s2 * 1.001)
    sent["answer"] = {"telegram": "failed", "why": "HTTP 500"}
    n0 = len(sent["calls"])
    monkeypatch.setattr(investplan_watch, "audit", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("the database is gone")))
    for _ in range(6):
        out = investplan_watch.run(db, datetime.now(UTC))
    assert out["faults"] == 0 and len(sent["calls"]) == n0 + investplan_watch.MAX_TRIES and _near_rows(db, p.id) == []
    _wipe_plans(db)
    _seed(db)
    db.close()


def test_failed_tries_leave_one_note_in_the_app_for_each_message(user_client):
    """With the real notifier (review of 5.324, fault 4): step 2 fails twice, then step 3 comes near as well. Steps whose
    tries differ are not put in one message, so each message keeps its note once, with the try that ends it."""
    from app.models.platform import Notification
    from app.services import investplan_watch
    from tests.test_investplan_card_5322 import _bot_of_the_demo_user

    db = _db()
    with _bot_of_the_demo_user(db, verified=True):
        p, lc = _saved_plan(user_client, db)
        s2, s3 = _step(db, p.id, 2), _step(db, p.id, 3)
        notes = lambda: db.query(Notification).filter(Notification.user_id == p.user_id, Notification.title.like("%STEP%")).count()  # noqa: E731
        n0 = notes()
        _yesterday_at(db, low=s2 * 0.995, close=lc)
        for _ in range(2):
            investplan_watch.run(db, datetime.now(UTC))               # the Bot API "answers" False here (the autouse fixture)
        assert _near_rows(db, p.id) == [([2], "failed")] * 2 and notes() == n0
        _yesterday_at(db, low=s3 * 1.0005, close=s3 * 1.001)
        for _ in range(6):
            investplan_watch.run(db, datetime.now(UTC))
        assert _near_rows(db, p.id) == [([2], "failed")] * 3 + [([3], "failed")] * 3
        assert notes() == n0 + 2, "one note for the message of step 2, one for the message of step 3"
    _wipe_plans(db)
    _seed(db)
    db.close()


def test_a_plan_told_near_a_step_is_still_told_when_it_is_proven_wrong(user_client, sent):
    from app.services import investplan_watch
    from tests.test_investplan_auto_5323 import _states

    db = _db()
    p, lc = _saved_plan(user_client, db)
    s2 = _step(db, p.id, 2)
    _yesterday_at(db, low=s2 * 1.0005, close=s2 * 1.001)
    investplan_watch.run(db, datetime.now(UTC))
    _yesterday_at(db, low=lc * 0.5, close=lc * 0.5)
    investplan_watch.run(db, datetime.now(UTC))
    assert _near_rows(db, p.id) == [([2], "sent")] and _states(db, p.id) == [("PROVEN WRONG", "sent")]
    _wipe_plans(db)
    _seed(db)
    db.close()


def test_the_page_and_the_switch_name_the_near_message(user_client):
    db = _db()
    _seed(db)
    db.close()
    t = _content(user_client.get("/investment?market=CRYPTO&symbol=" + SYM + "&hold=1m").text)
    assert "comes near a buying step" in t
    page = user_client.get("/telegram").text
    assert "Investment Plan" in page and "near a buying step" in page, "the rendered Telegram page, not the template file"
