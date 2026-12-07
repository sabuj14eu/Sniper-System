"""v5.258 — the trades joined to a signal of another instrument are corrected ON THE OWNER'S WORD, and only so.

Why: `trade_links` on /admin/engineering has been RED since it was built — three trades on the box (tickets
1970266786, 1968376617, 1982513719) sit on a row that prints another instrument, joined on a shared id before
v5.257. Shyam's word on 6 Dec 2026: correct them. What these tests hold:
  * `plan` reads and changes nothing; `apply` needs the digest of the plan that was read and refuses any other;
  * a trade whose own instrument has a row under the same sender's id is RE-POINTED there, and nowhere else;
  * a trade whose own instrument has NO row is UNLINKED (no signal is the truth; another instrument's row is not),
    the bot's mapping is kept, and the day its own row exists the ordinary heartbeat joins it there by itself;
  * every change is on the timeline of the row it leaves (and joins) and in the audit log with its actor."""
import pytest

from app.database import SessionLocal
from app.models.trading import Signal, SignalAttribution, SignalEvent, Trade
from app.models.user import AuditLog
from app.services import trade_link_repair as R
from tests.test_identity_5257 import LOGIN, _key, _linked_row, _post, _trade, wipe

H = {"X-Brain-Secret": "test-brain-secret"}
MINE = ("TLR-SELL-%",)
TICKETS = "19958%"


@pytest.fixture(scope="module", autouse=True)
def _leave_nothing_behind(client):
    yield
    wipe(MINE, TICKETS)
    db = SessionLocal()
    try:
        db.query(AuditLog).filter(AuditLog.action == "trade_link_repair").delete(synchronize_session=False)
        db.commit()
    finally:
        db.close()


def _force_join(ticket, row_key):
    """The state the box is in: a link made before the guard and before identity-v1 existed."""
    db = SessionLocal()
    try:
        t = db.query(Trade).filter_by(ticket=ticket).one()
        t.signal_id = db.query(Signal).filter_by(signal_id=row_key).one().id
        db.commit()
    finally:
        db.close()


def _mine(p):
    return [i for i in p["items"] if i["ticket"].startswith("19958")]


def _plan():
    db = SessionLocal()
    try:
        return R.plan(db)
    finally:
        db.close()


def _events(row_key, stage):
    db = SessionLocal()
    try:
        row = db.query(Signal).filter_by(signal_id=row_key).one()
        return [e.detail for e in db.query(SignalEvent).filter_by(signal_id=row.id, stage=stage).all()]
    finally:
        db.close()


def test_a_trade_with_no_row_of_its_own_is_unlinked_and_joins_by_itself_when_its_row_exists(client, user_client):
    key, sid, ticket = _key(user_client), "TLR-SELL-20260928071500", "1995800001"
    _post(client, sid, "TLBTC")                                    # the BTC signal is born ...
    db = SessionLocal()
    try:                                                           # ... and overwritten in place by ETH, as before 5.257
        db.query(Signal).filter_by(signal_id=sid).one().symbol = "TLETH"
        db.commit()
    finally:
        db.close()
    r = client.post("/webhooks/brain/decision", headers=H, json={      # the brain's mapping: this ticket is that id
        "system": "v18", "signal_id": sid, "symbol": "TLBTC", "status": "executed", "ticket": ticket, "executor_account": LOGIN})
    assert r.status_code == 200, r.text
    _trade(user_client, key, ticket, "TLBTC")
    assert _linked_row(ticket) is None                             # today's guard refuses the wrong join ...
    _force_join(ticket, sid)                                       # ... the box's three were made before it existed

    p = _plan()
    (item,) = _mine(p)
    assert item["action"] == R.UNLINK and item["to_key"] is None and item["from_key"] == sid and item["from_symbol"] == "TLETH"
    assert item["stored"]["door_posts_for_the_trades_instrument"] == 1 and item["stored"]["decision_rows_for_the_trades_instrument"] >= 1
    assert _linked_row(ticket) == sid                              # a plan changes nothing
    text = R.as_text(p)
    assert "PLAN: UNLINK" in text and f"plan digest: {p['digest']}" in text and "a TLBTC trade" in text and "prints TLETH" in text

    db = SessionLocal()
    try:
        refused = R.apply(db, "not-the-plan", "shyam (test)")
        assert refused["done"] == 0 and "nothing was changed" in refused["refused"]
        assert _linked_row(ticket) == sid
        done = R.apply(db, p["digest"], "shyam (test)")
        assert done["done"] >= 1 and done["refused"] == "" and not _mine(done["after"])
        audit = db.query(AuditLog).filter(AuditLog.action == "trade_link_repair", AuditLog.detail.like(f"%{ticket}%")).one()
        assert audit.actor == "shyam (test)" and "UNLINK" in audit.detail and "no signal" in audit.detail
        assert db.query(SignalAttribution).filter_by(key=f"{LOGIN}:{ticket}").one().signal_id == sid      # the mapping is kept
    finally:
        db.close()
    assert _linked_row(ticket) is None
    # by ticket: under SQLite a deleted signal's number is handed out again, so another module's stale link can sit
    # on this row too (and is corrected with it); PostgreSQL never reuses a number
    (why,) = [d for d in _events(sid, "attribution_removed") if ticket in d]
    assert ticket in why and "TLBTC" in why and "prints TLETH" in why and "by shyam (test)" in why and "mapping is kept" in why

    _trade(user_client, key, ticket, "TLBTC")                      # the next heartbeat does not put the wrong join back
    assert _linked_row(ticket) is None
    _post(client, sid, "TLBTC")                                    # the day BTC's own row exists (identity-v1 gives it one) ...
    _trade(user_client, key, ticket, "TLBTC")
    assert _linked_row(ticket) == f"{sid}~v18~TLBTC"               # ... the ordinary rule joins it there, no second repair


def test_a_trade_whose_own_row_exists_under_the_same_id_is_re_pointed_there_and_only_there(client, user_client):
    key, sid, ticket = _key(user_client), "TLR-SELL-20261002103000", "1995800002"
    _post(client, sid, "TLBTC")
    _post(client, sid, "TLETH")                                    # identity-v1: its own row, `<id>~v18~TLETH`
    _post(client, "TLR-SELL-20261002999999", "TLETH")              # another id for the same instrument: never a target
    _trade(user_client, key, ticket, "TLETH")
    _force_join(ticket, sid)
    p = _plan()
    (item,) = _mine(p)
    assert item["action"] == R.REPOINT and item["to_key"] == f"{sid}~v18~TLETH" and len(item["rows_of_the_id"]) == 2
    db = SessionLocal()
    try:
        assert R.apply(db, p["digest"], "shyam (test)")["done"] >= 1
        assert R.apply(db, p["digest"], "shyam (test)")["done"] == 0        # asked twice: nothing left to do
    finally:
        db.close()
    assert _linked_row(ticket) == f"{sid}~v18~TLETH"
    (left,) = [d for d in _events(sid, "attribution_moved") if ticket in d]
    (joined,) = [d for d in _events(f"{sid}~v18~TLETH", "attributed") if "moved here" in d and ticket in d]
    assert ticket in left and f"{sid}~v18~TLETH" in left and ticket in joined and "prints TLBTC" in joined


def test_the_board_goes_green_on_these_and_the_command_reads_unless_told_and_named(client, user_client, capsys):
    from app.services.control_checks import check_trade_links
    from scripts import repair_trade_links as cli

    key, sid, ticket = _key(user_client), "TLR-SELL-20261003110000", "1995800003"
    _post(client, sid, "TLSILVER")
    _trade(user_client, key, ticket, "TLBTC")
    _force_join(ticket, sid)
    db = SessionLocal()
    try:
        status, detail, _ = check_trade_links(db)
        assert status == "RED" and ticket in detail
    finally:
        db.close()
    assert cli.main([]) == 0
    out = capsys.readouterr().out
    assert "READ-ONLY: nothing was changed." in out and ticket in out and "--apply" in out and _linked_row(ticket) == sid
    digest = out.split("plan digest: ")[1].split()[0]
    assert cli.main(["--apply", digest]) == 2 and "needs the plan digest and --actor" in capsys.readouterr().out
    assert cli.main(["--apply", "0000000000", "--actor", "shyam"]) == 2 and "REFUSED" in capsys.readouterr().out
    assert _linked_row(ticket) == sid
    assert cli.main(["--apply", digest, "--actor", "shyam"]) == 0
    out = capsys.readouterr().out
    assert "DONE:" in out and "nothing to do" in out and _linked_row(ticket) is None
    db = SessionLocal()
    try:
        status, detail, _ = check_trade_links(db)
        assert ticket not in detail and (status == "GREEN" or "19958" not in detail)
        a = db.query(AuditLog).filter(AuditLog.action == "trade_link_repair", AuditLog.detail.like(f"%{ticket}%")).one()
        assert a.actor.startswith("shyam (owner's word")
    finally:
        db.close()
