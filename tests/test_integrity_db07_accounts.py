"""Audit DB-07 — one MT5 login on two `mt5_accounts` rows.

(a) A heartbeat or a trade report that names a login registered twice for the reporting user used to attach to
    whichever row `.first()` returned (no ORDER BY: the database's choice). The choice is now a written rule
    (`services/account_resolve`) and it is visible: a log line and one audit row a day.
(b) The accounts page refuses a second registration of the same (server, login) by the same user, in plain words.
"""
from datetime import timedelta
from urllib.parse import unquote

from app.database import SessionLocal
from app.models.trading import MT5Account, Trade
from app.models.user import AuditLog, User, utcnow

DEMO_PHONE = "+10000000001"
LOGIN = "DB07TWIN"


def _key(user_client):
    r = user_client.post("/api-access/keys/new", data={"label": "db07", "permissions": "write"},
                         follow_redirects=False)
    return r.text.split("data-new-key>")[1].split("<")[0]


def _two_rows(login=LOGIN, server="db07-demo"):
    """The OLD row is written first (so an unordered read returns it) and went quiet; the NEW row is the live one."""
    db = SessionLocal()
    try:
        uid = db.query(User).filter_by(phone=DEMO_PHONE).first().id
        old = MT5Account(user_id=uid, broker="DB07", server=server, login=login, account_name="db07 old",
                         status="active", last_heartbeat_at=utcnow() - timedelta(days=70))
        db.add(old)
        db.flush()
        live = MT5Account(user_id=uid, broker="DB07", server=server, login=login, account_name="db07 live",
                          status="active", last_heartbeat_at=utcnow() - timedelta(minutes=1))
        db.add(live)
        db.commit()
        return uid, old.id, live.id
    finally:
        db.close()


def _cleanup(login=LOGIN):
    db = SessionLocal()
    try:
        ids = [a.id for a in db.query(MT5Account).filter(MT5Account.login == login).all()]
        if ids:
            db.query(Trade).filter(Trade.account_id.in_(ids)).delete(synchronize_session=False)
            db.query(MT5Account).filter(MT5Account.id.in_(ids)).delete(synchronize_session=False)
        db.commit()
    finally:
        db.close()


def test_a_heartbeat_for_a_login_on_two_rows_goes_to_the_live_row_and_says_so(user_client):
    _cleanup()
    uid, old_id, live_id = _two_rows()
    try:
        key = _key(user_client)
        for _ in range(2):
            r = user_client.post("/api/v1/heartbeat/account", headers={"Authorization": f"Bearer {key}"},
                                 json={"account_login": LOGIN, "balance": 1234.5, "equity": 1234.5})
            assert r.status_code == 200, r.text
        r = user_client.post("/api/v1/heartbeat/trade", headers={"Authorization": f"Bearer {key}"},
                             json={"account_login": LOGIN, "ticket": "DB07-T1", "symbol": "GOLD", "direction": "BUY",
                                   "lots": 0.1, "entry_price": 100.0})
        assert r.status_code == 200, r.text
        db = SessionLocal()
        try:
            old, live = db.get(MT5Account, old_id), db.get(MT5Account, live_id)
            assert live.balance == 1234.5 and old.balance == 0.0          # the live row took the beat
            assert old.last_heartbeat_at < live.last_heartbeat_at
            assert db.query(Trade).filter_by(ticket="DB07-T1").one().account_id == live_id
            notes = db.query(AuditLog).filter_by(user_id=uid, action="mt5_login_ambiguous").all()
            assert len(notes) == 1, [n.detail for n in notes]            # visible, and once — not once a beat
            assert f"#{live_id}" in notes[0].detail and f"#{old_id}" in notes[0].detail and LOGIN in notes[0].detail
        finally:
            db.close()
    finally:
        _cleanup()


def test_the_rule_is_written_down_and_does_not_depend_on_row_order():
    from app.services.account_resolve import RULE, pick

    now = utcnow()

    def acc(i, hb, status="active", server="s"):
        return MT5Account(id=i, user_id=1, broker="b", server=server, login="L", status=status, last_heartbeat_at=hb)

    a, b = acc(1, now - timedelta(days=3)), acc(2, now)
    assert pick([a, b]) is b and pick([b, a]) is b                       # newest heartbeat
    never, beat = acc(3, None), acc(4, now - timedelta(days=300))
    assert pick([never, beat]) is beat                                    # a row that never beat is last
    off, on = acc(5, None, status="inactive"), acc(6, None)
    assert pick([off, on]) is on                                          # then the active one
    assert pick([acc(8, None), acc(7, None)]).id == 7                     # then the lowest id
    other = acc(9, now, server="Other-Server")
    assert pick([other, a], server=" S ") is a                            # a named server narrows first
    assert pick([other, a], server="nobody-has-this") is other            # ... unless no row carries it
    assert pick([]) is None
    assert "newest heartbeat" in RULE


def test_the_same_server_and_login_is_not_registered_twice_by_one_user(admin_client):
    _cleanup("DB07REG")
    form = {"broker": "DB07", "server": "DB07-Live", "login": "DB07REG", "password": "pw", "account_name": "first"}
    try:
        assert admin_client.post("/mt5/add", data=form, follow_redirects=False).status_code == 302
        r = admin_client.post("/mt5/add", data={**form, "server": " db07-live ", "account_name": "second"},
                              follow_redirects=False)
        assert r.status_code == 302
        said = unquote(r.headers["location"])
        assert "NOT ADDED" in said and "DB07REG" in said and "first" in said and "already" in said
        db = SessionLocal()
        try:
            rows = db.query(MT5Account).filter_by(login="DB07REG").all()
            assert [a.account_name for a in rows] == ["first"]
            refusals = [a for a in db.query(AuditLog).filter_by(action="mt5_connect").all()
                        if "add REFUSED" in a.detail and "DB07REG" in a.detail]
            assert len(refusals) == 1
        finally:
            db.close()
        # another server is another account
        assert "error" not in admin_client.post("/mt5/add", data={**form, "server": "DB07-Other"},
                                                follow_redirects=False).headers["location"]
    finally:
        _cleanup("DB07REG")
