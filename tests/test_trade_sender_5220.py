"""v5.220 — `sender` on `GET /api/v1/trades` (append-only).

The bot side asked the Terminal to name the sender on v7's trades (LANELIVE, engine lane-live-v3) "as for the
other sensors". It could not: a v7 trade carries no stored signal link, and no /api/v1 route serves v7's
decision rows. The platform offered one field; Shyam said "Build sender" on 2026-11-22. Pinned here:

  * `sender` is exactly what v7's decision row says of the trade whose ticket it carries — the read-time
    join of /sources (v7-ticket-join-v1); a key the row did not carry is null, never a default;
  * a null `sender` never carries four facts: `sender_state` says JOINED / NOT_JOINED / NOT_COVERED /
    NOT_LOADED, and a trade newer than the last compute is NOT_LOADED, never NOT_JOINED;
  * every old key of the route is still there with its old value, and `signal_id` is untouched;
  * the route writes nothing, and a fault in the join cannot take the route down.
"""
from __future__ import annotations

import pathlib
from datetime import datetime, timedelta, timezone

import pytest

from tests.test_routes_5115 import _clear_heartbeats, _heartbeat, _v7

ROOT = pathlib.Path(__file__).resolve().parents[1]
LOGIN, OTHER = "5220007", "5220018"


def test_the_join_yields_one_sender_per_ticket_and_null_where_the_row_said_nothing():
    from app.services.source_cards import build_group_a, merge_order_rows

    def order(route, engine, sensor):
        return merge_order_rows([{"route": route, "engine": engine, "sensor": sensor, "signal_ref": "S",
                                  "broker_comment": "", "alignment": "", "lane": ""}])

    def trade(i, ticket, status="closed"):
        return {"id": i, "ticket": ticket, "symbol": "SILVER", "direction": "SELL", "status": status, "net": 1.0,
                "opened": "2026-11-20T10:00:00+00:00", "closed": "2026-11-20T12:00:00+00:00",
                "updated": "2026-11-20T12:00:00+00:00", "comment": "", "signal_row": None}

    orders = {"1": order("independent_bot", "lane-live-v3", "LANELIVE"),
              "2": order("independent_bot", "auto-live-v1", "AUTOLIVE"),
              "3": order("council_forward", "", "BSv18"),
              "4": order("UNKNOWN", "", "UNKNOWN"),                    # decided before v7 wrote a route
              "5": order("pine_mirror", "", "UNKNOWN")}                # a route, and no sensor on the row
    info = {"login": LOGIN, "rows": 1, "names": ["v7"], "currency": "USD", "trade_mode": 0, "login_source": "test"}
    a = build_group_a([trade(i, str(i)) for i in range(1, 6)] + [trade(9, "9"), trade(10, "")],
                      info, [], {**info, "login": OTHER}, orders, {}, {},
                      {"signals": 0, "first": None, "last": None, "accounts": []})
    s = a["senders"]
    assert s["login"] == LOGIN and s["unjoined"] == ["9"], "a trade with no ticket has no key to list"
    assert s["joined"]["1"] == {"sensor_system": "LANELIVE", "route": "independent_bot", "engine": "lane-live-v3"}
    assert s["joined"]["2"] == {"sensor_system": "AUTOLIVE", "route": "independent_bot", "engine": "auto-live-v1"}
    assert s["joined"]["3"] == {"sensor_system": "BSv18", "route": "council_forward", "engine": None}
    assert s["joined"]["4"] == {"sensor_system": None, "route": None, "engine": None}, "route absent is null, never pine"
    assert s["joined"]["5"] == {"sensor_system": None, "route": "pine_mirror", "engine": None}, (
        "the sensor is never inferred from the door")


def test_a_null_sender_says_which_of_four_facts_it_is(monkeypatch):
    from app.services import source_cards as SC

    snap = {"senders": {"login": LOGIN, "unjoined": ["9"],
                        "joined": {"1": {"sensor_system": "LANELIVE", "route": "independent_bot", "engine": "lane-live-v3"}}}}
    monkeypatch.setattr(SC.CARDS, "cached", lambda db: snap)
    look = SC.sender_lookup(None)
    assert look(LOGIN, "1") == ({"sensor_system": "LANELIVE", "route": "independent_bot", "engine": "lane-live-v3",
                                 "rule": "v7-ticket-join-v1"}, "JOINED")
    assert look(LOGIN, "9") == (None, "NOT_JOINED")
    assert look(LOGIN, "") == (None, "NOT_JOINED") and look(LOGIN, None) == (None, "NOT_JOINED")
    assert look(OTHER, "1") == (None, "NOT_COVERED"), "another account's ticket 1 is not v7's ticket 1"
    assert look(None, "1") == (None, "NOT_COVERED")
    assert look(LOGIN, "777") == (None, "NOT_LOADED"), "a ticket the last compute has not seen is not 'no row'"
    # cold, or a compute that threw: NOT_LOADED on every row — never NOT_JOINED, never a crash
    monkeypatch.setattr(SC.CARDS, "cached", lambda db: None)
    assert SC.sender_lookup(None)(LOGIN, "1") == (None, "NOT_LOADED")

    def boom(db):
        raise RuntimeError("the snapshot is on fire")

    monkeypatch.setattr(SC.CARDS, "cached", boom)
    assert SC.sender_lookup(None)(LOGIN, "1") == (None, "NOT_LOADED")
    assert set(SC.SENDER_STATES) == {"JOINED", "NOT_JOINED", "NOT_COVERED", "NOT_LOADED"}


@pytest.fixture()
def api(user_client):
    r = user_client.post("/api-access/keys/new", data={"label": "sender-5220", "permissions": ""}, follow_redirects=False)
    return {"Authorization": f"Bearer {r.text.split('data-new-key>')[1].split('<')[0]}"}


@pytest.fixture()
def rows(client, user_client):
    from app.database import SessionLocal
    from app.models.trading import DecisionEvent, MT5Account, Trade
    from app.models.user import User

    db = SessionLocal()
    me = db.query(User).filter_by(phone="+10000000001").first()

    def wipe():
        ids = [a.id for a in db.query(MT5Account).filter(MT5Account.login.in_((LOGIN, OTHER))).all()]
        if ids:
            db.query(Trade).filter(Trade.account_id.in_(ids)).delete(synchronize_session=False)
            db.query(MT5Account).filter(MT5Account.id.in_(ids)).delete(synchronize_session=False)
        db.query(DecisionEvent).filter(DecisionEvent.signal_ref.like("SC5220-%")).delete(synchronize_session=False)
        db.commit()

    wipe()
    v7 = MT5Account(user_id=me.id, broker="IC", server="Demo", login=LOGIN, status="active", currency="USD")
    council = MT5Account(user_id=me.id, broker="IC", server="Demo", login=OTHER, status="active", currency="USD")
    db.add_all([v7, council])
    db.flush()
    t0 = datetime.now(timezone.utc) - timedelta(hours=5)
    for acc, ticket in ((v7, "52200001"), (v7, "52200002"), (v7, "52200003"), (council, "52200009")):
        db.add(Trade(user_id=me.id, account_id=acc.id, ticket=ticket, symbol="SILVER", direction="SELL", lots=0.3,
                     entry_price=30.0, status="closed", profit=5.0, open_time=t0, close_time=t0 + timedelta(hours=1)))
    db.commit()
    _clear_heartbeats(db)
    _heartbeat(user_client, source_gate="council", independent_engines=["auto-live-v1", "lane-live-v3"],
               account_login=LOGIN)                                    # the heartbeat names v7's account
    _v7(client, "SC5220-LL-scalp-v1-SELL-SILVER-1", "SILVER", "executed", route="independent_bot",
        engine="lane-live-v3", sensor_system="LANELIVE", order_id=52200001, lane="scalp-v1", alignment="WITH-TREND")
    _v7(client, "SC5220-OLD-1", "SILVER", "executed", order_id=52200002)             # a row with no route
    yield db
    _clear_heartbeats(db)
    wipe()
    db.close()


def test_the_trades_route_names_the_sender_and_keeps_every_old_key(user_client, api, rows):
    from app.models.trading import SignalAttribution, Trade

    before = (rows.query(SignalAttribution).count(), rows.query(Trade).filter(Trade.signal_id.isnot(None)).count())
    got = {x["ticket"]: x for x in user_client.get("/api/v1/trades?limit=200", headers=api).json() if x.get("ticket")}
    lane = got["52200001"]
    assert lane["sender"] == {"sensor_system": "LANELIVE", "route": "independent_bot", "engine": "lane-live-v3",
                              "rule": "v7-ticket-join-v1"} and lane["sender_state"] == "JOINED"
    old = got["52200002"]
    assert old["sender_state"] == "JOINED" and old["sender"]["route"] is None and old["sender"]["sensor_system"] is None
    assert (got["52200003"]["sender"], got["52200003"]["sender_state"]) == (None, "NOT_JOINED")
    assert (got["52200009"]["sender"], got["52200009"]["sender_state"]) == (None, "NOT_COVERED")
    for row in got.values():
        assert {"id", "symbol", "direction", "lots", "entry", "exit", "sl", "tp", "status", "profit", "session",
                "open_time", "close_time", "ticket", "account_login", "signal_id", "comment",
                "sender", "sender_state"} <= set(row)
        assert row["sender_state"] in ("JOINED", "NOT_JOINED", "NOT_COVERED", "NOT_LOADED")
    assert lane["signal_id"] is None and lane["account_login"] == "5220007", "the stored link is read as before"
    rows.expire_all()
    assert (rows.query(SignalAttribution).count(),
            rows.query(Trade).filter(Trade.signal_id.isnot(None)).count()) == before, "the route writes nothing"


def test_the_trades_route_still_answers_when_the_join_is_not_loaded(user_client, api, rows, monkeypatch):
    from app.services import source_cards as SC

    monkeypatch.setattr(SC.CARDS, "cached", lambda db: None)
    got = [x for x in user_client.get("/api/v1/trades?limit=200", headers=api).json() if x.get("ticket") == "52200001"]
    assert len(got) == 1 and got[0]["sender"] is None and got[0]["sender_state"] == "NOT_LOADED"
    assert got[0]["symbol"] == "SILVER" and got[0]["profit"] == 5.0


def test_nothing_that_decides_reads_the_sender():
    src = (ROOT / "app/routers/api_v1.py").read_text()
    assert src.count("import sender_lookup") == 1 and src.count("sender_lookup(db)") == 1, (
        "imported once and called once, in the trades route only")
    assert '@router.get("/trades")' in src and '@router.post("/trades")' not in src
