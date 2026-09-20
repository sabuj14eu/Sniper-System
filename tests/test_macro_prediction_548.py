"""v5.48 — the board tells the truth about absence, and the call is falsifiable.

Two things are under test and they are both refusals.

The board used to drop an indicator that had no released row, so a thin
calendar rendered as a thin PAGE and read as broken. Every indicator now
gets a row carrying WHICH kind of absence it is — not released yet,
released with no figure, never posted — because those have three different
fixes and one word for all three is what made the board unreadable.

The call is recorded before its horizon closes and scored after, from
stored candles only. It must refuse to speak on thin evidence, refuse to
score against a price that does not exist, and never count either refusal
as a result.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from app.database import SessionLocal
from app.models.trading import Candle, EconomicEvent, MacroPrediction
from app.services import macro_scorecard as ms


def _now():
    return datetime.now(timezone.utc)


@pytest.fixture
def db(client):
    s = SessionLocal()
    yield s
    s.query(MacroPrediction).delete()
    s.query(EconomicEvent).filter(EconomicEvent.title.like("T548%")).delete(
        synchronize_session=False)
    s.query(Candle).filter(Candle.symbol == "DXY", Candle.source == "t548").delete(
        synchronize_session=False)
    s.commit()
    s.close()


def _event(db, title, when, actual=None, previous=None, expected=None):
    db.add(EconomicEvent(title=title, impact="high", currency="USD",
                         affected_symbols=["GOLD"], event_time=when,
                         actual=actual, previous=previous, expected=expected))
    db.commit()


class TestEveryIndicatorGetsARow:
    def test_an_indicator_with_no_stored_release_still_appears(self, db):
        """The defect: a thin calendar rendered as a thin page.

        The row is what tells the reader the number is missing. Dropping it
        made the absence itself invisible.
        """
        b = ms.board(db)
        labels = [r["label"] for c in b["categories"] for r in c["rows"]]
        assert "Non-Farm Payrolls" in labels
        assert len(labels) == len({*labels}), "an indicator appears twice"

    def test_the_four_states_are_distinguished(self, db):
        now = _now()
        _event(db, "T548 Non-Farm Payrolls", now - timedelta(days=2),
               actual="150K", previous="120K")
        _event(db, "T548 CPI", now + timedelta(days=2))          # scheduled
        _event(db, "T548 ISM Manufacturing", now - timedelta(days=1))  # passed, no figure
        b = ms.board(db)
        state = {r["label"]: r["state"] for c in b["categories"] for r in c["rows"]}
        assert state["Non-Farm Payrolls"] == ms.RELEASED
        assert state["CPI"] == ms.SCHEDULED
        assert state["ISM Manufacturing"] == ms.NO_FIGURE
        assert state["NAHB Housing Market Index"] == ms.NOT_IN_WINDOW

    def test_a_scheduled_release_is_not_a_missing_number(self, db):
        """"Not out yet" and "we never got it" are different facts, and the
        second is the only one that is anybody's fault."""
        _event(db, "T548 CPI", _now() + timedelta(days=2))
        row = next(r for c in ms.board(db)["categories"] for r in c["rows"]
                   if r["label"] == "CPI")
        assert row["state"] == ms.SCHEDULED
        assert "not released yet" in row["state_note"]
        assert row["vs_previous"] == ms.UNKNOWN, "nothing to compare yet"

    def test_a_scheduled_row_never_votes(self, db):
        """A future release must not move a verdict. It has no figure."""
        _event(db, "T548 CPI", _now() + timedelta(days=2), previous="2.4")
        cat = next(c for c in ms.board(db)["categories"] if c["name"] == "Inflation")
        assert cat["n"] == 0 and cat["verdict"] == ms.UNKNOWN

    def test_coverage_says_how_much_of_the_board_is_real(self, db):
        cov = ms.board(db)["coverage"]
        assert cov["indicators"] > 20
        assert sum(cov["by_state"].values()) == cov["indicators"]
        assert 0 <= cov["released_pct"] <= 100


class TestTheCallRefusesOnThinEvidence:
    def _board(self, verdicts):
        return {"categories": [{"name": f"c{i}", "verdict": v, "n": 1 if v != ms.UNKNOWN else 0}
                               for i, v in enumerate(verdicts)]}

    def test_too_few_voting_categories_is_unknown_not_neutral(self):
        """The distinction the whole rule turns on: NEUTRAL is a reading,
        UNKNOWN is the absence of one."""
        call = ms.predict(self._board([ms.BULLISH, ms.UNKNOWN, ms.UNKNOWN,
                                       ms.UNKNOWN, ms.UNKNOWN]))
        assert call["direction"] == ms.PRED_UNKNOWN
        assert "UNKNOWN is the answer, not NEUTRAL" in call["basis"]

    def test_a_balanced_board_is_neutral(self):
        call = ms.predict(self._board([ms.BULLISH, ms.BEARISH, ms.NEUTRAL]))
        assert call["direction"] == ms.PRED_NEUTRAL

    @pytest.mark.parametrize("verdicts,expected", [
        ([ms.BULLISH, ms.BULLISH, ms.BEARISH], ms.USD_UP),          # 2-1 of 3
        ([ms.BEARISH, ms.BEARISH, ms.BULLISH], ms.USD_DOWN),
        ([ms.BULLISH]*4 + [ms.BEARISH], ms.USD_UP),                 # 4-1 of 5
        ([ms.BULLISH]*3 + [ms.BEARISH]*2, ms.PRED_NEUTRAL),         # 3-2 of 5
    ])
    def test_the_edge_fires_where_it_was_documented_to(self, verdicts, expected):
        assert ms.predict(self._board(verdicts))["direction"] == expected

    def test_confidence_is_completeness_not_certainty(self):
        """It counts categories carrying a figure, and nothing else.

        Two boards with identical coverage and opposite amounts of agreement
        must report the same confidence: a lopsided board is not a
        better-evidenced one, it is a more one-sided one, and conflating
        those is how a confidence number starts meaning "how sure it feels".
        """
        unanimous = ms.predict(self._board([ms.BULLISH] * 5))
        split = ms.predict(self._board([ms.BULLISH, ms.BEARISH, ms.NEUTRAL,
                                        ms.BULLISH, ms.BEARISH]))
        assert unanimous["confidence"] == split["confidence"] == 1.0
        assert unanimous["direction"] == ms.USD_UP
        assert split["direction"] == ms.PRED_NEUTRAL

    def test_coverage_moves_confidence_and_only_coverage_does(self):
        thin = ms.predict(self._board([ms.BULLISH, ms.BULLISH, ms.BEARISH,
                                       ms.UNKNOWN, ms.UNKNOWN]))
        full = ms.predict(self._board([ms.BULLISH] * 4 + [ms.BEARISH]))
        assert thin["confidence"] == 0.6 and full["confidence"] == 1.0
        assert thin["direction"] == full["direction"] == ms.USD_UP

    def test_a_neutral_category_dilutes_the_lean(self):
        """Deliberate, and worth pinning: a category reading "unchanged" is
        evidence of no move, so it votes and pulls toward NEUTRAL. 2-1 of
        three fires; the same 2-1 beside two flat categories does not.
        """
        lean = self._board([ms.BULLISH, ms.BULLISH, ms.BEARISH])
        diluted = self._board([ms.BULLISH, ms.BULLISH, ms.BEARISH,
                               ms.NEUTRAL, ms.NEUTRAL])
        assert ms.predict(lean)["direction"] == ms.USD_UP
        assert ms.predict(diluted)["direction"] == ms.PRED_NEUTRAL

    def test_each_category_votes_once_however_many_rows_it_has(self):
        """Five housing prints must not outvote one payrolls print."""
        many = {"categories": [{"name": "housing", "verdict": ms.BULLISH, "n": 9},
                               {"name": "labor", "verdict": ms.BEARISH, "n": 1},
                               {"name": "cpi", "verdict": ms.BEARISH, "n": 1}]}
        assert ms.predict(many)["direction"] == ms.USD_DOWN


class TestScoringIsHonestOrItDoesNotHappen:
    def _dxy(self, db, when, close):
        db.add(Candle(symbol="DXY", tf="1d", ts=when, open=close, high=close,
                      low=close, close=close, volume=0, source="t548"))
        db.commit()

    def _pending(self, db, direction, ref, made, resolves):
        row = MacroPrediction(rule=ms.PREDICTION_RULE, made_at=made, resolves_at=resolves,
                              direction=direction, confidence=1.0, basis="test",
                              inputs={}, outcome=ms.PENDING, ref_price=ref)
        db.add(row)
        db.commit()
        return row

    def test_a_call_with_no_settle_price_is_unscorable_not_wrong(self, db):
        """The refusal IS the record. Scoring against a price that does not
        exist would be inventing the evidence that judges us."""
        now = _now()
        self._pending(db, ms.USD_UP, 100.0, now - timedelta(days=8), now - timedelta(days=1))
        assert ms.score_due(db) == 1
        row = db.query(MacroPrediction).first()
        assert row.outcome == ms.UNSCORABLE
        assert "no stored DXY" in row.outcome_note

    def test_a_correct_call_is_a_hit(self, db):
        now = _now()
        self._dxy(db, now - timedelta(days=1), 102.0)
        self._pending(db, ms.USD_UP, 100.0, now - timedelta(days=8), now - timedelta(hours=2))
        ms.score_due(db)
        row = db.query(MacroPrediction).first()
        assert row.outcome == ms.HIT and row.settle_price == 102.0

    def test_a_wrong_call_is_a_miss_and_is_kept(self, db):
        """Being wrong has to be as visible as being right, or the hit rate
        is a count of the calls somebody chose to remember."""
        now = _now()
        self._dxy(db, now - timedelta(days=1), 97.0)
        self._pending(db, ms.USD_UP, 100.0, now - timedelta(days=8), now - timedelta(hours=2))
        ms.score_due(db)
        assert db.query(MacroPrediction).first().outcome == ms.MISS

    def test_a_move_inside_the_noise_band_is_flat_not_a_hit(self, db):
        """Scoring noise as a hit is how an accuracy figure becomes a lie."""
        now = _now()
        self._dxy(db, now - timedelta(days=1), 100.05)   # +0.05%, under 0.15%
        self._pending(db, ms.USD_UP, 100.0, now - timedelta(days=8), now - timedelta(hours=2))
        ms.score_due(db)
        row = db.query(MacroPrediction).first()
        assert row.outcome == ms.FLAT
        assert "noise band" in row.outcome_note

    def test_an_unknown_call_is_never_scored(self, db):
        now = _now()
        self._dxy(db, now - timedelta(days=1), 105.0)
        self._pending(db, ms.PRED_UNKNOWN, 100.0, now - timedelta(days=8),
                      now - timedelta(hours=2))
        ms.score_due(db)
        row = db.query(MacroPrediction).first()
        assert row.outcome == ms.UNSCORABLE
        assert "nothing to be right or wrong about" in row.outcome_note

    def test_a_call_whose_horizon_is_open_is_left_alone(self, db):
        now = _now()
        self._pending(db, ms.USD_UP, 100.0, now, now + timedelta(days=7))
        assert ms.score_due(db) == 0
        assert db.query(MacroPrediction).first().outcome == ms.PENDING

    def test_only_one_call_is_recorded_per_horizon(self, db):
        """Otherwise the table fills with the same call and its accuracy
        becomes a count of page views."""
        assert ms.record(db) is not None
        assert ms.record(db) is None
        assert db.query(MacroPrediction).count() == 1


class TestTheScoreboardStatesWhatItsNIsWorth:
    def test_a_small_sample_is_labelled_luck(self, db):
        now = _now()
        for i in range(3):
            db.add(MacroPrediction(rule=ms.PREDICTION_RULE, made_at=now - timedelta(days=i),
                                   resolves_at=now, direction=ms.USD_UP, confidence=1.0,
                                   basis="", inputs={}, outcome=ms.HIT))
        db.commit()
        a = ms.accuracy(db)
        assert a["n"] == 3 and a["hit_rate"] == 100
        assert "n<20 is luck" in a["verdict"], "100% of three is a coin, and must say so"

    def test_unscorable_and_flat_never_inflate_the_rate(self, db):
        now = _now()
        for outcome in (ms.HIT, ms.MISS, ms.UNSCORABLE, ms.FLAT, ms.PENDING):
            db.add(MacroPrediction(rule=ms.PREDICTION_RULE, made_at=now, resolves_at=now,
                                   direction=ms.USD_UP, confidence=1.0, basis="",
                                   inputs={}, outcome=outcome))
        db.commit()
        a = ms.accuracy(db)
        assert a["n"] == 2 and a["hit_rate"] == 50
        assert a["unscorable"] == 1 and a["flat"] == 1 and a["pending"] == 1


class TestThePageAndTheMove:
    def test_desk_macro_redirects_to_macro(self, user_client):
        r = user_client.get("/desk/macro", follow_redirects=False)
        assert r.status_code == 308 and r.headers["location"] == "/macro"

    def test_the_macro_page_carries_board_call_and_record(self, user_client):
        page = user_client.get("/macro")
        assert page.status_code == 200
        assert "Macro &amp; News" in page.text or "Macro & News" in page.text
        assert "Macro scorecard" in page.text and "USD call" in page.text
        assert "Coverage" in page.text
        assert "It decides nothing" in page.text
        assert "do not consult this page" in page.text

    def test_the_page_says_confidence_is_not_certainty(self, user_client):
        assert "Not certainty" in user_client.get("/macro").text
