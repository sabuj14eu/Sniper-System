"""ANALOG sampler (v5.204) — the challenger to Kronos: "the 32 most similar moments in this asset's own
history, and what price did next".

Shyam, 2026-11-19: "maybe you can make better than Kronos model". Whether it IS better is not claimed
here and cannot be known from this file: the SAME skill test decides (search 80%, the holdout once, the
noise floor), and NO ROBUST EDGE is as likely an end for this model as it was for Kronos. What it does
differently, by construction:
  - every path is a REAL 24-bar stretch of the symbol's own closed candles, rescaled by ATR — the model
    cannot invent a move the market never made, and its uncertainty is the market's own;
  - it needs no torch, no weights and no download: a call costs a fraction of a second against Kronos's
    ~250 s, so a cell can reach hundreds of independent points and be JUDGEABLE instead of EARLY;
  - it can be read: each of the 32 paths is a dated bar anyone can look up.

THE MODEL IS FROZEN LIKE ANY SENSOR. `PARAMS` is the whole model; its hash travels on every row as the
model revision. One variant, no tuning knob, no family to search (Quant Lab Law: predefined and
hard-capped). Change a number and it is a NEW revision — a new population, never pooled with this one.

Point-in-time by construction: a neighbour is a bar whose whole 24-bar future had CLOSED at or before
the as-of bar. Nothing after as-of is read. The library is the symbol's stored history before the call
(the "weights"); the question's 400-bar context is unchanged and still decides the ATR and the bands.

Pure python, no DB, no network. Nothing here can reach a gate, a lane, v7, the brain or an executor.
"""
from __future__ import annotations

import hashlib
import json

PARAMS = {
    "version": 1,
    # the state of a bar, every term in ATR(14) units so 2016 and 2026 are comparable:
    "features": ["move_over_H_bars", "move_over_4_bars", "distance_from_mean_96", "atr14_over_atr96"],
    "short_bars": 4,
    "mean_bars": 96,
    "atr_period": 14,
    "atr_long": 96,
    "distance": "euclidean on features standardised by the library's own mean and sd",
    "spacing": "chosen neighbours at least H bars apart (non-overlapping futures)",
    "rescale": "neighbour's moves multiplied by ATR_now / ATR_then",
    "min_history": 2000,
}
REVISION = "analog-v1-" + hashlib.sha256(json.dumps(PARAMS, sort_keys=True, separators=(",", ":")).encode()).hexdigest()[:12]


class AnalogSampler:
    """k-nearest historical states → their real futures as the sampled paths. Deterministic."""

    name = "analog"
    repo = "platform/analog-knn"
    revision = REVISION
    min_history = PARAMS["min_history"]      # the harness reads this: it passes `history` and starts later

    def sample(self, bars, tf: str, n: int, horizon: int, history=None) -> list[list[float]]:
        """`bars`: the question's context window (its last bar is the as-of bar). `history`: every closed
        bar up to and including the as-of bar, oldest first. Too little history is a FAULT, not a forecast."""
        hist = history if history is not None else bars
        if len(hist) < self.min_history:
            raise ValueError(f"analog library has {len(hist)} closed bars; needs {self.min_history}")
        if hist[-1].ts != bars[-1].ts:
            raise ValueError("history does not end at the as-of bar — it would read the future or the past")
        close = [float(b.close) for b in hist]
        feats, atr14 = _features(hist, close, horizon)
        i = len(hist) - 1
        now = feats[i]
        if now is None:
            raise ValueError("the as-of bar has no state (ATR is zero)")
        # The library: anchors whose whole future closed at or before the as-of bar.
        lib = [j for j in range(i - horizon + 1) if feats[j] is not None]
        k = len(now)
        mean = [sum(feats[j][d] for j in lib) / len(lib) for d in range(k)]
        sd = [(sum((feats[j][d] - mean[d]) ** 2 for j in lib) / len(lib)) ** 0.5 or 1.0 for d in range(k)]
        z_now = [(now[d] - mean[d]) / sd[d] for d in range(k)]
        ranked = sorted(lib, key=lambda j: (sum(((feats[j][d] - mean[d]) / sd[d] - z_now[d]) ** 2 for d in range(k)), -j))
        chosen: list[int] = []
        for j in ranked:
            if all(abs(j - c) >= horizon for c in chosen):
                chosen.append(j)
                if len(chosen) == n:
                    break
        if len(chosen) < n:
            raise ValueError(f"only {len(chosen)} non-overlapping neighbours in the library; {n} asked")
        self.last_neighbours = [hist[j].ts for j in chosen]      # readable: which bars the paths came from
        return [[close[i] + (close[j + t] - close[j]) * (atr14[i] / atr14[j]) for t in range(1, horizon + 1)]
                for j in chosen]


def _features(hist, close, horizon: int):
    """Per bar: the four state numbers, or None where a term cannot be computed. O(n) with prefix sums.
    ATR is the simple mean of true ranges — `question.atr`'s definition, so ATR at the as-of bar is the
    same number the harness draws the bands with."""
    p, long_, mean_n, short = PARAMS["atr_period"], PARAMS["atr_long"], PARAMS["mean_bars"], PARAMS["short_bars"]
    n = len(hist)
    tr_sum, c_sum = [0.0] * (n + 1), [0.0] * (n + 1)
    for j in range(n):
        b = hist[j]
        tr = (b.high - b.low) if j == 0 else max(b.high - b.low, abs(b.high - close[j - 1]), abs(b.low - close[j - 1]))
        tr_sum[j + 1] = tr_sum[j] + tr
        c_sum[j + 1] = c_sum[j] + close[j]
    warm = max(long_, mean_n, horizon, short) + 1      # +1: the first bar's range has no previous close
    feats, atr14 = [None] * n, [0.0] * n
    for j in range(warm, n):
        a = (tr_sum[j + 1] - tr_sum[j + 1 - p]) / p
        a_long = (tr_sum[j + 1] - tr_sum[j + 1 - long_]) / long_
        if a <= 0 or a_long <= 0:
            continue
        atr14[j] = a
        sma = (c_sum[j + 1] - c_sum[j + 1 - mean_n]) / mean_n
        feats[j] = ((close[j] - close[j - horizon]) / a, (close[j] - close[j - short]) / a,
                    (close[j] - sma) / a, a / a_long)
    return feats, atr14
