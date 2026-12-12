"""v5.207 — the holdout's answer is part of the cell's word on `/turning-points`.

Found on the box, 2026-11-20: BTC 1h (analog) read EDGE CANDIDATE on search (TOP 0.57 against 0.48, n=112), its
holdout was spent once and said NO (TOP 0.55 against 0.52, n=33) — and the page would still have headlined
"EDGE CANDIDATE — NOT CONFIRMED … the holdout decides". One word carrying two facts. Now a candidate whose
holdout is spent reads either CANDIDATE HELD ON ITS HOLDOUT (the SAME word cleared its floor again) or
CANDIDATE FAILED ITS HOLDOUT, and a failed one counts as NO ROBUST EDGE in the headline.
"""
from __future__ import annotations

import pathlib

from tests.test_turning_point_record_5204 import BOTTOM, NOEDGE, TOP, WINNER, _cell, _cleanup, _row, _seed_cell

ROOT = pathlib.Path(__file__).resolve().parents[1]
# TOP is a candidate on search (27 of 30 against a base of 0.5); BOTTOM is judged and is not (15 of 30).
TOP_ONLY = [(TOP, "down", 0.8, 0.2, 27), (TOP, "up", 0.8, 0.2, 3), (BOTTOM, "up", 0.2, 0.8, 15),
            (BOTTOM, "down", 0.2, 0.8, 15), (NOEDGE, "up", 0.5, 0.5, 12)]


def _holdout(db, symbol, spec):
    k = 200
    for word, outcome, p_down, p_up, count in spec:
        for _ in range(count):
            db.add(_row(symbol, k, word, outcome, p_down, p_up, segment="holdout"))
            k += 1
    db.commit()


def test_a_candidate_that_fails_its_holdout_is_closed_and_the_headline_says_no_edge(client):
    from app.database import SessionLocal
    from app.models.user import utcnow
    from app.services.turning_point_record import FAILED, NO_EDGE, card_gate, overall, record

    db = SessionLocal()
    try:
        _seed_cell(db, "TPHOLD_FAIL", TOP_ONLY)
        # the BTC shape: on unseen data TOP is right 18 of 33 where "down first" happens 0.52 of the time anyway
        _holdout(db, "TPHOLD_FAIL", [(TOP, "down", 0.8, 0.2, 18), (TOP, "up", 0.8, 0.2, 15),
                                     (BOTTOM, "up", 0.2, 0.8, 18), (BOTTOM, "down", 0.2, 0.8, 29),
                                     (NOEDGE, "down", 0.5, 0.5, 10), (NOEDGE, "up", 0.5, 0.5, 20)])
        (c,) = _cell(record(db, utcnow()), "TPHOLD_FAIL")
        assert c["word"] == FAILED and c["candidate_words"] == [TOP] and c["held_words"] == []
        assert c["holdout_state"] == "SPENT (110 point(s))"
        o = overall([c])
        assert o["word"] == NO_EDGE and "did not hold on the holdout (TPHOLD_FAIL 1h)" in o["why"]
        g = card_gate([c], 0)
        assert [s["passed"] for s in g["steps"]] == [True, False, False] and "P1 holdout" in g["why"]
    finally:
        _cleanup(db, "TPHOLD_FAIL")
        db.close()


def test_another_word_turning_up_on_the_holdout_is_not_a_confirmation(client):
    from app.database import SessionLocal
    from app.models.user import utcnow
    from app.services.turning_point_record import FAILED, candidate_words, record

    db = SessionLocal()
    try:
        _seed_cell(db, "TPHOLD_SWAP", TOP_ONLY)
        # on the holdout TOP is flat and BOTTOM — which was nothing on search — looks strong: a new claim on spent data
        _holdout(db, "TPHOLD_SWAP", [(TOP, "down", 0.8, 0.2, 15), (TOP, "up", 0.8, 0.2, 15),
                                     (BOTTOM, "up", 0.2, 0.8, 27), (BOTTOM, "down", 0.2, 0.8, 3),
                                     (NOEDGE, "down", 0.5, 0.5, 20)])
        (c,) = _cell(record(db, utcnow()), "TPHOLD_SWAP")
        assert candidate_words(c["holdout"]) == [BOTTOM] and c["candidate_words"] == [TOP]
        assert c["word"] == FAILED and c["held_words"] == []
    finally:
        _cleanup(db, "TPHOLD_SWAP")
        db.close()


def test_the_same_word_holding_opens_shadow_calls_and_still_no_card(client):
    from app.database import SessionLocal
    from app.models.user import utcnow
    from app.services.turning_point_record import HELD, card_gate, overall, record

    db = SessionLocal()
    try:
        _seed_cell(db, "TPHOLD_HELD", WINNER)
        _holdout(db, "TPHOLD_HELD", [(TOP, "down", 0.8, 0.2, 18), (TOP, "up", 0.8, 0.2, 2), (NOEDGE, "up", 0.5, 0.5, 10)])
        (c,) = _cell(record(db, utcnow()), "TPHOLD_HELD")
        assert c["word"] == HELD and c["held_words"] == [TOP] and c["candidate_words"] == [TOP, BOTTOM]
        o = overall([c])
        assert o["word"] == "CANDIDATE HELD ON ITS HOLDOUT — SHADOW CALLS NEXT" and "not a card" in o["why"]
        g = card_gate([c], 0)
        assert g["open"] is False and [s["passed"] for s in g["steps"]] == [True, True, False]
    finally:
        _cleanup(db, "TPHOLD_HELD")
        db.close()


def test_the_page_says_the_candidate_is_closed(user_client):
    from app.database import SessionLocal
    from tests.conftest import page_content

    db = SessionLocal()
    try:
        _seed_cell(db, "TPHOLD_PAGE", TOP_ONLY)
        _holdout(db, "TPHOLD_PAGE", [(TOP, "down", 0.8, 0.2, 18), (TOP, "up", 0.8, 0.2, 15),
                                     (NOEDGE, "down", 0.5, 0.5, 10), (NOEDGE, "up", 0.5, 0.5, 20)])
        r = user_client.get("/turning-points")
        assert r.status_code == 200
        cell = page_content(r.text).split('data-cell="TPHOLD_PAGE|1h|rev-a"')[1].split('class="tp-cell')[0]
        assert "CANDIDATE FAILED ITS HOLDOUT" in cell and "it did not" in cell and "never run again" in cell
        assert "holdout SPENT (63 point(s))" in cell and "HOLDOUT — the newest 20%, spent once" in cell
    finally:
        _cleanup(db, "TPHOLD_PAGE")
        db.close()


def test_release_5207_is_documented_with_no_schema_change():
    from app.version import VERSION

    text = (ROOT / "docs" / "CHANGELOG.md").read_text()
    # 5.208 moved the version on; this pins what the 5.207 ENTRY says, wherever it now sits in the log.
    # The newest-version pin lives in tests/test_version_marker_552.py.
    assert VERSION >= "5.207" and "## 5.207 — " in text
    head = "## 5.207 — " + text.split("## 5.207 — ")[1].split("## 5.206")[0]
    assert "No schema change" in head and "CANDIDATE FAILED ITS HOLDOUT" in head and "BTC" in head
