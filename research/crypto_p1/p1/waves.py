"""Studies 5.5 (Wolfe wave) and 5.6 (Elliott wave): the Terminal's studies.py (commit ae89d33) as CALCULATIONS on one contiguous
run of complete bars, with the Terminal's own recording rules (WolfeModule, ElliottModule / elliott-setups-v2).

  wolfe_plans    five alternating confirmed pivots (strength L) meeting the fixed inequalities; lines 1-3 and 2-4 meet after
                 point 5, within one pattern length. Entry = close of the detecting bar, SL = point 5 -/+ 0.5 ATR (Wilder),
                 TP1 / TP2 = the nearer / further of point 4 and the 1-4 line at the apex. Horizon = bars to the apex + one
                 pattern length. Not a setup when entry is not between stop and TP1 (the Terminal's journal refuses it).
  elliott_plans  the Terminal's strict rule set on confirmed pivots (strength 8, wave 1 >= 3 ATR, wave 2 >= 23.6 %). TWO setups,
                 as the journal records them: the wave-3 TRIGGER (first close beyond the wave-1 end while the 1-2 count is
                 alive; with the impulse; SL = wave-2 end; targets 1.0 and 1.618 x wave 1) and FIVE WAVES DONE (against the
                 impulse; SL = wave-5 end; targets 38.2 % and 61.8 % of the whole move). Horizon = 2 x the bars the count took.
Entry at a close is judged by the harness as a MARKET fill at the next 1m open. A plan at bar j reads bars 0..j.
"""
from __future__ import annotations

import numpy as np

from .bars import atr_wilder_segment
from .detectors import pivots

WW_TOL_PCT, WW_SL_ATR, WW_MAX_APEX = 15.0, 0.5, 1.0
EW_L, EW_MIN_ATR, EW_MIN_W2, EW_HORIZON_X = 8, 3.0, 23.6, 2
JOURNAL_WARMUP = 120


def _by_ci(h, l, L):
    out: dict[int, list] = {}
    for p in pivots(h, l, L):                 # sorted by (ci, kind): lows (0) before highs (1), as Pine adds them
        out.setdefault(p[0], []).append(p)
    return out


def _add(lst: list, p, keep: int) -> int:
    """Pine's alternating-pivot list: 0 nothing, 1 newest replaced by a more extreme one, 2 new pivot added. p = (ci, kind, i, price)."""
    if lst and lst[-1][1] == p[1]:
        if (p[1] == 1 and p[3] > lst[-1][3]) or (p[1] == 0 and p[3] < lst[-1][3]):
            lst[-1] = p
            return 1
        return 0
    lst.append(p)
    if len(lst) > keep:
        lst.pop(0)
    return 2


def _in_order(d: int, entry, sl, tp1, tp2) -> bool:
    return (sl < entry < tp1 <= tp2) if d > 0 else (sl > entry > tp1 >= tp2)


def wolfe_plans(o, h, l, c, L: int = 10) -> dict:
    atr = atr_wilder_segment(h, l, c, 14)
    conf = _by_ci(h, l, L)
    piv: list = []
    plans = []
    last_eval = None
    for j in sorted(conf):
        for p in conf[j]:
            _add(piv, p, 5)
        if len(piv) != 5 or piv[4][2] == last_eval:
            continue
        last_eval = piv[4][2]
        q = [p[3] for p in piv]
        x = [p[2] for p in piv]
        s13, s24, s14 = (q[2] - q[0]) / (x[2] - x[0]), (q[3] - q[1]) / (x[3] - x[1]), (q[3] - q[0]) / (x[3] - x[0])
        hgt = abs(q[1] - q[0])
        l13 = q[0] + s13 * (x[4] - x[0])
        first_low = piv[0][1] == 0
        bull = first_low and q[2] < q[0] and q[4] < q[2] and q[3] < q[1] and q[3] > q[0] and s24 < s13 and q[4] <= l13 + hgt * WW_TOL_PCT / 100
        bear = (not first_low) and q[2] > q[0] and q[4] > q[2] and q[3] > q[1] and q[3] < q[0] and s24 > s13 and q[4] >= l13 - hgt * WW_TOL_PCT / 100
        a = atr[j]
        if not ((bull or bear) and s13 != s24 and a > 0):
            continue
        xa = (q[1] - q[0] + s13 * x[0] - s24 * x[1]) / (s13 - s24)
        epa = q[0] + s14 * (xa - x[0])
        if not (xa > x[4] and xa - x[4] <= (x[4] - x[0]) * WW_MAX_APEX and (epa > q[4] if bull else epa < q[4])):
            continue
        d = 1 if bull else -1
        entry, sl = float(c[j]), (q[4] - a * WW_SL_ATR if bull else q[4] + a * WW_SL_ATR)
        tp1, tp2 = (min(q[3], epa), max(q[3], epa)) if bull else (max(q[3], epa), min(q[3], epa))
        apex = int(round(xa))
        ok = _in_order(d, entry, sl, tp1, tp2)
        plans.append({"j": int(j), "dir": d, "etype": "MARKET", "entry": entry, "sl": float(sl), "tp1": float(tp1), "tp2": float(tp2), "inval": None,
                      "horizon": max(1, min(int(apex + (x[4] - x[0]) - j), 2000)), "lag": int(j - x[4]), "epa": float(epa), "apex_in_bars": int(apex - j),
                      "skip": not ok, "recordable": bool(ok and j >= JOURNAL_WARMUP)})
    return {"plans": plans}


# ------------------------------------------------------------------------------------------------ Elliott
def _ew_valid(piv: list, k: int, a) -> bool:
    n = len(piv)
    if n < k or not (a > 0):
        return False
    sg = 1.0 if piv[n - k][1] == 0 else -1.0
    q = [piv[n - k + i][3] * sg for i in range(k)]
    w1 = q[1] - q[0]
    ok = w1 > 0 and w1 >= a * EW_MIN_ATR and q[0] < q[2] < q[1] and (q[1] - q[2]) >= w1 * EW_MIN_W2 / 100
    if ok and k >= 4:
        ok = q[3] > q[1]
    if ok and k >= 5:
        ok = q[1] < q[4] < q[3]
    if ok and k == 6:
        ok = q[5] > q[3] and (q[3] - q[2]) >= min(w1, q[5] - q[4])
    return ok


def _ew_count(piv: list, k: int) -> dict:
    pts = piv[len(piv) - k:]
    d = 1.0 if pts[0][1] == 0 else -1.0
    a = [p[3] for p in pts]
    w1 = abs(a[1] - a[0])
    if k == 3:
        inv, brk, t1, t2 = a[2], a[1], a[2] + d * w1, a[2] + d * w1 * 1.618
    elif k == 4:
        inv, brk, t1, t2 = a[1], a[3], a[3] - d * abs(a[3] - a[2]) * 0.382, a[3] - d * abs(a[3] - a[2]) * 0.5
    elif k == 5:
        ta_, tb = a[4] + d * w1, a[4] + d * abs(a[3] - a[0]) * 0.618
        inv, brk = a[4], a[3]
        t1, t2 = (min(ta_, tb), max(ta_, tb)) if d > 0 else (max(ta_, tb), min(ta_, tb))
    else:
        inv, brk, t1, t2 = a[5], a[5], a[5] - d * abs(a[5] - a[0]) * 0.382, a[5] - d * abs(a[5] - a[0]) * 0.618
    return {"dir": 1 if d > 0 else -1, "wave": k, "invalidation": inv, "break_level": brk, "target_1": t1, "target_2": t2, "p0": a[0], "p0_i": pts[0][2]}


def elliott_plans(o, h, l, c, L: int = EW_L) -> dict:
    atr = atr_wilder_segment(h, l, c, 14)
    conf = _by_ci(h, l, L)
    piv: list = []
    plans = []
    cur = None
    cnt = done_cnt = 0
    key = trig_key = None
    events = {"FAILED": 0, "ENDED": 0, "UNCLEAR": 0, "STAGE": 0, "TRIGGER": 0}
    cl = c.tolist()

    def setup(j, d, wave, entry, sl, tp1, tp2, span):
        direction = d if wave == 3 else -d
        ok = _in_order(direction, entry, sl, tp1, tp2)
        plans.append({"j": int(j), "dir": direction, "etype": "MARKET", "entry": float(entry), "sl": float(sl), "tp1": float(tp1), "tp2": float(tp2), "inval": None,
                      "horizon": max(10, min(int(span) * EW_HORIZON_X, 2000)), "lag": 0, "wave": wave, "with_structure": wave == 3,
                      "skip": not ok, "recordable": bool(ok and j >= JOURNAL_WARMUP)})

    for j in range(len(cl)):
        chg = 0
        ps = conf.get(j)
        if ps:
            for p in ps:
                chg = max(chg, _add(piv, p, 6))
        if chg == 2:
            cnt += 1
        x = cl[j]
        if cur is None and not chg:
            continue                                         # nothing can happen on this bar
        if cur and 3 <= cur["wave"] <= 5 and (x - cur["invalidation"]) * cur["dir"] < 0:
            events["FAILED"] += 1
            cur, key = None, None
        if cur and cur["wave"] == 6 and ((x - cur["invalidation"]) * cur["dir"] > 0 or cnt - done_cnt >= 3):
            events["ENDED"] += 1
            cur, key = None, None
        if chg > 0 and not (cur and cur["wave"] == 6):
            k = next((n for n in (6, 5, 4, 3) if _ew_valid(piv, n, atr[j])), 0)
            if k == 0:
                if cur:
                    events["UNCLEAR"] += 1
                cur, key = None, None
            else:
                cur = _ew_count(piv, k)
                if cur["wave"] == 6:
                    done_cnt = cnt
                nk = (cur["dir"], cur["wave"], cur["p0"])
                if nk != key:
                    key = nk
                    events["STAGE"] += 1
                    if cur["wave"] == 6:
                        setup(j, cur["dir"], 6, x, cur["invalidation"], cur["target_1"], cur["target_2"], j - piv[len(piv) - k][2])
        if cur and cur["wave"] == 3 and trig_key != key and (x - cur["break_level"]) * cur["dir"] > 0:
            trig_key = key
            events["TRIGGER"] += 1
            setup(j, cur["dir"], 3, x, cur["invalidation"], cur["target_1"], cur["target_2"], j - cur["p0_i"])
    return {"plans": plans, **{"events_" + k: v for k, v in events.items()}}
