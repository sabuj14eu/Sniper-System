"""v5.17 — five faults Shyam read off a live ETH desk at 22:21 UTC.

Two of them he stated as laws:
  1. every freshness age derives from the same snapshot/bar timestamp;
  2. every distance/ATR calculation uses the displayed reference price,
     and if a lane is deliberately frozen, it displays the frozen price.

The other three were the desk arguing with itself: PASSED beside "not
reachable", ACTIVE beside a breached level, and an outlook quoting an
old price with nothing saying it was old.
"""
import time
from datetime import datetime, timedelta, timezone

H = {"X-Brain-Secret": "test-brain-secret"}


def _utc(**kw):
    return datetime.now(timezone.utc) + timedelta(**kw)


def _post(client, symbol, tf, bars, last_close_min_ago, base=100.0, step_pct=0.0):
    secs = {"15m": 900, "1h": 3600, "4h": 14400, "1d": 86400}[tf]
    end = int(time.time()) - last_close_min_ago * 60
    candles, px = [], base
    for i in range(bars):
        nxt = px * (1 + step_pct)
        candles.append({"ts": end - (bars - i) * secs, "o": px,
                        "h": max(px, nxt) * 1.002, "l": min(px, nxt) * 0.998,
                        "c": nxt, "v": 100})
        px = nxt
    assert client.post("/webhooks/brain/candles", headers=H,
                       json={"symbol": symbol, "tf": tf,
                             "candles": candles}).status_code == 200


# ── 1. ONE BAR, ONE AGE, BOTH ANCHORS ────────────────────────────────

def test_a_bar_reports_both_anchors_from_one_computation():
    """22:00–22:15 is 21m old from its open and 6m old from its close at
    22:21. The desk printed one number here and the other there."""
    from app.services.bar_clock import bar_age

    ref = datetime(2026, 9, 2, 22, 21, tzinfo=timezone.utc)
    bc = bar_age(datetime(2026, 9, 2, 22, 0, tzinfo=timezone.utc), "15m",
                 ref, stale_bars=3)
    assert bc["since_open_min"] == 21
    assert bc["since_close_min"] == 6
    assert bc["span"] == "22:00–22:15 UTC"
    assert "21m since open" in bc["phrase"] and "6m since close" in bc["phrase"]
    # The gate basis is named, and is the one it has always been.
    assert bc["gate_basis"] == "since_open"
    assert bc["gate_age_min"] == bc["since_open_min"] == 21
    assert bc["limit_min"] == 45 and bc["fresh"] is True


def test_the_gate_threshold_did_not_move():
    """The whole point of naming the anchor was to avoid changing it.
    Switching the gate to the close anchor would shift every freshness
    window by one whole bar — a risk change wearing a tidy-up's clothes."""
    from app.services.bar_clock import bar_age

    ref = datetime(2026, 9, 2, 22, 21, tzinfo=timezone.utc)
    # A 15m bar opening at 21:30 is 51m past open, 36m past close. The
    # 3-bar (45m) limit must call it STALE, exactly as it always has.
    bc = bar_age(datetime(2026, 9, 2, 21, 30, tzinfo=timezone.utc), "15m",
                 ref, stale_bars=3)
    assert bc["since_open_min"] == 51 and bc["since_close_min"] == 36
    assert bc["fresh"] is False, "close anchor would have called this fresh"


def test_a_missing_bar_returns_the_same_keys():
    from app.services.bar_clock import bar_age

    bc = bar_age(None, "15m", datetime.now(timezone.utc), stale_bars=3)
    assert bc["since_open_min"] is None and bc["fresh"] is None
    assert set(bc) >= {"open_ts", "close_ts", "gate_basis", "phrase"}


def test_the_lane_and_the_session_panel_describe_one_bar_identically(client):
    """The actual reported fault: the session panel and the Scalp lane
    disagreed about the age of the same bar in the same snapshot."""
    from app.database import SessionLocal
    from app.services.desk import tf_candidate
    from app.services.mgmt import ny_state

    _post(client, "ZCLOCK", "15m", bars=60, last_close_min_ago=6, base=100.0,
          step_pct=0.001)
    db = SessionLocal()
    try:
        ny = ny_state(db, "ZCLOCK")
        lane = tf_candidate(db, "ZCLOCK", "15m", 12, "scalp-v1")
        assert ny["bar_clock"]["open_ts"] == lane["bar_clock"]["open_ts"], (
            "two panels, two bars — the original fault")
        assert ny["bar_clock"]["span"] == lane["bar_clock"]["span"]
        # And the lane's gate value is still the open anchor.
        assert lane["age_min"] == lane["bar_clock"]["since_open_min"]
    finally:
        db.close()


# ── 2. THE LANE'S REFERENCE PRICE IS NAMED, AND THE LIVE ONE SHOWN ───

def test_a_lane_names_the_price_it_divided_by(client):
    """|2569.10 − 2392.64| ÷ 38.72 printed 2392.64 with nothing saying
    what it was, while the header read 2382.97."""
    from app.database import SessionLocal
    from app.services.desk import tf_candidate

    _post(client, "ZREF", "4h", bars=60, last_close_min_ago=60, base=2000.0,
          step_pct=0.004)
    db = SessionLocal()
    try:
        lane = tf_candidate(db, "ZREF", "4h", 40, "swing-v1")
        assert lane["ref_price"] == lane["last_close"]
        assert "own last CLOSED 4h bar" in lane["ref_note"]
        assert lane["bar_clock"]["span"] in lane["ref_note"], (
            "the reference price must carry the bar it came from")
    finally:
        db.close()


def test_the_live_price_distance_is_shown_beside_the_frozen_one():
    """Shyam's hand-check (4.81) and the card's number (4.56) are both
    right. Both now appear, labelled — the lane's own stays the one
    recorded as evidence."""
    from app.services.desk import live_distance

    cand = {"entry": 2569.10, "atr": 38.72, "last_close": 2392.64}
    lv = live_distance(cand, 2382.97)
    assert lv["atr_away"] == 4.81            # the header price
    assert lv["differs"] is True

    # A 15m lane's own close IS the header price — no second number.
    same = live_distance({"entry": 2377.70, "atr": 8.2414,
                          "last_close": 2382.97}, 2382.97)
    assert same["differs"] is False


def test_the_recorded_evidence_field_is_untouched(client):
    """entry_dist_atr feeds LaneObservation and the fill-rate buckets.
    Changing what it measures midway would split a measured population
    across two definitions (Evidence Law), so it still comes from the
    lane's own bar."""
    from app.database import SessionLocal
    from app.services.desk import tf_candidate

    _post(client, "ZEVID", "15m", bars=60, last_close_min_ago=2, base=100.0,
          step_pct=0.002)
    db = SessionLocal()
    try:
        lane = tf_candidate(db, "ZEVID", "15m", 12, "scalp-v1")
        if lane.get("entry_dist_atr") is not None:
            expect = round(abs(lane["last_close"] - lane["entry"]) / lane["atr"], 2)
            assert abs(lane["entry_dist_atr"] - expect) <= 0.01
    finally:
        db.close()


# ── 3. PASSED WAS BACKWARDS AND MEANT THE OPPOSITE OF "PASS" ─────────

def test_the_distance_vocabulary_is_reachable_again():
    """PASSED swallowed every state past 0.25 ATR, which is why the desk
    legend documented AT ZONE / NEAR / APPROACHING / FAR and the screen
    never showed them."""
    from app.services.desk import distance_note

    seen = {distance_note(p, 100.0, 1.0, "BUY LIMIT")["state"]
            for p in (100.1, 100.6, 102.0, 110.0)}
    assert seen == {"AT ZONE", "NEAR", "APPROACHING", "FAR"}
    assert "PASSED" not in {distance_note(p, 100.0, 1.0, "BUY LIMIT")["state"]
                            for p in (90.0, 95.0, 105.0, 110.0)}


def test_a_pending_buy_limit_is_not_called_traded_through():
    """A BUY LIMIT sits BELOW the market and fills when price falls to
    it, so price above it is the ordinary awaiting state of every
    candidate this desk builds — the lane's own invalidation text says
    'before the limit fills' on the same card."""
    from app.services.desk import distance_note

    d = distance_note(2382.97, 2377.70, 8.2414, "BUY LIMIT")
    assert d["side"] == "AWAITING" and d["beyond"] is False
    assert d["state"] == "NEAR"

    through = distance_note(2370.00, 2377.70, 8.2414, "BUY LIMIT")
    assert through["side"] == "THROUGH" and through["beyond"] is True


def test_the_reachability_row_states_its_own_verdict():
    """"✗ Entry reachable: PASSED" — a word that contradicted the ✗
    beside it and the WATCH ONLY underneath it."""
    from app.services.desk import validity

    cand = {"decision": "SELL", "structure": "LH/LL", "tf": "4h",
            "order_type": "SELL LIMIT", "entry": 2569.10, "atr": 38.72,
            "last_close": 2392.64, "rr1": 5.67, "freshness": "LIVE",
            "age_min": 321,
            "distance": {"state": "FAR", "atr_away": 4.56, "side": "AWAITING"}}
    rows = {c["label"]: c for c in validity(cand, news="LOW", bias=None,
                                            history=None)["checks"]}
    r = rows["Entry reachable"]
    assert r["ok"] is False
    assert r["detail"].startswith("NOT REACHABLE")
    assert "PASSED" not in r["detail"]


def test_nothing_gates_on_the_distance_state(client):
    """This is a DISPLAY fix. If the rename had moved a decision it
    would be a risk change, and risk changes are explicit human calls."""
    import ast
    import pathlib

    src = pathlib.Path("app/services/desk.py").read_text()
    tree = ast.parse(src)
    fn = next(n for n in ast.walk(tree)
              if isinstance(n, ast.FunctionDef) and n.name == "tf_candidate")
    body = ast.dump(fn)
    assert "distance_note" in body
    # The decision and its reasons are built before distance is known.
    assert body.index("reasons") < body.index("distance_note")


# ── 4. ACTIVE IS A CLOCK STATE, NOT A CLAIM ABOUT THE LEVELS ─────────

def test_an_outlook_can_be_active_and_its_levels_breached(client):
    """The chip said "weekly outlook ACTIVE" while price sat below the
    weekly range and the bear leg was already marked triggered."""
    from app.database import SessionLocal
    from app.models.trading import Outlook
    from app.services.outlook import _render

    now = datetime.now(timezone.utc)
    row = Outlook(symbol="ZOUT", horizon="weekly", thesis="t",
                  scenarios=[{"when": "above", "level": 2569.10, "reading": "a"},
                             {"when": "below", "level": 2400.16, "reading": "b"}],
                  source="bot box auto-weekly-v1", rule="outlook-v1",
                  evidence="UNVALIDATED", created_at=now - timedelta(hours=74),
                  valid_until=now + timedelta(hours=93))
    r = _render(row, "weekly", 2382.97, "note", now)
    assert r["state"] == "ACTIVE"            # clock: unchanged
    assert r["condition"] == "TRIGGERED"     # price: the new, separate fact
    assert r["legs_triggered"] == 1 and r["legs_total"] == 2
    assert "2400.16 has been crossed" in r["condition_note"]

    intact = _render(row, "weekly", 2500.0, "note", now)
    assert intact["state"] == "ACTIVE" and intact["condition"] == "INTACT"


def test_no_price_means_unknown_never_intact(client):
    """An unpriced leg proves nothing about the level — guessing INTACT
    would be inferring a fact from absent data."""
    from datetime import timezone as _tz

    from app.models.trading import Outlook
    from app.services.outlook import _render

    now = datetime.now(_tz.utc)
    row = Outlook(symbol="ZOUT2", horizon="weekly", thesis="t",
                  scenarios=[{"when": "below", "level": 10.0, "reading": "b"}],
                  source="x", rule="outlook-v1", evidence="UNVALIDATED",
                  created_at=now, valid_until=now + timedelta(hours=1))
    r = _render(row, "weekly", None, "no price", now)
    assert r["condition"] == "UNKNOWN"
    assert "not graded" in r["condition_note"]


# ── 5. HISTORICAL OUTLOOKS GET THE BRIEF'S DISCIPLINE ────────────────

def test_price_at_writing_is_measured_not_invented(client):
    """No column is added and no row is back-filled: the price when an
    outlook was written is MEASURED from stored candles, the same way
    the scorecard grades legs, and stays UNKNOWN when no bar covers it."""
    from app.database import SessionLocal
    from app.services.outlook import price_at

    _post(client, "ZPAW", "15m", bars=80, last_close_min_ago=5, base=500.0,
          step_pct=0.001)
    db = SessionLocal()
    try:
        got = price_at(db, "ZPAW", datetime.now(timezone.utc) - timedelta(hours=2))
        assert got["state"] == "MEASURED"
        assert got["price"] is not None and got["ts"] is not None
        assert got["ts"] <= datetime.now(timezone.utc) - timedelta(hours=2)

        # Before any stored bar — UNKNOWN, never the nearest bar standing in.
        old = price_at(db, "ZPAW", datetime(2000, 1, 1, tzinfo=timezone.utc))
        assert old["state"] == "UNKNOWN" and old["price"] is None

        assert price_at(db, "ZPAW", None)["state"] == "UNKNOWN"
    finally:
        db.close()


# ── the branches render, they are not merely written ─────────────────

def test_the_desk_renders_the_new_blocks(client, user_client):
    """v5.14's lesson: grep proves the words were typed, a render proves
    the branch executes."""
    _post(client, "ZRENDER17", "15m", bars=60, last_close_min_ago=3,
          base=100.0, step_pct=0.002)
    r = user_client.get("/desk?symbol=ZRENDER17")
    assert r.status_code == 200, r.text[:500]
    body = r.text
    assert "since open" in body and "since close" in body
    assert "freshness gates measure since_open" in body
    assert "reference price" in body
    assert "PASSED" not in body, "the PASSED label is gone from the desk"
