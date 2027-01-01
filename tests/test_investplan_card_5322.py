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
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone

import pytest

from tests.ip_series import D0, bar, series
from tests.test_investplan_page_5321 import SYM, _content, _db, _last_close, _seed, _wipe_plans

UTC = timezone.utc



@pytest.fixture(autouse=True)
def _no_message_leaves_a_test(monkeypatch):
    """Since 5.322 saving a plan sends its card. No test may reach the Bot API, whatever bot an earlier test left with the
    demo user: here the Bot API "answers" False, and a test that wants another answer sets its own."""
    from app.services import notify

    monkeypatch.setattr(notify, "send_telegram", lambda *a, **k: False)


@contextmanager
def _bot_of_the_demo_user(db, verified: bool, events=None):
    """Give the demo user a verified stand-in bot (or none) for one test, and put back what was there before."""
    from app.models.platform import NotificationPrefs, TelegramSettings
    from app.models.user import User
    from app.security import encrypt_secret

    me = db.query(User).filter(User.phone == "+10000000001").one()
    row = db.query(TelegramSettings).filter(TelegramSettings.user_id == me.id).first()
    prefs = db.query(NotificationPrefs).filter(NotificationPrefs.user_id == me.id).first()
    kept = None if row is None else (row.bot_token_enc, row.chat_id, row.events, row.verified)
    kept_prefs = None if prefs is None else prefs.telegram_enabled
    if row is None:
        row = TelegramSettings(user_id=me.id)
        db.add(row)
    row.bot_token_enc, row.chat_id, row.events, row.verified = (encrypt_secret("1:stand-in"), "4242", dict(events or {}), True) if verified else ("", "", {}, False)
    if prefs is not None:
        prefs.telegram_enabled = True
    db.commit()
    try:
        yield row
    finally:
        db.rollback()
        db.expire_all()
        row = db.query(TelegramSettings).filter(TelegramSettings.user_id == me.id).first()
        if kept is None:
            db.delete(row)
        else:
            row.bot_token_enc, row.chat_id, row.events, row.verified = kept
        if kept_prefs is not None:
            db.query(NotificationPrefs).filter(NotificationPrefs.user_id == me.id).first().telegram_enabled = kept_prefs
        db.commit()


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

    for bad in (100.0, 90.0, float("nan"), "abc", 1e308, 100.0 * 1001):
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
    for w in ("BTCUSDT", "ENTRY", "SL", "TP", "DURATION", "30 days", "2027-01-31", "daily CLOSE", "in 57 of 114", "the close the plan was sized on", "not a forecast", "sends no order"):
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
    assert "asset's own history" in h and "&#x27;" not in h, "an apostrophe needs no entity in a Telegram message"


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
    for w in ("THE CARD", "ENTRY", "SL", "TP", "DURATION", "own history: in ", "independent windows of 30 days the price rose at least this far", "not a forecast"):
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


def _age_the_last_send(db, plan_id, minutes=5):
    from investplan.models import IpPlanRevision

    row = db.query(IpPlanRevision).filter(IpPlanRevision.plan_id == plan_id, IpPlanRevision.kind == "SEND").order_by(IpPlanRevision.seq.desc()).first()
    row.created_at = row.created_at - timedelta(minutes=minutes)
    db.commit()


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
    assert got["user_id"] == p.user_id and got["commit"] is False, "the card goes to the plan's owner, and the sender commits nothing by itself"
    assert "rises" not in revs[0].research and "rises" not in revs[0].research["table"]["target"], "the list of rises is not saved with the plan"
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
    with _bot_of_the_demo_user(db, verified=False):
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
    assert r.status_code == 302 and "sent=" not in r.headers["location"] and "less+than+a+minute" in r.headers["location"]     # a double click sends nothing
    _age_the_last_send(db, p.id)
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

    assert RULES["target_reach_share"] == 0.5 and RULES_VERSION == "ip-v4" and RULES["version"] == "ip-v4"     # ip-v2 when this was written; ip-v3 since 5.323


# ---------------------------------------------------------------- after the independent review (1 Jan 2027)
def test_the_history_target_is_a_rise_that_at_least_half_of_the_windows_really_reached():
    from investplan.history import reach_share, target

    for n in (20, 21, 57, 114):
        rises = [i / 100 for i in range(1, n + 1)]
        t = target([{"rise": x} for x in reversed(rises)])
        assert t["pct"] in rises, "the target is a rise that happened, not a value between two"
        assert t["reached"] == sum(1 for x in rises if x >= t["pct"]) and t["reached"] * 2 >= n and (t["reached"] - 1) * 2 < n, (n, t["reached"])
        assert reach_share(t["rises"], t["pct"]) == t["reached"] / n


def test_a_history_that_did_not_rise_gives_no_target_and_says_why():
    from investplan.history import target

    for rises in ([0.0] * 30, [-0.01] * 15 + [0.0] * 10 + [0.2] * 5):
        t = target([{"rise": x} for x in rises])
        assert t["pct"] is None and "did not rise" in t["why"] and t["label"] == "EARLY"
    assert "fewer than 20" in target([{"rise": 0.1}] * 5)["why"]


def _card(plan, **kw):
    from investplan import card

    made = datetime(2027, 1, 1, 15, tzinfo=UTC)
    return card.build(plan, symbol="BTCUSDT", market_words="Crypto (Binance spot)", hold_days=30, made=made, review_at=made + timedelta(days=30), grade="GOOD", **kw)


def test_the_card_says_why_there_is_no_target_and_never_one_reason_for_another():
    from investplan import card

    flat = dict(_plan(target=False), target_why="in at least half of the 39 independent windows the price did not rise above its starting close")
    assert "did not rise above its starting close" in card.text(_card(flat)) and "fewer than 20" not in card.text(_card(flat))
    old = {k: v for k, v in _plan(target=False).items() if k != "target"}                 # a plan saved under 5.321 has no such key
    t = card.text(_card(old))
    assert "TP: none" in t and "saved before" in t and "NOT KNOWN" not in t and "fewer than 20" not in t


def test_a_typed_target_with_too_few_windows_gets_no_percentage():
    from investplan import card
    from investplan.plan import build

    p = build(100, 1000, 5, 3, 80, 0.25, target={"price": 120.0, "source": "YOURS", "reach_share": 2 / 3, "n": 3, "label": "LUCK"})
    t = card.text(_card(p))
    assert "too few" in t and "67 %" not in t and "2 of 3" not in t
    p = build(100, 1000, 5, 3, 80, 0.25, target={"price": 120.0, "source": "YOURS", "reach_share": 10 / 38, "n": 38, "label": "EARLY"})
    assert "10 of 38" in card.text(_card(p))


def test_a_card_sent_again_says_when_and_what_the_plan_reads_today(user_client, monkeypatch):
    from app.services import investplan_message
    from investplan.models import IpPlan

    seen = []

    def fake(db, user_id, type, title, body="", telegram_event=None, commit=True, telegram_text=None):
        seen.append((body, telegram_text))
        return {"telegram": "sent", "why": ""}

    monkeypatch.setattr(investplan_message, "notify_user", fake)
    db = _db()
    _seed(db)
    _wipe_plans(db)
    _save(user_client, _last_close(db))
    db.expire_all()
    p = db.query(IpPlan).filter(IpPlan.symbol == SYM).one()
    assert "sent again" not in seen[0][0] and "state today" not in seen[0][0]
    _age_the_last_send(db, p.id)
    user_client.post(f"/investment/plan/{p.id}/send", follow_redirects=False)
    assert len(seen) == 2
    for form in seen[1]:
        assert "sent again" in form and "state today: OPEN" in form, form[-300:]
    _wipe_plans(db)
    db.close()


def test_no_answer_from_the_bot_api_is_not_called_not_sent(user_client, monkeypatch):
    from app.services import investplan_message

    monkeypatch.setattr(investplan_message, "notify_user", lambda *a, **k: {"telegram": "failed", "why": "no answer (ReadTimeout)"})
    db = _db()
    _seed(db)
    _wipe_plans(db)
    r = _save(user_client, _last_close(db))
    t = _content(user_client.get(r.headers["location"]).text)
    assert "is saved" in t and "NOT CONFIRMED" in t and "it may have arrived" in t and "Telegram: NOT sent" not in t and "Telegram: sent" not in t
    _wipe_plans(db)
    db.close()


def test_a_fault_while_recording_the_message_still_leaves_a_saved_plan_and_says_so(user_client, monkeypatch):
    from app.routers import investment
    from investplan.models import IpPlan, IpPlanRevision

    def boom(*a, **k):
        raise RuntimeError("the database went away")

    monkeypatch.setattr(investment, "_send", boom)
    db = _db()
    _seed(db)
    _wipe_plans(db)
    r = _save(user_client, _last_close(db))
    assert r.status_code == 302 and "saved=" in r.headers["location"]
    db.expire_all()
    p = db.query(IpPlan).filter(IpPlan.symbol == SYM).one()
    assert [x.kind for x in db.query(IpPlanRevision).filter(IpPlanRevision.plan_id == p.id).all()] == ["CREATE"]
    t = _content(user_client.get(r.headers["location"]).text)
    assert "is saved" in t and "nothing is recorded" in t and "Telegram: sent" not in t
    _wipe_plans(db)
    db.close()


def test_with_a_verified_bot_the_escaped_card_leaves_and_the_switch_stops_it(user_client, monkeypatch):
    from app.services import notify
    from investplan.models import IpPlan, IpPlanRevision

    left = []

    def fake_send(token, chat_id, text, *a, **k):
        left.append((chat_id, text))
        return True

    monkeypatch.setattr(notify, "send_telegram", fake_send)
    db = _db()
    _seed(db)
    _wipe_plans(db)
    lc = _last_close(db)
    with _bot_of_the_demo_user(db, verified=True) as tg:
        r = _save(user_client, lc)
        db.expire_all()
        p = db.query(IpPlan).filter(IpPlan.symbol == SYM).one()
        send = db.query(IpPlanRevision).filter(IpPlanRevision.plan_id == p.id, IpPlanRevision.kind == "SEND").one()
        assert send.judgement == {"telegram": "sent", "why": ""}
        assert len(left) == 1 and left[0][0] == "4242" and "<b>ENTRY</b>" in left[0][1] and "<b>SL</b>" in left[0][1] and SYM in left[0][1]
        assert "Telegram: sent" in _content(user_client.get(r.headers["location"]).text)
        tg.events = {"investment_plan": False}
        db.commit()
        _wipe_plans(db)
        _save(user_client, lc)
        db.expire_all()
        p = db.query(IpPlan).filter(IpPlan.symbol == SYM).one()
        send = db.query(IpPlanRevision).filter(IpPlanRevision.plan_id == p.id, IpPlanRevision.kind == "SEND").one()
        assert send.judgement["telegram"] == "skipped" and len(left) == 1, "switched off on the Telegram page: nothing leaves"
    _wipe_plans(db)
    db.close()


def test_the_sending_never_runs_on_the_event_loop_of_the_web_worker():
    """The Bot API call is a blocking HTTP call of up to tens of seconds; inside an `async def` it would stop every other
    request of that worker. Both handlers hand `_send` to the thread pool."""
    from pathlib import Path

    src = (Path(__file__).resolve().parents[1] / "app/routers/investment.py").read_text(encoding="utf-8")
    assert src.count("await run_in_threadpool(_send, ") == 2
    assert re.findall(r"(?<!def )(?<!threadpool\()\b_send\(", src) == [], "a direct call of _send in the router"
