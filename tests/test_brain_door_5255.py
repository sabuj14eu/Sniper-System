"""v5.255 — brain-door-v1: an EA18 (BSmt5) alert the brain decided is the BRAIN's row; the MT5 EA's own journal line
under the same arm is not; neither is ever read as a TradingView row.

Why: until 5.254 "the brain's row" meant `system == "v18"`. The brain mirrors its decision on an EA18 alert with
`system: "BSmt5"` passed through, which this platform files under the arm `mt5` — so on the day EA18 becomes the
sender every symbol would have read "no brain plan" beside a brain-approved plan. The payload shapes below are
the two real ones: the brain's `platform_mirror.build_platform_payload`, and the EA's journal event pinned by
`test_mt5_label_5146`."""
from datetime import timedelta

from app.database import SessionLocal
from app.models.trading import Signal
from app.models.user import utcnow
from app.services import brain_door as D

H = {"X-Brain-Secret": "test-brain-secret"}
SYM = "BDOORX"


def _mirror(signal_id, status="approved", system="BSmt5", **kw):
    """What the brain's mirror posts for one decision (the keys it always writes)."""
    return {"signal_id": signal_id, "system": system, "symbol": SYM, "direction": "BUY", "entry": 100.0, "sl": 99.0,
            "tp1": 101.5, "tp2": 103.0, "rr": 1.5, "grade": "A", "tf": "15", "status": status,
            "council": {"approve": 4, "reject": 2}, "executor_account": "52901228", "ticket": None,
            "pine_signal_id": signal_id, "pine_ver": "mt5-sensor-1.0", "rejected_by": None, **kw}


def _ea_event(signal_id, **kw):
    """What the twin EA posts for itself (OPEN_ITEMS 2026-10-14 17:10Z)."""
    return {"signal_id": signal_id, "system": "BS-MT5", "kind": "event", "event": "fired", "pine_ver": "18.12",
            "signal": "SMART_SCALP", "direction": "SELL", "symbol": SYM, "tf": "15", "entry": 100.0, "sl": 101.0,
            "tp": 98.0, "grade": "A", "status": "pending", **kw}


def _age(signal_id, minutes):
    db = SessionLocal()
    try:
        row = db.query(Signal).filter_by(signal_id=signal_id).one()
        row.created_at = utcnow() - timedelta(minutes=minutes)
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


def test_the_door_is_read_from_the_row_never_from_the_arm_alone():
    assert D.door("v18", {"system": "BSv18"}) == D.BRAIN
    assert D.door("v18", None) == D.BRAIN                                   # unchanged: a v18 row is the brain's mirror
    assert D.door("mt5", _mirror("x")) == D.BRAIN
    assert D.door("mt5", _ea_event("x")) == D.SELF_POSTED
    assert D.door("mt5", {"system": "BS-MT5", "signal_id": "x"}) == D.SELF_POSTED   # the twin EA's own label
    # neither shape: not called the brain's, not called the EA's
    assert D.door("mt5", {"system": "BSmt5", "signal_id": "x"}) == D.UNKNOWN
    assert D.door("mt5", None) == D.UNKNOWN and D.door("mt5", "text") == D.UNKNOWN
    # one mirror key is not two: a council dict without the executor's account key is not the mirror's shape
    assert D.door("mt5", {"system": "BSmt5", "council": {}}) == D.UNKNOWN
    # an event stays an event even if someone copies a mirror key onto it
    assert D.door("mt5", {**_mirror("x"), "kind": "event"}) == D.SELF_POSTED
    for other in ("v7", "NQ-EA", "", None):
        assert D.door(other, _mirror("x")) == D.OTHER_SENDER


def test_an_ea18_plan_the_brain_approved_is_the_plan_and_names_its_sender(client):
    """The failing case of 5.254: a brain-approved EA18 row is the newest brain row, and the planner must read it
    (it read `v18` only and would have answered from nothing)."""
    from app.routers.planner import build_plan
    from app.services.brain_view import _plan, sender_name

    _wipe()
    try:
        assert client.post("/webhooks/brain/signal", headers=H, json=_mirror("BD-EA18-1")).status_code == 200
        db = SessionLocal()
        try:
            row = db.query(Signal).filter_by(signal_id="BD-EA18-1").one()
            assert row.system == "mt5" and row.raw_payload["system"] == "BSmt5"       # arm normalised, label verbatim
            p = build_plan(db, SYM, utcnow())
            assert p["signal"] is not None and p["signal"].signal_id == "BD-EA18-1"
            assert p["signal_rule"] == "brain-rows-only-v2"
            assert "EA18" in p["plan_sender"] and "decided by the brain" in p["plan_sender"]
            assert "not a TradingView alert" in p["plan_sender"]
            bv = _plan(db, SYM)
            assert bv["signal_id"] == "BD-EA18-1" and "EA18" in bv["sender"] and bv["system"] == "mt5"
            assert "TradingView" not in sender_name("mt5", "BD-EA18-1", row.raw_payload).split("—")[0]
        finally:
            db.close()
    finally:
        _wipe()


def test_the_eas_own_journal_line_never_becomes_the_brains_plan(client):
    """The other half, and the reason the arm alone cannot decide: the EA's journal line is newer, and it is still
    another sender's row — beside the brain's plan, never in its place."""
    from app.routers.planner import build_plan
    from app.services.brain_view import _other_plans, _plan

    _wipe()
    try:
        assert client.post("/webhooks/brain/signal", headers=H, json=_mirror("BD-EA18-2")).status_code == 200
        assert client.post("/webhooks/brain/signal", headers=H, json=_ea_event("BD-JOURNAL-2")).status_code == 200
        _age("BD-EA18-2", 30)                                                   # the journal line is the newest row
        db = SessionLocal()
        try:
            p = build_plan(db, SYM, utcnow())
            assert p["signal"].signal_id == "BD-EA18-2", "the EA's own line hid the brain's plan"
            assert p["other_sender_newest"]["system"] == "mt5" and p["other_sender_newest"]["status"] == "pending"
            assert _plan(db, SYM)["signal_id"] == "BD-EA18-2"
            others = {r["signal_id"]: r for r in _other_plans(db, SYM)["rows"]}
            assert "BD-JOURNAL-2" in others and "BD-EA18-2" not in others
            assert "not decided by the brain" in others["BD-JOURNAL-2"]["sender"]
        finally:
            db.close()
    finally:
        _wipe()


def test_with_only_the_eas_journal_there_is_no_brain_plan(client):
    from app.routers.planner import build_plan
    from app.services.brain_view import _plan

    _wipe()
    try:
        assert client.post("/webhooks/brain/signal", headers=H, json=_ea_event("BD-JOURNAL-3")).status_code == 200
        db = SessionLocal()
        try:
            p = build_plan(db, SYM, utcnow())
            assert p["signal"] is None and p["plan_sender"] is None
            assert p["other_sender_newest"]["system"] == "mt5"
            assert _plan(db, SYM)["state"] == "NEVER_POSTED"
        finally:
            db.close()
    finally:
        _wipe()


def test_a_newer_tradingview_row_still_wins_and_the_two_senders_are_named_apart(client):
    """Two calculators, one brain: the newest brain row is the plan whoever sent the alert, and the name on it says
    which calculator — the populations are never merged (`Signal.system` stays `v18` and `mt5`)."""
    from app.routers.planner import build_plan

    _wipe()
    try:
        assert client.post("/webhooks/brain/signal", headers=H, json=_mirror("BD-EA18-4")).status_code == 200
        assert client.post("/webhooks/brain/signal", headers=H,
                           json=_mirror("BD-PINE-4", system="BSv18", pine_ver="18.13.1")).status_code == 200
        _age("BD-EA18-4", 45)
        db = SessionLocal()
        try:
            p = build_plan(db, SYM, utcnow())
            assert p["signal"].signal_id == "BD-PINE-4" and p["plan_sender"].startswith("Pine v18 alert")
            by_arm = dict(db.query(Signal.signal_id, Signal.system).filter(Signal.symbol == SYM).all())
            assert by_arm == {"BD-EA18-4": "mt5", "BD-PINE-4": "v18"}
        finally:
            db.close()
    finally:
        _wipe()


def test_the_radars_decision_column_is_the_brains_row_and_names_the_sender(client):
    from app.routers.workspace import latest_signals_by_symbol
    from app.services.brain_view import sender_tag

    _wipe()
    try:
        assert client.post("/webhooks/brain/signal", headers=H, json=_mirror("BD-EA18-5")).status_code == 200
        assert client.post("/webhooks/brain/signal", headers=H, json=_ea_event("BD-JOURNAL-5")).status_code == 200
        assert client.post("/webhooks/brain/signal", headers=H,
                           json={"signal_id": "BD-NQ-5", "system": "NQ-EA", "symbol": SYM, "direction": "SELL",
                                 "entry": 100.0, "sl": 101.0, "tp1": 98.0, "status": "pending"}).status_code == 200
        _age("BD-EA18-5", 20)
        db = SessionLocal()
        try:
            got = latest_signals_by_symbol(db, [SYM])
            assert got[SYM].signal_id == "BD-EA18-5", "another sender's newer row stood in the Brain Truth column"
            assert sender_tag(got[SYM].system, got[SYM].signal_id, got[SYM].raw_payload) == "EA18 on MT5 (BSmt5)"
            assert sender_tag("v18", "PB-1") == "TradingView Pine v18" and sender_tag("v18", "SC-1") == "session caller"
        finally:
            db.close()
    finally:
        _wipe()


def test_the_feed_names_the_door_from_the_row():
    from app.models.trading import DecisionEvent
    from app.routers.feed import card

    now = utcnow()
    brain = card(DecisionEvent(system="mt5", symbol=SYM, status="approved", raw_payload=_mirror("f1"), created_at=now), now)
    own = card(DecisionEvent(system="mt5", symbol=SYM, status="pending", raw_payload=_ea_event("f2"), created_at=now), now)
    odd = card(DecisionEvent(system="mt5", symbol=SYM, status="pending", raw_payload={"system": "BSmt5"}, created_at=now), now)
    assert brain["door"] == "brain" and "decided by the brain" in brain["door_words"]
    assert own["door"] == "no door" and "straight to the platform" in own["door_words"]
    assert odd["door"] == "UNKNOWN"


def test_the_api_hands_out_the_brains_signals_whoever_sent_the_alert(client, user_client):
    """The Terminal reads the brain's signals with `?system=v18`. On the day EA18 is the sender that answer goes
    silent while the brain keeps deciding. `door=brain` is the question it means; `system=` is unchanged."""
    r = user_client.post("/api-access/keys/new", data={"label": "brain-door-5255", "permissions": ""},
                         follow_redirects=False)
    api = {"Authorization": f"Bearer {r.text.split('data-new-key>')[1].split('<')[0]}"}
    _wipe()
    try:
        for body in (_mirror("BD-API-EA18"), _mirror("BD-API-PINE", system="BSv18", pine_ver="18.13.1"),
                     _mirror("SC-BD-API", system="BSv18"), _ea_event("BD-API-JOURNAL"),
                     {"signal_id": "BD-API-ODD", "system": "BSmt5", "symbol": SYM, "direction": "BUY", "entry": 1.0,
                      "sl": 0.9, "tp1": 1.1, "status": "pending"},
                     {"signal_id": "BD-API-NQ", "system": "NQ-EA", "symbol": SYM, "direction": "SELL", "entry": 1.0,
                      "sl": 1.1, "tp1": 0.9, "status": "pending"}):
            assert client.post("/webhooks/brain/signal", headers=H, json=body).status_code == 200

        def ids(query):
            got = user_client.get(f"/api/v1/signals?limit=200{query}", headers=api)
            assert got.status_code == 200, got.text
            return {s["signal_id"]: s for s in got.json() if s["symbol"] == SYM}, got.headers.get("X-Door-Scan")

        brain, scan = ids("&door=brain")
        assert set(brain) == {"BD-API-EA18", "BD-API-PINE", "SC-BD-API"} and scan == "complete"
        assert brain["BD-API-EA18"]["sender"] == "EA18 on MT5 (BSmt5)" and brain["BD-API-EA18"]["system"] == "mt5"
        assert brain["BD-API-EA18"]["sender_label"] == "BSmt5" and brain["BD-API-EA18"]["door"] == "BRAIN"
        assert brain["BD-API-PINE"]["sender"] == "TradingView Pine v18" and brain["BD-API-PINE"]["system"] == "v18"
        assert brain["SC-BD-API"]["sender"] == "session caller"
        assert all(s["door_rule"] == "brain-door-v1" for s in brain.values())
        assert set(ids("&door=self_posted")[0]) == {"BD-API-JOURNAL"}
        assert set(ids("&door=unknown")[0]) == {"BD-API-ODD"}
        assert set(ids("&door=other_sender")[0]) == {"BD-API-NQ"}
        assert set(ids("&door=brain&system=mt5")[0]) == {"BD-API-EA18"}          # the two filters compose
        # unchanged: `system=v18` is still the arm, and no filter still returns every sender with the new keys
        assert set(ids("&system=v18")[0]) == {"BD-API-PINE", "SC-BD-API"}
        every, scan = ids("")
        assert len(every) == 6 and scan is None
        assert {s["door"] for s in every.values()} == {"BRAIN", "SELF_POSTED", "UNKNOWN", "OTHER_SENDER"}
        assert user_client.get("/api/v1/signals?door=council", headers=api).status_code == 400
        assert user_client.get("/api/v1/signals?door=brain&limit=0", headers=api).json() == []
    finally:
        _wipe()


def test_the_snapshot_and_the_desk_api_name_the_plans_sender(client, user_client):
    """The Terminal recalculates nothing: it can print whose alert the plan is only if the payload says so."""
    from app.services.decision_snapshot import build_decision_snapshot

    r = user_client.post("/api-access/keys/new", data={"label": "brain-door-5255-desk", "permissions": ""},
                         follow_redirects=False)
    api = {"Authorization": f"Bearer {r.text.split('data-new-key>')[1].split('<')[0]}"}
    _wipe()
    try:
        db = SessionLocal()
        try:
            none = build_decision_snapshot(db, SYM, utcnow())["decision"]
            assert none["signal_rule"] == "brain-rows-only-v2" and none["plan_sender"] is None
        finally:
            db.close()
        assert client.post("/webhooks/brain/signal", headers=H, json=_mirror("BD-SNAP-EA18")).status_code == 200
        db = SessionLocal()
        try:
            assert "EA18" in build_decision_snapshot(db, SYM, utcnow())["decision"]["plan_sender"]
        finally:
            db.close()
        snap = user_client.get(f"/api/v1/market/snapshot?symbol={SYM}", headers=api).json()
        assert "EA18" in snap["snapshot"]["decision"]["plan_sender"], snap["snapshot"]["decision"]
        desk = user_client.get(f"/api/v1/market/desk?symbol={SYM}", headers=api).json()
        assert "EA18" in desk["desk"]["plan"]["plan_sender"] and desk["desk"]["plan"]["signal_rule"] == "brain-rows-only-v2"
    finally:
        _wipe()


def test_the_radars_batch_read_is_the_per_symbol_read(client):
    """`newest_brain_signals` exists for speed only. It must name the same row as `newest_brain_signal` for every
    shape a symbol can have: Pine newest, EA18 newest, only the EA's journal, only another sender, nothing."""
    cases = {"BDB-PINE": [_mirror("BDB-1", system="BSv18"), _mirror("BDB-2")],          # Pine row newest (aged below)
             "BDB-EA18": [_mirror("BDB-3", system="BSv18"), _mirror("BDB-4")],          # EA18 row newest
             "BDB-JRNL": [_ea_event("BDB-5")],
             "BDB-NQ": [{"signal_id": "BDB-6", "system": "NQ-EA", "direction": "SELL", "entry": 1.0, "sl": 1.1,
                         "tp1": 0.9, "status": "pending"}],
             "BDB-JRNL-ON-TOP": [_mirror("BDB-7", system="BSv18"), _ea_event("BDB-8")]}
    syms = list(cases) + ["BDB-NOTHING"]

    def wipe():
        db = SessionLocal()
        try:
            db.query(Signal).filter(Signal.symbol.in_(syms)).delete(synchronize_session=False)
            db.commit()
        finally:
            db.close()

    wipe()
    try:
        for sym, bodies in cases.items():
            for body in bodies:
                assert client.post("/webhooks/brain/signal", headers=H, json={**body, "symbol": sym}).status_code == 200
        _age("BDB-2", 60), _age("BDB-3", 60), _age("BDB-7", 60)
        db = SessionLocal()
        try:
            batch = D.newest_brain_signals(db, syms + ["BDB-PINE", "", None])            # repeats and blanks are dropped
            single = {s: D.newest_brain_signal(db, s) for s in syms}
            assert {s: r.signal_id for s, r in batch.items()} == {s: r.signal_id for s, r in single.items() if r}
            assert {s: r.signal_id for s, r in batch.items()} == {"BDB-PINE": "BDB-1", "BDB-EA18": "BDB-4",
                                                                  "BDB-JRNL-ON-TOP": "BDB-7"}
            assert D.newest_brain_signals(db, []) == {}
        finally:
            db.close()
    finally:
        wipe()
