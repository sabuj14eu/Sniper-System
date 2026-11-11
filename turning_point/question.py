"""The fixed, numeric, falsifiable question (spec §2) — pure python, no model, no DB.

For one symbol and timeframe, from the newest closed bars:
  P_down = share of sampled paths whose CLOSE touches ≤ now − m·ATR within H bars
           BEFORE touching ≥ now + m·ATR;  P_up = the mirror;  P_range = the rest.
The OUTCOME is the same rule applied to the real closed candles that came after.
Words are labels on the numbers, never a replacement for them.
"""
from __future__ import annotations

from turning_point.config import QUESTION

DOWN, UP, NONE = "down", "up", "none"
TOP, BOTTOM, NO_EDGE, UNKNOWN = "PROBABLE TOP", "PROBABLE BOTTOM", "NO EDGE", "UNKNOWN"
UNPROVEN, EARLY, JUDGEABLE = "UNPROVEN", "EARLY", "JUDGEABLE"


def atr(bars, period: int = QUESTION["atr_period"]) -> float | None:
    """Wilder-free simple ATR over the last `period` closed bars (the scanner's definition).
    `bars` are objects with .high .low .close, oldest first."""
    if len(bars) < period + 1:
        return None
    trs = []
    for i in range(len(bars) - period, len(bars)):
        c, prev = bars[i], bars[i - 1]
        trs.append(max(c.high - c.low, abs(c.high - prev.close), abs(c.low - prev.close)))
    return sum(trs) / period


def first_touch(closes, now_close: float, atr_value: float,
                mult: float = QUESTION["atr_mult"], horizon: int = QUESTION["horizon_bars"]) -> str:
    """Which band a close series touches first within `horizon` bars: down | up | none.
    A bar that touches both bands at once (a gap) counts as the side it closed on."""
    lo, hi = now_close - mult * atr_value, now_close + mult * atr_value
    for c in list(closes)[:horizon]:
        if c <= lo:
            return DOWN
        if c >= hi:
            return UP
    return NONE


def probabilities(paths, now_close: float, atr_value: float) -> dict:
    """paths: iterable of close series (one per sampled path)."""
    n = 0
    down = up = 0
    for p in paths:
        n += 1
        t = first_touch(p, now_close, atr_value)
        if t == DOWN:
            down += 1
        elif t == UP:
            up += 1
    if n == 0:
        return {"n": 0, "p_down": None, "p_up": None, "p_range": None}
    return {"n": n, "p_down": down / n, "p_up": up / n, "p_range": (n - down - up) / n}


def word(p_up: float | None, p_down: float | None, threshold: float = QUESTION["threshold"]) -> str:
    if p_up is None or p_down is None:
        return UNKNOWN
    if p_down >= threshold and p_down > p_up:
        return TOP
    if p_up >= threshold and p_up > p_down:
        return BOTTOM
    return NO_EDGE


def evidence_label(n: int) -> str:
    """Evidence Law: n<20 is luck, ~100 to judge."""
    if n < 20:
        return UNPROVEN
    if n < 100:
        return EARLY
    return JUDGEABLE


def hit(word_: str, outcome: str) -> bool | None:
    """Did the word come true? None when there was no word to judge."""
    if word_ == TOP:
        return outcome == DOWN
    if word_ == BOTTOM:
        return outcome == UP
    return None


def brier(prob: float, happened: bool) -> float:
    return (prob - (1.0 if happened else 0.0)) ** 2
