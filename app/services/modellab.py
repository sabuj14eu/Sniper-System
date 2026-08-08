"""Model Lab — ML research foundation. RESEARCH ONLY, by construction.

A model here estimates P(close higher after H bars) from point-in-time
features. It can never emit a signal, gate a trade, or reach an executor —
no such code path exists in this repository.

Honesty rules, enforced in code:
- Features at bar i use information ≤ i only (engine's causal series).
- Chronological 70/15/15 train/val/test split with an H-bar EMBARGO between
  slices, so a label near a boundary can't leak across it.
- Standardization uses TRAIN statistics only.
- Training is seeded, full-batch, deterministic: same dataset fingerprint →
  identical weights, six months from now.
- Calibration is reported as a reliability table (predicted vs actual per
  bucket), never as a single flattering number.
- Drift compares recent feature means against TRAIN means in train-σ units.
- Metrics always sit next to the base rate — accuracy above coin-flip is
  the only accuracy that counts.
"""
from __future__ import annotations

import hashlib
import math

from app.models.trading import Candle, MLModel
from app.services import backtest
from app.services.market_time import closed_only

FEATURES = ["rsi", "atr_pct", "vwap_dist_atr", "volume_ratio", "compression",
            "trend_dir", "ema_align_dir", "hour_sin", "hour_cos"]
MIN_ROWS = 800
EMBARGO_NOTE = "embargo = horizon bars between slices; labels cannot straddle a boundary"
EPOCHS = 300
LR = 0.05


def build_dataset(db, symbol: str, tf: str, horizon_bars: int = 8) -> dict:
    """Point-in-time features + forward label, from closed candles only."""
    candles = closed_only(
        (db.query(Candle).filter_by(symbol=symbol, tf=tf).order_by(Candle.ts.asc()).all()), tf)
    n = len(candles)
    if n < MIN_ROWS + horizon_bars:
        return {"ok": False,
                "error": f"need ≥{MIN_ROWS + horizon_bars} closed candles, have {n}"}
    series = backtest.precompute(candles)
    rows, labels, stamps = [], [], []
    for i in range(backtest.WARMUP, n - horizon_bars):
        rsi = series["rsi"][i]
        atr = series["atr"][i]
        vwap = series["vwap"][i]
        close = candles[i].close
        if rsi is None or atr is None or not atr or vwap is None or not close:
            continue
        struct = series["structure"][i]
        ema = series["ema_align"][i]
        hour = backtest.aware(candles[i].ts).hour
        rows.append([
            rsi,
            atr / close * 100.0,
            abs(close - vwap) / atr,
            series["volr"][i] or 1.0,
            series["comp"][i] or 1.0,
            1.0 if struct == "HH/HL" else -1.0 if struct == "LH/LL" else 0.0,
            1.0 if ema == "bull" else -1.0 if ema == "bear" else 0.0,
            math.sin(2 * math.pi * hour / 24),
            math.cos(2 * math.pi * hour / 24),
        ])
        labels.append(1.0 if candles[i + horizon_bars].close > close else 0.0)
        stamps.append(backtest.aware(candles[i].ts))
    m = len(rows)
    if m < MIN_ROWS:
        return {"ok": False, "error": f"only {m} usable feature rows (<{MIN_ROWS})"}

    # Chronological 70/15/15 with an embargo gap of `horizon_bars` rows.
    i_tr = int(m * 0.70)
    i_va = int(m * 0.85)
    e = horizon_bars
    fingerprint = hashlib.sha256(
        f"{symbol}|{tf}|{horizon_bars}|{m}|{stamps[0].isoformat()}|{stamps[-1].isoformat()}"
        .encode()).hexdigest()[:16]
    return {"ok": True, "X": rows, "y": labels, "ts": stamps, "m": m,
            "splits": {"train": (0, i_tr), "val": (i_tr + e, i_va), "test": (i_va + e, m)},
            "embargo": e, "fingerprint": fingerprint,
            "range": (stamps[0].isoformat(), stamps[-1].isoformat())}


def _standardize(X, mean=None, std=None):
    k = len(X[0])
    if mean is None:
        n = len(X)
        mean = [sum(r[j] for r in X) / n for j in range(k)]
        std = [max(1e-9, (sum((r[j] - mean[j]) ** 2 for r in X) / n) ** 0.5) for j in range(k)]
    Z = [[(r[j] - mean[j]) / std[j] for j in range(k)] for r in X]
    return Z, mean, std


def _sigmoid(z: float) -> float:
    return 1.0 / (1.0 + math.exp(-max(-30.0, min(30.0, z))))


def _train_logistic(Z, y):
    """Full-batch gradient descent from zero init — deterministic, no RNG."""
    k = len(Z[0])
    w, b = [0.0] * k, 0.0
    n = len(Z)
    for _ in range(EPOCHS):
        grad_w, grad_b = [0.0] * k, 0.0
        for row, label in zip(Z, y):
            p = _sigmoid(sum(wj * xj for wj, xj in zip(w, row)) + b)
            d = p - label
            grad_b += d
            for j in range(k):
                grad_w[j] += d * row[j]
        b -= LR * grad_b / n
        for j in range(k):
            w[j] -= LR * grad_w[j] / n
    return w, b


def _evaluate(Z, y, w, b) -> dict:
    n = len(Z)
    if not n:
        return {"n": 0}
    preds = [_sigmoid(sum(wj * xj for wj, xj in zip(w, row)) + b) for row in Z]
    base = sum(y) / n
    acc = sum(1 for p, label in zip(preds, y) if (p >= 0.5) == (label == 1.0)) / n
    ll = -sum(label * math.log(max(p, 1e-9)) + (1 - label) * math.log(max(1 - p, 1e-9))
              for p, label in zip(preds, y)) / n
    # Reliability table: predicted-probability buckets vs actual frequency.
    buckets = {}
    for p, label in zip(preds, y):
        key = min(4, int(p * 5))
        cell = buckets.setdefault(key, {"n": 0, "sum_pred": 0.0, "wins": 0})
        cell["n"] += 1
        cell["sum_pred"] += p
        cell["wins"] += int(label)
    calibration = [{"bucket": f"{k * 20}-{k * 20 + 20}%",
                    "n": v["n"],
                    "avg_predicted": round(v["sum_pred"] / v["n"] * 100, 1),
                    "actual": round(v["wins"] / v["n"] * 100, 1)}
                   for k, v in sorted(buckets.items())]
    return {"n": n, "base_rate": round(base * 100, 1), "accuracy": round(acc * 100, 1),
            "edge_vs_base": round((acc - max(base, 1 - base)) * 100, 1),
            "log_loss": round(ll, 4), "calibration": calibration}


def train_model(db, user_id: int, name: str, symbol: str, tf: str,
                horizon_bars: int = 8) -> MLModel | dict:
    ds = build_dataset(db, symbol, tf, horizon_bars)
    if not ds.get("ok"):
        return ds
    (a, b_), (c, d), (e, f) = (ds["splits"]["train"], ds["splits"]["val"], ds["splits"]["test"])
    X_tr, y_tr = ds["X"][a:b_], ds["y"][a:b_]
    X_va, y_va = ds["X"][c:d], ds["y"][c:d]
    X_te, y_te = ds["X"][e:f], ds["y"][e:f]
    Z_tr, mean, std = _standardize(X_tr)
    Z_va, _, _ = _standardize(X_va, mean, std)
    Z_te, _, _ = _standardize(X_te, mean, std)
    w, bias = _train_logistic(Z_tr, y_tr)

    metrics = {"train": _evaluate(Z_tr, y_tr, w, bias),
               "validation": _evaluate(Z_va, y_va, w, bias),
               "test": _evaluate(Z_te, y_te, w, bias),
               "embargo_bars": ds["embargo"], "embargo_note": EMBARGO_NOTE,
               "range": ds["range"]}

    # Drift: recent 500 rows vs TRAIN means, in train-σ units.
    recent = ds["X"][-500:]
    drift = {}
    for j, feat in enumerate(FEATURES):
        rmean = sum(r[j] for r in recent) / len(recent)
        z = (rmean - mean[j]) / std[j]
        drift[feat] = {"z": round(z, 2), "drifting": abs(z) > 2.0}

    model = MLModel(user_id=user_id, name=name[:160], symbol=symbol, tf=tf,
                    horizon_bars=horizon_bars, dataset_fingerprint=ds["fingerprint"],
                    features=FEATURES,
                    weights={"w": [round(x, 6) for x in w], "b": round(bias, 6),
                             "mean": [round(x, 6) for x in mean],
                             "std": [round(x, 6) for x in std]},
                    metrics=metrics, drift=drift,
                    engine_version=backtest.ENGINE_VERSION)
    db.add(model)
    db.commit()
    return model
