"""v4.90 — the SENSOR VERSION BOUNDARY.

Shyam is about to change a Pine CALCULATION. The constitution's rule —
"a sensor that keeps changing measures nothing" — is survivable only if
the change is VISIBLE in the evidence: statistics pooled across the
boundary compare two different instruments.

- signals group by Pine's OWN `pine_ver` key (present since v18.8 — no
  new key was added: two version keys would one day disagree);
- only PRE-v18.8 rows read UNSTAMPED, and are NEVER back-filled;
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


def test_pine_ver_is_the_real_key_and_survives_the_ingest(client):
    """v4.91 — the key is `pine_ver` (since v18.8), NOT `pine_v`. v4.90
    read the wrong name and would have called every signal UNSTAMPED
    forever; this test pins the real one."""
    db = SessionLocal()
    try:
        _clean(db)
        r = client.post("/webhooks/brain/signal", headers=H, json={
            "system": "v18", "signal_id": "SV-1", "symbol": "GOLD",
            "direction": "BUY", "entry": 4600.0, "sl": 4590.0,
            "tp1": 4620.0, "pine_ver": "18.13"})
        assert r.status_code == 200
        row = db.query(Signal).filter_by(signal_id="SV-1").one()
        assert row.raw_payload["pine_ver"] == "18.13"  # stored verbatim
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
                      direction="SELL", raw_payload={"pine_ver": "18.13"},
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
        page = user_client.get("/evidence").text   # v5.11: moved off /desk
        assert "MIXED SENSOR POPULATION" in page
    finally:
        _clean(db)
        db.close()


def test_v491_the_key_name_is_verified_against_pine_itself():
    """A CLOCK NEEDS TWO WITNESSES, applied to a field name.

    v4.90 claimed "the payload has no version key" from a case-sensitive
    grep that searched `pineVer`/`PINE_VER` and missed the lowercase
    `pine_ver` that has shipped since v18.8. The platform then read a
    key that does not exist, which would have labelled every signal
    UNSTAMPED forever — a wrong answer that LOOKS like a clean answer,
    exactly the failure mode this repo keeps meeting.

    So the name is no longer asserted from memory: it is read from the
    indicator source, the second witness. If Pine ever renames it (it
    must not — append-only), this test fails loudly instead of the page
    quietly showing UNSTAMPED.
    """
    from pathlib import Path

    src = Path("pine/BrotherSniperULTIMATE_v18_FINAL_v6.pine").read_text()
    assert '"pine_ver"' in src, "Pine no longer emits pine_ver"

    import inspect

    from app.services.evidence_integrity import sensor_versions

    reader = inspect.getsource(sensor_versions.__wrapped__)
    assert '"pine_ver"' in reader, "the read model must key on pine_ver"
    # and it must be read FIRST, before any legacy alias
    assert reader.index('"pine_ver"') < reader.index('"pine_v"')
