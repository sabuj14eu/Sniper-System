"""v4.59 — the outlook identity path, asserted end to end.

Proofs, matching the bug report ("other asset pages show DXY-derived
weekly content"):
- the ingest canonicalizes the symbol like every other ingest, so an
  alias (XAUUSD) can never split one asset into two outlook identities;
- the board's lookup is scoped by symbol AND horizon with no fallback,
  and the identity assertion FAILS CLOSED: if storage ever returns a
  row for another symbol, the page shows OUTLOOK IDENTITY MISMATCH and
  never renders the other asset's outlook — DXY is never a fallback;
- the macro DXY/US10Y line on the card is labelled as context inputs,
  never the asset's outlook;
- the audit script reports per-symbol stored rows and desk usage.
"""
H = {"X-Brain-Secret": "test-brain-secret"}


def _post(client, symbol, thesis="identity test thesis"):
    return client.post("/webhooks/brain/outlook", headers=H, json={
        "symbol": symbol, "horizon": "weekly", "thesis": thesis,
        "source": "bot box",
        "scenarios": [{"when": "above", "level": 1.0, "reading": "acc"}]})


def test_ingest_canonicalizes_symbol_like_every_other_ingest(client):
    from app.database import SessionLocal
    from app.models.trading import Outlook
    from app.services.outlook import board

    assert _post(client, "XAUUSD", thesis="posted under the alias").status_code == 200
    db = SessionLocal()
    try:
        row = (db.query(Outlook).filter(Outlook.thesis == "posted under the alias")
               .one())
        assert row.symbol == "GOLD"              # one asset, one identity
        assert board(db, "GOLD")["weekly"]["present"]
    finally:
        db.close()


def test_identity_assertion_fails_closed_never_renders_another_asset(
        client, user_client, monkeypatch):
    import app.services.outlook as ol
    from app.database import SessionLocal
    from app.models.trading import Candle, Outlook
    from app.models.user import utcnow
    from datetime import timedelta

    # a poisoned lookup: storage "returns" DXY's outlook for any ask
    dxy_row = Outlook(symbol="DXY", horizon="weekly", thesis="dollar view",
                      source="bot box",
                      valid_until=utcnow() + timedelta(days=7))
    dxy_row.id = 424242
    monkeypatch.setattr(ol, "_latest", lambda db, s, h: dxy_row)

    db = SessionLocal()
    try:
        b = ol.board(db, "SILVER")
    finally:
        db.close()
    w = b["weekly"]
    assert w["state"] == "MISMATCH" and not w["present"]
    assert "OUTLOOK IDENTITY MISMATCH" in w["note"]
    assert "DXY" in w["note"] and "424242" in w["note"]
    assert "dollar view" not in str(w)           # content NEVER leaks through

    # and the page renders the refusal loudly, not the other outlook
    db = SessionLocal()
    try:
        now = utcnow()
        for i in range(20):
            db.add(Candle(symbol="OLIDSYM", tf="15m",
                          ts=now - timedelta(minutes=15 * (21 - i)),
                          open=10, high=10.1, low=9.9, close=10))
        db.commit()
    finally:
        db.close()
    page = user_client.get("/desk/context?symbol=OLIDSYM").text
    assert "OUTLOOK IDENTITY MISMATCH" in page
    assert "dollar view" not in page


def test_macro_legs_are_labelled_context_inputs(client, user_client):
    from app.database import SessionLocal
    from app.models.trading import Candle
    from app.models.user import utcnow
    from datetime import timedelta

    db = SessionLocal()
    try:
        now = utcnow()
        for i in range(20):
            db.add(Candle(symbol="OLCTX", tf="15m",
                          ts=now - timedelta(minutes=15 * (21 - i)),
                          open=10, high=10.1, low=9.9, close=10))
        db.commit()
    finally:
        db.close()
    page = user_client.get("/desk/context?symbol=OLCTX").text
    assert "CONTEXT INPUTS" in page
    assert "never the outlook itself" in page


def test_audit_script_reports_absent_and_stored_rows(client, capsys):
    from scripts.outlook_audit import main

    _post(client, "OLAUDIT", thesis="audited row")
    assert main(["OLAUDIT", "OLNOROW"]) == 0
    out = capsys.readouterr().out
    assert "OLAUDIT — 1 stored outlook row(s)" in out
    assert "desk weekly  : uses id=" in out
    assert "OLNOROW — 0 stored outlook row(s)" in out
    assert "ABSENT" in out and "never a fallback" in out
