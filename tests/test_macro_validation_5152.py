"""v5.152 — P1/P2 of Shyam's review of 2026-10-14:

5.  the weights are the fixed baseline — nothing tunes them;
6.  the FINAL holdout is SEALED until a human spends it once (audited), and
    events are grouped by release instant / board-day, never by asset row;
7–9. walk-forward with folds, baselines, value added, net after cost,
    MFE/MAE, calibration — every number with its n;
10. read-only; 11. agreement + event risk apart from any setup;
12. two statuses, no CONFIDENCE row; 13. forecast records carry their rule.
"""
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from app.database import SessionLocal

UTC = timezone.utc


def _clean_reactions(db, titles, asset):
    from app.models.platform import SystemSetting
    from app.models.trading import EconomicEvent, MacroReaction

    ids = [e.id for e in db.query(EconomicEvent).filter(EconomicEvent.title.in_(titles)).all()]
    if ids:
        db.query(MacroReaction).filter(MacroReaction.event_id.in_(ids)).delete(synchronize_session=False)
    db.query(EconomicEvent).filter(EconomicEvent.title.in_(titles)).delete(synchronize_session=False)
    db.query(SystemSetting).filter(SystemSetting.key == "macro:holdout_spent:reactions:CPI").delete()
    db.commit()


def _release(db, title, at, asset, ret60=-0.3):
    from app.models.trading import EconomicEvent, MacroReaction
    from app.services.macro_reactions import RULE

    e = EconomicEvent(title=title, impact="high", currency="USD", affected_symbols=["GOLD"],
                      expected="0.3%", previous="0.2%", actual="0.4%", event_time=at)
    db.add(e)
    db.commit()
    db.add(MacroReaction(ruleset=RULE, event_id=e.id, event_title=title, family="CPI", release_at=at, asset=asset,
                         tf_used="1m", base_price=100.0, validated=True, surprise=0.1, surprise_sign="HIGHER",
                         ret_5=ret60 / 4, ret_15=ret60 / 2, ret_30=ret60, ret_60=ret60, ret_240=ret60 * 1.5,
                         max_up_240=0.3, max_down_240=-0.3, atr_pre_pct=0.1, spread_pre=20.0,
                         bars_in_window=250, coverage="FULL", overlap_n=0))
    db.commit()
    return e


def test_the_final_holdout_is_sealed_until_spent_once_and_the_spend_is_audited(client, admin_client):
    from app.models.user import AuditLog
    from app.services import macro_reactions as mr
    from app.services import macro_validation as mv

    base = datetime(2015, 3, 4, 13, 30, tzinfo=UTC)                     # a year no other test populates
    asset, titles = "US100", [f"CPI m/m SL{i}" for i in range(11)]      # US100: convention sign −1, so hit-60 is measurable
    db = SessionLocal()
    try:
        _clean_reactions(db, titles, asset)
        for i in range(10):
            _release(db, titles[i], base + timedelta(days=7 * i), asset)
        now = base + timedelta(days=80)
        a = mr.analysis(db, asset, now=now)
        b = {x["sign"]: x for x in next(f for f in a["families"] if f["family"] == "CPI")["buckets"]}["HIGHER"]
        # SEALED: the two newest releases are counted, never read
        assert a["holdout_events"]["CPI"] == 2 and a["sealed_events"]["CPI"] == 2 and a["seals"]["CPI"] is None
        assert b["search"]["n"] == 8 and b["holdout"]["n"] == 0 and b["holdout"]["sealed"] == 2
        assert b["holdout"]["hit_60_pct"] is None and b["all"]["n"] == 8        # "all" reads only what is revealed
        assert b["status"] == "PRELIMINARY" and "FINAL HOLDOUT SEALED (2 held)" in b["why"]
        # a human spends it once, through the admin route, with the actor in the audit log
        before = db.query(AuditLog).filter(AuditLog.action == "macro_holdout_spend").count()
        r = admin_client.post("/admin/macro/holdout/spend", data={"experiment": "reactions:CPI", "note": "test spend"},
                              follow_redirects=False)
        assert r.status_code == 302
        db.expire_all()
        seal = mv.holdout_spent(db, "reactions:CPI")
        assert seal and seal["actor"].startswith("admin:") and len(seal["keys"]) == 2 and "test spend" in seal["note"]
        assert db.query(AuditLog).filter(AuditLog.action == "macro_holdout_spend").count() == before + 1
        a2 = mr.analysis(db, asset, now=now)
        b2 = {x["sign"]: x for x in next(f for f in a2["families"] if f["family"] == "CPI")["buckets"]}["HIGHER"]
        assert b2["holdout"]["n"] == 2 and b2["holdout"]["sealed"] == 0 and b2["holdout"]["hit_60_pct"] == 100
        assert a2["seals"]["CPI"] == seal["at"] and b2["all"]["n"] == 10
        # a second spend changes nothing; a release that arrives later is a NEW sealed holdout
        admin_client.post("/admin/macro/holdout/spend", data={"experiment": "reactions:CPI", "note": "again"},
                          follow_redirects=False)
        db.expire_all()
        assert mv.holdout_spent(db, "reactions:CPI") == seal
        _release(db, titles[10], base + timedelta(days=70), asset)
        a3 = mr.analysis(db, asset, now=now)
        b3 = {x["sign"]: x for x in next(f for f in a3["families"] if f["family"] == "CPI")["buckets"]}["HIGHER"]
        assert b3["holdout"]["sealed"] == 1 and b3["holdout"]["n"] == 1 and "SEALED (1 held)" in b3["why"]
        # an unknown experiment is refused, not guessed
        assert admin_client.post("/admin/macro/holdout/spend", data={"experiment": "weights:GOLD"},
                                 follow_redirects=False).status_code == 400
    finally:
        _clean_reactions(db, titles, asset)
        db.close()


def test_the_reactions_ladder_never_climbs_past_preliminary_on_a_sealed_holdout():
    from app.services.macro_reactions import HOLDOUT_N, _blocks, _bucket_stats, _ladder

    def row(ret60, at):
        return SimpleNamespace(ret_5=ret60 / 4, ret_15=None, ret_30=None, ret_60=ret60, ret_240=ret60 * 2,
                               max_up_240=0.3, max_down_240=-0.3, atr_pre_pct=0.1, spread_pre=0.1, base_price=100.0,
                               release_at=at)
    strong = _bucket_stats([row(-0.3, datetime(2015, 1, 1, tzinfo=UTC)) for _ in range(HOLDOUT_N)], -1)
    assert _ladder({"n": 80, "hit_60_pct": 70}, strong, 0.05)[0] == "TRADING-USEFUL"       # revealed and agreeing
    status, why = _ladder({"n": 80, "hit_60_pct": 70}, {"n": 0}, 0.05, sealed_n=HOLDOUT_N)
    assert status == "PRELIMINARY" and "FINAL HOLDOUT SEALED (20 held)" in why
    # chronological blocks: the search rows in time order, each with its n
    rows = [row(-0.3 if i % 5 else 0.3, datetime(2015, 1, 1, tzinfo=UTC) + timedelta(days=i)) for i in range(20)]
    blocks = _blocks(rows, -1)
    assert len(blocks) == 4 and all(b["n"] == 5 for b in blocks) and blocks[0]["from"] < blocks[-1]["to"]
    assert all(b["hit_60_pct"] == 80 for b in blocks)
    assert _blocks(rows[:6], -1) == []                                                      # under 2 × PRELIM_N: no blocks


def test_walk_forward_groups_by_board_day_with_baselines_and_a_sealed_final(client):
    from app.models.platform import SystemSetting
    from app.models.trading import MacroPrediction
    from app.services import macro_validation as mv

    prefix = "wf-test-v1"
    db = SessionLocal()
    try:
        db.query(MacroPrediction).filter(MacroPrediction.rule.like(f"{prefix}:%")).delete(synchronize_session=False)
        db.query(SystemSetting).filter(SystemSetting.key == "macro:holdout_spent:calls:GOLD").delete()
        db.commit()
        t0 = datetime(2014, 1, 6, 12, tzinfo=UTC)
        for i in range(25):
            made = t0 + timedelta(days=3 * i)
            hit = i % 5 != 4                                              # 4 of 5 right
            for asset in ("GOLD", "SILVER"):                              # two correlated calls of ONE board-day
                db.add(MacroPrediction(rule=f"{prefix}:{asset}", made_at=made, resolves_at=made + timedelta(days=7),
                                       direction="UP", confidence=70.0 if i % 2 else 90.0, basis="t",
                                       inputs={"components": {"inflation": 10, "fed": -5}, "symbol": asset},
                                       outcome="HIT" if hit else "MISS", ref_price=100.0,
                                       settle_price=101.0 if hit else 99.0, scored_at=made + timedelta(days=7)))
        db.commit()
        wf = mv.walk_forward(db, rule_prefix=prefix, now=t0 + timedelta(days=100))
        assert wf["events"] == 25                                         # board-days, not 50 rows
        g = wf["assets"]["GOLD"]
        assert g["events_search"] == 20 and g["events_final"] == 5 and g["events_sealed"] == 5 and g["events_revealed"] == 0
        assert g["engine"]["decided"] == 20 and g["engine"]["accuracy"] == 80.0 and g["engine"]["wilson_low"] is not None
        assert g["final_holdout"] == {"n": 0, "sealed": True} and g["spent"] is None
        assert g["ladder"] == "PRELIMINARY" and "30 more events" in g["why"]
        assert g["baselines"]["always_UP"]["accuracy"] == 80.0 and g["baselines"]["always_DOWN"]["accuracy"] == 20.0
        assert g["baselines"]["persistence"]["n"] >= 19
        assert g["value_added"]["delta_pct"] == 0.0 and g["value_added"]["separated"] is False
        assert g["components"]["inflation"]["accuracy"] == 80.0 and g["components"]["fed"]["accuracy"] == 20.0
        assert [f["fold"] for f in g["folds"]] == sorted(f["fold"] for f in g["folds"]) and len(g["folds"]) >= 2
        assert set(g["calibration"]) <= {"≤60%", "60–85%", ">85%"} and sum(c["decided"] for c in g["calibration"].values()) == 20
        assert "fixed baseline" in wf["note"] and wf["promotion"]["TRADING-USEFUL"].startswith("VALIDATED and")
        # spend once → the final five are read; the seal names the keys
        assert isinstance(mv.experiment_keys(db, "calls:GOLD"), list)     # the real experiment's own keys, whatever other tests left
        rec = mv.spend_holdout(db, "calls:GOLD", actor="admin:test", keys=mv.split_holdout(
            sorted({r.made_at.date().isoformat() for r in db.query(MacroPrediction).filter(MacroPrediction.rule == f"{prefix}:GOLD")}),
            None)["final"], note="t")
        assert len(rec["keys"]) == 5
        wf2 = mv.walk_forward(db, rule_prefix=prefix, now=t0 + timedelta(days=100))
        g2 = wf2["assets"]["GOLD"]
        assert g2["events_revealed"] == 5 and g2["events_sealed"] == 0 and g2["final_holdout"]["decided"] == 5
        assert g2["engine"]["decided"] == 20                              # the search never grows into the final
    finally:
        db.query(MacroPrediction).filter(MacroPrediction.rule.like(f"{prefix}:%")).delete(synchronize_session=False)
        db.query(SystemSetting).filter(SystemSetting.key == "macro:holdout_spent:calls:GOLD").delete()
        db.commit()
        db.close()


def test_every_forecast_record_carries_its_model_reference_horizon_expiry_and_rule(client):
    from app.models.trading import Candle, MacroPrediction
    from app.services import macro_scorecard as ms
    from app.services.macro_engine import RULE, forecast_record, record_calls
    from app.version import VERSION

    now = datetime(2013, 5, 6, 12, tzinfo=UTC)
    db = SessionLocal()
    try:
        for rule in (f"{RULE}:%", ms.PREDICTION_RULE):
            db.query(MacroPrediction).filter(MacroPrediction.rule.like(rule),
                                             MacroPrediction.made_at <= now + timedelta(days=1)).delete(synchronize_session=False)
        db.query(Candle).filter(Candle.symbol == "DXY", Candle.tf == "1d", Candle.ts == now - timedelta(days=1)).delete()
        db.add(Candle(symbol="DXY", tf="1d", ts=now - timedelta(days=1), open=100, high=100, low=100, close=100.5))
        db.commit()
        fake = {"assets": {a: {"word": "BALANCED", "score": 1.0, "completeness": 0.7, "why": "t", "preliminary": False}
                           for a in ("USD", "GOLD", "SILVER", "US100")},
                "layers": {"economic_assessment": {}, "data_completeness": {"pct": 50}}}
        assert record_calls(db, fake, now=now) == 4
        usd = db.query(MacroPrediction).filter(MacroPrediction.rule == f"{RULE}:USD", MacroPrediction.made_at == now).one()
        rec = usd.inputs
        assert rec["model_version"] == f"{RULE}@{VERSION}" and rec["made_at"] == now.isoformat()
        assert rec["reference_price"] == 100.5 and rec["reference_source"] == "DXY 1d close of 2013-05-05"
        assert rec["horizon_days"] == 7 and rec["expires_at"] == (now + timedelta(days=7)).isoformat()
        assert rec["scoring_rule"].startswith("HIT when DXY") and "FLAT inside ±0.15%" in rec["scoring_rule"]
        assert usd.outcome == "PENDING" and usd.ref_price == 100.5
        gold = db.query(MacroPrediction).filter(MacroPrediction.rule == f"{RULE}:GOLD", MacroPrediction.made_at == now).one()
        assert gold.inputs["reference_price"] is None or gold.inputs["reference_source"].startswith("GOLD 1d close")
        # the USD scorecard call carries the same record
        row = ms.record(db, now=now)
        assert row is not None
        srow = db.query(MacroPrediction).filter(MacroPrediction.rule == ms.PREDICTION_RULE, MacroPrediction.made_at == now).one()
        assert srow.inputs["model_version"] == f"{ms.PREDICTION_RULE}@{VERSION}" and srow.inputs["horizon_days"] == 7
        assert srow.inputs["reference_source"] == "DXY 1d close of 2013-05-05" and "UNKNOWN call" in srow.inputs["scoring_rule"]
        # the page's call list can read it back
        acc = ms.accuracy(db)
        mine = next(r for r in acc["rows"] if r["made_at"].replace(tzinfo=UTC) == now)
        assert mine["record"]["model_version"] == srow.inputs["model_version"] and mine["ref_price"] == 100.5
        # a record without a candle says so instead of inventing a reference
        empty = forecast_record("x", now, 7, "NOPE", None, scoring_rule="r")
        assert empty["reference_price"] is None and empty["reference_source"] == "no NOPE 1d candle"
    finally:
        for rule in (f"{RULE}:%", ms.PREDICTION_RULE):
            db.query(MacroPrediction).filter(MacroPrediction.rule.like(rule),
                                             MacroPrediction.made_at <= now + timedelta(days=1)).delete(synchronize_session=False)
        db.query(Candle).filter(Candle.symbol == "DXY", Candle.tf == "1d", Candle.ts == now - timedelta(days=1)).delete()
        db.commit()
        db.close()


def test_two_statuses_stand_apart_agreement_and_event_risk_are_context_not_direction(client, user_client, admin_client):
    from app.models.trading import EconomicEvent
    from app.services.macro_engine import agreement, board, event_risk

    db = SessionLocal()
    now = datetime(2012, 2, 1, 12, tzinfo=UTC)
    titles = ["Non-Farm Employment Change ER1", "Non-Farm Employment Change ER1", "Building Permits ER1"]
    try:
        db.query(EconomicEvent).filter(EconomicEvent.title.in_(titles)).delete(synchronize_session=False)
        db.add(EconomicEvent(title=titles[0], impact="high", currency="USD", affected_symbols=["GOLD"],
                             expected="150K", previous="140K", event_time=now + timedelta(hours=3)))
        db.add(EconomicEvent(title=titles[1], impact="high", currency="USD", affected_symbols=["GOLD"],
                             expected="150K", previous="140K", event_time=now + timedelta(hours=3)))   # the feed's duplicate
        db.add(EconomicEvent(title=titles[2], impact="low", currency="USD", affected_symbols=["GOLD"],
                             event_time=now + timedelta(hours=5)))
        db.commit()
        # a missing calendar is UNKNOWN, never "none"
        assert event_risk(db, now, calendar={})["state"] == "UNKNOWN"
        assert event_risk(db, now, calendar={"last_post_at": "x", "age_min": 3000})["state"] == "UNKNOWN"
        er = event_risk(db, now, calendar={"last_post_at": "x", "age_min": 5})
        assert er["state"] == "1 HIGH-IMPACT USD RELEASE(S) INSIDE 24 H" and len(er["events"]) == 1
        assert er["events"][0]["in_h"] == 3.0 and er["events"][0]["consensus"] == "150K"
        assert "not a direction" in er["why"]
        # agreement: with / against / missing, never a direction
        a = {"word": "SUPPORTIVE", "score": 30.0,
             "rows": [{"name": "Inflation", "effect": 12.0}, {"name": "Fed", "effect": -3.0}, {"name": "USD", "effect": None}]}
        ag = agreement(a)
        assert ag["word"] == "MIXED" and ag["with"] == ["Inflation"] and ag["against"] == ["Fed"] and ag["missing"] == ["USD"]
        assert agreement({"word": "UNKNOWN", "score": None, "rows": []})["word"] == "UNKNOWN"
        assert agreement({"word": "HEADWIND", "score": -20.0, "rows": [{"name": "A", "effect": -5.0}, {"name": "B", "effect": 6.0}]})["word"] == "CONFLICT"
        # the board carries both statuses, apart, and the old word says it is deprecated
        b = board(db, now=now)
        st = b["statuses"]
        assert {"data_completeness", "predictive_validation"} <= set(st)
        assert st["data_completeness"]["word"] in ("NONE", "LOW", "PARTIAL", "HIGH") and "eligible" in st["data_completeness"]
        assert st["predictive_validation"]["word"] in ("NO RECORD", "PRELIMINARY", "MEASURED") and "n" in st["predictive_validation"]
        assert "deprecated" in b["confidence"] and b["event_risk"]["state"] and all("agreement" in x for x in b["assets"].values())
    finally:
        db.query(EconomicEvent).filter(EconomicEvent.title.in_(titles)).delete(synchronize_session=False)
        db.commit()
        db.close()
    page = user_client.get("/macro").text
    assert "VALIDATION LADDER" in page and "EVENT RISK" in page and "DECISION ELIGIBILITY" in page
    assert ">CONFIDENCE</td>" not in page                                # one word carrying two facts is gone
    assert "not a direction for any setup" in page and "walk-forward validation" in page
    assert "FINAL holdout" in page
    sys_page = admin_client.get("/admin/system").text
    assert "/admin/macro/holdout/spend" in sys_page and "Spend once" in sys_page


def test_nothing_in_the_validation_layer_can_reach_an_executor_and_no_api_route_writes():
    import inspect

    from app.main import app
    from app.services import macro_reactions, macro_validation

    for mod in (macro_validation, macro_reactions):
        text = inspect.getsource(mod)
        for banned in ("bridge", "dispatch(", "place_order", "executor_client", "mt5.", "FeatureFlag", "weights("):
            assert banned not in text, (mod.__name__, banned)
    for route in app.routes:
        path = getattr(route, "path", "")
        if path.startswith("/api/v1/macro"):
            assert (getattr(route, "methods", set()) or set()) <= {"GET", "HEAD"}, path
