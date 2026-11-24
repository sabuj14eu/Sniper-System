"""ADMIN NOTICE TEST (v5.226) — does a new-registration notice reach an ADMIN's own Telegram, by the real road?

    docker compose exec -T app python -m scripts.admin_notice_test            # reads only: who would be told, and why not
    docker compose exec -T app python -m scripts.admin_notice_test --deliver  # sends real Telegram messages (labelled TEST)

WHY THIS EXISTS. Until 24 Nov the only saved bot was under account #3, a normal user: a registration notice goes to
ADMINS, each through the bot saved on THAT ADMIN's own account, so no admin's Telegram ever received one. Shyam
saves the bot under #4 and asks for four things, each answered by a line here:

  1 · a real test message is delivered ........ getMe → getChat → sendMessage with the admin's own saved token and chat
  2 · a new-registration notice is delivered .. the platform's own `announce_registration` is called for a made-up
                                                applicant (labelled TEST, never stored), and the answer Telegram
                                                gave to each message it sent is recorded
  3 · it goes to the right destination ........ the account whose row the token was read from, and the chat id it was
                                                sent to, are printed for every message
  4 · it does not depend on another account ... step 2 is run a second time with every NON-admin Telegram row
                                                removed first — inside the same transaction — and must deliver the same

EVERYTHING IS ROLLED BACK. The made-up applicant, the in-app notices and the removal of step 4 live in one database
transaction that is never committed; the row counts are compared at the end. What is NOT rolled back is what was
asked for: the Telegram messages themselves. No token is printed, returned or logged.
"""
from __future__ import annotations

import argparse
import os
import sys
from collections import Counter

os.environ.setdefault("BB_SWEEPER_ENABLED", "false")

RESULTS: Counter = Counter()
FAILS: list[str] = []


def say(verdict: str, text: str) -> None:
    if verdict != "INFO":
        RESULTS[verdict] += 1
    if verdict == "FAIL":
        FAILS.append(text)
    print(f"  {verdict:<10} {text}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="prove that registration notices reach an admin's own Telegram")
    ap.add_argument("--deliver", action="store_true", help="send the real Telegram messages (without it: read only)")
    args = ap.parse_args(argv)

    from sqlalchemy import text
    from sqlalchemy.orm import Session

    import app as app_pkg
    from app.database import engine
    from app.models.platform import Notification, NotificationPrefs, TelegramSettings
    from app.models.user import User
    from app.security import decrypt_secret
    from app.services import notify, user_admin

    print(f"ADMIN NOTICE TEST — version {app_pkg.__version__} · " + ("REAL Telegram messages will be sent" if args.deliver else "read only (add --deliver to send)"))

    def counts() -> dict:
        with engine.connect() as c:
            return {t: c.execute(text(f"SELECT COUNT(*) FROM {t}")).scalar() for t in ("users", "notifications", "telegram_settings")}   # noqa: S608

    before = counts()
    probe = engine
    if engine.dialect.name == "sqlite":          # the test database: see scripts/security_verify.py for why
        from sqlalchemy import create_engine, event

        probe = create_engine(str(engine.url), connect_args={"check_same_thread": False})

        @event.listens_for(probe, "connect")
        def _manual(dbapi_connection, record):                       # noqa: ANN001
            dbapi_connection.isolation_level = None

        @event.listens_for(probe, "begin")
        def _begin(c):                                               # noqa: ANN001
            c.exec_driver_sql("BEGIN")

    conn = probe.connect()
    outer = conn.begin()
    db = Session(bind=conn, join_transaction_mode="create_savepoint", expire_on_commit=False, autoflush=False)
    real_send = notify.send_telegram
    try:
        admins = [u for u in db.query(User).filter(User.role.in_(("admin", "superadmin"))).order_by(User.id).all()]
        rows = {t.user_id: t for t in db.query(TelegramSettings).all()}
        owners = {u.id: u for u in db.query(User).filter(User.id.in_(list(rows) or [0])).all()}
        print("\n== who is told about a registration, and through what")
        ready = []
        for a in admins:
            t = rows.get(a.id)
            prefs = db.query(NotificationPrefs).filter_by(user_id=a.id).first()
            why = (None if a.has_access else "the account has no access (suspended) — it is told nothing, by design") \
                or (None if t is not None and t.bot_token_enc else "no bot token is saved on THIS account") \
                or (None if t.verified else "the bot is saved but not verified — press Send test message on /telegram") \
                or (None if t.chat_id else "no chat id is saved") \
                or (None if prefs is None or prefs.telegram_enabled else "Telegram is switched off in this account's notification settings") \
                or (None if (t.events or {}).get("system_alert", True) else "the 'system alert' event is switched off on /telegram")
            if why is None:
                ready.append(a)
                say("PASS", f"admin #{a.id} ({a.role}): its own bot is saved and verified · chat {t.chat_id}")
            else:
                say("INFO" if not a.has_access else "WARN", f"admin #{a.id} ({a.role}): NOT reached by Telegram — {why}")
        others = sorted(uid for uid in rows if uid in owners and owners[uid].role not in ("admin", "superadmin"))
        say("INFO", f"Telegram rows saved on non-admin accounts: {others or 'none'} — a registration notice never uses them")
        if not ready:
            say("FAIL", "no admin can be reached by Telegram: registration notices reach the admin pages only")
        if not args.deliver:
            say("NOT TESTED", "real delivery — run again with --deliver")
        elif ready:
            # ── 1 · the admin's own bot, asked directly ─────────────────────────────────────────────────────
            print("\n== 1 · a real test message through each admin's own bot")
            for a in ready:
                t = rows[a.id]
                res = notify.telegram_test(decrypt_secret(t.bot_token_enc), t.chat_id,
                                           "✅ SignalMesh — TEST of admin notices. Sent with the bot saved on this admin account.")
                steps = " · ".join(f"{s['step']}: {'ok' if s['ok'] else 'FAILED'} ({s['said']}, {s['seconds']} s)" for s in res.get("steps", []))
                say("PASS" if res.get("ok") else "FAIL", f"admin #{a.id}: {steps or res.get('hint') or res.get('detail') or 'no answer'}")

            # ── 2 and 4 · the platform's own registration notice, twice ─────────────────────────────────────
            sent: list[dict] = []

            def recording_send(bot_token: str, chat_id: str, body: str) -> bool:
                owner = next((uid for uid, t in rows.items() if t.bot_token_enc and decrypt_secret(t.bot_token_enc) == bot_token), None)
                ans = notify.telegram_call(bot_token, "sendMessage", {"chat_id": chat_id, "text": body, "parse_mode": "HTML",
                                                                      "disable_web_page_preview": True})
                sent.append({"owner": owner, "chat": chat_id, "ok": bool(ans.get("ok")), "status": ans.get("status"), "error": ans.get("description")})
                return bool(ans.get("ok"))

            notify.send_telegram = recording_send
            applicant = User(name="TEST — not a real registration", email="admin-notice-test@signalmesh.invalid", phone=None,
                             country="—", approval_status="PENDING_APPROVAL", role="user")
            applicant.id = 0
            for label, strip in (("2 · the registration notice, by the platform's own announce_registration", False),
                                 ("4 · the same, with every non-admin Telegram row removed first (rolled back)", True)):
                print(f"\n== {label}")
                if strip:
                    for uid in others:
                        db.delete(rows[uid])
                    db.flush()
                    say("INFO", f"removed inside the transaction: the Telegram rows of {others or 'nobody (there are none)'}")
                sent.clear()
                told = user_admin.announce_registration(db, applicant, commit=False)
                say("INFO", f"announce_registration told {told} admin account(s) in the app; Telegram messages attempted: {len(sent)}")
                for m in sent:
                    say("PASS" if m["ok"] and m["owner"] in {a.id for a in ready} else "FAIL",
                        f"3 · sent with the bot saved on account #{m['owner']} to chat {m['chat']}: "
                        + (f"delivered (HTTP {m['status']})" if m["ok"] else f"NOT delivered — {m['error'] or m['status']}"))
                reached = {m["owner"] for m in sent if m["ok"]}
                missed = [a.id for a in ready if a.id not in reached]
                say("PASS" if not missed else "FAIL",
                    f"every reachable admin received it: {sorted(reached)}" if not missed else f"admin(s) {missed} received NO message")
    except Exception as exc:                    # noqa: BLE001
        say("FAIL", f"the test STOPPED on an error of its own, so everything after this line is NOT TESTED: {type(exc).__name__}: {str(exc)[:200]}")
    finally:
        notify.send_telegram = real_send
        db.close()
        outer.rollback()
        conn.close()

    print("\n== nothing left behind")
    after = counts()
    say("PASS" if after == before else "FAIL", f"row counts of users, notifications and telegram_settings are unchanged: {after}"
        + ("" if after == before else f" — BEFORE {before}"))
    print(f"\nRESULT — PASS {RESULTS['PASS']} · FAIL {RESULTS['FAIL']} · WARN {RESULTS['WARN']} · NOT TESTED {RESULTS['NOT TESTED']}")
    return 1 if RESULTS["FAIL"] else 0


if __name__ == "__main__":
    sys.exit(main())
