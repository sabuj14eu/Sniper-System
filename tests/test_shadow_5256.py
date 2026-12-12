"""v5.256 — shadow-v1: an alert the brain only WITNESSED is not the brain's newest decision and not a rejection.

Why: the brain can take a sender's alerts in SHADOW (bot window, 6 Dec 2026: `SHADOW_SYSTEMS`) — journaled,
mirrored here, refused before the council and before any dispatch, `decision_path: "gate:ShadowGate"`,
`rejected_by: "ShadowGate"`. EA18 will send that way beside TradingView. The mirrored row passes brain-door-v1
(door BRAIN, status rejected), so without this rule the witness of an EA18 alert, arriving seconds after the Pine
alert of the same bar, would stand as "the brain's newest row" and hide the APPROVED Pine plan — the 5.254
masking again — and every count of rejections would take it as a refusal on merit."""
from datetime import timedelta

from app.database import SessionLocal
from app.models.trading import Signal
from app.models.user import utcnow
from app.services import brain_door as D

H = {"X-Brain-Secret": "test-brain-secret"}
SYM = "SHADOWX"


def _mirror(signal_id, status="approved", system="BSv18", **kw):
    return {"signal_id": signal_id, "system": system, "symbol": SYM, "direction": "BUY", "entry": 100.0, "sl": 99.0,
            "tp1": 101.5, "tp2": 103.0, "rr": 1.5, "grade": "A", "tf": "15", "status": status,
            "council": {"approve": 4, "total": 6}, "executor_account": "52901228", "ticket": None,
            "pine_signal_id": signal_id, "rejected_by": None, **kw}


def _witness(signal_id, system="BSmt5", **kw):
    """The mirror row of an alert the brain took in shadow, as the bot window described it."""
    return _mirror(signal_id, status="rejected", system=system, council={"approve": 0, "total": 0},
                   rejected_by="ShadowGate", decision_path="gate:ShadowGate", **kw)


def _post(client, body, age_min=0):
    assert client.post("/webhooks/brain/signal", headers=H, json=body).status_code == 200
    if age_min:
        db = SessionLocal()
        try:
            row = db.query(Signal).filter_by(signal_id=body["signal_id"]).one()
            row.created_at = utcnow() - timedelta(minutes=age_min)
            db.commit()
        finally:
            db.close()


def _wipe():
    db = SessionLocal()
    try:
        db.query(Signal).filter(Signal.symbol == SYM).delete()
        db.commit()
    finally:
        db.close()


def test_the_path_is_the_brains_word_verbatim_and_never_guessed():
    assert D.decision_path({"decision_path": "grade_path"}) == "grade_path"
    assert D.decision_path({"decision_path": " gate:NewsGate "}) == "gate:NewsGate"
    # no key, an empty word, or a shape that is not a word: None — never read off the council object
    for rp in ({}, None, "text", {"decision_path": ""}, {"decision_path": None}, {"decision_path": {"a": 1}},
               {"council": {"approve": 0, "total": 0}}):
        assert D.decision_path(rp) is None
    assert D.is_shadow({"decision_path": "gate:ShadowGate"})
    assert D.is_shadow({"decision_path": "GATE:shadowgate"})                 # compared lower-case
    # a shadow SYMBOL row (NVDA since 2 Sep) carries rejected_by ShadowGate too, and WAS judged: its path is the
    # council's or the grade path's, or absent on older rows. It is an ordinary brain row, never a witness.
    for rp in ({"rejected_by": "ShadowGate", "decision_path": "council"},
               {"rejected_by": "ShadowGate", "decision_path": "grade_path"}, {"rejected_by": "ShadowGate"}):
        assert not D.is_shadow(rp)
    # an ordinary refusal is not a witness: another gate, the council, or no word at all
    for rp in ({"decision_path": "gate:NewsGate", "rejected_by": "NewsGate"}, {"decision_path": "council"},
               {"rejected_by": None}, {}, None, {"council": {"approve": 0, "total": 0}}):
        assert not D.is_shadow(rp)
    # the door does not change: the row did pass the brain's door
    assert D.door("mt5", _witness("x")) == D.BRAIN


def test_a_shadow_witness_never_hides_the_plan_beneath_it(client):
    """The failing case: Pine alert approved, then EA18's alert of the same bar witnessed in shadow. The plan is
    the Pine row for the planner, the brain view and the Radar's batch read."""
    from app.routers.planner import build_plan
    from app.services.brain_view import _plan

    _wipe()
    try:
        _post(client, _mirror("SH-PINE-1"), age_min=5)
        _post(client, _witness("SH-EA18-1"))
        db = SessionLocal()
        try:
            assert db.query(Signal).filter_by(signal_id="SH-EA18-1").one().system == "mt5"
            assert D.newest_brain_signal(db, SYM).signal_id == "SH-PINE-1"
            assert D.newest_brain_signals(db, [SYM])[SYM].signal_id == "SH-PINE-1"
            p = build_plan(db, SYM, utcnow())
            assert p["signal"].signal_id == "SH-PINE-1" and p["signal"].status == "approved"
            assert _plan(db, SYM)["signal_id"] == "SH-PINE-1"
        finally:
            db.close()
        # a REAL decision on an EA18 alert, newer still, is the brain's newest row again (5.255 unchanged)
        _post(client, _mirror("SH-EA18-REAL", system="BSmt5"))
        db = SessionLocal()
        try:
            assert D.newest_brain_signal(db, SYM).signal_id == "SH-EA18-REAL"
            assert D.newest_brain_signals(db, [SYM])[SYM].signal_id == "SH-EA18-REAL"
        finally:
            db.close()
    finally:
        _wipe()


def test_a_witness_under_the_v18_arm_is_stepped_over_too_and_alone_it_is_no_plan(client):
    """Any sender can be named in the brain's shadow list, TradingView included: the rule reads the row, not the arm."""
    _wipe()
    try:
        _post(client, _witness("SH-ONLY-MT5"))
        db = SessionLocal()
        try:
            assert D.newest_brain_signal(db, SYM) is None and SYM not in D.newest_brain_signals(db, [SYM])
        finally:
            db.close()
        _post(client, _mirror("SH-PINE-OLD", status="rejected", decision_path="council"), age_min=30)
        _post(client, _witness("SH-PINE-WIT", system="BSv18"), age_min=10)
        db = SessionLocal()
        try:
            assert db.query(Signal).filter_by(signal_id="SH-PINE-WIT").one().system == "v18"
            assert D.newest_brain_signal(db, SYM).signal_id == "SH-PINE-OLD"
            assert D.newest_brain_signals(db, [SYM])[SYM].signal_id == "SH-PINE-OLD"
        finally:
            db.close()
    finally:
        _wipe()


def test_a_judged_shadow_symbol_row_is_still_the_brains_newest_row(client):
    """NVDA's shape: judged by the council, not dispatched, `rejected_by: ShadowGate`. It is the brain's verdict
    on that symbol and must not be stepped over or called a witness."""
    _wipe()
    try:
        _post(client, _mirror("SH-SYM-OLD"), age_min=20)
        _post(client, _mirror("SH-SYM-NVDA", status="rejected", rejected_by="ShadowGate", decision_path="council",
                              reason="SHADOW NVDA: council verdict APPROVE"))
        db = SessionLocal()
        try:
            row = D.newest_brain_signal(db, SYM)
            assert row.signal_id == "SH-SYM-NVDA" and not D.is_shadow(row.raw_payload)
            assert D.newest_brain_signals(db, [SYM])[SYM].signal_id == "SH-SYM-NVDA"
        finally:
            db.close()
    finally:
        _wipe()


def test_the_api_carries_the_path_and_marks_the_witness(client, user_client):
    r = user_client.post("/api-access/keys/new", data={"label": "shadow-5256", "permissions": ""},
                         follow_redirects=False)
    api = {"Authorization": f"Bearer {r.text.split('data-new-key>')[1].split('<')[0]}"}
    _wipe()
    try:
        _post(client, _mirror("SH-API-OLD"))                                          # a row older than the key
        _post(client, _mirror("SH-API-GRADE", decision_path="grade_path"))
        _post(client, _witness("SH-API-WIT"))
        got = user_client.get("/api/v1/signals?door=brain&limit=200", headers=api)
        assert got.status_code == 200, got.text
        rows = {s["signal_id"]: s for s in got.json() if s["symbol"] == SYM}
        assert set(rows) == {"SH-API-OLD", "SH-API-GRADE", "SH-API-WIT"}              # the witness is still served…
        assert rows["SH-API-OLD"]["decision_path"] is None and rows["SH-API-OLD"]["shadow"] is False
        assert rows["SH-API-GRADE"]["decision_path"] == "grade_path" and rows["SH-API-GRADE"]["shadow"] is False
        wit = rows["SH-API-WIT"]                                                      # …and says what it is
        assert wit["shadow"] is True and wit["decision_path"] == "gate:ShadowGate" and wit["status"] == "rejected"
        assert wit["door"] == "BRAIN" and wit["sender"] == "EA18 on MT5 (BSmt5) · shadow witness"
        assert all(s["shadow_rule"] == "shadow-v1" for s in rows.values())
    finally:
        _wipe()


def test_the_feed_prints_the_path_and_the_witness_and_stops_saying_council_for_every_brain_row():
    from app.models.trading import DecisionEvent
    from app.routers.feed import DOOR_WORDS, card

    now = utcnow()
    mk = lambda system, status, rp: card(DecisionEvent(system=system, symbol=SYM, status=status, raw_payload=rp,
                                                       created_at=now), now)
    grade = mk("v18", "approved", _mirror("f1", decision_path="grade_path"))
    old = mk("v18", "approved", _mirror("f2"))
    wit = mk("mt5", "rejected", _witness("f3"))
    assert grade["door"] == "council" and grade["decision_path"] == "grade_path" and not grade["shadow"]
    assert "six-agent" not in DOOR_WORDS["council"] and "decided by the brain" in grade["door_words"]
    assert old["decision_path"] is None and not old["shadow"]
    assert wit["door"] == "brain" and wit["shadow"] and "not a refusal on merit" in wit["shadow_words"]
    # the brain's closed-trade row is always `system: v18`; the sender's own word, when sent, is the sensor
    close = mk("v18", "executed", {"kind": "executor_outcome", "system": "v18", "sender_system": "BSmt5", "signal_id": "f4"})
    assert close["sensor"] == "BSmt5" and "BSmt5" in close["sensor_words"]


def test_the_feed_page_renders_the_two_new_lines(client, user_client):
    from app.models.trading import DecisionEvent

    db = SessionLocal()
    try:
        db.add(DecisionEvent(system="mt5", symbol=SYM, status="rejected", signal_ref="SH-FEED-WIT",
                             raw_payload=_witness("SH-FEED-WIT")))
        db.add(DecisionEvent(system="v18", symbol=SYM, status="approved", signal_ref="SH-FEED-GRADE",
                             raw_payload=_mirror("SH-FEED-GRADE", decision_path="grade_path")))
        db.commit()
        b = user_client.get(f"/feed?symbol={SYM}").text
        assert "SHADOW WITNESS" in b and "not a refusal on merit" in b
        assert "Decided by:" in b and "grade_path" in b and "gate:ShadowGate" in b
    finally:
        db.query(DecisionEvent).filter(DecisionEvent.symbol == SYM).delete()
        db.commit()
        db.close()


def test_the_sender_cards_count_the_witnesses_apart(client):
    from app.services.signal_senders import compute, shadow_count

    _wipe()
    try:
        db = SessionLocal()
        try:
            before = {arm: shadow_count(db, arm) for arm in ("v18", "mt5")}
        finally:
            db.close()
        _post(client, _witness("SH-CARD-1"))
        _post(client, _witness("SH-CARD-2"))
        _post(client, _mirror("SH-CARD-REAL", status="rejected", system="BSmt5", decision_path="council"))
        _post(client, _witness("SH-CARD-PINE", system="BSv18"))
        db = SessionLocal()
        try:
            assert shadow_count(db, "mt5") == before["mt5"] + 2 and shadow_count(db, "v18") == before["v18"] + 1
            cards = {c["id"]: c for c in compute(db)["cards"]}
            assert cards["S2"]["shadow"] == before["mt5"] + 2 and cards["S1"]["shadow"] == before["v18"] + 1
        finally:
            db.close()
    finally:
        _wipe()


def test_the_hit_check_keeps_witnesses_out_of_the_rejected_cells():
    import inspect

    from scripts import signal_hit_check as H

    src = inspect.getsource(H)
    assert src.count('r["status"] == "rejected" and not r.get("shadow")') == 2 and src.count('"shadow witness"') == 2
    assert '"shadow": _is_shadow(sig.raw_payload)' in src
