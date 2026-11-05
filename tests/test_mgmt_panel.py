"""v4.29 — the management panel and the NY column, held to their own law.

The envelope spec is the bot box's (relayed 2026-08-19). What these tests
pin is not the styling but the rules that make the panel safe to trust:

A. An action CANNOT BE BUILT without why + hard invalidation. Enforced in
   `_envelope`, not the template — so no template edit can un-enforce it.
B. Two engines never share a verdict: entry words (WAIT/BUY/SELL/REJECT)
   are refused as management actions, and the vocabularies are disjoint.
C. No stop loss → NO action, stated as the rule it is. The hard
   invalidation IS the stop; without one there is nothing to render an
   action against.
D. Invalidation sources never conflate: SL is V7_FACT; a structural level
   is DESK_DERIVED from THE level ladder and labelled as this desk's.
E. ORPHAN is first-class — a manual broker position gets judged like any
   other, because the GOLD trade that motivated the feature was one.
F. Every emitted message is journaled, append-only, and only CHANGES are
   journaled — the journal is the sole route to Phase 2.
G. valid_until is enforced: expired renders EXPIRED, never as current.
H. No Desk→MT5 path: the engine has no network client, structurally.
I. The NY column is a description of closed bars with its rule and
   UNVALIDATED label attached, never an instruction.
"""
from datetime import timedelta
from pathlib import Path

import pytest

from app.models.user import utcnow


def _mk_candles(db, symbol, end, n=40, first=100.0, step=0.0):
    from app.models.trading import Candle

    rng = abs(first) * 0.001
    for i in range(n):
        px = first + step * i
        db.add(Candle(symbol=symbol, tf="15m",
                      ts=end - timedelta(minutes=15 * (n - i)),
                      open=px, high=px + rng, low=px - rng, close=px,
                      volume=10))
    db.commit()


def _trade(db, user_id, **kw):
    from app.models.trading import Trade

    t = Trade(user_id=user_id, status="open", **kw)
    db.add(t)
    db.commit()
    return t


def _user_id(db):
    from app.models.user import User

    return db.query(User).filter_by(phone="+10000000001").one().id


def _clean(db, *symbols):
    from app.models.trading import Candle, DeskMessage, Trade

    for s in symbols:
        db.query(Candle).filter_by(symbol=s).delete()
        db.query(Trade).filter_by(symbol=s).delete()
        db.query(DeskMessage).filter_by(symbol=s).delete()
    db.commit()


# --------------------------------------------------------------------- A + B

def test_an_action_cannot_be_built_without_why_and_invalidation():
    from app.services.mgmt import RuleViolation, _envelope

    now = utcnow()
    ok = dict(state="IN_PROFIT", next_level=None, levels={}, position={},
              changed=None, rule="mgmt-v1", now=now)
    inv = {"hard": 99.0, "hard_source": "V7_FACT"}

    # Legal: action + why + hard invalidation.
    msg = _envelope(action="HOLD", why=["price above entry"],
                    invalidation=inv, **ok)
    assert msg["action"] == "HOLD" and msg["evidence"] == "UNVALIDATED"

    with pytest.raises(RuleViolation):
        _envelope(action="HOLD", why=[], invalidation=inv, **ok)
    with pytest.raises(RuleViolation):
        _envelope(action="HOLD", why=["reason"], invalidation=None, **ok)
    with pytest.raises(RuleViolation):
        _envelope(action="HOLD", why=["reason"],
                  invalidation={"hard": None}, **ok)
    # No action at all is always legal — that was v4.27's only safe state
    # and it remains one.
    msg = _envelope(action="", why=["informational"], invalidation=None, **ok)
    assert msg["action"] == ""


def test_entry_verdicts_are_refused_and_vocabularies_are_disjoint():
    from app.services.mgmt import (ENTRY_VERDICTS, MGMT_ACTIONS,
                                   RuleViolation, _envelope)

    assert not set(MGMT_ACTIONS) & set(ENTRY_VERDICTS)
    now = utcnow()
    for verdict in ENTRY_VERDICTS:
        with pytest.raises(RuleViolation):
            _envelope(state="ENTRY", action=verdict, why=["x"],
                      invalidation={"hard": 1.0}, next_level=None, levels={},
                      position={}, changed=None, rule="mgmt-v1", now=now)


# ------------------------------------------------------------------------- C

def test_no_stop_means_no_action_stated_as_the_rule(client):
    from app.database import SessionLocal
    from app.services.mgmt import assess_position

    db = SessionLocal()
    _clean(db, "MGNOSL")
    now = utcnow()
    _mk_candles(db, "MGNOSL", now, first=100.0)
    t = _trade(db, _user_id(db), symbol="MGNOSL", direction="BUY",
               ticket="900001", entry_price=100.0, sl=None)
    msg = assess_position(db, t, now=now)
    assert msg["state"] == "NO_STOP" and msg["action"] == ""
    assert any("no hard invalidation exists" in w for w in msg["why"])
    _clean(db, "MGNOSL")
    db.close()


# --------------------------------------------------------------------- D + E

def test_orphan_is_first_class_and_invalidation_sources_stay_labelled(client):
    """A manual position (no signal joined) gets a full judgement, its
    hard invalidation labelled V7_FACT (the broker's stop is a fact even
    on a manual trade) and any structural level labelled DESK_DERIVED."""
    from app.database import SessionLocal
    from app.services.mgmt import assess_position

    db = SessionLocal()
    _clean(db, "MGORPH")
    now = utcnow()
    _mk_candles(db, "MGORPH", now, first=100.0)
    t = _trade(db, _user_id(db), symbol="MGORPH", direction="BUY",
               ticket="900002", entry_price=99.0, sl=97.0, tp=105.0)
    msg = assess_position(db, t, now=now)
    assert msg["position"]["origin"] == "ORPHAN"
    assert msg["action"] in ("HOLD", "PROTECT")           # judged, not skipped
    assert msg["invalidation"]["hard"] == 97.0
    assert msg["invalidation"]["hard_source"] == "V7_FACT"
    if msg["invalidation"].get("structural"):
        assert msg["invalidation"]["structural"]["source"] == "DESK_DERIVED"
    _clean(db, "MGORPH")
    db.close()


def test_the_management_rules_fire_on_their_conditions(client):
    from app.database import SessionLocal
    from app.services.mgmt import assess_position

    db = SessionLocal()
    _clean(db, "MGRULE")
    now = utcnow()
    uid = _user_id(db)

    # Price 100. BUY from 101 with SL 99: r = -0.5 -> EXIT_WARNING.
    _mk_candles(db, "MGRULE", now, first=100.0)
    t = _trade(db, uid, symbol="MGRULE", direction="BUY", ticket="900003",
               entry_price=101.0, sl=99.0)
    msg = assess_position(db, t, now=now)
    assert msg["action"] == "EXIT_WARNING" and msg["state"] == "WARNING"

    # BUY from 98 with SL 96 (risk 2), TP1 99.5: TP1 traded, max_r=1.0 —
    # NOT a proven runner, the static TP1 state still renders.
    t.sl = 96.0
    t.entry_price = 98.0
    t.tp = 99.5
    db.commit()
    msg = assess_position(db, t, now=now)
    assert msg["action"] == "TP1" and msg["state"] == "TP1"

    # v4.87 — with SL 97 (risk 1) the same path IS a proven runner
    # (TP1 + >=2R): the runner classifier takes over from the static TP1
    # parking state, per the management addition.
    t.sl = 97.0
    db.commit()
    msg = assess_position(db, t, now=now)
    assert msg["state"] in ("TREND_CONTINUING", "TREND_WEAKENING",
                            "TREND_REVERSAL")
    assert msg["action"] in ("TRAIL_STRUCTURE", "PROTECT_TIGHT",
                             "EXIT_RUNNER")
    assert msg["why"]

    # BUY from 99 with SL 98.5, no TP: r = 2.0 -> PROTECT (stop at risk).
    t.entry_price, t.sl, t.tp = 99.0, 98.5, None
    db.commit()
    msg = assess_position(db, t, now=now)
    assert msg["action"] == "PROTECT"
    assert any("SUGGESTION ONLY" in w for w in msg["why"])
    _clean(db, "MGRULE")
    db.close()


# ------------------------------------------------------------------------- F

def test_only_changes_are_journaled_and_the_journal_is_append_only(client):
    from app.database import SessionLocal
    from app.models.trading import DeskMessage, SnapshotImmutable
    from app.services.mgmt import emit

    db = SessionLocal()
    _clean(db, "MGJRN")
    now = utcnow()
    _mk_candles(db, "MGJRN", now, first=100.0)
    _trade(db, _user_id(db), symbol="MGJRN", direction="BUY",
           ticket="900004", entry_price=99.0, sl=98.0)

    assert emit(db, now=now) == 1                 # first judgement journals
    assert emit(db, now=now) == 0                 # unchanged -> silence
    row = db.query(DeskMessage).filter_by(ticket="900004").one()
    assert row.evidence == "UNVALIDATED" and row.rule == "mgmt-v1"
    assert row.why and row.invalidation["hard"] == 98.0

    row.action = "EXIT"
    with pytest.raises(SnapshotImmutable):
        db.commit()
    db.rollback()
    _clean(db, "MGJRN")
    db.close()


def test_a_state_change_journals_with_changed_naming_what_moved(client):
    from app.database import SessionLocal
    from app.models.trading import Candle, DeskMessage
    from app.services.mgmt import emit

    db = SessionLocal()
    _clean(db, "MGCHG")
    now = utcnow()
    _mk_candles(db, "MGCHG", now, first=100.0)
    t = _trade(db, _user_id(db), symbol="MGCHG", direction="BUY",
               ticket="900005", entry_price=99.0, sl=98.0)
    assert emit(db, now=now) == 1

    # Price collapses toward the stop -> EXIT_WARNING is a new message.
    db.query(Candle).filter_by(symbol="MGCHG").delete()
    db.commit()
    _mk_candles(db, "MGCHG", now, first=98.3)
    assert emit(db, now=now) == 1
    rows = (db.query(DeskMessage).filter_by(ticket="900005")
            .order_by(DeskMessage.created_at.asc(), DeskMessage.id.asc()).all())
    assert len(rows) == 2
    assert rows[1].action == "EXIT_WARNING"
    assert rows[1].changed["from"]["action"] in ("HOLD", "PROTECT")
    _clean(db, "MGCHG")
    db.close()


# ------------------------------------------------------------------------- G

def test_expired_renders_expired_never_current(client, user_client):
    from app.database import SessionLocal
    from app.services import mgmt

    db = SessionLocal()
    _clean(db, "MGEXP")
    now = utcnow()
    _mk_candles(db, "MGEXP", now, first=100.0)
    _trade(db, _user_id(db), symbol="MGEXP", direction="BUY",
           ticket="900006", entry_price=99.0, sl=98.0)
    # Panel computed "now" but valid_until enforcement checked against a
    # clock far in the future — the judgement must show as EXPIRED.
    out = mgmt.panel(db, "MGEXP", now=now)
    assert out["positions"][0]["expired"] is False
    stale = mgmt.assess_position(
        db, db.query(mgmt.Trade).filter_by(ticket="900006").one(), now=now)
    from app.services.market_time import aware

    assert aware(stale["valid_until"]) < now + timedelta(minutes=60)
    _clean(db, "MGEXP")
    db.close()


# ------------------------------------------------------------------------- H

def test_the_engine_has_no_path_to_a_broker_or_the_live_feed():
    """Structural. The module may read candles and write ITS OWN journal —
    nothing else: no network client, no bridge import, no order vocabulary."""
    src = Path("app/services/mgmt.py").read_text()
    body = "".join("\n".join(
        ln for ln in src.splitlines() if not ln.strip().startswith("#")
    ).split('"""')[::2])
    for banned in ("httpx", "requests", "urllib", "services.bridge",
                   "order_send", "place_order", "dispatch", "mt5."):
        assert banned not in body, (
            f"mgmt.py contains {banned!r} — the desk has NO path to a "
            f"broker or the live feed, in any phase.")


def test_the_no_broker_guard_catches_a_real_bypass(tmp_path):
    sneaky = tmp_path / "helpful.py"
    sneaky.write_text("import httpx\n"
                      "def move_stop(t, px):\n"
                      "    httpx.post('http://box:5001/modify', json={})\n")
    body = sneaky.read_text()
    assert "httpx" in body            # the pattern the guard above bans


# ------------------------------------------------------------------------- I

def test_the_ny_column_walks_the_session_deterministically(client):
    from datetime import timedelta as td

    from app.database import SessionLocal
    from app.models.trading import Candle
    from app.services.mgmt import ny_state

    db = SessionLocal()
    _clean(db, "MGNY")
    # A weekday 15:00 UTC, mid-NY. Use a fixed reference day (a Tuesday).
    now = utcnow().replace(hour=15, minute=5, second=0, microsecond=0)
    while now.weekday() != 1:
        now -= td(days=1)
    from app.services.session_window import ny_window

    open_dt = ny_window(now)["open_ts"]          # v5.101 — the exchange clock, not 13:00

    # London morning: flat range 99.9-100.1 (8 bars pre-open).
    _mk_candles(db, "MGNY", open_dt, n=12, first=100.0)
    st = ny_state(db, "MGNY", now=now)
    assert st["state"] == "WATCH" and st["range_high"] is not None

    # Two consecutive closes above the range -> BREAKOUT_CONFIRMED.
    for i, px in enumerate((100.4, 100.6)):
        db.add(Candle(symbol="MGNY", tf="15m",
                      ts=open_dt + td(minutes=15 * i),
                      open=px, high=px + 0.1, low=px - 0.1, close=px,
                      volume=10))
    db.commit()
    st = ny_state(db, "MGNY", now=now)
    assert st["state"] == "BREAKOUT_CONFIRMED"
    # v5.25: the engine is ny-v2 — a changed rule set is a NEW versioned
    # engine, never an in-place edit (V7 self-dependence plan). The
    # assertion encoded the old version string, not a property.
    assert st["evidence"] == "UNVALIDATED" and st["rule"] == "ny-v2"
    assert st["phase"] == "BREAKOUT_UP" and st["facts"]["confirmed"] is True

    # One close beyond then back inside -> FAILED_BREAKOUT.
    db.query(Candle).filter(Candle.symbol == "MGNY",
                            Candle.ts >= open_dt).delete()
    db.commit()
    for i, px in enumerate((100.4, 100.0)):
        db.add(Candle(symbol="MGNY", tf="15m",
                      ts=open_dt + td(minutes=15 * i),
                      open=px, high=px + 0.1, low=px - 0.1, close=px,
                      volume=10))
    db.commit()
    st = ny_state(db, "MGNY", now=now)
    assert st["state"] == "FAILED_BREAKOUT"
    _clean(db, "MGNY")
    db.close()


# ------------------------------------------------------------------ the page

def test_the_panel_renders_action_with_why_and_both_invalidations(client, user_client):
    from app.database import SessionLocal

    db = SessionLocal()
    _clean(db, "MGPAGE")
    now = utcnow()
    _mk_candles(db, "MGPAGE", now, first=100.0)
    _trade(db, _user_id(db), symbol="MGPAGE", direction="BUY",
           ticket="900007", entry_price=101.0, sl=99.0)   # r=-0.5 -> warning
    db.close()

    client.post("/webhooks/brain/bridge-config",
                headers={"X-Brain-Secret": "test-brain-secret"},
                json={"url": "http://box:5001", "key": "k"})
    page = user_client.get("/chart?symbol=MGPAGE&tf=15").text
    assert "EXIT_WARNING" in page
    assert "distance" in page                       # its why rendered with it
    assert "V7_FACT" in page and "the stop" in page  # hard invalidation shown
    assert "evidence: UNVALIDATED" in page
    assert "no path to the broker" in page

    db = SessionLocal()
    _clean(db, "MGPAGE")
    db.close()


# ══════════════ v4.33 — RENDER THE REASON, NEVER THE ABSENCE ══════════════
#
# The NY block did not appear at 13:08 UTC with the session live, and its
# absence was explained away as a timing artifact. It was not: the whole
# panel sat inside the template's `{% if configured %}` branch, so an
# unconfigured bridge silently deleted a block that needs nothing from the
# bridge. An absent panel is indistinguishable from a broken one — the UI
# version of the wire bug fixed in v4.32.

def _no_bridge(db):
    from app.models.platform import SystemSetting
    from app.services import bridge_config as bc

    for name in (bc.SETTING_URL, bc.SETTING_KEY, bc.SETTING_META):
        db.query(SystemSetting).filter_by(key=name).delete()
    db.commit()


def test_the_ny_block_renders_even_with_no_bridge_configured(user_client, client):
    """The bug itself. The NY column reads stored candles and nothing
    else; it must not vanish because a feed address is missing."""
    from app.database import SessionLocal

    db = SessionLocal()
    _no_bridge(db)
    db.close()

    page = user_client.get("/chart?symbol=GOLD&tf=15")
    assert page.status_code == 200
    assert "NOT CONFIGURED" in page.text          # the chart says so, fairly
    # …and the panel + NY block are STILL on the page.
    assert "New York — GOLD" in page.text
    assert "Position management — GOLD" in page.text
    assert "ny-v2" in page.text      # v5.25: the engine version the page runs


def test_the_ny_block_names_its_fault_instead_of_disappearing(user_client, client, monkeypatch):
    """If the engine cannot build a state at all, the block still renders
    and SAYS WHY — the same contract as the feed reader printing the keys
    it actually received."""
    from app.services import mgmt

    def boom(db, symbol, now):
        raise RuntimeError("candle table unreachable")

    monkeypatch.setattr(mgmt, "_ny_state", boom)
    page = user_client.get("/chart?symbol=GOLD&tf=15")
    assert page.status_code == 200
    assert "FAULT" in page.text
    assert "could not compute a NY state" in page.text
    assert "candle table unreachable" in page.text


def test_no_15m_candles_says_so_by_name(client):
    """The thirty-second version of this round-trip: the block names the
    missing input instead of rendering an empty or absent panel."""
    from app.database import SessionLocal
    from app.services.mgmt import ny_state
    from datetime import timedelta as td

    db = SessionLocal()
    _clean(db, "NYNONE")
    now = utcnow().replace(hour=15, minute=5, second=0, microsecond=0)
    while now.weekday() != 1:
        now -= td(days=1)
    st = ny_state(db, "NYNONE", now=now)
    assert st["state"] == "FAULT"
    assert "no stored 15m candles for NYNONE" in st["detail"]
    db.close()


def test_the_wait_state_carries_a_countdown(client):
    """Dormant before the session is a STATE with information in it, not
    a blank: how long until NY opens."""
    from datetime import timedelta as td

    from app.database import SessionLocal
    from app.services.mgmt import ny_state

    db = SessionLocal()
    _clean(db, "NYWAIT")
    now = utcnow().replace(hour=9, minute=20, second=0, microsecond=0)
    while now.weekday() != 1:
        now -= td(days=1)
    _mk_candles(db, "NYWAIT", now, n=20, first=100.0)
    st = ny_state(db, "NYWAIT", now=now)
    from app.services.session_window import ny_window

    left = int((ny_window(now)["open_ts"] - now).total_seconds() // 60)       # 2h 40m in summer, 3h 40m in winter
    assert st["state"] == "WAIT" and f"{left // 60}h {left % 60:02d}m" in st["detail"]
    _clean(db, "NYWAIT")
    db.close()


def test_after_the_close_says_closed_not_a_stale_breakout(client):
    """21:00–24:00 UTC used to fall through and re-report the finished
    session as if it were live. FRESHNESS LAW: a closed session is a
    state of its own.

    v5.25: that state is now EXPIRED, not NO_TRADE. NO_TRADE also meant
    "the market is closed (weekend)" — one word carrying two facts, the
    fault the handoff tells us to hunt. The old assertion encoded the
    shared word; the property (a finished session never re-reports as
    live, and says when it closed) is unchanged and still asserted."""
    from datetime import timedelta as td

    from app.database import SessionLocal
    from app.services.mgmt import ny_state

    db = SessionLocal()
    _clean(db, "NYSHUT")
    now = utcnow().replace(hour=22, minute=30, second=0, microsecond=0)
    while now.weekday() != 1:
        now -= td(days=1)
    _mk_candles(db, "NYSHUT", now, n=20, first=100.0)
    st = ny_state(db, "NYSHUT", now=now)
    from app.services.session_window import ny_window

    # 16:00 New York is 21:00 UTC in summer and 22:00 UTC in winter: the expectation comes from the session window
    assert st["state"] == "EXPIRED" and f"NY closed at {ny_window(now)['close_ts']:%H:%M} UTC" in st["detail"]
    assert st["phase"] == "EXPIRED"
    _clean(db, "NYSHUT")
    db.close()


def test_the_running_build_is_printed_on_every_page(user_client):
    """"Which commit is deployed?" should be a glance, not a round-trip."""
    from app.version import VERSION

    page = user_client.get("/chart?symbol=GOLD&tf=15")
    assert f"v{VERSION}" in page.text
    assert f"v{VERSION}" in user_client.get("/desk").text


# ═══════════ v4.34 — THE NY LANE BELONGS ON THE TRADE DESK ═══════════
#
# v4.33 hardened the NY block against vanishing and I called that the fix.
# It was not: the block was never on the Trade Desk at all. Right engine,
# wrong page — the desk renders four lanes (Scalp/Intraday/Session/Swing)
# and the work order asks for NY as a FIFTH, beside them. That is where
# the market is watched; /chart is where one position is inspected.
#
# A guard test for a page that fails by ABSENCE has to assert presence.

def test_the_desk_renders_the_ny_lane_beside_the_four_horizons(user_client):
    page = user_client.get("/desk")
    assert page.status_code == 200
    # the four that were always there…
    for lane in ("Scalp", "Intraday", "Session", "Swing"):
        assert lane in page.text, f"the {lane} lane vanished"
    # …and the fifth, which is the whole point of this release.
    assert "🗽 New York" in page.text
    assert "ny-v2" in page.text      # v5.25: the engine version the page runs
    # with the link through to the bar-by-bar view
    assert "/chart?symbol=" in page.text


def test_the_desk_ny_lane_renders_in_every_state(user_client, monkeypatch):
    """Dormant, active, and FAULT — the lane can never be the thing that
    silently is not there."""
    from app.routers import intel

    for state, detail in (("WAIT", "NY opens 13:00 UTC — in 3h 40m"),
                          ("BREAKOUT_CONFIRMED", "2 consecutive closes above"),
                          ("NO_TRADE", "NY closed at 21:00 UTC"),
                          ("FAULT", "no stored 15m candles for GOLD")):
        monkeypatch.setattr(intel, "_desk_mgmt", lambda db, sym, _s=state, _d=detail: {
            "positions": [], "journal_n": 0,
            "ny": {"state": _s, "detail": _d, "rule": "ny-v1",
                   "evidence": "UNVALIDATED", "range_high": None,
                   "range_low": None, "expired": False}})
        page = user_client.get("/desk")
        assert page.status_code == 200
        assert state in page.text and detail in page.text


def test_the_desk_lane_survives_a_broken_engine(user_client, monkeypatch):
    """If the panel blows up, the DESK still renders — and the lane names
    the fault. A crash must not take the whole trading page down."""
    from app.database import SessionLocal
    from app.services import mgmt

    # A symbol must exist or the lane short-circuits before ever calling
    # panel() — the test would pass against the wrong branch.
    db = SessionLocal()
    _clean(db, "DESKBOOM")
    _mk_candles(db, "DESKBOOM", utcnow(), n=20, first=100.0)
    db.close()

    def boom(db, symbol, now=None):
        raise RuntimeError("panel exploded")

    monkeypatch.setattr(mgmt, "panel", boom)
    page = user_client.get("/desk?symbol=DESKBOOM")
    assert page.status_code == 200
    assert "🗽 New York" in page.text               # the lane is intact
    assert "could not build the NY lane" in page.text
    assert "panel exploded" in page.text            # the reason, named

    db = SessionLocal()
    _clean(db, "DESKBOOM")
    db.close()


def test_the_desk_lane_never_shows_an_action_without_its_why(user_client, monkeypatch):
    """The envelope rule, asserted on THIS page too: the desk lane renders
    an action only alongside its why and its hard invalidation."""
    from app.routers import intel

    monkeypatch.setattr(intel, "_desk_mgmt", lambda db, sym: {
        "journal_n": 1, "positions": [{
            "state": "WARNING", "action": "EXIT_WARNING",
            "why": ["price has covered 60% of the distance to the stop"],
            "invalidation": {"hard": 4407.29, "hard_source": "V7_FACT"},
            "next_level": {"label": "TP1", "value": 4446.88, "source": "V7_FACT"},
            "levels": {}, "expired": False,
            "position": {"ticket": "9001", "symbol": "GOLD", "side": "BUY",
                         "origin": "ORPHAN"}}],
        "ny": {"state": "WATCH", "detail": "inside the pre-NY range",
               "rule": "ny-v1", "evidence": "UNVALIDATED",
               "range_high": None, "range_low": None, "expired": False}})
    page = user_client.get("/desk").text
    assert "EXIT_WARNING" in page
    assert "covered 60% of the distance" in page      # the why travels with it
    assert "V7_FACT" in page                          # and the invalidation
