"""5.321 — the Investment Plan page: the gate decides first, the plan is the user's own numbers, a saved plan is
append-only and his own, and the page never says what it cannot know."""
import re
from datetime import datetime, timedelta, timezone

import pytest

UTC = timezone.utc
SYM = "IPTGUSDT"


@pytest.fixture(autouse=True)
def _no_message_leaves_a_test(monkeypatch):
    """Since 5.322 saving a plan sends its card. No test may reach the Bot API, whatever bot an earlier test left with the
    demo user: here the Bot API "answers" False, and a test that wants another answer sets its own."""
    from app.services import notify

    monkeypatch.setattr(notify, "send_telegram", lambda *a, **k: False)


def _db():
    from app.database import SessionLocal

    return SessionLocal()


def _seed(db, symbol=SYM, n=1200, qv=9e8):
    """n closed daily Binance candles ending yesterday (UTC): a slow rise with a wave, so windows differ."""
    import math

    from cryptohunter.models import ChCandle

    db.query(ChCandle).filter(ChCandle.symbol == symbol).delete(synchronize_session=False)
    today = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
    for i in range(n):
        o = today - timedelta(days=n - i)
        c = 100.0 * (1 + 0.0004 * i) * (1 + 0.15 * math.sin(i / 37.0))
        db.add(ChCandle(symbol=symbol, tf="1d", open_time=o, close_time=o + timedelta(days=1) - timedelta(milliseconds=1), open=c, high=c * 1.02, low=c * 0.98,
                        close=c, volume=10.0, quote_volume=qv, source="binance"))
    db.commit()


def _wipe_plans(db):
    from investplan.models import IpPlan, IpPlanRevision

    ids = [p.id for p in db.query(IpPlan).filter(IpPlan.symbol.like("IPT%")).all()]
    if ids:
        db.query(IpPlanRevision).filter(IpPlanRevision.plan_id.in_(ids)).delete(synchronize_session=False)
        db.query(IpPlan).filter(IpPlan.id.in_(ids)).delete(synchronize_session=False)
    db.commit()


def _content(text: str) -> str:
    """The page's own block, tags removed: what the user reads."""
    a, b = text.index('<div id="investplan"'), text.index("<!-- /investplan -->")
    return re.sub(r"<[^>]+>", " ", text[a:b])


def _last_close(db):
    from investplan.adapters import load

    return load(db, "CRYPTO", SYM, datetime.now(UTC)).bars[-1].close


def test_logged_out_is_sent_to_login(client):
    from app.main import app
    from fastapi.testclient import TestClient

    r = TestClient(app).get("/investment", follow_redirects=False)
    assert r.status_code in (302, 303, 307) and "/login" in r.headers["location"]


def test_the_empty_page_offers_three_sources_and_every_holding_time(user_client):
    r = user_client.get("/investment")
    assert r.status_code == 200
    t = _content(r.text)
    for w in ("Crypto (Binance spot)", "US stocks", "MT5 (IC Markets EU)", "1 week", "1 month", "3 months", "6 months", "1 year", "research support"):
        assert w in t, w
    assert "sends no order" in t


def test_an_asset_with_no_bars_stops_at_the_gate(user_client):
    r = user_client.get("/investment?market=CRYPTO&symbol=IPTNOPE&hold=1m")
    t = _content(r.text)
    assert r.status_code == 200 and "NOT USABLE" in t and "no stored daily bars" in t
    assert 'name="amount"' not in r.text and "WHAT HISTORY DID" not in t


def test_a_good_asset_shows_the_gate_the_position_the_table_and_the_plan_form(user_client):
    db = _db()
    _seed(db)
    db.close()
    r = user_client.get(f"/investment?market=CRYPTO&symbol={SYM}&hold=1m")
    t = _content(r.text)
    assert r.status_code == 200
    for w in ("DATA QUALITY", "GOOD", "WHERE THE PRICE STANDS", "WHAT HISTORY DID OVER 30 DAYS", "independent windows", "EARLY", "YOUR PLAN", "rules ip-v2"):
        assert w in t, w
    assert 'name="amount"' in r.text and 'name="wrong_below"' in r.text
    assert "CANNOT SEPARATE" in t or "DIFFERENT" in t


def test_the_page_never_says_what_no_code_can_know(user_client):
    db = _db()
    _seed(db)
    lc = _last_close(db)
    db.close()
    pages = [user_client.get("/investment").text, user_client.get(f"/investment?market=CRYPTO&symbol={SYM}&hold=1w").text,
             user_client.get(f"/investment?market=CRYPTO&symbol={SYM}&hold=1m&amount=1000&loss_pct=5&steps=3&wrong_below={lc * 0.7}").text,
             user_client.get("/investment?market=STOCK&symbol=IPTNOPE&hold=custom&days=45").text]
    for p in pages:
        t = _content(p).lower()
        for banned in (r"\btop\b", r"\bbottom\b", r"\bbuy now\b", r"\bsell now\b", r"\bedge\b", r"\bwill rise\b", r"\bsignal\b"):
            assert not re.search(banned, t), banned


def test_a_thin_asset_says_thin_and_a_custom_holding_time_is_used(user_client):
    db = _db()
    _seed(db, "IPTTUSDT", n=500)
    db.close()
    t = _content(user_client.get("/investment?market=CRYPTO&symbol=IPTTUSDT&hold=custom&days=45").text)
    assert "THIN" in t and "WHAT HISTORY DID OVER 45 DAYS" in t and "LUCK" in t
    bad = _content(user_client.get("/investment?market=CRYPTO&symbol=IPTTUSDT&hold=custom&days=3").text)
    assert "5 to 730" in bad and "WHAT HISTORY DID" not in bad


def test_a_preview_with_numbers_that_cannot_make_a_plan_shows_the_sentence_and_saves_nothing(user_client):
    from investplan.models import IpPlan

    db = _db()
    _seed(db)
    _wipe_plans(db)
    lc = _last_close(db)
    t = _content(user_client.get(f"/investment?market=CRYPTO&symbol={SYM}&hold=1m&amount=abc&loss_pct=5&steps=3&wrong_below={lc * 0.7}").text)
    assert "The amount is not a number" in t
    t = _content(user_client.get(f"/investment?market=CRYPTO&symbol={SYM}&hold=1m&amount=1000&loss_pct=5&steps=3&wrong_below={lc * 1.2}").text)
    assert "must be below the last close" in t
    assert db.query(IpPlan).filter(IpPlan.symbol == SYM).count() == 0
    db.close()


def test_a_preview_prints_the_steps_and_the_loss_with_its_formula(user_client):
    db = _db()
    _seed(db)
    lc = _last_close(db)
    db.close()
    t = _content(user_client.get(f"/investment?market=CRYPTO&symbol={SYM}&hold=1m&amount=1000&loss_pct=5&steps=3&wrong_below={lc * 0.7}").text)
    assert "Step 1" in t and "Step 3" in t and "50.00" in t and "ASSUMED" in t and "kept in cash" in t and "a gap makes it larger still" in t
    assert "Σ units" in t


def test_saving_writes_one_plan_its_first_revision_and_one_audit_row(user_client):
    """Since 5.322 a second, append-only row says what came back when the card was sent (tests/test_investplan_card_5322.py)."""
    from app.models.user import AuditLog
    from investplan.models import IpPlan, IpPlanRevision
    from investplan.rules import RULES_HASH

    db = _db()
    _seed(db)
    _wipe_plans(db)
    lc = _last_close(db)
    before = db.query(AuditLog).filter(AuditLog.action == "investplan.create").count()
    r = user_client.post("/investment/plan", data={"market": "CRYPTO", "symbol": SYM, "hold": "1m", "amount": "1000", "loss_pct": "5", "steps": "3",
                                                    "wrong_below": str(lc * 0.7), "note": "my first plan"}, follow_redirects=False)
    assert r.status_code == 302 and re.search(r"[?&]saved=\d+", r.headers["location"]) and "err=" not in r.headers["location"]
    db.expire_all()
    p = db.query(IpPlan).filter(IpPlan.symbol == SYM).one()
    rev = db.query(IpPlanRevision).filter(IpPlanRevision.plan_id == p.id, IpPlanRevision.kind == "CREATE").one()
    assert p.market == "CRYPTO" and p.hold_days == 30 and p.state == "OPEN" and p.current_seq == 2          # 1 the plan, 2 the message row
    assert (p.review_at.replace(tzinfo=None) - p.created_at.replace(tzinfo=None)).days == 30
    assert rev.kind == "CREATE" and rev.seq == 1 and rev.rules_hash == RULES_HASH and rev.data_grade == "GOOD" and rev.note == "my first plan"
    assert len(rev.steps["steps"]) == 3 and rev.inputs["amount"] == 1000.0 and rev.research["quality"]["grade"] == "GOOD"
    assert rev.research["table"]["all"]["n"] > 0 and rev.actor.startswith("user:")
    assert db.query(AuditLog).filter(AuditLog.action == "investplan.create").count() == before + 1
    t = _content(user_client.get("/investment").text)
    assert SYM in t and "YOUR SAVED PLANS" in t and "1 of 3" in t and "OPEN" in t
    db.close()


def test_nothing_is_saved_on_data_that_did_not_pass_or_on_bad_numbers(user_client):
    from investplan.models import IpPlan

    db = _db()
    _wipe_plans(db)
    r = user_client.post("/investment/plan", data={"market": "CRYPTO", "symbol": "IPTNOPE", "hold": "1m", "amount": "1000", "loss_pct": "5", "steps": "1",
                                                    "wrong_below": "1"}, follow_redirects=False)
    assert r.status_code == 302 and "NOT+USABLE" in r.headers["location"] and "err=" in r.headers["location"] and "saved=" not in r.headers["location"]
    _seed(db)
    r = user_client.post("/investment/plan", data={"market": "CRYPTO", "symbol": SYM, "hold": "1m", "amount": "-4", "loss_pct": "5", "steps": "1",
                                                    "wrong_below": "1"}, follow_redirects=False)
    assert r.status_code == 302 and "err=" in r.headers["location"] and "saved=" not in r.headers["location"]
    r = user_client.post("/investment/plan", data={"market": "CRYPTO", "symbol": SYM, "hold": "custom", "days": "9999", "amount": "10", "loss_pct": "5", "steps": "1",
                                                    "wrong_below": "1"}, follow_redirects=False)
    assert r.status_code == 302 and "err=" in r.headers["location"] and "saved=" not in r.headers["location"]
    assert db.query(IpPlan).filter(IpPlan.symbol.like("IPT%")).count() == 0
    db.close()


def test_a_review_is_a_new_revision_and_another_user_gets_404(user_client, admin_client):
    from investplan.models import IpPlan, IpPlanRevision

    db = _db()
    _seed(db)
    _wipe_plans(db)
    lc = _last_close(db)
    user_client.post("/investment/plan", data={"market": "CRYPTO", "symbol": SYM, "hold": "1w", "amount": "500", "loss_pct": "2", "steps": "2",
                                                "wrong_below": str(lc * 0.8)}, follow_redirects=False)
    p = db.query(IpPlan).filter(IpPlan.symbol == SYM).one()
    assert admin_client.post(f"/investment/plan/{p.id}/review", data={"note": "not mine"}, follow_redirects=False).status_code == 404
    assert user_client.post("/investment/plan/99999999/review", data={}, follow_redirects=False).status_code == 404
    r = user_client.post(f"/investment/plan/{p.id}/review", data={"note": "looked at it"}, follow_redirects=False)
    assert r.status_code == 302
    db.expire_all()
    revs = db.query(IpPlanRevision).filter(IpPlanRevision.plan_id == p.id).order_by(IpPlanRevision.seq).all()
    assert [x.kind for x in revs] == ["CREATE", "SEND", "REVIEW"] and revs[2].judgement["steps_total"] == 2 and revs[2].note == "looked at it"
    assert revs[0].steps == db.query(IpPlanRevision).get(revs[0].id).steps            # the first revision is untouched
    assert db.query(IpPlan).get(p.id).state == "REVIEWED" and db.query(IpPlan).get(p.id).current_seq == 3
    assert SYM not in _content(admin_client.get("/investment").text)                   # a user sees only his own plans
    _wipe_plans(db)
    db.close()


def test_the_menu_and_the_crypto_page_link_to_it(user_client):
    assert 'href="/investment"' in user_client.get("/investment").text
    assert 'href="/investment"' in user_client.get("/crypto-hunter/investment").text


def _make_plan(user_client, db, wrong_mult=0.7, steps="3"):
    from investplan.models import IpPlan

    _seed(db)
    _wipe_plans(db)
    lc = _last_close(db)
    r = user_client.post("/investment/plan", data={"market": "CRYPTO", "symbol": SYM, "hold": "1m", "amount": "1000", "loss_pct": "5", "steps": steps,
                                                    "wrong_below": str(lc * wrong_mult)}, follow_redirects=False)
    db.expire_all()
    return db.query(IpPlan).filter(IpPlan.symbol == SYM).one(), r.headers["location"]


def test_the_page_says_saved_only_for_a_plan_that_is_in_the_database(user_client, admin_client):
    """Review of 1 Jan: the green line came from the address, so `?msg=Plan 99 saved` showed with nothing saved."""
    db = _db()
    p, where = _make_plan(user_client, db)
    assert f"Plan {p.id} is saved" in _content(user_client.get(where).text)
    assert "is saved" not in _content(user_client.get("/investment?saved=99999999").text)
    assert "is saved" not in _content(admin_client.get(f"/investment?saved={p.id}").text)        # another user's plan: not his to be told about
    assert "saved" not in _content(user_client.get("/investment?msg=Plan+99+saved+(append-only)").text).replace("YOUR SAVED PLANS", "").replace("No saved plan", "").lower().split("5 ·")[0]
    t = _content(user_client.get("/investment?err=The+amount+is+not+a+number").text)
    assert "Nothing saved: The amount is not a number" in t
    _wipe_plans(db)
    db.close()


def test_a_plan_is_not_judged_on_bars_from_before_it_was_made(user_client):
    """F1: the plan is sized on the last stored close. However old that bar is, a bar that closed before the plan was made
    cannot reach a step or prove it wrong."""
    from investplan.models import IpPlan, IpPlanRevision

    db = _db()
    p, _ = _make_plan(user_client, db)
    rev = db.query(IpPlanRevision).filter(IpPlanRevision.plan_id == p.id, IpPlanRevision.kind == "CREATE").one()
    research = dict(rev.research)
    research["position"] = dict(research["position"], last_day=(datetime.now(UTC) - timedelta(days=40)).date().isoformat())    # as if sized on a 40-day-old bar
    steps = dict(rev.steps, wrong_below=rev.steps["last_close"] * 5)                                                          # every stored close is under this
    rev.research, rev.steps = research, steps
    db.commit()
    t = _content(user_client.get("/investment").text)
    assert "PROVEN WRONG" not in t and "steps reached 1 of 3" in t and "nothing to judge yet" in t
    # moved back two days and a half: the bar that was forming then counts by its close, the one after it in full
    made = (datetime.now(UTC) - timedelta(days=2)).replace(hour=12, minute=0, second=0, microsecond=0)
    plan = db.query(IpPlan).get(p.id)
    plan.created_at, plan.review_at = made, made + timedelta(days=30)
    db.commit()
    t = _content(user_client.get("/investment").text)
    assert "PROVEN WRONG" in t and f"came on {made.date()}" in t and f"at the close of {made.date()}" in t
    _wipe_plans(db)
    db.close()


def test_a_plan_past_its_review_day_is_due_and_a_plan_without_fresh_bars_is_not_open(user_client):
    from cryptohunter.models import ChCandle
    from investplan.models import IpPlan

    db = _db()
    p, _ = _make_plan(user_client, db)
    plan = db.query(IpPlan).get(p.id)
    plan.created_at, plan.review_at = datetime.now(UTC) - timedelta(days=31, hours=1), datetime.now(UTC) - timedelta(hours=1)
    db.commit()
    assert "DUE" in _content(user_client.get("/investment").text)
    plan.created_at, plan.review_at = datetime.now(UTC) - timedelta(hours=1), datetime.now(UTC) + timedelta(days=30)
    cut = datetime.now(UTC) - timedelta(days=6)
    db.query(ChCandle).filter(ChCandle.symbol == SYM, ChCandle.open_time >= cut).delete(synchronize_session=False)      # the feed stopped 5 days ago
    db.commit()
    t = _content(user_client.get("/investment").text)
    assert "NOT KNOWN SINCE" in t and "NOT KNOWN" in t.split("steps reached")[0].split(SYM)[-1] and " OPEN " not in t.split("steps reached")[0].split(SYM)[-1]
    _wipe_plans(db)
    db.close()


def test_one_saved_plan_that_cannot_be_read_does_not_take_the_page_down(user_client):
    from investplan.models import IpPlanRevision

    db = _db()
    p, _ = _make_plan(user_client, db)
    rev = db.query(IpPlanRevision).filter(IpPlanRevision.plan_id == p.id, IpPlanRevision.kind == "CREATE").one()
    rev.steps = {"steps": [{"n": 1}]}                                    # a row no code of today writes
    db.commit()
    r = user_client.get("/investment")
    assert r.status_code == 200 and "cannot be judged" in _content(r.text) and SYM in _content(r.text)
    assert user_client.post(f"/investment/plan/{p.id}/review", data={"note": "x"}, follow_redirects=False).status_code == 302
    _wipe_plans(db)
    db.close()


def test_the_page_says_what_its_numbers_are_and_are_not(user_client):
    db = _db()
    _seed(db)
    lc = _last_close(db)
    db.close()
    t = _content(user_client.get(f"/investment?market=CRYPTO&symbol={SYM}&hold=1m&amount=1000&loss_pct=5&steps=3&wrong_below={lc * 0.7}").text)
    assert "at most 30 calendar days" in t                                            # the windows, as they are built
    assert "about 1 table in 20 reads DIFFERENT by chance" in t                       # trying many assets and holding times finds those
    assert "any stretch of 30 days" in t and "looked for from every start day" in t   # F4: not the grid's own worst fall
    assert "first 400" not in t and "asset(s) of this source have stored daily bars" in t
