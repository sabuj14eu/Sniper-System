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


def closes_from_paths(paths, mean_close: float, std_close: float, horizon: int) -> list[list[float]]:
    """De-normalised CLOSE per path for the LAST `horizon` steps only.

    The decoded sequence the inference loop returns holds the re-decoded CONTEXT followed by the
    forecast (the library's `generate` slices `[-pred_len:]`; 5.188 forgot to and judged 24 bars of
    history, identical on every path — 32/32 "PROBABLE BOTTOM" on GOLD, caught by the measurement).
    `paths`: nested lists (n, L, feat), feat index 3 = close. L < horizon is a fault, not a forecast."""
    out = []
    for path in paths:
        if len(path) < horizon:
            raise ValueError(f"path has {len(path)} steps, horizon {horizon}: the decoder returned less than asked")
        out.append([float(step[3]) * (std_close + 1e-5) + mean_close for step in path[-horizon:]])
    return out


def paths_diagnostics(closes: list[list[float]], now_close: float) -> dict:
    """What a sane sample looks like, printed by --job measure: distinct paths, spread of the final
    close. All paths identical is a FAULT (deterministic input leaked in), never a market fact."""
    finals = [p[-1] for p in closes]
    distinct = len({tuple(round(x, 6) for x in p) for p in closes})
    return {"paths": len(closes), "distinct_paths": distinct,
            "final_close_min": min(finals) if finals else None, "final_close_max": max(finals) if finals else None,
            "final_close_vs_now_pct": [round((f / now_close - 1) * 100, 3) for f in (min(finals), max(finals))] if finals else None,
            "fault": "ALL PATHS IDENTICAL — not a forecast" if closes and distinct == 1 else ""}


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
        import torch  # (fails here, not in the app image)
        from huggingface_hub import snapshot_download

        # The research container shares the box with v7, the brain and the dashboard: cap the threads.
        torch.set_num_threads(max(1, int(s.threads)))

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
        # preds[0]: (n, L, 6) with L = decoded context + horizon; only the last `horizon` are forecast
        return closes_from_paths(preds[0].tolist(), float(x_mean[3]), float(x_std[3]), horizon)


def build_sampler(name: str):
    if name == "fake":
        return FakeSampler()
    if name == "kronos":
        return KronosSampler()
    if name == "analog":
        from turning_point.analog import AnalogSampler

        return AnalogSampler()
    raise ValueError(f"unknown sampler {name!r} (fake | kronos | analog)")


def history_needed(sampler) -> int:
    """How many closed bars a sampler needs behind the as-of bar (0 = only the question's window).
    5.204: the analog sampler's library is the symbol's own history; Kronos and the fake need none."""
    return int(getattr(sampler, "min_history", 0) or 0)


def draw(sampler, window, tf: str, n: int, horizon: int, history=None) -> list[list[float]]:
    """One call, one door: a sampler that declares `min_history` is handed the closed bars up to the
    as-of bar; every other sampler is called exactly as before 5.204 (Kronos's population is untouched)."""
    if history_needed(sampler):
        return sampler.sample(window, tf, n, horizon, history=history)
    return sampler.sample(window, tf, n, horizon)
