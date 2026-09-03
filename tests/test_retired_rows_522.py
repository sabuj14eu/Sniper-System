"""v5.22 — three rows retired by Shyam's decision; RETIRED renders
everywhere STALE used to, named and dated, never inferred."""
from datetime import datetime, timedelta

import pytest


@pytest.fixture
def retired_row(monkeypatch):
    from app.database import SessionLocal
    from app.models.trading import MarketBias
    from app.services import engineering

    monkeypatch.setitem(engineering.RETIRED_SYMBOLS, "ZRET",
                        ("2026-09-03 09:30 UTC", "test: by decision"))
    db = SessionLocal()
    try:
        db.add(MarketBias(symbol="ZRET", trend="neutral", confidence=40.0,
                          updated_at=datetime.utcnow() - timedelta(days=22)))
        db.commit()
    finally:
        db.close()
    yield "ZRET"
    db = SessionLocal()
    try:
        db.query(MarketBias).filter_by(symbol="ZRET").delete()
        db.commit()
    finally:
        db.close()


def test_the_three_are_retired_with_shyams_reasons():
    from app.services.engineering import is_retired

    for sym in ("XRPUSD", "USA500", "USOIL"):
        rec = is_retired(sym)
        assert rec and rec[0].startswith("2026-09-03")
        assert "by decision" in rec[1] and "history stays" in rec[1]
    assert is_retired("XRP") is None      # the LIVE successor is not retired


def test_radar_and_macro_say_retired_not_stale(client, user_client, retired_row):
    from app.database import SessionLocal
    from app.routers.workspace import radar_rows

    db = SessionLocal()
    try:
        row = next(r for r in radar_rows(db, ["ZRET"]) if r["symbol"] == "ZRET")
        assert row["retired"] and row["stale_h"]        # both facts kept
    finally:
        db.close()
    radar = user_client.get("/radar").text
    assert "RETIRED" in radar
    i = radar.index("ZRET")
    assert "STALE 22d" not in radar[i:i + 1500]
    macro = user_client.get("/macro").text
    j = macro.index("ZRET")
    assert "RETIRED" in macro[j:j + 800] and "was NEUTRAL" not in macro[j:j + 800]


def test_retirement_is_never_inferred_from_silence(client):
    """A 22-day-silent row that nobody retired stays STALE — loud."""
    from app.database import SessionLocal
    from app.models.trading import MarketBias
    from app.routers.workspace import radar_rows

    db = SessionLocal()
    try:
        db.add(MarketBias(symbol="ZQUIET", trend="neutral", confidence=40.0,
                          updated_at=datetime.utcnow() - timedelta(days=22)))
        db.commit()
        row = next(r for r in radar_rows(db, ["ZQUIET"]))
        assert row["retired"] is None and row["stale_h"]
    finally:
        db.query(MarketBias).filter_by(symbol="ZQUIET").delete()
        db.commit()
        db.close()
