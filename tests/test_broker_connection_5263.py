"""5.263 — A TERMINAL THAT RUNS IS NOT A TERMINAL THAT IS CONNECTED.

8 Dec 2026, from the box and the terminal's own Journal: the MT5 terminal of 52834417 lost its broker at 09:52:20
UTC and came back at 11:38:52. For 106 minutes its reporter posted every minute — `mt5_running = true`,
`internet_ok = false` (the reporter fills that from `terminal_info().connected`) — the candles froze, v7 held an open
position it could not manage, and v7 itself logged nothing (the bot window's note A: "your card is the alarm").
`check_heartbeats` read `mt5_running` and `ea_running` and never `internet_ok`, so by its own code that row was
GREEN: "1 reporting, terminals up". The only place the flag was drawn was /vps, under the word "Internet" — the VPS
had internet all morning; the terminal had no broker.

No threshold moves here: the staleness window, the candle clocks and every other check are untouched.
"""
from __future__ import annotations

import re

from app.models.user import utcnow
from tests.test_audit_ui03_5240 import _ago, _monitor, _only_row
from tests.test_engineering import _own_users


def _row(db, uid, **kw):
    from app.models.trading import VPSStatus

    fields = {"updated_at": utcnow(), "ea_running": True, "mt5_running": True, "internet_ok": True, **kw}
    db.add(VPSStatus(user_id=uid, **fields))
    db.commit()


def test_a_fresh_heartbeat_whose_terminal_has_no_broker_is_red_and_names_the_login(client):
    from app.models.trading import MT5Account
    from app.services.engineering import check_heartbeats

    with _own_users(1) as (db, uids):
        db.add(MT5Account(user_id=uids[0], broker="demo", server="d1", login="77002", status="active"))
        _row(db, uids[0], internet_ok=False)
        status, detail, specs = check_heartbeats(db)
        assert status == "RED" and len(specs) == 1
        assert f"user {uids[0]} (MT5 77002) MT5 running, NOT CONNECTED TO ITS BROKER" in detail
        assert "terminals up" not in detail
        ev = specs[0]["evidence"]
        assert "not staleness" in ev and "cannot place, modify or close" in ev and "candles" in ev
        assert specs[0]["title"] == "heartbeat fresh, terminal has no broker connection"


def test_a_connected_terminal_stays_green(client):
    from app.services.engineering import check_heartbeats

    with _own_users(1) as (db, uids):
        _row(db, uids[0])
        status, detail, specs = check_heartbeats(db)
        assert status == "GREEN" and specs == [] and "1 reporting, terminals up" in detail


def test_a_terminal_that_is_not_running_is_named_as_that_and_not_twice(client):
    """MT5 down already says nothing can be placed; "not connected" would be the same fact said twice."""
    from app.services.engineering import check_heartbeats

    with _own_users(1) as (db, uids):
        _row(db, uids[0], mt5_running=False, internet_ok=False)
        status, detail, specs = check_heartbeats(db)
        assert status == "RED" and "MT5 NOT RUNNING" in detail
        assert "NOT CONNECTED" not in detail
        assert specs[0]["title"] == "heartbeat fresh, executor down"


def test_both_faults_on_one_board_are_both_named(client):
    from app.services.engineering import check_heartbeats

    with _own_users(2) as (db, uids):
        _row(db, uids[0], mt5_running=False)
        _row(db, uids[1], internet_ok=False)
        status, detail, specs = check_heartbeats(db)
        assert status == "RED"
        assert "MT5 NOT RUNNING" in detail and "NOT CONNECTED TO ITS BROKER" in detail
        assert len(specs) == 1 and "MT5 NOT RUNNING" in specs[0]["evidence"]
        assert "NOT CONNECTED TO ITS BROKER" in specs[0]["evidence"]


def test_a_stale_heartbeat_is_judged_as_stale_never_by_what_it_last_said(client):
    """What a silent reporter said an hour ago about its broker is not known to be true now."""
    from app.models.trading import MT5Account
    from app.services.engineering import check_heartbeats

    with _own_users(1) as (db, uids):
        db.add(MT5Account(user_id=uids[0], broker="demo", server="d1", login="77003", status="active"))
        _row(db, uids[0], internet_ok=False, updated_at=_ago(hours=2))
        status, detail, specs = check_heartbeats(db)
        assert status == "RED" and detail.startswith("stale:")
        assert "NOT CONNECTED" not in detail


def test_the_vps_page_says_broker_connection_not_internet(user_client):
    with _only_row(updated_at=_ago(minutes=1), ea_running=True, mt5_running=True, internet_ok=False) as _:
        block = _monitor(user_client.get("/vps").text)
        assert re.search(r'<span class="[^"]*rose[^"]*">Broker connection ✗</span>', block)
        assert "Internet" not in block
    with _only_row(updated_at=_ago(minutes=1), ea_running=True, mt5_running=True, internet_ok=True) as _:
        block = _monitor(user_client.get("/vps").text)
        assert re.search(r'<span class="[^"]*emerald[^"]*">Broker connection ✓</span>', block)
