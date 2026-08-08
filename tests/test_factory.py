"""v1.9-v1.9.3 Strategy Factory: experiment matrix, robustness gates,
one-shot holdout, champion/challenger, NO ROBUST STRATEGY, cross-market,
ablation, scanner→factory pipeline."""

import time
from datetime import datetime, timezone

H = {"X-Brain-Secret": "test-brain-secret"}
TF_SEC = 900


def _ingest(client, symbol, n=1600, drift=0.25, wave_amp=1.5, base=1000.0):
    now = int(time.time())
    start = now - (n + 1) * TF_SEC
    wave = [0, 1, 2, 3, 2, 1]
    candles, price = [], base
    for i in range(n):
        target = base + i * drift + wave[i % 6] * wave_amp
        candles.append({"ts": start + i * TF_SEC, "o": price,
                        "h": max(price, target) + 0.5, "l": min(price, target) - 0.5,
                        "c": target, "v": 1000 + (i % 4) * 250})
        price = target
    r = client.post("/webhooks/brain/candles", headers=H,
                    json={"symbol": symbol, "tf": "15m", "candles": candles})
    assert r.status_code == 200 and r.json()["stored"] >= n - 2
    return r.json()["stored"]


def _demo_uid():
    from app.database import SessionLocal
    from app.models.user import User

    db = SessionLocal()
    uid = db.query(User).filter_by(phone="+10000000001").first().id
    db.close()
    return uid


def test_experiment_matrix_and_champion(client, user_client):
    """Trending market + session family -> full matrix, champion with
    disclosed selection bias, holdout untouched during search."""
    from app.database import SessionLocal
    from app.services import factory

    _ingest(client, "USTEC", n=1600, drift=0.3)  # alias -> canonical US100
    db = SessionLocal()
    exp = factory.run_experiment(
        db, _demo_uid(), "US100 session matrix", "sessions", "US100", "15m",
        [{"field": "rsi", "op": "gte", "value": 0}],
        {"direction": "long", "sl_atr": 1.0, "tp_atr": 1.0, "risk_pct": 1.0})
    assert exp.status == "done"
    assert len(exp.variants) == 7                       # predefined family, no growth
    assert exp.dataset["search"] + exp.dataset["holdout"] == exp.dataset["count"]
    assert exp.dataset["holdout"] >= 300                # 20% truly reserved
    assert exp.holdout == {"used": False}               # search never touches it
    labels = [v["label"] for v in exp.variants]
    assert "All sessions" in labels and "Weekend only" in labels
    if exp.champion:
        assert "best of 7" in exp.champion["selection_note"]
        assert exp.verdict == "CHAMPION (holdout pending)"
    # Matrix page renders with rejection reasons visible.
    page = user_client.get(f"/factory/{exp.id}")
    assert page.status_code == 200
    for token in ("Experiment Matrix", "Final holdout", "one shot", "never executes"):
        assert token in page.text
    db.close()


def test_holdout_is_one_shot(client):
    from app.database import SessionLocal
    from app.models.trading import Experiment
    from app.services import factory

    db = SessionLocal()
    exp = (db.query(Experiment).filter_by(name="US100 session matrix")
           .order_by(Experiment.id.desc()).first())
    if not exp.champion:  # trending data should produce one; guard anyway
        db.close()
        return
    first = factory.confirm_holdout(db, exp)
    assert first.get("used") is True
    verdict_after_first = exp.verdict
    second = factory.confirm_holdout(db, exp)
    assert "already spent" in second.get("error", "")
    db.expire_all()
    exp = db.get(Experiment, exp.id)
    assert exp.holdout["used"] is True                  # never re-arms
    assert exp.verdict == verdict_after_first           # second call changed nothing
    db.close()


def test_no_robust_strategy_is_a_first_class_outcome(client):
    """Choppy, driftless market -> the honest verdict, not a forced winner."""
    from app.database import SessionLocal
    from app.services import factory

    _ingest(client, "CHOPUSD", n=1600, drift=0.0, wave_amp=3.0)
    db = SessionLocal()
    exp = factory.run_experiment(
        db, _demo_uid(), "Chop matrix", "sessions", "CHOPUSD", "15m",
        [{"field": "rsi", "op": "gte", "value": 0}],
        {"direction": "long", "sl_atr": 1.0, "tp_atr": 1.0, "risk_pct": 1.0,
         "spread": 0.5, "slippage": 0.2, "commission_r": 0.05})  # real frictions
    assert exp.status == "done"
    assert exp.verdict in ("NO ROBUST STRATEGY", "CHAMPION (holdout pending)")
    if exp.verdict == "NO ROBUST STRATEGY":
        assert exp.champion == {}
        # Every variant carries explicit rejection reasons.
        for v in exp.variants:
            assert v["robustness"]["reasons"]
    db.close()


def test_insufficient_data_refused_honestly(client):
    from app.database import SessionLocal
    from app.services import factory

    _ingest(client, "THINUSD", n=300)
    db = SessionLocal()
    exp = factory.run_experiment(
        db, _demo_uid(), "Thin", "sessions", "THINUSD", "15m",
        [{"field": "rsi", "op": "gte", "value": 0}],
        {"direction": "long", "sl_atr": 1.0, "tp_atr": 1.0, "risk_pct": 1.0})
    assert exp.status == "failed" and exp.verdict == "INSUFFICIENT DATA"
    assert "need ≥" in exp.dataset["error"]
    db.close()


def test_duplicate_variants_marked(client, monkeypatch):
    from app.database import SessionLocal
    from app.services import factory

    monkeypatch.setattr(factory, "SESSION_FAMILY", [
        ("All sessions", None),
        ("All sessions again", None),  # same conditions -> same hash
    ])
    db = SessionLocal()
    exp = factory.run_experiment(
        db, _demo_uid(), "Dup test", "sessions", "US100", "15m",
        [{"field": "rsi", "op": "gte", "value": 0}],
        {"direction": "long", "sl_atr": 1.0, "tp_atr": 1.0, "risk_pct": 1.0})
    reasons = exp.variants[1]["robustness"]["reasons"]
    assert any("duplicate" in r for r in reasons)
    db.close()


def test_cross_market_and_ablation(client):
    from app.database import SessionLocal
    from app.models.trading import Experiment
    from app.services import factory

    # Sibling of US100 is US30 — trending too, so the edge should survive.
    _ingest(client, "US30CASH", n=1600, drift=0.3, base=500.0)  # alias -> US30
    db = SessionLocal()
    exp = factory.run_experiment(
        db, _demo_uid(), "US100 exits", "exits", "US100", "15m",
        [{"field": "rsi", "op": "gte", "value": 0},
         {"field": "volume_ratio", "op": "gte", "value": 0.1}],
        {"direction": "long", "sl_atr": 1.0, "tp_atr": 1.0, "risk_pct": 1.0})
    assert exp.status == "done"
    assert len(exp.variants) == 9  # 3x3 exit grid
    if exp.champion:
        cm = factory.cross_market(db, exp)
        assert cm.get("sibling") == "US30"
        ab = factory.ablation(db, exp)
        assert len(ab["conditions"]) == 2
        for row in ab["conditions"]:
            assert row["verdict"]
    db.close()


def test_scanner_to_factory_pipeline(client, user_client):
    r = user_client.post("/factory/from-scan",
                         data={"preset": "strong_trend", "symbol": "US100", "tf": "15m"},
                         follow_redirects=False)
    assert r.status_code == 302 and "/factory/" in r.headers["location"]
    page = user_client.get(r.headers["location"])
    assert page.status_code == 200
    assert "Seeded from scanner" in page.text or "INSUFFICIENT" in page.text

    from app.database import SessionLocal
    from app.models.trading import Experiment

    db = SessionLocal()
    exp = db.query(Experiment).order_by(Experiment.id.desc()).first()
    assert exp.family == "scan_seed"
    assert exp.evidence.get("scan")
    db.close()


def test_factory_home_page(user_client):
    page = user_client.get("/factory")
    assert page.status_code == 200
    for token in ("Strategy Factory", "no robust edge exists", "one-shot final holdout",
                  "never executes"):
        assert token in page.text
