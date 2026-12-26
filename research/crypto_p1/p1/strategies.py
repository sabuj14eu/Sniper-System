"""Study 5.11 — the Terminal's STRATEGIES (strategies.py, commit ae89d33) as CALCULATIONS on a View.

  trend_pullback   trend-pullback-v1   (1h, 4h)   as it is
  asia_sweep       asia-sweep-v1       (15m, 1h)  as it is (its hours are UTC)
  break_retest     break-retest-v1     (1h, 4h)   as it is
  smc_ob_v1        smc-ob-v1           (15m, 1h)  as it is
  range_revert_v2  NEW VERSION of range-revert-v1 (1h): the week starts Monday 00:00 UTC (v1 finds the week by a 24-hour gap,
                   which a 24/7 market never has) and the VWAP weights are EXCHANGE base volume (v1: tick volume, 1.0 when
                   none). Every other rule is v1's. A test shows v2 = v1 on bars whose only 24-hour gap ends on Monday 00:00.
  NOT PORTED: smc-ob-v2 (see the README: NOT DONE). NOT APPLICABLE: us-index-open-v1, sweep-ifvg-v1 (US index cash session).

How a plan is entered in this harness (as the zigzag study): a ZONE plan is a LIMIT at the NEAR edge of its zone, cancelled
when a bar of the study timeframe closes beyond the stop before the fill; an "at close" plan is a MARKET fill at the next 1m
open. The Terminal's score-v1 has no fees; the harness charges them.
Each detector reads one contiguous run of complete bars at a time; a plan at bar j reads bars <= j and UTC days / 4h bars
closed by then.
"""
from __future__ import annotations

from bisect import bisect_left, bisect_right

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

from .bars import atr_sma_segment, segments
from .detectors import pivots, zz_walk
from .view import View

WARMUP, N, LOOK = 150, 14, 100
MIN_BARS = 60
SMC_LOOK, SMC_OB_BACK, SMC_SL_ATR, SMC_MIN_RR1, SMC_TP2_EXT, SMC_HORIZON = 300, 10, 0.5, 1.0, 1.272, 60
MIN_RUN = 300
DAY = 86400


# ------------------------------------------------------------------------------------------------ indicators (simple means)
def rsi_cutler(c: np.ndarray, n: int = N) -> np.ndarray:
    out = np.full(len(c), np.nan)
    if len(c) <= n:
        return out
    d = np.diff(c)
    g = sliding_window_view(np.maximum(d, 0.0), n).sum(axis=1)           # g[k] = gains of d[k..k+n-1] = bars k+1..k+n
    ls = sliding_window_view(np.maximum(-d, 0.0), n).sum(axis=1)
    with np.errstate(all="ignore"):
        out[n:] = np.where(ls == 0, 100.0, 100 - 100 / (1 + g / ls))
    return out


def adx_simple(h, l, c, n: int = N) -> np.ndarray:
    m = len(c)
    out = np.full(m, np.nan)
    if m <= 2 * n:
        return out
    up, dn = h[1:] - h[:-1], l[:-1] - l[1:]
    pdm = np.where((up > dn) & (up > 0), up, 0.0)
    mdm = np.where((dn > up) & (dn > 0), dn, 0.0)
    tr = np.maximum(h[1:] - l[1:], np.maximum(np.abs(h[1:] - c[:-1]), np.abs(l[1:] - c[:-1])))
    sp, sm, st = (sliding_window_view(x, n).sum(axis=1) for x in (pdm, mdm, tr))       # index k -> bars k+1..k+n, i.e. bar i = k+n
    with np.errstate(all="ignore"):
        pdi, mdi = 100 * sp / st, 100 * sm / st
        dx = np.where(st > 0, np.where(pdi + mdi == 0, 0.0, 100 * np.abs(pdi - mdi) / (pdi + mdi)), np.nan)      # dx for bar i = n..m-1
    full = np.full(m, np.nan)
    full[n:] = dx
    w = sliding_window_view(full, n)                                    # w[k] = full[k..k+n-1] -> bar i = k+n-1
    val = w.sum(axis=1) / n                                             # NaN when any DX in the window is missing
    out[2 * n:] = val[n + 1:]
    return out


def ema(x: np.ndarray, n: int) -> np.ndarray:
    out = np.full(len(x), np.nan)
    k, e = 2.0 / (n + 1), None
    for i, v in enumerate(x.tolist()):
        e = v if e is None else v * k + e * (1 - k)
        if i >= n - 1:
            out[i] = e
    return out


def structure_events(c, piv) -> list[dict]:
    """smc.structure: a CLOSE beyond the newest confirmed unbroken swing = a break; CHoCH when against the trend so far, else BOS."""
    by_ci: dict[int, list] = {}
    for p in piv:
        by_ci.setdefault(p[0], []).append(p)
    ev = []
    trend = 0
    last = {1: None, 0: None}
    cl = c.tolist() if hasattr(c, "tolist") else list(c)
    for j, x in enumerate(cl):
        ps = by_ci.get(j)
        if ps:
            for p in ps:
                last[p[1]] = [p[3], False, p[2]]
        for kind, d in ((1, 1), (0, -1)):
            p = last[kind]
            if p is None or p[1]:
                continue
            if (x > p[0]) if kind == 1 else (x < p[0]):
                ev.append({"type": "CHoCH" if trend == -d else "BOS", "dir": d, "level": p[0], "swing_i": p[2], "break_i": j})
                trend = d
                p[1] = True
    return ev


class _Daily:
    """The UTC-day bars that exist, and how many of them are CLOSED at or before a time (strategies._closed_before)."""

    def __init__(self, daily: dict):
        has = np.asarray(daily["has"], dtype=bool)
        self.t = np.asarray(daily["t"])[has]
        self.h, self.l, self.c = (np.asarray(daily[k], dtype=float)[has] for k in ("h", "l", "c"))
        self.close_t = self.t + DAY
        self.e50, self.e200 = ema(self.c, 50), ema(self.c, 200)
        pc = np.concatenate(([np.nan], self.c[:-1]))
        self.tr = np.where(np.isnan(pc), self.h - self.l, np.maximum(self.h - self.l, np.maximum(np.abs(self.h - pc), np.abs(self.l - pc))))

    def closed(self, t: int) -> int:
        return int(np.searchsorted(self.close_t, t, side="right"))


def _ok(long: bool, lo, hi, sl, t1, t2) -> bool:
    return (sl < lo <= hi < t1 <= t2) if long else (sl > hi >= lo > t1 >= t2)


def _zone_plan(j, long, lo, hi, sl, tp1, tp2, horizon, recordable, **extra) -> dict:
    entry = hi if long else lo                              # the NEAR edge of the zone
    return {"j": int(j), "dir": 1 if long else -1, "etype": "LIMIT", "entry": float(entry), "sl": float(sl), "tp1": float(tp1), "tp2": float(tp2), "inval": float(sl),
            "horizon": int(horizon), "zone_low": float(lo), "zone_high": float(hi), "lag": 0, "skip": False, "recordable": bool(recordable), **extra}


def _runs(V: View):
    for a, e in segments(V.complete, MIN_RUN):
        yield a, e, V.o[a:e], V.h[a:e], V.l[a:e], V.c[a:e], V.t[a:e]


# ------------------------------------------------------------------------------------------------ 1. trend-pullback-v1
def trend_pullback(V: View) -> dict:
    D = _Daily(V.daily)
    plans = []
    for a0, e0, o, h, l, c, t in _runs(V):
        atr = atr_sma_segment(h, l, c, N)
        _, _, log = zz_walk(h, l, atr, 2.0)
        for p in log:
            start = p["start"]
            if start is None or p["label"] not in ("HH", "LL") or start["label"] != ("HL" if p["label"] == "HH" else "LH"):
                continue
            j, long = p["ci"], p["label"] == "HH"
            nd = D.closed(int(t[j]))
            if nd < 200:
                continue
            e50, e200 = D.e50[nd - 1], D.e200[nd - 1]
            if not (np.isfinite(e50) and np.isfinite(e200)) or (long and not e50 > e200) or (not long and not e50 < e200):
                continue
            leg = abs(p["price"] - start["price"])
            f618 = p["price"] - 0.618 * leg if long else p["price"] + 0.618 * leg
            aj = atr[j]
            if not (aj > 0) or leg <= 0:
                continue
            broken = [q for q in log if q["kind"] == p["kind"] and q["i"] < start["i"] and q["ci"] <= j and j - q["i"] <= LOOK
                      and ((start["price"] < q["price"] < p["price"]) if long else (p["price"] < q["price"] < start["price"])) and abs(q["price"] - f618) <= 0.5 * aj]
            if not broken:
                continue
            buf = 0.1 * aj
            lo, hi = (f618, f618 + buf) if long else (f618 - buf, f618)
            sl = start["price"] - 0.5 * aj if long else start["price"] + 0.5 * aj
            tp1, tp2 = p["price"], (start["price"] + 1.272 * leg if long else start["price"] - 1.272 * leg)
            if (c[j] < lo) if long else (c[j] > hi):
                continue
            if _ok(long, lo, hi, sl, tp1, tp2):
                plans.append(_zone_plan(a0 + j, long, lo, hi, sl, tp1, tp2, 60, j >= WARMUP and p["n_before"] >= 4, lag=j - p["i"]))
    plans.sort(key=lambda x: x["j"])
    return {"plans": plans}


# ------------------------------------------------------------------------------------------------ 2. asia-sweep-v1
def asia_sweep(V: View) -> dict:
    step = 60 * V.tf_min
    if step > 3600:
        raise ValueError("asia-sweep-v1 is defined up to 1h")
    D = _Daily(V.daily)
    plans = []
    need = max(2, int(6 * 3600 / step * 0.8))
    for a0, e0, o, h, l, c, t in _runs(V):
        atr = atr_sma_segment(h, l, c, N)
        day = t // DAY
        bounds = np.concatenate(([0], np.nonzero(np.diff(day))[0] + 1, [len(t)]))
        for s, e in zip(bounds[:-1], bounds[1:]):
            hod = (t[s:e] % DAY)
            asia = np.nonzero(hod + step <= 6 * 3600)[0] + s
            if asia.size < need:
                continue
            hi, lo = float(h[asia].max()), float(l[asia].min())
            nd = D.closed(int(t[asia[0]]))
            if nd < N + 1:
                continue
            datr = float(D.tr[nd - N:nd].sum() / N)
            if hi - lo > 1.2 * datr:
                continue
            pdh, pdl = float(D.h[nd - 1]), float(D.l[nd - 1])
            for i in range(s, e):
                hr = (int(t[i]) % DAY) // 3600
                ai = atr[i]
                if not 7 <= hr < 10 or not (ai > 0):
                    continue
                made = False
                for long in (True, False):
                    swept = (l[i] <= lo - 0.2 * ai and lo < c[i] < hi) if long else (h[i] >= hi + 0.2 * ai and lo < c[i] < hi)
                    if not swept:
                        continue
                    mid = (h[i] + l[i]) / 2
                    buf = 0.05 * ai
                    zlo, zhi = (mid, mid + buf) if long else (mid - buf, mid)
                    sl = l[i] - 0.3 * ai if long else h[i] + 0.3 * ai
                    risk = abs((zlo + zhi) / 2 - sl)
                    tp1 = hi if long else lo
                    tp2 = pdh if long else pdl
                    if (long and tp2 <= tp1) or (not long and tp2 >= tp1):
                        tp2 = (zhi + 2 * risk) if long else (zlo - 2 * risk)
                    if _ok(long, zlo, zhi, sl, tp1, tp2):
                        plans.append(_zone_plan(a0 + i, long, zlo, zhi, sl, tp1, tp2, max(8, int(12 * 3600 / step)), i >= WARMUP))
                        made = True
                if made:
                    break                                   # one sweep bar per day: the first one
    plans.sort(key=lambda x: x["j"])
    return {"plans": plans}


# ------------------------------------------------------------------------------------------------ 3. break-retest-v1
def break_retest(V: View) -> dict:
    plans = []
    for a0, e0, o, h, l, c, t in _runs(V):
        atr, rsi = atr_sma_segment(h, l, c, N), rsi_cutler(c)
        piv = pivots(h, l, 5)
        by = {1: sorted((p[2], p[3]) for p in piv if p[1] == 1), 0: sorted((p[2], p[3]) for p in piv if p[1] == 0)}
        idx = {k: [x[0] for x in v] for k, v in by.items()}
        used: dict = {}
        rng = h - l
        with np.errstate(all="ignore"):
            cand_bars = np.nonzero((rng > 0) & (np.abs(c - o) / rng > 0.6) & np.isfinite(atr) & (atr > 0) & np.isfinite(rsi))[0]
        for j in cand_bars.tolist():
            if j < 1:
                continue
            aj, rj = atr[j], rsi[j]
            for long in (True, False):
                if long and not (c[j] > o[j] and 55 < rj <= 72):
                    continue
                if not long and not (c[j] < o[j] and 28 <= rj < 45):
                    continue
                kind = 1 if long else 0
                a, z = bisect_left(idx[kind], j - LOOK), bisect_right(idx[kind], j - 6)        # known: ci = i + 5 < j and j - i <= LOOK
                known = by[kind][a:z]
                cands = [p for p in known if ((c[j - 1] <= p[1] < c[j]) if long else (c[j] < p[1] <= c[j - 1]))]
                for p in sorted(cands, key=lambda p: -p[0]):
                    touches = sum(1 for q in known if abs(q[1] - p[1]) <= 0.25 * aj)
                    key = (kind, round(p[1], 10))
                    if touches < 2 or j - used.get(key, -10**9) <= 50:
                        continue
                    used[key] = j
                    lvl = p[1]
                    buf = 0.1 * aj
                    zlo, zhi = (lvl, lvl + buf) if long else (lvl - buf, lvl)
                    sl = lvl - aj if long else lvl + aj
                    mid = (zlo + zhi) / 2
                    risk = abs(mid - sl)
                    tp1 = mid + 1.5 * risk if long else mid - 1.5 * risk
                    beyond = [q[1] for q in known if ((q[1] > tp1) if long else (q[1] < tp1))]
                    tp2 = (min(beyond) if long else max(beyond)) if beyond else (mid + 2.5 * risk if long else mid - 2.5 * risk)
                    if _ok(long, zlo, zhi, sl, tp1, tp2):
                        plans.append(_zone_plan(a0 + j, long, zlo, zhi, sl, tp1, tp2, 30, j >= WARMUP, touches=touches))
                    break
    plans.sort(key=lambda x: x["j"])
    return {"plans": plans}


# ------------------------------------------------------------------------------------------------ 4. range-revert-v2 (NEW)
def range_revert_v2(V: View, h4: View | None = None, anchor_rule: str = "monday") -> dict:
    """v1's rules with two changes: the week's anchor is Monday 00:00 UTC, and the VWAP is weighted by exchange base volume
    (a bar without volume weighs nothing). `h4` = the 4h bars of the same market (UTC grid)."""
    if V.tf_min != 60:
        raise ValueError("range-revert is a 1h study")
    if V.v is None or h4 is None:
        raise ValueError("range-revert-v2 needs exchange volume and the 4h bars")
    # 4h ADX per contiguous 4h run; NaN elsewhere
    adx4 = np.full(h4.n, np.nan)
    for a, e in segments(h4.complete, 2 * N + 1):
        adx4[a:e] = adx_simple(h4.h[a:e], h4.l[a:e], h4.c[a:e])
    h4_close = h4.t + 60 * h4.tf_min
    plans = []
    WEEK0 = 345600
    for a0, e0, o, h, l, c, t in _runs(V):
        v = V.v[a0:e0]
        atr, rsi = atr_sma_segment(h, l, c, N), rsi_cutler(c)
        tp = (h + l + c) / 3
        wk = (t - WEEK0) // 604800
        first_of_week = {}
        for i in range(len(t)):
            if (t[i] - WEEK0) % 604800 == 0:
                first_of_week[int(wk[i])] = i                # only a week whose Monday 00:00 bar is in this run has an anchor
        cv, cpv, cpv2 = np.concatenate(([0.0], np.cumsum(v))), np.concatenate(([0.0], np.cumsum(tp * v))), np.concatenate(([0.0], np.cumsum(tp * tp * v)))
        for j in range(2, len(t)):
            s = first_of_week.get(int(wk[j]))
            if s is None or j - s < 10 or not (atr[j] > 0) or not np.isfinite(rsi[j - 1]):
                continue
            vv = cv[j + 1] - cv[s]
            if vv <= 0:
                continue
            vw = (cpv[j + 1] - cpv[s]) / vv
            sd = max((cpv2[j + 1] - cpv2[s]) / vv - vw * vw, 0.0) ** 0.5
            if sd <= 0:
                continue
            m = int(np.searchsorted(h4_close, int(t[j]) + 3600, side="right"))       # 4h bars closed by the close of bar j
            ad = adx4[m - 1] if m else np.nan
            if not np.isfinite(ad) or ad >= 22:
                continue
            for long in (True, False):
                if long and not (l[j - 1] <= vw - 2 * sd and rsi[j - 1] < 30 and c[j] > vw - 2 * sd):
                    continue
                if not long and not (h[j - 1] >= vw + 2 * sd and rsi[j - 1] > 70 and c[j] < vw + 2 * sd):
                    continue
                entry = float(c[j])
                sl = min(l[j - 1], l[j]) - 0.75 * atr[j] if long else max(h[j - 1], h[j]) + 0.75 * atr[j]
                tp1, tp2 = vw, (vw + sd if long else vw - sd)
                if _ok(long, entry, entry, sl, tp1, tp2):
                    plans.append({"j": a0 + j, "dir": 1 if long else -1, "etype": "MARKET", "entry": entry, "sl": float(sl), "tp1": float(tp1), "tp2": float(tp2), "inval": None,
                                  "horizon": 24, "lag": 0, "skip": False, "recordable": j >= WARMUP, "vwap": float(vw), "sd": float(sd), "adx_4h": float(ad)})
    return {"plans": plans}


# ------------------------------------------------------------------------------------------------ 5. smc-ob-v1
def _smc_block(o, h, l, c, e: dict):
    s, j = e["swing_i"], e["break_i"]
    if e["dir"] > 0:
        origin = s + int(np.argmin(l[s:j + 1]))
        k = next((k for k in range(origin, max(origin - SMC_OB_BACK, -1), -1) if c[k] < o[k]), None)
    else:
        origin = s + int(np.argmax(h[s:j + 1]))
        k = next((k for k in range(origin, max(origin - SMC_OB_BACK, -1), -1) if c[k] > o[k]), None)
    return origin, k


def smc_ob_v1(V: View) -> dict:
    plans = []
    for a0, e0, o, h, l, c, t in _runs(V):
        atr = atr_sma_segment(h, l, c, N)
        for cand in structure_events(c, pivots(h, l, 5)):
            j = cand["break_i"]
            st = max(0, j - SMC_LOOK)
            wo, wh, wl, wc = o[st:j + 1], h[st:j + 1], l[st:j + 1], c[st:j + 1]
            ev = structure_events(wc, pivots(wh, wl, 5))
            if len(ev) < 2 or ev[-1]["break_i"] != len(wc) - 1 or ev[-1]["dir"] != cand["dir"] or ev[-2]["dir"] != ev[-1]["dir"]:
                continue
            e = ev[-1]
            origin, k = _smc_block(wo, wh, wl, wc, e)
            aj = atr[j]
            if k is None or not (aj > 0) or any(_smc_block(wo, wh, wl, wc, x)[1] == k and x["dir"] == e["dir"] for x in ev[:-1]):
                continue
            long = e["dir"] > 0
            lo, hi, lvl = float(wl[k]), float(wh[k]), e["level"]
            if long:
                top = float(wh[origin:].max())
                sl, tp1, tp2 = lo - SMC_SL_ATR * aj, lvl, wl[origin] + SMC_TP2_EXT * (top - wl[origin])
            else:
                bot = float(wl[origin:].min())
                sl, tp1, tp2 = hi + SMC_SL_ATR * aj, lvl, wh[origin] - SMC_TP2_EXT * (wh[origin] - bot)
            mid = (lo + hi) / 2
            risk = abs(mid - sl)
            if risk <= 0 or abs(tp1 - mid) < SMC_MIN_RR1 * risk:
                continue
            if _ok(long, lo, hi, sl, tp1, tp2):
                plans.append(_zone_plan(a0 + j, long, lo, hi, sl, tp1, tp2, SMC_HORIZON, j >= SMC_LOOK, block_i=a0 + st + k))
    plans.sort(key=lambda x: x["j"])
    return {"plans": plans}


# ------------------------------------------------------------------------------------------------ 6b. smc-ob-v2
SMC2_WICK, SMC2_CONFIRM_BARS, SMC2_RR1, SMC2_RR2 = 0.35, 2, 1.6, 2.5


def smc_ob_v2(V: View) -> dict:
    """v1's block (same swings, same break, same block; v1's own 1R filter is not applied), entered AT THE CLOSE of a confirmation
    candle: from the bar after the break, for at most 60 bars, price trades into the block; a rejection candle forms in it (closes
    away from the block with a wick of at least 35 % of its range on the block's side); within 2 bars a bar closes beyond the
    rejection candle's far end. A close beyond the block's far edge first ends the setup. SL = the block's far edge, or the extreme
    since the touch when that is farther, -/+ 0.5 ATR; TP1 = 1.6R; TP2 = the leg's 127.2 % extension when beyond TP1, else 2.5R."""
    plans = []
    for a0, e0, o, h, l, c, t in _runs(V):
        atr = atr_sma_segment(h, l, c, N)
        n = len(c)
        for cand in structure_events(c, pivots(h, l, 5)):
            j = cand["break_i"]
            st = max(0, j - SMC_LOOK)
            wo, wh, wl, wc = o[st:j + 1], h[st:j + 1], l[st:j + 1], c[st:j + 1]
            ev = structure_events(wc, pivots(wh, wl, 5))
            if len(ev) < 2 or ev[-1]["break_i"] != len(wc) - 1 or ev[-1]["dir"] != cand["dir"] or ev[-2]["dir"] != ev[-1]["dir"]:
                continue
            e = ev[-1]
            origin, k = _smc_block(wo, wh, wl, wc, e)
            if k is None or not (atr[j] > 0) or any(_smc_block(wo, wh, wl, wc, x)[1] == k and x["dir"] == e["dir"] for x in ev[:-1]):
                continue
            long = e["dir"] > 0
            s = 1 if long else -1
            lo, hi, lvl = float(wl[k]), float(wh[k]), e["level"]
            last = min(j + SMC_HORIZON, n - 1)
            touched = rej = None
            for i in range(j + 1, last + 1):
                if (c[i] < lo) if long else (c[i] > hi):
                    break
                in_block = (l[i] <= hi) if long else (h[i] >= lo)
                if touched is None:
                    if not in_block:
                        continue
                    touched = i
                if rej is not None and i - rej <= SMC2_CONFIRM_BARS and ((c[i] > h[rej]) if long else (c[i] < l[rej])):
                    ai = atr[i]
                    if not (ai > 0):
                        break
                    ext = float(l[touched:i + 1].min()) if long else float(h[touched:i + 1].max())
                    inv = min(lo, ext) if long else max(hi, ext)
                    x = float(c[i])
                    sl = inv - s * SMC_SL_ATR * ai
                    risk = (x - sl) * s
                    if long:
                        ext2 = wl[origin] + SMC_TP2_EXT * (float(wh[origin:].max()) - wl[origin])
                    else:
                        ext2 = wh[origin] - SMC_TP2_EXT * (wh[origin] - float(wl[origin:].min()))
                    tp1 = x + s * SMC2_RR1 * risk
                    tp2 = ext2 if (ext2 - tp1) * s > 0 else x + s * SMC2_RR2 * risk
                    if risk > 0 and _ok(long, x, x, sl, tp1, tp2):
                        plans.append({"j": a0 + i, "dir": s, "etype": "MARKET", "entry": x, "sl": float(sl), "tp1": float(tp1), "tp2": float(tp2), "inval": None,
                                      "horizon": SMC_HORIZON, "lag": int(i - j), "skip": False, "recordable": bool(j >= SMC_LOOK), "break_j": a0 + j, "block_i": a0 + st + k})
                    break
                rng = h[i] - l[i]
                if in_block and rng > 0 and ((c[i] > o[i] and min(o[i], c[i]) - l[i] >= SMC2_WICK * rng) if long
                                             else (c[i] < o[i] and h[i] - max(o[i], c[i]) >= SMC2_WICK * rng)):
                    rej = i
    plans.sort(key=lambda p: p["j"])
    return {"plans": plans}
