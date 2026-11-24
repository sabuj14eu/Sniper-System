"""v5.226 — the admin notice test: it must prove an ADMIN's own bot carries the registration notice, and leave nothing.

Why this file exists. On the box the only saved bot was under #3, a normal user; a registration notice goes to each
admin through the bot saved on that admin's own account, so no admin's Telegram ever received one — and nothing
said so until the verification printed a WARN. `scripts.admin_notice_test` is what Shyam runs after saving the bot
under #4. Telegram itself is replaced here (the suite has no network); everything on our side of it is the real code.
"""
import re

import pytest

from app.database import SessionLocal
from app.models.platform import Notification, TelegramSettings
from app.models.user import User
from app.security import encrypt_secret

ADMIN_TOKEN = "111111111:AAadminAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
USER_TOKEN = "222222222:AAuserAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"


@pytest.fixture()
def people(client, monkeypatch):
    from app.services import notify

    calls = []

    def fake_call(bot_token, method, payload=None, timeout=15):
        calls.append({"token": bot_token, "method": method, "chat": (payload or {}).get("chat_id"), "text": (payload or {}).get("text", "")})
        return {"ok": True, "status": 200, "description": "", "seconds": 0.1,
                "result": {"username": "TestBot"} if method == "getMe" else {"id": 1}}

    monkeypatch.setattr(notify, "telegram_call", fake_call)
    db = SessionLocal()
    admin = db.query(User).filter(User.role == "superadmin").order_by(User.id).first()
    saved_admin = (admin.approval_status, admin.is_suspended)
    admin.approval_status, admin.is_suspended = "APPROVED", False
    other = db.query(User).filter_by(phone="+10000000001").one()          # the seeded demo trader: an approved NON-admin
    saved_other = (other.approval_status, other.is_suspended)
    other.approval_status, other.is_suspended = "APPROVED", False
    # The seed gives accounts a Telegram row and other test files rely on it: what was there is put back exactly.
    kept = [dict(user_id=t.user_id, bot_token_enc=t.bot_token_enc, chat_id=t.chat_id, events=t.events, verified=t.verified)
            for t in db.query(TelegramSettings).filter(TelegramSettings.user_id.in_((admin.id, other.id))).all()]
    db.query(TelegramSettings).filter(TelegramSettings.user_id.in_((admin.id, other.id))).delete(synchronize_session=False)
    db.add(TelegramSettings(user_id=other.id, bot_token_enc=encrypt_secret(USER_TOKEN), chat_id="999", verified=True))
    db.commit()
    yield db, admin, other, calls
    db.query(TelegramSettings).filter(TelegramSettings.user_id.in_((admin.id, other.id))).delete(synchronize_session=False)
    for row in kept:
        db.add(TelegramSettings(**row))
    other.approval_status, other.is_suspended = saved_other
    admin.approval_status, admin.is_suspended = saved_admin
    db.commit()
    db.close()


def _run(capsys, *argv):
    from scripts import admin_notice_test as t

    t.RESULTS.clear()
    t.FAILS.clear()
    code = t.main(list(argv))
    return code, capsys.readouterr().out, list(t.FAILS)


def test_a_bot_saved_only_on_a_user_reaches_no_admin_and_the_tool_says_so(people, capsys):
    """The state the box was in. No message is attempted with the user's bot, even with --deliver."""
    db, admin, other, calls = people
    code, out, fails = _run(capsys, "--deliver")
    assert code == 1 and any(f.startswith("no admin can be reached by Telegram") for f in fails)
    assert re.search(rf"WARN\s+admin #{admin.id} \(superadmin\): NOT reached by Telegram — no bot token is saved on THIS account", out)
    assert f"Telegram rows saved on non-admin accounts: [{other.id}]" in out
    assert calls == []                                                 # a registration notice never borrows another account's bot


def test_with_the_bot_on_the_admin_the_notice_is_delivered_by_that_account_alone_and_nothing_is_left(people, capsys):
    db, admin, other, calls = people
    db.add(TelegramSettings(user_id=admin.id, bot_token_enc=encrypt_secret(ADMIN_TOKEN), chat_id="6662202325", verified=True))
    db.commit()
    before = (db.query(Notification).count(), db.query(TelegramSettings).count(), db.query(User).count())
    code, out, fails = _run(capsys, "--deliver")
    assert code == 0 and fails == [], fails
    assert re.search(rf"PASS\s+admin #{admin.id}: token: ok .* · chat: ok .* · message: ok", out)                  # 1 · the real test message
    notices = [c for c in calls if c["method"] == "sendMessage" and "New registration" in c["text"]]
    assert len(notices) == 2 and {c["token"] for c in notices} == {ADMIN_TOKEN} and {c["chat"] for c in notices} == {"6662202325"}
    assert "TEST — not a real registration" in notices[0]["text"]
    assert out.count(f"3 · sent with the bot saved on account #{admin.id} to chat 6662202325: delivered (HTTP 200)") == 2   # 2 and 4
    assert f"removed inside the transaction: the Telegram rows of [{other.id}]" in out                              # 4 · no dependency
    assert USER_TOKEN not in {c["token"] for c in calls}
    assert ADMIN_TOKEN not in out and USER_TOKEN not in out                                                         # no token is printed
    db.expire_all()
    assert (db.query(Notification).count(), db.query(TelegramSettings).count(), db.query(User).count()) == before    # rolled back
    assert db.query(TelegramSettings).filter_by(user_id=other.id).count() == 1                                      # the user's row is still there
    assert re.search(r"PASS\s+row counts of users, notifications and telegram_settings are unchanged", out)


def test_without_deliver_it_sends_nothing(people, capsys):
    db, admin, other, calls = people
    db.add(TelegramSettings(user_id=admin.id, bot_token_enc=encrypt_secret(ADMIN_TOKEN), chat_id="6662202325", verified=True))
    db.commit()
    code, out, _ = _run(capsys)
    assert calls == [] and "NOT TESTED real delivery — run again with --deliver" in out and code == 0
