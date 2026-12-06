"""v5.240 — audit RM-05: the exposure panel showed EVERY tenant's positions.

`live_opps.mt5_exposure` read `db.query(MT5Account).all()` and every open or
pending Trade with no user filter, and the pages a user opens (/desk, /live,
/live/journal, /three-lane) rendered it: "OPEN BUY 61234.5 · 8.88 lots ·
<another tenant's account name>". One tenant's ticket also changed another's
POSITION OPEN / OPPOSITE word, and another tenant's fresh heartbeat turned a
user's UNKNOWN into "NONE".

The fix splits the read in the read model: `user_exposure` (the DISPLAY read,
filtered in the query to the signed-in user's own accounts) and
`mt5_exposure` (the SWEEPER's platform-wide read: the live board's reconcile
and the session cards' gate), which computes exactly what it computed before.
"""
import secrets
from datetime import timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.database import SessionLocal
from app.models.trading import Candle, MT5Account, Trade
from app.models.user import User, utcnow
from app.security import hash_password
from app.services import live_opps as lo

SYM = "BTC"                      # trades 24/7: the test reads the same on a Saturday
SRC = "t-rm05"
PW = "correct-horse-9"
NOBODY = "rm05-nobody@audit-test.org"
MINE, MINE_LOTS, MINE_ENTRY = "RM05 demo-user acct", 7.77, 61234.5
THEIRS, THEIRS_LOTS, THEIRS_ENTRY = "RM05 admin acct", 8.88, 59876.5
MINE_LINE = f"OPEN BUY 61234.5 · {MINE_LOTS} lots · {MINE}"
THEIRS_LINE = f"OPEN SELL 59876.5 · {THEIRS_LOTS} lots · {THEIRS}"


@pytest.fixture(scope="module")
def two_tenants(client):
    """The demo user and the admin each hold one open BTC position on their
    own account, both reporters fresh; a third approved user holds nothing."""
    db = SessionLocal()
    now = utcnow()
    ids = {}
    try:
        for key, phone, name, lots, entry, side in (("user", "+10000000001", MINE, MINE_LOTS, MINE_ENTRY, "BUY"),
                                                    ("admin", "+10000000000", THEIRS, THEIRS_LOTS, THEIRS_ENTRY, "SELL")):
            u = db.query(User).filter_by(phone=phone).first()
            acc = MT5Account(user_id=u.id, broker="RM05", server="rm05-demo", login=f"RM05{key}", account_name=name,
                             status="active", last_heartbeat_at=now, balance=10000.0)
            db.add(acc)
            db.flush()
            db.add(Trade(user_id=u.id, account_id=acc.id, symbol=SYM, direction=side, lots=lots, entry_price=entry,
                         status="open", ticket=f"RM05{key}", open_time=now, updated_at=now))
            ids[key] = u.id
        nobody = db.query(User).filter_by(email=NOBODY).first()
        if nobody is None:
            nobody = User(email=NOBODY, email_verified=True, password_hash=hash_password(PW), name="RM05 nobody",
                          role="user", referral_code=secrets.token_hex(6), approval_status="APPROVED",
                          access_level="standard")
            db.add(nobody)
            db.flush()
        ids["nobody"] = nobody.id
        # enough closed 15m bars for the structural panel to build (it prints the MT5 line)
        if db.query(Candle).filter_by(symbol=SYM, tf="15m").count() == 0:
            t0 = now.replace(minute=now.minute - now.minute % 15, second=0, microsecond=0)
            px = 61000.0
            for i in range(260):
                d = 30.0 if i % 2 else -30.0
                db.add(Candle(symbol=SYM, tf="15m", ts=t0 - timedelta(minutes=15 * (260 - i)), open=px, high=px + 80,
                              low=px - 80, close=px + d, volume=1, source=SRC))
                px += d
        db.commit()
    finally:
        db.close()
    yield ids
    db = SessionLocal()
    try:
        acc_ids = [a.id for a in db.query(MT5Account).filter(MT5Account.login.like("RM05%")).all()]
        db.query(Trade).filter(Trade.account_id.in_(acc_ids)).delete(synchronize_session=False)
        db.query(MT5Account).filter(MT5Account.id.in_(acc_ids)).delete(synchronize_session=False)
        db.query(Candle).filter(Candle.source == SRC).delete(synchronize_session=False)
        db.commit()
    finally:
        db.close()


def _nobody_client() -> TestClient:
    from app.main import app
    from app.services import ratelimit

    ratelimit.reset_all()
    c = TestClient(app)
    r = c.post("/login", data={"phone": NOBODY, "password": PW}, follow_redirects=False)
    assert r.status_code == 302, r.text[:200]
    return c


# ── the rendered pages ────────────────────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("path", [f"/desk/context?symbol={SYM}", f"/live?focus={SYM}"])
def test_each_user_sees_only_their_own_exposure(two_tenants, user_client, admin_client, path):
    mine = user_client.get(path)
    assert mine.status_code == 200
    assert MINE_LINE in mine.text                                   # the user's own position, account and lots
    assert THEIRS not in mine.text and f"{THEIRS_LOTS} lots" not in mine.text and "59876.5" not in mine.text
    assert "MT5 POSITION OPEN" in mine.text

    # an admin on a USER page is a user: their own accounts, not the platform's
    theirs = admin_client.get(path)
    assert theirs.status_code == 200
    assert THEIRS_LINE in theirs.text
    assert MINE not in theirs.text and f"{MINE_LOTS} lots" not in theirs.text and "61234.5" not in theirs.text


def test_desk_combined_card_carries_only_the_readers_position(two_tenants, user_client, admin_client):
    """combined-context-v1 prints direction and entry (no account name): the
    desk card is the reader's own too."""
    mine = user_client.get(f"/desk/context?symbol={SYM}").text
    assert f"OPEN BUY @ {MINE_ENTRY}" in mine and f"OPEN SELL @ {THEIRS_ENTRY}" not in mine
    theirs = admin_client.get(f"/desk/context?symbol={SYM}").text
    assert f"OPEN SELL @ {THEIRS_ENTRY}" in theirs and f"OPEN BUY @ {MINE_ENTRY}" not in theirs


@pytest.mark.parametrize("path", [f"/desk/context?symbol={SYM}", f"/live?focus={SYM}"])
def test_a_user_with_no_account_reads_unknown_and_nobody_elses_rows(two_tenants, path):
    """Two fresh reporters on the platform, neither this user's: no row, no
    name, no lots — and UNKNOWN, never the "NONE" that another tenant's fresh
    heartbeat used to produce."""
    page = _nobody_client().get(path)
    assert page.status_code == 200
    for leaked in (MINE, THEIRS, f"{MINE_LOTS} lots", f"{THEIRS_LOTS} lots", "61234.5", "59876.5"):
        assert leaked not in page.text, leaked
    assert "MT5 UNKNOWN" in page.text and "no fresh MT5 heartbeat (never min)" in page.text
    assert f"no exposure in {SYM}" not in page.text


# ── the read model: scoped in the query, and the gate read unchanged ─────────────────────────────────────────


def test_user_exposure_is_scoped_in_the_query_and_no_user_is_no_read(two_tenants):
    db = SessionLocal()
    try:
        now = utcnow()
        mine = lo.user_exposure(db, two_tenants["user"], [SYM], now)
        assert [(r["account"], r["lots"], r["direction"]) for r in mine[SYM]] == [(MINE, MINE_LOTS, "BUY")]
        assert mine["_heartbeat_min"] == 0
        theirs = lo.user_exposure(db, two_tenants["admin"], [SYM], now)
        assert [(r["account"], r["lots"], r["direction"]) for r in theirs[SYM]] == [(THEIRS, THEIRS_LOTS, "SELL")]
        # no accounts → no rows and NO heartbeat (UNKNOWN downstream), whatever other tenants report
        assert lo.user_exposure(db, two_tenants["nobody"], [SYM], now) == {SYM: [], "_heartbeat_min": None}
        # no user is no scope: it never falls back to the platform-wide read
        assert lo.user_exposure(db, None, [SYM], now) == {SYM: [], "_heartbeat_min": None}
        # the page build carries the scoped read; one tenant's ticket no longer words another's rows
        assert lo.build_board(db, now, user_id=two_tenants["user"], symbols=[SYM])["_exposure"] == mine
    finally:
        db.close()


def test_a_stale_own_reporter_is_unknown_even_when_another_tenants_is_fresh(two_tenants):
    """The freshness witness was min() over ALL accounts: a user whose own
    reporter was dead read "NONE" off somebody else's heartbeat."""
    db = SessionLocal()
    try:
        now = utcnow()
        later = now + timedelta(minutes=30)
        acc = db.query(MT5Account).filter_by(login="RM05admin").first()
        before = acc.last_heartbeat_at
        acc.last_heartbeat_at = later                                # the admin's reporter is alive at `later`
        db.commit()
        try:
            mine = lo.user_exposure(db, two_tenants["user"], ["RM05X"], later)
            assert mine["_heartbeat_min"] >= 30                      # the user's own: half an hour old
            s = {"symbol": "RM05X", "direction": "BUY"}
            lo._annotate_mt5(s, mine["RM05X"], mine["_heartbeat_min"])
            assert s["mt5"]["state"] == "UNKNOWN"
            # the platform-wide read at the same instant is fresh — which is what the user used to be shown
            wide = lo.mt5_exposure(db, ["RM05X"], later)
            assert wide["_heartbeat_min"] == 0
            lo._annotate_mt5(s, wide["RM05X"], wide["_heartbeat_min"])
            assert s["mt5"]["state"] == "NONE"
        finally:
            acc.last_heartbeat_at = before
            db.commit()
    finally:
        db.close()


def test_the_gate_read_still_computes_what_it_computed(two_tenants):
    """`mt5_exposure` feeds the sweeper: the live board's reconcile (Telegram
    transitions) and the session cards' gate ("any position, opposite or
    unknown blocks"). It stays platform-wide, row for row."""
    from app.services import structural_panel as sp

    db = SessionLocal()
    try:
        now = utcnow()
        wide = lo.mt5_exposure(db, [SYM], now)
        rows = sorted((r["account"], r["status"], r["direction"], r["entry"], r["lots"], r["ticket"], r["fresh"])
                      for r in wide[SYM] if str(r["ticket"]).startswith("RM05"))
        assert rows == [(THEIRS, "open", "SELL", THEIRS_ENTRY, THEIRS_LOTS, "RM05admin", True),
                        (MINE, "open", "BUY", MINE_ENTRY, MINE_LOTS, "RM05user", True)]
        assert wide["_heartbeat_min"] == 0
        # the sweeper's build (no user) hands that same read to reconcile and to the cards
        b = lo.build_board(db, now, symbols=[SYM])
        assert b["_exposure"] == wide
        # and the gate words that come out of it are the platform's, as before: both sides blocked
        p = sp.panels(db, b["_snapshots"], now, symbols=[SYM], exposure=b["_exposure"])[0]
        assert p["ok"] and p["mt5"]["state"] == "POSITION OPEN"
        assert p["buy"]["mt5"]["state"] == "POSITION OPEN" and p["sell"]["mt5"]["state"] == "POSITION OPEN"
        assert "MT5 POSITION OPEN" in p["sides"]["BUY"]["blocks"] and "MT5 POSITION OPEN" in p["sides"]["SELL"]["blocks"]
        # the same panel from ONE tenant's read says something else — which is why the two reads are split
        mine = sp.panels(db, b["_snapshots"], now, symbols=[SYM],
                         exposure=lo.user_exposure(db, two_tenants["user"], [SYM], now))[0]
        assert mine["buy"]["mt5"]["state"] == "POSITION OPEN" and mine["sell"]["mt5"]["state"] == "OPPOSITE"
        # combined-context left to itself (the evidence API, the sweeper's cards) is the platform read
        from app.services.combined_context import combined_context

        row = next(i for i in combined_context(db, SYM, now)["inputs"] if i["name"] == "MT5 exposure")
        assert row["state"] == "POSITION OPEN" and "OPEN BUY @" in row["detail"] and "OPEN SELL @" in row["detail"]
    finally:
        db.close()


def test_no_page_route_hands_the_platform_read_to_a_template():
    """The split holds only while no router calls `mt5_exposure`: the
    platform-wide read belongs to the sweeper and to scripts."""
    for f in sorted((Path(__file__).resolve().parents[1] / "app" / "routers").glob("*.py")):
        assert "mt5_exposure(" not in f.read_text(), f"{f.name} calls the platform-wide exposure read from a route"
