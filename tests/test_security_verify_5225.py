"""v5.225 — the live verification tool: it must find a real hole, and it must leave nothing behind.

Why this file exists. `scripts.security_verify` is run on the production database. Two things about it matter
more than its PASS lines: (1) it writes nothing that survives — every account it uses lives in one transaction
that is rolled back; (2) it is not a tool that can only say PASS. So this file runs it on the test database,
checks the row counts, and then BREAKS a gate on purpose to see the tool say FAIL.
"""
import re

from sqlalchemy import text

from app.database import engine


def _counts():
    with engine.connect() as c:
        return {t: c.execute(text(f"SELECT COUNT(*) FROM {t}")).scalar()
                for t in ("users", "user_sessions", "api_keys", "audit_logs", "registration_attempts", "notifications",
                          "otp_codes", "telegram_settings", "system_settings")}


def _run(capsys, *argv):
    from scripts import security_verify as sv

    sv.RESULTS.clear()
    sv.FAILS.clear()
    code = sv.main(list(argv))
    out = capsys.readouterr().out
    return code, out, list(sv.FAILS)


# What the TEST environment legitimately fails: it is not production, and the seed accounts keep their seed passwords.
ENV_ONLY = ("environment is production", "the session cookie is Secure", "the platform secret key is set and long",
            "the brain webhook secret is not the development default", "the two seeded default passwords do not work",
            "a mail provider with a key is in service",
            # v5.225 final check — the three lines that used to pass BECAUSE the environment was not production:
            "/metrics is not open to an anonymous reader", "the application sends the HTTPS-only header",
            "no map of the platform's routes is served to an anonymous reader",
            "the platform's own address (BB_BASE_URL) is a real HTTPS address")     # 5.226: the suite runs on 127.0.0.1


def _keep_args():
    with engine.connect() as c:
        rows = c.execute(text("SELECT id, role, access_level, approval_status FROM users ORDER BY id")).all()
    keep = [r[0] for r in rows if r[3] == "APPROVED"]
    admins = [r[0] for r in rows if r[1] in ("admin", "superadmin")]
    full = [r[0] for r in rows if r[1] == "user" and r[2] == "full" and r[3] == "APPROVED"]
    return ["--keep", ",".join(map(str, keep)), "--admins", ",".join(map(str, admins)), "--full", ",".join(map(str, full))]


def test_it_passes_every_gate_check_and_leaves_no_row_behind(client, capsys):
    from app.main import app
    from app.database import get_db

    before = _counts()
    code, out, fails = _run(capsys, *_keep_args())
    assert _counts() == before, "the verification left rows behind"
    assert get_db not in app.dependency_overrides                      # the app is handed back as it was
    real = [f for f in fails if not f.startswith(ENV_ONLY)]
    assert real == [], real
    assert code == 1 and all(any(f.startswith(e) for f in fails) for e in ENV_ONLY[:1])   # it does say FAIL when true
    for line in ("every page and admin route, pending session", "every API route, pending account's key",
                 "every route outside the standard list, standard session", "after the admin's Suspend: the SAME cookie is refused",
                 "every /admin route declares the admin gate", "a bare form post (what the sixty bots sent) creates no account",
                 "CONTROL: an approved session opens its profile", "CONTROL: an approved account's API key is accepted",
                 "row counts of users, user_sessions", "no verification account exists in the database"):
        assert re.search(r"PASS\s+" + re.escape(line), out), line
    assert "NOT TESTED a real Telegram message and a real email" in out          # said, and not counted as PASS
    # v5.233 — "no check asked ZERO routes", written as a whole number. The plain substring "0 routes asked" is also
    # inside "50 routes asked": the day three read routes were added the key check asked 50 and refused 50, and
    # this line failed on a run that was entirely right.
    assert re.search(r"routes asked, (\d+) refused", out) and not re.search(r"(?<!\d)0 routes asked", out)
    assert "verify-" not in out and "@signalmesh.invalid" not in out             # no temporary address is printed


def test_it_says_fail_when_a_gate_is_really_open(client, capsys, monkeypatch):
    """Break the approval gate (every account 'has access') and the tool must name what opened."""
    from app.models.user import User

    before = _counts()
    monkeypatch.setattr(User, "has_access", property(lambda self: True))
    code, out, fails = _run(capsys, *_keep_args())
    monkeypatch.undo()
    assert code == 1 and _counts() == before
    joined = "\n".join(fails)
    for needle in ("pending session", "pending account's key", "a pending account's WRITE key cannot post candles",
                   "after Suspend: the account's API key is refused", "a rejected account's API key is refused"):
        assert needle in joined, needle
    # the suspended COOKIE is still refused with the gate broken: Suspend also ends the sessions — two locks, not one
    assert "the SAME cookie is refused" not in joined


def test_it_says_fail_when_the_page_list_is_open_or_an_admin_route_loses_its_gate(client, capsys, monkeypatch):
    from app.services import access

    before = _counts()
    monkeypatch.setattr(access, "may_open", lambda user, method, path: True)
    code, out, fails = _run(capsys, *_keep_args())
    monkeypatch.undo()
    assert code == 1 and _counts() == before
    assert any("every route outside the standard list" in f for f in fails), fails
    assert any("buttons behind closed pages" in f for f in fails)
    # the admin area is role-gated, not page-gated: it must still be shut with the page list open
    assert re.search(r"PASS\s+every admin route, FULL-access non-admin session", out)


def test_it_fails_on_an_approved_account_nobody_named_and_on_a_missing_kept_one(client, capsys):
    args = _keep_args()
    keep = args[1].split(",")
    code, out, fails = _run(capsys, "--keep", ",".join(keep[:-1]), *args[2:])       # one approved account left off the list
    assert any(f.startswith("no account outside") and "is approved" in f for f in fails), fails
    code, out, fails = _run(capsys, "--keep", args[1] + ",99999999", *args[2:])
    assert any(f.startswith("account #99999999 exists") for f in fails), fails


def test_the_health_report_only_reads(client, capsys):
    """`scripts.health_report` is run on production to answer "are the engines operational". Every statement it
    sends is a SELECT (or a read-only server setting), and no row count moves."""
    from sqlalchemy import event

    from scripts import health_report as hr

    seen = []

    def spy(conn, cursor, statement, parameters, context, executemany):
        seen.append(" ".join(statement.split()))

    from app.database import SessionLocal
    from app.models.platform import Incident

    db = SessionLocal()                              # an OPEN incident, as production has: its line must print
    inc = Incident(public_id="INC-HR-1", severity="MED", status="OPEN", check_name="candle_freshness", title="a test incident")
    db.add(inc)
    db.commit()
    before = _counts()
    hr.RESULTS.clear()
    hr.FAILS.clear()
    event.listen(engine, "before_cursor_execute", spy)
    try:
        code = hr.main([])
    finally:
        event.remove(engine, "before_cursor_execute", spy)
        db.delete(inc)
        db.commit()
        db.close()
    out = capsys.readouterr().out
    assert "INC-HR-1 MED candle_freshness: a test incident" in out and "could not be read" not in out
    assert _counts() == before
    writes = [s for s in seen if not s.upper().startswith(("SELECT", "PRAGMA", "SHOW", "BEGIN", "ROLLBACK"))]
    assert writes == [], writes[:3]
    assert len(seen) > 40 and code in (0, 1)
    for section in ("D1 · signal generation", "D2 · signal approval", "D3 · entry, SL and TP", "D4 · signal history",
                    "D5 · trade outcome tracking", "D6 · performance statistics", "D7 · v7 Desk and Terminal",
                    "D8 · strategies and historical records", "E2 · database", "E3 · ingest and API errors", "E5 · backups"):
        assert section in out, section
    assert re.search(r"(PASS|FAIL)\s+\d+ signals carry all three levels; \d+ have the stop and the target on the correct sides", out)
    assert re.search(r"(PASS|FAIL)\s+schema guard: ", out) and "NOT TESTED the Terminal" in out


def test_the_health_report_fails_on_a_stop_on_the_wrong_side_of_the_entry(client, capsys):
    """Not a tool that can only say PASS: one BUY signal stored with its stop ABOVE its entry is counted and named
    (newest first, so the latest fault is on the line)."""
    from datetime import datetime, timezone

    from app.database import SessionLocal
    from app.models.trading import Signal
    from scripts import health_report as hr

    def wrong_count():
        hr.RESULTS.clear()
        hr.FAILS.clear()
        code = hr.main([])
        out = capsys.readouterr().out
        m = re.search(r"(\d+) signals carry all three levels; (\d+) have the stop", out)
        return int(m.group(1)) - int(m.group(2)), out, code

    before, _, _ = wrong_count()
    db = SessionLocal()
    bad = Signal(signal_id="HEALTH-BAD-LEVELS", system="v18", symbol="GOLD", direction="BUY", entry=100.0, sl=104.0,
                 tp1=103.0, status="approved", created_at=datetime.now(timezone.utc))      # a stop BEYOND the target: no trade can hold it
    db.add(bad)
    db.commit()
    try:
        after, out, code = wrong_count()
        assert after == before + 1 and code == 1
        assert "HEALTH-BAD-LEVELS v18 BUY entry 100.0 sl 104.0 tp1 103.0" in out and any("do NOT" in f for f in hr.FAILS)
    finally:
        db.delete(bad)
        db.commit()
        db.close()


def test_a_newest_value_of_any_shape_is_read_as_a_time_or_as_never():
    from datetime import date, datetime, timezone

    from scripts.health_report import _age, _aware

    now = datetime(2026, 11, 24, 12, 0, tzinfo=timezone.utc)
    assert _aware(datetime(2026, 11, 24, 11, 0)).tzinfo is not None
    assert _age(date(2026, 11, 22), now) == "2 d ago"                       # a DATE column (PostgreSQL returns a date)
    assert _age("2026-11-24 11:30:00", now) == "30 min ago"                 # text (SQLite)
    assert _age("2026-11-24T10:00:00Z", now) == "2 h ago"
    assert _age(now.timestamp() - 600, now) == "10 min ago"                 # an epoch number
    assert _age(None, now) == _age("not a time", now) == _age(42, now) == _age(object(), now) == "never"


def test_one_section_that_raises_is_a_fail_line_and_the_report_goes_on(client, capsys, monkeypatch):
    """The first version of the report crashed on production-shaped data (an open incident) and would have printed
    nothing after it. A section that raises is now ONE FAIL line; the sections after it are still read."""
    import app.services.analytics as analytics
    from scripts import health_report as hr

    def boom(*a, **k):
        raise RuntimeError("statistics are down")

    monkeypatch.setattr(analytics, "closed_trades", boom)
    hr.RESULTS.clear()
    hr.FAILS.clear()
    code = hr.main([])
    out = capsys.readouterr().out
    assert code == 1 and any("statistics" in f or "could not be read" in f for f in hr.FAILS), hr.FAILS
    assert out.index("D6 · performance statistics") < out.index("D8 · strategies and historical records") < out.index("E2 · database")
    assert re.search(r"(PASS|FAIL)\s+schema guard: ", out) and "RESULT — PASS" in out


def test_the_verification_that_stops_on_its_own_error_says_so_and_still_rolls_back(client, capsys, monkeypatch):
    from app.services import user_admin
    from scripts import security_verify as sv

    def boom(*a, **k):
        raise RuntimeError("decide is broken")

    before = _counts()
    monkeypatch.setattr(user_admin, "decide", boom)
    code, out, fails = _run(capsys, *_keep_args())
    monkeypatch.undo()
    assert code == 1 and _counts() == before
    assert any("STOPPED on an error of its own" in f and "decide is broken" in f for f in fails), fails
    assert re.search(r"PASS\s+no verification account exists in the database", out)
