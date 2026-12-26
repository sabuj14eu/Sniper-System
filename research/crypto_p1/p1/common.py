"""Constants of the P1 offline harness. Nothing here reads data."""
from __future__ import annotations

import calendar
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
RAW = os.path.join(DATA, "raw")
NPY = os.path.join(DATA, "npy")
REPORTS = os.path.join(ROOT, "reports")

SYMBOLS = ("BTCUSDT", "ETHUSDT", "SOLUSDT")
# P1c (2026-12-26, P1C_PROTOCOL.md): the twelve replication assets, fixed in this order BEFORE any of their files was read.
# They are appended AFTER the three P1 pairs, so the seed index of BTC / ETH / SOL (0, 1, 2) and every P1 number stay as they were.
P1C_SYMBOLS = ("BNBUSDT", "XRPUSDT", "ADAUSDT", "DOGEUSDT", "LTCUSDT", "LINKUSDT", "DOTUSDT", "TRXUSDT", "BCHUSDT", "ETCUSDT", "XLMUSDT", "ATOMUSDT")
ALL_SYMBOLS = SYMBOLS + P1C_SYMBOLS


def utc(y, m, d, hh=0, mm=0) -> int:
    """Epoch seconds of a UTC wall time."""
    return calendar.timegm((y, m, d, hh, mm, 0))


SEARCH_START = utc(2020, 9, 1)          # first second of the SEARCH period
HOLDOUT_START = utc(2025, 9, 1)         # first second of the FINAL HOLDOUT (2025-09-01 .. 2026-11-30). NEVER read in P1.
HOLDOUT_END = utc(2026, 12, 1)
TRAIN_END = utc(2023, 9, 1)             # TRAIN = [SEARCH_START, TRAIN_END), VALIDATE = [TRAIN_END, HOLDOUT_START)
N_MINUTES = (HOLDOUT_START - SEARCH_START) // 60

TF_MIN = {"M1": 1, "M5": 5, "M15": 15, "H1": 60, "H4": 240}
TFS = ("M1", "M5", "M15", "H1", "H4")


class HoldoutError(RuntimeError):
    """Raised when anything tries to read a bar at or after HOLDOUT_START without allow_holdout=True."""


def guard_no_holdout(t_seconds, allow_holdout: bool = False) -> None:
    """Refuse any timestamp at or after 2025-09-01 00:00 UTC unless explicitly allowed."""
    if allow_holdout:
        return
    import numpy as np
    t = np.asarray(t_seconds)
    if t.size and int(t.max()) >= HOLDOUT_START:
        raise HoldoutError(f"bar at {int(t.max())} is at or after the FINAL HOLDOUT start {HOLDOUT_START} (2025-09-01 UTC); "
                           "pass allow_holdout=True only from the one-shot holdout runner")


def load_config(path: str | None = None) -> dict:
    with open(path or os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json")) as f:
        return json.load(f)


def iso(t: int) -> str:
    import time
    return time.strftime("%Y-%m-%d %H:%M", time.gmtime(int(t)))
