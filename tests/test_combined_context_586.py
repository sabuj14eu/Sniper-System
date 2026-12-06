"""v5.86 — 🧭 COMBINED MARKET CONTEXT (combined-context-v1): the audit cases
Shyam asked for, INPUTS → STATE → REASON, through the pure rule; conventions
never count; war / CPI / oil never become a direction; the DB composer
never raises and separates the four layers."""
from scripts.combined_audit import CASES, run


def test_every_audit_case_produces_the_expected_state():
    for c in CASES:
        r = run(c)
        for k, v in c["expect"].items():
            assert r[k] == v, (c["name"], k, r[k], v, r["why"])
        # a convention is never in the counted list
        assert not any(n in r["counted"] for n in ("DXY", "US10Y", "OIL", "news polarity (publishers)"))
        assert "Context is not treated as independent confirmation" in r["conclusion"]


def test_war_and_hot_cpi_never_become_a_direction():
    war = next(c for c in CASES if c["name"].startswith("geopolitical"))
    r = run(war)
    assert r["news"]["validated_direction"] == "UNKNOWN" and "WAR" in r["unknown_effects"]
    assert r["direction"] == "BEARISH" and "validated news effect" not in r["counted"]   # the facts, not the war, made it bearish
    cpi = next(c for c in CASES if c["name"].startswith("CPI"))
    r = run(cpi)
    assert "MACRO" in r["unknown_effects"] and "DXY" in r["conventions_not_counted"]


def test_composer_never_raises_and_keeps_layers(client):
    from app.database import SessionLocal
    from app.services.combined_context import combined_context, compact

    db = SessionLocal()
    try:
        c = combined_context(db, "GOLD")
        assert c["state"] in ("ALIGNED", "MIXED", "CONFLICT", "UNKNOWN") and c["rule"] == "combined-context-v1"
        layers = {i["layer"] for i in c["inputs"]}
        assert {"FACT", "CONTEXT"} <= layers
        names = {i["name"] for i in c["inputs"]}
        assert {"DXY", "US10Y", "OIL", "MT5 exposure", "war / geopolitics", "macro event (calendar)"} <= names
        oil = next(i for i in c["inputs"] if i["name"] == "OIL")
        assert oil["direction"] == "UNKNOWN" and oil["state"] == "NOT TRACKED"     # no OIL candles in the seed
        s = compact(c)
        assert s["oil"] == "UNKNOWN" and s["war"] in ("ACTIVE", "NONE", "UNKNOWN") and s["session"]
        assert "MARKET CONTEXT" not in c["label"]     # the label is the state, never a trade word
    finally:
        db.close()


def test_desk_and_live_render_the_combined_context(client, user_client):
    from datetime import datetime, timedelta, timezone
    from app.database import SessionLocal
    from app.models.trading import Candle

    db = SessionLocal()                                   # a symbol is tracked once it has candles
    try:
        now = datetime.now(timezone.utc).replace(second=0, microsecond=0)
        for i in range(3):
            db.add(Candle(symbol="CMBX", tf="1h", ts=now - timedelta(hours=i + 1),
                          open=100.0, high=101.0, low=99.0, close=100.5, volume=1, source="t586"))
        db.commit()
    finally:
        db.close()
    r = user_client.get("/desk/context?symbol=CMBX")
    assert r.status_code == 200 and "COMBINED MARKET CONTEXT" in r.text and "COMBINED CONCLUSION" in r.text
    assert "COMBINED STATE: UNKNOWN" in r.text          # a symbol with three bars can count nothing
    r = user_client.get("/live")
    assert r.status_code == 200 and "Combined context" in r.text


def test_oil_direction_comes_from_own_4h_structure_context_only(client):
    """v5.100 — OIL reads its direction from the platform's own closed 4h bars
    (swing structure), fresh-gated, context never counted (explicit decision)."""
    from datetime import datetime, timedelta, timezone

    from app.database import SessionLocal
    from app.models.trading import Candle
    from app.services.combined_context import _oil_market, combined_context

    db = SessionLocal()
    try:
        now = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
        # 80 closed 4h bars in 5-bar zigzag legs drifting down: each swing high and
        # swing low below the last → LH/LL (a monotonic series has no swings at all)
        rows = []
        for j, i in enumerate(range(80, 0, -1)):
            leg, k = divmod(j, 5)
            base = 90.0 - j * 0.2 + (k * 0.5 if leg % 2 == 0 else (4 - k) * 0.5)
            rows.append(Candle(symbol="OIL", tf="4h", ts=now - timedelta(hours=4 * i), open=base, high=base + 0.3,
                               low=base - 0.3, close=base + 0.05, volume=1, source="test"))
        db.add_all(rows); db.commit()
        m = _oil_market(db, now)
        assert m["state"] == "LIVE" and m["direction"] == "BEARISH" and "LH/LL" in m["detail"] and "oil-structure-v1" in m["detail"]
        c = combined_context(db, "GOLD", now)
        oil = next(i for i in c["inputs"] if i["name"] == "OIL")
        assert oil["direction"] == "BEARISH" and oil["state"] == "LIVE" and "OIL" not in c["counted"]
        # when the newest stored bar is days old the leg is STALE → UNKNOWN, never a direction
        db.query(Candle).filter(Candle.symbol == "OIL", Candle.source == "test",
                                Candle.ts > now - timedelta(hours=4 * 20)).delete(); db.commit()
        m2 = _oil_market(db, now)
        assert m2["state"] == "STALE" and m2["direction"] == "UNKNOWN"
    finally:
        db.query(Candle).filter(Candle.symbol == "OIL", Candle.source == "test").delete(); db.commit(); db.close()
