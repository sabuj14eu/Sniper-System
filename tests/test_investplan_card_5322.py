"""5.322 — the CARD of a plan (entry, SL, TP, duration) and its message to the user's own Telegram.

His word of 1 Jan 2027: "when he did got confirmation then should make card entry, sl, tp duration time maybe. also send
this invetment entry to Telegram massage sir." What these tests hold:
- the TP is a number of the asset's OWN stored history (the rise reached inside at least half of the independent
  windows), or the user's own price; with fewer than 20 windows it is NOT KNOWN, never a made-up number;
- a saved plan with a target is TARGET REACHED only by a bar that came after it, and a day that both reaches the target
  and closes under the wrong-below price reads PROVEN WRONG (the order inside a day is not known);
- the message is the card, it goes through the platform's own sender to the user's own bot, and what came back is
  written as an append-only row: "sent" is the Bot API's answer, never an assumption.
"""
import re
from datetime import datetime, timedelta, timezone

import pytest

from tests.ip_series import D0, bar, series
from tests.test_investplan_page_5321 import SYM, _content, _db, _last_close, _seed, _wipe_plans

UTC = timezone.utc


# ---------------------------------------------------------------- history: the rise inside a window
def test_a_window_carries_the_highest_rise_inside_it():
    from investplan.history import grid

    bars = series([100.0] * 60)
    bars[25] = bar(bars[25].day, 100.0, high=130.0)
    w = grid(bars, 10)
    assert len(w) >= 5 and all("rise" in x for x in w)
    assert max(x["rise"] for x in w) == pytest.approx(0.30)
    assert sorted(x["rise"] for x in w)[0] == pytest.approx(0.01)           # the default high of the helper: close * 1.01


def test_the_table_names_a_target_from_history_only_with_twenty_windows():
    from investplan.history import reach_share, table

    t = table(series([100.0] * 300), 10)
    assert t["all"]["n"] >= 20 and t["target"]["pct"] == pytest.approx(0.01) and t["target"]["n"] == t["all"]["n"] and t["target"]["share"] == 0.5
    few = table(series([100.0] * 100), 10)
    assert few["all"]["n"] < 20 and few["target"]["pct"] is None and few["target"]["label"] == "LUCK"
    assert reach_share([0.01, 0.02, 0.10, 0.30], 0.10) == 0.5 and reach_share([], 0.1) is None


# ---------------------------------------------------------------- plan: the target block
def test_a_plan_with_a_target_says_what_it_gains_there_and_against_what_loss():
    from investplan.plan import build

    p = build(100, 1000, 5, 3, 80, 0.25, target={"price": 120.0, "source": "YOURS", "reach_share": 0.4, "n": 50, "label": "EARLY"})
    t = p["target"]
    s1 = p["steps"][0]
    assert t["price"] == 120.0 and t["pct_above"] == pytest.approx(20.0) and t["source"] == "YOURS" and t["reach_share"] == 0.4
    assert t["gain_step1"] == pytest.approx(s1["units"] * 20.0)
    assert t["gain_all"] == pytest.approx(sum(s["units"] * (120.0 - s["price"]) for s in p["steps"]))
    assert t["ratio"] == pytest.approx(t["gain_all"] / p["loss_at_wrong"])
    assert build(100, 1000, 5, 3, 80, 0.25)["target"] is None


def test_a_target_at_or_under_the_last_close_makes_no_plan():
    from investplan.plan import PlanError, build

    for bad in (100.0, 90.0, float("nan"), "abc"):
        with pytest.raises(PlanError) as e:
            build(100, 1000, 5, 3, 80, 0.25, target={"price": bad, "source": "YOURS", "reach_share": None, "n": 0, "label": "LUCK"})
        assert "target" in str(e.value).lower()


# ---------------------------------------------------------------- judge: TARGET REACHED
def _steps():
    return [{"n": 1, "price": 100.0, "money": 100.0, "units": 1.0}, {"n": 2, "price": 90.0, "money": 90.0, "units": 1.0}]


def _after(day_offsets_close_high_low):
    return [bar(D0 + timedelta(days=d), c, high=h, low=lo) for d, c, h, lo in day_offsets_close_high_low]


def test_a_later_high_at_the_target_is_target_reached_and_later_bars_do_not_change_it():
    from investplan.judge import judge

    made = datetime(2020, 1, 1, 12, tzinfo=UTC)
    bars = _after([(1, 105, 106, 99), (2, 118, 121, 104), (3, 60, 61, 59)])
    j = judge(_steps(), 80.0, made, D0, False, bars, True, target=120.0)
    assert j["state"] == "TARGET REACHED" and j["target_day"] == D0 + timedelta(days=2) and j["proven_wrong_day"] is None
    assert j["marked_day"] == D0 + timedelta(days=2)
    assert judge(_steps(), 80.0, made, D0, False, bars, True)["state"] == "PROVEN WRONG"          # without a target the old rule stands


def test_a_day_that_reaches_the_target_and_closes_under_the_wrong_price_is_proven_wrong():
    from investplan.judge import judge

    made = datetime(2020, 1, 1, 12, tzinfo=UTC)
    j = judge(_steps(), 80.0, made, D0, False, _after([(1, 70, 125, 69)]), True, target=120.0)
    assert j["state"] == "PROVEN WRONG" and j["target_day"] is None and j["both_on_day"] == D0 + timedelta(days=1)


def test_the_bar_that_was_forming_when_the_plan_was_made_reaches_a_target_by_its_close_only():
    from investplan.judge import judge

    made = datetime(2020, 1, 1, 12, tzinfo=UTC)
    forming = [bar(D0, 110, high=130, low=95)]                       # closes 2 Jan 00:00, after the plan; its high may have come before it
    assert judge(_steps(), 80.0, made, D0, False, forming, True, target=120.0)["state"] == "OPEN"
    assert judge(_steps(), 80.0, made, D0, False, [bar(D0, 121, high=130, low=95)], True, target=120.0)["state"] == "TARGET REACHED"


# ---------------------------------------------------------------- the card
def _plan(target=True):
    from investplan.plan import build

    t = {"price": 120.0, "source": "HISTORY", "reach_share": 0.5, "n": 114, "label": "JUDGEABLE"} if target else None
    return build(100, 1000, 5, 3, 80, 0.25, target=t)


def test_the_card_has_entry_sl_tp_and_duration_and_says_what_each_is():
    from investplan import card

    made = datetime(2027, 1, 1, 15, tzinfo=UTC)
    c = card.build(_plan(), symbol="BTCUSDT", market_words="Crypto (Binance spot)", hold_days=30, made=made, review_at=made + timedelta(days=30), grade="GOOD")
    assert [e["n"] for e in c["entry"]] == [1, 2, 3] and c["sl"]["price"] == 80.0 and c["tp"]["price"] == 120.0 and c["duration"]["days"] == 30
    assert c["duration"]["review_day"] == "2027-01-31"
    t = card.text(c)
    for w in ("BTCUSDT", "ENTRY", "SL", "TP", "DURATION", "30 days", "2027-01-31", "daily CLOSE", "half of 114", "not a forecast", "sends no order"):
        assert w in t, w
    assert "buy now" not in t.lower() and "guarante" not in t.lower() and "will " not in t.lower()


def test_a_card_without_enough_history_says_the_tp_is_not_known():
    from investplan import card

    made = datetime(2027, 1, 1, 15, tzinfo=UTC)
    c = card.build(_plan(target=False), symbol="NEWUSDT", market_words="Crypto (Binance spot)", hold_days=30, made=made, review_at=made + timedelta(days=30), grade="THIN")
    assert c["tp"] is None
    t = card.text(c)
    assert "TP: NOT KNOWN" in t and "THIN" in t


def test_the_message_form_of_the_card_escapes_what_it_carries():
    from investplan import card

    made = datetime(2027, 1, 1, 15, tzinfo=UTC)
    c = card.build(_plan(), symbol="A<B", market_words="x & y", hold_days=30, made=made, review_at=made + timedelta(days=30), grade="GOOD")
    h = card.html(c)
    assert "A&lt;B" in h and "x &amp; y" in h and "A<B" not in h and "<b>" in h


# ---------------------------------------------------------------- the page
def _url(lc, **more):
    q = {"market": "CRYPTO", "symbol": SYM, "hold": "1m", "amount": "1000", "loss_pct": "5", "steps": "3", "wrong_below": str(lc * 0.7)}
    q.update(more)
    return "/investment?" + "&".join(f"{k}={v}" for k, v in q.items())


def test_the_preview_shows_the_card_with_a_target_from_history(user_client):
    db = _db()
    _seed(db)
    lc = _last_close(db)
    db.close()
    t = _content(user_client.get(_url(lc)).text)
    for w in ("THE CARD", "ENTRY", "SL", "TP", "DURATION", "own history: in half of", "not a forecast"):
        assert w in t, w
    assert 'name="target"' in user_client.get(_url(lc)).text


def test_a_typed_target_is_used_and_one_under_the_price_makes_no_plan(user_client):
    db = _db()
    _seed(db)
    lc = _last_close(db)
    db.close()
    t = _content(user_client.get(_url(lc, target=str(lc * 1.5))).text)
    assert "your own target" in t and "THE CARD" in t
    t = _content(user_client.get(_url(lc, target=str(lc * 0.9))).text)
    assert "No plan: The target price must be above the last close" in t and "THE CARD" not in t


def _save(user_client, lc, **more):
    data = {"market": "CRYPTO", "symbol": SYM, "hold": "1m", "amount": "1000", "loss_pct": "5", "steps": "3", "wrong_below": str(lc * 0.7)}
    data.update(more)
    return user_client.post("/investment/plan", data=data, follow_redirects=False)


def test_saving_sends_the_card_and_writes_what_came_back(user_client, monkeypatch):
    from app.models.user import AuditLog
    from app.services import investplan_message
    from investplan.models import IpPlan, IpPlanRevision

    got = {}

    def fake(db, user_id, type, title, body="", telegram_event=None, commit=True, telegram_text=None):
        got.update(user_id=user_id, title=title, body=body, event=telegram_event, text=telegram_text, commit=commit)
        return {"telegram": "sent", "why": ""}

    monkeypatch.setattr(investplan_message, "notify_user", fake)
    db = _db()
    _seed(db)
    _wipe_plans(db)
    lc = _last_close(db)
    before = db.query(AuditLog).filter(AuditLog.action == "investplan.message").count()
    r = _save(user_client, lc)
    assert r.status_code == 302 and re.search(r"[?&]saved=\d+", r.headers["location"])
    db.expire_all()
    p = db.query(IpPlan).filter(IpPlan.symbol == SYM).one()
    revs = db.query(IpPlanRevision).filter(IpPlanRevision.plan_id == p.id).order_by(IpPlanRevision.seq).all()
    assert [(x.seq, x.kind) for x in revs] == [(1, "CREATE"), (2, "SEND")] and p.current_seq == 2
    assert revs[0].steps["target"]["source"] == "HISTORY" and revs[0].steps["target"]["price"] > lc
    assert revs[1].judgement == {"telegram": "sent", "why": ""}
    assert got["event"] == "investment_plan" and SYM in got["title"]
    for w in (SYM, "ENTRY", "SL", "TP", "DURATION"):
        assert w in got["text"] and w in got["body"], w
    assert db.query(AuditLog).filter(AuditLog.action == "investplan.message").count() == before + 1
    t = _content(user_client.get(r.headers["location"]).text)
    assert "is saved" in t and "Telegram: sent" in t and "THE CARD" in t
    _wipe_plans(db)
    db.close()


def test_without_a_verified_bot_the_page_says_not_sent_and_the_plan_is_still_saved(user_client):
    from investplan.models import IpPlan, IpPlanRevision

    db = _db()
    _seed(db)
    _wipe_plans(db)
    lc = _last_close(db)
    r = _save(user_client, lc)
    db.expire_all()
    p = db.query(IpPlan).filter(IpPlan.symbol == SYM).one()
    send = db.query(IpPlanRevision).filter(IpPlanRevision.plan_id == p.id, IpPlanRevision.kind == "SEND").one()
    assert send.judgement["telegram"] == "skipped" and "no verified bot" in send.judgement["why"]
    t = _content(user_client.get(r.headers["location"]).text)
    assert "is saved" in t and "Telegram: NOT sent" in t and "Telegram: sent" not in t
    _wipe_plans(db)
    db.close()


def test_a_sender_that_raises_does_not_lose_the_plan(user_client, monkeypatch):
    from app.services import investplan_message
    from investplan.models import IpPlan, IpPlanRevision

    def boom(*a, **k):
        raise RuntimeError("the sender broke")

    monkeypatch.setattr(investplan_message, "notify_user", boom)
    db = _db()
    _seed(db)
    _wipe_plans(db)
    r = _save(user_client, _last_close(db))
    assert r.status_code == 302 and "saved=" in r.headers["location"]
    db.expire_all()
    p = db.query(IpPlan).filter(IpPlan.symbol == SYM).one()
    send = db.query(IpPlanRevision).filter(IpPlanRevision.plan_id == p.id, IpPlanRevision.kind == "SEND").one()
    assert send.judgement["telegram"] == "failed" and "RuntimeError" in send.judgement["why"]
    _wipe_plans(db)
    db.close()


def test_the_card_can_be_sent_again_and_only_by_its_owner(user_client, admin_client):
    from investplan.models import IpPlan, IpPlanRevision

    db = _db()
    _seed(db)
    _wipe_plans(db)
    _save(user_client, _last_close(db))
    db.expire_all()
    p = db.query(IpPlan).filter(IpPlan.symbol == SYM).one()
    assert admin_client.post(f"/investment/plan/{p.id}/send", follow_redirects=False).status_code == 404
    r = user_client.post(f"/investment/plan/{p.id}/send", follow_redirects=False)
    assert r.status_code == 302 and f"sent={p.id}" in r.headers["location"]
    db.expire_all()
    kinds = [x.kind for x in db.query(IpPlanRevision).filter(IpPlanRevision.plan_id == p.id).order_by(IpPlanRevision.seq).all()]
    assert kinds == ["CREATE", "SEND", "SEND"]
    _wipe_plans(db)
    db.close()


def test_a_saved_plan_whose_target_was_reached_after_it_was_made_says_so(user_client):
    from cryptohunter.models import ChCandle
    from investplan.models import IpPlan

    db = _db()
    _seed(db)
    _wipe_plans(db)
    lc = _last_close(db)
    _save(user_client, lc, target=str(lc * 1.03))
    db.expire_all()
    p = db.query(IpPlan).filter(IpPlan.symbol == SYM).one()
    t = _content(user_client.get("/investment").text)
    assert "TARGET REACHED" not in t                                           # no bar has closed since it was made
    made = (datetime.now(UTC) - timedelta(days=3)).replace(hour=12, minute=0, second=0, microsecond=0)
    p.created_at, p.review_at = made, made + timedelta(days=30)
    y = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=1)       # yesterday's candle: opened after the plan
    c = db.query(ChCandle).filter(ChCandle.symbol == SYM, ChCandle.tf == "1d", ChCandle.open_time == y).one()
    c.high = lc * 1.10
    db.commit()
    t = _content(user_client.get("/investment").text)
    assert "TARGET REACHED" in t and f"on {y.date()}" in t
    _wipe_plans(db)
    _seed(db)
    db.close()


def test_the_user_can_switch_this_message_off_like_any_other():
    from app.models.platform import TELEGRAM_EVENTS
    from pathlib import Path

    assert "investment_plan" in TELEGRAM_EVENTS
    assert "'investment_plan'" in (Path(__file__).resolve().parents[1] / "app/templates/dash/telegram.html").read_text(encoding="utf-8")


def test_the_rules_carry_the_target_rule_and_a_new_version():
    from investplan.rules import RULES, RULES_VERSION

    assert RULES["target_reach_share"] == 0.5 and RULES_VERSION == "ip-v2" and RULES["version"] == "ip-v2"
