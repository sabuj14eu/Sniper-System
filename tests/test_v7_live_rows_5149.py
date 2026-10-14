"""v5.149 — a live row the v7 bridge contradicts, or one no reporter has
written for a day, is said so on the v7 card; the row itself is never edited.
From Shyam's paste of 2026-10-14: two 'pending' rows on 52834417 (tickets
from weeks earlier) while v7's reconciliation read FLAT; three rows on the
v18 executor's account 52901228 under the v7 cards."""
from datetime import timedelta

from app.database import SessionLocal
from app.models.user import utcnow

H = {"X-Brain-Secret": "test-brain-secret"}


def _post_hb(client, **payload):
    assert client.post("/webhooks/brain/artifact", headers=H, json={
        "kind": "v7_heartbeat", "generated_at": utcnow().isoformat(), **payload}).status_code == 200


def test_live_rows_are_named_contradicted_or_stale_never_silently_trusted(client, user_client):
    from app.models.trading import MT5Account, Trade
    from app.models.user import User
    from app.services.v7_view import desk

    db = SessionLocal()
    uid = db.query(User).filter_by(phone="+10000000001").first().id
    try:
        v7acc = MT5Account(user_id=uid, broker="demo", server="d1", login="52834417", account_name="V7-6 Agent",
                           status="active", last_heartbeat_at=utcnow() - timedelta(days=3))
        v18acc = MT5Account(user_id=uid, broker="demo", server="d1", login="52901228", account_name="V18-AI",
                            status="active", last_heartbeat_at=utcnow() - timedelta(minutes=5))
        db.add_all([v7acc, v18acc])
        db.commit()
        old = utcnow() - timedelta(days=20)
        db.add(Trade(user_id=uid, account_id=v7acc.id, symbol="LR5149A", direction="SELL", status="pending",
                     ticket="LR-1", entry_price=64.7, lots=0.03, open_time=old, updated_at=old))
        db.add(Trade(user_id=uid, account_id=v18acc.id, symbol="LR5149B", direction="SELL", status="open",
                     ticket="LR-2", entry_price=1.154, lots=0.25, open_time=utcnow() - timedelta(hours=2),
                     updated_at=utcnow() - timedelta(minutes=5)))
        db.commit()
        for sym in ("LR5149A", "LR5149B"):
            assert client.post("/webhooks/brain/decision", headers=H, json={
                "system": "v7", "symbol": sym, "direction": "SELL", "status": "rejected",
                "reason": "R:R 0.5 below minimum 1.0", "signal_id": f"LR-{sym}"}).status_code == 200
        _post_hb(client, balance=1000.0, bridge_ok=True, account_login="52834417", reconciliation=[])
        d = desk(db, user_id=uid)
        assert d["recon"]["state"] == "FLAT"
        cards = {c["symbol"]: c for c in d["cards"]}
        a = cards["LR5149A"]
        fa = a["live_flags"][next(iter(a["live_flags"]))]
        assert any(f.startswith("CONTRADICTED by v7") for f in fa)            # v7's bridge lists nothing on 52834417
        assert any(f.startswith("STALE") for f in fa) and any("reporter silent" in f for f in fa)
        b = cards["LR5149B"]
        fb = b["live_flags"][next(iter(b["live_flags"]))]
        assert fb == []                                                        # fresh row on the v18 account: no flag
        assert b["live_logins"][next(iter(b["live_logins"]))] == "52901228"
        page = user_client.get("/v7").text
        assert "CONTRADICTED by v7" in page and "acct 52901228" in page and "not v7's" in page
        # the rows themselves are untouched: still pending/open in the table
        assert db.query(Trade).filter_by(ticket="LR-1").first().status == "pending"
    finally:
        from app.models.trading import DecisionEvent
        db.query(Trade).filter(Trade.ticket.in_(("LR-1", "LR-2"))).delete(synchronize_session=False)
        db.query(DecisionEvent).filter(DecisionEvent.symbol.in_(("LR5149A", "LR5149B"))).delete(synchronize_session=False)
        db.query(MT5Account).filter(MT5Account.login.in_(("52834417", "52901228")), MT5Account.user_id == uid).delete(synchronize_session=False)
        db.commit()
        db.close()
