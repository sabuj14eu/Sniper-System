"""v5.53 — the conflict word that was describing the past.

Shyam's desk showed, against BTC:

    HEADLINE · HIGH · CONFLICT
    "Gaza's children return to classrooms after years of Israeli attacks"
    bias BEARISH

The headline is about schools reopening. It matched `attacks`, which sits
in a subordinate clause naming the background, and a keyword matcher
cannot see a clause. The module's own docstring had predicted exactly this
— "it cannot read a sentence, only spot a word" — and the disclosure was
printed faithfully underneath. A correct label on a wrong bias is still a
wrong bias.

THE FIX IS NOT A SECOND GUESS. This is not a de-escalation story either;
"after years of attacks" asserts nothing about anything easing. What a
retrospective marker establishes is narrower and objective: the matched
word may not refer to a current event, and this classifier cannot tell.
So the direction becomes UNCLEAR — not RISK_ON — the severity is capped,
and UNKNOWN ≠ any direction (Freshness Law).
"""
from datetime import datetime, timedelta, timezone

import pytest

H = {"X-Brain-Secret": "test-brain-secret"}

GAZA = "Gaza’s children return to classrooms after years of Israeli attacks"

# Every URL this file stores carries this marker, and the fixture below
# removes exactly those rows.
#
# WHY IT IS A FIXTURE AND NOT A LINE AT THE END OF EACH TEST. A CONFLICT
# headline attaches to GOLD, SILVER, OIL, US100, US30 AND BTC — so a row
# stored here for a BTC assertion becomes the NEWEST GOLD headline in the
# shared database, and `for_symbol("GOLD")` hands it to whichever test runs
# next. That is how the first version of this file broke four tests in
# three other files, one of them by aborting a desk test before its own
# candle cleanup could run. Teardown that only happens when the test passes
# is not teardown.
MARKER = "geo553"


@pytest.fixture(autouse=True)
def _no_leaked_headlines(client):
    from app.database import SessionLocal
    from app.models.trading import EconomicEvent, GeoEvent

    def purge():
        db = SessionLocal()
        try:
            db.query(GeoEvent).filter(GeoEvent.url.contains(MARKER)).delete(
                synchronize_session=False)
            # The calendar row below carries the same marker in its title
            # and affects BTC, so it would become another test's headline.
            db.query(EconomicEvent).filter(
                EconomicEvent.title.contains(MARKER.upper())).delete(
                synchronize_session=False)
            db.commit()
        finally:
            db.close()

    purge()
    yield
    purge()


def test_the_headline_from_the_desk_no_longer_produces_a_direction():
    from app.services.geo_news import HIGH, UNCLEAR, bias_for, classify

    c = classify(GAZA)
    assert c["category"] == "CONFLICT", "it is still conflict NEWS — only the tense changed"
    assert c["direction"] == UNCLEAR
    assert c["severity"] != HIGH, "an event we cannot date is not an emergency"
    assert "retrospective" in c["note"] and "PAST" in c["note"]

    bias, why = bias_for("BTC", c["direction"])
    assert bias == "UNKNOWN"
    # The reason must be the real one. BTC HAS a stated convention; what
    # was missing is the direction to look it up with.
    assert "could not be read" in why
    assert "no stated risk convention" not in why


def test_a_live_attack_is_untouched():
    """The whole module exists to catch these. Nothing above may dull it."""
    from app.services.geo_news import HIGH, RISK_OFF, classify

    for live in [
        "Israel strikes Iranian nuclear facility",
        "Iran issues Code 100, its highest armed forces alert",
        "Missile attack on oil tanker in Strait of Hormuz",
        "Russia launches drone attack on Kyiv",
    ]:
        c = classify(live)
        assert c["direction"] == RISK_OFF, live
        assert c["severity"] == HIGH, live


def test_a_present_tense_claim_outranks_a_retrospective_marker():
    """"Ceasefire holds after years of war" is a ceasefire.

    Escalation and de-escalation words assert something about NOW, so
    either settles the tense. Only a headline making no present-tense
    claim is decided by the retrospective marker.
    """
    from app.services.geo_news import RISK_OFF, RISK_ON, UNCLEAR, classify

    assert classify("Ceasefire holds after years of war in Gaza")["direction"] == RISK_ON
    assert classify("Conflict escalates after months of strikes")["direction"] == RISK_OFF
    assert classify("Documentary remembers the bombing campaign")["direction"] == UNCLEAR


def test_the_direction_survives_the_database(client):
    """It used to be recovered by grepping the note, which could not carry
    a third state: UNCLEAR came back RISK_OFF — an unreadable headline
    resolving to a confident side, the one outcome it must never produce.
    """
    from app.database import SessionLocal
    from app.models.trading import GeoEvent
    from app.services.geo_news import UNCLEAR, store
    from app.services.news_lens import _geo_direction

    db = SessionLocal()
    try:
        store(db, [{"headline": GAZA, "source": "Al Jazeera",
                    "url": f"https://example.test/{MARKER}-gaza",
                    "published_at": datetime.now(timezone.utc).isoformat()}])
        row = db.query(GeoEvent).filter(
            GeoEvent.url == f"https://example.test/{MARKER}-gaza").one()
        assert row.direction == UNCLEAR
        assert _geo_direction(row) == UNCLEAR
    finally:
        db.close()


def test_a_row_written_before_the_column_still_reads(client):
    """Pre-migration rows have no value. They fall back to the old reading
    once, rather than being guessed at or crashing the desk."""
    from app.database import SessionLocal
    from app.models.trading import GeoEvent
    from app.services.news_lens import _geo_direction

    db = SessionLocal()
    try:
        row = GeoEvent(headline="old row", source="x",
                       url=f"https://example.test/{MARKER}-old",
                       published_at=datetime.now(timezone.utc),
                       fetched_at=datetime.now(timezone.utc),
                       category="CONFLICT", severity="HIGH",
                       affected_symbols=["BTC"],
                       mapping_note="matched war → CONFLICT/HIGH")
        row.direction = None
        assert _geo_direction(row) == "RISK_OFF"
        row.direction = ""
        assert _geo_direction(row) == "RISK_OFF"
    finally:
        db.close()


def test_no_verdict_and_an_unreadable_verdict_are_different_facts(client):
    """The column is NULL by default, and that is the whole point.

    The first version defaulted it to "UNCLEAR", which made *no verdict was
    ever stored* and *the classifier read this and could not tell* the same
    word. One word carrying two facts is the fault this repo hunts, and it
    broke immediately: every row written by a helper that predated the
    column arrived as UNCLEAR, so a Code 100 alert — RISK_OFF, HIGH, as
    unambiguous as this feed gets — was read as unreadable and dropped
    behind a calendar figure.

    An absence is read through the labelled fallback. A stored UNCLEAR is a
    finding and is obeyed.
    """
    from app.models.trading import GeoEvent
    from app.services.news_lens import _geo_direction

    col = GeoEvent.__table__.c.direction
    assert col.nullable, "direction must be NULL-able: absence is not a verdict"
    assert col.default is None or getattr(col.default, "arg", None) is None, \
        "a default verdict would make every unwritten row look classified"

    note = "matched war → CONFLICT/HIGH"
    absent = GeoEvent(headline="h", source="s", url="u", category="CONFLICT",
                      severity="HIGH", mapping_note=note)
    absent.direction = None
    assert _geo_direction(absent) == "RISK_OFF", "absence falls back to the note"

    found = GeoEvent(headline="h", source="s", url="u", category="CONFLICT",
                     severity="MEDIUM", mapping_note=note)
    found.direction = "UNCLEAR"
    assert _geo_direction(found) == "UNCLEAR", "a stored UNCLEAR is a finding, not an absence"


def test_an_unreadable_headline_never_displaces_a_released_figure(client):
    """Severity ranks importance; it does not make an unreadable line worth
    more than an arithmetic one. A geo row at bias UNKNOWN is listed, never
    promoted over a figure."""
    from app.database import SessionLocal
    from app.services.news_lens import headline_for

    now = datetime.now(timezone.utc)
    r = client.post("/webhooks/brain/news", headers=H, json={"events": [{
        "title": f"Retail Sales m/m {MARKER.upper()}", "impact": "high", "currency": "USD",
        "affected_symbols": ["BTC"],
        "event_time": (now + timedelta(hours=3)).isoformat(),
        "actual": "", "previous": "0.2%", "forecast": "0.4%"}]})
    assert r.status_code == 200
    db = SessionLocal()
    try:
        from app.services.geo_news import store
        store(db, [{"headline": "Rebuilding after years of attacks begins in Gaza",
                    "source": "BBC World", "url": f"https://example.test/{MARKER}-rebuild",
                    "published_at": (now - timedelta(minutes=5)).isoformat()}], now=now)
        out = headline_for(db, "BTC", now=now)
        assert out["geo"] is not None and out["geo"]["bias"] == "UNKNOWN"
        assert out["shown"]["kind"] == "FIGURE", \
            "an UNKNOWN-bias headline must not be the line shown over a calendar figure"
    finally:
        db.close()


def test_the_retrospective_list_stays_narrow():
    """A miss costs a labelled UNKNOWN; over-matching costs the Code 100
    headline. These are the live headlines this module was built for, and
    none of them may contain a retrospective marker."""
    from app.services.geo_news import RETROSPECTIVE, _hits

    for live in [
        "Iran issues Code 100, its highest armed forces alert",
        "Israel strikes Iranian nuclear facility",
        "State Department warns Americans to leave the region",
        "Trump cancels Camp David trip amid security alert",
        "Oil refinery hit by drone attack",
    ]:
        assert not _hits(live, RETROSPECTIVE), f"over-matched: {live}"


# ── v5.55 — A TOPIC WORD IS NOT AN EVENT ────────────────────────────────
# "Postponing the future: War and inflation redraw marriage terms in Iran"
# matched `war`, scored CONFLICT/HIGH and put BULLISH on oil. It is a
# social feature about marriage customs. No retrospective marker, so the
# v5.53 branch could not help; the fault is a different shape.
#
# The distinction is objective and it is not "what the sentence means" —
# it is WHICH PATTERN MATCHED. Some of CONFLICT's words report an ACT
# (strike, missile, invasion); others merely name a SUBJECT (war, troops,
# nuclear, terror). A headline matching only subject words has reported no
# event, and a bias is a claim about a move.


def test_the_marriage_feature_no_longer_moves_oil():
    from app.services.geo_news import HIGH, UNCLEAR, bias_for, classify

    c = classify("Postponing the future: War and inflation redraw "
                 "marriage terms in Iran")
    assert c["category"] == "CONFLICT"
    assert c["direction"] == UNCLEAR
    assert c["severity"] != HIGH
    assert "NAMES A TOPIC" in c["note"]
    assert bias_for("OIL", c["direction"])[0] == "UNKNOWN"


def test_every_act_form_keeps_its_severity_and_side():
    """The trade this makes, stated as a test.

    Blinding the feed to a war declaration in order to silence a marriage
    feature would be a far worse bargain than the one it fixes. Each bare
    noun in WEAK_ALONE has its act-form listed in CATEGORIES, so a real
    event matches both and is lifted straight back out of the branch.
    """
    from app.services.geo_news import CRITICAL, HIGH, RISK_OFF, classify

    # v5.57 added CRITICAL above HIGH for events that change the state of
    # the system rather than move it. A declared war is one, so these two
    # moved up a step — the assertion is "at least HIGH", which is what
    # this test was ever really about.
    for live in [
        "Israel declares war on Iran",
        "Iran and Israel are at war",
        "Russia deploys troops to the border",
        "Russia sends troops across the border",
        "Nuclear test detected in the region",
        "Terror attack hits the capital",
        "Iran issues Code 100, its highest armed forces alert",
        "Israel strikes Iranian nuclear facility",
        "Missile attack on oil tanker in Strait of Hormuz",
    ]:
        c = classify(live)
        assert c["direction"] == RISK_OFF, live
        assert c["severity"] in (HIGH, CRITICAL), live


def test_a_bare_topic_word_alone_is_not_an_emergency():
    from app.services.geo_news import UNCLEAR, classify

    for topic in [
        "The economics of war, explained",
        "How nuclear power divides Europe",
        "Troops: a photo essay",
    ]:
        assert classify(topic)["direction"] == UNCLEAR, topic


def test_weak_alone_patterns_are_all_really_in_a_category():
    """A pattern in WEAK_ALONE that no category lists would silently do
    nothing — a rule that reads as coverage and is not, the same dead-entry
    fault BTC had in v5.50."""
    from app.services.geo_news import CATEGORIES, WEAK_ALONE

    listed = {p for _, _, _, pats in CATEGORIES for p in pats}
    assert not (WEAK_ALONE - listed), "WEAK_ALONE names a pattern no category uses"
