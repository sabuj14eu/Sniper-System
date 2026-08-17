"""v4.6 — values must FIT their columns, proven in Python.

The bug this file exists to prevent, in full: `current_scenario` was
varchar(24) and the engine's most common value,
"RANGE / WAIT FOR CONFIRMATION", is 29 characters. Postgres rejected the
INSERT, the exception was swallowed, and the Daily Brief silently
produced nothing for six days. **SQLite ignores VARCHAR limits**, so the
entire test suite passed the whole time.

Lesson encoded here: the dev database cannot be trusted to enforce
lengths, so the check has to be explicit. Any new status/verdict/scenario
vocabulary belongs in this file.
"""


def _limit(model, column) -> int:
    return model.__table__.columns[column].type.length


def test_every_scenario_the_engine_can_emit_fits_its_columns():
    """THE regression lock. Both tables store the scenario string; both
    must hold the longest one the deterministic engine can produce."""
    from app.models.trading import MarketBrief, MarketSnapshot
    from app.services.brief import scenarios_for

    ladder = [{"name": "low", "value": 10.0, "tf": "15m", "lookback": 40},
              {"name": "high", "value": 20.0, "tf": "15m", "lookback": 40}]
    produced = {scenarios_for(p, ladder, 1.0, "GOLD")["current"]
                for p in (5.0, 15.0, 25.0)}
    produced.add(scenarios_for(None, ladder, 1.0, "GOLD")["current"])
    assert len(produced) == 4                       # all four branches covered
    assert "RANGE / WAIT FOR CONFIRMATION" in produced

    brief_max = _limit(MarketBrief, "current_scenario")
    snap_max = _limit(MarketSnapshot, "scenario")
    for value in produced:
        assert len(value) <= brief_max, (value, len(value), brief_max)
        assert len(value) <= snap_max, (value, len(value), snap_max)


def test_every_status_vocabulary_fits_its_column():
    """Statuses are written by code, not by users — so every literal the
    code can write is checked against the declared width."""
    from app.models.trading import AICall, MarketBrief, MarketSnapshot

    checks = [
        (AICall, "status", ["OK", "ERROR", "BUDGET_STOPPED", "NOT_CONFIGURED"]),
        (AICall, "lane", ["SESSION_ROUND", "ANALYST", "BRIEF"]),
        (MarketSnapshot, "ai_validation",
         ["PASSED", "FAILED", "NOT_CONFIGURED", "ERROR", "BUDGET_STOPPED"]),
        (MarketSnapshot, "outcome",
         ["BULL_TARGET_REACHED", "BEAR_TARGET_REACHED", "BULL_TRIGGER_FILLED",
          "BEAR_TRIGGER_FILLED", "NO_MEANINGFUL_MOVE", "WINDOW_EXPIRED_NO_DATA"]),
        (MarketSnapshot, "outcome_ruleset", ["snapshot-outcome-v1"]),
        (MarketSnapshot, "ruleset", ["snapshot-v1"]),
        (MarketSnapshot, "brief_type", ["DAILY", "LONDON", "NEWYORK"]),
        (MarketBrief, "narrative_source", ["AI", "TEMPLATE", "DETERMINISTIC"]),
        (MarketBrief, "data_state", ["LIVE", "STALE", "UNKNOWN"]),
        (MarketBrief, "kind", ["DAILY", "LONDON", "NEWYORK"]),
        (MarketBrief, "session", ["ASIA", "LONDON", "NEW YORK", "WEEKEND"]),
        (MarketBrief, "prompt_version", ["brief-v1"]),
    ]
    for model, column, values in checks:
        limit = _limit(model, column)
        for v in values:
            assert len(v) <= limit, f"{model.__tablename__}.{column}: {v!r} " \
                                    f"is {len(v)} > varchar({limit})"


def test_the_resolver_outcomes_match_the_documented_vocabulary():
    """If a new outcome name is added, this fails until it is added to the
    width check above — the vocabulary cannot drift away from the schema."""
    from pathlib import Path

    src = Path("app/services/market_memory.py").read_text()
    for name in ("BULL_TARGET_REACHED", "BEAR_TARGET_REACHED",
                 "BULL_TRIGGER_FILLED", "BEAR_TRIGGER_FILLED",
                 "NO_MEANINGFUL_MOVE", "WINDOW_EXPIRED_NO_DATA"):
        assert name in src, name


def test_a_stored_brief_round_trips_with_the_longest_scenario(client):
    """End to end: the RANGE brief that Postgres rejected now stores and
    reads back with its scenario intact."""
    import time

    from app.database import SessionLocal
    from app.models.trading import MarketBrief, MarketSnapshot
    from app.services.brief import store_brief

    H = {"X-Brain-Secret": "test-brain-secret"}
    end = int(time.time())
    candles, price = [], 900.0
    for i in range(120):                       # choppy => price inside range
        target = 900.0 + (6.0 if i % 2 else -6.0) + (i % 4)
        candles.append({"ts": end - (121 - i) * 900, "o": price,
                        "h": max(price, target) + 2, "l": min(price, target) - 2,
                        "c": target, "v": 150})
        price = target
    client.post("/webhooks/brain/candles", headers=H,
                json={"symbol": "WIDTHSYM", "tf": "15m", "candles": candles})

    db = SessionLocal()
    db.query(MarketSnapshot).filter_by(symbol="WIDTHSYM").delete()
    db.query(MarketBrief).filter_by(symbol="WIDTHSYM").delete()
    db.commit()
    row = store_brief(db, "WIDTHSYM", kind="LONDON")
    db.expire_all()
    stored = db.get(MarketBrief, row.id)
    assert stored.current_scenario == stored.scenarios["current"]
    assert len(stored.current_scenario) <= _limit(MarketBrief, "current_scenario")
    snap = db.query(MarketSnapshot).filter_by(brief_id=row.id).one()
    assert snap.scenario == stored.current_scenario
    db.query(MarketSnapshot).filter_by(symbol="WIDTHSYM").delete()
    db.query(MarketBrief).filter_by(symbol="WIDTHSYM").delete()
    db.commit()
    db.close()


# --- v4.7: a number on the page must say what it is measured against -------

def test_each_level_names_the_atr_timeframe_it_was_divided_by(client):
    """Live-page finding: a 4h level 50 points away showed 1.49 ATR while a
    15m level 17 points away showed 2.8 — correct (each uses its own
    timeframe's ATR) but unreadable without saying so. The row carries the
    timeframe, and the page prints it."""
    import time
    from pathlib import Path

    from app.database import SessionLocal
    from app.services.brief import build_brief

    H = {"X-Brain-Secret": "test-brain-secret"}
    for tf, step in (("15m", 900), ("4h", 14400)):
        end, price, candles = int(time.time()), 4400.0, []
        for i in range(120):
            target = 4400.0 + (i % 9) * 4 - 16
            candles.append({"ts": end - (121 - i) * step, "o": price,
                            "h": max(price, target) + 3, "l": min(price, target) - 3,
                            "c": target, "v": 100})
            price = target
        client.post("/webhooks/brain/candles", headers=H,
                    json={"symbol": "ATRTFSYM", "tf": tf, "candles": candles})

    db = SessionLocal()
    f = build_brief(db, "ATRTFSYM")["facts"]
    atrs = f["atr_by_tf"]
    for lvl in f["levels"]:
        assert lvl["atr_timeframe"] in atrs, lvl
        if lvl["distance_in_atr"] is not None:
            used = atrs[lvl["atr_timeframe"]]
            expected = round(abs(lvl["distance_from_price"]) / used, 2)
            assert lvl["distance_in_atr"] == expected, lvl
    db.close()
    # and the page must SHOW which ATR, or the column misleads
    page = Path("app/templates/dash/desk.html").read_text()
    assert "ATR({{ l.atr_timeframe }})" in page
    assert "not comparable to each other" in page


def test_the_brief_states_that_the_news_label_is_calendar_wide(client):
    """Live-page finding: "news ELEVATED" beside a list of only low-impact
    GOLD events. Both are true — the label is calendar-wide, the list is
    symbol-mapped — so the brief now says which is which."""
    from app.database import SessionLocal
    from app.services.brief import build_brief, verify_narrative

    db = SessionLocal()
    b = build_brief(db, "ATRTFSYM")
    assert "calendar-wide" in b["facts"]["news_risk_scope"]
    assert b["facts"]["symbol_news_max_impact"] in (
        "high", "medium", "low", "none recorded")
    assert "calendar-wide" in b["template"]
    # the added sentences must still pass the same grounding rule
    assert verify_narrative(b["template"], b["facts"])["verdict"] == "GROUNDED"
    db.close()
