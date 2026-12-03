"""Engineering check `approved_without_ticket` (five checks of 2 Dec 2026, section 5: "the engineering
board has no 'approved without ticket' check").

WHAT IT READS. Only the read-only mirror the platform already receives:
  v18  `signals` rows the council approved, and the executor's word about each (`soak._executor_word`:
       ticket / executor_status on the mirrored payload or the newest decision row), a broker row joined
       by attribution-v1, or a stored attribution.
  v7   `decision_events` rows v7 itself mirrored as accepted / executed, and for the same signal id an
       `order_id` (the MT5 ticket), an executor-stage refusal, or a stored attribution.

Pinned here: every state is its own and none is inferred from silence. A system whose rows never reached
the mirror in the window reads CANNOT MEASURE and the board is not green; an approval inside the grace
period is WAITING, not flagged; an executor's refusal is a word, not a missing ticket; an approval with no
ticket and no word is flagged, per system, with its id. The check only reads.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

U = timezone.utc
NAME = "approved_without_ticket"
T = datetime(2032, 6, 9, 12, 0, tzinfo=U)                 # the check's "now": an era no other test writes in


def _wipe():
    from app.database import SessionLocal
    from app.models.platform import EngineeringCheck, Incident
    from app.models.trading import DecisionEvent, Signal, SignalAttribution, Trade

    db = SessionLocal()
    try:
        ids = [i for (i,) in db.query(Signal.id).filter(Signal.signal_id.like("AWT-%")).all()]
        if ids:
            db.query(Trade).filter(Trade.signal_id.in_(ids)).delete(synchronize_session=False)
        db.query(Signal).filter(Signal.signal_id.like("AWT-%")).delete(synchronize_session=False)
        db.query(DecisionEvent).filter(DecisionEvent.signal_ref.like("AWT-%")).delete(synchronize_session=False)
        db.query(SignalAttribution).filter(SignalAttribution.signal_id.like("AWT-%")).delete(synchronize_session=False)
        db.query(Incident).filter(Incident.check_name == NAME).delete()
        db.query(EngineeringCheck).filter(EngineeringCheck.name == NAME).delete()
        db.commit()
    finally:
        db.close()


@pytest.fixture
def db(client):
    from app.database import SessionLocal

    _wipe()
    s = SessionLocal()
    yield s
    s.close()
    _wipe()


def _sig(db, sid, status="approved", age_h=5.0, system="v18", **payload):
    from app.models.trading import Signal

    row = Signal(signal_id=sid, system=system, symbol="GOLD", tf="15m", direction="BUY", status=status,
                 raw_payload=dict(payload), created_at=T - timedelta(hours=age_h))
    db.add(row)
    db.commit()
    return row


def _dec(db, ref, status="accepted", age_h=5.0, system="v7", **payload):
    from app.models.trading import DecisionEvent

    db.add(DecisionEvent(system=system, symbol="GOLD", tf="15", direction="BUY", status=status, signal_ref=ref,
                         raw_payload=dict(payload, signal_id=ref), created_at=T - timedelta(hours=age_h)))
    db.commit()


def _check(db):
    from app.services.engineering import check_approved_without_ticket

    return check_approved_without_ticket(db, now=T)


def _read(db):
    from app.services.engineering import approved_without_ticket

    return approved_without_ticket(db, now=T)


def test_it_is_registered_and_its_numbers_are_named_constants(client):
    from app.services import engineering as e

    assert e.CHECKS[NAME] is e.check_approved_without_ticket
    assert (e.AWT_WINDOW_H, e.AWT_GRACE_MIN) == (72, 30)


def test_nothing_mirrored_for_either_system_cannot_measure_and_is_not_green(db):
    status, detail, specs = _check(db)
    assert status == "UNKNOWN" and specs == []
    assert "v18: CANNOT MEASURE" in detail and "v7: CANNOT MEASURE" in detail
    r = _read(db)
    assert r["v18"]["state"] == r["v7"]["state"] == "CANNOT MEASURE"


def test_v18_with_tickets_and_no_v7_rows_is_not_green_because_v7_cannot_be_seen(db):
    _sig(db, "AWT-A1", ticket=9001, executor_account="52901228")
    status, detail, specs = _check(db)
    assert status == "UNKNOWN" and specs == []
    assert "v18: OK" in detail and "1 of 1 approval(s) carry a ticket" in detail
    assert "v7: CANNOT MEASURE" in detail and "no v7 decision row reached the mirror" in detail


def test_both_systems_with_tickets_are_green(db):
    _sig(db, "AWT-B1", ticket=9002, executor_account="52901228")
    _sig(db, "AWT-B2", status="rejected")
    _dec(db, "AWT-B3", order_id=555002)
    _dec(db, "AWT-B4", status="blocked")
    status, detail, specs = _check(db)
    assert (status, specs) == ("GREEN", []), detail
    assert "v18: OK" in detail and "v7: OK" in detail and "window 72 h" in detail and "grace 30 min" in detail


def test_a_v18_approval_with_no_ticket_and_no_word_is_flagged_with_its_id(db):
    _sig(db, "AWT-C1", ticket=9003, executor_account="52901228")
    _sig(db, "AWT-C2")
    _sig(db, "AWT-C3", status="executed")                 # the brain's own word is not the executor's
    _dec(db, "AWT-C4", order_id=555003)
    status, detail, specs = _check(db)
    assert status == "RED" and "v18: APPROVED WITHOUT TICKET" in detail and "v7: OK" in detail
    assert "2 of 3" in detail and "AWT-C2" in detail and "AWT-C3" in detail
    assert len(specs) == 1 and specs[0]["service"] == "v18"
    assert "AWT-C2" in specs[0]["evidence"] and "not that nothing was placed" in specs[0]["evidence"]


def test_an_approval_inside_the_grace_period_is_waiting_not_flagged(db):
    _sig(db, "AWT-D1", ticket=9004, executor_account="52901228")
    _sig(db, "AWT-D2", age_h=0.2)
    _dec(db, "AWT-D3", order_id=555004)
    _dec(db, "AWT-D4", age_h=0.1)
    status, detail, _specs = _check(db)
    assert status == "GREEN", detail
    r = _read(db)
    assert r["v18"]["waiting"] == 1 and r["v7"]["waiting"] == 1 and "1 inside the grace period" in detail


def test_an_executors_refusal_is_a_word_and_an_answer_without_a_ticket_is_flagged_apart(db):
    _sig(db, "AWT-E1", executor_status="rejected", executor_reason="market closed")
    _dec(db, "AWT-E9", order_id=555005)
    status, detail, _specs = _check(db)
    assert status == "GREEN" and "1 refused by the executor in its own words" in detail, detail
    _sig(db, "AWT-E2", executor_status="submitted")
    status, detail, specs = _check(db)
    assert status == "RED" and "1 answered by the executor with no ticket" in detail and "AWT-E2" in detail
    assert _read(db)["v18"]["silent"] == 0 and _read(db)["v18"]["answered"] == 1


def test_a_joined_broker_row_or_a_stored_attribution_is_a_ticket(db):
    from app.models.trading import SignalAttribution, Trade

    s = _sig(db, "AWT-F1")
    db.add(Trade(user_id=1, signal_id=s.id, ticket="77001", symbol="GOLD", direction="BUY", status="open"))
    _sig(db, "AWT-F2")
    db.add(SignalAttribution(source="v18_ticket", key="52901228:77002", signal_id="AWT-F2", account_login="52901228"))
    _dec(db, "AWT-F3")
    db.add(SignalAttribution(source="v7_comment", key="BS_awtf3", signal_id="AWT-F3"))
    db.commit()
    status, detail, _specs = _check(db)
    assert status == "GREEN", detail
    assert _read(db)["v18"]["ticket"] == 2 and _read(db)["v7"]["ticket"] == 1


def test_a_backfilled_row_is_counted_apart_and_never_flagged(db):
    _sig(db, "AWT-G1", ticket=9007, executor_account="52901228")
    _sig(db, "AWT-G2", backfill=True)
    _dec(db, "AWT-G3", order_id=555007)
    status, detail, _specs = _check(db)
    assert status == "GREEN" and "1 backfilled" in detail, detail


def test_v7_acceptances_are_judged_by_the_order_id_v7_itself_mirrored(db):
    _sig(db, "AWT-H0", ticket=9008, executor_account="52901228")
    _dec(db, "AWT-H1", order_id=555008)
    _dec(db, "AWT-H2", status="executed")                                  # accepted, and nothing more was said
    _dec(db, "AWT-H3")                                                      # accepted ...
    _dec(db, "AWT-H3", status="rejected", age_h=4.9, gate="EXECUTOR-UNAUTHORIZED", stage="executor",
         executor_http=403)                                                 # ... and the bridge said no
    _dec(db, "AWT-H4")                                                      # accepted ...
    _dec(db, "AWT-H4", status="executed", age_h=4.9, order_id="555009")     # ... and the ticket came on a later row
    status, detail, specs = _check(db)
    r = _read(db)["v7"]
    assert (r["approved"], r["ticket"], r["refused"], r["silent"]) == (4, 2, 1, 1), r
    assert status == "RED" and "v7: APPROVED WITHOUT TICKET" in detail and "AWT-H2" in detail
    assert "AWT-H3" not in detail and [s["service"] for s in specs] == ["v7"]


def test_rows_mirrored_but_nothing_approved_is_said_and_alone_it_is_not_green(db):
    _sig(db, "AWT-I1", status="rejected")
    _dec(db, "AWT-I2", status="blocked")
    status, detail, _specs = _check(db)
    assert status == "UNKNOWN" and "v18: NOTHING APPROVED" in detail and "v7: NOTHING APPROVED" in detail
    # one system with something to judge and judged clean, the other with nothing approved: green, and said
    _sig(db, "AWT-I3", ticket=9009, executor_account="52901228")
    status, detail, _specs = _check(db)
    assert status == "GREEN" and "v18: OK" in detail and "v7: NOTHING APPROVED" in detail


def test_rows_older_than_the_window_are_not_read(db):
    _sig(db, "AWT-J1", age_h=80)
    _dec(db, "AWT-J2", age_h=80)
    assert _check(db)[0] == "UNKNOWN" and _read(db)["v18"]["state"] == "CANNOT MEASURE"


def test_the_check_only_reads_and_reaches_nothing():
    import inspect

    from app.services import engineering

    src = (inspect.getsource(engineering.approved_without_ticket)
           + inspect.getsource(engineering.check_approved_without_ticket))
    for word in ("db.add", "db.delete", ".commit(", "requests", "httpx", "urlopen", "bridge", "dispatch"):
        assert word not in src, word


@pytest.mark.parametrize("case,icon,words", [
    ("none", "⚪", ("v18: CANNOT MEASURE", "v7: CANNOT MEASURE")),
    ("ok", "\U0001f7e2", ("v18: OK", "v7: OK")),
    ("flag", "\U0001f534", ("v18: APPROVED WITHOUT TICKET", "AWT-R2", "v7: CANNOT MEASURE")),
    ("nothing", "⚪", ("v18: NOTHING APPROVED", "v7: NOTHING APPROVED")),
])
def test_the_engineering_page_renders_each_state(db, admin_client, monkeypatch, case, icon, words):
    from app.services import engineering

    if case == "ok":
        _sig(db, "AWT-R1", ticket=9100, executor_account="52901228")
        _dec(db, "AWT-R3", order_id=555100)
    elif case == "flag":
        _sig(db, "AWT-R2")
    elif case == "nothing":
        _sig(db, "AWT-R4", status="rejected")
        _dec(db, "AWT-R5", status="blocked")
    monkeypatch.setitem(engineering.CHECKS, NAME, lambda s: engineering.check_approved_without_ticket(s, now=T))
    out = engineering.run_checks(db, only=NAME)
    html = admin_client.get("/admin/engineering").text
    row = next(tr for tr in html.split("<tr>") if ">%s<" % NAME in tr)
    assert icon in row, (out, row[:500])
    for w in words:
        assert w in row, (w, row[:900])
    if case == "flag":
        assert "approved without ticket" in html.split("open incidents")[1].lower()
