"""v5.115 — ROUTES ARE POPULATIONS (route-v1).

The bot side ships three doors into account 52834417: pine_mirror (ROUTE
A, today), council_forward (ROUTE B, council-approved alerts repeated by
the brain) and independent_bot (ROUTE C, specified, refused). The UI
contract (`docs/ROUTE_API_CONTRACT_2026-10-10.md`) binds this side to six
things, and these tests pin each one:

  1. routes are never pooled — one cell per route, n per cell;
  2. ROUTE B joins on council_decision_id, and the join is a NUMBER;
  3. the heartbeat's source_gate is the authority for the trading route,
     read inside its staleness window — stale is UNKNOWN;
  4. shadow rows count as "would have forwarded", never as approvals;
  5. refusals are the control sample, shown beside the forwards;
  6. route absent = UNKNOWN, never pine, never backfilled.

And the two things it must not do: no control sets a bot flag, and no
display says GO.
"""
from datetime import timedelta

H = {"X-Brain-Secret": "test-brain-secret"}
HEX = {"b": "b" * 16, "c": "c" * 16, "d": "d" * 16, "e": "e" * 16, "a": "a" * 16}


def _v7(client, sid, symbol, status, reason="", **extra):
    body = {"kind": "v7_decision", "system": "v7", "signal_id": sid, "symbol": symbol,
            "direction": "BUY", "status": status, "reason": reason, "tf": "15", **extra}
    r = client.post("/webhooks/brain/decision", headers=H, json=body)
    assert r.status_code == 200 and r.json()["stored"] == 1, r.text


def _brain(client, sid, **extra):
    body = {"signal_id": sid, "system": "BSv18", "symbol": "GOLD", "direction": "BUY",
            "entry": 100.0, "sl": 99.0, "tp1": 103.0, "status": "approved",
            "pine_signal_id": sid, "council": {"approve": 6, "total": 6}, **extra}
    r = client.post("/webhooks/brain/signal", headers=H, json=body)
    assert r.status_code == 200, r.text


def _heartbeat(client, **fields):
    r = client.post("/webhooks/brain/artifact", headers=H, json={
        "kind": "v7_heartbeat", "system": "v7", "title": "v7 heartbeat",
        "paused": False, "bridge_ok": True, "balance": 1000.0, **fields})
    assert r.status_code == 200, r.text


def _clear_heartbeats(db):
    from app.models.trading import BrainArtifact

    db.query(BrainArtifact).filter(BrainArtifact.kind.in_(
        ("v7_heartbeat", "v7_status", "v7_state"))).delete(synchronize_session=False)
    db.commit()


def test_the_words_absent_is_unknown_never_pine():
    from app.services import routes as R

    assert R.route_of({}) == "UNKNOWN"
    assert R.route_of({"route": None}) == "UNKNOWN"
    assert R.route_of({"route": "pine_mirror"}) == "pine_mirror"
    assert R.route_of({"route": "Council_Forward"}) == "council_forward"
    assert R.route_of({"route": "PINE"}).startswith("UNRECOGNISED")
    assert R.ROUTES == ("pine_mirror", "council_forward", "independent_bot")
    # the brain's forward record: flat (what the mirror is asked to append)
    # or under signal_raw (the journal row's shape); neither invented
    assert R.forward_record({"v7_forward": {"mode": "shadow"}}) == {"mode": "shadow"}
    assert R.forward_record({"signal_raw": {"v7_forward": {"mode": "off"}}}) == {"mode": "off"}
    assert R.forward_record({"signal_raw": {}}) is None and R.forward_record({}) is None
    # both arms' spellings of one Pine id meet on one key
    assert R.spellings("v7-ABC123") >= {"v7-ABC123", "ABC123"}
    assert "ABC123" in R.spellings("OANDA:XAUUSD:ABC123")


def test_the_gate_is_the_heartbeat_inside_its_window(client):
    from app.database import SessionLocal
    from app.models.trading import BrainArtifact
    from app.models.user import utcnow
    from app.services import routes as R
    from app.services.v7_view import DOWN_AFTER_S

    db = SessionLocal()
    try:
        _clear_heartbeats(db)
        g = R.gate_state(db)
        assert g["state"] == "NO HEARTBEAT" and g["mode"] == "UNKNOWN" and g["trading_route"] == "UNKNOWN"
        # a fresh heartbeat from a bot that predates the gate: NOT REPORTED, never pine
        _heartbeat(client)
        g = R.gate_state(db)
        assert g["state"] == "NOT REPORTED" and g["mode"] == "UNKNOWN"
        assert "not pine" in g["note"]
        # a fresh heartbeat that names the gate: MEASURED, and the route follows the word
        _heartbeat(client, source_gate="council")
        g = R.gate_state(db)
        assert g["state"] == "MEASURED" and g["mode"] == "council"
        assert g["trading_route"] == "council_forward" and g["reported"] == "council"
        _heartbeat(client, source_gate="invalid")
        g = R.gate_state(db)
        assert g["mode"] == "invalid" and g["trading_route"] == "UNKNOWN" and "refused" in g["note"]
        # the same word, too old: a stale word is not the current word (Freshness Law)
        _heartbeat(client, source_gate="pine")
        assert R.gate_state(db)["trading_route"] == "pine_mirror"
        old = utcnow() - timedelta(seconds=DOWN_AFTER_S + 60)
        rows = (db.query(BrainArtifact).filter(BrainArtifact.kind == "v7_heartbeat")
                .order_by(BrainArtifact.id.asc()).all())
        for i, row in enumerate(rows):            # keep their order: the pine one stays newest
            row.created_at, row.generated_at = old - timedelta(seconds=len(rows) - i), None
        db.commit()
        g = R.gate_state(db)
        assert g["state"] in ("STALE", "DOWN") and g["mode"] == "UNKNOWN"
        assert g["reported"] == "pine" and g["trading_route"] == "UNKNOWN"
    finally:
        db.close()


def test_cells_keep_the_routes_apart_with_n_per_cell(client):
    from app.database import SessionLocal
    from app.models.user import utcnow
    from app.services import routes as R

    _v7(client, "RT-A1", "GOLD", "ok", "accepted", route="pine_mirror")
    _v7(client, "RT-A2", "GOLD", "blocked",
        "source gate: pine_mirror refused: V7_SOURCE_GATE=council (only council-approved forwards trade)",
        route="pine_mirror")
    _v7(client, "RT-B1", "SILVER", "blocked",
        "source gate: council_forward refused: V7_SOURCE_GATE=pine (mirror copy is the trading copy)",
        route="council_forward", council_decision_id=HEX["a"])
    _v7(client, "RT-B2", "SILVER", "skipped", "duplicate decision_id",
        route="council_forward", council_decision_id=HEX["a"])
    _v7(client, "RT-C1", "US100", "blocked",
        "source gate: independent_bot: no engine registered - refused (ROUTE C not built)",
        route="independent_bot")
    _v7(client, "RT-U1", "GOLD", "ok", "accepted")                 # an older bot: no route
    _v7(client, "RT-X1", "GOLD", "blocked", "source gate: ?", route="pine")   # not a known word
    db = SessionLocal()
    try:
        now = utcnow()
        c = R.cells(db, now - timedelta(hours=1), now + timedelta(minutes=1))
    finally:
        db.close()
    by = {r["route"]: r for r in c["rows"]}
    assert [r for r in c["rows"] if r["route"] in R.ROUTES][0]["route"] == "pine_mirror"
    a, b, u = by["pine_mirror"], by["council_forward"], by["UNKNOWN"]
    assert a["n"] >= 2 and a["traded"] >= 1 and a["gate_refusals"] >= 1
    assert b["n"] >= 2 and b["gate_refusals"] >= 1 and b["duplicates"] >= 1 and b["with_decision_id"] >= 2
    assert by["independent_bot"]["gate_refusals"] >= 1 and by["independent_bot"]["traded"] == 0
    assert u["n"] >= 1 and u["traded"] >= 1                     # said, not folded into pine
    assert any(k.startswith("UNRECOGNISED") for k in by)        # a wrong word is named
    assert "total" not in c and "pooled" not in c               # no cross-route statistic
    assert all("floor" in r for r in c["rows"])                 # n per cell, with the Evidence Law
    assert "never pine" in c["note"]


def test_route_b_joins_by_decision_id_and_shadow_rows_are_would_forward(client):
    from app.database import SessionLocal
    from app.services import routes as R

    # brain rows: a shadow build, a live post, and the journal-row shape
    _brain(client, "RT-J1", v7_forward={"mode": "shadow", "route": "council_forward",
                                        "forwarded": False, "would_forward": True,
                                        "decision_id": HEX["b"], "reason": "shadow: built, not sent"})
    _brain(client, "RT-J2", v7_forward={"mode": "live", "route": "council_forward", "forwarded": True,
                                        "decision_id": HEX["c"], "status": 200,
                                        "response": {"status": "ok"}, "reason": "live: posted"})
    _brain(client, "RT-J5", signal_raw={"v7_forward": {"mode": "shadow", "would_forward": True,
                                                       "decision_id": HEX["e"], "forwarded": False}})
    # v7 rows: one closes the three-way join, one names an id no brain row
    # carries, one carries no id at all
    _v7(client, "RT-J1", "GOLD", "ok", "accepted", route="council_forward", council_decision_id=HEX["b"])
    _v7(client, "RT-J3", "GOLD", "ok", "accepted", route="council_forward", council_decision_id=HEX["d"])
    _v7(client, "RT-J4", "GOLD", "ok", "accepted", route="council_forward")
    db = SessionLocal()
    try:
        b = R.board(db)
    finally:
        db.close()
    j, sh = b["join"], b["shadow"]
    assert j["n"] >= 3 and j["with_decision_id"] >= 2
    assert j["brain_matched"] >= 1 and j["pine_matched"] >= 1 and j["three_way"] >= 1
    assert j["rate"] == f"{j['three_way']}/{j['n']}"             # a number, not a colour
    assert j["unanswered_forwards"] >= 1 and HEX["c"] in j["unanswered_ids"]
    assert sh["state"] == "COLLECTING" and sh["would_forward"] >= 2 and sh["forwarded"] >= 1
    assert "not approvals that traded" in sh["note"]
    kinds = {(f["kind"], f["explained"]) for f in b["findings"]}
    assert ("forward_without_id", False) in kinds                # the join key is missing: open
    assert ("forward_unmatched", None) in kinds                  # the rows cannot say which side failed
    assert ("forward_unanswered", None) in kinds
    refs = {f["ref"] for f in b["findings"]}
    assert HEX["d"] in refs and HEX["c"] in refs and "RT-J4" in refs
    assert "GO" not in b["law"].split()


def test_the_soak_board_carries_the_routes_dimension_and_the_cells_table(client, user_client):
    from app.database import SessionLocal
    from app.services.soak import FINDING, as_text, board

    db = SessionLocal()
    try:
        b = board(db)
    finally:
        db.close()
    keys = [d["key"] for d in b["dims"]]
    assert keys.index("routes") == keys.index("unexplained") - 1 and keys[-1] == "unexplained"
    d = next(x for x in b["dims"] if x["key"] == "routes")
    assert d["state"] == FINDING                                  # RT-J4 has no council_decision_id
    assert any(f["kind"] == "forward_without_id" for f in d["findings"])
    assert "pine_mirror n=" in d["detail"] and "council_forward n=" in d["detail"]
    assert "never pooled" in d["note"]
    assert b["routes"]["rule"] == "route-v1" and b["routes"]["cells"]["rows"]
    # the unexplained list inherits the open route findings, by dimension
    assert any(f.get("dimension") == "routes" for f in b["dims"][-1]["findings"])
    txt = as_text(b)
    assert "ROUTES (route-v1)" in txt and "council_forward: n=" in txt
    page = user_client.get("/soak")
    assert page.status_code == 200
    assert 'id="soak-routes"' in page.text and 'id="soak-routes-table"' in page.text
    assert 'data-route="council_forward"' in page.text and 'data-route="UNKNOWN"' in page.text
    assert "NEVER POOLED" in page.text


def test_the_v7_desk_shows_routes_and_offers_no_control_over_the_flags(client, user_client):
    from pathlib import Path

    from app.database import SessionLocal
    from app.services.v7_view import source_split

    page = user_client.get("/v7")
    assert page.status_code == 200
    body = page.text
    assert 'id="v7-routes"' in body and 'data-route="pine_mirror"' in body
    block = body.split('id="v7-routes"', 1)[1].split("cut by route first", 1)[0]
    assert "NEVER POOLED" in block and "would have forwarded" in block
    assert "<form" not in block and "<button" not in block and "<input" not in block
    assert "GO" not in [w.strip(".,;:()") for w in block.split()]
    tpl = Path("app/templates/dash/v7.html").read_text()
    assert 'name="V7_SOURCE_GATE"' not in tpl and 'name="V7_FORWARD_MODE"' not in tpl
    # the source table is cut by route first — every row names its route
    db = SessionLocal()
    try:
        rows = source_split(db)["rows"]
    finally:
        db.close()
    assert rows and all("route" in r for r in rows)
