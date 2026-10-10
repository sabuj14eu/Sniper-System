"""v5.74 — the three items the soak left on the platform's side.

(a) One position, two decisions: the executor answered a second approval
    with an existing position's ticket; dimension 1 names TICKET SHARED
    instead of "no broker row" (record #9 disagreed with itself).
(b) V7ATTR01, the platform's half: a v7 decision row carrying
    `broker_comment` at placement is a mapping, in either arrival order.
(c) A symbol RETIRED by decision is a fact, not a silence: bias_coverage
    names it apart and never reads AMBER on it.
"""
from datetime import datetime, timedelta, timezone

from tests.test_attribution_534 import LOGIN, _key, _signal, _trade, _trade_row

H = {"X-Brain-Secret": "test-brain-secret"}


def _sig_id(sid):
    from app.database import SessionLocal
    from app.models.trading import Signal

    db = SessionLocal()
    try:
        return db.query(Signal).filter_by(signal_id=sid).first().id
    finally:
        db.close()


def test_one_position_two_decisions_reads_ticket_shared(client, user_client):
    from app.database import SessionLocal
    from app.services.soak import dim_agreement, soak_window

    key = _key(user_client)
    r = client.post("/webhooks/brain/signal", headers=H, json={
        "signal_id": "SH-A", "system": "v18", "symbol": "SHGOLD", "direction": "SELL",
        "entry": 100.0, "sl": 101.0, "tp1": 97.0, "status": "approved",
        "ticket": "SH-T1", "executor_account": LOGIN})
    assert r.status_code == 200
    _trade(user_client, key, "SH-T1", "SHGOLD", "SELL")               # joined to SH-A by ticket
    assert _trade_row("SH-T1")[0] == _sig_id("SH-A")
    r = client.post("/webhooks/brain/signal", headers=H, json={          # a later approval, same ticket
        "signal_id": "SH-B", "system": "v18", "symbol": "SHGOLD", "direction": "SELL",
        "entry": 100.5, "sl": 101.5, "tp1": 97.5, "status": "approved",
        "ticket": "SH-T1", "executor_account": LOGIN, "executor_status": "submitted"})
    assert r.status_code == 200
    db = SessionLocal()
    try:
        d = dim_agreement(db, soak_window(db))
        f = next(x for x in d["findings"] if x["kind"] == "ticket_shared" and "SH-B" in x["ref"])
        assert "SH-A" in f["detail"] and "two decisions" in f["detail"] and f["explained"] is False
        assert not any(x["kind"] == "executor_attested" and "SH-B" in x["ref"] for x in d["findings"])
    finally:
        db.close()


def test_broker_comment_on_a_v7_decision_row_is_a_mapping_in_either_order(client, user_client):
    key = _key(user_client)
    # decision first, trade second
    _signal(client, "BC-1", "BCGOLD", "BUY", system="v7")
    r = client.post("/webhooks/brain/decision", headers=H, json={
        "signal_id": "BC-1", "system": "v7", "symbol": "BCGOLD", "direction": "BUY",
        "status": "executed", "broker_comment": "BS_test0001", "account_login": "52834417"})
    assert r.status_code == 200
    _trade(user_client, key, "BC-T1", "BCGOLD", "BUY", comment="BS_test0001")
    assert _trade_row("BC-T1")[0] == _sig_id("BC-1")
    # trade first, decision second (the position closed before any heartbeat listed it)
    _signal(client, "BC-2", "BCGOLD", "SELL", system="v7")
    _trade(user_client, key, "BC-T2", "BCGOLD", "SELL", comment="BS_test0002")
    assert _trade_row("BC-T2")[0] is None
    r = client.post("/webhooks/brain/decision", headers=H, json={
        "signal_id": "BC-2", "system": "v7", "symbol": "BCGOLD", "direction": "SELL",
        "status": "executed", "broker_comment": "BS_test0002", "account_login": "52834417"})
    assert r.status_code == 200
    assert _trade_row("BC-T2")[0] == _sig_id("BC-2")


def test_a_retired_symbol_is_named_apart_and_never_counted_silent(client):
    from app.database import SessionLocal
    from app.models.trading import MarketBias
    from app.services.engineering import check_bias_coverage, is_retired

    assert is_retired("USA500") is not None
    db = SessionLocal()
    try:
        row = db.query(MarketBias).filter_by(symbol="USA500").first()
        if row is None:
            row = MarketBias(symbol="USA500", trend="neutral")
            db.add(row)
        row.updated_at = datetime.now(timezone.utc) - timedelta(days=49)
        db.commit()
        status, detail, specs = check_bias_coverage(db)
        assert "RETIRED by decision (not silent): USA500" in detail
        silent_part = detail.split(" · ")[0]
        assert "USA500" not in silent_part
        assert not any("USA500" in (sp.get("evidence") or "") for sp in specs)
    finally:
        db.close()
