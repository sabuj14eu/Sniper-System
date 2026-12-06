"""v4.53 — Outlook scorecard, desk chips, and the ABSENT law.

Proofs, matching the order as it was given:
- an EXPIRED outlook is graded against the CLOSED 1d candles of its
  OWN window: TRIGGERED / NOT TRIGGERED are KNOWN with their reason,
  and a leg that cannot be graded is UNKNOWN — never blank;
- NOT TRIGGERED is a claim about every day of the window, so a gapped
  window refuses the negative (UNKNOWN) while a crossing seen in the
  stored days still counts (TRIGGERED);
- a forming daily never grades anything (closed candles only);
- the board names a state per horizon — ACTIVE / EXPIRED / ABSENT —
  and an expired outlook with no successor renders as a GAP, never as
  the last opinion still standing;
- the chips and the scorecard render on /desk, and a broken grader is
  a named FAULT, never a missing panel.
"""
from datetime import timedelta

from app.models.user import utcnow

H = {"X-Brain-Secret": "test-brain-secret"}


def _outlook(symbol, horizon="weekly", days_ago=10, valid_days=7,
             scenarios=None, thesis="the graded thesis", source="bot box"):
    from app.database import SessionLocal
    from app.models.trading import Outlook

    db = SessionLocal()
    try:
        db.add(Outlook(
            symbol=symbol, horizon=horizon, thesis=thesis, source=source,
            scenarios=scenarios if scenarios is not None else
            [{"when": "above", "level": 90.0, "reading": "acceptance"}],
            created_at=utcnow() - timedelta(days=days_ago),
            valid_until=utcnow() - timedelta(days=days_ago - valid_days)))
        db.commit()
    finally:
        db.close()


def _dailies(symbol, days, close=100.0):
    """Closed 1d bars N days ago (bar open ts; closed once ts+1d passed)."""
    from app.database import SessionLocal
    from app.models.trading import Candle

    db = SessionLocal()
    try:
        for d in days:
            db.add(Candle(symbol=symbol, tf="1d",
                          ts=utcnow() - timedelta(days=d),
                          open=close, high=close * 1.01,
                          low=close * 0.99, close=close))
        db.commit()
    finally:
        db.close()


def _score(symbol):
    from app.database import SessionLocal
    from app.services.outlook import scorecard

    db = SessionLocal()
    try:
        return scorecard(db, symbol)
    finally:
        db.close()


def _board(symbol):
    from app.database import SessionLocal
    from app.services.outlook import board

    db = SessionLocal()
    try:
        return board(db, symbol)
    finally:
        db.close()


def test_expired_outlook_grades_triggered_not_triggered_known(client):
    # 7-day window (10d → 3d ago), 6 of 7 days stored — above the floor.
    _outlook("OSGRADE", scenarios=[
        {"when": "above", "level": 90.0, "reading": "acceptance"},
        {"when": "above", "level": 9e9, "reading": "moonshot"},
        {"when": "below", "level": 1.0, "reading": "collapse"},
    ])
    _dailies("OSGRADE", days=[9, 8, 7, 6, 5, 4], close=100.0)
    sc = _score("OSGRADE")
    assert sc["rule"] == "outlook-score-v1" and sc["n"] == 1
    g = sc["graded"][0]
    assert g["days_stored"] == 6 and g["window_days"] == 7
    verdicts = [x["verdict"] for x in g["legs"]]
    assert verdicts == ["TRIGGERED", "NOT TRIGGERED", "NOT TRIGGERED"]
    assert all(x["known"] for x in g["legs"])
    assert all(x["reason"] for x in g["legs"])   # never blank
    assert g["legs_known"] == 3 and g["legs_unknown"] == 0
    assert g["legs_triggered"] == 1


def test_no_candles_leaves_every_leg_unknown_never_blank(client):
    _outlook("OSEMPTY", scenarios=[
        {"when": "above", "level": 5.0, "reading": "x"},
        {"when": "below", "level": 1.0, "reading": "y"},
    ])
    g = _score("OSEMPTY")["graded"][0]
    assert [x["verdict"] for x in g["legs"]] == ["UNKNOWN", "UNKNOWN"]
    assert all(not x["known"] and "no closed 1d candles" in x["reason"]
               for x in g["legs"])
    assert g["legs_unknown"] == 2


def test_gapped_window_refuses_the_negative_but_keeps_the_crossing(client):
    # 2 of 7 days stored (0.29 < 0.6): absence of a crossing cannot be
    # proven — but a crossing SEEN in the stored days is still a fact.
    _outlook("OSGAP", scenarios=[
        {"when": "above", "level": 9e9, "reading": "never crossed"},
        {"when": "above", "level": 90.0, "reading": "crossed"},
    ])
    _dailies("OSGAP", days=[8, 5], close=100.0)
    g = _score("OSGAP")["graded"][0]
    never, crossed = g["legs"]
    assert never["verdict"] == "UNKNOWN" and not never["known"]
    assert "cannot be proven" in never["reason"]
    assert crossed["verdict"] == "TRIGGERED" and crossed["known"]


def test_forming_daily_never_grades(client):
    # Window ended 1h ago; the only bar inside it opened 2h ago and is
    # still forming — closed_only must drop it, leaving UNKNOWN.
    from app.database import SessionLocal
    from app.models.trading import Candle

    _outlook("OSFORM", days_ago=7, valid_days=7 - 1 / 24,
             scenarios=[{"when": "above", "level": 90.0, "reading": "x"}])
    db = SessionLocal()
    try:
        db.add(Candle(symbol="OSFORM", tf="1d",
                      ts=utcnow() - timedelta(hours=2),
                      open=100, high=101, low=99, close=100))
        db.commit()
    finally:
        db.close()
    g = _score("OSFORM")["graded"][0]
    assert g["days_stored"] == 0
    assert g["legs"][0]["verdict"] == "UNKNOWN"


def test_board_states_active_expired_absent_and_gap_note(client):
    # ABSENT: nothing recorded.
    b = _board("OSSTATE")
    assert b["weekly"]["state"] == "ABSENT"
    assert b["monthly"]["state"] == "ABSENT"
    # EXPIRED: the newest row lapsed, so no successor exists — a GAP.
    _outlook("OSSTATE", horizon="weekly", days_ago=10, valid_days=7)
    w = _board("OSSTATE")["weekly"]
    assert w["state"] == "EXPIRED" and w["expired"]
    assert "GAP" in w["gap_note"] and "no successor" in w["gap_note"]
    # ACTIVE: a successor arrives; the gap closes, hours-to-expiry known.
    _outlook("OSSTATE", horizon="weekly", days_ago=1, valid_days=8)
    w = _board("OSSTATE")["weekly"]
    assert w["state"] == "ACTIVE" and not w["expired"]
    assert isinstance(w["expires_in_h"], int) and w["expires_in_h"] > 0
    assert w["gap_note"] == ""


def test_desk_renders_chips_scorecard_and_gap(client, user_client):
    _outlook("OSPAGE", horizon="weekly",
             scenarios=[{"when": "above", "level": 90.0, "reading": "acc"}])
    _dailies("OSPAGE", days=[9, 8, 7, 6, 5, 4], close=100.0)
    page = user_client.get("/desk?view=full&symbol=OSPAGE").text
    # Chips at the top: EXPIRED is loud, ABSENT is named.
    assert "weekly outlook EXPIRED — GAP, no successor" in page
    # v5.66 — the chip names its lane. "monthly outlook ABSENT" was
    # ambiguous once a monthly SYSTEM card existed that plainly does not
    # absent itself: one of the two looked wrong, and neither was.
    assert "authored monthly outlook ABSENT — nobody has written one" in page
    # The card names the gap in as many words.
    assert "not this lapsed opinion" in page
    # The scorecard renders with its rule and a graded verdict.
    assert "Outlook scorecard" in page
    assert "outlook-score-v1" in page
    assert "TRIGGERED" in page
    assert "no leg is ever blank" in page


def test_desk_scorecard_fault_is_named_never_missing(client, user_client):
    import app.services.outlook as ol

    _dailies("OSFAULT", days=[3], close=10.0)   # make the symbol tracked

    def boom(db, symbol):                        # noqa: ARG001
        raise RuntimeError("scorecard on fire")
    original = ol.scorecard
    ol.scorecard = boom
    try:
        page = user_client.get("/desk/context?symbol=OSFAULT").text
        assert "could not grade expired outlooks" in page
        assert "scorecard on fire" in page
        assert "Outlook scorecard" in page       # the panel itself stays
    finally:
        ol.scorecard = original


def test_active_outlook_is_not_graded(client):
    _outlook("OSLIVE", days_ago=1, valid_days=8)   # still valid
    sc = _score("OSLIVE")
    assert sc["n"] == 0 and sc["graded"] == []
    assert "accrues" in sc["note"]
