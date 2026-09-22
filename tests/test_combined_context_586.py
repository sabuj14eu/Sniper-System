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
        assert oil["direction"] == "UNKNOWN" and oil["state"] == "NOT TRACKED"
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
    r = user_client.get("/desk?symbol=CMBX")
    assert r.status_code == 200 and "COMBINED MARKET CONTEXT" in r.text and "COMBINED CONCLUSION" in r.text
    assert "COMBINED STATE: UNKNOWN" in r.text          # a symbol with three bars can count nothing
    r = user_client.get("/live")
    assert r.status_code == 200 and "Combined context" in r.text
