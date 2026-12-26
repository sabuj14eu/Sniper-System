"""The three detectors of this stage, ported from the SignalMesh Terminal (commit ae89d33, v2.42.0) as CALCULATIONS.
Each works on ONE contiguous run of complete, closed bars (numpy arrays o, h, l, c) and returns plans with LOCAL bar
indices. A plan made at bar j reads bars 0..j only (tested by the prefix test). Every distance is in ATR or is a price
level of the series itself; nothing is in points, nothing knows a session, a broker day or a symbol.

  zigzag_plans   zigzag.py (zigzag-v2): confirmed pivots (reversal = k x ATR, ATR = plain 14-bar mean of true range, as the
                 Terminal), HH/HL/LH/LL, pullback plan after HH-from-HL / LL-from-LH. The developing leg is returned apart
                 and never makes a plan.
  fib_plans      fibplan.py (fib-plan-v1) on studies.py's A-B-C: STOP entry at B, SL = C, TP1 = C + 1.0 leg, TP2 = C + 1.618 leg.
  swing_setups   swingsetups.py (swing-setups-v1): hammer / inverted hammer / engulfing on a confirmed swing.
"""
from __future__ import annotations

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

from .bars import atr_sma_segment, atr_wilder_segment

# ----------------------------------------------------------------------------------------------- ZigZag (zigzag-v2)
ZZ_LOOKBACK = 10
ZZ_MAX_SCAN = 300
ZZ_ZONE = (0.5, 0.618)
ZZ_SL_ATR = 0.5
ZZ_TP2_EXT = 1.272
ZZ_HORIZON = 60
ZZ_WARMUP = 150
ZZ_MIN_PIVOTS_BEFORE = 4
FIB_RATIOS = (0.618, 1.0, 1.272, 1.618, 2.0, 2.618)      # FIXED. Never searched.
FIB_TP1, FIB_TP2 = 1.0, 1.618
FIB_HORIZON = ZZ_HORIZON                                  # the Terminal reuses zigzag's horizon on purpose
SW_L = 5
SW_SL_ATR = 0.5
SW_HORIZON = 50
SW_NEAR = 100
SW_WARMUP = 120


def zz_candidates(h, l, atr, zz: float) -> list[tuple]:
    """Every pivot decided by the bars around it only: a high is a pivot when it is higher than the LOOKBACK bars before it
    and price then falls zz x ATR below it before trading above it; the bar where that fall happens CONFIRMS it (ci).
    Returns [(ci, i, kind, price, atr_at_ci)] sorted by (ci, i, low-before-high), kind 0 = L, 1 = H."""
    n = len(h)
    out = []
    if n <= ZZ_LOOKBACK:
        return out
    pmax = sliding_window_view(h, ZZ_LOOKBACK).max(axis=1)[: n - ZZ_LOOKBACK]      # pmax[k] = max(h[k:k+LB]) -> bar i = k + LB
    pmin = sliding_window_view(l, ZZ_LOOKBACK).min(axis=1)[: n - ZZ_LOOKBACK]
    isH = np.nonzero(h[ZZ_LOOKBACK:] > pmax)[0] + ZZ_LOOKBACK
    isL = np.nonzero(l[ZZ_LOOKBACK:] < pmin)[0] + ZZ_LOOKBACK
    thr = zz * atr                                    # NaN where the ATR does not exist yet: comparisons are False there
    for kind, idxs in ((1, isH), (0, isL)):
        for i in idxs:
            i = int(i)
            x = h[i] if kind else l[i]
            a0 = i + 1
            stop = min(n, i + 1 + ZZ_MAX_SCAN)
            step = 32
            while a0 < stop:
                b0 = min(stop, a0 + step)
                if kind:
                    brk = h[a0:b0] > x
                    conf = (x - l[a0:b0]) >= thr[a0:b0]
                else:
                    brk = l[a0:b0] < x
                    conf = (h[a0:b0] - x) >= thr[a0:b0]
                kb = int(brk.argmax()) if brk.any() else -1
                kc = int(conf.argmax()) if conf.any() else -1
                if kb >= 0 and (kc < 0 or kb <= kc):
                    break                             # price went beyond it first (the break is checked before the fall in a bar)
                if kc >= 0:
                    j = a0 + kc
                    out.append((j, i, kind, float(x), float(atr[j])))
                    break
                a0 = b0
                step = 128
    out.sort(key=lambda p: (p[0], p[1], p[2]))
    return out


def zz_walk(h, l, atr, zz: float):
    """Port of zigzag.walk: the pivot LINE (alternating; a more extreme same-kind pivot replaces the newest), the append-only
    LOG of every pivot as it was confirmed (a replaced pivot stays in the log), and the live UNCONFIRMED leg."""
    piv: list[dict] = []
    log: list[dict] = []
    last = {1: None, 0: None}
    for (ci, i, kind, price, a) in zz_candidates(h, l, atr, zz):
        if piv and piv[-1]["kind"] == kind:
            more = price > piv[-1]["price"] if kind else price < piv[-1]["price"]
            if not more or i <= piv[-1]["i"]:
                continue
            piv.pop()
            last[kind] = next((p for p in reversed(piv) if p["kind"] == kind), None)
        elif piv and i <= piv[-1]["i"]:
            continue
        prev = last[kind]
        label = ("H" if kind else "L") if prev is None else (("HH" if price > prev["price"] else "LH") if kind else ("HL" if price > prev["price"] else "LL"))
        p = {"kind": kind, "i": i, "price": price, "ci": ci, "atr": a, "label": label, "start": piv[-1] if piv else None, "n_before": len(log)}
        piv.append(p)
        log.append(p)
        last[kind] = p
    live = None
    if piv and piv[-1]["i"] + 1 < len(h):
        s = piv[-1]["i"] + 1
        up = piv[-1]["kind"] == 0
        k = int(np.argmax(h[s:])) if up else int(np.argmin(l[s:]))
        live = {"from_i": piv[-1]["i"], "from_price": piv[-1]["price"], "to_i": s + k, "to_price": float(h[s + k] if up else l[s + k]),
                "direction": "UP" if up else "DOWN", "status": "UNCONFIRMED — can move"}
    return piv, live, log


def zigzag_plans(o, h, l, c, zz: float = 2.0) -> dict:
    """Pullback plans from the pivot LOG. Entry for this harness: a LIMIT at the NEAR edge of the Terminal's 50-61.8 % zone
    (the price score-v1 fills at when price comes into the zone). Returns {"plans": [...], "log": [...], "live": {...}}."""
    atr = atr_sma_segment(h, l, c, 14)
    piv, live, log = zz_walk(h, l, atr, zz)
    plans = []
    for p in log:
        start = p["start"]
        if start is None or p["label"] not in ("HH", "LL"):
            continue
        long = p["label"] == "HH"
        if start["label"] != ("HL" if long else "LH"):
            continue
        j, a = p["ci"], p["atr"]
        leg = abs(p["price"] - start["price"])
        if not (a > 0) or leg <= 0:
            continue
        if long:
            lo, hi = p["price"] - ZZ_ZONE[1] * leg, p["price"] - ZZ_ZONE[0] * leg
            sl, tp1, tp2 = start["price"] - ZZ_SL_ATR * a, p["price"], start["price"] + ZZ_TP2_EXT * leg
            passed = c[j] < lo
            entry = hi
        else:
            lo, hi = p["price"] + ZZ_ZONE[0] * leg, p["price"] + ZZ_ZONE[1] * leg
            sl, tp1, tp2 = start["price"] + ZZ_SL_ATR * a, p["price"], start["price"] - ZZ_TP2_EXT * leg
            passed = c[j] > hi
            entry = lo
        plans.append({"j": j, "dir": 1 if long else -1, "etype": "LIMIT", "entry": float(entry), "sl": float(sl), "tp1": float(tp1), "tp2": float(tp2),
                      "inval": float(sl), "horizon": ZZ_HORIZON, "zone_low": float(lo), "zone_high": float(hi), "lag": j - p["i"], "after": p["label"],
                      "pivot_i": p["i"], "skip": bool(passed), "recordable": (not passed) and j >= ZZ_WARMUP and p["n_before"] >= ZZ_MIN_PIVOTS_BEFORE})
    return {"plans": plans, "log": log, "live": live, "line": piv}


# ----------------------------------------------------------------------------------------------- swing pivots (smc.pivots)
def pivots(h, l, L: int) -> list[tuple]:
    """Confirmed swing pivots of strength L (smc.pivots): strictly above the L bars before, at or above the L bars after.
    Known at ci = i + L. Returns [(ci, kind, i, price)] sorted by (ci, low-before-high); kind 0 = L, 1 = H."""
    n = len(h)
    if n < 2 * L + 1:
        return []
    wmax = sliding_window_view(h, L).max(axis=1)       # wmax[k] = max(h[k:k+L])
    wmin = sliding_window_view(l, L).min(axis=1)
    i = np.arange(L, n - L)
    isH = (h[i] > wmax[i - L]) & (h[i] >= wmax[i + 1])
    isL = (l[i] < wmin[i - L]) & (l[i] <= wmin[i + 1])
    out = [(int(k) + L, 1, int(k), float(h[k])) for k in i[isH]] + [(int(k) + L, 0, int(k), float(l[k])) for k in i[isL]]
    out.sort(key=lambda p: (p[0], p[1]))
    return out


# ----------------------------------------------------------------------------------------------- Fibonacci plan (fib-plan-v1)
def fib_plans(o, h, l, c, L: int = 5) -> dict:
    """A-B-C on confirmed pivots of strength L (alternating list, a more extreme same-kind pivot replaces the newest, keep 4).
    Plan at the bar confirming C when C lies strictly between A and B: STOP at B, SL = C, TP1 = C + 1.0 leg, TP2 = C + 1.618 leg."""
    piv: list[tuple] = []          # (ci, kind, i, price)
    appended = 0
    plans = []
    last_j = -1
    chg = 0

    def emit(j, chg):
        if not chg or len(piv) < 3:
            return
        A, B, C = piv[-3:]
        up = A[1] == 0
        if C[0] != j or not ((A[3] < C[3] < B[3]) if up else (A[3] > C[3] > B[3])):
            return
        leg = B[3] - A[3]
        entry, sl = B[3], C[3]
        tp1, tp2 = C[3] + FIB_TP1 * leg, C[3] + FIB_TP2 * leg
        seg_h, seg_l = h[C[2] + 1:j + 1], l[C[2] + 1:j + 1]
        passed = bool((seg_h >= entry).any()) if up else bool((seg_l <= entry).any())
        settled = appended >= 4
        plans.append({"j": j, "dir": 1 if up else -1, "etype": "STOP", "entry": float(entry), "sl": float(sl), "tp1": float(tp1), "tp2": float(tp2),
                      "inval": float(sl), "horizon": FIB_HORIZON, "a": A[3], "b": B[3], "c": C[3], "a_i": A[2], "b_i": B[2], "c_i": C[2],
                      "leg": float(leg), "retrace": abs(B[3] - C[3]) / abs(leg), "lag": j - C[2], "passed": passed, "settled": settled,
                      "skip": passed, "recordable": settled and not passed})

    for p in pivots(h, l, L):
        j = p[0]
        if j != last_j:
            emit(last_j, chg)
            last_j, chg = j, 0
        # studies._add(piv, p, 4)
        if piv and piv[-1][1] == p[1]:
            if (p[1] == 1 and p[3] > piv[-1][3]) or (p[1] == 0 and p[3] < piv[-1][3]):
                piv[-1] = p
                chg = max(chg, 1)
        else:
            piv.append(p)
            if len(piv) > 4:
                piv.pop(0)
            appended += 1
            chg = 2
    emit(last_j, chg)
    return {"plans": plans}


# ----------------------------------------------------------------------------------------------- Swing setups (swing-setups-v1)
def _pattern(o, h, l, c, i: int, kind: int) -> str | None:
    d = abs(c[i] - o[i])
    up_w, lo_w = h[i] - max(o[i], c[i]), min(o[i], c[i]) - l[i]
    hammer, inverted = (lo_w > d and up_w < d), (up_w > d and lo_w < d)
    bull_eng = i > 0 and c[i] > o[i] and c[i - 1] < o[i - 1] and c[i] >= o[i - 1] and o[i] <= c[i - 1]
    bear_eng = i > 0 and c[i] < o[i] and c[i - 1] > o[i - 1] and c[i] <= o[i - 1] and o[i] >= c[i - 1]
    if kind == 0:
        return "HAMMER" if hammer else "INVERTED HAMMER" if inverted else "BULLISH ENGULFING" if bull_eng else None
    return "SHOOTING STAR" if inverted else "HANGING MAN" if hammer else "BEARISH ENGULFING" if bear_eng else None


def swing_setups(o, h, l, c, L: int = SW_L) -> dict:
    """A candle pattern ON a confirmed swing. Entry = the close of the confirming bar (judged by the harness as a MARKET fill
    at the next 1m open), SL = swing -/+ 0.5 ATR(14, Wilder), TP1 = 1R, TP2 = the newest confirmed opposite swing if beyond
    TP1 else 2R."""
    atr = atr_wilder_segment(h, l, c, 14)
    plans = []
    skipped = 0
    last = {1: None, 0: None}
    for p in pivots(h, l, L):
        j, kind, i, price = p
        prev, opp = last[kind], last[1 - kind]
        last[kind] = p
        if prev is None:
            continue
        label = ("HH" if price > prev[3] else "LH") if kind == 1 else ("HL" if price > prev[3] else "LL")
        pat = _pattern(o, h, l, c, i, kind)
        a = atr[j]
        if not pat or not (a > 0):
            continue
        long = kind == 0
        entry = float(c[j])
        sl = price - SW_SL_ATR * a if long else price + SW_SL_ATR * a
        risk = (entry - sl) if long else (sl - entry)
        if risk <= 0:
            skipped += 1
            continue
        tp1 = entry + risk if long else entry - risk
        op = opp[3] if opp else None
        use_opp = op is not None and ((op > tp1) if long else (op < tp1))
        tp2 = op if use_opp else (entry + 2 * risk if long else entry - 2 * risk)
        trusted = j >= SW_WARMUP and j - prev[2] <= SW_NEAR and (opp is not None and j - opp[2] <= SW_NEAR)
        plans.append({"j": j, "dir": 1 if long else -1, "etype": "MARKET", "entry": entry, "sl": float(sl), "tp1": float(tp1), "tp2": float(tp2),
                      "inval": None, "horizon": SW_HORIZON, "swing": label, "pattern": pat, "with_structure": label in ("HL", "LH"),
                      "tp2_rule": "opposite swing" if use_opp else "2R", "lag": L, "skip": False, "recordable": bool(trusted)})
    return {"plans": plans, "skipped_risk": skipped}


DETECTORS = {
    "zigzag": lambda o, h, l, c, v: zigzag_plans(o, h, l, c, zz=float(v)),
    "fib": lambda o, h, l, c, v: fib_plans(o, h, l, c, L=int(v)),
    "swing": lambda o, h, l, c, v: swing_setups(o, h, l, c, L=int(v)),
}
