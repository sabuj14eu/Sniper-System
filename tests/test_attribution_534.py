"""v5.34 — attribution-v1: a broker row is joined to its decision by the
mapping the bot side ships, never by symbol and direction.

v7: heartbeat slots carry (comment, signal_id); the reporter (1.8.0)
sends the position comment. v18: the decision mirror carries (ticket,
executor_account). Either side may arrive first; the join closes at
whichever arrives second. SET, never cleared; a different id for a known
key is a conflict event, not an overwrite.
"""
from datetime import datetime, timezone

from tests.test_reporter_identity import reporter  # noqa: F401 — the stubbed-MT5 fixture

H = {"X-Brain-Secret": "test-brain-secret"}
LOGIN = "52901228"


def _key(user_client):
    r = user_client.post("/api-access/keys/new", data={"label": "attr", "permissions": "write"},
                         follow_redirects=False)
    return r.text.split("data-new-key>")[1].split("<")[0]


def _signal(client, sid, symbol="ATTRGOLD", direction="BUY", system="v18"):
    r = client.post("/webhooks/brain/signal", headers=H, json={
        "signal_id": sid, "system": system, "symbol": symbol, "direction": direction,
        "entry": 100.0, "sl": 99.0, "tp1": 103.0, "status": "approved",
        "council": {"approve": 6, "total": 6}})
    assert r.status_code == 200, r.text


def _trade(user_client, key, ticket, symbol="ATTRGOLD", direction="BUY", comment=""):
    r = user_client.post("/api/v1/heartbeat/trade", headers={"Authorization": f"Bearer {key}"},
                         json={"account_login": LOGIN, "ticket": ticket, "symbol": symbol,
                               "direction": direction, "lots": 0.1, "entry_price": 100.2,
                               "sl": 99.0, "tp": 103.0, "comment": comment})
    assert r.status_code == 200, r.text


def _trade_row(ticket):
    from app.database import SessionLocal
    from app.models.trading import Trade

    db = SessionLocal()
    try:
        t = db.query(Trade).filter_by(ticket=ticket).first()
        return (t.signal_id, t.comment) if t else (None, None)
    finally:
        db.close()


def _heartbeat(client, slots):
    r = client.post("/webhooks/brain/artifact", headers=H, json={
        "kind": "v7_heartbeat", "system": "v7", "account_login": "52834417",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "bridge_ok": True, "balance": 1000.0, "open_slots": slots})
    assert r.status_code == 200, r.text
    return r.json()


def test_v7_join_closes_whichever_side_arrives_second(client, user_client):
    key = _key(user_client)
    _signal(client, "PB-BUY-20260905A", system="v7")
    _signal(client, "PB-BUY-20260905B", system="v7")
    # trade first, mapping second
    _trade(user_client, key, "ATTR-T1", comment="BS_aaaa1111")
    assert _trade_row("ATTR-T1") == (None, "BS_aaaa1111")
    out = _heartbeat(client, {"metals": {"symbol": "ATTRGOLD", "ticket": "ATTR-T1", "side": "BUY",
                                         "signal_id": "PB-BUY-20260905A", "comment": "BS_aaaa1111"},
                              "crypto": None})
    assert out["attributed"] == 1
    sid, _ = _trade_row("ATTR-T1")
    assert sid is not None
    # mapping first, trade second
    _heartbeat(client, {"metals": {"symbol": "ATTRGOLD", "ticket": "ATTR-T2", "side": "BUY",
                                   "signal_id": "PB-BUY-20260905B", "comment": "BS_bbbb2222"}})
    _trade(user_client, key, "ATTR-T2", comment="BS_bbbb2222")
    sid2, _ = _trade_row("ATTR-T2")
    assert sid2 is not None and sid2 != sid


def test_v18_join_by_executor_account_and_ticket(client, user_client):
    key = _key(user_client)
    _signal(client, "SC-SELL-20260905C", direction="SELL")
    _trade(user_client, key, "1900999001", direction="SELL")
    assert _trade_row("1900999001")[0] is None
    # a decision mirror row before dispatch carries None — nothing recorded
    r = client.post("/webhooks/brain/decision", headers=H, json={
        "system": "v18", "symbol": "ATTRGOLD", "direction": "SELL", "status": "approved",
        "signal_id": "SC-SELL-20260905C", "ticket": None, "executor_account": None})
    assert r.status_code == 200 and _trade_row("1900999001")[0] is None
    # after dispatch the reply's ticket + account arrive
    r = client.post("/webhooks/brain/decision", headers=H, json={
        "system": "v18", "symbol": "ATTRGOLD", "direction": "SELL", "status": "executed",
        "signal_id": "SC-SELL-20260905C", "ticket": "1900999001", "executor_account": LOGIN})
    assert r.status_code == 200
    assert _trade_row("1900999001")[0] is not None
    # and a later reporter beat for that ticket keeps it (SET, never cleared)
    _trade(user_client, key, "1900999001", direction="SELL")
    assert _trade_row("1900999001")[0] is not None


def test_a_known_key_with_a_different_id_is_a_conflict_not_an_overwrite(client):
    from app.database import SessionLocal
    from app.models.trading import SignalAttribution, SignalEvent
    from app.services.attribution import V7_COMMENT, record

    _signal(client, "PB-BUY-20260905D", system="v7")
    _signal(client, "PB-BUY-20260905E", system="v7")
    db = SessionLocal()
    try:
        assert record(db, V7_COMMENT, "BS_cccc3333", "PB-BUY-20260905D")["stored"] is True
        again = record(db, V7_COMMENT, "BS_cccc3333", "PB-BUY-20260905E")
        assert again["stored"] is False and again["why"] == "conflict"
        db.commit()
        row = db.query(SignalAttribution).filter_by(key="BS_cccc3333").one()
        assert row.signal_id == "PB-BUY-20260905D"
        ev = db.query(SignalEvent).filter_by(stage="attribution_conflict").order_by(SignalEvent.id.desc()).first()
        assert ev is not None and "BS_cccc3333" in ev.detail
    finally:
        db.close()


def test_nothing_is_ever_attributed_by_symbol_and_direction(client, user_client):
    """The forbidden inference: a row with no matching key stays
    unattributed however well its symbol and side match a decision."""
    key = _key(user_client)
    _signal(client, "PB-BUY-20260905F", symbol="ATTRSILVER", system="v7")
    _trade(user_client, key, "ATTR-T9", symbol="ATTRSILVER", comment="BS_zzzz9999")
    assert _trade_row("ATTR-T9")[0] is None
    import ast
    from pathlib import Path

    src = Path("app/services/attribution.py").read_text()
    tree = ast.parse(src)
    # no comparison on Trade.symbol / Trade.direction anywhere in the module
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute) and node.attr in ("symbol", "direction"):
            assert isinstance(node.value, ast.Name) and node.value.id == "trade" and False, \
                "attribution must not read symbol or direction"


def test_the_reporter_sends_the_position_comment(reporter, monkeypatch):
    """reporter 1.8.0: the comment rides on every open-position report."""
    import types

    sent = []
    monkeypatch.setattr(reporter, "post", lambda path, payload: sent.append((path, payload)) or (True, 1.0, {}))
    pos = types.SimpleNamespace(ticket=7, symbol="GOLD", type=0, volume=0.1, price_open=1.0,
                                sl=0.0, tp=0.0, profit=0.0, swap=0.0, time=1_756_000_000,
                                comment="BS_12345678")
    monkeypatch.setattr(reporter.mt5, "positions_get", lambda: [pos], raising=False)
    monkeypatch.setattr(reporter.mt5, "orders_get", lambda: [], raising=False)
    monkeypatch.setattr(reporter, "server_epoch_to_utc", lambda t: t)
    reporter.report_open_positions("52834417")
    assert sent and sent[0][1]["comment"] == "BS_12345678"
    assert reporter.REPORTER_VERSION == "1.13.0"         # v5.280: a dated contract is followed forward on proof; v5.214: a tick must advance; v5.213: the New York calendar; v5.200: the backfill log names the platform's stored count


def test_the_soak_measures_agreement_once_rows_are_attributed(client, user_client):
    from datetime import timedelta

    from app.database import SessionLocal
    from app.services.attribution import coverage
    from app.services.soak import NOT_MEASURED, dim_agreement

    now = datetime.now(timezone.utc)
    w = {"since": now - timedelta(hours=6), "until": now}
    db = SessionLocal()
    try:
        cov = coverage(db, w["since"], w["until"])
        assert cov["attributed"] >= 3 and cov["with_comment"] >= 2
        d = dim_agreement(db, w)
        assert d["state"] != NOT_MEASURED
        assert "ATTR-T1" not in " ".join(f["ref"] for f in d["findings"])   # attributed, not orphan
    finally:
        db.close()
