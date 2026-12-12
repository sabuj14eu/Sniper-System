"""v5.257 — identity-v1: ONE SIGNAL = ARM + SIGNAL ID + SYMBOL.

Why: a Pine id and an MT5 EA id hold no symbol. Two symbols firing on one bar arrive under ONE id; the platform kept
one row per id and the later post overwrote the earlier in place. Counted on the box on 6 Dec 2026 (SI1, SI2): 58
ids with more than one symbol, 60 signals with no row of their own, 43 rows printing a symbol they were not born
with, 3 trades joined to another symbol's row. The payloads below are the real shapes: Pine via the brain's mirror
(`BSv18`), the brain's mirror of an EA18 alert (`BSmt5`), and the v7 arm (`v7`)."""
from app.database import SessionLocal
from app.models.trading import DecisionEvent, Signal, SignalEvent, Trade
from app.services import signal_identity as SI

import pytest

H = {"X-Brain-Secret": "test-brain-secret"}
LOGIN = "52901228"
MINE = ("PB-SELL-202612061%", "X" * 60 + "%")
MY_TICKETS = "19900000%"


def wipe(id_patterns, ticket_pattern=None, mapping_keys=()):
    """Remove what a test module stored, events first: a signal deleted without its events leaves them to the
    next row that is handed the same number, and other modules count open trades and heard arms."""
    from sqlalchemy import or_

    from app.models.trading import SignalAttribution

    db = SessionLocal()
    try:
        rows = db.query(Signal).filter(or_(*[Signal.signal_id.like(p) for p in id_patterns])).all()
        ids, keys = [r.id for r in rows], [r.signal_id for r in rows]
        if ticket_pattern:
            db.query(Trade).filter(Trade.ticket.like(ticket_pattern)).delete(synchronize_session=False)
            db.query(SignalAttribution).filter(SignalAttribution.key.like(f"%:{ticket_pattern}")).delete(
                synchronize_session=False)
        if mapping_keys:
            db.query(SignalAttribution).filter(SignalAttribution.key.in_(mapping_keys)).delete(synchronize_session=False)
        if ids:
            db.query(Trade).filter(Trade.signal_id.in_(ids)).update({Trade.signal_id: None}, synchronize_session=False)
            db.query(SignalEvent).filter(SignalEvent.signal_id.in_(ids)).delete(synchronize_session=False)
            db.query(DecisionEvent).filter(DecisionEvent.signal_ref.in_(keys)).delete(synchronize_session=False)
            db.query(Signal).filter(Signal.id.in_(ids)).delete(synchronize_session=False)
        db.commit()
    finally:
        db.close()


@pytest.fixture(scope="module", autouse=True)
def _leave_nothing_behind(client):
    yield
    wipe(MINE, MY_TICKETS, ("BS_id570001",))


def _post(client, sid, symbol="IDBTC", system="BSv18", status="approved", **kw):
    body = {"signal_id": sid, "system": system, "symbol": symbol, "direction": "SELL", "entry": 100.0, "sl": 101.0,
            "tp1": 98.0, "status": status, "council": {"approve": 6, "total": 6}, "backfill": True, **kw}
    if symbol is None:
        body.pop("symbol")
    r = client.post("/webhooks/brain/signal", headers=H, json=body)
    assert r.status_code == 200, r.text
    return r.json()


def _rows(sent):
    db = SessionLocal()
    try:
        return [(r.signal_id, r.system, r.symbol, r.entry, r.status, (r.raw_payload or {}).get("signal_id"))
                for r in SI.rows_of(db, sent)]
    finally:
        db.close()


def _key(user_client):
    r = user_client.post("/api-access/keys/new", data={"label": "ident", "permissions": "write"},
                         follow_redirects=False)
    return r.text.split("data-new-key>")[1].split("<")[0]


def _trade(user_client, key, ticket, symbol, comment=""):
    r = user_client.post("/api/v1/heartbeat/trade", headers={"Authorization": f"Bearer {key}"},
                         json={"account_login": LOGIN, "ticket": ticket, "symbol": symbol, "direction": "SELL",
                               "lots": 0.1, "entry_price": 100.2, "sl": 101.0, "tp": 98.0, "comment": comment})
    assert r.status_code == 200, r.text


def _linked_row(ticket):
    db = SessionLocal()
    try:
        t = db.query(Trade).filter_by(ticket=ticket).first()
        if t is None or t.signal_id is None:
            return None
        return db.get(Signal, t.signal_id).signal_id
    finally:
        db.close()


def test_two_symbols_on_one_id_are_two_rows_and_neither_overwrites_the_other(client):
    sid = "PB-SELL-20261206100000"
    a = _post(client, sid, "IDBTC", entry=91000.0, sl=91500.0)
    b = _post(client, sid, "IDETH", entry=3050.0, sl=3080.0)
    assert a["signal_id"] == b["signal_id"] == sid                      # the sender is answered with its own id
    assert "row" not in a and b["row"] == f"{sid}~v18~IDETH"            # the first answer is unchanged, byte for byte
    rows = _rows(sid)
    assert [(r[0], r[2], r[3]) for r in rows] == [(sid, "IDBTC", 91000.0), (f"{sid}~v18~IDETH", "IDETH", 3050.0)]
    assert all(r[5] == sid for r in rows)                               # the sender's id, verbatim, on both rows
    # a re-post of each updates ITS row (the overwrite that printed 43 wrong symbols on the box)
    _post(client, sid, "IDETH", entry=3051.0, sl=3080.0, status="executed")
    _post(client, sid, "IDBTC", entry=91001.0, sl=91500.0, status="rejected")
    rows = _rows(sid)
    assert [(r[2], r[3], r[4]) for r in rows] == [("IDBTC", 91001.0, "rejected"), ("IDETH", 3051.0, "executed")]
    assert len(rows) == 2
    db = SessionLocal()
    try:
        first, second = SI.rows_of(db, sid)
        # both timelines say the id is shared, and each row has its own birth event with its own symbol
        for row, other in ((first, "IDETH"), (second, "IDBTC")):
            ev = db.query(SignalEvent).filter_by(signal_id=row.id, stage="shared_id").all()
            assert len(ev) == 1 and other in ev[0].detail, [e.detail for e in ev]
            born = db.query(SignalEvent).filter_by(signal_id=row.id, stage="alert_received").one()
            assert born.payload["symbol"] == row.symbol
        # the decision stream points at the row that was decided, one event per status
        assert {d.symbol for d in db.query(DecisionEvent).filter_by(signal_ref=second.signal_id)} == {"IDETH"}
        assert {d.symbol for d in db.query(DecisionEvent).filter_by(signal_ref=sid)} == {"IDBTC"}
    finally:
        db.close()


def test_two_arms_on_one_id_and_one_symbol_are_two_rows(client):
    """Since 2026-12-06 18:46:44 UTC a v7 trade and a v18 trade can carry one `PB-` id on one symbol."""
    sid = "PB-SELL-20261206101500"
    _post(client, sid, "IDSILVER", system="BSv18")
    _post(client, sid, "IDSILVER", system="v7", status="executed")
    rows = _rows(sid)
    assert [(r[0], r[1], r[4]) for r in rows] == [(sid, "v18", "approved"), (f"{sid}~v7~IDSILVER", "v7", "executed")]
    _post(client, sid, "IDSILVER", system="BSv18", status="rejected")
    assert [(r[1], r[4]) for r in _rows(sid)] == [("v18", "rejected"), ("v7", "executed")]


def test_one_instrument_under_two_names_is_one_identity(client):
    sid = "PB-SELL-20261206103000"
    _post(client, sid, "XAUUSD")
    _post(client, sid, "GOLD", status="executed")
    assert [(r[0], r[2], r[4]) for r in _rows(sid)] == [(sid, "GOLD", "executed")]


def test_a_post_that_names_no_symbol_or_no_arm_goes_where_it_went_before(client):
    sid = "PB-SELL-20261206104500"
    _post(client, sid, "IDBTC")
    _post(client, sid, None, status="executed")                         # no symbol key at all: a status update
    assert [(r[0], r[2], r[4]) for r in _rows(sid)] == [(sid, "IDBTC", "executed")]
    body = {"signal_id": sid, "symbol": "IDBTC", "status": "closed"}    # no `system` key: not another arm
    assert client.post("/webhooks/brain/signal", headers=H, json=body).status_code == 200
    assert [(r[0], r[1], r[4]) for r in _rows(sid)] == [(sid, "v18", "closed")]
    # an orphan close ("UNKNOWN") cannot be told apart either: it never makes a row of its own
    _post(client, sid, "UNKNOWN", status="closed")
    assert len(_rows(sid)) == 1


def test_a_row_stored_with_no_symbol_takes_the_first_symbol_that_arrives(client):
    sid = "PB-SELL-20261206110000"
    _post(client, sid, "UNKNOWN")
    _post(client, sid, "IDETH")
    assert [(r[0], r[2]) for r in _rows(sid)] == [(sid, "IDETH")]


def test_the_row_key_fits_the_column_and_is_found_again(client):
    sid = "X" * 60                                                      # longer than any id on the box (38)
    _post(client, sid, "IDBTC")
    out = _post(client, sid, "IDETH")
    assert len(out["row"]) <= SI.KEY_MAX and out["row"].endswith("~v18~IDETH")
    _post(client, sid, "IDETH", status="executed")
    assert [(r[2], r[4]) for r in _rows(sid)] == [("IDBTC", "approved"), ("IDETH", "executed")]


def test_a_ticket_is_joined_to_the_row_of_its_own_symbol(client, user_client):
    """The three trades of SI2: a BTC position joined to the SILVER row because both fired under one id."""
    key = _key(user_client)
    sid = "PB-SELL-20261206111500"
    _post(client, sid, "IDSILVER")
    _post(client, sid, "IDBTC")
    _trade(user_client, key, "1990000001", "IDBTC")
    # the brain's decision row names the sender's id only: the row is chosen by the trade's own instrument
    r = client.post("/webhooks/brain/decision", headers=H, json={
        "system": "v18", "symbol": "IDBTC", "direction": "SELL", "status": "executed", "signal_id": sid,
        "ticket": "1990000001", "executor_account": LOGIN})
    assert r.status_code == 200, r.text
    assert _linked_row("1990000001") == f"{sid}~v18~IDBTC"
    # the other order: the mapping first, then the broker row
    r = client.post("/webhooks/brain/decision", headers=H, json={
        "system": "v18", "symbol": "IDSILVER", "direction": "SELL", "status": "executed", "signal_id": sid,
        "ticket": "1990000002", "executor_account": LOGIN})
    assert r.status_code == 200, r.text
    _trade(user_client, key, "1990000002", "IDSILVER")
    assert _linked_row("1990000002") == sid
    db = SessionLocal()
    try:
        row = db.query(Signal).filter_by(signal_id=f"{sid}~v18~IDBTC").one()
        ev = db.query(SignalEvent).filter_by(signal_id=row.id, stage="shared_id_join").all()
        assert len(ev) == 1 and "1990000001" in ev[0].detail
        # nothing was written as a refusal: the right row existed
        assert db.query(SignalEvent).filter(SignalEvent.stage == "attribution_refused",
                                            SignalEvent.detail.like("%19900000%")).count() == 0
    finally:
        db.close()


def test_the_mirror_post_that_carries_the_ticket_names_its_own_row(client, user_client):
    key = _key(user_client)
    sid = "PB-SELL-20261206113000"
    _post(client, sid, "IDSILVER")
    _post(client, sid, "IDETH", ticket="1990000003", executor_account=LOGIN, status="executed")
    _trade(user_client, key, "1990000003", "IDETH")
    assert _linked_row("1990000003") == f"{sid}~v18~IDETH"
    # the same ticket named again by the decision door under the sender's id is the same mapping, not a conflict
    r = client.post("/webhooks/brain/decision", headers=H, json={
        "system": "v18", "symbol": "IDETH", "direction": "SELL", "status": "executed", "signal_id": sid,
        "ticket": "1990000003", "executor_account": LOGIN})
    assert r.status_code == 200, r.text
    db = SessionLocal()
    try:
        ids = [r.id for r in SI.rows_of(db, sid)]
        assert db.query(SignalEvent).filter(SignalEvent.signal_id.in_(ids),
                                            SignalEvent.stage == "attribution_conflict").count() == 0
    finally:
        db.close()


def test_a_v7_comment_is_joined_to_the_v7_row_when_two_arms_share_id_and_symbol(client, user_client):
    key = _key(user_client)
    sid = "PB-SELL-20261206114500"
    _post(client, sid, "IDSILVER", system="BSv18")
    _post(client, sid, "IDSILVER", system="v7", status="executed")
    # v7's decision row carries the position comment (v5.74) and names the sender's id only
    r = client.post("/webhooks/brain/decision", headers=H, json={
        "system": "v7", "symbol": "IDSILVER", "direction": "SELL", "status": "executed", "signal_id": sid,
        "broker_comment": "BS_id570001"})
    assert r.status_code == 200, r.text
    _trade(user_client, key, "1990000004", "IDSILVER", comment="BS_id570001")
    assert _linked_row("1990000004") == f"{sid}~v7~IDSILVER"


def test_a_trade_of_a_symbol_no_row_holds_is_still_refused(client, user_client):
    """The guard of 3 Dec is not loosened: with no row for the trade's instrument the link is refused, visibly."""
    key = _key(user_client)
    sid = "PB-SELL-20261206120000"
    _post(client, sid, "IDSILVER")
    _post(client, sid, "IDBTC")
    _trade(user_client, key, "1990000005", "IDXRP")
    r = client.post("/webhooks/brain/decision", headers=H, json={
        "system": "v18", "symbol": "IDXRP", "direction": "SELL", "status": "executed", "signal_id": sid,
        "ticket": "1990000005", "executor_account": LOGIN})
    assert r.status_code == 200, r.text
    assert _linked_row("1990000005") is None
    db = SessionLocal()
    try:
        assert db.query(SignalEvent).filter(SignalEvent.stage == "attribution_refused",
                                            SignalEvent.detail.like("%1990000005%")).count() == 1
    finally:
        db.close()


def test_the_api_says_the_senders_id_beside_the_row_key(client, user_client):
    key = _key(user_client)
    sid = "PB-SELL-20261206121500"
    _post(client, sid, "IDSILVER")
    _post(client, sid, "IDBTC")
    r = user_client.get("/api/v1/signals?limit=500", headers={"Authorization": f"Bearer {key}"})
    assert r.status_code == 200, r.text
    mine = [s for s in r.json() if s.get("sent_signal_id") == sid]
    assert sorted((s["signal_id"], s["symbol"], s["shared_id"]) for s in mine) == [
        (sid, "IDSILVER", True), (f"{sid}~v18~IDBTC", "IDBTC", True)]
    alone = [s for s in r.json() if s["signal_id"] == "PB-SELL-20261206103000"]
    assert alone and alone[0]["sent_signal_id"] == "PB-SELL-20261206103000" and alone[0]["shared_id"] is False


def test_attribution_still_reads_no_symbol_and_no_direction():
    """The law of attribution-v1 is unchanged: the row chooser lives in link_guard, beside the veto."""
    import ast
    from pathlib import Path

    for node in ast.walk(ast.parse(Path("app/services/attribution.py").read_text())):
        assert not (isinstance(node, ast.Attribute) and node.attr in ("symbol", "direction"))
