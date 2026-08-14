"""🧠 v4.1 DAILY MARKET BRIEF — context and scenarios, never permission.

The specification these tests lock (user + advisor, 2026-08-14):
  1. The DETERMINISTIC engine decides the scenario. AI narrates only.
  2. Every displayed number has a source — prose containing a number that
     is not in the validated facts is REJECTED wholesale.
  3. No AI ⇒ the brief still works, and says so.
  4. Stale data ⇒ DATA STALE — BRIEF LIMITED. Never silently substituted.
  5. No news ⇒ "NEWS DATA UNAVAILABLE", never invented context.
  6. Session updates are a CHANGE LOG against the previous brief.
  7. The Brief has NO write path into the trading pipeline.
"""
import time

H = {"X-Brain-Secret": "test-brain-secret"}


def _trend(client, symbol, tf, base, up=True, bars=200, stale_days=0):
    step = {"5m": 300, "15m": 900, "1h": 3600, "4h": 14400}[tf]
    end = int(time.time()) - stale_days * 86400
    candles, price = [], base
    for i in range(bars):
        target = base + (i * base * 0.002 * (1 if up else -1)) + (i % 5) * base * 0.0004
        candles.append({"ts": end - (bars + 1 - i) * step, "o": price,
                        "h": max(price, target) * 1.001,
                        "l": min(price, target) * 0.999,
                        "c": target, "v": 400})
        price = target
    assert client.post("/webhooks/brain/candles", headers=H,
                       json={"symbol": symbol, "tf": tf,
                             "candles": candles}).status_code == 200


LADDER = [{"name": "swing low", "value": 4300.0, "source": "4h 40-bar"},
          {"name": "recent low", "value": 4380.0, "source": "15m 40-bar"},
          {"name": "recent high", "value": 4400.0, "source": "15m 40-bar"},
          {"name": "swing high", "value": 4450.0, "source": "4h 40-bar"}]


# ------------------------------------------- 1. the engine decides, not AI

def test_the_scenario_is_decided_by_price_versus_stored_levels():
    """The user's own example: inside the range, above 4400 is the bullish
    trigger and below 4380 the bearish one — chosen by arithmetic over
    stored levels, with no model involved and no invented threshold."""
    from app.services.brief import scenarios_for

    s = scenarios_for(4390.0, LADDER, 10.0, "GOLD")
    assert s["current"] == "RANGE / WAIT FOR CONFIRMATION"
    assert s["bull"]["trigger"] == 4400.0 and s["bull"]["trigger_name"] == "recent high"
    assert s["bear"]["trigger"] == 4380.0 and s["bear"]["trigger_name"] == "recent low"
    # targets are the NEXT stored levels, never extrapolated when one exists
    assert s["bull"]["targets"] == [4450.0]
    assert s["bear"]["targets"] == [4300.0]
    assert s["neutral"]["low"] == 4380.0 and s["neutral"]["high"] == 4400.0


def test_scenario_boundaries_move_with_price_not_with_opinion():
    """Same ladder, three prices, three different deterministic verdicts."""
    from app.services.brief import scenarios_for

    above = scenarios_for(4500.0, LADDER, 10.0, "GOLD")
    assert above["current"] == "ABOVE ALL STORED LEVELS"
    assert above["bull"] is None                       # nothing stored above
    assert above["bear"]["trigger"] == 4450.0          # nearest below

    below = scenarios_for(4200.0, LADDER, 10.0, "GOLD")
    assert below["current"] == "BELOW ALL STORED LEVELS"
    assert below["bear"] is None
    assert below["bull"]["trigger"] == 4300.0

    mid = scenarios_for(4420.0, LADDER, 10.0, "GOLD")
    assert mid["bull"]["trigger"] == 4450.0 and mid["bear"]["trigger"] == 4400.0


def test_no_price_or_no_levels_is_unknown_never_a_guessed_scenario():
    from app.services.brief import scenarios_for

    assert scenarios_for(None, LADDER, 10.0, "GOLD")["current"] == "UNKNOWN"
    assert scenarios_for(4390.0, [], 10.0, "GOLD")["current"] == "UNKNOWN"
    assert scenarios_for(4390.0, [], 10.0, "GOLD")["bull"] is None


def test_a_target_beyond_the_last_stored_level_is_atr_based_and_labelled():
    """When there is no further stored level, the brief still may not
    invent one: it uses the measured ATR, or shows nothing at all."""
    from app.services.brief import scenarios_for

    one = [{"name": "recent high", "value": 4400.0, "source": "15m"}]
    s = scenarios_for(4390.0, one, 10.0, "GOLD")
    assert s["bull"]["targets"] == [4410.0]            # 4400 + 1 ATR
    no_atr = scenarios_for(4390.0, one, None, "GOLD")
    assert no_atr["bull"]["targets"] == []             # no ATR ⇒ no target


# ------------------------------------------------- 2. grounding the prose

def test_prose_containing_a_number_absent_from_the_facts_is_rejected():
    """The guard that stops the narrator becoming an analyst."""
    from app.services.brief import verify_narrative

    facts = {"symbol": "GOLD", "price": 4390.0,
             "bull": {"trigger": 4400.0, "targets": [4450.0]}}
    ok = verify_narrative(
        "Gold trades at 4390 beneath the 4400 shelf; above it 4450 is the "
        "next stored level.", facts)
    assert ok["verdict"] == "GROUNDED" and ok["invented_numbers"] == []

    bad = verify_narrative(
        "Gold trades at 4390 and should reach 4520 with 78% probability.",
        facts)
    assert bad["verdict"] == "REJECTED"
    assert "4520" in bad["invented_numbers"] and "78" in bad["invented_numbers"]


def test_allowed_numbers_are_harvested_from_the_facts_including_strings():
    from app.services.brief import allowed_numbers

    got = allowed_numbers({"a": 1.5, "b": ["a close ABOVE 4400.0"],
                           "c": {"d": "2 targets"}})
    assert 1.5 in got and 4400.0 in got and 2.0 in got


# ---------------------------------------- 3. the brief works without AI

def test_the_brief_is_complete_with_no_ai_configured(client):
    """AI availability is never a dependency. No key ⇒ deterministic
    brief, honestly labelled, with the scenarios intact."""
    from app.database import SessionLocal
    from app.services.brief import build_brief

    _trend(client, "BRIEFAI", "15m", 1000.0, up=True)
    _trend(client, "BRIEFAI", "1h", 1000.0, up=True)
    db = SessionLocal()
    b = build_brief(db, "BRIEFAI")
    assert b["narration"]["source"] == "DETERMINISTIC"
    assert b["narration"]["text"] == ""
    assert b["narration"]["grounding"]["verdict"] in ("NOT_CONFIGURED", "ERROR")
    assert b["scenarios"]["current"]                  # the engine still ran
    assert b["facts"]["scenario_decided_by_engine"] == b["scenarios"]["current"]
    db.close()


def test_an_ai_that_invents_numbers_is_discarded_not_displayed(client):
    """A hallucinating narrator degrades to the deterministic brief — it
    never reaches the page, and the rejected values are kept for audit."""
    from app.database import SessionLocal
    from app.services.brief import build_brief

    _trend(client, "BRIEFHAL", "15m", 800.0, up=True)
    db = SessionLocal()
    good = build_brief(db, "BRIEFHAL",
                       call_fn=lambda p: "Structure and levels as recorded above.")
    assert good["narration"]["source"] == "AI"
    assert good["narration"]["grounding"]["verdict"] == "GROUNDED"

    liar = build_brief(db, "BRIEFHAL",
                       call_fn=lambda p: "Gold will hit 99999 within 3 hours, 82% odds.")
    assert liar["narration"]["source"] == "DETERMINISTIC"
    assert liar["narration"]["text"] == ""
    assert "99999" in liar["narration"]["grounding"]["invented_numbers"]

    boom = build_brief(db, "BRIEFHAL",
                       call_fn=lambda p: (_ for _ in ()).throw(RuntimeError("api down")))
    assert boom["narration"]["source"] == "DETERMINISTIC"
    assert boom["narration"]["grounding"]["verdict"] == "ERROR"
    db.close()


# ------------------------------------------- 4/5. freshness and news law

def test_stale_data_limits_the_brief_instead_of_pretending(client):
    from app.database import SessionLocal
    from app.services.brief import build_brief

    _trend(client, "BRIEFSTALE", "15m", 300.0, up=True, stale_days=6)
    db = SessionLocal()
    b = build_brief(db, "BRIEFSTALE")
    assert b["data_state"] != "LIVE"
    assert b["facts"]["warning"] == "DATA STALE — BRIEF LIMITED"
    db.close()


def test_missing_news_is_stated_as_unavailable_not_filled_in(client):
    from app.database import SessionLocal
    from app.services.brief import build_brief

    _trend(client, "BRIEFNONEWS", "15m", 55.0, up=True)
    db = SessionLocal()
    b = build_brief(db, "BRIEFNONEWS")
    assert b["news"] == [] and b["facts"]["news_available"] is False
    db.close()


def test_cited_events_carry_their_own_times_and_values(client):
    """Every news line the brief shows is a stored row with a timestamp —
    the AI is given facts, never asked to remember the calendar."""
    from datetime import timedelta

    from app.database import SessionLocal
    from app.models.trading import EconomicEvent
    from app.models.user import utcnow
    from app.services.brief import _news_rows

    db = SessionLocal()
    db.query(EconomicEvent).filter(EconomicEvent.title == "BRIEF TEST CPI").delete()
    db.add(EconomicEvent(title="BRIEF TEST CPI", impact="high", currency="USD",
                         affected_symbols=["BRIEFNEWS"], expected="3.1",
                         previous="3.0", actual="2.9",
                         event_time=utcnow() - timedelta(hours=2)))
    db.commit()
    rows = _news_rows(db, "BRIEFNEWS")
    assert len(rows) == 1
    r = rows[0]
    assert r["when"] == "released" and r["impact"] == "high"
    assert r["actual"] == "2.9" and r["expected"] == "3.1" and r["event_time"]
    assert _news_rows(db, "SOMEOTHERSYM") == []       # never borrowed
    db.query(EconomicEvent).filter(EconomicEvent.title == "BRIEF TEST CPI").delete()
    db.commit()
    db.close()


# --------------------------------------------------- 6. change tracking

def test_session_updates_read_as_changes_against_the_previous_brief(client):
    from app.database import SessionLocal
    from app.models.trading import MarketBrief
    from app.services.brief import _diff, latest, store_brief

    _trend(client, "BRIEFDIFF", "15m", 210.0, up=True)
    db = SessionLocal()
    db.query(MarketBrief).filter_by(symbol="BRIEFDIFF").delete()
    db.commit()
    first = store_brief(db, "BRIEFDIFF", kind="DAILY")
    assert first.changed == []                         # nothing to compare to
    second = store_brief(db, "BRIEFDIFF", kind="LONDON")
    assert second.previous_id == first.id
    assert latest(db, "BRIEFDIFF").id == second.id

    moved = _diff(first, {"current": "ABOVE ALL STORED LEVELS",
                          "bull": None, "bear": {"trigger": 111.0}}, 222.0)
    assert any("scenario:" in c for c in moved)
    assert any("price" in c for c in moved)
    db.query(MarketBrief).filter_by(symbol="BRIEFDIFF").delete()
    db.commit()
    db.close()


def test_a_stored_brief_is_reproducible_from_its_own_row(client):
    """Provenance: the fingerprint, the facts, the model and the prompt
    version live on the row, so any brief can be audited later."""
    from app.database import SessionLocal
    from app.models.trading import MarketBrief
    from app.services.brief import PROMPT_VERSION, store_brief

    _trend(client, "BRIEFPROV", "15m", 77.0, up=True)
    db = SessionLocal()
    db.query(MarketBrief).filter_by(symbol="BRIEFPROV").delete()
    db.commit()
    row = store_brief(db, "BRIEFPROV", kind="DAILY",
                      call_fn=lambda p: "Levels and structure as recorded.")
    assert row.prompt_version == PROMPT_VERSION
    assert row.narrative_source == "AI" and row.grounding["verdict"] == "GROUNDED"
    assert row.current_scenario == row.scenarios["current"]
    assert row.facts["levels"] is not None and row.data_state
    db.query(MarketBrief).filter_by(symbol="BRIEFPROV").delete()
    db.commit()
    db.close()


# ------------------------------- 7. no write path into the trading pipeline

def test_the_brief_layer_cannot_touch_the_trading_pipeline():
    """Static proof of the architecture rule: nothing in the brief service
    imports or calls an executor, a signal, a gate or an order."""
    from pathlib import Path

    src = Path("app/services/brief.py").read_text()
    for forbidden in ("Signal(", "dispatch", "execute", "place_order",
                      "PendingOrder", "council_", "risk_"):
        assert forbidden not in src, forbidden


def test_the_desk_shows_the_brief_under_the_selected_asset(user_client, client):
    """The page contract the user asked for: pick an asset, the brief for
    THAT asset appears below it, with its provenance and its disclaimer."""
    from app.database import SessionLocal
    from app.models.trading import MarketBrief
    from app.services.brief import store_brief

    _trend(client, "BRIEFDESK", "15m", 4000.0, up=True)
    db = SessionLocal()
    db.query(MarketBrief).filter_by(symbol="BRIEFDESK").delete()
    db.commit()
    store_brief(db, "BRIEFDESK", kind="DAILY")
    db.close()

    r = user_client.get("/desk?symbol=BRIEFDESK")
    assert r.status_code == 200
    body = r.text
    assert "Daily Market Brief" in body
    assert "Bullish scenario" in body and "Bearish scenario" in body
    assert "deterministic brief shown" in body        # no AI configured in tests
    assert "no path to Trade Desk levels" in body or "has no path to Trade Desk" in body
    assert "Recorded events cited" in body


def test_the_refresh_button_writes_a_brief_and_nothing_else(user_client, client):
    from app.database import SessionLocal
    from app.models.trading import MarketBrief

    _trend(client, "BRIEFPOST", "15m", 4000.0, up=True)
    db = SessionLocal()
    db.query(MarketBrief).filter_by(symbol="BRIEFPOST").delete()
    db.commit()
    db.close()

    r = user_client.post("/desk/brief", data={"symbol": "BRIEFPOST"},
                         follow_redirects=False)
    assert r.status_code == 303 and "/desk?symbol=BRIEFPOST" in r.headers["location"]
    db = SessionLocal()
    rows = db.query(MarketBrief).filter_by(symbol="BRIEFPOST").all()
    assert len(rows) == 1 and rows[0].symbol == "BRIEFPOST"
    db.query(MarketBrief).filter_by(symbol="BRIEFPOST").delete()
    db.commit()
    db.close()
