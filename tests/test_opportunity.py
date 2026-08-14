"""v3.0.1 canonical SignalOpportunity — one Pine signal, two bot
responses, one research sample. Raw rows stay append-only; only the
analytical view dedupes."""
from datetime import timedelta
from types import SimpleNamespace

from app.models.user import utcnow


def _sig(i, system, symbol="SILVER", direction="BUY", entry=65.663, sl=65.07,
         tp1=66.309, status="approved", pine=None, minutes_ago=60, grade="A"):
    return SimpleNamespace(
        id=i, system=system, symbol=symbol, direction=direction, entry=entry,
        sl=sl, tp1=tp1, status=status, grade=grade, outcome="", tf="15m",
        created_at=utcnow() - timedelta(minutes=minutes_ago),
        raw_payload={"pine_signal_id": pine} if pine else {})


def test_pine_id_joins_two_arms_into_one_opportunity():
    from app.services.opportunity import group_signals

    v18 = _sig(1, "v18", pine="PS-1", status="approved")
    v7 = _sig(2, "v7", pine="PS-1", status="rejected", sl=None, tp1=None)
    opps = group_signals([v18, v7])
    assert len(opps) == 1
    o = opps[0]
    assert o["id_kind"] == "PINE_ID"
    assert o["arms"] == {"v18": "approved", "v7": "rejected"}
    assert o["disagreement"] is True                  # ⚡ the interesting case
    assert o["canonical"] is v18                      # leveled arm speaks
    assert o["production"] == "APPROVED"              # any arm acted


def test_fallback_id_window_join_and_separation():
    """No pine_signal_id: same symbol+direction+entry within 30min = one
    opportunity marked FALLBACK_ID; different entries or >30min = separate."""
    from app.services.opportunity import group_signals

    a = _sig(1, "v7", minutes_ago=63, status="rejected")     # 13:30-style
    b = _sig(2, "v18", minutes_ago=60, status="approved")    # 13:33-style
    opps = group_signals([a, b])
    assert len(opps) == 1 and opps[0]["id_kind"] == "FALLBACK_ID"
    assert opps[0]["production"] == "APPROVED"

    c = _sig(3, "v18", entry=65.0, minutes_ago=58)           # different entry
    d = _sig(4, "v18", minutes_ago=200)                      # too far in time
    opps = group_signals([a, b, c, d])
    assert len(opps) == 3                             # never silently merged


def test_gate_stats_counts_opportunities_once(client):
    """The funnel research lane counts the SILVER pair as ONE sample and
    reports rows vs opportunities + arm columns on the page."""
    from app.database import SessionLocal
    from app.models.trading import Signal
    from app.services.gate_audit import gate_stats

    db = SessionLocal()
    for i, (system, status, sid) in enumerate(
            [("v18", "approved", "OPP-A18"), ("v7", "rejected", "OPP-A7")]):
        if db.query(Signal).filter_by(signal_id=sid).first() is None:
            db.add(Signal(signal_id=sid, system=system, symbol="OPPSYM",
                          tf="15m", direction="BUY", entry=500.0, sl=495.0,
                          tp1=510.0, grade="A", status=status,
                          raw_payload={"pine_signal_id": "PS-OPP-1"}))
    db.commit()
    stats = gate_stats(db, days=7)
    ours = [s for s in stats["shadows"] if s["symbol"] == "OPPSYM"]
    assert len(ours) == 1                             # two rows, one sample
    assert ours[0]["arms"] == {"v18": "approved", "v7": "rejected"}
    assert ours[0]["klass"] == "APPROVED"
    assert stats["raw_rows"] >= stats["opportunities"]
    for sid in ("OPP-A18", "OPP-A7"):
        db.query(Signal).filter_by(signal_id=sid).delete()
    db.commit()
    db.close()


def test_trading_page_one_card_two_arms(admin_client, client):
    from app.database import SessionLocal
    from app.models.trading import Signal

    db = SessionLocal()
    for system, status, sid in [("v18", "approved", "CARD-18"),
                                ("v7", "rejected", "CARD-7")]:
        if db.query(Signal).filter_by(signal_id=sid).first() is None:
            db.add(Signal(signal_id=sid, system=system, symbol="CARDSYM",
                          tf="15m", direction="BUY", entry=750.0, sl=745.0,
                          tp1=760.0, grade="B", status=status,
                          raw_payload={"pine_signal_id": "PS-CARD-1"}))
    db.commit()
    page = admin_client.get("/trading")
    assert page.status_code == 200
    assert page.text.count("CARDSYM") == 1            # ONE card, not two
    assert "ARMS DISAGREE" in page.text
    assert "🧠 v18" in page.text and "🤖 v7" in page.text
    for sid in ("CARD-18", "CARD-7"):
        db.query(Signal).filter_by(signal_id=sid).delete()
    db.commit()
    db.close()


def test_asset_page_merges_legacy_arms_into_one_row(admin_client, client):
    """v3.12: the asset table header promises 'two arms ... shown as one
    row'. pair_signals only joined on pine_signal_id, so pre-field rows
    split in two. The canonical grouping merges them by the deterministic
    fallback join, and marks HOW they were joined."""
    from app.database import SessionLocal
    from app.models.trading import Signal
    from app.models.user import utcnow

    db = SessionLocal()
    for sid in ("LEG-18", "LEG-7"):
        db.query(Signal).filter_by(signal_id=sid).delete()
    base = utcnow() - timedelta(minutes=40)
    # Same Pine signal, no pine_signal_id (legacy), arms 2 minutes apart.
    db.add(Signal(signal_id="LEG-18", system="v18", symbol="LEGACYSYM",
                  tf="15m", direction="BUY", entry=4371.59, sl=4356.01,
                  tp1=4388.58, grade="A", status="approved",
                  created_at=base, raw_payload={}))
    db.add(Signal(signal_id="LEG-7", system="v7", symbol="LEGACYSYM",
                  tf="15m", direction="BUY", entry=4371.59, sl=4356.01,
                  tp1=4388.58, grade="A", status="rejected",
                  created_at=base - timedelta(minutes=2), raw_payload={}))
    db.commit()

    page = admin_client.get("/asset/LEGACYSYM")
    assert page.status_code == 200
    # ONE row: both arm verdicts appear, and the join method is disclosed.
    assert page.text.count("4371.59") == 1
    assert "FALLBACK_ID" in page.text
    assert "⚡" in page.text                     # the arms disagreed

    for sid in ("LEG-18", "LEG-7"):
        db.query(Signal).filter_by(signal_id=sid).delete()
    db.commit()
    db.close()
