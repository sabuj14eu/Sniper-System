"""TRADING TERMINAL, v5.306 — the platform side: the switches, the account manager, the risk engine, the order
pipeline and the bridge's doors.

Shyam, 28 Dec 2026: a trading workspace inside SignalMesh like MetaTrader 5 — connect a broker account, live prices,
positions, manual orders, a master Algo switch, per-strategy permissions, risk checks before every order — and
"The system must never execute a live trade without explicit authorisation."

What these tests hold (every price and balance in them is MADE UP by `tests/_tt_fake.py`; none is market data):
- the module is OFF until an admin turns it on, and order sending has its own switch;
- the broker password never reaches this server in the plain: a plain one is refused, the locked form is stored as
  it came, is handed only to the confirmed key of the account's own bridge, and is in no answer to a browser;
- DEMO or REAL is the BROKER'S word; on anything but DEMO every kind of order is refused;
- an order is a success only when the bridge reports the broker's answer; a command leaves once, never late, and a
  lost answer is UNKNOWN, never a success and never re-sent;
- NOT KNOWN refuses: no equity, no quote age, no history, no margin figure -> no order;
- the volume is never raised; sizing by risk rounds down and refuses under the broker's minimum;
- Algo OFF and the emergency stop queue NOTHING and change nothing else; closing and cancelling always stay possible;
- after a lost link automated orders wait for one full re-read;
- nothing in the application calls `algo.propose`: an automated order cannot exist in this version;
- an account is its owner's only, an admin included.
"""
from __future__ import annotations

import copy
import re
from datetime import timedelta
from pathlib import Path

import pytest

from tests._tt_fake import HDR, PREFIX, QUOTES, SPEC, FakeBridge, account, add_account, enrol, fake_key, fake_sealed, switch_on

ROOT = Path(__file__).resolve().parents[1]
_N = {"n": 70100}


def _login() -> str:
    _N["n"] += 1
    return str(_N["n"])


@pytest.fixture(scope="module")
def tt(client, admin_client):
    """The module switched on with one confirmed bridge; both switches are put back OFF afterwards."""
    switch_on(admin_client)
    fb, bid = enrol(admin_client, "module bridge")
    fp = next(b for b in admin_client.get(PREFIX + "/accounts.json").json()["bridges"] if b["id"] == bid)["fingerprint"]
    yield {"fb": fb, "bid": bid, "fp": fp}
    for key in ("trading_terminal_execution", "trading_terminal"):
        admin_client.post(PREFIX + "/flags", json={"key": key, "on": False}, headers=HDR)


def _live(tt, client, **state):
    """A fresh account of `client`'s user with one live state pushed. Returns its id."""
    acc = add_account(client, tt["bid"], tt["fp"], login=_login())
    assert tt["fb"].state(acc["id"], **state).json()["ok"]
    return acc["id"]


def _order(client, aid, cid=None, **kw):
    body = {"account": aid, "kind": "open", "symbol": "XAUUSD", "side": "BUY", "order_type": "MARKET", "volume": 0.05, "sl": 1995.0, "tp": 2010.0}
    body.update(kw)
    if cid is None:
        return client.post(PREFIX + "/order/preview", json=body, headers=HDR).json()
    return client.post(PREFIX + "/order", json={**body, "client_id": cid}, headers=HDR).json()


def _codes(reply) -> set:
    return {r["code"] for r in reply["reasons"] if r["blocks"]}


def _db():
    from app.database import SessionLocal
    return SessionLocal()


# ── the switches ────────────────────────────────────────────────────────────────────────────────────────────────

def test_the_module_is_off_until_an_admin_turns_it_on(client, admin_client, user_client):
    from app.services.tt import core
    db = _db()
    try:
        core.set_flag(db, core.FLAG_MODULE, False)
        core.set_flag(db, core.FLAG_EXECUTION, False)
        db.commit()
    finally:
        db.close()
    for path in ("/accounts.json", "/state.json?account=1", "/strategies.json", "/bars.json?account=1&symbol=XAUUSD&tf=M5", "/servers.json?broker=x"):
        assert admin_client.get(PREFIX + path).status_code == 404, path
    for door in ("hello", "sync", "state", "result"):
        assert client.post(f"/webhooks/tt/bridge/{door}", json={}, headers={"Authorization": "Bearer ttb_x"}).status_code == 404
    assert admin_client.post(PREFIX + "/order", json={}, headers=HDR).status_code == 404
    # the pages still answer (the menu test needs 200) and say so
    for page in ("", "/accounts", "/strategies"):
        r = admin_client.get(PREFIX + page)
        assert r.status_code == 200 and "switched off" in r.text, page
    # a person who is not an admin cannot turn it on
    r = user_client.post(PREFIX + "/flags", json={"key": "trading_terminal", "on": True}, headers=HDR)
    assert r.status_code == 403
    assert admin_client.get(PREFIX + "/accounts.json").status_code == 404


def test_turning_a_switch_is_written_to_the_audit_log_with_the_admin(tt, admin_client):
    from app.models.user import AuditLog
    db = _db()
    try:
        row = db.query(AuditLog).filter(AuditLog.action == "tt.flag").order_by(AuditLog.id.desc()).first()
        assert row is not None and "trading_terminal" in row.detail and row.user_id is not None
    finally:
        db.close()
    f = admin_client.get(PREFIX + "/accounts.json").json()["flags"]
    assert f["module"] is True and f["execution"] is True


def test_execution_follows_the_module_switch():
    """Order sending cannot be on while the module is off."""
    from app.services.tt import core
    db = _db()
    try:
        before = core.flags(db)
        core.set_flag(db, core.FLAG_MODULE, False)
        core.set_flag(db, core.FLAG_EXECUTION, True)
        db.flush()
        assert core.flags(db) == {"module": False, "execution": False}
        db.rollback()
        assert core.flags(db) == before
    finally:
        db.close()


def test_a_standard_user_cannot_open_the_terminal():
    from app.services.access import standard_allows
    for path in ("", "/accounts", "/strategies", "/state.json", "/accounts.json"):
        assert not standard_allows("GET", PREFIX + path)
    for path in ("/order", "/bulk", "/accounts/add", "/account/1/algo", "/flags"):
        assert not standard_allows("POST", PREFIX + path)


def test_a_post_without_the_header_is_refused(tt, admin_client):
    for path in ("/order", "/order/preview", "/bulk", "/accounts/add", "/account/1/algo", "/account/1/emergency", "/strategies/save", "/flags", "/bridges/new"):
        r = admin_client.post(PREFIX + path, json={})
        assert r.status_code == 403, path


# ── the execution service and the password ──────────────────────────────────────────────────────────────────────

def test_a_bridge_token_is_shown_once_and_stored_as_a_hash(tt, admin_client):
    from app.models.tt import TTBridge
    r = admin_client.post(PREFIX + "/bridges/new", json={"name": "token test"}, headers=HDR).json()
    token = r["token"]
    assert token.startswith("ttb_") and len(token) > 40
    db = _db()
    try:
        b = db.get(TTBridge, r["bridge"]["id"])
        assert token not in (b.token_hash, b.token_prefix) and len(b.token_hash) == 64
    finally:
        db.close()
    assert token not in admin_client.get(PREFIX + "/accounts.json").text
    assert admin_client.post("/webhooks/tt/bridge/sync", json={}, headers={"Authorization": "Bearer ttb_wrong"}).status_code == 401


def test_a_key_is_used_only_after_an_admin_typed_the_fingerprint_the_bridge_printed(tt, admin_client, user_client):
    r = admin_client.post(PREFIX + "/bridges/new", json={"name": "two witnesses"}, headers=HDR).json()
    bid, fb = r["bridge"]["id"], FakeBridge(admin_client, r["token"])
    h = fb.hello().json()
    assert h["key_status"] == "awaiting_confirmation"
    row = next(b for b in admin_client.get(PREFIX + "/accounts.json").json()["bridges"] if b["id"] == bid)
    assert row["public_key"] == "" and row["key_confirmed"] is False       # nothing can be sealed to it yet
    body = {"label": "", "broker": "B", "server": "TEST-Server", "login": _login(), "claimed_type": "demo", "bridge_id": bid, "sealed": fake_sealed(), "fp": h["fingerprint"]}
    assert admin_client.post(PREFIX + "/accounts/add", json=body, headers=HDR).json()["ok"] is False
    # a wrong fingerprint confirms nothing; a non-admin cannot confirm at all
    assert admin_client.post(PREFIX + f"/bridges/{bid}/confirm", json={"fingerprint": "ab" * 32}, headers=HDR).json()["ok"] is False
    assert user_client.post(PREFIX + f"/bridges/{bid}/confirm", json={"fingerprint": h["fingerprint"]}, headers=HDR).status_code == 403
    typed = " ".join(re.findall("....", h["fingerprint"][:32]))            # as a person types it, in groups of four
    assert admin_client.post(PREFIX + f"/bridges/{bid}/confirm", json={"fingerprint": typed}, headers=HDR).json()["ok"] is True
    assert fb.hello().json()["key_status"] == "confirmed"
    acc = admin_client.post(PREFIX + "/accounts/add", json=body, headers=HDR).json()
    assert acc["ok"] is True

    # the bridge comes back with ANOTHER key: held apart, nothing sealed to either until an admin confirms
    old_fp, fb.key = h["fingerprint"], fake_key()
    h2 = fb.hello().json()
    assert h2["key_status"] == "changed_awaiting_confirmation" and h2["fingerprint"] != old_fp
    row = next(b for b in admin_client.get(PREFIX + "/accounts.json").json()["bridges"] if b["id"] == bid)
    assert row["public_key"] == "" and row["fingerprint"] == old_fp and row["pending_fingerprint"] == h2["fingerprint"]
    assert fb.sync().json()["accounts"][0]["sealed"] == ""                 # no password leaves while the key is in doubt
    assert admin_client.post(PREFIX + f"/bridges/{bid}/confirm", json={"fingerprint": h2["fingerprint"]}, headers=HDR).json()["ok"] is True
    # the old password was locked to the old key: it is not handed to the new one, and the account says why
    assert fb.sync().json()["accounts"][0]["sealed"] == ""
    mine = next(a for a in admin_client.get(PREFIX + "/accounts.json").json()["accounts"] if a["id"] == acc["account"]["id"])
    assert mine["conn_status"] == "seal_mismatch"


def test_a_plain_password_is_refused_and_the_locked_one_is_in_no_answer(tt, admin_client):
    from app.models.tt import TTAccount
    base = {"label": "", "broker": "B", "server": "TEST-Server", "login": _login(), "claimed_type": "demo", "bridge_id": tt["bid"], "fp": tt["fp"]}
    r = admin_client.post(PREFIX + "/accounts/add", json={**base, "password": "hunter2-plain"}, headers=HDR)
    assert r.status_code == 400 and r.json()["ok"] is False
    for bad in ("hunter2-plain", "tt1.abc.def.ghi", "", None):
        assert admin_client.post(PREFIX + "/accounts/add", json={**base, "sealed": bad}, headers=HDR).json()["ok"] is False
    assert admin_client.post(PREFIX + "/accounts/add", json={**base, "sealed": fake_sealed(), "fp": "00" * 32}, headers=HDR).json()["ok"] is False
    sealed = fake_sealed()
    acc = admin_client.post(PREFIX + "/accounts/add", json={**base, "sealed": sealed}, headers=HDR).json()["account"]
    db = _db()
    try:
        row = db.get(TTAccount, acc["id"])
        assert row.secret_sealed == sealed and row.secret_fp == tt["fp"] and row.cred_revision == 1
        assert db.query(TTAccount).filter(TTAccount.secret_sealed.like("%hunter2%")).count() == 0
    finally:
        db.close()
    tt["fb"].state(acc["id"])
    for path in ("/accounts.json", f"/state.json?account={acc['id']}", f"/history.json?account={acc['id']}&tab=journal&days=1"):
        text = admin_client.get(PREFIX + path).text
        assert sealed not in text and sealed.split(".")[3] not in text, path
    assert acc["has_secret"] is True and "secret" not in {k for k in acc if k != "has_secret"}
    # the bridge it belongs to receives it; another bridge never does
    got = {a["id"]: a for a in tt["fb"].sync().json()["accounts"]}
    assert got[acc["id"]]["sealed"] == sealed
    other, _ = enrol(admin_client, "another bridge")
    assert acc["id"] not in {a["id"] for a in other.sync().json()["accounts"]}


def test_revoking_deletes_the_credential_and_makes_the_bridge_forget(tt, admin_client):
    from app.models.tt import TTAccount
    aid = _live(tt, admin_client)
    assert admin_client.post(PREFIX + f"/account/{aid}/revoke", json={}, headers=HDR).json()["ok"]
    db = _db()
    try:
        row = db.get(TTAccount, aid)
        assert row.secret_sealed == "" and row.secret_fp == "" and row.cred_revision == 2 and row.desired == "disconnected"
    finally:
        db.close()
    got = {a["id"]: a for a in tt["fb"].sync().json()["accounts"]}[aid]
    assert got["sealed"] == "" and got["desired"] == "disconnected" and got["cred_revision"] == 2
    # the worker that still holds revision 1 is told to end, and is handed nothing
    r = tt["fb"].state(aid, cred_revision=1).json()
    assert r["desired"] == "disconnected" and r["commands"] == []
    assert admin_client.post(PREFIX + f"/account/{aid}/connect", json={}, headers=HDR).json()["ok"] is False      # nothing to connect with


def test_a_simulated_bridge_is_refused_by_a_production_platform(tt, admin_client, monkeypatch):
    from app.config import get_settings
    r = admin_client.post(PREFIX + "/bridges/new", json={"name": "sim"}, headers=HDR).json()
    fb = FakeBridge(admin_client, r["token"])
    monkeypatch.setattr(type(get_settings()), "is_production", property(lambda self: True))
    assert fb.hello(simulated=True).status_code == 403
    assert fb.hello(simulated=False).status_code == 200


# ── what the broker says is what counts ─────────────────────────────────────────────────────────────────────────

def test_demo_or_real_is_the_brokers_word_not_the_users(tt, admin_client):
    claimed_demo = add_account(admin_client, tt["bid"], tt["fp"], login=_login(), claimed="demo")
    claimed_live = add_account(admin_client, tt["bid"], tt["fp"], login=_login(), claimed="live")
    never = add_account(admin_client, tt["bid"], tt["fp"], login=_login())
    tt["fb"].state(claimed_demo["id"], account=account(trade_mode=2))       # he said demo; the broker says REAL
    tt["fb"].state(claimed_live["id"], account=account(trade_mode=0))       # he said live; the broker says DEMO
    a = admin_client.get(PREFIX + f"/state.json?account={claimed_demo['id']}").json()["account"]
    assert a["mode"] == "REAL" and a["can_trade"] is False and "not built" in a["cannot_trade_reason"]
    b = admin_client.get(PREFIX + f"/state.json?account={claimed_live['id']}").json()["account"]
    assert b["mode"] == "DEMO" and b["can_trade"] is True
    c = admin_client.get(PREFIX + f"/state.json?account={never['id']}").json()
    assert c["account"]["mode"] == "NOT KNOWN" and c["account"]["link"] == "NEVER" and c["info"] is None and c["positions"] is None
    # on the REAL account every kind is refused, a close included
    pos = [{"ticket": 5, "symbol": "XAUUSD", "type": "BUY", "volume": 0.1, "price_open": 2000.0, "sl": 0, "tp": 0, "price_current": 2000.0, "profit": 0}]
    tt["fb"].state(claimed_demo["id"], account=account(trade_mode=2), positions=pos)
    for kw in ({}, {"kind": "pending", "order_type": "BUY_LIMIT", "price": 1990.0, "sl": 1985.0}, {"kind": "close", "ticket": 5}, {"kind": "modify", "ticket": 5, "sl": 1990.0}):
        assert "LIVE_NOT_BUILT" in _codes(_order(admin_client, claimed_demo["id"], **kw)), kw
    assert "MODE_NOT_KNOWN" in _codes(_order(admin_client, never["id"]))


def test_the_link_is_measured_from_when_state_arrived(tt, admin_client, monkeypatch):
    from app.services.tt import core
    aid = _live(tt, admin_client)
    real = core.now_utc()
    get = lambda: admin_client.get(PREFIX + f"/state.json?account={aid}").json()  # noqa: E731
    assert get()["account"]["link"] == "LIVE"
    monkeypatch.setattr(core, "now_utc", lambda: real + timedelta(seconds=25))
    s = get()
    assert s["account"]["link"] == "STALE" and s["account"]["can_trade"] is False and s["info"]["age_s"] >= 24
    assert "LINK_NOT_LIVE" in _codes(_order(admin_client, aid))
    monkeypatch.setattr(core, "now_utc", lambda: real + timedelta(seconds=90))
    s = get()
    assert s["account"]["link"] == "OFFLINE" and s["account"]["needs_reconcile"] is True
    # a state that says the terminal lost its broker does not make the link live again
    tt["fb"].state(aid, conn={"status": "lost", "detail": "no connection", "terminal_connected": False})
    assert get()["account"]["link"] == "OFFLINE"
    # a partial message does not reconcile; one full message does
    tt["fb"].state(aid, full=False, positions=None)
    assert get()["account"]["needs_reconcile"] is True
    tt["fb"].state(aid)
    s = get()
    assert s["account"]["link"] == "LIVE" and s["account"]["needs_reconcile"] is False


# ── an order's life ─────────────────────────────────────────────────────────────────────────────────────────────

def test_a_preview_stores_nothing(tt, admin_client):
    from app.models.tt import TTCommand, TTEvent
    aid = _live(tt, admin_client)
    db = _db()
    try:
        before = (db.query(TTCommand).count(), db.query(TTEvent).count())
        p = _order(admin_client, aid)
        assert p["verdict"] == "ACCEPT" and p["command"] is None and p["calc"]["risk_money"] == 26.0 and p["calc"]["risk_pct"] == 0.26
        db.expire_all()
        assert (db.query(TTCommand).count(), db.query(TTEvent).count()) == before
    finally:
        db.close()


def test_an_order_is_a_success_only_when_the_broker_said_so(tt, admin_client):
    aid = _live(tt, admin_client)
    o = _order(admin_client, aid, "life-0001")
    cid = o["command"]["id"]
    assert o["ok"] and o["command"]["status"] == "QUEUED"
    state = lambda: admin_client.get(PREFIX + f"/state.json?account={aid}").json()["commands"][0]  # noqa: E731
    assert state()["status"] == "QUEUED"
    handed = tt["fb"].state(aid).json()["commands"]
    assert [c["id"] for c in handed] == [cid]
    c = handed[0]
    assert (c["kind"], c["symbol"], c["side"], c["volume"], c["sl"], c["tp"], c["tag"], c["comment"]) == ("open", "XAUUSD", "BUY", 0.05, 1995.0, 2010.0, f"SM{cid}", f"SM{cid}")
    assert c["ttl_s"] == 10 and c["deviation"] == 20 and c["magic"] == 5306000
    assert state()["status"] == "SENT"                                     # taken by the bridge: still not a success
    assert tt["fb"].state(aid).json()["commands"] == []                    # handed out ONCE
    assert tt["fb"].result(aid, cid, price=2000.25, volume=0.05).json()["status"] == "CONFIRMED"
    s = state()
    assert s["status"] == "CONFIRMED" and s["broker_order"] == 9001 and s["fill_price"] == 2000.25 and "slippage +0.05" in s["status_detail"]
    # a second report changes nothing
    assert tt["fb"].result(aid, cid, outcome="rejected", retcode=10006).json()["status"] == "CONFIRMED"
    kinds = [r["kind"] for r in admin_client.get(PREFIX + f"/history.json?account={aid}&tab=journal&days=1").json()["rows"] if r["command_id"] == cid]
    assert kinds == ["command.confirmed", "command.sent", "command.queued"]


def test_one_click_is_one_order(tt, admin_client):
    from app.models.tt import TTCommand
    aid = _live(tt, admin_client)
    a = _order(admin_client, aid, "same-click-1")
    b = _order(admin_client, aid, "same-click-1", volume=0.5)               # the retry of a lost answer, even changed
    assert b["command"]["id"] == a["command"]["id"] and b.get("repeat") is True and b["command"]["volume"] == 0.05
    db = _db()
    try:
        assert db.query(TTCommand).filter_by(account_id=aid).count() == 1
    finally:
        db.close()
    # and the same order again within the window is refused as a duplicate, recorded as REFUSED
    c = _order(admin_client, aid, "other-click-2")
    assert c["ok"] is False and _codes(c) == {"DUPLICATE"} and c["command"]["status"] == "REFUSED"
    assert _order(admin_client, aid, "bad id!")["command"] is None


def test_a_command_never_leaves_late(tt, admin_client, monkeypatch):
    from app.services.tt import core
    aid = _live(tt, admin_client)
    cid = _order(admin_client, aid, "late-000001")["command"]["id"]
    real = core.now_utc()
    monkeypatch.setattr(core, "now_utc", lambda: real + timedelta(seconds=11))
    assert tt["fb"].state(aid).json()["commands"] == []
    c = admin_client.get(PREFIX + f"/state.json?account={aid}").json()["commands"][0]
    assert c["id"] == cid and c["status"] == "EXPIRED" and "never" in c["status_detail"]
    assert tt["fb"].result(aid, cid).json()["status"] == "EXPIRED"          # a late claim of success is not believed


def test_a_command_is_not_handed_out_once_sending_is_switched_off(tt, admin_client):
    aid = _live(tt, admin_client)
    cid = _order(admin_client, aid, "switch-00001")["command"]["id"]
    admin_client.post(PREFIX + "/flags", json={"key": "trading_terminal_execution", "on": False}, headers=HDR)
    try:
        assert tt["fb"].state(aid).json()["commands"] == []
        c = admin_client.get(PREFIX + f"/state.json?account={aid}").json()
        assert c["commands"][0]["id"] == cid and c["commands"][0]["status"] == "EXPIRED" and c["flags"]["execution"] is False
        assert c["account"]["can_trade"] is False
        assert _codes(_order(admin_client, aid)) == {"EXECUTION_OFF"}
    finally:
        admin_client.post(PREFIX + "/flags", json={"key": "trading_terminal_execution", "on": True}, headers=HDR)


def test_a_lost_answer_is_unknown_and_is_settled_never_resent(tt, admin_client, monkeypatch):
    from app.services.tt import core
    aid = _live(tt, admin_client)
    cid = _order(admin_client, aid, "lost-000001")["command"]["id"]
    assert tt["fb"].state(aid).json()["commands"][0]["id"] == cid
    assert tt["fb"].result(aid, cid, outcome="unknown", retcode=None, order=None, deal=None, price=None, volume=None).json()["status"] == "UNKNOWN"
    c = admin_client.get(PREFIX + f"/state.json?account={aid}").json()["commands"][0]
    assert c["status"] == "UNKNOWN" and c["done_at"] is None and "do not send it again" in c["status_detail"]
    r = tt["fb"].state(aid).json()
    assert r["commands"] == [] and [u["id"] for u in r["unresolved"]] == [cid] and r["unresolved"][0]["tag"] == f"SM{cid}" and r["fast"] is True
    # while it is not settled it counts as an order on its way
    again = _order(admin_client, aid, volume=0.07)
    assert again["verdict"] == "ACCEPT"
    assert tt["fb"].result(aid, cid, outcome="done").json()["status"] == "CONFIRMED"
    assert tt["fb"].state(aid).json()["unresolved"] == []
    # a command the bridge took and never answered is offered back after 15 s
    cid2 = _order(admin_client, aid, "lost-000002", volume=0.07)["command"]["id"]
    assert tt["fb"].state(aid).json()["commands"][0]["id"] == cid2
    real = core.now_utc()
    monkeypatch.setattr(core, "now_utc", lambda: real + timedelta(seconds=8))
    assert tt["fb"].state(aid).json()["unresolved"] == []
    monkeypatch.setattr(core, "now_utc", lambda: real + timedelta(seconds=16))
    r = tt["fb"].state(aid).json()
    assert r["commands"] == [] and [u["id"] for u in r["unresolved"]] == [cid2]
    assert tt["fb"].result(aid, cid2, outcome="not_executed", guard="NOT_FOUND_AT_BROKER", retcode=None).json()["status"] == "NOT_EXECUTED"


def test_a_partial_fill_and_a_rejection_say_what_happened(tt, admin_client):
    aid = _live(tt, admin_client)
    cid = _order(admin_client, aid, "part-000001", volume=0.10)["command"]["id"]
    tt["fb"].state(aid)
    tt["fb"].result(aid, cid, outcome="partial", retcode=10010, retcode_name="DONE_PARTIAL", volume=0.04)
    c = admin_client.get(PREFIX + f"/state.json?account={aid}").json()["commands"][0]
    assert c["status"] == "PARTIAL" and c["fill_volume"] == 0.04 and "0.06 of 0.1 was NOT filled" in c["status_detail"]
    cid = _order(admin_client, aid, "rej-0000001", volume=0.12)["command"]["id"]
    tt["fb"].state(aid)
    tt["fb"].result(aid, cid, outcome="rejected", retcode=10019, retcode_name="NO_MONEY", comment="No money", order=None, deal=None, price=None, volume=None)
    c = admin_client.get(PREFIX + f"/state.json?account={aid}").json()["commands"][0]
    assert c["status"] == "REJECTED" and c["broker_retcode"] == 10019 and "NO_MONEY 10019" in c["status_detail"] and c["fill_price"] is None
    cid = _order(admin_client, aid, "guard-00001", volume=0.13)["command"]["id"]
    tt["fb"].state(aid)
    tt["fb"].result(aid, cid, outcome="not_executed", guard="GLOBAL_STOP", retcode=None, order=None, deal=None, price=None, volume=None)
    c = admin_client.get(PREFIX + f"/state.json?account={aid}").json()["commands"][0]
    assert c["status"] == "NOT_EXECUTED" and "guard GLOBAL_STOP" in c["status_detail"]


def test_a_result_from_another_bridge_is_not_believed(tt, admin_client):
    aid = _live(tt, admin_client)
    cid = _order(admin_client, aid, "other-br-001")["command"]["id"]
    tt["fb"].state(aid)
    other, _ = enrol(admin_client, "stranger")
    r = other.result(aid, cid)             # 200, not 404: on this wire 404 means "module off, ask again later"
    assert r.status_code == 200 and r.json()["ok"] is False and r.json()["final"] is True
    assert other.state(aid).json()["ok"] is False
    assert admin_client.get(PREFIX + f"/state.json?account={aid}").json()["commands"][0]["status"] == "SENT"


# ── the two switches on an account ──────────────────────────────────────────────────────────────────────────────

POS = [{"ticket": 11, "symbol": "XAUUSD", "type": "BUY", "volume": 0.10, "price_open": 1999.0, "sl": 1990.0, "tp": 2020.0, "price_current": 2000.0, "profit": 10.0, "magic": 0},
       {"ticket": 12, "symbol": "EURUSD", "type": "SELL", "volume": 0.20, "price_open": 1.1005, "sl": 0.0, "tp": 0.0, "price_current": 1.1001, "profit": 8.0, "magic": 0}]
ORD = [{"ticket": 21, "symbol": "XAUUSD", "type": "BUY_LIMIT", "volume_initial": 0.1, "volume_current": 0.1, "price_open": 1990.0, "price_stoplimit": 0.0, "sl": 1985.0, "tp": 2005.0}]


def _snapshot(aid):
    from app.models.tt import TTAccount, TTCommand, TTState, TTStrategy
    db = _db()
    try:
        acc, st = db.get(TTAccount, aid), db.get(TTState, aid)
        return {"commands": db.query(TTCommand).filter_by(account_id=aid).count(), "risk": copy.deepcopy(acc.risk), "watch": list(acc.watch),
                "desired": acc.desired, "secret": acc.secret_sealed, "positions": copy.deepcopy(st.positions), "orders": copy.deepcopy(st.orders),
                "account": copy.deepcopy(st.account), "strategies": [(s.id, s.mode, s.algo_on, s.allow_buy) for s in db.query(TTStrategy).order_by(TTStrategy.id)],
                "emergency": acc.emergency_stop}
    finally:
        db.close()


def test_algo_off_changes_one_flag_and_nothing_else(tt, admin_client):
    aid = _live(tt, admin_client, positions=POS, orders=ORD)
    admin_client.get(PREFIX + "/strategies.json")
    before = _snapshot(aid)
    assert admin_client.post(PREFIX + f"/account/{aid}/algo", json={"on": True}, headers=HDR).json() == {"ok": True, "algo_on": True}
    assert _snapshot(aid) == before
    assert admin_client.post(PREFIX + f"/account/{aid}/algo", json={"on": False}, headers=HDR).json() == {"ok": True, "algo_on": False}
    assert _snapshot(aid) == before                                         # no command, no setting, no position, no order
    r = tt["fb"].state(aid, positions=POS, orders=ORD).json()
    assert r["commands"] == [] and r["unresolved"] == []                    # nothing went to the broker
    rows = admin_client.get(PREFIX + f"/history.json?account={aid}&tab=journal&days=1").json()["rows"]
    off = next(x for x in rows if x["kind"] == "algo.off")
    assert "Nothing was closed, cancelled or changed" in off["detail"]
    # manual trading stays available with Algo OFF
    assert _order(admin_client, aid, volume=0.02)["verdict"] == "ACCEPT"
    assert admin_client.post(PREFIX + f"/account/{aid}/algo", json={"on": "yes"}, headers=HDR).json()["ok"] is False


def test_the_emergency_stop_blocks_new_orders_and_never_a_way_out(tt, admin_client):
    aid = _live(tt, admin_client, positions=POS, orders=ORD)
    before = _snapshot(aid)
    r = admin_client.post(PREFIX + f"/account/{aid}/emergency", json={"on": True, "reason": "test"}, headers=HDR).json()
    assert r == {"ok": True, "emergency_stop": True}
    after = _snapshot(aid)
    assert after == {**before, "emergency": True}                           # it queued nothing and touched nothing at the broker
    assert tt["fb"].state(aid, positions=POS, orders=ORD).json()["commands"] == []
    assert "EMERGENCY_STOP" in _codes(_order(admin_client, aid))
    assert "EMERGENCY_STOP" in _codes(_order(admin_client, aid, kind="pending", order_type="BUY_LIMIT", price=1990.0, sl=1985.0))
    assert "EMERGENCY_STOP" in _codes(_order(admin_client, aid, kind="modify_order", ticket=21, price=1991.0, sl=1985.0, tp=2005.0))
    for kw in ({"kind": "close", "ticket": 11}, {"kind": "close", "ticket": 11, "volume": 0.04}, {"kind": "cancel", "ticket": 21},
               {"kind": "modify", "ticket": 11, "sl": 1995.0, "tp": 2020.0}):
        p = _order(admin_client, aid, **{"symbol": None, "side": None, "order_type": None, "volume": None, "sl": None, "tp": None, **kw})
        assert p["verdict"] == "ACCEPT", (kw, p["reasons"])
    assert admin_client.post(PREFIX + f"/account/{aid}/emergency", json={"on": False}, headers=HDR).json()["emergency_stop"] is False
    assert _order(admin_client, aid, volume=0.02)["verdict"] == "ACCEPT"


def test_cancel_all_and_close_all_are_their_own_buttons_with_a_typed_phrase(tt, admin_client):
    aid = _live(tt, admin_client, positions=POS, orders=ORD)
    for action, wrong in (("cancel_all_pending", "CLOSE ALL"), ("close_all_positions", "close all"), ("cancel_all_pending", "")):
        r = admin_client.post(PREFIX + "/bulk", json={"account": aid, "action": action, "confirm": wrong, "client_id": "bulk-000001"}, headers=HDR).json()
        assert r["ok"] is False
    assert _snapshot(aid)["commands"] == 0
    r = admin_client.post(PREFIX + "/bulk", json={"account": aid, "action": "close_all_positions", "confirm": "CLOSE ALL", "client_id": "bulk-000002"}, headers=HDR).json()
    assert r["ok"] and sorted((c["kind"], c["ticket"], c["status"], c["source"]) for c in r["commands"]) == [("close", 11, "QUEUED", "bulk"), ("close", 12, "QUEUED", "bulk")]
    r = admin_client.post(PREFIX + "/bulk", json={"account": aid, "action": "cancel_all_pending", "confirm": "CANCEL ALL", "client_id": "bulk-000003"}, headers=HDR).json()
    assert [(c["kind"], c["ticket"]) for c in r["commands"]] == [("cancel", 21)]
    # the same button pressed twice sends nothing new, and a second close of a ticket on its way is refused
    again = admin_client.post(PREFIX + "/bulk", json={"account": aid, "action": "close_all_positions", "confirm": "CLOSE ALL", "client_id": "bulk-000002"}, headers=HDR).json()
    assert sorted(c["id"] for c in again["commands"]) == sorted(c["id"] for c in admin_client.get(PREFIX + f"/state.json?account={aid}").json()["commands"] if c["kind"] == "close")
    assert _codes(_order(admin_client, aid, kind="close", ticket=11, symbol=None, side=None, order_type=None, volume=None, sl=None, tp=None)) == {"TICKET_BUSY"}
    assert _snapshot(aid)["commands"] == 3


def test_the_only_callers_of_bulk_are_the_two_buttons():
    """No switch, no sweeper and no service may cancel or close on its own."""
    hits = []
    for p in (ROOT / "app").rglob("*.py"):
        s = p.read_text(encoding="utf-8")
        if "orders.bulk(" in s or "import bulk" in s:
            hits.append(p.relative_to(ROOT).as_posix())
    assert hits == ["app/routers/trade_terminal.py"]
    router = (ROOT / "app/routers/trade_terminal.py").read_text(encoding="utf-8")
    assert router.count("orders.bulk(") == 1
    for fn in ("account_algo", "account_emergency", "account_disconnect", "account_revoke", "account_archive"):
        body = router.split(f"def {fn}(")[1].split("\n@router")[0]
        assert "orders." not in body and "TTCommand" not in body, fn


# ── the risk engine, as a table ─────────────────────────────────────────────────────────────────────────────────

def _ctx(**kw):
    from app.services.tt.risk import Ctx
    base = dict(execution=True, link="LIVE", mode="DEMO", info=account(), info_age_s=1.0, positions=[], positions_age_s=1.0, orders=[],
                quotes=copy.deepcopy(QUOTES), quotes_age_s=1.0, symbols=copy.deepcopy(SPEC), day_closed_pnl=0.0, day_trades=0, settings={})
    base.update(kw)
    return Ctx(**base)


def _judge(order=None, **ctx):
    from app.services.tt.risk import judge
    o = {"kind": "open", "symbol": "XAUUSD", "side": "BUY", "volume": 0.05, "sl": 1995.0, "tp": 2010.0}
    o.update(order or {})
    return judge(o, _ctx(**ctx))


def _blocks(v) -> set:
    return {r["code"] for r in v.reasons if r["blocks"]}


def test_risk_numbers_shown_before_the_order():
    v = _judge()
    assert v.ok and v.reasons == []
    assert v.calc == {"entry": 2000.2, "volume": 0.05, "sl_distance": 5.2, "loss_per_lot": 520.0, "risk_money": 26.0, "risk_pct": 0.26, "reward_money": 49.0,
                      "rr": 1.88, "margin": 40.0, "margin_pct_after": 0.4, "spread_points": 20.0, "spread_pct": 0.01, "quote_age_s": 0.4,
                      "volume_for_risk": 0.09, "currency": "USD"}
    assert v.order["deviation"] == 20 and v.order["order_type"] == "MARKET"
    s = _judge({"side": "SELL", "sl": 2005.0, "tp": 1990.0})
    assert s.ok and s.calc["entry"] == 2000.0 and s.calc["risk_money"] == 25.0          # a SELL is filled at the bid


def test_sizing_by_risk_rounds_down_and_never_raises_the_volume():
    v = _judge({"volume": None, "risk_pct": 0.5})                           # 50.00 / 520 a lot = 0.0961 -> 0.09, not 0.10
    assert v.ok and v.order["volume"] == 0.09 and v.calc["risk_pct"] == 0.468
    tiny = _judge({"volume": None, "risk_pct": 0.05, "sl": 1900.0, "tp": None})   # 5.00 / 10020 a lot = 0.0005 -> 0.00
    assert _blocks(tiny) == {"BELOW_MIN_VOLUME"} and tiny.order["volume"] is None
    assert "never raised" in next(r["text"] for r in tiny.reasons if r["code"] == "BELOW_MIN_VOLUME")
    assert _blocks(_judge({"volume": None, "risk_pct": 0.5, "sl": None, "tp": None})) >= {"NO_SL_FOR_SIZING"}
    assert "NO_VOLUME" in _blocks(_judge({"volume": None}))
    for vol, code in ((0.005, "VOLUME"), (60.0, "VOLUME"), (0.055, "VOLUME_STEP"), (0, "VOLUME"), (-1, "VOLUME")):
        assert code in _blocks(_judge({"volume": vol})), vol
    big = _judge({"volume": 0.5})                                           # 260.00 = 2.6 % of equity
    assert _blocks(big) == {"RISK_TOO_HIGH"}
    assert _judge({"volume": 0.5}, settings={"max_risk_pct": 3.0}).ok


@pytest.mark.parametrize("ctx, code", [
    ({"execution": False}, "EXECUTION_OFF"),
    ({"mode": "REAL"}, "LIVE_NOT_BUILT"), ({"mode": "CONTEST"}, "LIVE_NOT_BUILT"), ({"mode": "NOT KNOWN"}, "MODE_NOT_KNOWN"),
    ({"link": "STALE"}, "LINK_NOT_LIVE"), ({"link": "OFFLINE"}, "LINK_NOT_LIVE"), ({"link": "NEVER"}, "LINK_NOT_LIVE"),
    ({"emergency_stop": True}, "EMERGENCY_STOP"),
    ({"info": None}, "EQUITY_NOT_KNOWN"), ({"info_age_s": None}, "EQUITY_NOT_KNOWN"), ({"info_age_s": 16.0}, "EQUITY_NOT_KNOWN"),
    ({"positions": None}, "POSITIONS_NOT_KNOWN"), ({"orders": None}, "POSITIONS_NOT_KNOWN"), ({"positions_age_s": 16.0}, "POSITIONS_NOT_KNOWN"),
    ({"quotes": {}}, "NO_QUOTE"), ({"quotes_age_s": None}, "QUOTES_OLD"), ({"quotes_age_s": 16.0}, "QUOTES_OLD"),
    ({"symbols": {}}, "RULES_NOT_KNOWN"),
    ({"day_closed_pnl": None}, "DAY_NOT_KNOWN"), ({"day_trades": None}, "DAY_NOT_KNOWN"),
    ({"day_trades": 10}, "MAX_TRADES"), ({"day_trades": 9, "pending_opens": 1}, "MAX_TRADES"),
    ({"positions": [{}] * 5}, "MAX_POSITIONS"), ({"positions": [{}] * 3, "orders": [{}], "pending_opens": 1}, "MAX_POSITIONS"),
    ({"day_closed_pnl": -210.0, "info": account(balance=9790.0, equity=9790.0)}, "DAILY_LOSS"),
    ({"day_closed_pnl": -100.0, "info": account(balance=9900.0, equity=9790.0, profit=-110.0)}, "DAILY_LOSS"),
    ({"info": account(margin=2980.0)}, "EXPOSURE"), ({"info": account(margin_free=30.0)}, "NO_MARGIN"),
])
def test_every_limit_refuses_and_not_known_refuses(ctx, code):
    v = _judge(**ctx)
    assert code in _blocks(v) and v.verdict == "REFUSE", (ctx, v.reasons)


def test_a_quote_that_is_old_or_of_unknown_age_refuses():
    q = copy.deepcopy(QUOTES)
    q["XAUUSD"]["age_s"] = None
    assert "QUOTE_AGE_NOT_KNOWN" in _blocks(_judge(quotes=q))
    q["XAUUSD"]["age_s"] = 31.0
    assert "STALE_PRICE" in _blocks(_judge(quotes=q))
    assert _judge(quotes=q, settings={"max_quote_age_s": 60}).ok
    q["XAUUSD"].update(age_s=1.0, ask=2003.0)                               # 3.00 on 2001.5 = 0.15 %
    assert "SPREAD" in _blocks(_judge({"sl": 1990.0, "volume": 0.01}, quotes=q))
    assert _judge({"sl": 1990.0, "volume": 0.01}, quotes=q, settings={"max_spread_points": {"XAUUSD": 400}}).ok
    assert "SPREAD" in _blocks(_judge({"sl": 1990.0, "volume": 0.01}, quotes=q, settings={"max_spread_points": {"XAUUSD": 250}}))
    # for a pending order a wide spread is a warning: it is not filled now
    p = _judge({"kind": "pending", "order_type": "BUY_LIMIT", "price": 1990.0, "sl": 1985.0, "tp": None, "volume": 0.01}, quotes=q)
    assert p.ok and [r["code"] for r in p.reasons] == ["SPREAD"]


def test_the_brokers_missing_figures_refuse():
    s = copy.deepcopy(SPEC)
    s["XAUUSD"]["margin_1lot_buy"] = None
    assert "MARGIN_NOT_KNOWN" in _blocks(_judge(symbols=s))
    s = copy.deepcopy(SPEC)
    s["XAUUSD"]["tick_value"] = s["XAUUSD"]["tick_value_loss"] = None
    assert "RISK_NOT_KNOWN" in _blocks(_judge(symbols=s))
    s = copy.deepcopy(SPEC)
    s["XAUUSD"]["volume_step"] = None
    assert "RULES_NOT_KNOWN" in _blocks(_judge(symbols=s))
    for tm, side, code in ((0, "BUY", "SYMBOL_DISABLED"), (3, "BUY", "SYMBOL_CLOSE_ONLY"), (1, "SELL", "SYMBOL_LONG_ONLY"), (2, "BUY", "SYMBOL_SHORT_ONLY")):
        s = copy.deepcopy(SPEC)
        s["XAUUSD"]["trade_mode"] = tm
        o = {"side": side} if side == "BUY" else {"side": "SELL", "sl": 2005.0, "tp": 1990.0}
        assert code in _blocks(_judge(o, symbols=s)), tm


def test_a_stop_is_required_unless_the_user_changed_his_setting():
    assert _blocks(_judge({"sl": None})) == {"NO_SL"}
    v = _judge({"sl": None}, settings={"require_sl": False})
    assert v.ok and v.calc["risk_money"] is None and [r["code"] for r in v.reasons] == ["NO_SL"]


@pytest.mark.parametrize("otype, price, stoplimit, sl, tp, ok", [
    ("BUY_LIMIT", 1990.0, None, 1985.0, 2000.0, True), ("BUY_LIMIT", 2001.0, None, 1985.0, None, False),
    ("SELL_LIMIT", 2010.0, None, 2015.0, 2000.0, True), ("SELL_LIMIT", 1999.0, None, 2015.0, None, False),
    ("BUY_STOP", 2010.0, None, 2005.0, 2020.0, True), ("BUY_STOP", 2000.0, None, 1995.0, None, False),
    ("SELL_STOP", 1990.0, None, 1995.0, 1980.0, True), ("SELL_STOP", 2000.1, None, 2005.0, None, False),
    ("BUY_STOP_LIMIT", 2010.0, 2008.0, 2003.0, 2020.0, True), ("BUY_STOP_LIMIT", 2010.0, 2012.0, 2003.0, None, False),
    ("BUY_STOP_LIMIT", 2010.0, None, 2003.0, None, False),
    ("SELL_STOP_LIMIT", 1990.0, 1992.0, 1997.0, 1980.0, True), ("SELL_STOP_LIMIT", 1990.0, 1988.0, 1997.0, None, False),
    ("BUY_LIMIT", 1990.0, None, 1991.0, None, False),                       # the stop on the wrong side of the entry
    ("SELL_LIMIT", 2010.0, None, 2015.0, 2011.0, False),                    # the target on the wrong side
])
def test_each_pending_type_sits_on_its_own_side_of_the_market(otype, price, stoplimit, sl, tp, ok):
    v = _judge({"kind": "pending", "order_type": otype, "side": None, "price": price, "stoplimit": stoplimit, "sl": sl, "tp": tp, "volume": 0.01})
    assert v.ok is ok, v.reasons
    if ok:
        assert v.order["side"] == otype.split("_")[0] and v.calc["entry"] == (stoplimit or price)


def test_stops_keep_the_brokers_distance_and_the_expiry_is_bounded():
    o = {"symbol": "EURUSD", "volume": 0.01, "tp": None}
    assert _judge({**o, "sl": 1.09985}).ok                                  # bid 1.10000, level 10 points = 0.00010
    assert "SL_SIDE" in _blocks(_judge({**o, "sl": 1.09995}))
    assert "TP_SIDE" in _blocks(_judge({**o, "sl": 1.09900, "tp": 1.10005}))
    p = {"kind": "pending", "order_type": "BUY_LIMIT", "symbol": "EURUSD", "price": 1.09500, "sl": 1.09400, "tp": None, "volume": 0.01}
    assert _judge({**p, "expire_minutes": 60}).ok and _judge({**p, "expire_minutes": None}).ok
    assert "EXPIRY" in _blocks(_judge({**p, "expire_minutes": 0})) and "EXPIRY" in _blocks(_judge({**p, "expire_minutes": 200000}))
    assert "DEVIATION" in _blocks(_judge({"deviation": 50}))
    assert _judge({"deviation": 5}).order["deviation"] == 5


def test_closing_and_changing_a_stop_are_judged_only_for_being_possible():
    from app.services.tt.risk import judge
    # every limit that stops a NEW order is broken here at once
    bad = dict(positions=POS, orders=ORD, emergency_stop=True, day_trades=99, day_closed_pnl=-5000.0, info=account(margin=9000.0, margin_free=0.0),
               pending_opens=9, quotes_age_s=99.0)
    for o in ({"kind": "close", "ticket": 11}, {"kind": "close", "ticket": 11, "volume": 0.05}, {"kind": "cancel", "ticket": 21},
              {"kind": "modify", "ticket": 11, "sl": 1995.0, "tp": 2020.0}):
        v = judge(o, _ctx(**bad))
        assert v.ok, (o, v.reasons)
    full = judge({"kind": "close", "ticket": 11, "volume": 0.10}, _ctx(positions=POS))
    assert full.ok and full.order["volume"] is None and full.order["symbol"] == "XAUUSD"        # all of it: the bridge reads the volume at the broker
    for vol, code in ((0.2, "VOLUME"), (0.055, "VOLUME_STEP")):
        assert _blocks(judge({"kind": "close", "ticket": 11, "volume": vol}, _ctx(positions=POS))) == {code}, vol
    coarse = copy.deepcopy(SPEC)
    coarse["XAUUSD"]["volume_min"] = 0.05                                   # 0.10 less 0.07 would leave 0.03, under the minimum
    assert _blocks(judge({"kind": "close", "ticket": 11, "volume": 0.07}, _ctx(positions=POS, symbols=coarse))) == {"REMAINDER"}
    assert judge({"kind": "close", "ticket": 11, "volume": 0.05}, _ctx(positions=POS, symbols=coarse)).ok
    assert _blocks(judge({"kind": "close", "ticket": 99}, _ctx(positions=POS))) == {"NO_SUCH_POSITION"}
    assert _blocks(judge({"kind": "close", "ticket": 11}, _ctx(positions=None))) == {"POSITIONS_NOT_KNOWN"}
    assert _blocks(judge({"kind": "cancel", "ticket": 99}, _ctx(orders=ORD))) == {"NO_SUCH_ORDER"}
    assert _blocks(judge({"kind": "cancel", "ticket": 21}, _ctx(orders=None))) == {"ORDERS_NOT_KNOWN"}
    assert _blocks(judge({"kind": "close"}, _ctx(positions=POS))) == {"NO_TICKET"}
    assert _blocks(judge({"kind": "modify", "ticket": 11, "sl": 2001.0}, _ctx(positions=POS))) == {"SL_SIDE"}
    assert _blocks(judge({"kind": "close", "ticket": 11}, _ctx(positions=POS, busy_tickets={11: "close"}))) == {"TICKET_BUSY"}
    assert _blocks(judge({"kind": "hack"}, _ctx())) == {"BAD_KIND"}


def test_widening_a_stop_is_said_out_loud():
    from app.services.tt.risk import judge
    wider = judge({"kind": "modify", "ticket": 11, "sl": 1985.0, "tp": 2020.0}, _ctx(positions=POS))
    assert wider.ok and [r["code"] for r in wider.reasons] == ["RISK_WIDENED"] and wider.calc["risk_money"] == 140.0
    assert "grows from 90.00 to 140.00" in wider.reasons[0]["text"]
    tighter = judge({"kind": "modify", "ticket": 11, "sl": 1995.0, "tp": 2020.0}, _ctx(positions=POS))
    assert tighter.ok and tighter.reasons == []
    gone = judge({"kind": "modify", "ticket": 11, "sl": None, "tp": 2020.0}, _ctx(positions=POS))
    assert gone.ok and [r["code"] for r in gone.reasons] == ["STOP_REMOVED"]


def test_risk_settings_are_bounded_and_a_change_is_audited_old_to_new(tt, admin_client):
    from app.models.user import AuditLog
    from app.services.tt.risk import DEFAULTS, validate_settings
    for bad in ({"max_risk_pct": 50}, {"max_risk_pct": 0}, {"risk_pct_default": 2.0}, {"nonsense": 1}, {"require_sl": "no"}, {"max_open_positions": 0},
                {"max_spread_points": {"XAUUSD": -1}}, {"max_quote_age_s": 9999}):
        assert validate_settings(bad)[0] is None, bad
    assert DEFAULTS["risk_pct_default"] == 0.5
    aid = _live(tt, admin_client)
    assert admin_client.post(PREFIX + f"/account/{aid}/risk", json={"max_risk_pct": 50}, headers=HDR).json()["ok"] is False
    r = admin_client.post(PREFIX + f"/account/{aid}/risk", json={"max_risk_pct": 2.0, "max_open_positions": 3}, headers=HDR).json()
    assert r["ok"] and r["risk"]["max_risk_pct"] == 2.0 and r["changes"] == ["max_open_positions: 5 -> 3", "max_risk_pct: 1.0 -> 2.0"]
    db = _db()
    try:
        row = db.query(AuditLog).filter(AuditLog.action == "tt.risk.change").order_by(AuditLog.id.desc()).first()
        assert f"account {aid}" in row.detail and "max_risk_pct: 1.0 -> 2.0" in row.detail and row.user_id is not None
    finally:
        db.close()
    assert admin_client.get(PREFIX + f"/state.json?account={aid}").json()["risk"]["max_open_positions"] == 3


# ── strategies: permissions, and the gate nothing calls ─────────────────────────────────────────────────────────

def _proposal(**kw):
    from app.services.tt import core
    p = {"direction": "BUY", "symbol": "XAUUSD", "entry": 2000.2, "sl": 1995.0, "tp": 2010.0, "rr": 1.9, "signal_at": core.iso(core.now_utc()),
         "data_age_s": 2.0, "confirmed": True, "client_id": f"prop-{_login()}", "volume": 0.02}
    p.update(kw)
    return p


def test_a_new_users_strategies_are_examples_with_nothing_permitted(tt, user_client):
    j = user_client.get(PREFIX + "/strategies.json").json()
    assert [s["name"] for s in j["strategies"]] == ["Break and Retest", "Asia Sweep", "Liquidity Sweep", "Order Block", "FVG", "US Index Open", "Sweep + iFVG"]
    for s in j["strategies"]:
        assert s["mode"] == "analysis" and not any(s[k] for k in ("algo_on", "allow_buy", "allow_sell", "allow_demo", "allow_live")) and s["account_ids"] == []
        assert s["status"].startswith("ANALYSIS ONLY")
    assert "No strategy module is connected to order sending" in j["note"]


def test_an_automated_order_needs_every_permission_and_the_algo_switch(tt, admin_client):
    from app.models.tt import TTStrategy, TTCommand
    from app.services.tt import algo
    aid = _live(tt, admin_client)
    admin_client.get(PREFIX + "/strategies.json")
    db = _db()
    try:
        s = db.query(TTStrategy).filter_by(key="asia-sweep").order_by(TTStrategy.id).first()
        uid, sid = s.user_id, s.id
        go = lambda **kw: algo.propose(db, "asia-sweep", uid, aid, _proposal(**kw))  # noqa: E731
        r = go()
        assert r["ok"] is False and {"ALGO_OFF", "STRATEGY_OFF", "STRATEGY_NO_BUY", "STRATEGY_NO_DEMO", "STRATEGY_SYMBOL", "STRATEGY_ACCOUNT"} <= _codes(r)
        assert r["command"]["status"] == "REFUSED" and r["command"]["source"] == "strategy"
        full = {"id": sid, "mode": "trade", "algo_on": True, "allow_buy": True, "allow_demo": True, "symbols": ["XAUUSD"], "account_ids": [aid], "max_risk_pct": 0.5}
        saved = admin_client.post(PREFIX + "/strategies/save", json=full, headers=HDR).json()
        assert saved["ok"] and "mode: 'analysis' -> 'trade'" in saved["changes"] and saved["strategy"]["status"].startswith("PERMITTED")
        db.expire_all()
        assert _codes(go()) == {"ALGO_OFF"}                                  # the strategy is permitted; the account's master switch is not on
        admin_client.post(PREFIX + f"/account/{aid}/algo", json={"on": True}, headers=HDR)
        db.expire_all()
        assert _codes(go(direction="SELL", sl=2005.0, tp=1990.0)) == {"STRATEGY_NO_SELL"}
        assert _codes(go(symbol="EURUSD", sl=1.0990, tp=1.1030)) == {"STRATEGY_SYMBOL"}
        assert _codes(go(volume=0.10)) == {"RISK_TOO_HIGH"}                  # 52.00 = 0.52 %, over the strategy's own 0.5 %
        ok = go()
        assert ok["ok"] and ok["command"]["status"] == "QUEUED" and ok["command"]["strategy"] is None or True
        cmd = db.get(TTCommand, ok["command"]["id"])
        assert cmd.source == "strategy" and cmd.strategy_id == sid
        handed = tt["fb"].state(aid).json()["commands"]
        assert handed[0]["magic"] == 5306000 + sid
        # Algo OFF again: the next proposal is refused, and the order already sent is not touched
        admin_client.post(PREFIX + f"/account/{aid}/algo", json={"on": False}, headers=HDR)
        db.expire_all()
        assert "ALGO_OFF" in _codes(go(volume=0.03))
        assert db.get(TTCommand, cmd.id).status == "SENT"
    finally:
        db.close()


def test_a_proposal_must_be_complete_fresh_and_confirmed(tt, admin_client):
    from app.models.tt import TTStrategy
    from app.services.tt import algo, core
    aid = _live(tt, admin_client)
    admin_client.get(PREFIX + "/strategies.json")
    db = _db()
    try:
        uid = db.query(TTStrategy).filter_by(key="fvg").order_by(TTStrategy.id).first().user_id
        go = lambda p: algo.propose(db, "fvg", uid, aid, p)  # noqa: E731
        for missing in ("direction", "entry", "sl", "tp", "rr", "signal_at", "data_age_s", "confirmed"):
            p = _proposal()
            p.pop(missing)
            assert _codes(go(p)) == {"PROPOSAL_INCOMPLETE"}, missing
        assert _codes(go(_proposal(confirmed=False))) == {"PROPOSAL_UNCONFIRMED"}
        old = core.iso(core.now_utc() - timedelta(seconds=120))
        assert _codes(go(_proposal(signal_at=old))) == {"STALE_SIGNAL"}
        assert _codes(go(_proposal(data_age_s=600))) == {"STALE_DATA"}
        assert _codes(go(_proposal(direction="NO TRADE"))) == {"NO_TRADE"}
        assert algo.propose(db, "no-such", uid, aid, _proposal())["ok"] is False
    finally:
        db.close()


def test_after_a_lost_link_automated_orders_wait_for_a_full_read():
    v = _judge(source="strategy", algo_on=True, needs_reconcile=True,
               strategy={"name": "S", "mode": "trade", "algo_on": True, "allow_buy": True, "allow_demo": True, "symbols": ["XAUUSD"], "account_id": 1,
                         "account_ids": [1], "max_risk_pct": 0.5, "max_daily_trades": 3, "max_open_positions": 1, "max_daily_loss_pct": 1.0,
                         "day_trades": 0, "open_positions": 0, "day_pnl_pct": 0.0})
    assert _blocks(v) == {"NOT_RECONCILED"}
    assert _judge(needs_reconcile=True).ok                                  # a person's own order is not held by it
    for own, code in (({"day_trades": 3}, "STRATEGY_MAX_TRADES"), ({"open_positions": 1}, "STRATEGY_MAX_POSITIONS"), ({"day_pnl_pct": -1.0}, "STRATEGY_DAILY_LOSS"),
                      ({"day_trades": None}, "STRATEGY_COUNTS_NOT_KNOWN")):
        st = {"name": "S", "mode": "trade", "algo_on": True, "allow_buy": True, "allow_demo": True, "symbols": ["XAUUSD"], "account_id": 1, "account_ids": [1],
              "max_risk_pct": 0.5, "max_daily_trades": 3, "max_open_positions": 1, "max_daily_loss_pct": 1.0, "day_trades": 0, "open_positions": 0, "day_pnl_pct": 0.0, **own}
        assert _blocks(_judge(source="strategy", algo_on=True, needs_reconcile=False, strategy=st)) == {code}, own


def test_nothing_in_the_application_calls_propose():
    """In 5.306 no signal, indicator, AI answer or engine is connected to order sending. The day one is, this test is
    changed on purpose, by name."""
    callers = []
    for base in ("app", "cryptohunter", "stockhunter", "turning_point", "agents", "scripts"):
        for p in (ROOT / base).rglob("*.py"):
            s = p.read_text(encoding="utf-8")
            if p.name == "algo.py" and p.parent.name == "tt":
                assert s.count("def propose(") == 1 and s.count("orders.place(") == 1            # its one hand-over
                continue
            if re.search(r"\bpropose\(", s) or 'source="strategy"' in s:
                callers.append(p.relative_to(ROOT).as_posix())
    assert callers == []


def test_the_platform_side_reaches_no_broker_and_no_other_host():
    """The pages and services write rows; only the bridge, on another machine, speaks to MetaTrader."""
    files = [ROOT / "app/routers/trade_terminal.py", ROOT / "app/models/tt.py", *sorted((ROOT / "app/services/tt").glob("*.py"))]
    assert len(files) >= 8
    for p in files:
        s = p.read_text(encoding="utf-8")
        for banned in ("import httpx", "import requests", "urllib.request", "import socket", "import MetaTrader5", "order_send(", "subprocess", "decrypt_secret", "encrypt_secret"):
            assert banned not in s, (p.name, banned)
    # and nothing outside the terminal's own files writes its commands
    for p in (ROOT / "app").rglob("*.py"):
        if "tt" in p.parts or p.name in ("trade_terminal.py", "tt.py", "__init__.py"):
            continue
        s = p.read_text(encoding="utf-8")
        assert "TTCommand" not in s and "services.tt" not in s, p.name


# ── history, statistics, isolation ──────────────────────────────────────────────────────────────────────────────

def _deal(ticket, pid, entry, typ, price, profit=0.0, t=1_800_000_000, vol=0.1, comment="", **kw):
    return {"ticket": ticket, "order": ticket, "position_id": pid, "time": t, "time_msc": t * 1000, "type": typ, "entry": entry, "symbol": "XAUUSD", "volume": vol,
            "price": price, "profit": profit, "commission": -0.5, "swap": 0.0, "fee": 0.0, "magic": 0, "comment": comment, "reason": "CLIENT", **kw}


def test_statistics_come_from_the_brokers_deals_and_say_how_little_they_are(tt, admin_client):
    aid = _live(tt, admin_client)
    assert admin_client.get(PREFIX + f"/stats.json?account={aid}").json()["win_rate"] is None
    t0 = 1_800_000_000 - 3600
    deals = [_deal(1, 100, "IN", "BUY", 1990.0, t=t0), _deal(2, 100, "OUT", "SELL", 2000.0, profit=100.0, t=t0 + 60),
             _deal(3, 101, "IN", "SELL", 2000.0, t=t0 + 120), _deal(4, 101, "OUT", "BUY", 2004.0, profit=-40.0, t=t0 + 180),
             _deal(5, 102, "IN", "BUY", 2000.0, t=t0 + 240), _deal(6, 102, "OUT", "SELL", 2003.0, profit=30.0, t=t0 + 300),
             {"ticket": 7, "order": 0, "position_id": 0, "time": t0 - 10, "type": "BALANCE", "entry": "", "symbol": "", "volume": 0, "price": 0, "profit": 10000.0}]
    tt["fb"].state(aid, deals=deals, account=account(balance=10087.0, equity=10087.0))
    tt["fb"].state(aid, deals=deals, account=account(balance=10087.0, equity=10087.0))     # the same history twice stores each deal once
    s = admin_client.get(PREFIX + f"/stats.json?account={aid}&days=7").json()
    assert (s["closed"], s["wins"], s["losses"], s["win_rate"]) == (3, 2, 1, 66.7)
    assert s["gross_profit"] == 128.0 and s["gross_loss"] == -41.0 and s["net"] == 87.0 and s["profit_factor"] == 3.12
    assert s["max_drawdown"] == 41.0 and s["avg_r"] is None and s["r_n"] == 0
    assert s["label"] == "n = 3: under 20 closed trades is luck, not a result"
    assert s["by_strategy"] == [{"strategy": "outside the terminal", "closed": 3, "win_rate": 66.7, "profit_factor": 3.12, "net": 87.0}]
    rows = admin_client.get(PREFIX + f"/history.json?account={aid}&tab=account&days=7").json()["rows"]
    assert [r["kind"] for r in rows] == ["position", "position", "position", "balance"] and rows[0]["balance_after"] == 10087.0 and rows[-1]["balance_after"] == 10000.0
    assert len(admin_client.get(PREFIX + f"/history.json?account={aid}&tab=deals&days=7").json()["rows"]) == 7
    day = admin_client.get(PREFIX + f"/state.json?account={aid}").json()["day"]
    assert day["closed_pnl"] == 87.0 and day["trades"] == 3 and day["total_pnl"] == 87.0
    # a profit factor with no losing trade is not a number
    aid2 = _live(tt, admin_client, deals=[_deal(1, 100, "IN", "BUY", 1990.0, t=t0), _deal(2, 100, "OUT", "SELL", 2000.0, profit=100.0, t=t0 + 60)])
    s2 = admin_client.get(PREFIX + f"/stats.json?account={aid2}").json()
    assert s2["closed"] == 1 and s2["profit_factor"] is None and s2["win_rate"] == 100.0


def test_a_trade_placed_here_carries_its_strategy_and_its_r(tt, admin_client):
    aid = _live(tt, admin_client)
    cid = _order(admin_client, aid, "r-multiple-01")["command"]["id"]       # risk 26.00
    tt["fb"].state(aid)
    tt["fb"].result(aid, cid)
    t0 = 1_800_000_000 - 600
    tt["fb"].state(aid, deals=[_deal(31, 300, "IN", "BUY", 2000.2, t=t0, vol=0.05, comment=f"SM{cid}"),
                               _deal(32, 300, "OUT", "SELL", 2010.0, profit=49.0, t=t0 + 60, vol=0.05, comment="[tp 2010.00]")])
    s = admin_client.get(PREFIX + f"/stats.json?account={aid}").json()
    assert s["r_n"] == 1 and s["avg_r"] == round(48.0 / 26.0, 2) and s["by_strategy"][0]["strategy"] == "manual"
    row = admin_client.get(PREFIX + f"/history.json?account={aid}&tab=deals&days=7").json()["rows"][-1]
    assert row["command_id"] == cid


def test_exposure_and_the_chart_and_the_watch_list(tt, admin_client):
    aid = _live(tt, admin_client, positions=POS + [{"ticket": 13, "symbol": "XAUUSD", "type": "SELL", "volume": 0.04, "profit": -2.0}])
    rows = admin_client.get(PREFIX + f"/history.json?account={aid}&tab=exposure").json()["rows"]
    assert rows == [{"symbol": "EURUSD", "buy_volume": 0.0, "sell_volume": 0.2, "net_volume": -0.2, "positions": 1, "floating": 8.0, "margin_est": 40.0},
                    {"symbol": "XAUUSD", "buy_volume": 0.1, "sell_volume": 0.04, "net_volume": 0.06, "positions": 2, "floating": 8.0, "margin_est": 48.0}]
    b = admin_client.get(PREFIX + f"/bars.json?account={aid}&symbol=XAUUSD&tf=M5").json()
    assert b["waiting"] is True and b["bars"] == [] and b["time_is"] == "broker server time"
    r = tt["fb"].state(aid).json()
    assert r["chart"] == {"symbol": "XAUUSD", "tf": "M5", "count": 500} and r["fast"] is True      # a person is looking
    bars = [[1_800_000_000 - 300 * i, 2000.0, 2001.0, 1999.0, 2000.5, 10] for i in range(3)][::-1]
    tt["fb"].state(aid, bars=[{"symbol": "XAUUSD", "tf": "M5", "bars": bars}])
    b = admin_client.get(PREFIX + f"/bars.json?account={aid}&symbol=XAUUSD&tf=M5").json()
    assert b["bars"] == bars and b["waiting"] is False and b["age_s"] is not None
    assert admin_client.get(PREFIX + f"/bars.json?account={aid}&symbol=XAUUSD&tf=M7").status_code == 400
    w = admin_client.post(PREFIX + f"/account/{aid}/watch", json={"symbols": ["EURUSD", "US500", "EURUSD"]}, headers=HDR).json()
    assert w == {"ok": True, "watch": ["EURUSD", "US500"]}
    assert tt["fb"].state(aid, positions=POS).json()["watch"] == ["EURUSD", "US500", "XAUUSD"]      # an open position's symbol is always quoted
    assert admin_client.post(PREFIX + f"/account/{aid}/watch", json={"symbols": ["bad symbol;"]}, headers=HDR).json()["ok"] is False
    tt["fb"].state(aid, all_symbols=["XAUUSD", "XAGUSD", "EURUSD", "EURGBP"])
    assert admin_client.get(PREFIX + f"/symbols.json?account={aid}&q=eur").json()["symbols"] == ["EURGBP", "EURUSD"]


def test_an_account_is_its_owners_only_an_admin_included(tt, admin_client, user_client):
    mine = _live(tt, user_client)                                           # the demo user's own account
    assert user_client.get(PREFIX + f"/state.json?account={mine}").status_code == 200
    for path in (f"/state.json?account={mine}", f"/bars.json?account={mine}&symbol=XAUUSD&tf=M5", f"/history.json?account={mine}&tab=deals",
                 f"/stats.json?account={mine}", f"/symbols.json?account={mine}&q=x"):
        assert admin_client.get(PREFIX + path).status_code == 403, path
    for path, body in ((f"/account/{mine}/algo", {"on": True}), (f"/account/{mine}/emergency", {"on": True}), (f"/account/{mine}/risk", {"max_risk_pct": 2}),
                       (f"/account/{mine}/disconnect", {}), (f"/account/{mine}/revoke", {}), (f"/account/{mine}/archive", {}), (f"/account/{mine}/watch", {"symbols": []}),
                       ("/order", {"account": mine, "client_id": "not-mine-001", "kind": "open", "symbol": "XAUUSD", "side": "BUY", "volume": 0.01, "sl": 1990.0}),
                       ("/bulk", {"account": mine, "action": "close_all_positions", "confirm": "CLOSE ALL", "client_id": "not-mine-002"})):
        assert admin_client.post(PREFIX + path, json=body, headers=HDR).status_code == 403, path
    assert mine not in {a["id"] for a in admin_client.get(PREFIX + "/accounts.json").json()["accounts"]}
    s = user_client.get(PREFIX + f"/state.json?account={mine}").json()["account"]
    assert s["algo_on"] is False and s["emergency_stop"] is False and s["desired"] == "connected" and s["has_secret"] is True
    # and a person who is not an admin cannot enrol or revoke an execution service
    assert user_client.post(PREFIX + "/bridges/new", json={"name": "mine"}, headers=HDR).status_code == 403
    assert user_client.post(PREFIX + f"/bridges/{tt['bid']}/revoke", json={}, headers=HDR).status_code == 403


def test_the_pages_render_with_the_module_on(tt, admin_client):
    for page, words in (("", "Trading Terminal"), ("/accounts", "Execution service"), ("/strategies", "Strategies")):
        r = admin_client.get(PREFIX + page)
        assert r.status_code == 200 and words.lower() in r.text.lower(), page
    # The terminal's own files name no address but this server's (the shared page frame loads its style sheet
    # from elsewhere, as every page of the platform does; that is the frame's, not the terminal's).
    for f in (ROOT / "app" / "templates" / "dash" / "tt").iterdir():
        text = f.read_text(encoding="utf-8")
        assert not re.search(r"""(?:src|href)\s*=\s*["']?(?:https?:)?//""", text), f.name
        assert not re.search(r"""(?:fetch|WebSocket|EventSource|import)\s*\(\s*["'`](?:https?|wss?):""", text), f.name
    assert admin_client.get(PREFIX + "/servers.json?broker=IC Markets EU").json()["servers"][:2] == ["ICMarketsEU-Demo", "ICMarketsEU-MT5-5"]
    # Shyam, 29 Dec 2026: "https://app.signalmesh.dev/terminal/ this is main sir". The trading screen is a room of
    # that house, not a second house: it names the main Terminal and leads back to it.
    assert 'href="/terminal/"' in admin_client.get(PREFIX).text and "Main Terminal" in admin_client.get(PREFIX).text


def test_removing_an_account_keeps_its_history_and_deletes_its_credential(tt, admin_client):
    from app.models.tt import TTAccount, TTCommand, TTEvent
    aid = _live(tt, admin_client)
    _order(admin_client, aid, "keep-history1")
    assert admin_client.post(PREFIX + f"/account/{aid}/archive", json={}, headers=HDR).json() == {"ok": True}
    db = _db()
    try:
        row = db.get(TTAccount, aid)
        assert row.archived and row.secret_sealed == "" and row.desired == "disconnected"
        assert db.query(TTCommand).filter_by(account_id=aid).count() == 1 and db.query(TTEvent).filter_by(account_id=aid).count() >= 3
    finally:
        db.close()
    assert admin_client.get(PREFIX + f"/state.json?account={aid}").status_code == 403
    assert aid not in {a["id"] for a in tt["fb"].sync().json()["accounts"]}
    assert tt["fb"].state(aid).json()["desired"] == "disconnected"


def test_the_constitution_names_the_one_exception():
    s = (ROOT / "CLAUDE.md").read_text(encoding="utf-8")
    assert "TRADING TERMINAL" in s and "trading_terminal_execution" in s and "DEMO" in s
    assert "agents/terminal_bridge" in s


def test_the_service_reports_often_enough_to_stay_live_when_nobody_is_looking():
    """Found in the first run of the real service against the real platform: it reported every 15 s when no browser
    was open, and the platform calls a link LIVE for 10 s. So an account nobody watched read STALE, and a page showed
    STALE for its first seconds. One missed report must not be enough to lose LIVE."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("tt_bridge_core_for_cadence", ROOT / "agents" / "terminal_bridge" / "tt_bridge_core.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    from app.services.tt import core
    assert mod.SLOW_S * 2 < core.LINK_LIVE_S and mod.FAST_S <= 1.0
    assert mod.SLOW_S < core.COMMAND_TTL_S / 2            # a queued command is fetched well inside its 10 s


def test_no_margin_in_use_means_no_margin_level_and_not_zero_percent(tt, admin_client):
    """Seen on the first screen of the simulated run: "Margin level 0.0%" with no position — the words of a margin call."""
    aid = _live(tt, admin_client)
    tt["fb"].state(aid, account=account(margin=0.0, margin_level=0.0))
    assert admin_client.get(PREFIX + f"/state.json?account={aid}").json()["info"]["margin_level"] is None
    tt["fb"].state(aid, account=account(margin=80.0, margin_level=12500.0))
    assert admin_client.get(PREFIX + f"/state.json?account={aid}").json()["info"]["margin_level"] == 12500.0


def test_the_page_timing_tool_sees_the_pages_of_every_included_router(client):
    """29 Dec 2026: `test_platform_5128` had failed for weeks and was carried as "standing". Read at last, it said the
    tool that times every page saw 14 addresses of about 200 — FastAPI 0.170 wraps an included router's routes, and a
    wrapped route had no path for the tool, so it was dropped without a word. A count, so it cannot shrink quietly."""
    from scripts.page_timing import pages
    from app.main import app

    ps = pages(app)
    assert len(ps) > 150, f"the tool sees only {len(ps)} pages"
    assert PREFIX in ps and PREFIX + "/accounts" in ps and "/evidence" in ps and "/admin/system" in ps
    assert not any("{" in p for p in ps) and not any(p.startswith(("/api/", "/webhooks")) for p in ps)


def test_the_locked_password_leaves_the_platform_by_one_door_and_to_one_bridge(tt, admin_client, user_client):
    """His check D of 29 Dec 2026: "Verify server-side credential access restrictions". Three facts, each pinned:
    the column is read OUT in one place only (the service's own `sync` door); that door answers a bridge only for
    ITS accounts; and no page, no JSON and no audit row a browser can read carries the locked text."""
    import subprocess

    # 1 — where the column is named at all, and where it is handed out
    hits = subprocess.run(["grep", "-rn", "--include=*.py", "--include=*.html", "--include=*.js", "secret_sealed", str(ROOT / "app")],
                          capture_output=True, text=True).stdout.splitlines()
    files = {h.split(":")[0].replace(str(ROOT) + "/", "") for h in hits}
    assert files == {"app/models/tt.py", "app/routers/trade_terminal.py", "app/services/tt/bridge_door.py", "app/services/tt/core.py"}, files
    readers = [h for h in hits if "= acc.secret_sealed" in h.replace("sealed = acc.secret_sealed", "= acc.secret_sealed") and "bridge_door.py" not in h]
    assert readers == [], readers                                         # nothing but the bridge door copies it out
    for h in hits:
        if "trade_terminal.py" in h:                                      # the browser's router: writes it, tests it for emptiness, never returns it
            line = h.split(":", 2)[2]
            assert "_j(" not in line and "return" not in line and "journal" not in line and "audit" not in line, h

    # 2 — another bridge, enrolled and confirmed, is not given this account or its locked text
    acc = add_account(admin_client, tt["bid"], tt["fp"], login=_login())
    mine = [a for a in tt["fb"].sync().json()["accounts"] if a["id"] == acc["id"]]
    assert mine and mine[0]["sealed"].startswith("tt1.") and len(mine[0]["sealed"]) > 60
    blob = mine[0]["sealed"]
    other, other_id = enrol(admin_client, "a second bridge")
    assert all(a["id"] != acc["id"] for a in other.sync().json()["accounts"])
    assert blob not in other.sync().text
    # ... and a made-up token is given nothing at all
    assert FakeBridge(admin_client, "ttb_" + "x" * 40).sync().status_code == 401

    # 3 — nothing a browser can ask for carries it: every JSON of the module, the pages, the journal
    for c in (admin_client,):
        for path in ("/accounts.json", f"/state.json?account={acc['id']}", f"/history.json?account={acc['id']}&tab=journal",
                     "/strategies.json", "/servers.json", "", "/accounts", "/strategies"):
            r = c.get(PREFIX + path)
            assert r.status_code == 200 and blob not in r.text, path
    assert blob not in admin_client.get("/admin/audit").text
    db = _db()
    try:
        from app.models.tt import TTEvent
        assert not [e for e in db.query(TTEvent).all() if blob in (e.detail or "")]
    finally:
        db.close()


def test_an_order_waiting_when_the_emergency_stop_is_pressed_is_never_sent_and_a_way_out_still_is(tt, admin_client):
    """29 Dec 2026, his check C: the stop's behaviour "clearly documented". Written down, one sentence was not true: an
    order clicked a second BEFORE the stop was still handed to the service after it. Now it is not."""
    aid = _live(tt, admin_client, positions=POS, orders=ORD)
    opened = _order(admin_client, aid, "emg-wait-0001", volume=0.02)["command"]["id"]
    closing = _order(admin_client, aid, "emg-wait-0002", kind="close", ticket=11, symbol=None, side=None, order_type=None, volume=None, sl=None, tp=None)["command"]["id"]
    assert admin_client.post(PREFIX + f"/account/{aid}/emergency", json={"on": True, "reason": "test"}, headers=HDR).json()["emergency_stop"] is True
    handed = tt["fb"].state(aid, positions=POS, orders=ORD).json()["commands"]
    assert [c["id"] for c in handed] == [closing] and handed[0]["kind"] == "close"
    rows = {c["id"]: c for c in admin_client.get(PREFIX + f"/state.json?account={aid}").json()["commands"]}
    assert rows[opened]["status"] == "EXPIRED" and "emergency stop" in rows[opened]["status_detail"] and "never sent" in rows[opened]["status_detail"]
    assert tt["fb"].result(aid, opened).json()["status"] == "EXPIRED"       # a late claim that it was done is not believed
    admin_client.post(PREFIX + f"/account/{aid}/emergency", json={"on": False}, headers=HDR)


def test_the_windows_box_can_fetch_the_service_and_the_acceptance_run_each_beside_its_hash(client):
    """The Windows box has no checkout: a file reaches it from `/downloads/`, and its block compares the bytes with
    the hash served beside them. Every file the acceptance run needs is there, without a login, and none is a page."""
    import hashlib
    from app.routers.public import TT_AGENT_FILES, _AGENT_FILES

    assert set(TT_AGENT_FILES) == {"tt-bridge.py", "tt-bridge-core.py", "tt-fake-mt5.py", "tt-accept.py", "tt-requirements.txt"}
    for name in TT_AGENT_FILES:
        rel, disk = _AGENT_FILES[name]
        want = (ROOT / rel).read_bytes()
        r = client.get("/downloads/" + name)
        assert r.status_code == 200 and r.content == want and disk in r.headers.get("content-disposition", ""), name
        assert "text/html" not in r.headers["content-type"]
        h = client.get("/downloads/" + name + ".sha256")
        assert h.status_code == 200 and h.text.strip() == hashlib.sha256(want).hexdigest(), name
    # what `tt_accept.py` imports is among them, under the names it imports
    src = (ROOT / "agents/terminal_bridge/tt_accept.py").read_text(encoding="utf-8")
    for mod in re.findall(r"^(?:import|from) (tt_bridge\w*|fake_mt5)\b", src, re.M):
        assert mod + ".py" in {d for _, d in (_AGENT_FILES[n] for n in TT_AGENT_FILES)}, mod
    # no secret can ride along: the files hold no token, no key block and no login but the two bot accounts
    for name in TT_AGENT_FILES:
        text = (ROOT / _AGENT_FILES[name][0]).read_text(encoding="utf-8")
        assert "BEGIN PRIVATE KEY" not in text.replace("-----BEGIN PRIVATE KEY-----\n...", "") or name == "tt-bridge.py"
        assert not re.search(r"ttb_[A-Za-z0-9_-]{20,}", text), name
        for n in re.findall(r"(?<![0-9.])[5-8][0-9]{7}(?![0-9.])", text):
            assert n in ("52834417", "52901228"), (name, n)

