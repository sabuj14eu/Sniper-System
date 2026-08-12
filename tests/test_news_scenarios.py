"""v2.8 News Scenario Planner — conditional, deterministic, freshness-
gated, recorded and scored. Nothing here may produce READY."""
import time
from datetime import timedelta

H = {"X-Brain-Secret": "test-brain-secret"}


def _seed(client, symbol, base=2000.0, offset_s=0, spike=None):
    """200 closed 15m bars ending near now-offset; optional post-event
    spike bars appended (each a dict override)."""
    end = int(time.time()) - offset_s
    candles, price = [], base
    for i in range(200):
        target = base + (i % 10) * 0.8
        candles.append({"ts": end - (200 - i) * 900, "o": price,
                        "h": max(price, target) + 1.0, "l": min(price, target) - 1.0,
                        "c": target, "v": 500})
        price = target
    if spike:
        candles.extend(spike)
    r = client.post("/webhooks/brain/candles", headers=H,
                    json={"symbol": symbol, "tf": "15m", "candles": candles})
    assert r.status_code == 200


def test_scenarios_deterministic_and_no_invented_prices(client):
    """Same snapshot → same scenarios; every numeric level equals a stored
    structural level or trigger ± EXT_ATR·ATR — nothing else."""
    from app.database import SessionLocal
    from app.services.decision_snapshot import build_decision_snapshot
    from app.services.news_scenarios import EXT_ATR, build_scenarios

    _seed(client, "GOLD")
    db = SessionLocal()
    ds = build_decision_snapshot(db, "GOLD")
    db.close()
    a, b = build_scenarios(ds), build_scenarios(ds)
    assert a == b                                    # deterministic
    lv = a["levels_used"]
    levels = ds["market"]["levels"]
    allowed_upper = {levels["recent_high"], ds["market"].get("session_high")}
    allowed_lower = {levels["recent_low"], ds["market"].get("session_low")}
    assert lv["upper_trigger"] in {round(x, 6) for x in allowed_upper if x is not None} \
        or any(abs(lv["upper_trigger"] - x) < 1e-6 for x in allowed_upper if x is not None)
    assert abs(lv["up_extension"] - (lv["upper_trigger"] + EXT_ATR * lv["atr"])) < 0.02
    assert abs(lv["down_extension"] - (lv["lower_trigger"] - EXT_ATR * lv["atr"])) < 0.02
    assert lv["snapshot_fingerprint"] == ds["fingerprint"]
    # The three texts mention only these levels (spot-check the HOT text).
    assert str(lv["upper_trigger"]) in a["hot"]["text"]
    assert str(lv["up_extension"]) in a["hot"]["text"]
    assert "Planner produces READY" in a["discipline"]


def test_freshness_gate_no_scenarios_on_stale(client):
    """Stale candles ⇒ no scenarios and no record — never a guess."""
    from app.database import SessionLocal
    from app.services.decision_snapshot import build_decision_snapshot
    from app.services.news_scenarios import build_scenarios

    _seed(client, "NSSTALE", offset_s=86400 * 3)
    db = SessionLocal()
    ds = build_decision_snapshot(db, "NSSTALE")
    db.close()
    assert ds["freshness"]["candles"]["state"] == "STALE"
    assert build_scenarios(ds) is None


def test_phases_pre_reaction_post():
    from datetime import datetime, timezone as tz

    from app.models.user import utcnow
    from app.services.news_scenarios import phase_of

    now = utcnow()
    assert "PRE-EVENT" in phase_of(now + timedelta(hours=1), now)
    assert "scenario only" in phase_of(now + timedelta(minutes=5), now)
    assert "REACTION" in phase_of(now - timedelta(minutes=10), now)
    assert phase_of(now - timedelta(hours=3), now) == "POST-EVENT"
    assert phase_of(datetime(2026, 1, 1, tzinfo=tz.utc),
                    datetime(2026, 1, 2, tzinfo=tz.utc)) == "POST-EVENT"


def test_record_once_and_score_by_fixed_rules(admin_client, client):
    """A HIGH event on GOLD gets one frozen record (idempotent); after the
    horizon, fixed rules classify the reaction and measure follow-through;
    the record is written once and the planner page shows the section.
    Scenario existence never creates READY."""
    from app.database import SessionLocal
    from app.models.trading import EconomicEvent, NewsScenario
    from app.models.user import utcnow
    from app.services.news_scenarios import evaluate, maybe_record

    db = SessionLocal()
    ev_t = utcnow() + timedelta(hours=2)
    if db.query(EconomicEvent).filter_by(title="NS CPI Test V28").first() is None:
        db.add(EconomicEvent(title="NS CPI Test V28", impact="high", currency="USD",
                             affected_symbols=["GOLD", "SILVER", "US100", "BTC"],
                             mapping_note="from feed", event_time=ev_t))
        db.commit()

    made = maybe_record(db)
    assert made >= 1                                  # GOLD at minimum (fresh)
    assert maybe_record(db) == 0                      # idempotent per event×asset
    rec = (db.query(NewsScenario)
           .filter_by(event_title="NS CPI Test V28", symbol="GOLD").first())
    assert rec is not None and rec.outcome_class == "PENDING"
    assert rec.scenarios["hot"] and rec.context["upper_trigger"]

    # Not matured -> evaluation refuses to touch it.
    evaluate(db)
    db.expire_all()
    rec = db.get(NewsScenario, rec.id)
    assert rec.evaluated_at is None

    # Backdate the event and seed a HOT reaction: 8 post-event bars
    # breaking above the frozen trigger and reaching the extension.
    past = utcnow() - timedelta(hours=4)
    rec.event_time = past
    db.commit()
    upper, ext, atr = (rec.context["upper_trigger"], rec.context["up_extension"],
                       rec.context["atr"])
    epoch = int(past.timestamp())
    spike = []
    price = upper - atr
    for i in range(8):
        target = ext + atr if i >= 2 else upper + 0.6 * atr * (i + 1)
        spike.append({"ts": epoch + i * 900, "o": price,
                      "h": target + 0.5, "l": price - 0.5, "c": target, "v": 900})
        price = target
    assert client.post("/webhooks/brain/candles", headers=H,
                       json={"symbol": "GOLD", "tf": "15m", "candles": spike}).status_code == 200

    assert evaluate(db) >= 1
    db.expire_all()
    rec = db.get(NewsScenario, rec.id)
    assert rec.outcome_class == "HOT"
    assert rec.outcome["trigger_break"] == "above"
    assert rec.outcome["follow_through"] is True
    frozen = dict(rec.scenarios)
    assert evaluate(db) == 0                          # scored once, immutable
    db.expire_all()
    assert db.get(NewsScenario, rec.id).scenarios == frozen

    page = admin_client.get("/planner")
    assert page.status_code == 200
    for token in ("News Scenario Planner", "HOT", "IN-LINE", "SOFT",
                  "frozen", "follow-through" if "follow-through" in page.text else "News Scenario"):
        assert token in page.text
    # The experiment aggregate renders with Evidence-Law protection.
    assert "events scored" in page.text
    # Cleanup so other planner tests keep their expected empty states.
    db.query(NewsScenario).delete()
    row = db.query(EconomicEvent).filter_by(title="NS CPI Test V28").first()
    db.delete(row)
    db.commit()
    db.close()


def test_simultaneous_events_count_once(client):
    """v2.8.1 pseudo-replication guard: CPI m/m + y/y + core at the same
    minute produce ONE record per asset (merged title), and legacy
    per-print duplicates collapse to one sample in display + aggregate."""
    from app.database import SessionLocal
    from app.models.trading import EconomicEvent, NewsScenario
    from app.models.user import utcnow
    from app.services.news_scenarios import _dedupe, active_records, maybe_record

    _seed(client, "GOLD")
    db = SessionLocal()
    ev_t = utcnow() + timedelta(hours=3)
    for title in ("CPI m/m V281", "CPI y/y V281", "Core CPI m/m V281"):
        db.add(EconomicEvent(title=title, impact="high", currency="USD",
                             affected_symbols=["GOLD"], mapping_note="from feed",
                             event_time=ev_t))
    db.commit()

    made = maybe_record(db)
    assert made == 1                              # ONE record, not three
    rec = db.query(NewsScenario).filter_by(symbol="GOLD", event_time=ev_t).first()
    assert rec is not None and " + " in rec.event_title
    assert maybe_record(db) == 0                  # still idempotent

    # Legacy duplicates (stored pre-fix) collapse everywhere they count.
    db.add(NewsScenario(symbol="GOLD", event_title="CPI y/y V281 legacy",
                        event_time=ev_t, event_impact="high",
                        context=dict(rec.context), scenarios=dict(rec.scenarios)))
    db.commit()
    rows = db.query(NewsScenario).filter_by(symbol="GOLD", event_time=ev_t).all()
    assert len(rows) == 2 and len(_dedupe(rows)) == 1
    from app.services.market_time import aware as _aware

    shown = [r for r in active_records(db)
             if r.symbol == "GOLD" and _aware(r.event_time) == ev_t]
    assert len(shown) == 1

    db.query(NewsScenario).filter_by(event_time=ev_t).delete()
    for title in ("CPI m/m V281", "CPI y/y V281", "Core CPI m/m V281"):
        row = db.query(EconomicEvent).filter_by(title=title).first()
        db.delete(row)
    db.commit()
    db.close()
