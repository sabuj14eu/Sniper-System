"""v2.0 Model Lab: chronological isolation with embargo, deterministic
training, honest metrics next to base rate, calibration table, drift,
registry, research-only boundary."""

import time

H = {"X-Brain-Secret": "test-brain-secret"}
TF_SEC = 900


def _ensure_candles(client, symbol="MLXUSD", n=1600):
    from app.database import SessionLocal
    from app.models.trading import Candle

    db = SessionLocal()
    have = db.query(Candle).filter_by(symbol=symbol, tf="15m").count()
    db.close()
    if have >= n - 2:
        return
    now = int(time.time())
    start = now - (n + 1) * TF_SEC
    wave = [0, 1, 2, 3, 2, 1]
    candles, price = [], 1000.0
    for i in range(n):
        target = 1000 + i * 0.25 + wave[i % 6] * 1.5
        candles.append({"ts": start + i * TF_SEC, "o": price,
                        "h": max(price, target) + 0.5, "l": min(price, target) - 0.5,
                        "c": target, "v": 1000 + (i % 4) * 250})
        price = target
    r = client.post("/webhooks/brain/candles", headers=H,
                    json={"symbol": symbol, "tf": "15m", "candles": candles})
    assert r.status_code == 200


def _demo_uid():
    from app.database import SessionLocal
    from app.models.user import User

    db = SessionLocal()
    uid = db.query(User).filter_by(phone="+10000000001").first().id
    db.close()
    return uid


def test_dataset_chronological_isolation_with_embargo(client):
    """No label may straddle a split boundary: train ends, EMBARGO rows are
    discarded, then validation begins. Same between validation and test."""
    from app.database import SessionLocal
    from app.services.modellab import build_dataset

    _ensure_candles(client)
    db = SessionLocal()
    ds = build_dataset(db, "MLXUSD", "15m", horizon_bars=8)
    db.close()
    assert ds["ok"], ds.get("error")
    (a, b), (c, d), (e, f) = ds["splits"]["train"], ds["splits"]["val"], ds["splits"]["test"]
    assert a < b < c < d < e < f <= ds["m"]
    assert c - b >= ds["embargo"] and e - d >= ds["embargo"]  # embargo gaps real
    # Strict chronology across slices.
    assert ds["ts"][b - 1] < ds["ts"][c] and ds["ts"][d - 1] < ds["ts"][e]
    # Fingerprint pins the dataset for reproducibility.
    assert len(ds["fingerprint"]) == 16


def test_training_is_deterministic(client):
    """v5.27: this test used to assert that TRAINING produced test-slice
    metrics — which is exactly the holdout re-arm PLAT-HOLDOUT-1 removed.
    The assertion encoded the breach, so it changed: training reports
    train and validation; the test slice is SEALED (its row count only)
    until spend_holdout, once per experiment."""
    from app.database import SessionLocal
    from app.models.trading import MLModel
    from app.services.modellab import train_model

    _ensure_candles(client)
    db = SessionLocal()
    m1 = train_model(db, _demo_uid(), "Det A", "MLXUSD", "15m", 8)
    m2 = train_model(db, _demo_uid(), "Det B", "MLXUSD", "15m", 8)
    assert isinstance(m1, MLModel) and isinstance(m2, MLModel)
    assert m1.dataset_fingerprint == m2.dataset_fingerprint
    assert m1.weights == m2.weights                # same data -> identical weights
    assert m1.metrics["validation"] == m2.metrics["validation"]
    # Metrics sit next to the base rate — never accuracy alone.
    for split in ("train", "validation"):
        s = m1.metrics[split]
        assert "base_rate" in s and "edge_vs_base" in s and "calibration" in s
    # The holdout is sealed: a row count and nothing that could be read
    # as a score.
    assert m1.metrics["test"]["state"] == "SEALED" and m1.metrics["test"]["n"] > 0
    assert "accuracy" not in m1.metrics["test"]
    # Calibration rows are real counts.
    assert sum(r["n"] for r in m1.metrics["validation"]["calibration"]) == m1.metrics["validation"]["n"]
    # Drift block covers every feature.
    assert set(m1.drift.keys()) == set(m1.features)
    db.close()


def test_insufficient_data_refused(client):
    from app.database import SessionLocal
    from app.services.modellab import train_model

    db = SessionLocal()
    out = train_model(db, _demo_uid(), "Thin model", "THINUSD", "15m", 8)
    db.close()
    assert isinstance(out, dict) and "error" in out


def test_modellab_pages_render_research_only(user_client):
    page = user_client.get("/modellab")
    assert page.status_code == 200
    for token in ("Model Lab", "research artifacts only", "never emit a signal",
                  "base rate"):
        assert token in page.text

    from app.database import SessionLocal
    from app.models.trading import MLModel

    db = SessionLocal()
    m = db.query(MLModel).order_by(MLModel.id.desc()).first()
    db.close()
    detail = user_client.get(f"/modellab/{m.id}")
    assert detail.status_code == 200
    for token in ("Calibration", "Feature drift", "cannot emit signals",
                  "single risk authority", "the one that counts"):
        assert token in detail.text
    # Cross-user isolation: another user's model is a 404 for this one.
    assert user_client.get("/modellab/999999").status_code == 404
