"""v5.30 — the 7-day shadow soak evidence board.

Seven questions measured from stored rows; every finding listed by
name; no verdict about real money computed anywhere. These tests prove:
starting is a logged human action (admin only, restart logged too); the
window is a clock, not a guess; each dimension produces the state its
fixture deserves (CLEAN / FINDING / CANNOT SEPARATE / UNKNOWN) with the
finding named; the page renders every dimension; the script prints and
--record appends a snapshot to audit_log; the word GO never appears as
a verdict.
"""
from datetime import datetime, timedelta, timezone

H = {"X-Brain-Secret": "test-brain-secret"}


def _signal(client, sid, symbol, direction, status="approved", system="v18", sl=99.0):
    r = client.post("/webhooks/brain/signal", headers=H, json={
        "signal_id": sid, "system": system, "symbol": symbol, "direction": direction,
        "entry": 100.0, "sl": sl, "tp1": 103.0, "status": status,
        "council": {"approve": 6, "total": 6}, "reason": "soak fixture"})
    assert r.status_code == 200, r.text


def _key(user_client):
    r = user_client.post("/api-access/keys/new", data={"label": "soak", "permissions": "write"},
                         follow_redirects=False)
    return r.text.split("data-new-key>")[1].split("<")[0]


def _trade(user_client, key, ticket, symbol, direction, signal_id=None, sl=99.0, ok=True):
    r = user_client.post("/api/v1/heartbeat/trade", headers={"Authorization": f"Bearer {key}"},
                         json={"account_login": "52901228", "ticket": ticket, "symbol": symbol,
                               "direction": direction, "lots": 0.1, "entry_price": 100.2,
                               "sl": sl, "tp": 103.0, "signal_id": signal_id,
                               "execution_ok": ok, "execution_error": "" if ok else "requote"})
    assert r.status_code == 200, r.text


def test_the_window_is_a_clock_and_starting_is_logged(client, user_client, admin_client):
    from app.database import SessionLocal
    from app.models.user import AuditLog
    from app.services.soak import soak_window, start_soak

    db = SessionLocal()
    try:
        w = soak_window(db, now=datetime(2026, 9, 6, 12, tzinfo=timezone.utc))
        if w["state"] != "NOT_STARTED":                  # another test may have started it
            pass
        else:
            assert w["day"] is None and "TRAILING" in w["note"]
    finally:
        db.close()
    # a non-admin cannot start it
    assert user_client.post("/soak/start", follow_redirects=False).status_code == 403
    r = admin_client.post("/soak/start", follow_redirects=False)
    assert r.status_code == 302 and "soak+window+opened" in r.headers["location"]
    db = SessionLocal()
    try:
        w = soak_window(db)
        assert w["state"] == "RUNNING" and w["day"] == 1 and w["started_by"].startswith("admin:")
        later = soak_window(db, now=w["started_at"] + timedelta(days=3, hours=2))
        assert later["day"] == 4 and later["state"] == "RUNNING"
        done = soak_window(db, now=w["started_at"] + timedelta(days=8))
        assert done["state"] == "COMPLETE" and done["day"] == 7 and "human" in done["note"]
        # restarting is allowed and logged with the previous start
        start_soak(db, actor="admin:test")
        acts = [a for a in db.query(AuditLog).filter(AuditLog.action.like("soak_%"))
                .order_by(AuditLog.id.desc()).limit(3).all()]
        assert acts[0].action == "soak_restarted" and "replaces the start" in acts[0].detail
        assert any(a.action == "soak_started" for a in acts)
    finally:
        db.close()


def test_agreement_names_fills_no_fills_failures_and_orphans(client, user_client):
    from app.database import SessionLocal
    from app.services.soak import CANNOT_SEPARATE, FINDING, dim_agreement, soak_window

    key = _key(user_client)
    _signal(client, "SOAK-A1", "SOAKGOLD", "BUY")
    _trade(user_client, key, "SOAK-T1", "SOAKGOLD", "BUY", signal_id="SOAK-A1")
    _signal(client, "SOAK-A2", "SOAKGOLD", "SELL")                       # approved, never filled
    db = SessionLocal()
    try:
        d = dim_agreement(db, soak_window(db))
        refs = {f["ref"] for f in d["findings"]}
        assert any("SOAK-A2" in r for r in refs)
        nf = next(f for f in d["findings"] if "SOAK-A2" in f["ref"])
        assert nf["kind"] == "approved_no_fill" and nf["explained"] is None
        assert d["state"] in (CANNOT_SEPARATE, FINDING)
    finally:
        db.close()
    # an execution failure and an unattributed trade are FINDINGS
    _signal(client, "SOAK-A3", "SOAKGOLD", "BUY")
    _trade(user_client, key, "SOAK-T3", "SOAKGOLD", "BUY", signal_id="SOAK-A3", ok=False)
    _trade(user_client, key, "SOAK-ORPHAN", "SOAKGOLD", "SELL")
    db = SessionLocal()
    try:
        d = dim_agreement(db, soak_window(db))
        kinds = {f["kind"] for f in d["findings"]}
        assert {"execution_failed", "unattributed_trade"} <= kinds
        assert any("SOAK-ORPHAN" in f["ref"] for f in d["findings"])
        assert d["state"] == FINDING
        assert "cannot separate" in d["note"] or d["note"] == ""
    finally:
        db.close()


def test_identity_flags_envelope_and_routing_not_entry_price(client, user_client):
    from app.database import SessionLocal
    from app.services.soak import FINDING, dim_identity, soak_window

    key = _key(user_client)
    _signal(client, "SOAK-I1", "SOAKSILVER", "BUY")
    _trade(user_client, key, "SOAK-TI1", "SOAKSILVER", "SELL", signal_id="SOAK-I1")   # wrong side
    db = SessionLocal()
    try:
        d = dim_identity(db, soak_window(db))
        assert d["state"] == FINDING
        f = next(f for f in d["findings"] if f["kind"] == "envelope_direction")
        assert "SOAK-TI1" in f["ref"] and "trade SELL vs decision BUY" in f["detail"]
        assert not any(f["kind"].startswith("envelope_entry") for f in d["findings"])
        assert "entry price is NOT compared" in d["note"]
    finally:
        db.close()


def test_stops_name_widened_moved_and_stop_through(client, user_client):
    from app.database import SessionLocal
    from app.services.soak import FINDING, dim_stops, soak_window

    key = _key(user_client)
    _signal(client, "SOAK-S1", "SOAKETH", "BUY", sl=99.0)
    _trade(user_client, key, "SOAK-TS1", "SOAKETH", "BUY", signal_id="SOAK-S1", sl=98.0)   # widened
    _signal(client, "SOAK-S2", "SOAKETH", "BUY", sl=99.0)
    _trade(user_client, key, "SOAK-TS2", "SOAKETH", "BUY", signal_id="SOAK-S2", sl=99.5)   # tightened
    _signal(client, "SOAK-S3", "SOAKETH", "SELL", sl=101.0)
    _trade(user_client, key, "SOAK-TS3", "SOAKETH", "SELL", signal_id="SOAK-S3", sl=101.0)  # same
    db = SessionLocal()
    try:
        d = dim_stops(db, soak_window(db))
        assert d["state"] == FINDING
        by = {f["ref"]: f for f in d["findings"]}
        w = next(f for r, f in by.items() if "SOAK-TS1" in r)
        assert w["kind"] == "stop_widened" and "WIDENED" in w["detail"]
        m = next(f for r, f in by.items() if "SOAK-TS2" in r)
        assert m["kind"] == "stop_moved"
        assert not any("SOAK-TS3" in r for r in by)
        assert "0 executed by construction" in d["detail"]
    finally:
        db.close()


def test_duplicates_and_rejects_count_what_worked_and_flag_what_did_not(client, user_client):
    from app.database import SessionLocal
    from app.models.trading import DecisionEvent
    from app.services.soak import FINDING, dim_duplicates, dim_rejects, soak_window

    _signal(client, "SOAK-R1", "SOAKGOLD", "BUY", status="rejected", system="v7")
    # a duplicate decision row for one signal
    db = SessionLocal()
    try:
        ev = db.query(DecisionEvent).filter_by(signal_ref="SOAK-R1").first()
        db.add(DecisionEvent(system=ev.system, symbol=ev.symbol, direction=ev.direction,
                             status=ev.status, reason=ev.reason, signal_ref="SOAK-R1",
                             raw_payload={}))
        db.commit()
        w = soak_window(db)
        dup = dim_duplicates(db, w)
        assert dup["state"] == FINDING
        assert any(f["kind"] == "duplicate_decision" and f["ref"].startswith("SOAK-R1 (")
                   for f in dup["findings"])                       # v5.42: ref carries the arm
        rej = dim_rejects(db, w)
        assert rej["n"] >= 1 and "v7" in rej["detail"] and "soak fixture" in rej["detail"]
        assert "a refusal is not a finding" in rej["note"]
    finally:
        db.close()


def test_the_board_renders_every_dimension_and_never_says_go(client, user_client):
    from app.services.soak import board

    r = user_client.get("/soak")
    assert r.status_code == 200
    body = r.text
    for key in ("agreement", "identity", "rejects", "duplicates", "stops", "freshness", "routes",
                "unexplained"):
        assert f'id="soak-{key}"' in body, key
    assert "evidence, not an approval" in body
    assert "SOAK-ORPHAN" in body and "stop_widened" in body
    assert "GO" not in [w.strip(".,;:") for w in body.split()]     # never a verdict word
    from app.database import SessionLocal

    db = SessionLocal()
    try:
        b = board(db)
    finally:
        db.close()
    assert [d["key"] for d in b["dims"]][-1] == "unexplained"
    unexplained = b["dims"][-1]
    assert unexplained["state"] == "FINDING" and unexplained["n"] >= 3
    assert all("dimension" in f for f in unexplained["findings"])


def test_the_script_prints_and_records_an_immutable_snapshot(client, capsys):
    """v5.31: --record writes ONE row to soak_snapshots (not a JSON blob
    in audit_log) carrying the window, the seven questions with their
    findings, and the identity of the system that produced it."""
    from app.database import SessionLocal
    from app.models.platform import SoakSnapshot
    from app.models.user import AuditLog
    from app.version import VERSION
    from scripts.soak_report import main

    assert main([]) == 0
    out = capsys.readouterr().out
    assert "7-DAY SHADOW SOAK" in out and "brain ↔ executor" in out and "OPEN]" in out
    db = SessionLocal()
    before = db.query(SoakSnapshot).count()
    db.close()
    assert main(["--record"]) == 0
    out = capsys.readouterr().out
    assert "recorded to soak_snapshots" in out and "/admin/soak-history" in out
    db = SessionLocal()
    try:
        rows = db.query(SoakSnapshot).order_by(SoakSnapshot.id.desc()).all()
        assert len(rows) == before + 1
        r = rows[0]
        assert r.app_version == VERSION and r.schema_state == "MATCH"
        assert r.soak_state in ("RUNNING", "NOT_STARTED", "COMPLETE")
        assert [d["key"] for d in r.dims] == ["agreement", "identity", "rejects", "duplicates",
                                             "stops", "freshness", "routes", "unexplained"]
        assert any("SOAK-ORPHAN" in f["ref"] for d in r.dims for f in d["findings"])
        assert "reporters" in r.identity and "council" in r.identity
        assert r.identity["commit_note"] or r.git_commit          # UNKNOWN is said, never guessed
        trail = db.query(AuditLog).filter_by(action="soak_snapshot").order_by(AuditLog.id.desc()).first()
        assert f"#{r.id}" in trail.detail
    finally:
        db.close()


def test_history_reads_records_with_a_delta_and_nothing_can_edit_them(client, admin_client, user_client):
    from app.database import SessionLocal
    from app.main import app
    from app.models.platform import SoakSnapshot
    from app.services.soak import history, record_snapshot

    db = SessionLocal()
    try:
        first = db.query(SoakSnapshot).order_by(SoakSnapshot.id.desc()).first()
        frozen = (first.summary, first.dims, first.recorded_at)
        _signal(client, "SOAK-H1", "SOAKGOLD", "BUY")            # a new no-fill appears
        record_snapshot(db, actor="test:history")
        h = history(db)
        assert h["n"] >= 2 and h["records"][0]["row"].id > first.id
        newest = h["records"][0]
        assert any("SOAK-H1" in x for x in newest["delta"]["new_findings"])
        assert h["records"][-1]["delta"]["first"] is True
        db.refresh(first)
        assert (first.summary, first.dims, first.recorded_at) == frozen   # untouched
    finally:
        db.close()
    # no route on the platform can update or delete a snapshot
    for route in app.routes:
        path = getattr(route, "path", "")
        methods = getattr(route, "methods", set()) or set()
        if "soak-history" in path or "soak_snapshot" in path:
            assert methods <= {"GET", "HEAD"}, (path, methods)
    # admin page renders; a plain user cannot read it
    page = admin_client.get("/admin/soak-history")
    assert page.status_code == 200
    assert "Soak history" in page.text and "SOAK-H1" in page.text
    assert "since the previous record" in page.text and "first record" in page.text
    assert "append-only" in page.text and f"platform v" in page.text
    assert user_client.get("/admin/soak-history").status_code in (302, 303, 403, 404)


def test_nothing_in_the_soak_can_reach_an_executor():
    import ast
    from pathlib import Path

    tree = ast.parse(Path("app/services/soak.py").read_text())
    names = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
    for banned in ("planner", "bridge", "autonomous", "mgmt", "notify", "requests", "httpx"):
        assert not any(banned in n for n in names), names


# ── v5.33 — the first live record (2026-09-05) ────────────────────────

def test_absent_attribution_is_one_structural_fact_not_n_findings(client, user_client):
    """The first live record showed 12 approvals with 0 broker rows and 7
    ORPHAN tickets. Every broker row in the window lacked a signal_id —
    the MT5 reporter never sends one — so the join the dimension stands
    on did not exist. That is NOT MEASURED, said once with the bot-side
    owe, never seven findings wearing seven tickets."""
    from datetime import datetime, timedelta, timezone

    from app.database import SessionLocal
    from app.models.trading import Trade
    from app.services.soak import NOT_MEASURED, attribution, dim_agreement, dim_identity, dim_stops

    since = datetime(2026, 7, 1, tzinfo=timezone.utc)
    w = {"since": since, "until": since + timedelta(days=7)}
    key = _key(user_client)
    db = SessionLocal()
    try:
        # two unattributed rows inside a window nothing else touches
        for tk in ("SOAK-NA1", "SOAK-NA2"):
            db.add(Trade(user_id=1, symbol="SOAKNA", direction="BUY", status="closed",
                         ticket=tk, entry_price=100.0, sl=99.0, tp=103.0,
                         open_time=since + timedelta(days=1)))
        db.commit()
        a = attribution(db, w)
        assert a["trades"] == 2 and a["attributed"] == 0 and a["absent"]
        d = dim_agreement(db, w)
        assert d["state"] == NOT_MEASURED
        assert len(d["findings"]) == 1 and d["findings"][0]["kind"] == "attribution_absent"
        assert "attribution-v1" in d["findings"][0]["detail"] and "reporter 1.8.0" in d["findings"][0]["detail"]
        # identity and stops carry the same fact; other tests' rows (a
        # flapping reporter, an open stop-through) may add REAL findings
        # beside it, so the state is NOT MEASURED or FINDING, never CLEAN.
        for dim in (dim_identity(db, w), dim_stops(db, w)):
            assert dim["state"] in (NOT_MEASURED, "FINDING"), dim["state"]
            assert any(f["kind"] == "attribution_absent" for f in dim["findings"])
    finally:
        db.close()


def test_stop_through_counts_only_rows_still_open(client):
    """Eight STOP_THROUGH lines on the first record were journal history
    about tickets the broker had long closed. A stop-through is a finding
    only while the row still says open."""
    from datetime import datetime, timedelta, timezone

    from app.database import SessionLocal
    from app.models.trading import DeskMessage, Trade
    from app.services.soak import dim_stops

    now = datetime.now(timezone.utc)
    w = {"since": now - timedelta(days=7), "until": now}
    db = SessionLocal()
    try:
        db.add(Trade(user_id=1, symbol="SOAKST", direction="BUY", status="closed",
                     ticket="SOAK-ST-CLOSED", entry_price=100.0, sl=99.0, open_time=now - timedelta(days=2)))
        db.add(Trade(user_id=1, symbol="SOAKST", direction="BUY", status="open",
                     ticket="SOAK-ST-OPEN", entry_price=100.0, sl=99.0, open_time=now - timedelta(days=2)))
        for tk in ("SOAK-ST-CLOSED", "SOAK-ST-OPEN", "SOAK-ST-OPEN"):
            db.add(DeskMessage(ticket=tk, symbol="SOAKST", origin="ORPHAN", state="STOP_THROUGH",
                               action="EXIT", why=["fixture"], invalidation={}, levels={}, position={},
                               source="desk", rule="mgmt-v1", evidence="UNVALIDATED",
                               created_at=now - timedelta(hours=1), valid_until=now))
        db.commit()
        d = dim_stops(db, w)
        refs = [f["ref"] for f in d["findings"] if f["kind"] == "stop_through"]
        assert any("SOAK-ST-OPEN" in r for r in refs)
        assert not any("SOAK-ST-CLOSED" in r for r in refs)
        assert refs.count(next(r for r in refs if "SOAK-ST-OPEN" in r)) == 1
        assert "historical, rows since closed" in d["detail"]
    finally:
        db.close()


def test_a_backfilled_decision_is_counted_apart_never_as_a_fresh_approval(client):
    """The bot side will reconstruct five lost journal days as mirror
    posts with `backfill: true`. They are HEARD now and were decided
    then; the window must say so instead of showing five days of new
    approvals on the day they arrive."""
    from datetime import datetime, timedelta, timezone

    from app.database import SessionLocal
    from app.services.soak import _backfilled, _signals, dim_agreement

    r = client.post("/webhooks/brain/signal", headers=H, json={
        "signal_id": "SOAK-BF1", "system": "v18", "symbol": "SOAKBF", "direction": "BUY",
        "entry": 100.0, "sl": 99.0, "tp1": 103.0, "status": "approved",
        "council": {"approve": 6, "total": 6}, "backfill": True,
        "ts": (datetime.now(timezone.utc) - timedelta(days=4)).isoformat()})
    assert r.status_code == 200
    now = datetime.now(timezone.utc)
    w = {"since": now - timedelta(hours=1), "until": now}
    db = SessionLocal()
    try:
        assert "SOAK-BF1" in {s.signal_id for s in _backfilled(db, w)}
        assert "SOAK-BF1" not in {s.signal_id for s in _signals(db, w)}
        d = dim_agreement(db, w)
        assert "backfilled decision(s) heard in the window" in d["detail"]
        assert not any("SOAK-BF1" in f["ref"] for f in d["findings"])
    finally:
        db.close()


def test_the_executors_word_is_one_witness_never_rounded_to_clean_or_cannot_separate(client):
    """11 Sep: SC-SELL-20260911070007 was a market fill on 52901228, ticket
    1925764907, closed via TP. The board said CANNOT SEPARATE and the
    platform session said "neither filled" — an inference from an absent
    broker row, on an account that has no reporter. Since 6 Sep the
    mirror carries the executor's ticket and status. One witness is its
    own fact: not CLEAN (no broker row), not CANNOT SEPARATE (the ticket
    separates miss from unreached limit)."""
    from datetime import datetime, timedelta, timezone

    from app.database import SessionLocal
    from app.services.soak import ONE_WITNESS, dim_agreement

    _signal(client, "SOAK-W1", "SOAKWIT", "SELL")
    r = client.post("/webhooks/brain/decision", headers=H, json={
        "system": "v18", "symbol": "SOAKWIT", "direction": "SELL", "status": "executed",
        "signal_id": "SOAK-W1", "ticket": "1925764907", "executor_account": "52901228",
        "executor_status": "filled"})
    assert r.status_code == 200
    _signal(client, "SOAK-W2", "SOAKWIT", "BUY")
    r = client.post("/webhooks/brain/decision", headers=H, json={
        "system": "v18", "symbol": "SOAKWIT", "direction": "BUY", "status": "approved",
        "signal_id": "SOAK-W2", "ticket": None, "executor_account": None,
        "executor_status": "rejected", "executor_reason": "LIMIT invalidation"})
    assert r.status_code == 200
    now = datetime.now(timezone.utc) + timedelta(seconds=1)      # after the posts
    w = {"since": now - timedelta(hours=1), "until": now}
    db = SessionLocal()
    try:
        d = dim_agreement(db, w)
        by = {f["ref"]: f for f in d["findings"]}
        att = next(f for r_, f in by.items() if "SOAK-W1" in r_)
        assert att["kind"] == "executor_attested" and att["explained"] is None
        assert "1925764907" in att["detail"] and "…1228" in att["detail"] and "One witness" in att["detail"]
        ref = next(f for r_, f in by.items() if "SOAK-W2" in r_)
        assert ref["kind"] == "executor_refused" and ref["explained"] is True
        assert "LIMIT invalidation" in ref["detail"]
        # no plain no-fill items from these two, so the state is the
        # witness word unless another test's rows outrank it
        assert d["state"] in (ONE_WITNESS, "CANNOT SEPARATE", "FINDING")
        assert "executor-attested with no broker row" in d["detail"]
    finally:
        db.close()
