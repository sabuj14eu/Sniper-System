"""5.321 — the Investment Plan page: the gate decides first, the plan is the user's own numbers, a saved plan is
append-only and his own, and the page never says what it cannot know."""
import re
from datetime import datetime, timedelta, timezone

UTC = timezone.utc
SYM = "IPTGUSDT"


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
    for w in ("DATA QUALITY", "GOOD", "WHERE THE PRICE STANDS", "WHAT HISTORY DID OVER 30 DAYS", "independent windows", "EARLY", "YOUR PLAN", "rules ip-v1"):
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
    assert "Step 1" in t and "Step 3" in t and "50.00" in t and "ASSUMED" in t and "kept in cash" in t and "a gap can make the loss larger" in t
    assert "Σ units" in t


def test_saving_writes_one_plan_one_revision_and_one_audit_row(user_client):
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
    assert r.status_code == 302 and "Plan+" in r.headers["location"] and "Nothing" not in r.headers["location"]
    db.expire_all()
    p = db.query(IpPlan).filter(IpPlan.symbol == SYM).one()
    rev = db.query(IpPlanRevision).filter(IpPlanRevision.plan_id == p.id).one()
    assert p.market == "CRYPTO" and p.hold_days == 30 and p.state == "OPEN" and p.current_seq == 1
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
    assert r.status_code == 302 and "NOT+USABLE" in r.headers["location"] and "Nothing+saved" in r.headers["location"]
    _seed(db)
    r = user_client.post("/investment/plan", data={"market": "CRYPTO", "symbol": SYM, "hold": "1m", "amount": "-4", "loss_pct": "5", "steps": "1",
                                                    "wrong_below": "1"}, follow_redirects=False)
    assert r.status_code == 302 and "Nothing+saved" in r.headers["location"]
    r = user_client.post("/investment/plan", data={"market": "CRYPTO", "symbol": SYM, "hold": "custom", "days": "9999", "amount": "10", "loss_pct": "5", "steps": "1",
                                                    "wrong_below": "1"}, follow_redirects=False)
    assert r.status_code == 302 and "Nothing+saved" in r.headers["location"]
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
    assert [x.kind for x in revs] == ["CREATE", "REVIEW"] and revs[1].judgement["steps_total"] == 2 and revs[1].note == "looked at it"
    assert revs[0].steps == db.query(IpPlanRevision).get(revs[0].id).steps            # the first revision is untouched
    assert db.query(IpPlan).get(p.id).state == "REVIEWED" and db.query(IpPlan).get(p.id).current_seq == 2
    assert SYM not in _content(admin_client.get("/investment").text)                   # a user sees only his own plans
    _wipe_plans(db)
    db.close()


def test_the_menu_and_the_crypto_page_link_to_it(user_client):
    assert 'href="/investment"' in user_client.get("/investment").text
    assert 'href="/investment"' in user_client.get("/crypto-hunter/investment").text
