"""v5.58 — News page and Trade Desk separation.

THE COMPLAINT. The Trade Desk was rendering the full geopolitical feed:
several large cards of headlines, sources, reasons and conventions, on
the page whose job is levels and the validated production plan. **A
trading page that scrolls through news is a news page**, and the thing it
was built to show ends up below the fold.

THE ARCHITECTURE NOW:

    NEWS PAGE  collects · classifies · deduplicates · freshness-checks
               → exposes structured facts
    TRADE DESK reads the SUMMARY — counts and states, no headline text
    COUNCIL / PLANNER decides whether news changes the decision
    MT5        remains the only execution authority

The desk receiving no headline text is deliberate and tested: hand a page
a headline and sooner or later something on it will read it, and then
there are two classifiers whose answers can differ.
"""
from datetime import datetime, timedelta, timezone

import pytest

MARK = "np558"
MOSCOW = [
    ("Reuters", "Drone attack damages Moscow oil refinery, Russian officials say"),
    ("BBC World", "Moscow oil refinery damaged in drone attack"),
    ("Al Jazeera", "Russian refinery near Moscow damaged by drone attack"),
]


@pytest.fixture
def db(client):
    from app.database import SessionLocal
    from app.models.trading import GeoEvent

    def purge():
        s = SessionLocal()
        try:
            s.query(GeoEvent).filter(GeoEvent.url.contains(MARK)).delete(
                synchronize_session=False)
            s.commit()
        finally:
            s.close()

    purge()
    s = SessionLocal()
    yield s
    s.close()
    purge()


def _put(db, pairs, minutes_ago=15, now=None):
    from app.services.geo_news import store

    now = now or datetime.now(timezone.utc)
    return store(db, [{"headline": h, "source": src,
                       "url": f"https://{MARK}.test/{abs(hash((src, h)))}",
                       "published_at": (now - timedelta(minutes=minutes_ago)).isoformat()}
                      for src, h in pairs], now=now)


# ── 1. THE NEWS PAGE RENDERS THE STRUCTURED FACTS ───────────────────────

def test_the_news_page_shows_every_promised_field(db, user_client):
    _put(db, MOSCOW)
    page = user_client.get("/news?symbol=OIL")
    assert page.status_code == 200
    # NOT the Reuters wording specifically: the three filed in the same
    # minute and merge into one card, whose displayed headline is the
    # earliest (tie broken by source name). Asserting one publisher's
    # phrasing tests the tie-break, not the contract — so assert what all
    # three share.
    for expected in (
            "Moscow", "refinery", "drone",                # the merged headline
            "CONFLICT",                                   # event_type
            "Russia/Ukraine",                             # geography
            "Russia",                                     # entities
            "Reuters",                                    # sources
            "corroborated by 3 independent publishers",   # corroboration
            "CURRENT",                                    # freshness
            "HIGH",                                       # impact_class
            "DIRECT", "CONTEXT",                          # relevance classes
            "EVENT CONFIDENCE", "MARKET DIRECTION", "DIRECTION CONFIDENCE",
            "event_key",                                  # dedup info
            "Why:",                                       # evidence
    ):
        assert expected in page.text, expected


def test_the_news_page_lists_what_it_withheld(db, user_client):
    """The audit surface. A page that silently omits what it suppressed
    cannot be audited, and the whole point of the separation is that
    tomorrow this is easier to check."""
    now = datetime.now(timezone.utc)
    _put(db, [("Reuters", "Israel strikes Iranian nuclear facility")],
         minutes_ago=50 * 60, now=now)
    page = user_client.get("/news?symbol=GOLD")
    assert page.status_code == 200
    assert "HISTORICAL / WITHHELD" in page.text
    assert "Israel strikes Iranian nuclear facility" in page.text
    assert "never" in page.text and "Trade Desk" in page.text


# ── 2 & 4. THE DESK NO LONGER RENDERS THE FEED ─────────────────────────

def _track(s, symbol, source):
    from datetime import timedelta as td

    from app.models.trading import Candle

    now = datetime.now(timezone.utc).replace(second=0, microsecond=0)
    for i in range(3):
        s.add(Candle(symbol=symbol, tf="1h", ts=now - td(hours=i + 1),
                     open=70.0, high=71.0, low=69.0, close=70.5,
                     volume=1, source=source))
    s.commit()


def test_the_desk_shows_a_summary_and_no_headlines(db, user_client):
    from app.database import SessionLocal
    from app.models.trading import Candle

    s = SessionLocal()
    try:
        _track(s, "OIL", "t558")
        _put(db, MOSCOW)
        page = user_client.get("/desk/context?symbol=OIL")
        assert page.status_code == 200
        assert "📰 NEWS CONTEXT" in page.text
        assert "View News" in page.text
        # NOT the feed: no headline, no source list, no per-event reason.
        for absent in ("Drone attack damages Moscow oil refinery",
                       "corroborated by 3 independent publishers",
                       "EVENT CONFIDENCE"):
            assert absent not in page.text, absent
        assert "context only" in page.text
    finally:
        s.query(Candle).filter(Candle.source == "t558").delete(
            synchronize_session=False)
        s.commit()
        s.close()


def test_the_desk_still_shows_its_own_job(db, user_client):
    """The separation must not have removed what the desk is FOR."""
    from app.database import SessionLocal
    from app.models.trading import Candle

    s = SessionLocal()
    try:
        _track(s, "OIL", "t558b")
        page = user_client.get("/desk?symbol=OIL")
        assert page.status_code == 200
        for kept in ("Scalp", "Intraday", "Session", "Swing"):
            assert kept in page.text, kept
    finally:
        s.query(Candle).filter(Candle.source == "t558b").delete(
            synchronize_session=False)
        s.commit()
        s.close()


# ── 3. THE DESK CONSUMES THE CONTRACT ──────────────────────────────────

def test_the_summary_contract_has_every_promised_field(db):
    from app.services.news_facts import summary

    _put(db, MOSCOW)
    out = summary(db, "OIL")
    for key in ("news_coverage", "event_count", "current_event_count",
                "stale_event_count", "highest_impact",
                "affected_direct_assets", "affected_context_assets",
                "direction", "direction_confidence", "validated_direction"):
        assert key in out, key
    assert out["news_coverage"] == "COVERED"
    assert out["highest_impact"] == "HIGH"
    assert "OIL" in out["affected_direct_assets"]
    assert out["direction"] == "UNKNOWN" and out["validated_direction"] is False


def test_the_summary_carries_no_headline_text(db):
    """The structural reason a second parser cannot appear on the desk:
    there is nothing on the payload to parse."""
    from app.services.news_facts import summary

    _put(db, MOSCOW)
    blob = str(summary(db, "OIL"))
    # HEADLINE WORDS, not publisher names. v5.68 put feed-health counts
    # on this payload and they name the failing publishers — which is
    # the point of a health report and is not something a parser could
    # read as an event. What must stay absent is the article text.
    for word in ("Drone", "refinery", "Moscow", "damaged", "attack"):
        assert word not in blob, f"the desk contract leaks {word!r}"


def test_no_second_news_parser_exists_in_the_desk():
    """One classification pipeline. The desk router may read the summary
    and must not import the classifier or match on text itself."""
    import ast
    import pathlib

    tree = ast.parse(pathlib.Path("app/routers/intel.py").read_text())
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            assert node.module != "app.services.geo_news", \
                "intel.py imports the classifier — one pipeline only"

    # The block may DESCRIBE the pipeline (its scope line says the
    # classification is by keyword, which a reader needs). What it may not
    # do is reference the classifier's functions or its internal fields —
    # that is the difference between prose and a second parser, and the
    # first version of this assertion could not tell them apart.
    desk = pathlib.Path("app/templates/dash/_news_facts.html").read_text()
    for banned in ("classify(", "geo_news.", "CATEGORIES", "matched"):
        assert banned not in desk, f"the desk block references {banned!r}"


# ── 5. EVENT CONFIDENCE IS NOT DIRECTION CONFIDENCE ────────────────────

def test_high_event_confidence_never_becomes_high_direction_confidence(db):
    """"Confidence: HIGH" beside a market reads as "HIGH confidence this
    market rises". It never meant that — it means three publishers agree
    the event is real."""
    from app.services.news_facts import for_symbol, summary

    _put(db, MOSCOW)
    f = [x for x in for_symbol(db, "OIL")["facts"]
         if "refinery" in x["headline"].lower()][0]
    assert f["event_confidence"] == "HIGH"
    assert f["for_symbol"]["direction"] == "UNKNOWN"
    assert f["for_symbol"]["direction_confidence"] == "UNKNOWN"
    assert "NOTHING about any price" in f["event_confidence_means"]

    s = summary(db, "OIL")
    assert s["event_confidence"] == "HIGH"
    assert s["direction_confidence"] == "UNKNOWN"


def test_direction_confidence_is_unknown_not_low():
    """LOW would be a measurement on a weak sample. This is no sample at
    all, and LOW is the one that invites a reader to lean."""
    from app.services.news_facts import market_direction

    assert market_direction("CONFLICT", "GOLD")["direction_confidence"] == "UNKNOWN"


def test_the_page_renders_the_two_confidences_in_separate_boxes(db, user_client):
    _put(db, MOSCOW)
    page = user_client.get("/news?symbol=OIL").text
    i_event = page.index("EVENT CONFIDENCE")
    i_dir = page.index("DIRECTION CONFIDENCE")
    assert i_event != i_dir, "they must not be one field"
    assert "that the event is real" in page


# ── 6. THE OTHER / CONFLICT CONTRADICTION ──────────────────────────────

def test_a_rendered_fact_never_contradicts_its_own_evidence(db):
    """The bug: "HIGH OTHER" printed directly above "matched attack →
    CONFLICT/HIGH". The cause was a COLUMN DEFAULT of "OTHER" — a value
    the domain also uses to mean "the classifier found no rule" — so
    `event_type or category` could not fall through it.

    A column default may not be a value the domain also uses.
    """
    from app.models.trading import GeoEvent
    from app.services.news_facts import fact

    now = datetime.now(timezone.utc)
    # A row exactly as the box holds it before the backfill.
    row = GeoEvent(headline="Drone attack damages Moscow oil refinery",
                   source="Reuters", url=f"https://{MARK}.test/legacy",
                   published_at=now, fetched_at=now,
                   category="CONFLICT", severity="HIGH", direction="RISK_OFF",
                   affected_symbols=["OIL"],
                   mapping_note="matched attack → CONFLICT/HIGH")
    db.add(row)
    db.commit()
    f = fact(row, now, "OIL")
    assert f["event_type"] == "CONFLICT", "the type must match its own evidence"
    assert "CONFLICT" in f["evidence"]


def test_the_event_type_column_default_is_empty():
    """Empty means "never written". OTHER means "the classifier looked
    and found no rule". A default that is also a domain value reads as an
    answer — this is the third time in this table."""
    from app.models.trading import GeoEvent

    col = GeoEvent.__table__.c.event_type
    default = getattr(col.default, "arg", None)
    assert default in (None, ""), f"event_type defaults to {default!r}"


@pytest.mark.parametrize("headline,expect_type,at_least", [
    ("Drone attack damages Moscow oil refinery", "CONFLICT", "HIGH"),
    ("Russia launches drone attack on Kyiv", "CONFLICT", "HIGH"),
    ("Ukraine strikes Russian military base", "CONFLICT", "HIGH"),
    ("Houthi missile attack on tanker in the Red Sea", "CONFLICT", "HIGH"),
    ("Israel strikes Iranian nuclear facility", "CONFLICT", "HIGH"),
])
def test_real_conflict_headlines_classify_consistently(headline, expect_type, at_least):
    from app.services.geo_news import _SEV_ORDER, classify

    c = classify(headline)
    assert c["event_type"] == expect_type, headline
    assert _SEV_ORDER.index(c["severity"]) >= _SEV_ORDER.index(at_least), headline
    assert c["event_type"] in c["evidence"], "the evidence must name the type"


@pytest.mark.parametrize("headline", [
    "Gaza children return to classrooms after years of Israeli attacks",
    "Postponing the future: War and inflation redraw marriage terms in Iran",
    "Shark attack closes beach in Queensland",
    "Panic attacks: what the research actually shows",
])
def test_non_conflict_articles_containing_attack_words(headline):
    """The classifier is keyword-SCOPED evidence, not semantic truth. It
    may still call some of these CONFLICT at reduced severity — what it
    may NOT do is produce a direction from them."""
    from app.services.geo_news import CRITICAL, HIGH, classify
    from app.services.news_facts import market_direction

    c = classify(headline)
    assert c["severity"] not in (HIGH, CRITICAL), headline
    assert c["direction"] == "UNCLEAR", headline
    for sym in ("GOLD", "OIL", "BTC"):
        assert market_direction(c["event_type"], sym)["direction"] == "UNKNOWN"


@pytest.mark.parametrize("headline", [
    "Shark attack closes beach in Queensland",
    "Shark attack kills surfer in Queensland",
    "Panic attacks: what the research actually shows",
    "Heart attack survival rates improve",
])
def test_unambiguous_non_military_idioms_are_not_conflict_at_all(headline):
    """Bare "attack" names a kind of act but not a MILITARY one, and these
    idioms are a different subject entirely. Leaving them in CONFLICT at
    reduced severity would still attach them to gold and oil."""
    from app.services.geo_news import classify

    c = classify(headline)
    assert c["event_type"] == "OTHER", headline
    assert c["symbols"] == [], headline


@pytest.mark.parametrize("headline", [
    "Attack on Kyiv kills three",
    "Drone attack damages Moscow oil refinery",
    "Missile attack destroys power plant",
])
def test_a_casualty_clause_proves_an_act_and_restores_severity(headline):
    """"Attack on Kyiv kills three" matched only the bare noun and read as
    a subject mention. A casualty clause is exactly the evidence that an
    act occurred — but it lives OUTSIDE the category lists, so it can
    never CREATE a category: "Bus crash kills three" is not a conflict."""
    from app.services.geo_news import CRITICAL, HIGH, classify

    assert classify(headline)["severity"] in (HIGH, CRITICAL), headline
    assert classify("Bus crash kills three in Poland")["event_type"] == "OTHER"


def test_when_keywords_are_insufficient_nothing_is_claimed():
    from app.services.geo_news import classify

    c = classify("Quarterly earnings beat expectations at a mid-cap retailer")
    assert c["event_type"] == "OTHER"
    assert c["symbols"] == [] and c["asset_map"] == []
    assert c["confidence"] == "UNKNOWN"


# ── 7. FRESHNESS SEPARATION ────────────────────────────────────────────

def test_the_desk_counts_only_live_events(db):
    from app.services.news_facts import summary

    now = datetime.now(timezone.utc)
    _put(db, [("Reuters", "Israel strikes Iranian nuclear facility")],
         minutes_ago=50 * 60, now=now)
    _put(db, [MOSCOW[0]], minutes_ago=10, now=now)
    out = summary(db, "GOLD", now=now)
    assert out["historical_suppressed"] >= 1
    assert out["current_event_count"] >= 1
    assert out["event_count"] == out["current_event_count"] + \
        out["recent_event_count"] + out["stale_event_count"]


# ── 8. ASSET FILTERING ─────────────────────────────────────────────────

def test_the_filter_shows_only_relevant_events(db, user_client):
    from app.services.news_facts import board

    now = datetime.now(timezone.utc)
    _put(db, [("Reuters", "OPEC cuts crude output target")], minutes_ago=10, now=now)
    out = board(db, "OIL", now=now)
    assert out["coverage"] == "COVERED"
    assert any("OPEC" in f["headline"] for f in out["events"])

    page = user_client.get("/news?symbol=GOLD")
    assert page.status_code == 200 and "GOLD" in page.text


def test_the_filter_never_offers_an_asset_the_feed_cannot_reach():
    """Offering one would invite a reader to conclude "no news" from a
    structural blind spot."""
    from app.services.geo_news import covers
    from app.services.news_facts import ASSET_FILTER

    assert all(covers(a) for a in ASSET_FILTER)
    assert "USDJPY" not in ASSET_FILTER


def test_no_relevant_evidence_is_none_not_a_conclusion(db, user_client):
    from app.services.news_facts import board

    out = board(db, "NVDA")
    if not out["events"]:
        assert out["coverage"] == "NONE"
    page = user_client.get("/news?symbol=NVDA")
    assert page.status_code == 200
    assert "BUY" not in page.text and "SELL" not in page.text


def test_not_covered_and_none_are_different_words(db, user_client):
    from app.services.news_facts import board, summary

    blind = board(db, "USDJPY")
    assert blind["coverage"] == "NOT_COVERED"
    assert summary(db, "USDJPY")["news_coverage"] == "NOT_COVERED"
    page = user_client.get("/news?symbol=USDJPY")
    assert "NOT COVERED" in page.text
    assert "gap in the rules, not a quiet day" in page.text


# ── 9. THE EVIDENCE LAW STANDS ─────────────────────────────────────────

def test_validated_directions_is_still_empty():
    from app.services.news_facts import VALIDATED_DIRECTIONS

    assert VALIDATED_DIRECTIONS == {}, (
        "populating this to make the UI look smarter converts a convention "
        "into a measurement by typing")


def test_unknown_direction_is_a_successful_result_not_an_error(db, user_client):
    """It must never render as a fault, a spinner or an empty box."""
    _put(db, MOSCOW)
    page = user_client.get("/news?symbol=OIL").text
    assert "UNKNOWN" in page
    for failure_word in ("error", "failed", "exception", "traceback"):
        assert failure_word not in page.lower()


# ── 11 & 12. MISSING NEWS, AND FAILURE ISOLATION ───────────────────────

def test_missing_news_is_unknown_or_none_never_a_direction(db):
    from app.services.news_facts import summary

    out = summary(db, "NVDA")
    assert out["news_coverage"] in ("NONE", "COVERED", "NOT_COVERED")
    assert out["direction"] == "UNKNOWN"
    assert out["direction_confidence"] == "UNKNOWN"


def test_a_news_failure_does_not_break_the_trade_desk(db, user_client, monkeypatch):
    """An advisory input may not take a trading page down. A desk that
    cannot draw its levels because a news feed is unreachable has been
    made LESS reliable by news."""
    from app.database import SessionLocal
    from app.models.trading import Candle
    from app.services import news_facts

    def boom(*a, **k):
        raise RuntimeError("news backend down")

    monkeypatch.setattr(news_facts, "for_symbol", boom)

    out = news_facts.summary(SessionLocal(), "OIL")
    assert out["fault"].startswith("news unavailable")
    assert out["news_coverage"] == "UNKNOWN"
    assert out["direction"] == "UNKNOWN"

    s = SessionLocal()
    try:
        _track(s, "OIL", "t558c")
        page = user_client.get("/desk?symbol=OIL")
        assert page.status_code == 200, "the desk must still render"
        assert "Scalp" in page.text, "and must still show its levels"
        assert "UNKNOWN" in page.text
    finally:
        s.query(Candle).filter(Candle.source == "t558c").delete(
            synchronize_session=False)
        s.commit()
        s.close()


# ── 10. NO NEWS PATH CAN EXECUTE ───────────────────────────────────────

def test_no_news_path_can_create_an_executable_order():
    """Iron Rule 1, asserted on the import graph and the call sites —
    never on the text of the file, which is how the first version of this
    test failed on its own docstring."""
    import ast
    import pathlib

    banned_modules = {"requests", "httpx", "urllib", "socket", "subprocess"}
    banned_calls = {"post", "put", "patch", "system", "popen", "run", "connect"}

    for path in ("app/services/news_facts.py", "app/services/geo_news.py"):
        tree = ast.parse(pathlib.Path(path).read_text())
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported |= {a.name.split(".")[0] for a in node.names}
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.add(node.module.split(".")[0])
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                assert node.func.attr not in banned_calls, f"{path}.{node.func.attr}"
        assert not (imported & banned_modules), path


def test_the_news_page_never_shows_an_executable_instruction(db, user_client):
    """News is evidence. The page may not contain an entry, a stop, a
    target or a side."""
    _put(db, MOSCOW)
    page = user_client.get("/news?symbol=OIL").text
    for forbidden in (">BUY<", ">SELL<", "Entry:", "SL:", "TP:", "lot"):
        assert forbidden not in page, forbidden
    assert "only executable decision" in page


# ── 11. PAPER IS NEVER EXECUTABLE, AND NEWS NEVER MAKES IT SO ──────────

def test_a_paper_lane_is_visibly_not_executable(db, user_client):
    """The most important visual test in the brief.

    If News says HIGH / direction UNKNOWN, and a research lane says BUY,
    and production says WAIT, there must be ZERO visual suggestion that
    the paper BUY is executable. This does not rebuild that distinction —
    it already exists — it pins it, so the separation work cannot have
    quietly weakened it.
    """
    from app.database import SessionLocal
    from app.models.trading import Candle

    s = SessionLocal()
    try:
        _track(s, "OIL", "t558d")
        _put(db, MOSCOW)
        page = user_client.get("/desk?view=full&symbol=OIL").text

        # Every research lane is labelled PAPER...
        assert "PAPER" in page
        # ...and the page states, in words, which one is executable.
        assert "the only validated, executable one" in page
        assert "FROZEN RESEARCH SNAPSHOT" in page
        # The news block says the same thing rather than contradicting it.
        assert "not a trade instruction" in page
        assert "Only the validated" in page and "MT5" in page
        # And the news summary offers no side to borrow.
        assert "direction <b class=\"text-amber-300\">UNKNOWN" in page
    finally:
        s.query(Candle).filter(Candle.source == "t558d").delete(
            synchronize_session=False)
        s.commit()
        s.close()


def test_the_council_and_planner_remain_the_deciding_authority():
    """News is an input to a decision it does not make. Nothing in the
    planner, council or risk path imports the news modules."""
    import ast
    import pathlib

    news_modules = {"app.services.news_facts", "app.services.geo_news",
                    "app.services.news_lens"}
    for name in ("autonomous.py", "risk.py", "desk.py"):
        path = pathlib.Path("app/services", name)
        if not path.exists():
            continue
        tree = ast.parse(path.read_text())
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module:
                assert node.module not in news_modules, (
                    f"{name} imports {node.module} — the decision path must "
                    f"not read the news feed")


# ── v5.59 — THE FAILURES THE LIVE PAGE FOUND ───────────────────────────
# Shyam opened /news and got a 500, then pasted the whole BTC-filtered
# page. Between them they produced six defects. Every one is below.


def test_every_route_variant_renders(user_client):
    """THE GAP THAT SHIPPED THE 500.

    `/news` with no symbol is a whole route variant, and every test I
    wrote used `?symbol=`. `fact()` only added `for_symbol` when a symbol
    was given, so the ALL view rendered a fact with a missing key and
    Jinja raised on the first event.

    A fact's SHAPE must not depend on which page is asking — an optional
    key is a key some caller will forget to guard, and the caller that
    forgot was the first one a human opened.
    """
    from app.services.news_facts import ASSET_FILTER

    assert user_client.get("/news").status_code == 200
    for sym in ASSET_FILTER + ["USDJPY", "NOTASYMBOL"]:
        assert user_client.get(f"/news?symbol={sym}").status_code == 200, sym


def test_a_fact_has_the_same_shape_with_and_without_a_symbol(db):
    from app.services.news_facts import fact
    from app.models.trading import GeoEvent

    now = datetime.now(timezone.utc)
    row = GeoEvent(headline="Moscow attacked by more than 1,000 Ukrainian drones",
                   source="Al Jazeera", url=f"https://{MARK}.test/shape",
                   published_at=now, fetched_at=now, category="CONFLICT",
                   severity="HIGH", direction="RISK_OFF",
                   affected_symbols=["BTC"], mapping_note="x")
    with_sym = fact(row, now, "BTC")
    without = fact(row, now, None)
    assert set(with_sym) == set(without), "the keys must not depend on the caller"
    assert without["for_symbol"]["symbol"] is None
    assert without["for_symbol"]["direction"] == "UNKNOWN"
    assert without["for_symbol"]["relevance"] == "PER_ASSET"


def test_confidence_is_backfilled_even_when_the_classification_is_unchanged(db):
    """The desk read "event confidence UNKNOWN" on a story three
    publishers had filed.

    The backfill sat AFTER `if before == after: continue`, so a row whose
    classification was already correct never received one — every row
    reclassified by v5.57 kept UNKNOWN for ever. **A backfill that only
    touches rows it also changes cannot fill a field that was never
    written.**
    """
    from app.models.trading import GeoEvent
    from app.services.geo_news import reclassify

    _put(db, [MOSCOW[0]])
    reclassify(db)                       # classification now settled
    row = db.query(GeoEvent).filter(GeoEvent.url.contains(MARK)).first()
    row.confidence = "UNKNOWN"           # ...but confidence was never set
    db.commit()

    out = reclassify(db)
    assert out["confidence_filled"] >= 1
    db.refresh(row)
    assert row.confidence in ("LOW", "MEDIUM", "HIGH")

    # And it is never recomputed downward: corroboration is evidence this
    # pass cannot see, so lowering it would delete it.
    row.confidence = "HIGH"
    db.commit()
    reclassify(db)
    db.refresh(row)
    assert row.confidence == "HIGH"


@pytest.mark.parametrize("headline", [
    "Trump escalates media fight after week of setbacks",
    "Shark attack prompts rare kill order in Western Australia as victim named",
    "Drone delivery service launches in Texas",
    "Drone racing championship comes to Dubai",
])
def test_the_false_positives_the_live_page_showed(headline):
    """Straight off Shyam's screen, plus the two the fix could have
    created. None of these is a geopolitical event."""
    from app.services.geo_news import classify

    c = classify(headline)
    assert c["event_type"] == "OTHER", headline
    assert c["symbols"] == [], headline


def test_an_escalation_word_cannot_create_a_conflict():
    """"Trump escalates media fight" came back CONFLICT/HIGH off one
    word. An escalation word says "more of something"; it does not say a
    conflict EXISTS. It raises the severity of a conflict another pattern
    established, and does nothing else."""
    from app.services.geo_news import CATEGORIES, ESCALATION, classify

    conflict_patterns = next(p for n, _, _, p in CATEGORIES if n == "CONFLICT")
    assert r"\bescalat" not in conflict_patterns
    assert r"\bescalat" in ESCALATION

    # Real escalation headlines keep their category through their own words.
    assert classify("Conflict escalates after months of strikes")["event_type"] == "CONFLICT"
    assert classify("Strait of Hormuz traffic falls sharply amid Iran escalation "
                    "concerns")["event_type"] == "ENERGY"


def test_naming_a_war_is_not_reporting_one():
    """"What are Iran's latest conditions to END ITS WAR with the US?" —
    an explainer about terms for stopping one — was lifted to HIGH by the
    act-form `war with`. The phrase names a war; it reports no act."""
    from app.services.geo_news import CRITICAL, HIGH, classify

    c = classify("What are Iran's latest conditions to end its war with the US?")
    assert c["severity"] not in (HIGH, CRITICAL)
    assert c["direction"] == "UNCLEAR"
    # ...while the act-forms still work.
    assert classify("Israel declares war on Iran")["severity"] in (HIGH, CRITICAL)
    assert classify("Iran and Israel are at war")["severity"] in (HIGH, CRITICAL)


@pytest.mark.parametrize("headline", [
    "Moscow attacked by more than 1,000 Ukrainian drones",
    "Largest attack on Moscow sees Ukraine fire hundreds of drones, mayor says",
    "Houthis say they targeted Saudi capital with ballistic missiles",
])
def test_a_weapon_noun_is_physical_proof_an_act_occurred(headline):
    """Making bare "attack" weak dropped a thousand-drone raid to MEDIUM.
    A weapon is proof, exactly as a casualty is — and like casualties it
    lives OUTSIDE the category lists, so "Drone delivery service launches"
    can never become a conflict."""
    from app.services.geo_news import CRITICAL, HIGH, classify

    assert classify(headline)["severity"] in (HIGH, CRITICAL), headline
    assert classify("Drone delivery service launches in Texas")["event_type"] == "OTHER"


def test_an_explicit_age_is_retrospective():
    """"the war heroes jailed 25 years ago" — the plainest retrospective
    marker there is, and it was missing."""
    from app.services.geo_news import HIGH, classify

    c = classify("'I don't even know if my parents are alive' - the war heroes "
                 "jailed 25 years ago")
    assert c["severity"] != HIGH
    assert c["direction"] == "UNCLEAR"


def test_the_page_never_prints_a_label_with_no_value(db, user_client):
    """A bare "event_key ·" with nothing after it reads as a value that
    failed to load. Rows ingested before the column have none."""
    from app.models.trading import GeoEvent

    now = datetime.now(timezone.utc)
    db.add(GeoEvent(headline="Moscow attacked by more than 1,000 Ukrainian drones",
                    source="Al Jazeera", url=f"https://{MARK}.test/nokey",
                    published_at=now, fetched_at=now, category="CONFLICT",
                    severity="HIGH", direction="RISK_OFF",
                    affected_symbols=["BTC"], mapping_note="x", event_key=""))
    db.commit()
    page = user_client.get("/news?symbol=BTC").text
    assert "not yet reclassified" in page
    assert "event_key </" not in page and "event_key <" not in page
