"""v5.50 — the news the calendar cannot carry.

Shyam pasted breaking news about an Iranian alert and asked why the desk
knew nothing. It could not: the only feed was the economic calendar, and a
war is not a data release. So on the most dangerous day of the year the
headline line was structurally blind, and looked calm while being blind.

The headlines in REAL below are the ones he actually pasted. They are the
specification: a classifier that reads them as OTHER has failed, whatever
else it does. The first pass did exactly that — "Iran issues Code 100, its
highest armed forces alert" matched nothing, because the patterns said
"military alert" and the world said "armed forces alert".
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from app.database import SessionLocal
from app.models.trading import GeoEvent
from app.services import geo_news as gn


def _now():
    return datetime.now(timezone.utc)


REAL = {
    "iran_alert": "IRAN ISSUES CODE 100, ITS HIGHEST ARMED FORCES ALERT",
    "state_dept": "The US State Department issued security alerts for the entire Middle East",
    "houthis": ("US preparing to launch a major strike on the Houthis after the Iranian "
                "terror proxy struck critical oil infrastructure in Saudi Arabia"),
    "trump": "Trump on Iran: do I want to go in and annihilate them?",
}


@pytest.fixture
def db(client):
    s = SessionLocal()
    yield s
    s.query(GeoEvent).filter(GeoEvent.source == "t550").delete(synchronize_session=False)
    s.commit()
    s.close()


def _add(db, headline, minutes_ago=10, url=None, source="t550"):
    now = _now()
    db.add(GeoEvent(headline=headline, source=source,
                    url=url or f"https://t550.example/{abs(hash(headline))}",
                    published_at=now - timedelta(minutes=minutes_ago), fetched_at=now,
                    **{k: v for k, v in (
                        ("category", gn.classify(headline)["category"]),
                        ("severity", gn.classify(headline)["severity"]),
                        ("direction", gn.classify(headline)["direction"]),
                        ("affected_symbols", gn.classify(headline)["symbols"]),
                        ("mapping_note", gn.classify(headline)["note"]))}))
    db.commit()


class TestItReadsTheHeadlinesThatPromptedIt:
    @pytest.mark.parametrize("key", sorted(REAL))
    def test_every_real_headline_is_recognised_as_conflict(self, key):
        """The specification. OTHER here is the failure this file exists for."""
        c = gn.classify(REAL[key])
        assert c["category"] == "CONFLICT", f"{key} read as {c['category']}"
        assert c["severity"] == gn.HIGH
        assert "GOLD" in c["symbols"] and "OIL" in c["symbols"]

    def test_the_matched_words_are_recorded_on_the_row(self):
        """A classification nobody can audit is a guess with a label."""
        c = gn.classify(REAL["iran_alert"])
        assert c["matched"] and c["note"]
        assert "CONFLICT" in c["note"]

    def test_a_ceasefire_flips_the_direction_without_changing_the_category(self):
        """The case a bag of keywords gets wrong: 'Israel and Iran agree
        ceasefire' shares its words with 'Israel strikes Iran'."""
        c = gn.classify("Israel and Iran agree ceasefire after overnight talks")
        assert c["category"] == "CONFLICT"
        assert c["direction"] == gn.RISK_ON
        assert "de-escalation" in c["note"]

    def test_escalation_words_raise_severity(self):
        c = gn.classify("Sanctions on exports escalate as state of emergency declared")
        assert c["severity"] == gn.HIGH        # SANCTIONS is MEDIUM at rest

    def test_ordinary_news_attaches_to_nothing_rather_than_everything(self):
        for boring in ("Fed holds rates steady at September meeting",
                       "Local bakery wins national award",
                       "Quarterly earnings beat expectations"):
            c = gn.classify(boring)
            assert c["category"] == "OTHER" and c["symbols"] == []

    def test_an_ambiguous_headline_is_left_alone(self):
        """"Netanyahu cuts short US trip" is a signal to a human and has no
        conflict word in it. Under-matching is the right failure: a wrong
        attachment is worse than a missing one."""
        assert gn.classify("Netanyahu cuts short US trip, returns to Israel")["symbols"] == []


class TestTheConventionIsStatedNotMeasured:
    def test_risk_off_lifts_gold_and_sinks_indices(self):
        assert gn.bias_for("GOLD", gn.RISK_OFF)[0] == "BULLISH"
        assert gn.bias_for("OIL", gn.RISK_OFF)[0] == "BULLISH"
        assert gn.bias_for("US100", gn.RISK_OFF)[0] == "BEARISH"

    def test_risk_on_is_the_mirror(self):
        assert gn.bias_for("GOLD", gn.RISK_ON)[0] == "BEARISH"
        assert gn.bias_for("US100", gn.RISK_ON)[0] == "BULLISH"

    def test_an_asset_with_no_stated_convention_gets_unknown(self):
        """Never borrowed from a neighbour."""
        bias, why = gn.bias_for("XAUXAG", gn.RISK_OFF)
        assert bias == "UNKNOWN" and "no stated risk convention" in why

    def test_the_row_says_it_is_a_convention(self):
        _bias, why = gn.bias_for("GOLD", gn.RISK_OFF)
        assert "STATED convention" in why and "not validated" in why


class TestStorage:
    def test_the_same_url_is_stored_once(self, db):
        """Three publishers covering one event are three rows; one publisher
        re-posting is one. Counting a story twice makes an event look like
        a pattern."""
        item = {"headline": REAL["iran_alert"], "source": "t550",
                "url": "https://t550.example/same"}
        assert gn.store(db, [item])["stored"] == 1
        second = gn.store(db, [item])
        assert second["stored"] == 0 and second["duplicate"] == 1

    def test_a_headline_with_no_url_still_gets_a_stable_key(self, db):
        r = gn.store(db, [{"headline": REAL["trump"], "source": "t550"}])
        assert r["stored"] == 1
        again = gn.store(db, [{"headline": REAL["trump"], "source": "t550"}])
        assert again["duplicate"] == 1, "the same headline twice is one story"

    def test_an_empty_headline_is_skipped_not_stored_blank(self, db):
        assert gn.store(db, [{"headline": "", "url": "x"}])["skipped"] == 1


class TestTheFeedsOwnHonesty:
    def test_a_feed_that_never_ran_is_unknown_not_quiet(self, db):
        """The exact failure this module was built to fix, now named."""
        db.query(GeoEvent).delete()
        db.commit()
        state = gn.feed_state(db)
        assert state["state"] == "UNKNOWN"
        assert "not a quiet world" in state["note"]

    def test_a_stale_feed_is_stale_not_calm(self, db):
        old = _now() - timedelta(hours=gn.FEED_MAX_AGE_H + 2)
        db.add(GeoEvent(headline="old", source="t550", url="https://t550.example/old",
                        published_at=old, fetched_at=old, category="CONFLICT",
                        severity="HIGH", affected_symbols=["GOLD"], mapping_note=""))
        db.commit()
        state = gn.feed_state(db)
        assert state["state"] == "STALE" and "not as calm" in state["note"]

    def test_a_fresh_post_is_live(self, db):
        _add(db, REAL["iran_alert"])
        assert gn.feed_state(db)["state"] == "LIVE"


class TestPerAssetAndPrecedence:
    def test_only_the_assets_the_rule_names_get_it(self, db):
        _add(db, REAL["houthis"])
        assert gn.for_symbol(db, "GOLD") is not None
        assert gn.for_symbol(db, "EURUSD") is None, "not in the CONFLICT symbol list"

    def test_high_outranks_a_nearer_low(self, db):
        # "Flooding near a refinery" was the first draft of the LOW item here
        # and it is not LOW: "refinery" is ENERGY/HIGH and "evacuation" raises
        # severity, both correctly. A genuine LOW is a disaster with no energy
        # word and no escalation word in it.
        _add(db, "Earthquake reported off the coast", minutes_ago=2)
        _add(db, REAL["iran_alert"], minutes_ago=200)
        assert gn.classify("Earthquake reported off the coast")["severity"] == gn.LOW
        assert "CODE 100" in gn.for_symbol(db, "OIL").headline

    def test_a_stale_headline_is_not_the_current_situation(self, db):
        _add(db, REAL["iran_alert"], minutes_ago=(gn.FRESH_H + 2) * 60)
        assert gn.for_symbol(db, "GOLD") is None

    def test_a_severe_headline_is_not_hidden_by_an_equally_severe_figure(self, db):
        """The tie this file found.

        The first rule was `geo > calendar`, and the seeded database has a
        HIGH calendar event for GOLD — so a HIGH war headline lost the tie
        and never showed, which is the blindness the whole arm exists to
        end. A tie now goes to the headline, because the calendar item
        already appears in three other places on this desk and the
        geopolitical one has no other home. The figure is carried beneath
        it, never hidden.
        """
        from app.services.news_lens import headline_for

        _add(db, REAL["iran_alert"])
        out = headline_for(db, "GOLD")
        assert out["shown"]["kind"] == "HEADLINE"
        assert "CODE 100" in out["shown"]["title"]
        assert out["calendar"]["present"] is True, "the figure is still carried"
        assert out["calendar"]["impact"] == "HIGH", "this is the tie, not a win"

    def test_the_shown_line_always_says_which_kind_of_claim_it_is(self, db):
        from app.services.news_lens import headline_for

        _add(db, REAL["iran_alert"])
        out = headline_for(db, "GOLD")
        assert out["shown"]["kind"] in ("FIGURE", "HEADLINE")
        assert "INFERENCE" in out["geo"]["authority"]
        assert "arithmetic" in out["calendar"]["authority"]

    def test_two_assets_do_not_share_a_geopolitical_headline_either(self, db):
        _add(db, "Earthquake reported off the coast")
        assert gn.for_symbol(db, "OIL") is not None
        assert gn.for_symbol(db, "US100") is None


class TestTheIngestEndpoint:
    def test_it_needs_the_brain_secret(self, client):
        assert client.post("/webhooks/brain/geonews", json={"items": []}).status_code == 401

    def test_it_stores_and_classifies(self, client, db):
        from tests.test_milestone2 import H

        r = client.post("/webhooks/brain/geonews", headers=H, json={"items": [
            {"headline": REAL["iran_alert"], "source": "t550",
             "url": "https://t550.example/ingest"}]})
        assert r.status_code == 200 and r.json()["stored"] == 1
        row = db.query(GeoEvent).filter(GeoEvent.url == "https://t550.example/ingest").first()
        assert row.category == "CONFLICT" and row.severity == "HIGH"
        assert "GOLD" in row.affected_symbols


class TestTheDeskShowsIt:
    def test_the_desk_renders_a_geopolitical_headline(self, db, user_client):
        from app.models.trading import Candle

        try:
            db.add(Candle(symbol="GOLD", tf="15m", ts=_now() - timedelta(minutes=30),
                          open=4200, high=4205, low=4195, close=4201,
                          volume=1, source="t550c"))
            db.commit()
            _add(db, REAL["iran_alert"])

            # v5.58 — the headline lives on /news now. The desk was
            # rendering the full feed, which pushed levels and the
            # production plan below the fold; it keeps a summary and a
            # link. So the desk is asserted for the SUMMARY...
            page = user_client.get("/desk/context?symbol=GOLD")
            assert page.status_code == 200
            assert "📰 NEWS CONTEXT" in page.text
            assert "View News" in page.text
            assert "CODE 100" not in page.text, \
                "the desk must not carry headline text — one parser only"

            # ...and the evidence page for the headline itself.
            news = user_client.get("/news?symbol=GOLD")
            assert news.status_code == 200
            assert "CODE 100" in news.text and "CONFLICT" in news.text
            assert "MARKET DIRECTION" in news.text
        finally:
            # UNCONDITIONAL. When this cleanup sat after the asserts, a
            # failure here leaked a GOLD candle into another file's count
            # and turned one broken test into two.
            db.query(Candle).filter(Candle.source == "t550c").delete(
                synchronize_session=False)
            db.commit()


class TestTheRuleTablesAgreeWithEachOther:
    """Found on the box, 2026-09-20, and this is the class-level fix.

    BTC shipped with a stated risk convention and appeared in no category's
    symbol list, so no headline could ever reach it — the desk showed BTC
    the calendar and nothing else, and the convention sat there looking like
    coverage. **A dead entry in a rules table is worse than a missing one**,
    because a missing one is visibly missing.
    """

    def test_every_asset_with_a_convention_can_actually_receive_one(self):
        named = {s for _c, _sev, syms, _p in gn.CATEGORIES for s in syms}
        stranded = sorted(set(gn.RISK_OFF_BIAS) - named)
        assert stranded == [], (
            f"{stranded} have a stated risk convention but appear in no "
            "category, so a geopolitical headline can never attach to them"
        )

    def test_every_asset_a_category_names_has_a_stated_convention(self):
        """The other direction: a category that maps to an asset with no
        convention would attach a headline and then say UNKNOWN about it,
        which is a row that costs attention and carries nothing."""
        named = {s for _c, _sev, syms, _p in gn.CATEGORIES for s in syms}
        assert sorted(named - set(gn.RISK_OFF_BIAS)) == []

    def test_btc_gets_a_conflict_headline(self, db):
        _add(db, REAL["iran_alert"])
        row = gn.for_symbol(db, "BTC")
        assert row is not None, "the exact gap the box found"
        assert gn.bias_for("BTC", gn.RISK_OFF)[0] == "BEARISH"


class TestTheShippedFeedListIsOneThatAnswered:
    def test_no_default_feed_is_one_the_box_proved_dead(self):
        """Reuters' agency feed answered 404 and the rsshub AP mirror 403 on
        the only machine that has ever run this. A default that fails there
        is not a default — it is a line in a log the operator learns to
        ignore, which is how a real failure later goes unread.
        """
        urls = " ".join(u for _n, u in gn.DEFAULT_FEEDS)
        assert "reutersagency.com" not in urls
        assert "rsshub.app" not in urls

    def test_the_defaults_are_the_two_that_returned_headlines(self):
        names = {n for n, _u in gn.DEFAULT_FEEDS}
        assert names == {"Al Jazeera", "BBC World"}

    def test_an_operator_can_still_add_their_own(self, monkeypatch):
        monkeypatch.setenv("BB_GEO_FEEDS", "Mine|https://example.test/rss.xml")
        assert gn.feeds() == [("Mine", "https://example.test/rss.xml")]

    def test_a_malformed_override_falls_back_rather_than_emptying_the_list(
        self, monkeypatch
    ):
        """An unparseable override must not silently leave the fetcher with
        nothing to read — that is a quiet feed again, by configuration."""
        monkeypatch.setenv("BB_GEO_FEEDS", "no-pipe-here")
        assert gn.feeds() == gn.DEFAULT_FEEDS
