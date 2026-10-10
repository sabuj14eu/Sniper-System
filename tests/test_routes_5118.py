"""v5.118 — the symbol cut inside independent_bot, with the paper record.

auto-live-v1 trades six symbols on DEMO; it was earned on four. A split
sample is a smaller sample, so the cell carries each symbol apart, and each
symbol names the paper record the engine was earned on — RECORD / THIN /
NO RECORD / UNMAPPED — from the platform's own auto-v1 lane, never from a
list typed into a template.
"""
from datetime import timedelta

from tests.test_routes_5115 import HEX, _v7


def _lane_rows(db, symbol, n, r_each, engine="auto-v1"):
    from app.models.trading import LaneObservation
    from app.models.user import utcnow

    base = utcnow() - timedelta(days=3)
    for i in range(n):
        db.add(LaneObservation(symbol=symbol, engine=engine, tf="15", bar_ts=base + timedelta(minutes=15 * i),
                               decision="BUY", outcome="TP1" if r_each > 0 else "SL",
                               outcome_r=r_each, evaluated_at=utcnow()))
    db.commit()


def test_each_symbol_inside_independent_bot_carries_its_paper_record(client):
    from app.database import SessionLocal
    from app.models.user import utcnow
    from app.services import routes as R

    db = SessionLocal()
    try:
        _lane_rows(db, "SILVER", 25, 1.0)          # earned: RECORD
        _lane_rows(db, "US30", 5, 0.5)             # thin
        # ETH (posted as ETHEREUM, canonical ETH): no lane row at all → NO RECORD
    finally:
        db.close()
    _v7(client, "RT8-C1", "SILVER", "ok", "accepted", route="independent_bot",
        engine="auto-live-v1", independent_decision_id=HEX["b"], candidate_ts=1760000000)
    _v7(client, "RT8-C2", "ETHEREUM", "ok", "accepted", route="independent_bot",
        engine="auto-live-v1", independent_decision_id=HEX["c"], candidate_ts=1760000001)
    _v7(client, "RT8-C3", "US30", "blocked", "source gate: independent_bot refused: candidate stale: 2000s old > 1800s",
        route="independent_bot", engine="auto-live-v1")
    _v7(client, "RT8-C4", "RIPPLE", "ok", "accepted", route="independent_bot",
        engine="other-v9", independent_decision_id=HEX["d"])
    db = SessionLocal()
    try:
        now = utcnow()
        c = R.cells(db, now - timedelta(hours=1), now + timedelta(minutes=1))
        rec = R.paper_record(db, "auto-live-v1", ["SILVER", "US30", "ETH"])
    finally:
        db.close()
    assert rec["SILVER"]["state"] == "RECORD" and rec["SILVER"]["n"] >= 25 and rec["SILVER"]["net_r"] >= 25.0
    assert rec["US30"]["state"] == "THIN" and "floor" in rec["US30"]["note"]
    assert rec["ETH"]["state"] == "NO RECORD" and rec["ETH"]["net_r"] is None
    by = {(r["route"], r["engine"]): r for r in c["rows"]}
    cell = by[("independent_bot", "auto-live-v1")]
    syms = {r["symbol"]: r for r in cell["by_symbol"]}
    assert syms["SILVER"]["paper"]["state"] == "RECORD" and syms["SILVER"]["traded"] >= 1
    assert syms["ETH"]["paper"]["state"] == "NO RECORD" and syms["ETH"]["traded"] >= 1   # ETHEREUM → ETH at ingest
    assert syms["US30"]["paper"]["state"] == "THIN" and syms["US30"]["traded"] == 0
    other = by[("independent_bot", "other-v9")]
    assert {r["symbol"]: r for r in other["by_symbol"]}["XRP"]["paper"]["state"] == "UNMAPPED"   # RIPPLE → XRP
    # every route carries the symbol cut; only independent_bot carries a paper record
    pine = by.get(("pine_mirror", ""))
    if pine is not None:
        assert pine["by_symbol"] and all("paper" not in r for r in pine["by_symbol"])


def test_the_pages_and_the_paste_show_the_symbol_cut(user_client):
    from app.database import SessionLocal
    from app.services.soak import as_text, board

    page = user_client.get("/v7").text
    assert 'data-symbol="ETH"' in page and 'data-paper="NO RECORD"' in page
    assert 'data-paper="RECORD"' in page and "gross R before the spread discount" in page
    soak = user_client.get("/soak").text
    assert 'data-symbol="ETH"' in soak and 'data-paper="NO RECORD"' in soak
    db = SessionLocal()
    try:
        txt = as_text(board(db))
    finally:
        db.close()
    assert "ETH: n=" in txt and "paper NO RECORD" in txt and "paper RECORD (n=" in txt
