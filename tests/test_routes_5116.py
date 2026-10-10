"""v5.116 — the bot side answered (2026-10-10, later).

Three answers changed the reader, and each is pinned here:
  1. an invalid approval the gate refused keeps a malformed id verbatim and
     a missing one absent — INTENDED; so such a row is COUNTED (refused
     invalid) and never filed as a finding, while refusals BY MODE stay the
     control sample;
  2. ROUTE C is auto-live-v1, registered through the heartbeat's
     `independent_engines`; independent_bot is one cell PER ENGINE, and a
     record that names no engine reads UNSTATED, never inferred;
  3. the mirror now carries `v7_forward` (nothing to change here; the flat
     key was read already — pinned in test_routes_5115).
"""
from datetime import timedelta

from tests.test_routes_5115 import HEX, _clear_heartbeats, _heartbeat, _v7


def test_an_invalid_approval_refused_by_the_gate_is_counted_never_filed(client):
    from app.database import SessionLocal
    from app.models.user import utcnow
    from app.services import routes as R

    # refused BY MODE (the control sample), with the id the payload carried
    _v7(client, "RT6-B1", "SILVER", "blocked",
        "source gate: council_forward refused: V7_SOURCE_GATE=pine (mirror copy is the trading copy)",
        route="council_forward", council_decision_id=HEX["a"])
    # refused INVALID: a malformed id kept verbatim, and a missing one absent
    _v7(client, "RT6-B2", "SILVER", "blocked",
        "source gate: council_forward refused: decision_id missing or malformed (16 hex expected)",
        route="council_forward", council_decision_id="not-hex")
    _v7(client, "RT6-B3", "SILVER", "blocked",
        "source gate: council_forward refused: council='REJECTED' is not APPROVED",
        route="council_forward")
    # the mirror refused under council mode: by mode, on the pine cell
    _v7(client, "RT6-A1", "SILVER", "blocked",
        "source gate: pine_mirror refused: V7_SOURCE_GATE=council (only council-approved forwards trade)",
        route="pine_mirror")
    db = SessionLocal()
    try:
        now = utcnow()
        b = R.board(db, since=now - timedelta(hours=1), until=now + timedelta(minutes=1))
    finally:
        db.close()
    by = {(c["route"], c["engine"]): c for c in b["cells"]["rows"]}
    council, pine = by[("council_forward", "")], by[("pine_mirror", "")]
    assert council["mode_refusals"] >= 1 and council["invalid_refusals"] >= 2
    assert council["gate_refusals"] == council["mode_refusals"] + council["invalid_refusals"]
    assert pine["mode_refusals"] >= 1
    refs = {(f["kind"], f["ref"]) for f in b["findings"]}
    assert ("forward_without_id", "RT6-B3") not in refs        # the gate said why: not a finding
    assert ("forward_unmatched", "not-hex") not in refs          # an id the brain never built
    assert "RT6-B2" not in {r for _, r in refs}
    # the word for it on the page is "refused invalid", beside "by mode"
    assert "INVALID" in b["cells"]["note"] and "control sample" in b["cells"]["note"]


def test_independent_bot_is_one_cell_per_engine_and_unstated_is_never_inferred(client, user_client):
    from app.database import SessionLocal
    from app.models.user import utcnow
    from app.services import routes as R

    # the shape v7 posts today: route, the engine id under the council key,
    # pine_system AUTOLIVE — and no `engine` on the record (ASK-ROUTE-2)
    _v7(client, "RT6-C1", "SILVER", "ok", "accepted", route="independent_bot",
        council_decision_id=HEX["d"], pine_system="AUTOLIVE")
    # the shape after the ask: the engine named on the record
    _v7(client, "RT6-C2", "GBPUSD", "ok", "accepted", route="independent_bot",
        engine="auto-live-v1", independent_decision_id=HEX["e"], candidate_ts=1760000000)
    _v7(client, "RT6-C3", "US30", "blocked",
        "source gate: independent_bot refused: engine 'other-v9' not registered (V7_INDEPENDENT_ENGINES)",
        route="independent_bot", engine="other-v9")
    db = SessionLocal()
    try:
        now = utcnow()
        c = R.cells(db, now - timedelta(hours=1), now + timedelta(minutes=1))
    finally:
        db.close()
    by = {(r["route"], r["engine"]): r for r in c["rows"]}
    assert ("independent_bot", "auto-live-v1") in by and ("independent_bot", "UNSTATED") in by
    assert ("independent_bot", "other-v9") in by                  # never pooled with the first
    assert by[("independent_bot", "UNSTATED")]["traded"] >= 1
    assert by[("independent_bot", "UNSTATED")]["with_decision_id"] >= 1   # the id under the council key is read
    assert by[("independent_bot", "auto-live-v1")]["with_decision_id"] >= 1
    assert by[("independent_bot", "other-v9")]["invalid_refusals"] >= 1
    assert all(r["engine"] == "" for r in c["rows"] if r["route"] != "independent_bot")
    assert R.engine_of({"system": "AUTOLIVE", "pine_system": "AUTOLIVE"}) == "UNSTATED"
    assert R.candidate_id({"council_decision_id": HEX["d"]}) == HEX["d"]
    assert R.candidate_id({"independent_decision_id": HEX["e"], "council_decision_id": "x"}) == HEX["e"]
    page = user_client.get("/v7").text
    assert 'data-route="independent_bot" data-engine="auto-live-v1"' in page
    assert 'data-route="independent_bot" data-engine="UNSTATED"' in page
    assert "Refused by mode (control)" in page and "Refused invalid" in page


def test_the_heartbeat_names_the_registered_engines(client):
    from app.database import SessionLocal
    from app.services import routes as R

    db = SessionLocal()
    try:
        _clear_heartbeats(db)
        _heartbeat(client, source_gate="pine")
        g = R.gate_state(db)
        assert g["independent_engines"] == "NOT REPORTED"
        _heartbeat(client, source_gate="pine", independent_engines=["auto-live-v1"])
        g = R.gate_state(db)
        assert g["independent_engines"] == ["auto-live-v1"]
        assert g["trading_route"] == "pine_mirror" and "orthogonal" in g["note"]
        _heartbeat(client, source_gate="pine", independent_engines="UNKNOWN")
        assert R.gate_state(db)["independent_engines"] == "UNKNOWN"
    finally:
        db.close()


def test_the_soak_paste_and_table_carry_the_split_columns(client, user_client):
    from app.database import SessionLocal
    from app.services.soak import as_text, board

    db = SessionLocal()
    try:
        txt = as_text(board(db))
    finally:
        db.close()
    assert "refused_by_mode=" in txt and "refused_invalid=" in txt
    assert "independent_bot [auto-live-v1]:" in txt
    page = user_client.get("/soak").text
    assert "refused by mode (control)" in page and "refused invalid" in page
    assert 'data-engine="auto-live-v1"' in page
