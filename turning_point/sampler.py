"""Samplers: `sample(bars, tf, n, horizon)` → n close-paths of `horizon` bars each.

FakeSampler — deterministic random walk, no torch, for tests and dry runs; every row it
writes says sampler=fake. KronosSampler — the real one; imports torch and the vendored
Kronos ONLY when constructed, so the web image never loads them. It calls the inference
loop ONCE with sample_count=n and `return_paths=True` (the paths run as a batch), never
the library's `predict`, whose mean path is not a probability.
"""
from __future__ import annotations

import random
from datetime import timedelta
from typing import Protocol

from app.services.market_time import TF_SECONDS, aware
from turning_point.config import QUESTION


class Sampler(Protocol):
    name: str
    repo: str
    revision: str

    def sample(self, bars, tf: str, n: int, horizon: int) -> list[list[float]]: ...


class FakeSampler:
    """Gaussian random walk scaled to the window's own close-to-close moves. Seeded from
    the newest bar's timestamp so a rerun gives the same paths (tests can pin numbers)."""

    name, repo, revision = "fake", "fake", "fake"

    def __init__(self, seed: int = 0, drift: float = 0.0):
        self.seed, self.drift = seed, drift

    def sample(self, bars, tf: str, n: int, horizon: int) -> list[list[float]]:
        closes = [b.close for b in bars]
        diffs = [b - a for a, b in zip(closes[:-1], closes[1:])] or [0.0]
        mean = sum(diffs) / len(diffs)
        var = sum((d - mean) ** 2 for d in diffs) / max(1, len(diffs) - 1)
        sd = var ** 0.5 or (abs(closes[-1]) * 1e-4 or 1e-4)
        rng = random.Random((self.seed, int(aware(bars[-1].ts).timestamp())).__hash__())
        out = []
        for _ in range(n):
            c, path = closes[-1], []
            for _ in range(horizon):
                c += rng.gauss(self.drift * sd, sd)
                path.append(c)
            out.append(path)
        return out


class KronosSampler:
    """Kronos-small on CPU. The resolved Hugging Face commit is the population key."""

    name = "kronos"

    def __init__(self, settings=None):
        from turning_point.settings import get_tp_settings

        s = settings or get_tp_settings()
        import torch  # noqa: F401  (fails here, not in the app image)
        from huggingface_hub import snapshot_download

        from turning_point.kronos_vendor.kronos import Kronos, KronosTokenizer

        # snapshot_download returns .../snapshots/<commit>: the revision that is REALLY loaded,
        # served from the cache volume when offline.
        model_dir = snapshot_download(s.model_repo, revision=s.model_revision)
        tok_dir = snapshot_download(s.tokenizer_repo, revision=s.tokenizer_revision)
        self.repo = s.model_repo
        self.revision = model_dir.rstrip("/").rsplit("/", 1)[-1]
        self.tokenizer_revision = tok_dir.rstrip("/").rsplit("/", 1)[-1]
        self.device = s.device
        self.tokenizer = KronosTokenizer.from_pretrained(tok_dir).to(self.device).eval()
        self.model = Kronos.from_pretrained(model_dir).to(self.device).eval()
        self.max_context = 512
        self.clip = 5

    def sample(self, bars, tf: str, n: int, horizon: int) -> list[list[float]]:
        import numpy as np
        import pandas as pd
        import torch

        from turning_point.kronos_vendor.kronos import auto_regressive_inference, calc_time_stamps

        df = pd.DataFrame({"open": [b.open for b in bars], "high": [b.high for b in bars],
                           "low": [b.low for b in bars], "close": [b.close for b in bars],
                           "volume": [float(b.volume or 0.0) for b in bars]})
        df["amount"] = df["volume"] * df[["open", "high", "low", "close"]].mean(axis=1)
        if df.isnull().values.any():
            raise ValueError("NaN in candles")
        step = timedelta(seconds=TF_SECONDS[tf])
        last = aware(bars[-1].ts)
        x_ts = pd.Series(pd.to_datetime([aware(b.ts) for b in bars]))
        y_ts = pd.Series(pd.to_datetime([last + step * (k + 1) for k in range(horizon)]))
        x = df[["open", "high", "low", "close", "volume", "amount"]].values.astype(np.float32)
        x_mean, x_std = np.mean(x, axis=0), np.std(x, axis=0)
        x = np.clip((x - x_mean) / (x_std + 1e-5), -self.clip, self.clip)
        x_stamp = calc_time_stamps(x_ts).values.astype(np.float32)
        y_stamp = calc_time_stamps(y_ts).values.astype(np.float32)
        with torch.no_grad():
            preds = auto_regressive_inference(
                self.tokenizer, self.model,
                torch.from_numpy(x[np.newaxis, :]).to(self.device),
                torch.from_numpy(x_stamp[np.newaxis, :]).to(self.device),
                torch.from_numpy(y_stamp[np.newaxis, :]).to(self.device), self.max_context, horizon, self.clip,
                QUESTION["temperature"], QUESTION["top_k"], QUESTION["top_p"], n, False, return_paths=True)
        preds = preds[0] * (x_std + 1e-5) + x_mean          # (n, horizon, 6), de-normalised
        return [list(map(float, path[:, 3])) for path in preds]   # column 3 = close


def build_sampler(name: str):
    if name == "fake":
        return FakeSampler()
    if name == "kronos":
        return KronosSampler()
    raise ValueError(f"unknown sampler {name!r} (fake | kronos)")
