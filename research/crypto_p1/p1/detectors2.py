"""Detectors of studies 4-12, ported from the SignalMesh Terminal (commit ae89d33, v2.42.0) as CALCULATIONS on a View
(p1/view.py). Each returns {"plans": [...]} with GLOBAL bar indices; a plan made at bar j reads bars 0..j and UTC days
completed before bar j only (prefix test + poisoned-future test). Closed, complete bars only: a detector restarts after an
incomplete bar exactly as the first three do.

  forecast_fade   forecast.py fade_scenarios (daily-forecast-v1's own fade rule), with the UTC day instead of the broker day
                  (plan 5.10). Variant "all": ADR = mean range of the last 14 completed UTC days. Variant "split": weekdays
                  and weekend days averaged apart (the last 14 completed days of the bar's own kind).
"""
from __future__ import annotations

import numpy as np

from .bars import atr_wilder_segment, segments
from .detectors import pivots
from .view import View

DAY = 86400
# ------------------------------------------------------------------------------------------- Forecast fade (plan 5.10)
ADR_LEN = 14
FADE_STOP_ADR, FADE_TP1_ADR, FADE_TP2_ADR, FADE_MIN_BARS = 0.25, 0.25, 0.5, 4


def adr_by_day(daily: dict, variant: str) -> np.ndarray:
    """ADR that applies to bars INSIDE day D, from days before D only. NaN where it does not exist.
    "all": the 14 calendar days D-14..D-1, every one of them with at least one minute (else NaN: never a shorter mean).
    "split": the last 14 days before D of D's own kind (weekday / weekend) that have at least one minute."""
    rng = daily["h"] - daily["l"]
    has = np.asarray(daily["has"], dtype=bool)
    nd = len(rng)
    out = np.full(nd, np.nan)
    if variant == "all":
        for D in range(ADR_LEN, nd):
            w = rng[D - ADR_LEN:D]
            if has[D - ADR_LEN:D].all():
                out[D] = float(w.mean())
        return out
    if variant != "split":
        raise ValueError(variant)
    wd = (np.asarray(daily["t"]) // DAY + 3) % 7 >= 5         # True = Saturday / Sunday (UTC)
    hist = {True: [], False: []}
    for D in range(nd):
        k = bool(wd[D])
        if len(hist[k]) >= ADR_LEN:
            out[D] = float(np.mean(hist[k][-ADR_LEN:]))
        if has[D]:
            hist[k].append(float(rng[D]))                     # day D becomes history only AFTER its own bars were labelled
    return out


def forecast_fade(V: View, variant: str = "all") -> dict:
    """At most one fade per UTC day: at the first closed bar on which the day's range (from the day's own complete bars,
    all of them from 00:00 UTC) reaches ADR. Entry = that bar's close (the harness fills at the next 1m open), stop a quarter
    ADR beyond the day's extreme, targets a quarter and a half ADR back, horizon = the bars left in the UTC day (>= 4)."""
    if V.daily is None:
        raise ValueError("forecast_fade needs the UTC-day bars")
    nb = 1440 // V.tf_min
    if 1440 % V.tf_min:
        raise ValueError("timeframe does not divide the UTC day")
    adr_d = adr_by_day(V.daily, variant)
    d0 = int(V.daily["t"][0])
    plans = []
    days_seen = days_no_adr = days_broken = 0
    first = int(np.searchsorted(V.t, ((int(V.t[0]) + DAY - 1) // DAY) * DAY)) if V.n else 0        # first bar that opens a UTC day
    for i0 in range(first, V.n, nb):
        D = (int(V.t[i0]) - d0) // DAY
        days_seen += 1
        adr = adr_d[D] if 0 <= D < len(adr_d) else np.nan
        if not (adr > 0):
            days_no_adr += 1
            continue
        e = min(i0 + nb, V.n)
        comp = V.complete[i0:e]
        k_bad = int(np.argmin(comp)) if not comp.all() else e - i0          # the day's bars are usable up to the first incomplete one
        if k_bad == 0:
            days_broken += 1
            continue
        h, l = V.h[i0:i0 + k_bad], V.l[i0:i0 + k_bad]
        hi, lo = np.maximum.accumulate(h), np.minimum.accumulate(l)
        reach = np.nonzero(hi - lo >= adr)[0]
        if reach.size == 0:
            if k_bad < e - i0:
                days_broken += 1
            continue
        k = int(reach[0])
        j = i0 + k
        new_high = k == 0 or h[k] > hi[k - 1]
        new_low = k == 0 or l[k] < lo[k - 1]
        top = (new_high and not new_low) or (new_high and new_low and V.c[j] >= V.o[j])
        left = nb - (k + 1)
        if left < FADE_MIN_BARS:
            continue
        c = float(V.c[j])
        d = -1 if top else 1
        extreme = float(hi[k] if top else lo[k])
        stop = extreme - d * FADE_STOP_ADR * adr
        if c == stop:
            continue
        plans.append({"j": j, "dir": d, "etype": "MARKET", "entry": c, "sl": float(stop), "tp1": float(c + d * FADE_TP1_ADR * adr), "tp2": float(c + d * FADE_TP2_ADR * adr),
                      "inval": None, "horizon": int(left), "side": "TOP" if top else "BOTTOM", "adr": float(adr), "bar_of_day": k, "lag": 0,
                      "skip": False, "recordable": True})
    return {"plans": plans, "days_seen": days_seen, "days_without_adr": days_no_adr, "days_broken_by_a_hole": days_broken}


from . import strategies as _S          # noqa: E402

VIEW_DETECTORS = {
    "forecast": lambda V, v: forecast_fade(V, str(v)),
    # plan 5.11: one variant each ("as it is"); range-revert is the NEW version declared in the plan
    "trend_pullback": lambda V, v: _S.trend_pullback(V),
    "asia_sweep": lambda V, v: _S.asia_sweep(V),
    "break_retest": lambda V, v: _S.break_retest(V),
    "smc_ob_v1": lambda V, v: _S.smc_ob_v1(V),
    "smc_ob_v2": lambda V, v: _S.smc_ob_v2(V),
    "range_revert_v2": lambda V, v: _S.range_revert_v2(V, V.aux["h4"]()),
}
STUDY_TFS = {"trend_pullback": ("H1", "H4"), "break_retest": ("H1", "H4"), "asia_sweep": ("M15", "H1"), "smc_ob_v1": ("M15", "H1"), "smc_ob_v2": ("M15", "H1"), "range_revert_v2": ("H1",)}
