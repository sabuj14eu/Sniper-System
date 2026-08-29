"""v4.90 — the SENSOR VERSION BOUNDARY.

Shyam is about to change a Pine CALCULATION. The constitution's rule —
"a sensor that keeps changing measures nothing" — is survivable only if
the change is VISIBLE in the evidence: statistics pooled across the
boundary compare two different instruments.

- signals group by the payload's `pine_v` (APPEND-ONLY key: nothing is
  renamed or removed, and the ingest already passes unknown keys
  through);
- rows from before the stamp read UNSTAMPED and are NEVER back-filled;
- more than one group renders the loud MIXED banner on /desk.
"""
from datetime import timedelta

from app.database import SessionLocal
from app.models.trading import Signal
from app.models.user import utcnow

H = {"X-Brain-Secret": "test-brain-secret"}


def _clean(db):
    db.query(Signal).filter(Signal.signal_id.like("SV-%")).delete(
        synchronize_session=False)
    db.commit()


def test_unknown_pine_v_key_passes_through_the_ingest_untouched(client):
    """Iron Rule 2: append-only. A new key must survive verbatim."""
    db = SessionLocal()
    try:
        _clean(db)
        r = client.post("/webhooks/brain/signal", headers=H, json={
            "system": "v18", "signal_id": "SV-1", "symbol": "GOLD",
            "direction": "BUY", "entry": 4600.0, "sl": 4590.0,
            "tp1": 4620.0, "pine_v": "18.13"})
        assert r.status_code == 200
        row = db.query(Signal).filter_by(signal_id="SV-1").one()
        assert row.raw_payload["pine_v"] == "18.13"   # stored verbatim
    finally:
        _clean(db)
        db.close()


def test_mixed_versions_raise_the_boundary_and_unstamped_stays_unstamped(client, user_client):
    from app.services.evidence_integrity import sensor_versions

    db = SessionLocal()
    try:
        _clean(db)
        now = utcnow()
        db.add(Signal(signal_id="SV-old", system="v18", symbol="GOLD",
                      direction="BUY", raw_payload={},          # no stamp
                      created_at=now - timedelta(days=3)))
        db.add(Signal(signal_id="SV-new", system="v18", symbol="GOLD",
                      direction="SELL", raw_payload={"pine_v": "18.13"},
                      created_at=now))
        db.commit()
        r = sensor_versions.__wrapped__(db)      # bypass the 60s cache
        names = [v["version"] for v in r["versions"]]
        assert "UNSTAMPED" in names and "18.13" in names
        assert r["mixed"] is True
        assert "two different instruments" in r["note"]
        # never back-filled: the old row is not silently claimed by 18.13
        old = next(v for v in r["versions"] if v["version"] == "UNSTAMPED")
        assert old["n"] >= 1
        page = user_client.get("/desk").text
        assert "MIXED SENSOR POPULATION" in page
    finally:
        _clean(db)
        db.close()
