"""trades — 14 linked to a signal of ANOTHER symbol on the box (3 Dec 2026).

attribution-v1 joins by the key the bot side ships (account:ticket, or the position comment) and never reads the
symbol. That stays. But a key that names a signal for another instrument is a wrong key (a reused comment, a
ticket number seen on another account), and the link it would make is refused and written on the signal's
timeline. The comparison is on CANONICAL names (XAUUSD and GOLD are one instrument); a signal stored with a blank
symbol cannot be compared and is not refused.
"""
import pytest

H = {"X-Brain-Secret": "test-brain-secret"}
LOGIN = "52901228"


@pytest.fixture(autouse=True, scope="module")
def _leave_nothing_behind(client):
    """These tests post OPEN trades on the seeded account; pages and journals of later tests count open trades."""
    yield
    from app.database import SessionLocal
    from app.models.trading import Signal, SignalAttribution, SignalEvent, Trade

    db = SessionLocal()
    try:
        db.query(Trade).filter(Trade.ticket.like("LINK-T%")).delete(synchronize_session=False)
        ids = [s.id for s in db.query(Signal).filter(Signal.signal_id.like("LINK-%")).all()]
        if ids:
            db.query(SignalEvent).filter(SignalEvent.signal_id.in_(ids)).delete(synchronize_session=False)
            db.query(Signal).filter(Signal.id.in_(ids)).delete(synchronize_session=False)
        db.query(SignalAttribution).filter(SignalAttribution.signal_id.like("LINK-%")).delete(synchronize_session=False)
        db.commit()
    finally:
        db.close()


def _key(user_client):
    r = user_client.post("/api-access/keys/new", data={"label": "link", "permissions": "write"}, follow_redirects=False)
    return r.text.split("data-new-key>")[1].split("<")[0]


def _signal(client, sid, symbol, **extra):
    r = client.post("/webhooks/brain/signal", headers=H, json={
        "signal_id": sid, "system": "v18", "symbol": symbol, "direction": "BUY", "entry": 100.0, "sl": 99.0,
        "tp1": 103.0, "status": "approved", "council": {"approve": 6, "total": 6}, **extra})
    assert r.status_code == 200, r.text


def _trade(user_client, key, ticket, symbol, **extra):
    r = user_client.post("/api/v1/heartbeat/trade", headers={"Authorization": f"Bearer {key}"},
                         json={"account_login": LOGIN, "ticket": ticket, "symbol": symbol, "direction": "BUY",
                               "lots": 0.1, "entry_price": 100.2, **extra})
    assert r.status_code == 200, r.text


def _state(ticket, sid):
    from app.database import SessionLocal
    from app.models.trading import Signal, SignalEvent, Trade

    db = SessionLocal()
    try:
        t = db.query(Trade).filter_by(ticket=ticket).first()
        s = db.query(Signal).filter_by(signal_id=sid).first()
        refused = [e.detail for e in db.query(SignalEvent).filter_by(signal_id=s.id, stage="attribution_refused").all()]
        return (t.signal_id == s.id), refused
    finally:
        db.close()


def test_a_ticket_mapping_that_names_another_symbols_signal_is_not_linked(client, user_client):
    key = _key(user_client)
    _signal(client, "LINK-SILVER-1", "SILVER", ticket="LINK-T1", executor_account=LOGIN)     # the mapping
    _trade(user_client, key, "LINK-T1", "XAUUSD")                                            # a GOLD position
    linked, refused = _state("LINK-T1", "LINK-SILVER-1")
    assert not linked
    assert len(refused) == 1 and "GOLD" in refused[0] and "SILVER" in refused[0] and "LINK-T1" in refused[0]
    _trade(user_client, key, "LINK-T1", "XAUUSD")                                            # the next beat
    assert len(_state("LINK-T1", "LINK-SILVER-1")[1]) == 1                                   # said once, not per beat


def test_the_mapping_arriving_second_is_refused_the_same_way(client, user_client):
    key = _key(user_client)
    _trade(user_client, key, "LINK-T2", "US100")
    _signal(client, "LINK-GOLD-2", "GOLD", ticket="LINK-T2", executor_account=LOGIN)
    linked, refused = _state("LINK-T2", "LINK-GOLD-2")
    assert not linked and len(refused) == 1


def test_a_report_that_names_a_signal_of_another_symbol_is_not_linked(client, user_client):
    key = _key(user_client)
    _signal(client, "LINK-SILVER-3", "SILVER")
    _trade(user_client, key, "LINK-T3", "GOLD", signal_id="LINK-SILVER-3")
    linked, refused = _state("LINK-T3", "LINK-SILVER-3")
    assert not linked and len(refused) == 1


def test_an_alias_of_the_same_instrument_is_linked_and_a_blank_signal_symbol_is_not_a_refusal(client, user_client):
    key = _key(user_client)
    _signal(client, "LINK-GOLD-4", "XAUUSD", ticket="LINK-T4", executor_account=LOGIN)       # stored as GOLD
    _trade(user_client, key, "LINK-T4", "GOLD")
    assert _state("LINK-T4", "LINK-GOLD-4") == (True, [])
    from app.services.attribution import same_instrument

    assert same_instrument("XAUUSD", "GOLD") and same_instrument("gold", "GOLD") and not same_instrument("GOLD", "SILVER")
    assert same_instrument("GOLD", "") and same_instrument(None, "GOLD")          # nothing to compare: not a refusal
    _signal(client, "LINK-BLANK-5", None, ticket="LINK-T5", executor_account=LOGIN)          # an orphan close: no symbol
    _trade(user_client, key, "LINK-T5", "GOLD")
    assert _state("LINK-T5", "LINK-BLANK-5") == (True, [])
