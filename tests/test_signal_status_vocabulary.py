"""v4.18 — a status the platform doesn't know must fail LOUDLY, and the
202 backfilled v7 trades must be readable without a re-send.

The bug, verbatim from the bot box's report: 202 posts to
/webhooks/brain/signal, system BSv7, status "closed", every one answered
2xx — and nothing showed. Diagnosis: the row WAS stored (raw_payload is
verbatim, Iron Rule 2), but the inline status whitelist silently dropped
"closed", leaving the column at "pending". The class of bug is the
silence, so these tests pin three things: the word is accepted now, an
unknown word leaves a visible event, and the stored rows repair from
raw_payload with no re-send.
"""
H = {"X-Brain-Secret": "test-brain-secret"}


def _post(client, **kw):
    body = {"signal_id": kw.pop("signal_id"), "system": "BSv7",
            "symbol": "GOLD", "direction": "BUY", "entry": 4400.0,
            "sl": 4390.0, "tp1": 4420.0, **kw}
    r = client.post("/webhooks/brain/signal", headers=H, json=body)
    assert r.status_code == 200, r.text
    return r


def test_a_backfilled_closed_trade_is_stored_closed(client):
    """The exact payload shape of the journal backfill: BSv7, closed,
    backfill:true, id v7-<signal_id>."""
    from app.database import SessionLocal
    from app.models.trading import Signal

    db = SessionLocal()
    db.query(Signal).filter(Signal.signal_id == "v7-BF-001").delete()
    db.commit()
    db.close()

    _post(client, signal_id="v7-BF-001", status="closed", outcome="win",
          backfill=True, pnl_net=12.4, exit_reason="tp")
    db = SessionLocal()
    sig = db.query(Signal).filter_by(signal_id="v7-BF-001").one()
    assert sig.status == "closed"                      # the fix
    assert sig.system == "v7" and sig.outcome == "win"
    assert sig.raw_payload["backfill"] is True         # verbatim, always
    assert sig.raw_payload["pnl_net"] == 12.4          # unknown keys pass through
    db.query(Signal).filter(Signal.signal_id == "v7-BF-001").delete()
    db.commit()
    db.close()


def test_an_unknown_status_is_kept_verbatim_and_flagged_never_silent(client):
    """The permanent part: the NEXT new word cannot vanish. The column
    keeps a known value, raw_payload keeps the truth, and the timeline
    carries a status_unrecognized event a human will actually see."""
    from app.database import SessionLocal
    from app.models.trading import Signal, SignalEvent

    db = SessionLocal()
    db.query(Signal).filter(Signal.signal_id == "v7-WEIRD-1").delete()
    db.commit()
    db.close()

    _post(client, signal_id="v7-WEIRD-1", status="liquidated")
    db = SessionLocal()
    sig = db.query(Signal).filter_by(signal_id="v7-WEIRD-1").one()
    assert sig.status == "pending"                     # column never corrupted
    assert sig.raw_payload["status"] == "liquidated"   # truth preserved
    ev = (db.query(SignalEvent)
          .filter_by(signal_id=sig.id, stage="status_unrecognized").one())
    assert "'liquidated'" in ev.detail and "raw_payload" in ev.detail
    db.query(SignalEvent).filter_by(signal_id=sig.id).delete()
    db.query(Signal).filter(Signal.signal_id == "v7-WEIRD-1").delete()
    db.commit()
    db.close()


def test_the_202_stored_rows_repair_from_raw_payload_without_resend(client):
    """Iron Rule 2's payoff: the backfill does NOT need re-sending. Rows
    stored under the old whitelist carry status="closed" in raw_payload;
    the idempotent startup repair fixes the column and leaves the
    correction on the timeline."""
    from app.database import SessionLocal
    from app.models.trading import Signal, SignalEvent
    from app.routers.webhooks import repair_signal_statuses

    db = SessionLocal()
    for sid in ("v7-OLD-1", "v7-OLD-2", "v7-OLD-3"):
        db.query(Signal).filter(Signal.signal_id == sid).delete()
    db.commit()
    # rows exactly as the old code left them: column pending, raw closed
    db.add_all([
        Signal(signal_id="v7-OLD-1", system="v7", symbol="GOLD",
               direction="BUY", status="pending",
               raw_payload={"status": "closed", "backfill": True}),
        Signal(signal_id="v7-OLD-2", system="v7", symbol="SILVER",
               direction="SELL", status="pending",
               raw_payload={"status": "closed", "backfill": True}),
        # a REAL pending signal must not be touched
        Signal(signal_id="v7-OLD-3", system="v7", symbol="BTC",
               direction="BUY", status="pending",
               raw_payload={"status": "pending"}),
    ])
    db.commit()

    assert repair_signal_statuses(db) == 2
    fixed = {s.signal_id: s.status for s in
             db.query(Signal).filter(Signal.signal_id.like("v7-OLD-%"))}
    assert fixed == {"v7-OLD-1": "closed", "v7-OLD-2": "closed",
                     "v7-OLD-3": "pending"}
    # the correction is on the timeline, not silent
    sig1 = db.query(Signal).filter_by(signal_id="v7-OLD-1").one()
    ev = (db.query(SignalEvent)
          .filter_by(signal_id=sig1.id, stage="status_change").one())
    assert "v4.18 repair" in ev.detail

    assert repair_signal_statuses(db) == 0             # idempotent
    for sid in ("v7-OLD-1", "v7-OLD-2", "v7-OLD-3"):
        row = db.query(Signal).filter_by(signal_id=sid).one()
        db.query(SignalEvent).filter_by(signal_id=row.id).delete()
        db.query(Signal).filter_by(id=row.id).delete()
    db.commit()
    db.close()
