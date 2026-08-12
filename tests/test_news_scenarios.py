"""v2.9 News Scenario Planner — final architecture. Definition-of-Done:
frozen levels, two independent dimensions (economic surprise vs market
reaction), closed-bar-only confirmation (wicks never confirm), stale ⇒
no scenario, UNKNOWN stays UNKNOWN, INVALIDATED on failed acceptance,
immutable records, and the layer can never produce READY."""
import time
from datetime import timedelta

H = {"X-Brain-Secret": "test-brain-secret"}


def _seed(client, symbol, base=2000.0, offset_s=0, extra=None):
    end = int(time.time()) - offset_s
    candles, price = [], base
    for i in range(200):
        target = base + (i % 10) * 0.8
        candles.append({"ts": end - (200 - i) * 900, "o": price,
                        "h": max(price, target) + 1.0, "l": min(price, target) - 1.0,
                        "c": target, "v": 500})
        price = target
    if extra:
        candles.extend(extra)
    r = client.post("/webhooks/brain/candles", headers=H,
                    json={"symbol": symbol, "tf": "15m", "candles": candles})
    assert r.status_code == 200


# ------------------------------------------- DoD 12, 1, 2: levels frozen

def test_same_snapshot_same_levels_and_provenance(client):
    from app.database import SessionLocal
    from app.services.decision_snapshot import build_decision_snapshot
    from app.services.news_scenarios import EXT_ATR, build_scenarios

    _seed(client, "GOLD")
    db = SessionLocal()
    ds = build_decision_snapshot(db, "GOLD")
    db.close()
    a, b = build_scenarios(ds), build_scenarios(ds)
    assert a == b                                     # DoD 12: deterministic
    lv = a["levels_used"]
    assert abs(lv["up_extension"] - (lv["upper_trigger"] + EXT_ATR * lv["atr"])) < 0.02
    assert abs(lv["down_extension"] - (lv["lower_trigger"] - EXT_ATR * lv["atr"])) < 0.02
    assert lv["snapshot_fingerprint"] == ds["fingerprint"]
    assert lv["reference_level"] is not None
    # DoD 2: the numbers in the texts ARE the frozen levels — the phrasing
    # layer has no other numeric source (and no AI code path exists here).
    assert str(lv["upper_trigger"]) in a["upside"]["text"]
    assert str(lv["up_extension"]) in a["upside"]["text"]
    assert str(lv["lower_trigger"]) in a["downside"]["text"]
    assert "Only the Planner produces READY" in a["discipline"]


# ----------------------------------------- DoD 3, 7: surprise ≠ reaction

def test_surprise_classification_separate_and_unknown():
    from app.services.news_scenarios import classify_surprise

    assert classify_surprise("0.2%", "0.4%") == "HOT"      # materially above
    assert classify_surprise("0.2%", "0.0%") == "SOFT"     # materially below
    assert classify_surprise("0.2%", "0.21%") == "IN-LINE"
    assert classify_surprise("-2.1K", "-2.0K") == "IN-LINE"
    assert classify_surprise("3,200M", "4,100M") == "HOT"
    # DoD 7: missing/unparseable NEVER becomes a fake classification.
    assert classify_surprise(None, "0.4%") == "UNKNOWN"
    assert classify_surprise("0.2%", None) == "UNKNOWN"
    assert classify_surprise("n/a", "words") == "UNKNOWN"


# ------------------------------------- DoD 4, 5, 8: closed-bar confirmation

def test_wick_never_confirms_and_failed_acceptance_invalidates(client):
    """Candle store is append-only per timestamp, so each case gets its
    own symbol + record; scenarios carry a minimal valid shape so any
    page render mid-suite stays safe."""
    from app.database import SessionLocal
    from app.models.trading import NewsScenario
    from app.models.user import utcnow
    from app.services.news_scenarios import reaction_state

    db = SessionLocal()
    # Whole-minute event time: candle timestamps store whole seconds, so a
    # microsecond-carrying ev would exclude the first post-event bar.
    ev = utcnow().replace(second=0, microsecond=0) - timedelta(minutes=90)
    epoch = int(ev.timestamp())
    stub_scn = {"upside": {"condition": "t", "text": "t"},
                "downside": {"condition": "t", "text": "t"},
                "range": {"condition": "t", "text": "t"}, "discipline": "t"}

    def case(symbol, specs):
        rec = NewsScenario(symbol=symbol, event_title=f"Conf {symbol} V29",
                           event_time=ev, event_impact="high",
                           context={"upper_trigger": 900.0, "lower_trigger": 700.0,
                                    "up_extension": 950.0, "down_extension": 650.0,
                                    "atr": 10.0},
                           scenarios=stub_scn)
        db.add(rec)
        db.commit()
        payload = [{"ts": epoch + i * 900, "o": o, "h": h, "l": l, "c": c, "v": 100}
                   for i, (o, h, l, c) in enumerate(specs)]
        assert client.post("/webhooks/brain/candles", headers=H,
                           json={"symbol": symbol, "tf": "15m",
                                 "candles": payload}).status_code == 200
        return rec

    # DoD 4: wicks pierce 900 but both bars CLOSE inside -> RANGE, no confirm.
    rec = case("NSCONFA", [(850, 905, 845, 880), (880, 910, 860, 870)])
    st = reaction_state(db, rec)
    assert st["reaction"] == "RANGE"
    assert st["scenario_status"] == "RANGE / NO CONFIRMATION"
    assert st["bar_results"] == ["inside", "inside"]

    # DoD 8: bar1 closes above, bar2 fails acceptance -> INVALIDATED.
    rec = case("NSCONFB", [(850, 915, 845, 910), (910, 915, 860, 870)])
    st = reaction_state(db, rec)
    assert st["scenario_status"] == "INVALIDATED" and st["reaction"] == "RANGE"
    assert st["bar_results"] == ["closed above", "inside"]

    # DoD 5: two CLOSED closes above -> CONFIRMED UPSIDE 2/2.
    rec = case("NSCONFC", [(850, 915, 845, 910), (910, 930, 905, 925)])
    st = reaction_state(db, rec)
    assert st["reaction"] == "UPSIDE" and st["scenario_status"] == "CONFIRMED"
    assert st["confirmation"] == "2/2"

    for sym in ("NSCONFA", "NSCONFB", "NSCONFC"):
        db.query(NewsScenario).filter_by(symbol=sym).delete()
    db.commit()
    db.close()


# --------------------------------------------------- DoD 6: stale gate

def test_stale_data_produces_no_scenario(client):
    from app.database import SessionLocal
    from app.services.decision_snapshot import build_decision_snapshot
    from app.services.news_scenarios import build_scenarios

    _seed(client, "NSSTALE", offset_s=86400 * 3)
    db = SessionLocal()
    ds = build_decision_snapshot(db, "NSSTALE")
    db.close()
    assert ds["freshness"]["candles"]["state"] == "STALE"
    assert build_scenarios(ds) is None


# ----------------------- DoD 1, 9, 10, 11: record, immutability, no READY

def test_full_cycle_frozen_scored_immutable_never_ready(admin_client, client):
    from app.database import SessionLocal
    from app.models.trading import EconomicEvent, NewsScenario
    from app.models.user import utcnow
    from app.routers.planner import build_plan
    from app.services.news_scenarios import evaluate, maybe_record

    _seed(client, "GOLD")
    db = SessionLocal()
    ev_t = utcnow() + timedelta(hours=2)
    db.add(EconomicEvent(title="CPI Cycle V29", impact="high", currency="USD",
                         affected_symbols=["GOLD"], mapping_note="from feed",
                         expected="0.2%", previous="0.3%", event_time=ev_t))
    db.commit()

    plan_before = build_plan(db, "GOLD", utcnow())["status"]
    assert maybe_record(db) == 1                      # DoD 1: frozen pre-event
    assert maybe_record(db) == 0
    # DoD 9+10: recording a scenario changes NOTHING in the planner.
    assert build_plan(db, "GOLD", utcnow())["status"] == plan_before

    gold_rec = db.query(NewsScenario).filter_by(symbol="GOLD", event_time=ev_t).first()
    assert gold_rec.scenarios["upside"] and gold_rec.context["upper_trigger"]

    # Evaluation on a dedicated symbol whose ONLY candles are the crafted
    # pre/post bars (GOLD's live seed would interleave with the window).
    past = utcnow().replace(second=0, microsecond=0) - timedelta(hours=4)
    lead = db.query(EconomicEvent).filter_by(title="CPI Cycle V29").first()
    lead.event_time, lead.actual = past, "0.5%"       # HOT print
    rec = NewsScenario(symbol="EVALSYM", event_title="CPI Cycle V29",
                       event_time=past, event_impact="high",
                       context=dict(gold_rec.context),
                       scenarios=dict(gold_rec.scenarios))
    db.add(rec)
    db.commit()
    frozen_levels = dict(rec.context)
    frozen_scn = dict(rec.scenarios)
    upper, ext, atr = (rec.context["upper_trigger"], rec.context["up_extension"],
                       rec.context["atr"])
    epoch = int(past.timestamp())
    bars = [{"ts": epoch - 900, "o": upper - atr, "h": upper - 0.5 * atr,
             "l": upper - 1.5 * atr, "c": upper - atr, "v": 500}]   # pre bar
    price = upper - atr
    for i in range(8):
        target = ext + atr if i >= 2 else upper + 0.6 * atr * (i + 1)
        bars.append({"ts": epoch + i * 900, "o": price,
                     "h": target + 0.5, "l": price - 0.5, "c": target, "v": 900})
        price = target
    assert client.post("/webhooks/brain/candles", headers=H,
                       json={"symbol": "EVALSYM", "tf": "15m", "candles": bars}).status_code == 200

    assert evaluate(db) >= 1
    db.expire_all()
    rec = db.get(NewsScenario, rec.id)
    # DoD 3 (integration): both dimensions recorded independently.
    assert rec.outcome["econ_surprise"] == "HOT"
    assert rec.outcome["market_reaction"] == "UPSIDE"
    assert rec.outcome["scenario_status"] == "CONFIRMED"
    assert rec.outcome["confirmation"] == "2/2"
    assert rec.outcome["bar_1_result"] == "closed above"
    assert rec.outcome["follow_through"] is True
    # DoD 11: levels and scenarios byte-identical after scoring; scored once.
    assert rec.context == frozen_levels and rec.scenarios == frozen_scn
    assert evaluate(db) == 0

    page = admin_client.get("/planner")
    assert page.status_code == 200
    for token in ("News Scenario Planner", "UPSIDE", "DOWNSIDE", "RANGE",
                  "SEPARATE dimensions", "events scored"):
        assert token in page.text

    db.query(NewsScenario).delete()
    db.delete(db.query(EconomicEvent).filter_by(title="CPI Cycle V29").first())
    db.commit()
    db.close()


def test_event_state_card(client, admin_client):
    """NEWS EVENT STATE: pre-event shows SCENARIO ONLY, expected/previous,
    UNKNOWN surprise until an actual exists, FROZEN levels, WAITING
    reaction and 0/2 confirmation."""
    from app.database import SessionLocal
    from app.models.trading import EconomicEvent, NewsScenario
    from app.models.user import utcnow
    from app.services.news_scenarios import event_state, maybe_record

    _seed(client, "GOLD")
    db = SessionLocal()
    ev_t = utcnow() + timedelta(hours=1)
    db.add(EconomicEvent(title="NFP State V29", impact="high", currency="USD",
                         affected_symbols=["GOLD"], mapping_note="from feed",
                         expected="180K", previous="210K", event_time=ev_t))
    db.commit()
    maybe_record(db)
    st = event_state(db)
    assert st is not None and st["title"] == "NFP State V29"
    assert "SCENARIO ONLY" in st["phase"] and st["in_min"] > 0
    assert st["expected"] == "180K" and st["actual"] is None
    assert st["surprise"] == "UNKNOWN"                # no actual yet
    assert st["levels"] == "FROZEN"
    assert st["reaction"] == "WAITING" and st["confirmation"] == "0/2"
    assert st["scenario_status"] == "NOT CONFIRMED"

    page = admin_client.get("/planner")
    assert "NFP State V29" in page.text and "Economic surprise" in page.text

    db.query(NewsScenario).delete()
    db.delete(db.query(EconomicEvent).filter_by(title="NFP State V29").first())
    db.commit()
    db.close()


def test_simultaneous_events_count_once(client):
    from app.database import SessionLocal
    from app.models.trading import EconomicEvent, NewsScenario
    from app.models.user import utcnow
    from app.services.news_scenarios import _dedupe, maybe_record

    _seed(client, "GOLD")
    db = SessionLocal()
    ev_t = utcnow() + timedelta(hours=3)
    for title in ("CPI m/m V29", "CPI y/y V29", "Core CPI m/m V29"):
        db.add(EconomicEvent(title=title, impact="high", currency="USD",
                             affected_symbols=["GOLD"], mapping_note="from feed",
                             event_time=ev_t))
    db.commit()
    assert maybe_record(db) == 1                      # merged, not three
    rec = db.query(NewsScenario).filter_by(symbol="GOLD", event_time=ev_t).first()
    assert " + " in rec.event_title
    rows = db.query(NewsScenario).filter_by(symbol="GOLD").all()
    assert len(_dedupe(rows)) == len({(r.symbol, r.event_time) for r in rows})
    db.query(NewsScenario).filter_by(event_time=ev_t).delete()
    for title in ("CPI m/m V29", "CPI y/y V29", "Core CPI m/m V29"):
        db.delete(db.query(EconomicEvent).filter_by(title=title).first())
    db.commit()
    db.close()
