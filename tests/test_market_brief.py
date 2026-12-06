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
    assert b["narration"]["source"] == "TEMPLATE"
    assert b["narration"]["text"] == ""
    assert b["template"]                              # the words still exist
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
    assert liar["narration"]["source"] == "TEMPLATE"
    assert liar["narration"]["text"] == ""
    assert "99999" in liar["narration"]["grounding"]["invented_numbers"]

    boom = build_brief(db, "BRIEFHAL",
                       call_fn=lambda p: (_ for _ in ()).throw(RuntimeError("api down")))
    assert boom["narration"]["source"] == "TEMPLATE"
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
    imports or calls an executor, a signal, a gate or an order.

    The token list names the RISK ENGINE and the COUNCIL specifically, not
    the bare prefixes "risk_"/"council_": "news risk" is core domain
    vocabulary in this file, and a guard that fires on `news_risk_scope`
    only teaches the next person to delete the guard. Test A below is the
    stricter twin — it checks both services and ignores docstrings."""
    from pathlib import Path

    src = Path("app/services/brief.py").read_text()
    for forbidden in ("Signal(", "dispatch", "execute", "place_order",
                      "PendingOrder", "council_verdict", "council_status",
                      "risk_manager", "risk_engine", "emergency_stop"):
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

    r = user_client.get("/desk/context?symbol=BRIEFDESK")
    assert r.status_code == 200
    body = r.text
    assert "Daily Market Brief" in body
    assert "Bullish scenario" in body and "Bearish scenario" in body
    assert "template brief shown" in body             # no AI configured in tests
    assert "Level ladder as recorded" in body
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
    assert r.status_code == 303 and "/desk/context?symbol=BRIEFPOST" in r.headers["location"]
    db = SessionLocal()
    rows = db.query(MarketBrief).filter_by(symbol="BRIEFPOST").all()
    assert len(rows) == 1 and rows[0].symbol == "BRIEFPOST"
    db.query(MarketBrief).filter_by(symbol="BRIEFPOST").delete()
    db.commit()
    db.close()


# ============================================================================
# v4.2 — MARKET-STATE MEMORY (user specification, 2026-08-14)
#
#   "Make the Daily Brief create clean, immutable market-state memory that
#    can later teach the system."
#
# Tests A-E are the audit set the user asked for, verbatim in intent.
# ============================================================================

# ---------------------------------------------- the TEMPLATE brief itself

def test_the_template_brief_says_the_same_thing_in_plainer_words(client):
    """User decision: "if api dead ... it will look similar. Main point is
    not good language. main is price show right place in structure wise."
    So the template brief must carry the price, the structure and every
    level — the AI only changes the wording."""
    from app.database import SessionLocal
    from app.services.brief import build_brief

    _trend(client, "TPLBRIEF", "15m", 2000.0, up=True)
    _trend(client, "TPLBRIEF", "1h", 2000.0, up=True)
    db = SessionLocal()
    b = build_brief(db, "TPLBRIEF")
    text = b["template"]
    assert str(b["price"]) in text                     # the price is printed
    assert "Structure by timeframe" in text
    assert "ATR" in text
    for key in ("bull", "bear"):
        sc = b["scenarios"].get(key)
        if sc:
            assert str(sc["trigger"]) in text          # every trigger printed
    assert "not a forecast" in text and "not an order" in text
    db.close()


def test_the_template_brief_passes_the_same_grounding_check_as_the_ai(client):
    """The fallback narrator is held to the identical standard: every
    number it prints must exist in the validated facts."""
    from app.database import SessionLocal
    from app.services.brief import build_brief, verify_narrative

    for sym, base in (("TPLGRD1", 1750.0), ("TPLGRD2", 0.9), ("TPLGRD3", 30500.0)):
        _trend(client, sym, "15m", base, up=True)
        _trend(client, sym, "1h", base, up=False)
        db = SessionLocal()
        b = build_brief(db, sym)
        check = verify_narrative(b["template"], b["facts"])
        assert check["verdict"] == "GROUNDED", (sym, check["invented_numbers"])
        db.close()


def test_every_published_level_carries_its_own_source_and_distance(client):
    """A number without a source is a bug (Freshness Law). Each level names
    its timeframe, its lookback and how far price is from it, in ATR."""
    from app.database import SessionLocal
    from app.services.brief import build_brief

    _trend(client, "LADDERSYM", "15m", 640.0, up=True)
    _trend(client, "LADDERSYM", "4h", 640.0, up=True)
    db = SessionLocal()
    lv = build_brief(db, "LADDERSYM")["facts"]["levels"]
    assert lv
    for l in lv:
        assert l["level_price"] is not None
        assert l["level_type"] in ("resistance", "support", "session_high",
                                   "session_low", "structure_level")
        assert l["source"] and l["source_timeframe"]
        assert l["distance_from_price"] is not None
        assert l["distance_in_atr"] is None or l["distance_in_atr"] >= 0
    # sorted low -> high, so the ladder reads like the chart
    assert lv == sorted(lv, key=lambda x: x["level_price"])
    db.close()


# ------------------------------------------------- TEST A: no trading path

def test_A_the_brief_and_the_memory_have_no_write_path_to_trading():
    """The permanent architecture rule, checked as source, not as promise:
    neither the brief nor the memory layer may reference an order, an
    executor, MT5, v7, the brain, the council or the risk manager."""
    from pathlib import Path

    # NOTE: the token list names the RISK ENGINE specifically, not the bare
    # prefix "risk_" — "news risk" is core domain vocabulary here, and a
    # guard that fires on `news_risk_scope` teaches people to weaken it.
    # These are the names that would mean a real write path.
    forbidden = ("PendingOrder", "place_order", "dispatch", "executor",
                 "mt5", "MT5", "v7", "council", "Council", "RiskManager",
                 "risk_manager", "riskmanager", "risk_engine",
                 "emergency_stop", "Signal(")
    for path in ("app/services/brief.py", "app/services/market_memory.py"):
        src = Path(path).read_text()
        code = "\n".join(ln for ln in src.splitlines()
                         if not ln.strip().startswith("#"))
        # docstrings state the rule; the CODE must not name these at all
        body = code.split('"""')
        executable = "".join(body[::2])
        for token in forbidden:
            assert token not in executable, f"{path}: {token}"


# ------------------------------------------------- TEST B: reproducibility

def test_B_same_inputs_produce_the_same_facts_scenario_and_levels(client):
    """Determinism is the whole claim. Nothing may drift between two
    builds over identical stored candles."""
    from app.database import SessionLocal
    from app.services.brief import build_brief

    _trend(client, "REPROSYM", "15m", 123.0, up=True)
    _trend(client, "REPROSYM", "1h", 123.0, up=True)
    db = SessionLocal()
    a = build_brief(db, "REPROSYM")
    b = build_brief(db, "REPROSYM")
    assert a["scenarios"] == b["scenarios"]
    assert a["facts"]["levels"] == b["facts"]["levels"]
    assert a["price"] == b["price"] and a["fingerprint"] == b["fingerprint"]
    assert a["template"] == b["template"]              # same words, too
    db.close()


# ------------------------------------------ TEST C: AI cannot change facts

def test_C_a_hallucinating_ai_leaves_the_stored_snapshot_untouched(client):
    """If the model writes "Gold = 4520" and 4520 is not in the facts, the
    narrative is REJECTED and the recorded market state is unaffected."""
    from app.database import SessionLocal
    from app.models.trading import MarketBrief, MarketSnapshot
    from app.services.brief import store_brief

    _trend(client, "AIFACTS", "15m", 900.0, up=True)
    db = SessionLocal()
    db.query(MarketSnapshot).filter_by(symbol="AIFACTS").delete()
    db.query(MarketBrief).filter_by(symbol="AIFACTS").delete()
    db.commit()

    honest = store_brief(db, "AIFACTS", kind="DAILY")
    truth = db.query(MarketSnapshot).filter_by(symbol="AIFACTS",
                                              brief_id=honest.id).one()

    liar = store_brief(db, "AIFACTS", kind="LONDON",
                       call_fn=lambda p: "Gold = 4520 and momentum is 91%.")
    assert liar.narrative == "" and liar.narrative_source == "TEMPLATE"
    lied = db.query(MarketSnapshot).filter_by(symbol="AIFACTS",
                                             brief_id=liar.id).one()
    assert lied.ai_validation == "FAILED"
    assert lied.scenario == truth.scenario            # facts unchanged by AI
    assert lied.current_price == truth.current_price
    assert lied.levels == truth.levels
    # the rejected words are kept for audit on the brief, never as evidence
    assert "4520" in liar.grounding["invented_numbers"]
    assert not hasattr(lied, "narrative")
    db.query(MarketSnapshot).filter_by(symbol="AIFACTS").delete()
    db.query(MarketBrief).filter_by(symbol="AIFACTS").delete()
    db.commit()
    db.close()


# ------------------------------------------ TEST D: historical immutability

def test_D_a_stored_snapshot_cannot_be_rewritten_when_the_market_moves(client):
    """The 19:00 record said news=LOW, scenario=RANGE, price=4390. At 20:00
    the world changed. The 19:00 row must still say exactly that — enforced
    at the ORM level, not by good intentions."""
    from app.database import SessionLocal
    from app.models.trading import MarketSnapshot, SnapshotImmutable
    from app.models.user import utcnow

    db = SessionLocal()
    db.query(MarketSnapshot).filter_by(symbol="IMMUTSYM").delete()
    db.commit()
    snap = MarketSnapshot(symbol="IMMUTSYM", timestamp_utc=utcnow(),
                          session="LONDON", brief_type="DAILY",
                          current_price=4390.0, news_state="LOW",
                          scenario="RANGE / WAIT FOR CONFIRMATION",
                          levels=[{"level_price": 4400.0}])
    db.add(snap)
    db.commit()
    sid = snap.id

    for field, value in (("current_price", 4425.0), ("news_state", "HIGH"),
                         ("scenario", "ABOVE ALL STORED LEVELS"),
                         ("levels", [])):
        setattr(snap, field, value)
        try:
            db.commit()
            raise AssertionError(f"history was rewritten: {field}")
        except SnapshotImmutable:
            db.rollback()

    fresh = db.get(MarketSnapshot, sid)
    assert fresh.current_price == 4390.0 and fresh.news_state == "LOW"
    assert fresh.scenario == "RANGE / WAIT FOR CONFIRMATION"
    assert fresh.levels == [{"level_price": 4400.0}]
    db.query(MarketSnapshot).filter_by(symbol="IMMUTSYM").delete()
    db.commit()
    db.close()


def test_D2_the_outcome_columns_are_the_only_ones_that_may_fill_in_later():
    """The guard must not freeze the resolver out of its own job."""
    from app.models.trading import (FROZEN_SNAPSHOT_FIELDS,
                                    OUTCOME_SNAPSHOT_FIELDS, MarketSnapshot)

    cols = {c.key for c in MarketSnapshot.__table__.columns}
    assert FROZEN_SNAPSHOT_FIELDS | OUTCOME_SNAPSHOT_FIELDS | {"id"} == cols
    assert not (FROZEN_SNAPSHOT_FIELDS & OUTCOME_SNAPSHOT_FIELDS)


# ------------------------------------------------- TEST E: no look-ahead

def test_E_an_outcome_cannot_exist_before_its_window_has_closed(client):
    """A snapshot inside its observation window has NO outcome. Writing one
    early is exactly the leakage this table exists to prevent."""
    from datetime import timedelta

    from app.database import SessionLocal
    from app.models.trading import MarketSnapshot
    from app.models.user import utcnow
    from app.services.market_memory import OBSERVATION_H, resolve_snapshots

    db = SessionLocal()
    db.query(MarketSnapshot).filter_by(symbol="WINDOWSYM").delete()
    young = MarketSnapshot(symbol="WINDOWSYM", timestamp_utc=utcnow() - timedelta(hours=1),
                           brief_type="DAILY", current_price=100.0,
                           scenario="RANGE / WAIT FOR CONFIRMATION",
                           bullish_trigger=110.0, observation_h=OBSERVATION_H)
    db.add(young)
    db.commit()
    assert young.outcome is None                       # never at birth

    resolve_snapshots(db)
    db.refresh(young)
    assert young.outcome is None and young.resolved_at is None
    assert young.mfe_atr is None and young.time_to_event_min is None
    db.query(MarketSnapshot).filter_by(symbol="WINDOWSYM").delete()
    db.commit()
    db.close()


def test_the_resolver_measures_what_price_actually_did_after_the_window():
    """Not a prediction and not a label invented now: the first thing that
    happened, when it happened, and the excursions around it."""
    from datetime import datetime, timedelta, timezone
    from types import SimpleNamespace as Bar

    from app.models.trading import MarketSnapshot
    from app.services.market_memory import measure

    t0 = datetime(2026, 1, 1, tzinfo=timezone.utc)
    snap = MarketSnapshot(symbol="M", timestamp_utc=t0, current_price=100.0,
                          atr_by_tf={"15m": 10.0}, bullish_trigger=110.0,
                          bearish_trigger=90.0, bullish_targets=[120.0],
                          bearish_targets=[80.0])

    def bar(i, h, l):
        return Bar(ts=t0 + timedelta(minutes=15 * i), open=100, high=h, low=l,
                   close=(h + l) / 2)

    quiet = measure(snap, [bar(1, 104, 98), bar(2, 105, 99)])
    assert quiet["outcome"] == "NO_MEANINGFUL_MOVE"
    assert quiet["mfe_atr"] == 0.5 and quiet["mae_atr"] == -0.2
    assert quiet["time_to_event_min"] is None

    up = measure(snap, [bar(1, 104, 98), bar(2, 111, 103), bar(3, 121, 112)])
    assert up["outcome"] == "BULL_TRIGGER_FILLED" and up["time_to_event_min"] == 30
    assert up["detail"]["bull_target_min"] == 45

    dn = measure(snap, [bar(1, 101, 89)])
    assert dn["outcome"] == "BEAR_TRIGGER_FILLED" and dn["time_to_event_min"] == 15

    assert measure(snap, [])["outcome"] == "NO_DATA"   # never guessed


def test_snapshots_are_written_for_every_brief_and_chained(client):
    """Item 5 of the spec: DAILY -> LONDON -> NEW YORK, each referencing the
    previous snapshot, so state transitions can be studied later."""
    from app.database import SessionLocal
    from app.models.trading import MarketBrief, MarketSnapshot
    from app.services.brief import store_brief
    from app.services.market_memory import memory_stats

    _trend(client, "CHAINSYM", "15m", 480.0, up=True)
    db = SessionLocal()
    db.query(MarketSnapshot).filter_by(symbol="CHAINSYM").delete()
    db.query(MarketBrief).filter_by(symbol="CHAINSYM").delete()
    db.commit()
    for kind in ("DAILY", "LONDON", "NEWYORK"):
        store_brief(db, "CHAINSYM", kind=kind)
    rows = (db.query(MarketSnapshot).filter_by(symbol="CHAINSYM")
            .order_by(MarketSnapshot.id).all())
    assert [r.brief_type for r in rows] == ["DAILY", "LONDON", "NEWYORK"]
    assert rows[0].previous_snapshot_id is None
    assert rows[1].previous_snapshot_id == rows[0].id
    assert rows[2].previous_snapshot_id == rows[1].id
    for r in rows:
        assert r.outcome is None                       # nothing resolved yet
        assert r.ruleset == "snapshot-v1" and r.observation_h
        assert r.brief_id and r.data_freshness
    stats = memory_stats(db)
    assert stats["total"] >= 3 and stats["open"] >= 3
    db.query(MarketSnapshot).filter_by(symbol="CHAINSYM").delete()
    db.query(MarketBrief).filter_by(symbol="CHAINSYM").delete()
    db.commit()
    db.close()
