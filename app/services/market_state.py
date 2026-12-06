"""📶 MARKET STATE — volatility, displacement and movement quality, measured
by SignalMesh itself on closed bars, against the asset's OWN history (v5.81).

WHY. 2026 gold moves in a higher-volatility environment where stops,
unwinding and forced liquidation amplify moves; a technically valid A/A+
setup can print AFTER the move and be late. Shyam: make the platform
intelligent about MARKET STATE, not by adding indicators — and measure
it independently of Pine so the two can be compared.

THE RULE (`market-state-v1`). Every number below is a PERCENTILE RANK of
the same measure over the asset's own trailing baseline (BASELINE_BARS
closed bars on the state timeframe), disclosed on every render. Nothing
is a hand-picked "HIGH".
  atr_ratio      ATR(14) ÷ ATR(100)                          (expansion)
  range_pct      last closed bar's true range                 (one bar)
  range4_pct     max true range of the last 4 bars
  rvol_pct       std of 15m log returns over 32 bars          (realised vol)
  disp8, disp20  |close − close n bars ago| ÷ ATR(14)         (displacement)
  penetration    closes beyond the prior 20-bar high/low in the last 20 bars
  rejection      after a bar with range ≥ p97, the next 1–3 closes retrace ≥ 50 %
  extending      disp8 and disp20 same sign and close in the outer 20 % of the 20-bar range
Three states, by percentile of the baseline:
  NORMAL     atr_ratio, range4 and rvol all below P_HIGH (80)
  HIGH       any of the three ≥ P_HIGH, or disp8 ≥ P_DISP (90)
  EXTREME    range4 or disp8 ≥ P_EXTREME (97), with penetration ≥ 3 or a
             rejection — an impulse; NOT read as a fresh trend until the
             1h structure changes (that is the structure classifier's word,
             not this module's)
  UNKNOWN    fewer than MIN_BARS closed bars, or the bars are stale on the
             market clock
LATE (per print): the last EXTREME-class bar is ≤ LATE_BARS bars behind
the print and the entry sits within LATE_ATR of that impulse's extreme.

NOT A GATE. This reads; the planner decides; a volatility gate may only
ever exist as a new versioned engine on the bot side after the evidence,
cut by this state, says so with n ≥ 100 per cell and two populations.
"""
from __future__ import annotations

import math
from datetime import datetime, timezone

from app.services.market_time import aware

RULE = "market-state-v1"
NORMAL, HIGH, EXTREME, UNKNOWN = "NORMAL", "HIGH", "EXTREME", "UNKNOWN"
STATES = (NORMAL, HIGH, EXTREME, UNKNOWN)
BASELINE_BARS = 5760        # 60 days of 15m
MIN_BARS = 200
P_HIGH, P_DISP, P_EXTREME = 80.0, 90.0, 97.0
LATE_BARS, LATE_ATR = 8, 1.0
AUTHORITY = ("a measurement of the market's own recent behaviour, percentiles of the asset's "
             "own baseline — context for a reader and a CUT for the evidence; never a gate, "
             "never a direction")


def _tr(bars, i: int) -> float:
    b = bars[i]
    if i == 0:
        return float(b.high - b.low)
    pc = float(bars[i - 1].close)
    return max(float(b.high) - float(b.low), abs(float(b.high) - pc), abs(float(b.low) - pc))


def _atr(bars, period: int, end: int | None = None) -> float | None:
    end = len(bars) if end is None else end
    if end < period + 1:
        return None
    trs = [_tr(bars, i) for i in range(end - period, end)]
    return sum(trs) / period


def percentile_rank(value: float, population: list[float]) -> float | None:
    """Share of the population strictly below `value`, 0–100. None on an
    empty population — never 0, which would read as 'the calmest ever'."""
    if not population or value is None:
        return None
    below = sum(1 for x in population if x < value)
    return round(100.0 * below / len(population), 1)


def _rvol(bars, end: int, n: int = 32) -> float | None:
    if end < n + 1:
        return None
    rets = []
    for i in range(end - n, end):
        a, b = float(bars[i - 1].close), float(bars[i].close)
        if a > 0 and b > 0:
            rets.append(math.log(b / a))
    if len(rets) < 8:
        return None
    m = sum(rets) / len(rets)
    return math.sqrt(sum((r - m) ** 2 for r in rets) / (len(rets) - 1))


def compute(bars: list, now: datetime | None = None, tf: str = "15m",
            fresh: bool | None = None) -> dict:
    """`bars`: closed candles, oldest first, the asset's own baseline
    (the last BASELINE_BARS). Never raises; UNKNOWN names its reason."""
    now = aware(now) if now else datetime.now(timezone.utc)
    out = {"rule": RULE, "tf": tf, "as_of": now, "state": UNKNOWN, "reason": "",
           "bars": len(bars), "baseline_bars": 0, "measures": {}, "impulse": None,
           "extending": None, "authority": AUTHORITY, "thresholds": {
               "p_high": P_HIGH, "p_disp": P_DISP, "p_extreme": P_EXTREME,
               "min_bars": MIN_BARS, "late_bars": LATE_BARS, "late_atr": LATE_ATR}}
    n = len(bars)
    if n < MIN_BARS:
        out["reason"] = f"{n} closed bars — fewer than {MIN_BARS}; the baseline cannot say"
        return out
    if fresh is False:
        out["reason"] = "bars are stale on the market clock — this described the market then, not now"
        return out
    try:
        atr14 = _atr(bars, 14)
        atr100 = _atr(bars, 100)
        last = bars[-1]
        vintage = aware(last.ts)
        # populations over the baseline (excluding the bar being judged where it matters)
        tr_all = [_tr(bars, i) for i in range(1, n)]
        ratio_pop, rvol_pop, d8_pop, d20_pop, r4_pop = [], [], [], [], []
        step = max(1, (n - 120) // 400)                      # ≤ ~400 samples, deterministic
        for end in range(120, n, step):
            a14, a100 = _atr(bars, 14, end), _atr(bars, 100, end)
            if a14 and a100:
                ratio_pop.append(a14 / a100)
                c, c8, c20 = float(bars[end - 1].close), float(bars[end - 9].close), float(bars[end - 21].close)
                d8_pop.append(abs(c - c8) / a14)
                d20_pop.append(abs(c - c20) / a14)
            rv = _rvol(bars, end)
            if rv is not None:
                rvol_pop.append(rv)
            r4_pop.append(max(_tr(bars, i) for i in range(end - 4, end)))
        ratio = (atr14 / atr100) if (atr14 and atr100) else None
        rng = _tr(bars, n - 1)
        rng4 = max(_tr(bars, i) for i in range(n - 4, n))
        rvol = _rvol(bars, n)
        c, c8, c20 = float(last.close), float(bars[-9].close), float(bars[-21].close)
        d8 = abs(c - c8) / atr14 if atr14 else None
        d20 = abs(c - c20) / atr14 if atr14 else None
        hi20 = max(float(b.high) for b in bars[-40:-20])
        lo20 = min(float(b.low) for b in bars[-40:-20])
        pen = sum(1 for b in bars[-20:] if float(b.close) > hi20 or float(b.close) < lo20)
        # rejection after displacement: largest p97 bar within the last 8, then retrace ≥ 50%
        p97_tr = sorted(tr_all)[int(0.97 * (len(tr_all) - 1))]
        impulse = None
        # the impulse is the LARGEST p97+ bar in the window, not the newest:
        # a rejection bar after it can itself clear p97 and must not be mistaken for it
        cands = [i for i in range(max(n - LATE_BARS, 1), n) if _tr(bars, i) >= p97_tr]
        if cands:
            i = max(cands, key=lambda k: _tr(bars, k))
            b = bars[i]
            up = float(b.close) >= float(b.open)
            after = bars[i + 1:i + 4]
            retrace = None
            if after:
                span = float(b.high) - float(b.low) or 1e-9
                last_c = float(after[-1].close)
                retrace = ((float(b.high) - last_c) / span) if up else ((last_c - float(b.low)) / span)
            impulse = {"bar_ts": aware(b.ts), "bars_ago": n - 1 - i, "direction": "UP" if up else "DOWN",
                       "extreme": float(b.high) if up else float(b.low), "range": _tr(bars, i),
                       "retrace": None if retrace is None else round(retrace, 2),
                       "rejected": bool(retrace is not None and retrace >= 0.5)}
        rng20_hi, rng20_lo = max(float(b.high) for b in bars[-20:]), min(float(b.low) for b in bars[-20:])
        pos = (c - rng20_lo) / ((rng20_hi - rng20_lo) or 1e-9)
        same_sign = (c - c8) * (c - c20) > 0
        extending = bool(same_sign and (pos >= 0.8 or pos <= 0.2))
        m = {
            "atr14": atr14, "atr100": atr100, "atr_ratio": ratio,
            "atr_ratio_pct": percentile_rank(ratio, ratio_pop) if ratio else None,
            "range": rng, "range_pct": percentile_rank(rng, tr_all),
            "range4": rng4, "range4_pct": percentile_rank(rng4, r4_pop),
            "rvol": rvol, "rvol_pct": percentile_rank(rvol, rvol_pop) if rvol is not None else None,
            "disp8": d8, "disp8_pct": percentile_rank(d8, d8_pop) if d8 is not None else None,
            "disp20": d20, "disp20_pct": percentile_rank(d20, d20_pop) if d20 is not None else None,
            "penetration_20": pen, "close_pos_20": round(pos, 2), "vintage_ts": vintage,
        }
        out.update(measures=m, baseline_bars=len(tr_all), impulse=impulse, extending=extending)
        hi = [m["atr_ratio_pct"], m["range4_pct"], m["rvol_pct"]]
        hi = [x for x in hi if x is not None]
        ext = [x for x in (m["range4_pct"], m["disp8_pct"]) if x is not None]
        if ext and max(ext) >= P_EXTREME and (pen >= 3 or (impulse and impulse["rejected"])):
            out["state"] = EXTREME
            out["reason"] = (f"range4 p{m['range4_pct']} / disp8 p{m['disp8_pct']} at or above p{P_EXTREME:.0f} of "
                             f"{len(tr_all)} baseline bars, penetration {pen}/20"
                             + (", rejection after the impulse" if impulse and impulse["rejected"] else "")
                             + " — an impulse; not a fresh trend until 1h structure changes")
        elif (hi and max(hi) >= P_HIGH) or (m["disp8_pct"] is not None and m["disp8_pct"] >= P_DISP):
            out["state"] = HIGH
            out["reason"] = (f"atr_ratio p{m['atr_ratio_pct']} · range4 p{m['range4_pct']} · rvol p{m['rvol_pct']} · "
                             f"disp8 p{m['disp8_pct']} — expansion against this asset's own {len(tr_all)}-bar baseline")
        else:
            out["state"] = NORMAL
            out["reason"] = (f"atr_ratio p{m['atr_ratio_pct']} · range4 p{m['range4_pct']} · rvol p{m['rvol_pct']} · "
                             f"disp8 p{m['disp8_pct']} — all below p{P_HIGH:.0f}")
        return out
    except Exception as exc:                     # noqa: BLE001 — a state, never a crash
        out["reason"] = f"fault: {type(exc).__name__}: {str(exc)[:100]}"
        return out


# ── THE SAME RULE OVER ONE SERIES, MANY TIMES (v5.257) ─────────────────
# `compute` reads every number through the candle objects: about 53,000 true-range calls for one state. That is
# nothing for one page. The hit check asks it once PER SIGNAL: measured on 6 Dec 2026, `hits-14` took 4,741 s on
# the box for 8,446 signals, and a profile of the same code put 97 % of the time here. `Series` holds one
# symbol's bars as plain numbers with the true range and the log return of every bar worked out ONCE;
# `compute_series` is `compute` over a window of it.
#
# NOT A NEW RULE. market-state-v1 is `compute`, and it is not touched. `compute_series(Series(bars), lo, hi, now)`
# must return what `compute(bars[lo:hi], now)` returns, key for key and bit for bit: the same floats added in the
# same order. tests/test_hit_check_speed_5257.py holds that on random series; a change to one without the other
# fails there.
class Series:
    __slots__ = ("ts", "o", "h", "l", "c", "tr", "ret", "n", "_a14", "_a100", "_rv")

    def __init__(self, bars: list):
        self.n = len(bars)
        # the ATR and the realised volatility ENDING at one bar are the same numbers whichever window asks for
        # them (the same slice, summed in the same order), so each is worked out once per bar
        self._a14, self._a100, self._rv = {}, {}, {}
        self.ts = [aware(b.ts) for b in bars]
        self.o = [float(b.open) for b in bars]
        self.h = [float(b.high) for b in bars]
        self.l = [float(b.low) for b in bars]
        self.c = [float(b.close) for b in bars]
        # tr[j] is `_tr` for a bar that HAS a previous bar; `compute_series` never reads the first bar of a window
        # through it (a window's first true range is high - low, and no measure uses it: MIN_BARS > 120)
        self.tr = [self.h[0] - self.l[0] if self.n else 0.0] + [
            max(self.h[j] - self.l[j], abs(self.h[j] - self.c[j - 1]), abs(self.l[j] - self.c[j - 1]))
            for j in range(1, self.n)]
        self.ret = [None] + [
            math.log(self.c[j] / self.c[j - 1]) if self.c[j - 1] > 0 and self.c[j] > 0 else None
            for j in range(1, self.n)]


def compute_series(s: Series, lo: int, hi: int, now: datetime | None = None, tf: str = "15m") -> dict:
    """`compute(bars[lo:hi], now, tf)` for the bars `s` was built from. Same keys, same values."""
    now = aware(now) if now else datetime.now(timezone.utc)
    n = hi - lo
    out = {"rule": RULE, "tf": tf, "as_of": now, "state": UNKNOWN, "reason": "",
           "bars": n, "baseline_bars": 0, "measures": {}, "impulse": None,
           "extending": None, "authority": AUTHORITY, "thresholds": {
               "p_high": P_HIGH, "p_disp": P_DISP, "p_extreme": P_EXTREME,
               "min_bars": MIN_BARS, "late_bars": LATE_BARS, "late_atr": LATE_ATR}}
    if n < MIN_BARS:
        out["reason"] = f"{n} closed bars — fewer than {MIN_BARS}; the baseline cannot say"
        return out
    try:
        H, L, C, TR, RET = s.h, s.l, s.c, s.tr, s.ret

        def atr(period: int, end: int):
            if end < period + 1:
                return None
            memo, j = (s._a14 if period == 14 else s._a100), lo + end
            v = memo.get(j)
            if v is None:
                v = memo[j] = sum(TR[j - period:j]) / period
            return v

        def rvol(end: int, k: int = 32):
            if end < k + 1:
                return None
            j = lo + end
            if j in s._rv:
                return s._rv[j]
            rets = [r for r in RET[j - k:j] if r is not None]
            if len(rets) < 8:
                v = None
            else:
                m = sum(rets) / len(rets)
                v = math.sqrt(sum((r - m) ** 2 for r in rets) / (len(rets) - 1))
            s._rv[j] = v
            return v

        atr14, atr100 = atr(14, n), atr(100, n)
        vintage = s.ts[hi - 1]
        tr_all = TR[lo + 1:hi]
        ratio_pop, rvol_pop, d8_pop, d20_pop, r4_pop = [], [], [], [], []
        step = max(1, (n - 120) // 400)
        for end in range(120, n, step):
            a14, a100 = atr(14, end), atr(100, end)
            if a14 and a100:
                ratio_pop.append(a14 / a100)
                c, c8, c20 = C[lo + end - 1], C[lo + end - 9], C[lo + end - 21]
                d8_pop.append(abs(c - c8) / a14)
                d20_pop.append(abs(c - c20) / a14)
            rv = rvol(end)
            if rv is not None:
                rvol_pop.append(rv)
            r4_pop.append(max(TR[lo + end - 4:lo + end]))
        ratio = (atr14 / atr100) if (atr14 and atr100) else None
        rng = TR[hi - 1]
        rng4 = max(TR[hi - 4:hi])
        rv_now = rvol(n)
        c, c8, c20 = C[hi - 1], C[hi - 9], C[hi - 21]
        d8 = abs(c - c8) / atr14 if atr14 else None
        d20 = abs(c - c20) / atr14 if atr14 else None
        hi20, lo20 = max(H[hi - 40:hi - 20]), min(L[hi - 40:hi - 20])
        pen = sum(1 for x in C[hi - 20:hi] if x > hi20 or x < lo20)
        p97_tr = sorted(tr_all)[int(0.97 * (len(tr_all) - 1))]
        impulse = None
        cands = [i for i in range(max(n - LATE_BARS, 1), n) if TR[lo + i] >= p97_tr]
        if cands:
            i = max(cands, key=lambda k: TR[lo + k])
            j = lo + i
            up = C[j] >= s.o[j]
            after = C[j + 1:min(j + 4, hi)]
            retrace = None
            if after:
                span = H[j] - L[j] or 1e-9
                last_c = after[-1]
                retrace = ((H[j] - last_c) / span) if up else ((last_c - L[j]) / span)
            impulse = {"bar_ts": s.ts[j], "bars_ago": n - 1 - i, "direction": "UP" if up else "DOWN",
                       "extreme": H[j] if up else L[j], "range": TR[j],
                       "retrace": None if retrace is None else round(retrace, 2),
                       "rejected": bool(retrace is not None and retrace >= 0.5)}
        rng20_hi, rng20_lo = max(H[hi - 20:hi]), min(L[hi - 20:hi])
        pos = (c - rng20_lo) / ((rng20_hi - rng20_lo) or 1e-9)
        same_sign = (c - c8) * (c - c20) > 0
        extending = bool(same_sign and (pos >= 0.8 or pos <= 0.2))
        m = {
            "atr14": atr14, "atr100": atr100, "atr_ratio": ratio,
            "atr_ratio_pct": percentile_rank(ratio, ratio_pop) if ratio else None,
            "range": rng, "range_pct": percentile_rank(rng, tr_all),
            "range4": rng4, "range4_pct": percentile_rank(rng4, r4_pop),
            "rvol": rv_now, "rvol_pct": percentile_rank(rv_now, rvol_pop) if rv_now is not None else None,
            "disp8": d8, "disp8_pct": percentile_rank(d8, d8_pop) if d8 is not None else None,
            "disp20": d20, "disp20_pct": percentile_rank(d20, d20_pop) if d20 is not None else None,
            "penetration_20": pen, "close_pos_20": round(pos, 2), "vintage_ts": vintage,
        }
        out.update(measures=m, baseline_bars=len(tr_all), impulse=impulse, extending=extending)
        hi_ = [x for x in (m["atr_ratio_pct"], m["range4_pct"], m["rvol_pct"]) if x is not None]
        ext = [x for x in (m["range4_pct"], m["disp8_pct"]) if x is not None]
        if ext and max(ext) >= P_EXTREME and (pen >= 3 or (impulse and impulse["rejected"])):
            out["state"] = EXTREME
            out["reason"] = (f"range4 p{m['range4_pct']} / disp8 p{m['disp8_pct']} at or above p{P_EXTREME:.0f} of "
                             f"{len(tr_all)} baseline bars, penetration {pen}/20"
                             + (", rejection after the impulse" if impulse and impulse["rejected"] else "")
                             + " — an impulse; not a fresh trend until 1h structure changes")
        elif (hi_ and max(hi_) >= P_HIGH) or (m["disp8_pct"] is not None and m["disp8_pct"] >= P_DISP):
            out["state"] = HIGH
            out["reason"] = (f"atr_ratio p{m['atr_ratio_pct']} · range4 p{m['range4_pct']} · rvol p{m['rvol_pct']} · "
                             f"disp8 p{m['disp8_pct']} — expansion against this asset's own {len(tr_all)}-bar baseline")
        else:
            out["state"] = NORMAL
            out["reason"] = (f"atr_ratio p{m['atr_ratio_pct']} · range4 p{m['range4_pct']} · rvol p{m['rvol_pct']} · "
                             f"disp8 p{m['disp8_pct']} — all below p{P_HIGH:.0f}")
        return out
    except Exception as exc:                     # noqa: BLE001 — a state, never a crash
        out["reason"] = f"fault: {type(exc).__name__}: {str(exc)[:100]}"
        return out


def late_for_entry(state: dict, entry: float | None) -> dict:
    """Is a print LATE — placed within LATE_ATR of an impulse extreme that
    happened ≤ LATE_BARS bars before it? A measurement on the print, so
    the evidence can be cut by it. Never a refusal."""
    imp = state.get("impulse")
    atr = (state.get("measures") or {}).get("atr14")
    if not imp or not entry or not atr:
        return {"late": None, "why": "no impulse in the last bars, or no ATR/entry to measure against"}
    dist = abs(float(entry) - float(imp["extreme"])) / atr
    late = imp["bars_ago"] <= LATE_BARS and dist <= LATE_ATR
    return {"late": late, "bars_since_impulse": imp["bars_ago"], "dist_atr": round(dist, 2),
            "impulse_direction": imp["direction"],
            "why": (f"entry {dist:.2f} ATR from the {imp['direction']} impulse extreme {imp['bars_ago']} bars ago"
                    + (" — LATE" if late else " — not late by the rule"))}


def market_state(db, symbol: str, now: datetime | None = None, tf: str = "15m") -> dict:
    """The live reading for one symbol from stored closed candles."""
    from app.models.trading import Candle
    from app.services.bar_clock import bar_age
    from app.services.market_time import closed_only, market_reference_time
    from app.services.scanner import STALE_BARS

    now = aware(now) if now else datetime.now(timezone.utc)
    symbol = (symbol or "").upper()
    rows = (db.query(Candle).filter(Candle.symbol == symbol, Candle.tf == tf)
            .order_by(Candle.ts.desc()).limit(BASELINE_BARS + 2).all())
    rows.reverse()
    rows = closed_only(rows, tf, now)
    fresh = None
    if rows:
        clock = bar_age(rows[-1].ts, tf, market_reference_time(symbol, now), stale_bars=STALE_BARS)
        fresh = bool(clock["fresh"])
    out = compute(rows, now, tf, fresh)
    out["symbol"] = symbol
    return out
