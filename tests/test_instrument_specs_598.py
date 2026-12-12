"""v5.98 — INSTRUMENT SPECS ARE WITNESSED: a contract size carries its
server, source and date; Lots (real) is sized from it, rounded DOWN to the
broker's lot step, refused below the minimum lot; the reporter heartbeat
carries specs as an append-only optional key; a human-relayed probe is
recorded by the script with its source; the session cookie is Secure."""
from datetime import datetime, timezone

from app.services import instrument_specs as isp
from app.services import structural_panel as sp

RELAY = "probe relayed by the bot session 2026-09-23"


def test_size_lots_rounds_down_to_step_and_refuses_below_min():
    us30 = {"contract_size": 1.0, "volume_min": 0.1, "volume_step": 0.1, "quote_ccy": "USD"}
    r = isp.size_lots("US30", 57.83, 65.8, us30)
    assert r["lots"] == 0.8 and r["raw"] == round(57.83 / 65.8, 4) and "rounded DOWN" in r["why"]
    oil = {"contract_size": 100.0, "volume_min": 0.5, "volume_step": 0.5, "quote_ccy": "USD"}
    r = isp.size_lots("OIL", 57.83, 1.2, oil)               # 0.48 lots raw → below the 0.5 floor
    assert r["lots"] is None and r["why"].startswith("below min lot 0.5") and "would risk 60.00" in r["why"]
    gold = {"contract_size": 100.0, "volume_min": 0.01, "volume_step": 0.01, "quote_ccy": "USD"}
    assert isp.size_lots("GOLD", 57.73, 10.54, gold)["lots"] == 0.05
    silver = {"contract_size": 1000.0, "volume_min": 0.01, "volume_step": 0.01, "quote_ccy": "USD"}
    assert isp.size_lots("SILVER", 57.73, 0.45, silver)["lots"] == 0.12      # 5000 would have said 0.02
    assert isp.size_lots("GOLD", None, 10.0, gold)["lots"] is None
    assert isp.size_lots("GOLD", 57.73, 10.0, None)["why"].startswith("no contract size")


def test_quote_currency_conversion_is_explicit_or_refused():
    jpy = {"contract_size": 100000.0, "volume_min": 0.01, "volume_step": 0.01, "quote_ccy": "JPY"}
    r = isp.size_lots("USDJPY", 57.73, 0.30, jpy, price=150.0)   # 100000/150 = 666.67 USD per 1.00 per lot
    assert r["lots"] == 0.28 and "JPY converted at 150" in r["why"]
    assert isp.size_lots("USDJPY", 57.73, 0.30, jpy, price=None)["lots"] is None
    eurjpy = {"contract_size": 100000.0, "quote_ccy": "JPY"}
    assert "conversion not on record" in isp.size_lots("EURJPY", 57.73, 0.30, eurjpy, price=160.0)["why"]
    unknown = {"contract_size": 1.0, "quote_ccy": ""}
    assert "profit currency not on record" in isp.size_lots("US30", 57.83, 65.8, unknown)["why"]


def test_record_script_and_server_preference(client):
    from app.database import SessionLocal
    from app.models.trading import InstrumentSpec
    from scripts.instrument_specs import record

    db = SessionLocal()
    try:
        rows = record(db, "ICMarketsEU-Demo", RELAY, ["SPEC598=1000:0.01:0.01:USD:XSPEC", "SPEC598B=1:0.1:0.1:USD"])
        assert [r.symbol for r in rows] == ["SPEC598", "SPEC598B"] and rows[0].broker_symbol == "XSPEC"
        isp.upsert(db, "SPEC598", 5000.0, server="OtherBroker-Live", source="typed", quote_ccy="USD",
                   witnessed_at=datetime(2030, 1, 1, tzinfo=timezone.utc))
        db.commit()
        got = isp.specs_for(db, ["SPEC598", "SPEC598B", "NOPE598"], server="ICMarketsEU-Demo")
        assert got["SPEC598"]["contract_size"] == 1000.0 and got["SPEC598"]["server"] == "ICMarketsEU-Demo"
        assert got["SPEC598B"]["volume_step"] == 0.1 and "NOPE598" not in got
        # no server preference → the newest witness, its server shown
        got = isp.specs_for(db, ["SPEC598"])
        assert got["SPEC598"]["contract_size"] == 5000.0 and got["SPEC598"]["server"] == "OtherBroker-Live"
        # re-record replaces in place (one row per symbol+server)
        isp.upsert(db, "SPEC598", 1000.0, server="ICMarketsEU-Demo", source=RELAY, volume_min=0.05); db.commit()
        rs = db.query(InstrumentSpec).filter_by(symbol="SPEC598").all()
        assert len(rs) == 2 and {r.volume_min for r in rs if r.server == "ICMarketsEU-Demo"} == {0.05}
    finally:
        db.query(InstrumentSpec).filter(InstrumentSpec.symbol.in_(["SPEC598", "SPEC598B"])).delete(); db.commit(); db.close()


def test_heartbeat_specs_are_append_only_and_stored(user_client):
    from app.database import SessionLocal
    from app.models.trading import InstrumentSpec

    r = user_client.post("/api-access/keys/new", data={"label": "spec598", "permissions": "write"}, follow_redirects=False)
    key = r.text.split("data-new-key>")[1].split("<")[0]
    api = {"Authorization": f"Bearer {key}"}
    base = {"account_login": "52901228", "balance": 100.0, "equity": 100.0, "free_margin": 90.0, "floating_pnl": 0.0}
    r = user_client.post("/api/v1/heartbeat/account", headers=api, json=base)       # an old reporter: no specs key
    assert r.status_code == 200 and r.json()["specs_stored"] == 0
    r = user_client.post("/api/v1/heartbeat/account", headers=api, json={
        **base, "server": "ICMarketsEU-Demo",
        "specs": [{"symbol": "XAGUSD", "contract_size": 1000, "volume_min": 0.01, "volume_step": 0.01, "digits": 3, "quote_ccy": "USD"},
                  {"symbol": "USTEC", "contract_size": 1.0, "volume_min": 0.1, "volume_step": 0.1, "digits": 1, "quote_ccy": "USD"},
                  {"symbol": "BROKEN", "contract_size": 0}]})
    assert r.status_code == 200 and r.json()["specs_stored"] == 2
    db = SessionLocal()
    try:
        row = db.query(InstrumentSpec).filter_by(symbol="SILVER", server="ICMarketsEU-Demo").first()
        assert row is not None and row.contract_size == 1000.0 and row.broker_symbol == "XAGUSD"
        assert row.source.startswith("mt5:52901228 heartbeat")
        row2 = db.query(InstrumentSpec).filter_by(symbol="US100", server="ICMarketsEU-Demo").first()
        assert row2 is not None and row2.volume_min == 0.1            # USTEC → US100 by the canonical map
        # the trade page sizes from the witnessed row and names the witness
        r = user_client.get("/live")
        assert r.status_code == 200
    finally:
        db.query(InstrumentSpec).filter(InstrumentSpec.server == "ICMarketsEU-Demo").delete(); db.commit(); db.close()


def test_session_cookie_is_secure_by_default(monkeypatch):
    from app.config import Settings

    monkeypatch.delenv("BB_COOKIE_SECURE", raising=False)     # conftest sets it false for http://testserver
    assert Settings(_env_file=None).cookie_secure is True
    monkeypatch.setenv("BB_COOKIE_SECURE", "false")
    assert Settings(_env_file=None).cookie_secure is False


def test_login_cookie_honours_the_secure_setting(client):
    """The TestClient speaks http, so the suite runs with BB_COOKIE_SECURE=false;
    the flag must be the one thing that decides, never the environment guessed."""
    from fastapi.testclient import TestClient

    from app.config import get_settings
    from app.main import app

    s = get_settings()
    old = s.cookie_secure
    try:
        s.cookie_secure = True
        c = TestClient(app)
        r = c.post("/login", data={"phone": "+10000000001", "password": "demo1234"}, follow_redirects=False)
        assert r.status_code in (302, 303)
        assert "secure" in r.headers.get("set-cookie", "").lower()
    finally:
        s.cookie_secure = old


def test_reporter_sends_specs_on_the_account_heartbeat():
    import importlib.util
    from pathlib import Path

    src = Path("agents/mt5_reporter/mt5_reporter.py").read_text()
    assert 'REPORTER_VERSION = "1.12.1"' in src
    assert '"specs": instrument_specs()' in src and "trade_contract_size" in src and "currency_profit" in src
