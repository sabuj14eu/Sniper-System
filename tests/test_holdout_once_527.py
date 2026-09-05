"""v5.27 — PLAT-HOLDOUT-1: the Model Lab holdout is spent once per
experiment and never re-armed (Quant Lab Law).

The bot session's audit (#7) found that every retrain re-evaluated the
test slice — a free second look, and a third, forever. The fix has to
decide what a NEW experiment is: a different HYPOTHESIS (symbol, tf,
horizon, feature set, engine version), never a different day. These
tests prove: training seals the slice; one spend works; a second spend
on the same experiment is refused, by another model too; a different
horizon is a different experiment; the pages render every state; the
backfill records looks that already happened.
"""
from tests.test_modellab import _demo_uid, _ensure_candles


def _train(client, name, horizon=8, symbol="MLXUSD"):
    from app.database import SessionLocal
    from app.services.modellab import train_model

    _ensure_candles(client, symbol=symbol)
    db = SessionLocal()
    try:
        m = train_model(db, _demo_uid(), name, symbol, "15m", horizon)
        assert not isinstance(m, dict), m
        return m.id
    finally:
        db.close()


def _clear_spends():
    from app.database import SessionLocal
    from app.models.trading import HoldoutSpend

    db = SessionLocal()
    try:
        db.query(HoldoutSpend).delete()
        db.commit()
    finally:
        db.close()


def test_training_seals_the_test_slice_and_a_retrain_does_not_rearm(client):
    from app.database import SessionLocal
    from app.models.trading import MLModel
    from app.services.modellab import SEALED, experiment_key, holdout_state

    a, b = _train(client, "seal A"), _train(client, "seal B")
    db = SessionLocal()
    try:
        ma, mb = db.get(MLModel, a), db.get(MLModel, b)
        for m in (ma, mb):
            assert m.metrics["test"]["state"] == SEALED
            assert set(m.metrics["test"]) <= {"state", "n", "experiment_key", "note"}
            assert "accuracy" not in m.metrics["test"]
        # same hypothesis ⇒ same experiment, whatever the day
        assert ma.metrics["experiment_key"] == mb.metrics["experiment_key"]
        assert ma.metrics["experiment_key"] == experiment_key("MLXUSD", "15m", 8)
        assert holdout_state(db, mb)["state"] == SEALED
    finally:
        db.close()


def test_the_date_range_is_not_part_of_the_experiment():
    """If it were, every day's new bars would re-arm the holdout."""
    from app.services.modellab import experiment_key

    assert experiment_key("GOLD", "15m", 8) == experiment_key("gold", "15m", 8)
    assert experiment_key("GOLD", "15m", 8) != experiment_key("GOLD", "15m", 12)
    assert experiment_key("GOLD", "15m", 8) != experiment_key("GOLD", "1h", 8)
    assert experiment_key("GOLD", "15m", 8) != experiment_key("GOLD", "15m", 8, engine_version="other")
    assert experiment_key("GOLD", "15m", 8) != experiment_key("GOLD", "15m", 8, features=["rsi"])


def test_one_spend_works_and_every_second_spend_is_refused(client):
    from app.database import SessionLocal
    from app.models.trading import HoldoutSpend, MLModel
    from app.services.modellab import (SPENT, SPENT_BY_OTHER, holdout_state,
                                       spend_holdout)

    _clear_spends()
    a, b = _train(client, "spend A"), _train(client, "spend B")
    db = SessionLocal()
    try:
        ma, mb = db.get(MLModel, a), db.get(MLModel, b)
        first = spend_holdout(db, ma, actor="test")
        assert first.get("ok"), first
        res = first["result"]
        assert res["state"] == SPENT and "accuracy" in res and "base_rate" in res
        assert res["trained_on"] == ma.dataset_fingerprint
        db.refresh(ma)
        assert ma.metrics["test"]["state"] == SPENT and ma.metrics["test"]["accuracy"] == res["accuracy"]

        again = spend_holdout(db, ma, actor="test")
        assert "error" in again and "already spent" in again["error"]

        other = spend_holdout(db, mb, actor="test")
        assert "error" in other and f"model #{a}" in other["error"]
        assert holdout_state(db, mb)["state"] == SPENT_BY_OTHER
        db.refresh(mb)
        assert mb.metrics["test"]["state"] == "SEALED"       # B never saw the slice
        assert db.query(HoldoutSpend).filter_by(experiment_key=ma.metrics["experiment_key"]).count() == 1
    finally:
        db.close()


def test_the_database_refuses_a_second_spend_even_past_the_read(client):
    """The UNIQUE key is the guarantee; the read is only the polite refusal."""
    from sqlalchemy.exc import IntegrityError

    from app.database import SessionLocal
    from app.models.trading import HoldoutSpend

    db = SessionLocal()
    try:
        key = db.query(HoldoutSpend).first().experiment_key
        db.add(HoldoutSpend(experiment_key=key, symbol="MLXUSD", tf="15m", horizon_bars=8))
        try:
            db.flush()
            raised = False
        except IntegrityError:
            raised = True
        db.rollback()
        assert raised
    finally:
        db.close()


def test_a_different_hypothesis_is_a_different_experiment(client):
    from app.database import SessionLocal
    from app.models.trading import MLModel
    from app.services.modellab import spend_holdout

    c = _train(client, "spend C h12", horizon=12)
    db = SessionLocal()
    try:
        out = spend_holdout(db, db.get(MLModel, c), actor="test")
        assert out.get("ok"), out
    finally:
        db.close()


def test_the_pages_render_sealed_spent_and_spent_by_other(client, user_client):
    """Rendered, not grepped: three conditional blocks, three renders."""
    from app.database import SessionLocal
    from app.models.trading import HoldoutSpend, MLModel

    db = SessionLocal()
    try:
        spend = db.query(HoldoutSpend).filter_by(symbol="MLXUSD", horizon_bars=8).first()
        spent_id = spend.model_id
        other_id = (db.query(MLModel).filter(MLModel.id != spent_id,
                                             MLModel.horizon_bars == 8,
                                             MLModel.symbol == "MLXUSD")
                    .order_by(MLModel.id.desc()).first().id)
    finally:
        db.close()
    sealed_id = _train(client, "render sealed", horizon=16)

    page = user_client.get(f"/modellab/{sealed_id}").text
    assert "SEALED" in page and "Spend the holdout" in page
    assert "Calibration (VALIDATION)" in page
    page = user_client.get(f"/modellab/{spent_id}").text
    assert "SPENT" in page and "Spend the holdout" not in page
    assert "Calibration (TEST)" in page
    page = user_client.get(f"/modellab/{other_id}").text
    assert f"SPENT BY MODEL #{spent_id}" in page and "judge this retrain on VALIDATION" in page
    assert "Spend the holdout" not in page
    home = user_client.get("/modellab").text
    assert "SEALED" in home and "SPENT" in home and "spent exactly once per experiment" in home


def test_the_button_spends_once_and_refuses_with_the_reason(client, user_client):
    from app.database import SessionLocal
    from app.models.user import AuditLog

    sealed_id = _train(client, "button", horizon=20)
    r = user_client.post(f"/modellab/{sealed_id}/holdout", follow_redirects=False)
    assert r.status_code == 302 and "msg=holdout+spent" in r.headers["location"]
    r = user_client.post(f"/modellab/{sealed_id}/holdout", follow_redirects=False)
    assert r.status_code == 302 and "error=" in r.headers["location"]
    page = user_client.get(r.headers["location"]).text
    assert "already spent" in page
    db = SessionLocal()
    try:
        acts = [a.action for a in db.query(AuditLog).order_by(AuditLog.id.desc()).limit(5).all()]
    finally:
        db.close()
    assert "modellab_holdout_spent" in acts and "modellab_holdout_refused" in acts


def test_backfill_records_legacy_looks_once_and_never_rewrites_models(client):
    """A pre-v5.27 model carries test metrics measured at training. That
    look happened: the backfill records ONE spend per experiment for it
    and leaves the model row alone."""
    from app.database import SessionLocal
    from app.models.trading import HoldoutSpend, MLModel
    from app.services.modellab import LEGACY, SPENT, holdout_state
    from scripts.backfill_holdout_spends import run

    db = SessionLocal()
    try:
        legacy = db.query(MLModel).filter_by(symbol="MLXUSD", horizon_bars=16).first()
        metrics = dict(legacy.metrics)
        metrics["test"] = {"n": 120, "base_rate": 51.0, "accuracy": 53.0,
                           "edge_vs_base": 2.0, "log_loss": 0.69, "calibration": []}
        metrics.pop("experiment_key", None)
        legacy.metrics = metrics
        db.commit()
        assert holdout_state(db, legacy)["state"] == LEGACY

        dry = run(db, apply=False)
        assert [r["model_id"] for r in dry["recorded"]] == [legacy.id]
        assert db.query(HoldoutSpend).filter_by(model_id=legacy.id).count() == 0

        applied = run(db, apply=True)
        assert [r["model_id"] for r in applied["recorded"]] == [legacy.id]
        row = db.query(HoldoutSpend).filter_by(model_id=legacy.id).one()
        assert row.actor == "backfill-v5.27" and row.result["accuracy"] == 53.0
        db.refresh(legacy)
        assert legacy.metrics["test"]["accuracy"] == 53.0          # untouched
        assert holdout_state(db, legacy)["state"] == SPENT
        # idempotent
        again = run(db, apply=True)
        assert again["recorded"] == []
    finally:
        db.close()


def test_nothing_in_the_model_lab_can_reach_an_executor():
    """The research boundary survives the change: the module imports no
    executor, planner, bridge or dispatch path."""
    import ast
    from pathlib import Path

    tree = ast.parse(Path("app/services/modellab.py").read_text())
    names = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
    names |= {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    for banned in ("planner", "bridge", "autonomous", "desk", "mgmt", "notify", "requests", "httpx"):
        assert not any(banned in n for n in names), names
