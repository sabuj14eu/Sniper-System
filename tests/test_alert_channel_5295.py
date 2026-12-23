"""v5.295 — while no admin has a Telegram bot of their own, a RED watcher is told on the channel the server already
holds in its environment (Shyam, 23 Dec 2026, after 5.294 read "NOBODY TOLD (no recipient)" on the box: "you can
take telegram env and can read automatic").

What is held here:
  1. where the channel comes from: its own two names, else Stock Hunter's, never half a pair, never when switched off
  2. a RED watcher, its reminder and its recovery reach that chat; an admin's own bot still comes first, alone
  3. the box's own case: two alerts already open and told to nobody are told once when the channel is found
  4. the layer's own watcher says which channel it uses, and RED when there is none
  5. a channel that refuses: bounded retries, FAILED, one e-mail to the admins
  6. the page and the test button
  7. the token and the chat id appear nowhere: not in a detail, a log line, an error, the page, the state row

Telegram is the recorder of `tests/test_watcher_alerts_5294.py`; nothing here reaches a network. That file's
fixture `w` puts back everything it touches; this file only adds settings (put back by monkeypatch).
"""
from __future__ import annotations

import json
import logging
from urllib.parse import unquote

import pytest

from app.models.platform import Notification, SystemSetting
from app.services import watcher_alerts as W
from tests.test_watcher_alerts_5294 import (CHAT, HOUR, LONG_UP, MIN, PAGE, T0, TOKEN, _audits, alerts,  # noqa: F401
                                            messages, prime, refused, step, w)

CH_TOKEN = "7000000295:AAF" + "c" * 32          # the SHAPE of a token; not a real one
CH_CHAT = "-1002950000295"
SH_TOKEN = "7111111295:AAG" + "s" * 32
SH_CHAT = "-1002951111295"
SECRETS = (CH_TOKEN, CH_TOKEN.split(":")[1], CH_CHAT, SH_TOKEN, SH_TOKEN.split(":")[1], SH_CHAT)


def no_secret(texts):
    for t in texts:
        for s in SECRETS:
            assert s not in str(t), f"a channel value is printed: {str(t)[:120]}"


@pytest.fixture()
def c(w, monkeypatch):
    """`w` with NO admin bot, and an environment that names no channel. A test then names one."""
    for key, value in dict(alert_telegram_bot_token="", alert_telegram_chat_id="", alert_telegram_inherit=True,
                           stockhunter_telegram_bot_token="", stockhunter_telegram_chat_id="").items():
        monkeypatch.setattr(w.cfg, key, value)
    w.tgrow.verified = False
    w.db.commit()
    w.own = lambda: (monkeypatch.setattr(w.cfg, "alert_telegram_bot_token", CH_TOKEN),
                     monkeypatch.setattr(w.cfg, "alert_telegram_chat_id", CH_CHAT))
    w.stock = lambda: (monkeypatch.setattr(w.cfg, "stockhunter_telegram_bot_token", SH_TOKEN),
                       monkeypatch.setattr(w.cfg, "stockhunter_telegram_chat_id", SH_CHAT))
    w.set = lambda **kw: [monkeypatch.setattr(w.cfg, k, v) for k, v in kw.items()]
    return w


def sent_to(w):
    return [(x["chat"], x["token"]) for x in w.tg.calls]


# ── 1. where the channel comes from ───────────────────────────────────────────────────────────────────────────

def test_no_names_in_the_environment_is_no_channel(c):
    assert W.operator_channel() is None and W.audience(c.db) == []


def test_its_own_names_come_first_and_stock_hunters_pair_is_taken_when_they_are_empty(c):
    c.stock()
    ch = W.operator_channel()
    assert (ch.token, ch.chat, ch.source) == (SH_TOKEN, SH_CHAT, W.CHANNEL_INHERITED) and ch.id == W.CHANNEL_ID == 0
    c.own()
    ch = W.operator_channel()
    assert (ch.token, ch.chat, ch.source) == (CH_TOKEN, CH_CHAT, W.CHANNEL_OWN)
    no_secret([repr(ch), str(ch)])


def test_inherit_false_never_borrows_stock_hunters_channel(c):
    c.stock()
    c.set(alert_telegram_inherit=False)
    assert W.operator_channel() is None
    c.own()
    assert W.operator_channel().source == W.CHANNEL_OWN, "its own names do not need the switch"


@pytest.mark.parametrize("token, chat", [(CH_TOKEN, ""), ("", CH_CHAT), ("   ", CH_CHAT), (CH_TOKEN, "  ")])
def test_half_a_pair_is_no_channel_and_is_never_completed_from_the_other_pair(c, token, chat):
    c.set(alert_telegram_bot_token=token, alert_telegram_chat_id=chat)
    assert W.operator_channel() is None
    c.set(stockhunter_telegram_bot_token=SH_TOKEN, stockhunter_telegram_chat_id="")
    assert W.operator_channel() is None, "a token of one pair and a chat id of the other are not a channel"
    c.stock()
    assert W.operator_channel().source == W.CHANNEL_INHERITED and W.operator_channel().token == SH_TOKEN


def test_the_three_settings_read_their_environment_names_and_default_to_inherit(monkeypatch):
    from app.config import Settings

    names = ("BB_ALERT_TELEGRAM_BOT_TOKEN", "BB_ALERT_TELEGRAM_CHAT_ID", "BB_ALERT_TELEGRAM_INHERIT",
             "BB_STOCKHUNTER_TELEGRAM_BOT_TOKEN", "BB_STOCKHUNTER_TELEGRAM_CHAT_ID")
    for name in names:
        monkeypatch.delenv(name, raising=False)
    s = Settings(_env_file=None)
    assert (s.alert_telegram_bot_token, s.alert_telegram_chat_id, s.alert_telegram_inherit,
            s.stockhunter_telegram_bot_token, s.stockhunter_telegram_chat_id) == ("", "", True, "", "")
    for name, value in zip(names, (CH_TOKEN, CH_CHAT, "false", SH_TOKEN, SH_CHAT)):
        monkeypatch.setenv(name, value)
    s = Settings(_env_file=None)
    assert (s.alert_telegram_bot_token, s.alert_telegram_chat_id, s.alert_telegram_inherit,
            s.stockhunter_telegram_bot_token, s.stockhunter_telegram_chat_id) == (CH_TOKEN, CH_CHAT, False, SH_TOKEN, SH_CHAT)
    example = open(".env.example", encoding="utf-8").read()
    for name in names[:3]:
        assert f"\n{name}=" in example, f"{name} is written down in .env.example"
    assert "\nBB_ALERT_TELEGRAM_BOT_TOKEN=\n" in example and "\nBB_ALERT_TELEGRAM_CHAT_ID=\n" in example, "empty there"


# ── 2. a RED watcher reaches the channel ──────────────────────────────────────────────────────────────────────

def test_a_red_watcher_its_reminder_and_its_recovery_are_told_on_the_servers_channel(c):
    c.stock()
    prime(c)
    step(c, T0, signal_volume=("RED", "0 today"))
    assert sent_to(c) == [(SH_CHAT, SH_TOKEN)] and c.tg.texts[0].startswith("🔴 <b>RED — signal_volume")
    assert "Detected: 2026-12-23 00:41 UTC · 01:41 CET" in c.tg.texts[0], "the box's zone: a channel has no profile"
    (m,) = messages(c.db)
    assert (m.kind, m.state, m.user_id, m.attempts) == ("OPEN", "SENT", 0, 1)
    for i in range(1, 6):
        step(c, T0 + i * MIN, signal_volume=("RED", "0 today"))
    assert len(c.tg.calls) == 1, "the same RED is one message on the channel too"
    step(c, T0 + 24 * HOUR + MIN, signal_volume=("RED", "0 today"))
    assert len(c.tg.calls) == 2 and c.tg.texts[1].startswith("🔴 <b>STILL RED — signal_volume")
    step(c, T0 + 25 * HOUR, signal_volume="GREEN")
    assert len(c.tg.calls) == 2, "one GREEN read is not a recovery"
    step(c, T0 + 25 * HOUR + MIN, signal_volume="GREEN")
    assert len(c.tg.calls) == 3 and c.tg.texts[2].startswith("🟢 <b>RECOVERED — signal_volume")
    assert sent_to(c) == [(SH_CHAT, SH_TOKEN)] * 3 and alerts(c.db)[0].state == "RECOVERED"


def test_the_in_app_notice_of_a_channel_message_goes_to_the_admins_not_to_an_account_zero(c):
    c.own()
    prime(c)
    before = c.db.query(Notification).count()
    step(c, T0, signal_volume=("RED", "0 today"))
    new = c.db.query(Notification).order_by(Notification.id.desc()).limit(c.db.query(Notification).count() - before).all()
    assert [n.user_id for n in new] == [c.admin.id], "one notice, on the admin's account"
    assert c.db.query(Notification).filter_by(user_id=0).count() == 0


def test_an_admin_with_a_bot_of_their_own_is_told_alone_and_the_channel_is_not_used(c):
    c.own()
    c.tgrow.verified = True
    c.db.commit()
    prime(c)
    step(c, T0, signal_volume=("RED", "0 today"))
    assert sent_to(c) == [(CHAT, TOKEN)], "one message, to the admin's own chat: never the same alert twice"
    assert messages(c.db)[0].user_id == c.admin.id
    status, detail, _ = W.check_alert_delivery(c.db, now=T0 + MIN, **LONG_UP)
    assert status == "GREEN" and detail.startswith("1 recipient(s) · alert step ran"), "worded as in 5.294"


def test_when_the_admins_bot_goes_the_channel_takes_over_without_telling_the_same_red_again(c):
    c.own()
    c.tgrow.verified = True
    c.db.commit()
    prime(c)
    step(c, T0, signal_volume=("RED", "0 today"))
    c.tgrow.verified = False
    c.db.commit()
    step(c, T0 + MIN, signal_volume=("RED", "0 today"))
    assert len(c.tg.calls) == 1, "already told: the channel is not told the same episode a second time"
    step(c, T0 + 24 * HOUR + MIN, signal_volume=("RED", "0 today"))
    assert sent_to(c) == [(CHAT, TOKEN), (CH_CHAT, CH_TOKEN)] and "STILL RED" in c.tg.texts[1], "its reminder goes there"


def test_the_daily_message_goes_to_the_channel(c):
    c.own()
    c.set(alert_daily=True, alert_daily_utc_hour=6)
    day = T0.replace(hour=6, minute=5)
    step(c, day - HOUR, sweep_cadence="GREEN")
    assert c.tg.calls == []
    step(c, day, sweep_cadence="GREEN")
    step(c, day + MIN, sweep_cadence="GREEN")
    assert sent_to(c) == [(CH_CHAT, CH_TOKEN)] and messages(c.db, kind="DAILY")[0].user_id == 0


# ── 3. the box on 23 Dec: two alerts open, nobody told ────────────────────────────────────────────────────────

def test_alerts_that_nobody_could_be_told_are_told_once_when_the_channel_is_found(c):
    prime(c)
    step(c, T0, mt5_outside_witness=("RED", "1 of 310 series differ"), signal_volume=("RED", "0 today"))
    assert c.tg.calls == [] and messages(c.db) == [] and len(alerts(c.db, state="OPEN")) == 2
    c.stock()                                                 # the update: the same environment, a build that reads it
    step(c, T0 + 10 * HOUR, mt5_outside_witness=("RED", "1 of 310 series differ"), signal_volume=("RED", "0 today"))
    assert sent_to(c) == [(SH_CHAT, SH_TOKEN)] * 2
    assert all("RED since 2026-12-23 00:41 UTC: nobody could be told then (no recipient)." in t for t in c.tg.texts)
    assert {t.split("—")[1].split("<")[0].strip() for t in c.tg.texts} == {"mt5_outside_witness", "signal_volume"}
    for i in range(1, 5):
        step(c, T0 + 10 * HOUR + i * MIN, mt5_outside_witness=("RED", "1 of 310 series differ"), signal_volume=("RED", "0 today"))
    assert len(c.tg.calls) == 2, "told once"


# ── 4. the layer's own watcher ────────────────────────────────────────────────────────────────────────────────

def test_the_watcher_is_green_on_the_channel_and_says_which_one(c):
    c.stock()
    prime(c)
    step(c, T0, signal_volume=("RED", "0 today"))
    status, detail, _ = W.check_alert_delivery(c.db, now=T0 + MIN, **LONG_UP)
    assert status == "GREEN"
    assert detail == ("1 recipient(s): the server's own Telegram channel, from BB_STOCKHUNTER_TELEGRAM_* (the same chat "
                      "as Stock Hunter) — no admin has a bot of their own · alert step ran 60 s ago · 24 h: 1 sent, "
                      "0 failed, 0 pending · open alerts 1")
    c.own()
    assert "from BB_ALERT_TELEGRAM_* — no admin" in W.check_alert_delivery(c.db, now=T0 + MIN, **LONG_UP)[1]
    no_secret([detail])
    assert json.loads(c.db.query(SystemSetting).filter_by(key=W.STATE_KEY).one().value)["recipients"] == 1


def test_no_admin_bot_and_no_channel_is_still_red_and_names_both_ways_out(c):
    prime(c)
    status, detail, _ = W.check_alert_delivery(c.db, now=T0, **LONG_UP)
    assert status == "RED" and "NO RECIPIENT" in detail and "0 recipient(s)" in detail
    assert "An admin saves and tests a bot on /telegram" in detail and "BB_ALERT_TELEGRAM_BOT_TOKEN" in detail
    c.stock()
    c.set(alert_telegram_inherit=False)
    assert W.check_alert_delivery(c.db, now=T0, **LONG_UP)[0] == "RED", "switched off: not borrowed, and said RED"


# ── 5. the channel refuses ────────────────────────────────────────────────────────────────────────────────────

def test_a_channel_that_refuses_is_retried_five_times_then_failed_and_the_admins_get_one_email(c, monkeypatch, caplog):
    from app.services import mailer

    c.own()
    prime(c)
    mails = []
    monkeypatch.setattr(mailer, "active_route", lambda: {"provider": "smtp", "source": "test"})
    monkeypatch.setattr(mailer, "send_email", lambda to, subject, body: mails.append((to, subject, body)) or True)
    c.admin.email = c.admin.email or "admin295@platform.example"
    c.db.commit()
    c.tg.default = refused(403)
    with caplog.at_level(logging.DEBUG):
        for i in range(0, 17):
            step(c, T0 + i * MIN, heartbeats=("RED", "stale: user 14 2h"))
    (m,) = messages(c.db)
    assert (m.state, m.attempts, m.user_id) == ("FAILED", W.MAX_TRIES, 0) and len(c.tg.calls) == W.MAX_TRIES
    assert m.last_error == "HTTP 403 · e-mail fallback: sent" and [x[0] for x in mails] == [c.admin.email]
    status, detail, _ = W.check_alert_delivery(c.db, now=T0 + 17 * MIN, **LONG_UP)
    assert status == "RED" and "FAILED — every retry is spent: OPEN for heartbeats (HTTP 403" in detail
    no_secret([r.getMessage() for r in caplog.records] + [m.last_error, detail] + [x for mail in mails for x in mail])


def test_a_channel_taken_out_of_the_environment_fails_in_words_and_never_raises(c):
    c.own()
    prime(c)
    c.tg.default = refused(500)
    step(c, T0, heartbeats=("RED", "stale"))
    c.set(alert_telegram_bot_token="", alert_telegram_chat_id="")
    c.tg.default, n = {"ok": True, "status": 200}, len(c.tg.calls)
    out = step(c, T0 + 2 * MIN, heartbeats=("RED", "stale"))
    assert len(c.tg.calls) == n and "fault" not in out, "no channel: nothing is sent, nothing raises"
    assert messages(c.db)[0].last_error == "the server's Telegram channel is no longer set in its .env"


# ── 6. the page and the test button ───────────────────────────────────────────────────────────────────────────

def test_the_page_says_the_servers_channel_is_used_and_from_which_names(c, admin_client):
    c.stock()
    prime(c)
    page = admin_client.get("/admin/engineering").text
    assert 'data-alert-channel="1"' in page and 'data-alert-recipients="0"' in page
    assert "So the server's own Telegram channel is used, taken from its .env: BB_STOCKHUNTER_TELEGRAM_* (the same chat as Stock Hunter)." in page.replace("&#39;", "'")
    assert "Everyone who reads that chat reads these alerts." in page
    no_secret([page])
    c.tgrow.verified = True
    c.db.commit()
    page = admin_client.get("/admin/engineering").text
    assert 'data-alert-channel="0"' in page and "is not used while an admin has a bot" in page


def test_the_page_says_nothing_about_a_channel_when_the_environment_has_none(c, admin_client):
    prime(c)
    assert "data-alert-channel" not in admin_client.get("/admin/engineering").text


def test_the_test_button_reaches_the_channel_when_the_admin_has_no_bot_and_says_so(c, admin_client):
    c.own()
    before = len(_audits(c.db, "admin_alert_test"))
    r = admin_client.post("/admin/engineering/alerts/test", follow_redirects=False)
    where = unquote(r.headers["location"])
    assert r.status_code == 302 and where.startswith("/admin/engineering?msg=Test message SENT to the server's Telegram channel")
    assert sent_to(c) == [(CH_CHAT, CH_TOKEN)] and c.tg.texts[0].startswith("🧪 <b>TEST — RED-alert delivery</b>\n")
    (m,) = messages(c.db)
    assert (m.kind, m.state, m.user_id) == ("TEST", "SENT", 0)
    rows = _audits(c.db, "admin_alert_test")
    assert len(rows) == before + 1 and rows[-1].detail == "TEST message: SENT"
    no_secret([where, rows[-1].detail, admin_client.get(r.headers["location"]).text])


def test_the_test_button_still_says_not_sent_when_there_is_neither_a_bot_nor_a_channel(c, admin_client):
    r = admin_client.post("/admin/engineering/alerts/test", follow_redirects=False)
    assert "Test message NOT SENT" in unquote(r.headers["location"]) and c.tg.calls == [] and messages(c.db) == []


# ── 7. nothing else moved ─────────────────────────────────────────────────────────────────────────────────────

def test_the_watchers_and_the_limits_are_the_ones_of_5294():
    from app.services import engineering

    assert len(engineering.CHECKS) == 20 and W.NAME in engineering.CHECKS
    assert (W.MAX_TRIES, W.CLEAR_STREAK, W.MAX_SENDS_PER_PASS, W.STORM_AT, W.BACKOFF_MIN) == (5, 2, 4, 4, (1, 2, 4, 8))
