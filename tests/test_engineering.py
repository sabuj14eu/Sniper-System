"""v5.00 Part 1 — /admin/engineering: deterministic watchers, incident
lifecycle, and the wall between "approve" and "deploy".

The laws under test:
- a check that has NEVER RUN is UNKNOWN, never GREEN (Iron Rule 5);
- a failing check opens ONE incident per (check, service) and updates it
  rather than opening a second;
- recovery RESOLVES it and stamps when;
- the bot-side agent may report work, and may NOT approve its own fix;
- APPROVE/REJECT flip status and audit — there is no deploy path.
"""
from datetime import timedelta

from app.database import SessionLocal
from app.models.platform import EngineeringCheck, Incident
from app.models.user import utcnow

H = {"X-Brain-Secret": "test-brain-secret"}


# ── isolation, learned the hard way ───────────────────────────────────
# An earlier draft of the heartbeat tests borrowed user ids 1-4 and
# deleted their rows to get a controlled board. That wiped SEEDED MT5
# accounts and VPS rows, and broke ten tests across six unrelated
# modules — credentials, executor ownership, the API key flow. NEVER
# delete a row this test did not create: create throwaway users, and
# put the real VPS rows back exactly as they were.
from contextlib import contextmanager


@contextmanager
def _own_users(n: int):
    """n users that exist only for this test, plus an empty VPS board.
    Everything is restored on the way out, including rows we deleted."""
    from app.models.trading import MT5Account, VPSStatus
    from app.models.user import User

    db = SessionLocal()
    made, snapshot = [], []
    try:
        cols = [c.name for c in VPSStatus.__table__.columns if c.name != "id"]
        snapshot = [{c: getattr(r, c) for c in cols}
                    for r in db.query(VPSStatus).all()]
        db.query(VPSStatus).delete()
        for i in range(n):
            u = User(phone=f"+19990{i:06d}", password_hash="x",
                     name=f"engtest{i}", referral_code=f"ENGT{i:04d}")
            db.add(u)
            made.append(u)
        db.commit()
        yield db, [u.id for u in made]
    finally:
        db.rollback()
        ids = [u.id for u in made]
        db.query(VPSStatus).delete()
        if ids:
            db.query(MT5Account).filter(MT5Account.user_id.in_(ids)).delete(
                synchronize_session=False)
            db.query(User).filter(User.id.in_(ids)).delete(
                synchronize_session=False)
        db.expunge_all()                          # the deleted rows' identities
        for row in snapshot:                      # put the board back
            db.add(VPSStatus(**row))
        db.commit()
        db.close()




def _clean(db):
    db.query(Incident).delete()
    db.query(EngineeringCheck).delete()
    db.commit()


def test_never_run_is_unknown_never_green(client):
    from app.services.engineering import CHECKS, board

    db = SessionLocal()
    try:
        _clean(db)
        b = board(db)
        assert b["checks"] == []
        # every declared watcher is reported as MISSING, not assumed fine
        assert set(b["missing"]) == set(CHECKS)
        assert "never run reads UNKNOWN, never GREEN" in b["note"]
    finally:
        _clean(db)
        db.close()


def test_incident_opens_once_updates_and_resolves_on_recovery():
    from app.services.engineering import _open_or_update, _resolve_open

    db = SessionLocal()
    try:
        _clean(db)
        spec = {"service": "brain", "symbol": "", "title": "bias gap",
                "evidence": "SILVER 6d"}
        a = _open_or_update(db, "bias_coverage", "AMBER", spec)
        db.commit()
        first_id = a.public_id
        assert first_id.startswith("INC-")
        # a second failing run UPDATES, never opens a twin
        b = _open_or_update(db, "bias_coverage", "RED",
                            {**spec, "evidence": "SILVER 7d"})
        db.commit()
        assert b.public_id == first_id
        assert b.severity == "HIGH" and "7d" in b.evidence
        assert db.query(Incident).count() == 1
        # recovery resolves and stamps the time
        assert _resolve_open(db, "bias_coverage") == 1
        db.commit()
        row = db.query(Incident).one()
        assert row.status == "RESOLVED" and row.resolved_at is not None
        # a NEW fault after recovery opens a fresh incident, not a reopen
        c = _open_or_update(db, "bias_coverage", "AMBER", spec)
        db.commit()
        assert c.public_id != first_id and db.query(Incident).count() == 2
    finally:
        _clean(db)
        db.close()


def test_run_checks_never_raises_and_records_the_board(client):
    from app.services.engineering import CHECKS, run_checks

    db = SessionLocal()
    try:
        _clean(db)
        out = run_checks(db)
        assert set(out) == set(CHECKS)
        for name, res in out.items():
            assert res["status"] in ("GREEN", "AMBER", "RED", "UNKNOWN"), name
        rows = {c.name: c for c in db.query(EngineeringCheck).all()}
        assert set(rows) == set(CHECKS)
        assert all(r.last_run_at is not None for r in rows.values())
    finally:
        _clean(db)
        db.close()


def test_git_match_is_a_measurement_not_a_label(client):
    """v5.07. A git_commit string says what somebody BELIEVES was
    deployed and nothing here can check it. A sha256 of the running file
    can be compared against the bytes this deployment ships, and that
    comparison either holds or does not."""
    from app.models.trading import VPSStatus
    from app.services.engineering import (REPORTER_FILE,
                                          check_git_production_match,
                                          shipped_sha256)

    shipped = shipped_sha256()
    assert shipped and len(shipped) == 64, "the image must ship the reporter"

    with _own_users(1) as (db, uids):
        uid = uids[0]
        # 1. nothing reported at all -> UNKNOWN, never a match
        status, detail, _ = check_git_production_match(db)
        assert status == "UNKNOWN" and "never a match" in detail

        # 2. a COMMIT LABEL alone is still UNKNOWN, and says why
        db.add(VPSStatus(user_id=uid, updated_at=utcnow(),
                         git_commit="4df80fefd328",
                         service_version="reporter-1.7.0"))
        db.commit()
        status, detail, _ = check_git_production_match(db)
        assert status == "UNKNOWN"
        assert "labels only, unverifiable" in detail
        assert "nothing is measured" in detail

        # 3. the digest of the bytes we ship -> MEASURED match
        row = db.query(VPSStatus).filter_by(user_id=uid).one()
        row.file_sha256 = shipped
        db.commit()
        status, detail, specs = check_git_production_match(db)
        assert status == "GREEN" and specs == []
        assert "MEASURED match" in detail and shipped[:12] in detail

        # 4. different bytes -> a DIFFERENCE, named, never called "wrong"
        row.file_sha256 = "0" * 64
        db.commit()
        status, detail, specs = check_git_production_match(db)
        assert status == "AMBER" and len(specs) == 1
        ev = specs[0]["evidence"]
        assert "DIFFERENCE, not a verdict" in ev
        assert shipped in ev and "0" * 64 in ev      # both digests named
        assert "wrong" not in ev.lower()
        assert REPORTER_FILE in ev


def test_an_unmeasurable_file_is_unknown_never_a_match(client):
    """If this deployment does not ship the file, there is nothing to
    compare against — and UNKNOWN is the honest answer, not GREEN."""
    from app.services.engineering import shipped_sha256

    assert shipped_sha256("agents/no_such_reporter.py") is None


def test_agent_reports_work_but_cannot_approve_its_own_fix(client):
    db = SessionLocal()
    try:
        _clean(db)
        db.add(Incident(public_id="INC-9001", check_name="candle_freshness",
                        service="reporter", title="t", status="OPEN"))
        db.commit()
        r = client.post("/webhooks/brain/incident", headers=H, json={
            "public_id": "INC-9001", "root_cause": "three security calls",
            "fix_ref": "v18.13", "tests_summary": "12 passed",
            "status": "PATCH_PROPOSED"})
        assert r.status_code == 200 and r.json()["status"] == "PATCH_PROPOSED"
        row = db.query(Incident).filter_by(public_id="INC-9001").one()
        assert row.root_cause.startswith("three security")
        assert row.fix_ref == "v18.13"

        # it may NOT approve itself — the human's button stays the human's
        r = client.post("/webhooks/brain/incident", headers=H, json={
            "public_id": "INC-9001", "status": "APPROVED"})
        assert "refused" in r.json()["refused"].lower() or r.json()["refused"]
        db.expire_all()
        assert db.query(Incident).filter_by(public_id="INC-9001").one().status \
            == "PATCH_PROPOSED"
        # unknown incident is a 404, never a silent create
        assert client.post("/webhooks/brain/incident", headers=H,
                           json={"public_id": "INC-0000"}).status_code == 404
    finally:
        _clean(db)
        db.close()


def test_approve_flips_status_audits_and_never_deploys(admin_client):
    from app.models.user import AuditLog

    db = SessionLocal()
    try:
        _clean(db)
        db.add(Incident(public_id="INC-9002", check_name="heartbeats",
                        service="executor", title="t", status="PATCH_PROPOSED"))
        db.commit()
        r = admin_client.post("/admin/engineering/INC-9002/decide",
                              data={"decision": "APPROVED", "note": "read the diff"},
                              follow_redirects=False)
        assert r.status_code == 302
        db.expire_all()
        row = db.query(Incident).filter_by(public_id="INC-9002").one()
        assert row.status == "APPROVED" and row.approved_at is not None
        assert row.approved_by.startswith("admin:")
        # the transition is in the append-only audit log
        log = (db.query(AuditLog).filter(AuditLog.action == "incident_decision")
               .order_by(AuditLog.id.desc()).first())
        assert log and "INC-9002" in log.detail and "APPROVED" in log.detail
        # the page states the wall in its own words
        page = admin_client.get("/admin/engineering?inc=INC-9002").text
        assert "no deploy path" in page or "never deploys" in page
    finally:
        _clean(db)
        db.close()


def test_two_incidents_in_one_pass_get_distinct_ids(client):
    """The bug that took the sweeper down: the session is autoflush=False,
    so a second incident opened in the SAME pass could not see the first
    and was handed the same INC-nnnn. The UNIQUE violation rolled back the
    sweeper's whole transaction — management journal, candle prune, event
    recorder and market brief all died with PendingRollbackError behind it.
    A monitor may never take down the thing it monitors."""
    from app.services.engineering import _open_or_update

    db = SessionLocal()
    try:
        _clean(db)
        a = _open_or_update(db, "check_one", "RED",
                            {"service": "brain", "title": "one"})
        b = _open_or_update(db, "check_two", "AMBER",
                            {"service": "reporter", "title": "two"})
        assert a.public_id != b.public_id
        db.commit()                              # the flush that used to fail
        assert db.query(Incident).count() == 2
    finally:
        _clean(db)
        db.close()


def test_public_id_is_not_a_row_count(client):
    """COUNT+1 collides the moment anything is deleted. The next id comes
    from the highest that EXISTS, so a resolved-and-purged history can
    never hand a live incident a used name."""
    from app.services.engineering import _next_public_id

    db = SessionLocal()
    try:
        _clean(db)
        db.add(Incident(public_id="INC-0009", check_name="x", service="s",
                        detected_at=utcnow(), status="OPEN"))
        db.commit()
        assert _next_public_id(db) == "INC-0010"
    finally:
        _clean(db)
        db.close()


def test_a_failing_watcher_cannot_poison_the_sweep(client, monkeypatch):
    """run_checks gets its OWN session in the sweeper, and swallows even a
    failure of its own commit — so the sweep that follows it is untouched."""
    from app.services import engineering as eng
    from app.services.sweeper import run_sweep

    def _explode(db):
        raise RuntimeError("watcher blew up")

    monkeypatch.setitem(eng.CHECKS, "candle_freshness", _explode)
    db = SessionLocal()
    try:
        _clean(db)
        result = run_sweep(db)                   # must not raise
        assert isinstance(result, dict)
        # the sweeper's own session is still usable afterwards
        assert db.query(Incident).count() >= 0
    finally:
        _clean(db)
        db.close()


def test_never_posted_is_not_reported_as_a_coverage_gap(client):
    """A spread-only row has never carried an opinion. Calling that a
    5-day silence sends the brain hunting for a push it never started."""
    from app.models.trading import MarketBias
    from app.routers.webhooks import NEVER_POSTED
    from app.services.engineering import check_bias_coverage

    db = SessionLocal()
    try:
        db.query(MarketBias).filter_by(symbol="ENGNP").delete()
        db.add(MarketBias(symbol="ENGNP", trend="neutral", source="spread",
                          updated_at=NEVER_POSTED))
        db.commit()
        status, detail, specs = check_bias_coverage(db)
        # never named as a coverage GAP — that would send the brain hunting
        evidence = " ".join(sp.get("evidence", "") for sp in specs)
        assert "ENGNP" not in evidence
        # but never silently dropped either: it is reported as its own fact,
        # on whichever verdict the check lands on
        assert "never posted" in detail and "ENGNP" in detail
    finally:
        db.query(MarketBias).filter_by(symbol="ENGNP").delete()
        db.commit()
        db.close()


def test_never_reported_heartbeat_is_unknown_not_a_red_incident(client):
    """v5.01: NEVER_POSTED is not LATE. A monitor whose first act is a
    false alarm teaches the reader to ignore the board."""
    from app.models.trading import VPSStatus
    from app.services.engineering import check_heartbeats

    with _own_users(2) as (db, uids):
        for uid in uids:
            db.add(VPSStatus(user_id=uid, updated_at=None))
        db.commit()
        status, detail, specs = check_heartbeats(db)
        assert status == "UNKNOWN"          # not RED, and never GREEN
        assert specs == []                  # no incident is opened
        assert "neither healthy nor failing" in detail
        assert f"never posted: user {uids[0]}" in detail


def test_a_genuinely_late_heartbeat_still_opens_its_incident(client):
    """The fix must not blunt the check: an ACTIVE account that stopped
    reporting is still RED, and a never-reported row beside it is named
    separately rather than counted as late."""
    from app.models.trading import MT5Account, VPSStatus
    from app.services.engineering import check_heartbeats

    with _own_users(2) as (db, uids):
        live, quiet = uids
        db.add(MT5Account(user_id=live, broker="demo", server="d1",
                          login="1", status="active"))
        db.add(VPSStatus(user_id=live, updated_at=utcnow() - timedelta(hours=9)))
        db.add(VPSStatus(user_id=quiet, updated_at=None))
        db.commit()
        status, detail, specs = check_heartbeats(db)
        assert status == "RED" and len(specs) == 1
        assert f"user {live} 9h" in specs[0]["evidence"]
        assert "expected to report" in specs[0]["evidence"]
        assert f"user {quiet}" not in detail.split("·")[0]


def test_heartbeat_check_names_the_council_channel_too(client):
    """Two independent liveness channels; either can be silent while the
    other speaks, so both are read and both are named."""
    from app.models.trading import VPSStatus
    from app.services.engineering import check_heartbeats

    with _own_users(1) as (db, uids):
        db.add(VPSStatus(user_id=uids[0], updated_at=utcnow(),
                         ea_running=True, mt5_running=True,
                         internet_ok=True))   # 5.263: a healthy reporter says its terminal is connected
        db.commit()
        status, detail, _ = check_heartbeats(db)
        assert status == "GREEN"
        assert "council" in detail


def test_a_fresh_heartbeat_reporting_its_terminal_down_is_red(client):
    """v5.06, straight off the live rows: user 4 reports every minute
    with ea_running=true and mt5_running=FALSE — the reporter is alive
    and the terminal that places orders is not. Reading only the
    timestamp calls that GREEN, which is Iron Rule 6 word for word: an
    executor served 200s for six days while placing nothing."""
    from app.models.trading import VPSStatus
    from app.services.engineering import check_heartbeats

    with _own_users(1) as (db, uids):
        db.add(VPSStatus(user_id=uids[0], updated_at=utcnow(),
                         ea_running=True, mt5_running=False))
        db.commit()
        status, detail, specs = check_heartbeats(db)
        assert status == "RED" and len(specs) == 1
        assert "MT5 NOT RUNNING" in specs[0]["evidence"]
        assert "not staleness" in specs[0]["evidence"]
        assert "stale" not in detail.split("·")[0]


def test_abandoned_rows_do_not_hold_the_board_red(client):
    """The live board: two rows frozen on 25 July, one that never
    posted, one reporting now. Only the last has an active account, so
    the three dead records are named — never alarmed — and the verdict
    follows the reporter that is actually running."""
    from app.models.trading import MT5Account, VPSStatus
    from app.services.engineering import check_heartbeats

    with _own_users(4) as (db, uids):
        a, b, c, live = uids
        db.add(MT5Account(user_id=live, broker="demo", server="d1",
                          login="4", status="active"))
        long_ago = utcnow() - timedelta(days=39)
        db.add(VPSStatus(user_id=a, updated_at=long_ago))
        db.add(VPSStatus(user_id=b, updated_at=long_ago))
        db.add(VPSStatus(user_id=c, updated_at=None))
        db.add(VPSStatus(user_id=live, updated_at=utcnow(),
                         ea_running=True, mt5_running=True, internet_ok=True))
        db.commit()
        status, detail, specs = check_heartbeats(db)
        assert status == "GREEN" and specs == []
        assert "1 reporting, terminals up" in detail
        assert f"never posted: user {c}" in detail
        assert "silence expected" in detail and f"user {a}" in detail


def test_alias_rows_are_unreachable_not_a_coverage_gap(client):
    """v5.03, from INC-0002: ingest canonicalizes every symbol, so a bias
    row stored under an ALIAS name can never be written again — today's
    USOIL push lands on OIL. Reporting it as a brain push gap sends the
    bot side hunting for a push that is arriving correctly."""
    from app.models.trading import MarketBias
    from app.routers.webhooks import canonical_symbol
    from app.services.engineering import check_bias_coverage

    assert canonical_symbol("USOIL") == "OIL"      # the premise, asserted
    assert canonical_symbol("XRPUSD") == "XRP"

    db = SessionLocal()
    try:
        for sym in ("USOIL", "XRPUSD"):
            db.query(MarketBias).filter_by(symbol=sym).delete()
            db.add(MarketBias(symbol=sym, trend="bullish", source="legacy",
                              updated_at=utcnow() - timedelta(days=20)))
        db.commit()
        status, detail, specs = check_bias_coverage(db)
        evidence = " ".join(sp.get("evidence", "") for sp in specs)
        # never named as a PUSH gap — that is the false alarm being fixed
        assert "USOIL" not in evidence and "XRPUSD" not in evidence
        # but named as what they are, with the name they resolve to
        assert "UNREACHABLE" in detail
        assert "USOIL→OIL" in detail and "XRPUSD→XRP" in detail
    finally:
        for sym in ("USOIL", "XRPUSD"):
            db.query(MarketBias).filter_by(symbol=sym).delete()
        db.commit()
        db.close()


def test_a_canonical_name_going_quiet_is_still_a_coverage_gap(client):
    """The fix must not blunt the check: a row under its OWN canonical
    name that stopped updating is a real push gap and still says so."""
    from app.models.trading import MarketBias
    from app.routers.webhooks import canonical_symbol
    from app.services.engineering import check_bias_coverage

    # v5.74: USA500 was this test's example until it was RETIRED by decision
    # (3 Sep) — a retired symbol is a fact, not a silence — so the example is
    # now a synthetic canonical name that nobody has retired.
    assert canonical_symbol("ZQUIET") == "ZQUIET"   # not an alias
    db = SessionLocal()
    try:
        db.query(MarketBias).filter_by(symbol="ZQUIET").delete()
        db.add(MarketBias(symbol="ZQUIET", trend="bullish", source="council",
                          updated_at=utcnow() - timedelta(days=34)))
        db.commit()
        status, detail, specs = check_bias_coverage(db)
        assert status == "AMBER"
        assert "ZQUIET" in " ".join(sp.get("evidence", "") for sp in specs)
    finally:
        db.query(MarketBias).filter_by(symbol="ZQUIET").delete()
        db.commit()
        db.close()


def test_incident_ingest_accepts_both_id_keys_and_says_so_when_neither(client):
    """v5.04, from a live round trip: the bot side sends `incident_id`,
    the route read only `public_id`, so the id arrived empty and the
    lookup 404'd on '' — an error naming the symptom and hiding the
    cause. Accepting a second key is an ADDITION, never a rename."""
    from app.services.engineering import _open_or_update

    db = SessionLocal()
    try:
        _clean(db)
        row = _open_or_update(db, "candle_freshness", "RED",
                              {"service": "reporter", "title": "candle feed dead"})
        db.commit()
        pid = row.public_id
    finally:
        db.close()

    # canonical key
    r = client.post("/webhooks/brain/incident", headers=H,
                    json={"public_id": pid, "root_cause": "a"})
    assert r.status_code == 200 and r.json()["public_id"] == pid
    # the bot side's key — same result, no rename
    r = client.post("/webhooks/brain/incident", headers=H,
                    json={"incident_id": pid, "root_cause": "b"})
    assert r.status_code == 200 and r.json()["public_id"] == pid
    # neither key: a MISSING FIELD is a bad request, not a missing
    # resource, and the error states the contract instead of echoing ''
    r = client.post("/webhooks/brain/incident", headers=H,
                    json={"root_cause": "c"})
    assert r.status_code == 400
    assert "public_id" in r.json()["detail"] and "incident_id" in r.json()["detail"]
    # a real id that does not exist still 404s, and says ids are stable
    r = client.post("/webhooks/brain/incident", headers=H,
                    json={"incident_id": "INC-9999"})
    assert r.status_code == 404 and "never renumbered" in r.json()["detail"]

    db = SessionLocal()
    try:
        _clean(db)
    finally:
        db.close()


def test_a_retired_instrument_is_named_not_alarmed(client):
    """v5.05: US10Y's feed ended because the INSTRUMENT ended — a broker
    roll with no successor. Left alone the watcher would hold that red
    forever, and a permanently red board is a board nobody reads. It is
    still NAMED on every verdict: retired is not hidden, it is a
    different fact reported as itself."""
    from app.models.trading import Candle
    from app.services.engineering import check_candle_freshness

    db = SessionLocal()
    try:
        db.query(Candle).filter(Candle.symbol.in_(("US10Y", "ENGDEAD"))).delete(
            synchronize_session=False)
        old = utcnow() - timedelta(days=6)
        for sym in ("US10Y", "ENGDEAD"):
            db.add(Candle(symbol=sym, tf="15m", ts=old, open=1.0, high=1.0,
                          low=1.0, close=1.0, volume=1))
        db.commit()
        status, detail, specs = check_candle_freshness(db)
        evidence = " ".join(sp.get("evidence", "") for sp in specs)
        # the retired one raises nothing...
        assert "US10Y" not in evidence
        # ...but is still on the board, with its retirement date
        assert "US10Y (retired 2026-08-27" in detail
        # ...and a genuinely dead feed beside it still goes RED
        assert status == "RED" and "ENGDEAD" in evidence
    finally:
        db.query(Candle).filter(Candle.symbol.in_(("US10Y", "ENGDEAD"))).delete(
            synchronize_session=False)
        db.commit()
        db.close()


def test_retirement_is_a_human_decision_and_fails_closed(client):
    """The rule that makes the registry safe. Nothing may INFER
    retirement from silence — that reasoning would let any real outage
    suppress itself by lasting long enough — and a half-written entry
    must not silence a live fault."""
    import inspect

    from app.services import engineering as eng

    # no age or count anywhere near the retirement decision
    src = inspect.getsource(eng.is_retired)
    assert "days" not in src and "age" not in src

    # fails closed on a malformed entry
    eng.RETIRED_SYMBOLS["ENGTMP"] = ("", "no date given")
    try:
        assert eng.is_retired("ENGTMP") is None
        eng.RETIRED_SYMBOLS["ENGTMP"] = ("2026-01-01", "")
        assert eng.is_retired("ENGTMP") is None      # no reason = no retirement
    finally:
        eng.RETIRED_SYMBOLS.pop("ENGTMP", None)

    # every real entry carries both a date and a reason
    for sym, rec in eng.RETIRED_SYMBOLS.items():
        assert eng.is_retired(sym) is not None, sym
        assert len(rec[1]) > 40, f"{sym}: a retirement needs its evidence"


def test_nvda_arrives_under_one_name_from_both_sides(client):
    """v5.08, ALIAS BEFORE FEED. Pine alerts arrive as NASDAQ:NVDA; the
    reporter will push candles under the broker name NVDA.NAS-24. Without
    the alias those are two lineages for one instrument, and the naming
    contract refuses to merge lineages afterwards — merging would invent
    history that was never measured. Both roads must lead to NVDA on the
    day the feed turns on, not after."""
    from app.routers.webhooks import canonical_symbol

    for raw in ("NASDAQ:NVDA", "NVDA", "nvda",
                "NVDA.NAS-24", "nvda.nas-24", "NVDA.NAS", "NVDAUSD"):
        assert canonical_symbol(raw) == "NVDA", raw

    # and the alias must not have disturbed its neighbours
    assert canonical_symbol("XAUUSD") == "GOLD"
    assert canonical_symbol("USTEC") == "US100"
    assert canonical_symbol("USOIL") == "OIL"


def test_ny_state_carries_the_side_and_the_level_it_broke(client):
    """v5.09/A1. "BREAKOUT_CONFIRMED" alone makes the reader hunt the
    detail string for a direction, and a state a reader has to decode is
    a state they will decode wrong. UP/DOWN with the level that broke —
    never BUY/SELL: the card judges what the market DID, engines decide
    what to do about it."""
    import inspect

    from app.services import mgmt

    # EVERY branch returns the same keys, so a template never guesses —
    # tested by behaviour, not by counting strings. The FAULT wrapper is
    # the branch most likely to be forgotten, so it is the one forced.
    db = SessionLocal()
    try:
        def _boom(*a, **kw):
            raise RuntimeError("forced")

        real = mgmt._ny_state
        mgmt._ny_state = _boom
        try:
            fault = mgmt.ny_state(db, "GOLD")
        finally:
            mgmt._ny_state = real
        assert fault["state"] == "FAULT"
        assert fault["side"] is None and fault["level"] is None
    finally:
        db.close()

    # a side is only attached where direction is MEASURED, never to WAIT
    assert "WAIT" not in mgmt._SIDED_STATES
    assert "WATCH" not in mgmt._SIDED_STATES
    assert "NO_TRADE" not in mgmt._SIDED_STATES
    assert "BREAKOUT_CONFIRMED" in mgmt._SIDED_STATES

    # and the vocabulary never becomes an instruction
    body = inspect.getsource(mgmt._ny_state) + inspect.getsource(mgmt._ny_next)
    for word in ('"BUY"', "'BUY'", '"SELL"', "'SELL'"):
        assert word not in body, f"the NY card must not say {word}"

    # the live call still returns the keys in a real (fault or not) state
    db = SessionLocal()
    try:
        res = mgmt.ny_state(db, "GOLD")
        assert "side" in res and "level" in res
        if res["state"] not in mgmt._SIDED_STATES:
            assert res["side"] is None
    finally:
        db.close()


def test_single_stock_tiers_are_computed_in_new_york_not_utc(client):
    """v5.09/A2. 09:30-16:00 New York is 13:30-20:00 UTC in summer and
    14:30-21:00 in winter. A hardcoded UTC pair is silently wrong for
    four months a year, and this system has already paid once for a
    clock that looked right."""
    from datetime import datetime, timezone

    from app.services.market_time import liquidity_tier

    def tier(month, day, hour):
        return liquidity_tier("NVDA", datetime(2026, month, day, hour, 0,
                                               tzinfo=timezone.utc))["tier"]

    # 2026-09-02 is a Wednesday in EDT (UTC-4)
    assert tier(9, 2, 15) == "REGULAR"        # 11:00 NY
    assert tier(9, 2, 8) == "PRE_MARKET"      # 04:00 NY
    assert tier(9, 2, 23) == "AFTER_MARKET"   # 19:00 NY
    assert tier(9, 2, 2) == "OVERNIGHT"       # 22:00 NY (previous day)
    # 2026-01-07 is a Wednesday in EST (UTC-5) — the DST trap
    assert tier(1, 7, 15) == "REGULAR"        # 10:00 NY
    assert tier(1, 7, 13, ) == "PRE_MARKET"   # 08:00 NY, REGULAR in summer
    assert tier(1, 7, 20) == "REGULAR"        # 15:00 NY, AFTER in summer
    # weekends, and instruments that have sessions rather than a bell
    assert tier(9, 5, 15) == "WEEKEND"
    assert liquidity_tier("GOLD")["tier"] == "NOT_APPLICABLE"
    assert "sessions, not an exchange bell" in liquidity_tier("GOLD")["note"]


def test_earnings_unknown_never_reads_as_clear_skies(client):
    """v5.09/A3. For a single stock the earnings date is the largest
    scheduled risk there is, and a card that omits it reads as "nothing
    scheduled" — the failure the news gate exists to prevent."""
    from app.services.market_time import earnings_state

    db = SessionLocal()
    try:
        st = earnings_state(db, "NVDA")
        assert st["state"] == "UNKNOWN" and st["at"] is None
        assert "not clear skies" in st["note"]
        # an instrument with no earnings at all says so differently
        assert earnings_state(db, "GOLD")["state"] == "NOT_APPLICABLE"
    finally:
        db.close()


def test_a_spread_is_labelled_with_the_tier_it_was_sampled_in(client):
    """v5.09/A5. 0.02 in the regular session and 0.02 overnight are not
    the same measurement; a bare number invites comparing them as if
    they were."""
    from datetime import datetime, timezone

    from app.services.market_time import spread_tier_note

    reg = spread_tier_note("NVDA", datetime(2026, 9, 2, 15, 46, tzinfo=timezone.utc))
    assert reg["tier"] == "REGULAR"
    night = spread_tier_note("NVDA", datetime(2026, 9, 2, 2, 0, tzinfo=timezone.utc))
    assert night["tier"] == "OVERNIGHT"
    # no sample is UNKNOWN, never "tight"
    absent = spread_tier_note("NVDA", None)
    assert absent["tier"] == "UNKNOWN" and "not tight" in absent["note"]


def test_nvda_cross_asset_puts_the_index_first(client):
    """v5.09/A4. A reader takes the first row as primary context, and
    Nvidia already drives the index's earnings playbook — so US100 leads
    and DXY follows. Still TWO exposures wherever risk is summed."""
    from app.services.market_map import CROSS_INPUTS

    assert CROSS_INPUTS["NVDA"][0][0] == "US100"
    assert CROSS_INPUTS["NVDA"][1][0] == "DXY"
    assert len(CROSS_INPUTS["NVDA"]) == 2      # yields ride Pine's yield_dir


def test_v5_did_not_change_any_rule_for_the_existing_assets(client):
    """Shyam's question before a big news day: did this week's work
    change how the OLD assets are treated? Asserted, not promised.

    Everything v5.00-5.09 shipped is observability or display. The three
    places where a change COULD have leaked into an existing symbol are
    pinned here: the cross-asset map, the alias map, and the retirement
    registry."""
    from app.routers.webhooks import SYMBOL_ALIASES, canonical_symbol
    from app.services.engineering import RETIRED_SYMBOLS
    from app.services.market_map import CROSS_INPUTS

    # 1. cross-asset inputs for every pre-existing symbol are untouched
    assert CROSS_INPUTS["GOLD"] == (("DXY", -1), ("US10Y", -1))
    assert CROSS_INPUTS["US100"] == (("US10Y", -1), ("DXY", -1))
    assert CROSS_INPUTS["EURUSD"] == (("DXY", -1),)
    assert CROSS_INPUTS["BTC"] == (("DXY", -1),)

    # 2. every old name still canonicalizes exactly where it always did
    for raw, want in (("XAUUSD", "GOLD"), ("XAGUSD", "SILVER"),
                      ("NAS100", "US100"), ("USTEC", "US100"),
                      ("USOIL", "OIL"), ("XRPUSD", "XRP"),
                      ("BTCUSD", "BTC"), ("ETHUSD", "ETH"),
                      ("DX", "DXY"), ("TNX", "US10Y"), ("GOLD", "GOLD")):
        assert canonical_symbol(raw) == want, raw
    # the NVDA entries are additions; nothing was repointed
    assert SYMBOL_ALIASES["USOIL"] == "OIL"

    # 3. only the instrument that actually ended is retired
    # v5.22 — three rows retired by Shyam's explicit decision, 2026-09-03
    # ("retire XRPUSD USA500 USOIL ... no writer, by decision"). This
    # guard exists so a retirement can never slip in as a side effect;
    # it is updated here, with the decision named, and nowhere else.
    assert set(RETIRED_SYMBOLS) == {"US10Y", "XRPUSD", "USA500", "USOIL"}
    for live in ("GOLD", "SILVER", "US100", "BTC", "EURUSD", "NVDA"):
        from app.services.engineering import is_retired
        assert is_retired(live) is None, live


def test_the_new_card_fields_are_inert_for_non_single_stocks(client):
    """The NVDA work must not alter what an old symbol's card says. The
    tier and earnings ride inside the ny envelope for every symbol, so
    this pins that they stay NOT_APPLICABLE — present, and silent."""
    from app.services.market_time import earnings_state, liquidity_tier

    db = SessionLocal()
    try:
        for sym in ("GOLD", "SILVER", "US100", "EURUSD", "BTC"):
            assert liquidity_tier(sym)["tier"] == "NOT_APPLICABLE", sym
            assert earnings_state(db, sym)["state"] == "NOT_APPLICABLE", sym
    finally:
        db.close()


def test_desk_does_not_execute_the_heavy_evidence_aggregations(client):
    """v5.11, THE performance requirement, tested as behaviour rather
    than trusted as intent.

    The order was explicit: do NOT merely hide the sections with CSS —
    /desk must not RUN the historical aggregations just because they are
    hidden. So this spies on the thirteen functions and fails if the
    desk request touches any of them. Structure that is only promised in
    a comment drifts back within two releases."""
    import inspect

    from app.routers import intel

    # v5.255: the route is three thin pages over one builder — both are read
    src = inspect.getsource(intel.trade_desk) + inspect.getsource(intel._desk_page)
    # the heavy names must not appear anywhere in the desk route
    for heavy in ("contamination_report", "distance_funnel", "far_bucket",
                  "mfe_mae_report", "sensor_versions", "birth_provenance",
                  "news_cut", "distance_consistency", "phase1_coverage",
                  "memory_stats", "distance_confounders",
                  "fill_rate_by_distance"):
        assert heavy not in src, f"/desk still calls {heavy}"

    # and the desk keeps exactly ONE cheap evidence read model
    assert "desk_summary" in src

    # the lab, meanwhile, must still call every one of them
    lab_src = inspect.getsource(__import__(
        "app.services.evidence_lab", fromlist=["lab"]).lab)
    for heavy in ("contamination_report", "distance_funnel",
                  "far_bucket_arithmetic", "far_bucket_cuts",
                  "mfe_mae_report", "sensor_versions", "birth_provenance",
                  "news_cut", "distance_consistency", "phase1_coverage",
                  "memory_stats", "distance_confounders",
                  "fill_rate_by_distance"):
        assert heavy in lab_src, f"the Evidence Lab lost {heavy}"


def test_the_evidence_lab_renders_and_names_its_own_cost(user_client):
    r = user_client.get("/evidence")
    assert r.status_code == 200
    assert "Evidence Lab" in r.text
    # the philosophy that had to survive the move, verbatim
    assert "never approve, reject or colour a signal" in r.text


def test_desk_still_renders_and_keeps_a_compact_evidence_line(user_client):
    r = user_client.get("/desk/evidence")
    assert r.status_code == 200
    assert "EVIDENCE" in r.text
    assert "View Evidence Lab" in r.text
    # the heavy tables are GONE from the desk, not merely hidden
    for gone in ("MIXED SENSOR POPULATION", "UNDER THE MICROSCOPE",
                 "DO NOT REPRODUCE"):
        assert gone not in r.text, f"/desk still renders {gone}"


def test_the_summary_labels_a_thin_sample_as_thin(client):
    """Evidence Law survives the move: a number under the floor says so
    on the desk, so a short sample cannot look authoritative just
    because it is short."""
    from app.services.evidence_lab import desk_summary

    db = SessionLocal()
    try:
        s = desk_summary(db)
        assert s["state"] in ("MEASURED", "LOW SAMPLE", "FAULT")
        if s["state"] == "LOW SAMPLE":
            assert "luck, not a measurement" in s["note"]
    finally:
        db.close()


def test_the_desk_evidence_line_is_cached_and_warmed(client):
    """v5.12, from the box's own timing. v5.11 called desk_summary "the
    one cheap read model" and shipped it uncached; it measured 2,180 ms
    on production data because it calls the same aggregation that costs
    2,457 ms in the Lab. Thirteen came off the live path and one stayed.

    Cheap was an assumption. The measurement refuted it, so this pins
    both halves of the fix: the summary is cached, and the sweeper warms
    it so no reader pays the cold miss."""
    import inspect

    from app.services import evidence_lab, sweeper

    src = inspect.getsource(evidence_lab)
    assert "@ttl_cache(" in src, "desk_summary must not run per request"
    # the sweeper warms it, so the first reader after a restart is not
    # the one who pays 2.2s
    assert "desk_summary" in inspect.getsource(sweeper.run_sweep)


def test_nvda_is_in_the_universe_the_brief_writer_iterates(client):
    """v5.12, reported live: NVDA had a full desk and an empty brief.
    Not broken code — a hardcoded list that did not grow when the asset
    did. CORE_UNIVERSE is what brief.maybe_refresh walks, so a symbol
    absent there gets no brief however many candles it has."""
    import inspect

    from app.routers.scanner_page import CORE_UNIVERSE
    from app.services import brief

    assert "NVDA" in CORE_UNIVERSE
    # the writer really does iterate this list — pinned, so the coupling
    # cannot be quietly broken and rediscovered on a live page
    assert "CORE_UNIVERSE" in inspect.getsource(brief.maybe_refresh)
    # and the old eight are untouched
    for old in ("GOLD", "SILVER", "US100", "US30", "EURUSD", "USDJPY",
                "BTC", "ETH"):
        assert old in CORE_UNIVERSE, old


def test_money_is_rounded_at_the_display_boundary(client):
    """v5.13, from a live screen: day PnL rendered as
    128.71000000000095. The `money` filter already existed — the v7 page
    simply never used it. Rounding happens at the PIXEL; the stored
    value keeps its full precision."""
    from app.templating import fmt_money

    assert fmt_money(128.71000000000095) == "$128.71"
    assert fmt_money(1234567.891) == "$1,234,567.89"
    # the sign belongs to the amount, not to the currency symbol
    assert fmt_money(-42.5) == "-$42.50"
    # and an absent number is not zero
    assert fmt_money(None) == "—"

    src = open("app/templates/dash/v7.html").read()
    assert "st.day_pnl | money" in src
    assert "st.week_pnl | money" in src


def test_the_service_map_describes_the_box_not_the_old_note(admin_client):
    """v5.13. The map claimed the NSSM service was REMOVED on 2026-08-08
    and must never be reinstalled. The box now runs the reporter AS that
    service. A map that argues with the machine it describes is worse
    than no map — but the old lesson is kept, dated, rather than erased."""
    page = admin_client.get("/admin/services").text
    assert "NSSM service BrotherBotReporter" in page
    assert "INTENDED" in page
    assert "52834417" in page
    # the stale instruction is gone
    assert "never reinstall" not in page
    # the history is preserved, not deleted
    assert "2026-08-08" in page


def test_the_covered_login_is_named_never_alarmed(admin_client):
    """One reporter serves both terminals by design, so 52901228 has had
    no writer since 2026-08-27 and never will. Named, not red — and
    recorded as a human fact, never inferred from how long it has been
    quiet."""
    from app.database import SessionLocal
    from app.models.trading import MT5Account
    from app.routers.admin import REPORTER_COVERAGE

    assert REPORTER_COVERAGE["52901228"] == "52834417"
    # the precondition the record states: no heartbeat measured on this
    # login (the seed stamps one on the demo row; v5.135 reads it, so it
    # is cleared here and put back)
    db = SessionLocal()
    rows = db.query(MT5Account).filter_by(login="52901228").all()
    saved = [(r.id, r.last_heartbeat_at) for r in rows]
    for r in rows:
        r.last_heartbeat_at = None
    db.commit()
    try:
        page = admin_client.get("/admin/services").text
        assert "52901228" in page                      # still named
        assert "NOT EXPECTED" in page                  # never alarmed
        assert "no own reporter" in page
    finally:
        for rid, hb in saved:
            db.get(MT5Account, rid).last_heartbeat_at = hb
        db.commit()
        db.close()


def test_the_chart_and_desk_render_for_a_SINGLE_STOCK(client, user_client):
    """v5.14 — the coverage hole that put a 500 on a live page.

    v5.09 added a chart block that renders ONLY for a single stock (the
    liquidity tier), and one variable inside it kept an old name. Every
    test passed because every test rendered GOLD, and GOLD returns
    NOT_APPLICABLE so the block never executed. A branch that runs for
    one symbol needs a test that uses THAT symbol — testing the function
    is not testing the page.
    """
    from datetime import timedelta

    from app.models.trading import Candle
    from app.services.market_time import is_single_stock

    assert is_single_stock("NVDA") and not is_single_stock("GOLD")

    db = SessionLocal()
    try:
        db.query(Candle).filter_by(symbol="NVDA").delete()
        now = utcnow().replace(second=0, microsecond=0)
        for i in range(120):
            db.add(Candle(symbol="NVDA", tf="15m",
                          ts=now - timedelta(minutes=15 * (120 - i)),
                          open=226.0, high=227.0, low=225.0,
                          close=226.5, volume=1000))
        db.commit()
    finally:
        db.close()

    try:
        for url in ("/chart?symbol=NVDA", "/desk?symbol=NVDA"):
            r = user_client.get(url)
            assert r.status_code == 200, f"{url} -> {r.status_code}"
        # the single-stock block really did render, or this test proves
        # nothing: one of the five tiers must be on the page
        page = user_client.get("/chart?symbol=NVDA").text
        assert any(t in page for t in ("REGULAR", "PRE_MARKET",
                                       "AFTER_MARKET", "OVERNIGHT",
                                       "WEEKEND"))
        assert "EARNINGS DATE UNKNOWN" in page
        # and a non-single-stock chart still renders with the block absent
        assert user_client.get("/chart?symbol=GOLD").status_code == 200
    finally:
        db = SessionLocal()
        try:
            db.query(Candle).filter_by(symbol="NVDA").delete()
            db.commit()
        finally:
            db.close()


def test_the_blind_window_between_the_law_and_the_board(client):
    """v5.15, from Shyam's Radar: XRP stale 1d and SILVER stale 2d showed
    INVALID on the desk while the board said GREEN.

    The Freshness Law invalidates a bias at 24h; this check only opened
    an incident past 5 days. Between the two, two pages disagreed about
    whether the same silence mattered. Symbols in that window are now
    NAMED — not alarmed, because a symbol quiet for a day is a fact to
    see, not a fault to raise."""
    from app.models.trading import MarketBias
    from app.services.engineering import BIAS_STALE_H, check_bias_coverage

    db = SessionLocal()
    # v5.25: 24/7 symbols, so the MARKET clock this check measures on
    # keeps running over a weekend. With 24/5 names the 1.5-day row was
    # still inside the 24h window on a Saturday (the clock froze Friday
    # 22:00) and the test failed on the calendar, not on the code.
    syms = ("BTCENGQ1", "BTCENGQ2")
    try:
        for sym, days in zip(syms, (1.5, 3.0)):
            db.query(MarketBias).filter_by(symbol=sym).delete()
            db.add(MarketBias(symbol=sym, trend="bearish", source="council",
                              updated_at=utcnow() - timedelta(days=days)))
        db.commit()
        status, detail, specs = check_bias_coverage(db)
        # named on the board, with the law that makes them invalid
        assert f"INVALID past the {BIAS_STALE_H}h Freshness Law window" in detail
        assert "BTCENGQ1" in detail and "BTCENGQ2" in detail
        # but NOT alarmed — a day of quiet is not an incident
        evidence = " ".join(sp.get("evidence", "") for sp in specs)
        assert "BTCENGQ1" not in evidence and "BTCENGQ2" not in evidence
    finally:
        for sym in syms:
            db.query(MarketBias).filter_by(symbol=sym).delete()
        db.commit()
        db.close()


def test_a_returning_fault_is_named_as_a_recurrence(client):
    """A feed that goes quiet, recovers and goes quiet again has a
    different cause than one that stopped once. The incidents table
    already recorded it; nobody was reading it."""
    from app.services.engineering import _open_or_update, _resolve_open

    db = SessionLocal()
    try:
        _clean(db)
        spec = {"service": "brain", "title": "bias push coverage gap",
                "evidence": "SILVER 2d"}
        first = _open_or_update(db, "bias_coverage", "AMBER", spec)
        db.commit()
        assert "OCCURRENCE" not in first.evidence      # a one-off says nothing
        _resolve_open(db, "bias_coverage")
        db.commit()

        second = _open_or_update(db, "bias_coverage", "AMBER", spec)
        db.commit()
        assert "OCCURRENCE #2" in second.evidence
        assert "has not held" in second.evidence

        _resolve_open(db, "bias_coverage")
        db.commit()
        third = _open_or_update(db, "bias_coverage", "AMBER", spec)
        db.commit()
        assert "OCCURRENCE #3" in third.evidence
    finally:
        _clean(db)
        db.close()
