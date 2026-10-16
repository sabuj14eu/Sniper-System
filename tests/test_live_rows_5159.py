"""v5.159 — a platform row the broker's live set no longer carries is a RECORD,
not exposure (Shyam's decision 2026-10-16: "build").

The laws under test:
- the reporter re-posts every live ticket every cycle and stamps `updated_at`,
  so a row untouched > STALE_ROW_MIN under a FRESH heartbeat is ABSENT from the
  broker's live set: it never blocks and is listed as a STALE RECORD;
- under a stale heartbeat nothing is proven: the old rule (UNKNOWN, blocks) holds;
- the structural panel and the combined card ignore absent rows the same way;
- `scripts.stale_live_rows` reports, and with --apply --actor retires PENDING
  records only (status cancelled, reason on the row, one audit line); an OPEN
  record is reported and never written; nothing is deleted.
"""
from datetime import timedelta

from app.database import SessionLocal
from app.models.user import utcnow


def _account(db, login, hb_min):
    from app.models.trading import MT5Account
    from app.models.user import User

    uid = db.query(User).order_by(User.id).first().id
    acc = MT5Account(user_id=uid, broker="demo", server="d1", login=login, account_name=f"{login} agent",
                     status="active", last_heartbeat_at=utcnow() - timedelta(minutes=hb_min))
    db.add(acc)
    db.flush()
    return uid, acc


def _trade(db, uid, acc, symbol, ticket, direction, status, entry, opened_min, touched_min):
    from app.models.trading import Trade

    now = utcnow()
    db.add(Trade(user_id=uid, account_id=acc.id, symbol=symbol, direction=direction, lots=0.02,
                 entry_price=entry, status=status, ticket=ticket,
                 open_time=now - timedelta(minutes=opened_min),
                 updated_at=(now - timedelta(minutes=touched_min)) if touched_min is not None else None))


def _clean(db, symbol, login):
    from app.models.user import AuditLog
    from app.models.trading import MT5Account, Trade

    db.query(Trade).filter(Trade.symbol == symbol).delete()
    db.query(MT5Account).filter(MT5Account.login == login).delete()
    db.query(AuditLog).filter(AuditLog.action == "trade.cancel_stale_pending").delete()
    db.commit()


def test_a_row_absent_from_a_fresh_heartbeat_is_a_stale_record_not_exposure(client):
    from app.services import live_opps as lo

    db = SessionLocal()
    _clean(db, "LR59", "LR59ACC")
    try:
        uid, acc = _account(db, "LR59ACC", hb_min=1)
        _trade(db, uid, acc, "LR59", "LIVE1", "BUY", "pending", 98.0, opened_min=120, touched_min=1)
        _trade(db, uid, acc, "LR59", "PHANTOM", "BUY", "pending", 4330.08, opened_min=45 * 1440, touched_min=None)
        _trade(db, uid, acc, "LR59", "OLDOPEN", "SELL", "open", 100.5, opened_min=600, touched_min=40)
        db.commit()
        now = utcnow()
        exp = lo.mt5_exposure(db, ["LR59"], now)
        by = {e["ticket"]: e for e in exp["LR59"]}
        assert by["LIVE1"]["fresh"] and not by["LIVE1"]["absent"]
        assert by["PHANTOM"]["absent"] and not by["PHANTOM"]["fresh"] and "live set" in by["PHANTOM"]["why"]
        assert by["OLDOPEN"]["absent"] and by["OLDOPEN"]["touched_min"] >= 40
        # a SELL side: the live BUY pending is OPPOSITE; the phantom is listed, never counted
        s = {"symbol": "LR59", "direction": "SELL"}
        lo._annotate_mt5(s, exp["LR59"], exp["_heartbeat_min"])
        assert s["mt5"]["state"] == "OPPOSITE" and s["mt5"]["stale_records"] == 2
        assert any("STALE RECORD (ignored)" in r and "4330.08" in r for r in s["mt5"]["rows"])
        # with no live row at all the side reads NONE — the phantom does not block
        rows = [e for e in exp["LR59"] if e["ticket"] != "LIVE1"]
        s = {"symbol": "LR59", "direction": "BUY"}
        lo._annotate_mt5(s, rows, exp["_heartbeat_min"])
        assert s["mt5"]["state"] == "NONE" and "stale platform record(s) ignored" in s["mt5"]["note"]
        assert "PHANTOM" in s["mt5"]["note"]
        # under a STALE heartbeat nothing is proven: the same rows are UNKNOWN and still block
        acc.last_heartbeat_at = utcnow() - timedelta(minutes=30)
        db.commit()
        exp = lo.mt5_exposure(db, ["LR59"], utcnow())
        assert not any(e["absent"] for e in exp["LR59"])
        s = {"symbol": "LR59", "direction": "BUY"}
        lo._annotate_mt5(s, exp["LR59"], exp["_heartbeat_min"])
        assert s["mt5"]["state"] == "UNKNOWN" and "verify in MT5" in s["mt5"]["note"]
    finally:
        _clean(db, "LR59", "LR59ACC")
        db.close()


def test_the_panel_and_the_combined_card_ignore_absent_rows(client):
    from app.services.combined_context import combined_context
    from app.services.structural_panel import annotate_exposure

    phantom = {"account": "V7-6 Agent", "status": "pending", "direction": "BUY", "entry": 4330.08, "lots": 0.02,
               "ticket": "1900808980", "heartbeat_min": 1, "fresh": False, "absent": True, "touched_min": 64000,
               "why": "ticket 1900808980 not re-posted for 64000 min while its heartbeat is 1 min old"}
    p = {"symbol": "LR59P", "sell": {"symbol": "LR59P", "direction": "SELL"}, "buy": {"symbol": "LR59P", "direction": "BUY"},
         "stops": {"BUY STOP": {"symbol": "LR59P", "direction": "BUY"}, "SELL STOP": {"symbol": "LR59P", "direction": "SELL"}}}
    annotate_exposure(p, [phantom], 1)
    assert p["mt5"]["state"] == "NONE" and p["mt5"]["stale_records"] == 1
    assert any("STALE RECORD (ignored)" in r for r in p["mt5"]["rows"])
    assert p["sell"]["mt5"]["state"] == "NONE" and p["buy"]["mt5"]["state"] == "NONE"
    db = SessionLocal()
    try:
        cc = combined_context(db, "LR59P", utcnow(), exposure={"LR59P": [phantom], "_heartbeat_min": 1})
        assert cc["mt5"]["state"] == "NONE" and "1 stale platform record(s) ignored" in cc["mt5"]["detail"]
        assert "EXPOSURE CONFLICT" not in (cc.get("why_no_trade") or {}).get("text", "")
    finally:
        db.close()


def test_stale_live_rows_script_reports_then_retires_pendings_only(client, capsys):
    import scripts.stale_live_rows as script
    from app.models.user import AuditLog
    from app.models.trading import Trade

    db = SessionLocal()
    _clean(db, "LR59S", "LR59SACC")
    try:
        uid, acc = _account(db, "LR59SACC", hb_min=1)
        _trade(db, uid, acc, "LR59S", "S-LIVE", "BUY", "pending", 98.0, opened_min=120, touched_min=1)
        _trade(db, uid, acc, "LR59S", "S-PHANTOM", "BUY", "pending", 4330.08, opened_min=45 * 1440, touched_min=None)
        _trade(db, uid, acc, "LR59S", "S-OLDOPEN", "SELL", "open", 100.5, opened_min=600, touched_min=40)
        db.commit()
        assert script.main([]) == 0
        out = capsys.readouterr().out
        assert "S-PHANTOM" in out and "ABSENT" in out and "nothing written" in out
        assert db.query(Trade).filter_by(ticket="S-PHANTOM").first().status == "pending"
        assert script.main(["--apply"]) == 2                               # no actor, no write
        assert script.main(["--apply", "--actor=shyam"]) == 0
        out = capsys.readouterr().out
        assert "retired 1 pending record(s)" in out and "1 open record(s) left as reported" in out
        db.expire_all()
        ph = db.query(Trade).filter_by(ticket="S-PHANTOM").first()
        assert ph.status == "cancelled" and "by shyam" in ph.notes and "absent from MT5" in ph.notes
        assert db.query(Trade).filter_by(ticket="S-OLDOPEN").first().status == "open"     # never written
        assert db.query(Trade).filter_by(ticket="S-LIVE").first().status == "pending"
        a = db.query(AuditLog).filter_by(action="trade.cancel_stale_pending").all()
        assert len(a) == 1 and a[0].actor == "shyam" and "S-PHANTOM" in a[0].detail
    finally:
        _clean(db, "LR59S", "LR59SACC")
        db.close()
