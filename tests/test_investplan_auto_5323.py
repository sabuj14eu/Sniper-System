"""5.323 — two things he ordered by name on 1 Jan 2027:

1. "build the Telegram message when a plan turns DUE or TARGET REACHED" — a small job of the sweeper reads each saved
   plan against the stored daily bars and tells its owner ONCE when it turns DUE, TARGET REACHED or PROVEN WRONG (the
   third was not in his sentence; a plan that is proven wrong and says nothing would be the worst silence of the three).
2. "make auto card idea with 1000 amount. should not need full details to give." — a field he leaves empty takes a
   DEFAULT: amount 1000, loss 5 %, 3 steps, and a wrong-below price from the asset's own history (the depth that at
   least 9 of 10 independent windows stayed above). The page says which numbers are defaults. Under 20 windows there is
   no default wrong-below price: no number is made up.
"""
import re
from datetime import datetime, timedelta, timezone

import pytest

from tests.test_investplan_card_5322 import _age_the_last_send, _bot_of_the_demo_user, _no_message_leaves_a_test, _save  # noqa: F401
from tests.test_investplan_page_5321 import SYM, _content, _db, _last_close, _seed, _wipe_plans

UTC = timezone.utc


# ---------------------------------------------------------------- the default wrong-below price comes from history
def test_the_floor_is_a_fall_that_at_least_nine_of_ten_windows_stayed_above():
    from investplan.history import floor

    for n in (20, 21, 57, 114):
        falls = [-i / 1000 for i in range(1, n + 1)]
        f = floor([{"fall": x} for x in falls])
        kept = sum(1 for x in falls if x >= f["pct"])
        assert f["pct"] in falls and f["kept"] == kept and kept * 10 >= 9 * n and (kept - 1) * 10 < 9 * n, (n, kept)
    assert floor([{"fall": -0.1}] * 5)["pct"] is None and "fewer than 20" in floor([{"fall": -0.1}] * 5)["why"]
    flat = floor([{"fall": 0.0}] * 30)
    assert flat["pct"] is None and "did not fall" in flat["why"]


def test_the_rules_carry_the_defaults_and_a_new_version():
    from investplan.rules import RULES, RULES_VERSION

    assert (RULES["auto_amount"], RULES["auto_loss_pct"], RULES["auto_steps"], RULES["auto_keep_share"]) == (1000.0, 5.0, 3, 0.9)
    assert RULES_VERSION == "ip-v3" and RULES["version"] == "ip-v3"


# ---------------------------------------------------------------- the page: a card without typing anything
def _page(user_client, **q):
    base = {"market": "CRYPTO", "symbol": SYM, "hold": "1m"}
    base.update(q)
    r = user_client.get("/investment?" + "&".join(f"{k}={v}" for k, v in base.items()))
    return r.text, _content(r.text)


def test_picking_an_asset_and_a_holding_time_is_enough_for_a_card(user_client):
    db = _db()
    _seed(db)
    db.close()
    html, t = _page(user_client)
    for w in ("THE CARD", "ENTRY", "SL", "TP", "DURATION", "DEFAULT", "stayed above"):
        assert w in t, w
    assert re.search(r'name="amount" value="1000"', html) and re.search(r'name="loss_pct" value="5"', html) and re.search(r'name="steps" value="3"', html)
    wb = float(re.search(r'name="wrong_below" value="([0-9.e+-]+)"', html).group(1))
    db = _db()
    assert 0 < wb < _last_close(db)
    db.close()
    assert "No plan" not in t


def test_a_number_he_types_is_kept_and_only_the_empty_fields_take_defaults(user_client):
    db = _db()
    _seed(db)
    lc = _last_close(db)
    db.close()
    html, t = _page(user_client, amount="2500", loss_pct="", steps="", wrong_below="")
    assert re.search(r'name="amount" value="2500"', html) and "2,500.00" in t and "THE CARD" in t
    assert re.search(r"DEFAULT[^.]*loss[^.]*steps[^.]*wrong-below", t) and not re.search(r"DEFAULT[^.]*amount", t)
    html, t = _page(user_client, amount="1000", loss_pct="5", steps="3", wrong_below=str(lc * 0.7))
    assert "THE CARD" in t and "DEFAULT numbers" not in t and "stayed above" not in t          # all four are his: nothing is called a default


def test_with_too_few_windows_there_is_no_default_wrong_below_price(user_client):
    db = _db()
    _seed(db)
    db.close()
    html, t = _page(user_client, hold="1y")
    assert "THE CARD" not in t and "No plan" in t and "fewer than 20" in t and "type the price below which the plan is wrong" in t
    assert not re.search(r'name="wrong_below" value="[0-9]', html), "no number is put in the box"


def test_a_loss_typed_as_money_is_told_what_the_box_means(user_client):
    db = _db()
    _seed(db)
    lc = _last_close(db)
    db.close()
    _, t = _page(user_client, amount="1000", loss_pct="500", steps="1", wrong_below=str(lc * 0.8))
    assert "No plan: The loss you accept must be between 0.5 % and 50 % of the amount" in t and "5 means 5 %" in t


def test_a_plan_saved_from_the_default_card_says_where_its_numbers_came_from(user_client):
    from investplan.models import IpPlan, IpPlanRevision

    db = _db()
    _seed(db)
    _wipe_plans(db)
    html, _ = _page(user_client)
    a = html.index('action="/investment/plan"')
    form = html[a:html.index("</form>", a)]
    data = dict(re.findall(r'<input type="hidden" name="([a-z_]+)" value="([^"]*)"', form))
    assert data["amount"] == "1000" and data["defaults"] == "amount,loss_pct,steps,wrong_below"
    r = user_client.post("/investment/plan", data=data, follow_redirects=False)
    assert r.status_code == 302 and "saved=" in r.headers["location"]
    db.expire_all()
    p = db.query(IpPlan).filter(IpPlan.symbol == SYM).one()
    rev = db.query(IpPlanRevision).filter(IpPlanRevision.plan_id == p.id, IpPlanRevision.kind == "CREATE").one()
    assert rev.inputs["defaults"] == ["amount", "loss_pct", "steps", "wrong_below"] and rev.inputs["amount"] == 1000.0
    assert "stayed above" in rev.steps["wrong_how"] and rev.steps["target"]["source"] == "HISTORY"
    t = _content(user_client.get(r.headers["location"]).text)
    assert "is saved" in t and "stayed above" in t
    _wipe_plans(db)
    db.close()


# ---------------------------------------------------------------- the words of a state message
def test_the_line_of_a_state_message_says_what_happened_and_when():
    from datetime import date

    from investplan.card import state_words

    base = {"steps_reached": 2, "steps_total": 3, "result": -12.5, "result_pct": -4.1, "marked_day": date(2027, 1, 20), "target": 120.0,
            "target_day": None, "proven_wrong_day": None, "both_on_day": None}
    t = state_words({**base, "state": "TARGET REACHED", "target_day": date(2027, 1, 20)}, wrong_below=80.0, review_day="2027-01-31")
    assert "TARGET REACHED on 2027-01-20" in t and "120" in t and "2 of 3" in t and "Whether you sold" in t
    t = state_words({**base, "state": "PROVEN WRONG", "proven_wrong_day": date(2027, 1, 20)}, wrong_below=80.0, review_day="2027-01-31")
    assert "PROVEN WRONG on 2027-01-20" in t and "daily close under 80" in t and "-12.50" in t
    t = state_words({**base, "state": "PROVEN WRONG", "proven_wrong_day": date(2027, 1, 20), "both_on_day": date(2027, 1, 20)}, wrong_below=80.0, review_day="2027-01-31")
    assert "also touched the target" in t
    t = state_words({**base, "state": "DUE"}, wrong_below=80.0, review_day="2027-01-31")
    assert "DUE" in t and "2027-01-31" in t and "record your review" in t
    assert state_words({**base, "state": "OPEN"}, wrong_below=80.0, review_day="2027-01-31") == ""


# ---------------------------------------------------------------- the job: one message when a saved plan turns
@pytest.fixture
def sent(monkeypatch):
    """The platform's sender, replaced: what the job hands it, and the answer the test wants."""
    from app.services import investplan_message

    box = {"calls": [], "answer": {"telegram": "sent", "why": ""}}

    def fake(db, user_id, type, title, body="", telegram_event=None, commit=True, telegram_text=None):
        box["calls"].append({"user_id": user_id, "title": title, "body": body, "event": telegram_event, "html": telegram_text, "commit": commit})
        return dict(box["answer"])

    monkeypatch.setattr(investplan_message, "notify_user", fake)
    return box


def _saved_plan(user_client, db, days_ago=3, due=False, **more):
    """A plan saved now and then moved back in time: made `days_ago` days ago at noon, so later daily bars count."""
    from investplan.models import IpPlan

    _seed(db)
    _wipe_plans(db)
    lc = _last_close(db)
    _save(user_client, lc, **more)
    db.expire_all()
    p = db.query(IpPlan).filter(IpPlan.symbol == SYM).one()
    made = (datetime.now(UTC) - timedelta(days=days_ago)).replace(hour=12, minute=0, second=0, microsecond=0)
    p.created_at, p.review_at = made, (datetime.now(UTC) - timedelta(hours=1)) if due else made + timedelta(days=30)
    db.commit()
    return p, lc


def _yesterday(db):
    from cryptohunter.models import ChCandle

    y = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=1)
    return db.query(ChCandle).filter(ChCandle.symbol == SYM, ChCandle.tf == "1d", ChCandle.open_time == y).one()


def _states(db, plan_id):
    from investplan.models import IpPlanRevision

    db.expire_all()
    return [(r.judgement.get("state"), r.judgement.get("telegram")) for r in
            db.query(IpPlanRevision).filter(IpPlanRevision.plan_id == plan_id, IpPlanRevision.kind == "STATE").order_by(IpPlanRevision.seq).all()]


def test_an_open_plan_gets_no_message(user_client, sent):
    from app.services import investplan_watch

    db = _db()
    p, _ = _saved_plan(user_client, db)
    n0 = len(sent["calls"])
    out = investplan_watch.run(db, datetime.now(UTC))
    assert out["told"] == 0 and len(sent["calls"]) == n0 and _states(db, p.id) == []
    _wipe_plans(db)
    db.close()


def test_a_plan_that_turned_due_is_told_once(user_client, sent):
    from app.models.user import AuditLog
    from app.services import investplan_watch
    from investplan.models import IpPlan

    db = _db()
    p, _ = _saved_plan(user_client, db, due=True)
    n0 = len(sent["calls"])
    a0 = db.query(AuditLog).filter(AuditLog.action == "investplan.state").count()
    out = investplan_watch.run(db, datetime.now(UTC))
    assert out["told"] == 1 and _states(db, p.id) == [("DUE", "sent")]
    call = sent["calls"][-1]
    assert len(sent["calls"]) == n0 + 1 and call["user_id"] == p.user_id and call["event"] == "investment_plan" and call["commit"] is False
    assert "DUE" in call["title"] and SYM in call["title"]
    for form in (call["body"], call["html"]):
        assert "DUE" in form and "ENTRY" in form and "SL" in form and "record your review" in form
    assert db.query(AuditLog).filter(AuditLog.action == "investplan.state").count() == a0 + 1
    assert investplan_watch.run(db, datetime.now(UTC))["told"] == 0 and len(sent["calls"]) == n0 + 1, "the same state is told once"
    db.expire_all()
    assert db.query(IpPlan).get(p.id).state == "OPEN", "the job never changes the plan itself: a review is the user's"
    t = _content(user_client.get("/investment").text)
    assert "STATE" in t and "the plan turned DUE" in t
    _wipe_plans(db)
    db.close()


def test_a_target_reached_after_the_plan_was_made_is_told_once_and_ends_the_watching(user_client, sent):
    from app.services import investplan_watch

    db = _db()
    _seed(db)
    p, lc = _saved_plan(user_client, db, target=str(_last_close(db) * 1.03))
    _yesterday(db).high = lc * 1.10
    db.commit()
    n0 = len(sent["calls"])
    out = investplan_watch.run(db, datetime.now(UTC))
    assert out["told"] == 1 and _states(db, p.id) == [("TARGET REACHED", "sent")]
    assert "TARGET REACHED" in sent["calls"][-1]["title"] and "TARGET REACHED on" in sent["calls"][-1]["body"]
    again = investplan_watch.run(db, datetime.now(UTC))
    assert again["told"] == 0 and again["finished"] >= 1 and len(sent["calls"]) == n0 + 1
    _wipe_plans(db)
    _seed(db)
    db.close()


def test_a_plan_proven_wrong_is_told_too(user_client, sent):
    from app.services import investplan_watch

    db = _db()
    p, lc = _saved_plan(user_client, db)
    c = _yesterday(db)
    c.close, c.low = lc * 0.5, lc * 0.5
    db.commit()
    investplan_watch.run(db, datetime.now(UTC))
    assert _states(db, p.id) == [("PROVEN WRONG", "sent")] and "PROVEN WRONG on" in sent["calls"][-1]["body"]
    _wipe_plans(db)
    _seed(db)
    db.close()


def test_a_message_that_failed_is_tried_three_times_and_no_answer_is_not_sent_twice(user_client, sent):
    from app.services import investplan_watch

    db = _db()
    p, _ = _saved_plan(user_client, db, due=True)
    sent["answer"] = {"telegram": "failed", "why": "HTTP 500"}
    for _ in range(5):
        investplan_watch.run(db, datetime.now(UTC))
    assert _states(db, p.id) == [("DUE", "failed")] * 3, "three tries, then it stops: the page still shows the state"
    _wipe_plans(db)
    p, _ = _saved_plan(user_client, db, due=True)
    sent["answer"] = {"telegram": "failed", "why": "no answer (ReadTimeout)"}
    for _ in range(3):
        investplan_watch.run(db, datetime.now(UTC))
    assert _states(db, p.id) == [("DUE", "failed")], "no answer may mean it arrived: a second one could be a double"
    _wipe_plans(db)
    p, _ = _saved_plan(user_client, db, due=True)
    sent["answer"] = {"telegram": "skipped", "why": ""}
    for _ in range(3):
        investplan_watch.run(db, datetime.now(UTC))
    assert _states(db, p.id) == [("DUE", "skipped")]
    _wipe_plans(db)
    db.close()


def test_a_plan_reviewed_after_its_review_day_gets_no_due_message(user_client, sent):
    from app.services import investplan_watch

    db = _db()
    p, _ = _saved_plan(user_client, db, due=True)
    assert user_client.post(f"/investment/plan/{p.id}/review", data={"note": "seen"}, follow_redirects=False).status_code == 302
    n0 = len(sent["calls"])
    assert investplan_watch.run(db, datetime.now(UTC))["told"] == 0 and len(sent["calls"]) == n0 and _states(db, p.id) == []
    _wipe_plans(db)
    db.close()


def test_one_unreadable_plan_does_not_stop_the_others(user_client, sent):
    from app.services import investplan_watch
    from investplan.models import IpPlan, IpPlanRevision

    db = _db()
    p, lc = _saved_plan(user_client, db, due=True)
    other = IpPlan(user_id=p.user_id, market="CRYPTO", symbol=SYM, hold_days=30, created_at=p.created_at, review_at=p.review_at, state="OPEN", current_seq=1)
    db.add(other)
    db.flush()
    db.add(IpPlanRevision(plan_id=other.id, seq=1, kind="CREATE", inputs={}, steps={"steps": [{"n": 1}]}, research={}, judgement={}, rules_hash="x", data_grade="GOOD",
                          note="", reason="a row no code of today writes", actor="test", created_at=p.created_at))
    db.commit()
    out = investplan_watch.run(db, datetime.now(UTC))
    assert out["told"] == 1 and out["unreadable"] == 1 and _states(db, p.id) == [("DUE", "sent")]
    _wipe_plans(db)
    db.close()


def test_the_job_runs_at_most_every_half_hour_and_the_sweep_calls_it_on_its_own_session(monkeypatch):
    from pathlib import Path

    from app.services import investplan_watch

    seen = []
    monkeypatch.setattr(investplan_watch, "run", lambda db, now=None: seen.append(1) or {"told": 0})
    monkeypatch.setitem(investplan_watch._last_run, "at", -1e12)
    assert investplan_watch.EVERY_S == 1800
    assert investplan_watch.maybe_run(None) == {"told": 0} and investplan_watch.maybe_run(None) is None and seen == [1]
    src = (Path(__file__).resolve().parents[1] / "app/services/sweeper.py").read_text(encoding="utf-8")
    a = src.index("from app.services.investplan_watch import maybe_run")
    block = src[src.rindex("    try:", 0, a):src.index('log.exception("investment plan watch failed")', a)]
    assert "SessionLocal" in block and ".close()" in block and "except Exception" in block, "its own session, closed, and a fault of it never reaches the sweep"


def test_the_switch_on_the_telegram_page_names_both_messages():
    from pathlib import Path

    t = (Path(__file__).resolve().parents[1] / "app/templates/dash/telegram.html").read_text(encoding="utf-8")
    line = t[t.index("'investment_plan'"):][:300]
    assert "DUE" in line and "TARGET REACHED" in line and "PROVEN WRONG" in line
