"""v5.60 — CURRENT BIAS: one word for the human, strict evidence beneath.

THE COMPLAINT. The desk was technically honest and practically useless:

    BTC: covered
    Latest: HIGH impact / direction UNKNOWN
    No validated directional evidence
    event confidence UNKNOWN · direction confidence UNKNOWN

Four separate UNKNOWNs and no answer to the question a human arrives
with. **Honesty that takes four lines to say "nothing" is a reporting
failure even when every line is true.**

And beside a speech due in nineteen hours: `bias UNKNOWN` — which says
the system tried to determine a direction and failed. It did not try.
There is no outcome to read.

THE FOUR ABSENCES ARE DIFFERENT FACTS:
  NEUTRAL        a measurement that came back flat
  UNKNOWN        the absence of a measurement
  EVENT_PENDING  the absence of an EVENT
  NOT_COVERED    the absence of a way to measure at all

THE STRICTNESS MOVED UNDERNEATH THE WORD, it did not go away: only
validated out-of-sample evidence can set the state. Conventions are shown
and never promoted — if a convention could set the bias this would be the
keyword classifier again in a nicer font.
"""
from datetime import datetime, timedelta, timezone

import pytest

H = {"X-Brain-Secret": "test-brain-secret"}
MARK = "bias560"


@pytest.fixture
def db(client):
    from app.database import SessionLocal
    from app.models.trading import EconomicEvent, GeoEvent

    def purge():
        s = SessionLocal()
        try:
            s.query(GeoEvent).filter(GeoEvent.url.contains(MARK)).delete(
                synchronize_session=False)
            s.query(EconomicEvent).filter(
                EconomicEvent.title.contains(MARK.upper())).delete(
                synchronize_session=False)
            s.commit()
        finally:
            s.close()

    purge()
    s = SessionLocal()
    yield s
    s.close()
    purge()


def _news(db, headline, source="Reuters", minutes_ago=15, now=None):
    from app.services.geo_news import store

    now = now or datetime.now(timezone.utc)
    return store(db, [{"headline": headline, "source": source,
                       "url": f"https://{MARK}.test/{abs(hash(headline))}",
                       "published_at": (now - timedelta(minutes=minutes_ago)).isoformat()}],
                 now=now)


def _calendar(client, symbol, title, hours_ahead, actual="", previous="",
              impact="high"):
    now = datetime.now(timezone.utc)
    r = client.post("/webhooks/brain/news", headers=H, json={"events": [{
        "title": f"{title} {MARK.upper()}", "impact": impact, "currency": "USD",
        "affected_symbols": [symbol],
        "event_time": (now + timedelta(hours=hours_ahead)).isoformat(),
        "actual": actual, "previous": previous, "forecast": ""}]})
    assert r.status_code == 200


@pytest.fixture
def validated(monkeypatch):
    """Populate the gate for one test only.

    It is empty in production and a test in another file keeps it empty.
    Here it is patched, because the BULLISH and BEARISH paths must be
    proven to work BEFORE any real evidence arrives — a branch that has
    never run is a branch nobody can trust on the day it first matters.
    """
    from app.services import news_facts

    def _set(entries):
        monkeypatch.setattr(news_facts, "VALIDATED_DIRECTIONS", dict(entries))

    return _set


# ── 1-4. NO KEYWORD MAY PRODUCE A BIAS ─────────────────────────────────

@pytest.mark.parametrize("headline", [
    "Israel declares war on Iran",
    "Moscow attacked by more than 1,000 Ukrainian drones",
    "Trump signs sweeping Russia sanctions bill",
    "Missile attack destroys power plant",
    "Strait of Hormuz closed to shipping after attack",
])
def test_no_keyword_alone_can_create_a_directional_bias(db, headline):
    """war · attack · sanctions · missile · a CRITICAL closure. Every one
    of these would have read BEARISH under a convention, and not one of
    them has ever been measured against a filled trade."""
    from app.services.bias_card import BEARISH, BULLISH, current_bias

    _news(db, headline)
    for sym in ("BTC", "GOLD", "OIL"):
        b = current_bias(db, sym)
        assert b["state"] not in (BULLISH, BEARISH), (sym, headline)
        assert b["validated"] is False
        assert b["evidence_n"] == 0


def test_a_high_event_with_no_validated_evidence_is_unknown(db):
    from app.services.bias_card import UNKNOWN, current_bias

    _news(db, "Moscow attacked by more than 1,000 Ukrainian drones")
    b = current_bias(db, "BTC")
    assert b["state"] == UNKNOWN
    assert b["impact"] == "HIGH"
    assert "No validated out-of-sample relationship" in b["reason"]
    assert "(n=0)" in b["reason"]


def test_the_convention_is_shown_and_is_never_the_state(db):
    """A reader may want to know what the convention says. It may not set
    the bias — that is the whole architecture in one assertion."""
    from app.services.bias_card import BEARISH, UNKNOWN, current_bias

    _news(db, "Moscow attacked by more than 1,000 Ukrainian drones")
    b = current_bias(db, "BTC")
    assert b["state"] == UNKNOWN
    assert b["convention"] == BEARISH, "the convention is still carried"
    assert "NOT the current bias" in b["convention_note"]


# ── 5-7. THE VALIDATED PATHS, PROVEN BEFORE THEY EXIST ─────────────────

def test_validated_evidence_with_a_sufficient_sample_can_be_bearish(db, validated):
    from app.services.bias_card import BEARISH, current_bias

    _news(db, "Moscow attacked by more than 1,000 Ukrainian drones")
    validated({("CONFLICT", "OIL"): {"direction": "BEARISH", "n": 87,
                                     "confidence": "HIGH",
                                     "source": "holdout 2024-2026"}})
    b = current_bias(db, "OIL")
    assert b["state"] == BEARISH
    assert b["validated"] is True
    assert b["evidence_n"] == 87 and b["evidence_tier"] == "EMERGING"
    assert b["direction_confidence"] == "HIGH"
    assert "CONFLICT event type → OIL downside" in b["reason"]


def test_validated_evidence_with_a_sufficient_sample_can_be_bullish(db, validated):
    from app.services.bias_card import BULLISH, current_bias

    _news(db, "Moscow attacked by more than 1,000 Ukrainian drones")
    validated({("CONFLICT", "GOLD"): {"direction": "BULLISH", "n": 140,
                                      "confidence": "HIGH", "source": "holdout"}})
    b = current_bias(db, "GOLD")
    assert b["state"] == BULLISH
    assert b["evidence_tier"] == "JUDGEABLE"


def test_validated_evidence_that_found_no_edge_is_neutral_not_unknown(db, validated):
    """NEUTRAL is a measurement that came back flat. UNKNOWN is the
    absence of a measurement. They must not share a word."""
    from app.services.bias_card import NEUTRAL, current_bias

    _news(db, "Moscow attacked by more than 1,000 Ukrainian drones")
    validated({("CONFLICT", "BTC"): {"direction": "NEUTRAL", "n": 120,
                                     "confidence": "MEDIUM", "source": "holdout"}})
    b = current_bias(db, "BTC")
    assert b["state"] == NEUTRAL
    assert b["validated"] is True
    assert "no edge" in b["reason"]


@pytest.mark.parametrize("n", [0, 1, 12, 19])
def test_a_sample_under_the_floor_cannot_produce_a_direction(db, validated, n):
    """n<20 is luck, however clean it looks. The Evidence Law is enforced
    here, not described."""
    from app.services.bias_card import BEARISH, BULLISH, UNKNOWN, current_bias

    _news(db, "Moscow attacked by more than 1,000 Ukrainian drones")
    validated({("CONFLICT", "OIL"): {"direction": "BEARISH", "n": n,
                                     "confidence": "HIGH", "source": "x"}})
    b = current_bias(db, "OIL")
    assert b["state"] == UNKNOWN
    assert b["state"] not in (BULLISH, BEARISH)
    assert b["direction_confidence"] == "UNKNOWN", \
        "a confidence must not survive a sample that cannot support it"
    assert f"n={n}" in b["reason"] and "below the floor" in b["reason"]


def test_the_evidence_law_boundary_is_exactly_twenty():
    from app.services.bias_card import evidence_tier

    assert evidence_tier(19)["directional"] is False
    assert evidence_tier(20)["directional"] is True
    assert evidence_tier(99)["tier"] == "EMERGING"
    assert evidence_tier(100)["tier"] == "JUDGEABLE"


# ── 8-10. THE EVENT CARD ───────────────────────────────────────────────

def test_a_scheduled_event_is_event_pending_not_unknown(db, client):
    """"bias UNKNOWN" beside a speech due in nineteen hours says the
    system tried and failed. It did not try."""
    from app.services.bias_card import EVENT_PENDING, UNKNOWN, next_event

    _calendar(client, "BTC", "FOMC Member Goolsbee Speaks", hours_ahead=19)
    e = next_event(db, "BTC")
    assert e["present"] is True
    assert e["state"] == EVENT_PENDING
    assert e["state"] != UNKNOWN
    assert e["released"] is False
    assert "No released outcome yet" in e["reason"]
    assert "has not tried and failed" in e["reason"]
    assert e["countdown"].endswith("m") and "h" in e["countdown"]


def test_a_released_figure_with_a_rule_produces_a_figure_bias(db, client):
    from app.services.bias_card import BEARISH, BULLISH, NEUTRAL, next_event

    _calendar(client, "GOLD", "Unemployment Rate", hours_ahead=-3,
              actual="4.1%", previous="4.2%")
    e = next_event(db, "GOLD")
    assert e["released"] is True
    assert e["state"] in (BULLISH, BEARISH, NEUTRAL)
    assert e["figure_bias"] == e["state"]
    # The arithmetic is shown, so a reader can re-derive the reading.
    assert e["actual"] == "4.1%" and e["previous"] == "4.2%"
    assert e["change"]


def test_a_released_figure_without_a_rule_is_unknown_with_a_reason(db, client):
    from app.services.bias_card import UNKNOWN, next_event

    _calendar(client, "BTC", "Some Unmapped Indicator", hours_ahead=-2,
              actual="12.3", previous="11.0")
    e = next_event(db, "BTC")
    assert e["released"] is True
    assert e["state"] == UNKNOWN
    assert "no stated direction rule" in e["reason"]


def test_no_calendar_event_is_unknown_not_pending(db):
    """Nothing scheduled is not the same as something scheduled and
    unreleased."""
    from app.services.bias_card import EVENT_PENDING, UNKNOWN, next_event

    e = next_event(db, "XRP")
    if not e["present"]:
        assert e["state"] == UNKNOWN
        assert e["state"] != EVENT_PENDING


def test_the_five_states_never_collapse():
    from app.services.bias_card import (BIAS_STATES, EVENT_PENDING, NEUTRAL,
                                        STATE_MEANS, UNKNOWN)

    assert len(set(BIAS_STATES)) == 5
    assert NEUTRAL != UNKNOWN != EVENT_PENDING
    for state in BIAS_STATES:
        assert STATE_MEANS[state], state
    assert "absence of a measurement" not in STATE_MEANS[NEUTRAL]


# ── 11-13. THE SAFETY BOUNDARY ─────────────────────────────────────────

def test_the_bias_card_can_never_contain_an_order(db, client, user_client):
    from app.models.trading import Candle
    from app.database import SessionLocal

    _news(db, "Moscow attacked by more than 1,000 Ukrainian drones")
    _calendar(client, "OIL", "FOMC Member Goolsbee Speaks", hours_ahead=19)
    s = SessionLocal()
    try:
        now = datetime.now(timezone.utc).replace(second=0, microsecond=0)
        for i in range(3):
            s.add(Candle(symbol="OIL", tf="1h", ts=now - timedelta(hours=i + 1),
                         open=70.0, high=71.0, low=69.0, close=70.5,
                         volume=1, source="t560"))
        s.commit()

        page = user_client.get("/desk/context?symbol=OIL").text
        card = page[page.index("📰 NEWS DIRECTION"):page.index("📰 NEWS CONTEXT")]
        for forbidden in ("Entry", "SL:", "TP:", "lot", "BUY", "SELL"):
            assert forbidden not in card, forbidden
        assert "not a trade instruction" in card or "not executable" in card
    finally:
        s.query(Candle).filter(Candle.source == "t560").delete(
            synchronize_session=False)
        s.commit()
        s.close()


def test_the_bias_module_reaches_no_executor():
    """Asserted on the import graph and call sites, never on file text."""
    import ast
    import pathlib

    banned_modules = {"requests", "httpx", "urllib", "socket", "subprocess", "os"}
    banned_calls = {"post", "put", "patch", "system", "popen", "run", "connect"}
    tree = ast.parse(pathlib.Path("app/services/bias_card.py").read_text())
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            assert node.func.attr not in banned_calls, node.func.attr
    assert not (imported & banned_modules)


def test_the_decision_path_does_not_import_the_bias_card():
    """It is a display. The planner, council and risk engines decide."""
    import ast
    import pathlib

    for name in ("autonomous.py", "risk.py", "desk.py"):
        path = pathlib.Path("app/services", name)
        if not path.exists():
            continue
        tree = ast.parse(path.read_text())
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module:
                assert node.module != "app.services.bias_card", name


def test_the_production_plan_is_still_the_only_executable_one(db, client, user_client):
    from app.database import SessionLocal
    from app.models.trading import Candle

    s = SessionLocal()
    try:
        now = datetime.now(timezone.utc).replace(second=0, microsecond=0)
        for i in range(3):
            s.add(Candle(symbol="OIL", tf="1h", ts=now - timedelta(hours=i + 1),
                         open=70.0, high=71.0, low=69.0, close=70.5,
                         volume=1, source="t560b"))
        s.commit()
        page = user_client.get("/desk?symbol=OIL").text
        assert "the only validated, executable one" in page
        assert "PAPER" in page and "FROZEN RESEARCH SNAPSHOT" in page
    finally:
        s.query(Candle).filter(Candle.source == "t560b").delete(
            synchronize_session=False)
        s.commit()
        s.close()


# ── FAILURE ISOLATION AND RENDERING ────────────────────────────────────

def test_a_broken_news_service_yields_unknown_not_a_crash(db, monkeypatch):
    from app.services import news_facts
    from app.services.bias_card import UNKNOWN, current_bias

    monkeypatch.setattr(news_facts, "summary",
                        lambda *a, **k: (_ for _ in ()).throw(RuntimeError("down")))
    b = current_bias(db, "OIL")
    assert b["state"] == UNKNOWN
    assert b["fault"].startswith("bias inputs unavailable")
    assert "levels are unaffected" in b["reason"]


def test_the_desk_renders_both_cards_apart(db, client, user_client):
    """Two cards, never one. The acceptance criterion is that a human
    reads the state in about two seconds without confusing a scheduled
    event with a verdict."""
    from app.database import SessionLocal
    from app.models.trading import Candle

    _news(db, "Moscow attacked by more than 1,000 Ukrainian drones")
    _calendar(client, "OIL", "FOMC Member Goolsbee Speaks", hours_ahead=19)
    s = SessionLocal()
    try:
        now = datetime.now(timezone.utc).replace(second=0, microsecond=0)
        for i in range(3):
            s.add(Candle(symbol="OIL", tf="1h", ts=now - timedelta(hours=i + 1),
                         open=70.0, high=71.0, low=69.0, close=70.5,
                         volume=1, source="t560c"))
        s.commit()
        page = user_client.get("/desk/context?symbol=OIL").text

        assert "📰 NEWS DIRECTION" in page
        assert "📅 NEXT EVENT" in page
        assert "EVENT PENDING" in page
        assert "NOT VALIDATED" in page
        assert "Convention:" in page
        # The old, misleading line is gone.
        assert "bias UNKNOWN" not in page
        # And the two are separate elements, not one sentence.
        assert page.index("📰 NEWS DIRECTION") < page.index("📅 NEXT EVENT")
    finally:
        s.query(Candle).filter(Candle.source == "t560c").delete(
            synchronize_session=False)
        s.commit()
        s.close()
