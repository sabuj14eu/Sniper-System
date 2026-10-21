"""The setup families — predefined, hard-capped, every condition reported
with the value it saw. A family never decides anything: it returns
PASS/FAIL per condition and the two prices the level engine needs (the
structural level and the raw stop), plus the order type.

Timeframes (initial engineering defaults, UNTESTED, recorded in config):
  4h  broader structure       1h  primary direction and setup context
  15m setup formation         5m  entry confirmation and timing
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta

from cryptohunter.clock import aware, candle_close
from cryptohunter.indicators import (atr, close_location, ema, highest, lowest, median_quote_volume, structure, swings,
                                     taker_buy_ratio)

FAMILIES = ("PULLBACK_LIMIT", "BREAKOUT_STOP", "RANGE_EDGE_LIMIT")
LIMIT_FAMILIES = {"PULLBACK_LIMIT", "RANGE_EDGE_LIMIT"}
BULL, BEAR, FLAT = "BULL", "BEAR", "FLAT"


@dataclass
class Metrics:
    symbol: str
    price: float | None = None               # last CLOSED 5m close
    data_ts: datetime | None = None          # that candle's close time
    age_min: float | None = None
    freshness: str = "UNKNOWN"
    tf_fresh: dict = field(default_factory=dict)   # per-tf: last closed open_time, age, state
    n: dict = field(default_factory=dict)          # candle counts per tf
    pct_change_24h: float | None = None
    quote_volume_24h: float | None = None
    spread_bps: float | None = None
    atr_4h: float | None = None
    atr_1h: float | None = None
    atr_15m: float | None = None
    atr_5m: float | None = None
    ema20_4h: float | None = None
    ema50_4h: float | None = None
    ema20_1h: float | None = None
    ema50_1h: float | None = None
    trend_4h: str = ""
    trend_1h: str = ""
    structure_15m: str = ""
    swing_high_1h: float | None = None
    swing_low_1h: float | None = None
    swing_high_15m: float | None = None
    swing_low_15m: float | None = None
    range_high_4h: float | None = None
    range_low_4h: float | None = None
    rvol: float | None = None
    rvol_basis: str = ""
    taker_buy_ratio: float | None = None
    extension_atr1h: float | None = None     # (price - EMA20_1h) / ATR_1h
    last5_close_loc: float | None = None
    last15_close_loc: float | None = None
    last15_range_atr: float | None = None
    c5: list = field(default_factory=list)
    c15: list = field(default_factory=list)
    c1h: list = field(default_factory=list)
    c4h: list = field(default_factory=list)
    notes: list = field(default_factory=list)

    def as_dict(self) -> dict:
        out = {k: v for k, v in self.__dict__.items() if k not in ("c5", "c15", "c1h", "c4h")}
        out["data_ts"] = self.data_ts.isoformat() if self.data_ts else None
        return out


def _trend(e20, e50, price) -> str:
    if e20 is None or e50 is None or price is None:
        return ""
    if e20 > e50 and price > e50:
        return BULL
    if e20 < e50 and price < e50:
        return BEAR
    return FLAT


def compute_metrics(symbol: str, c4h: list, c1h: list, c15: list, c5: list, ticker, book, cfg: dict, now: datetime) -> Metrics:
    """Everything the families read, from CLOSED candles only. `ticker`/`book` are the 24h ticker and the
    book ticker (either may be None — nothing is assumed in their place)."""
    m = Metrics(symbol=symbol)
    fcfg = cfg.get("freshness") or {}
    grace = float(fcfg.get("candle_grace_min", 3))
    now = aware(now)
    m.c4h, m.c1h, m.c15, m.c5 = c4h, c1h, c15, c5
    m.n = {"4h": len(c4h), "1h": len(c1h), "15m": len(c15), "5m": len(c5)}
    for tf, rows, mins in (("4h", c4h, 240), ("1h", c1h, 60), ("15m", c15, 15), ("5m", c5, 5)):
        if rows:
            close_t = candle_close(rows[-1].open_time, tf)
            age = round((now - close_t).total_seconds() / 60, 1)
            m.tf_fresh[tf] = {"last_open": aware(rows[-1].open_time).isoformat(), "age_min": age,
                              "state": "LIVE" if age <= mins + grace else "STALE", "limit_min": mins + grace}
        else:
            m.tf_fresh[tf] = {"last_open": None, "age_min": None, "state": "UNKNOWN", "limit_min": mins + grace}
    if c5:
        last = c5[-1]
        m.price = last.close
        m.data_ts = candle_close(last.open_time, "5m")
        m.age_min = m.tf_fresh["5m"]["age_min"]
        m.freshness = m.tf_fresh["5m"]["state"]
        m.last5_close_loc = close_location(last)
        m.atr_5m = atr(c5, 14)
    else:
        m.notes.append("no closed 5m candles")
    if ticker is not None:
        m.pct_change_24h, m.quote_volume_24h = ticker.price_change_pct, ticker.quote_volume
    if book is not None:
        m.spread_bps = book.spread_bps
    if c4h:
        closes = [c.close for c in c4h]
        m.ema20_4h, m.ema50_4h = ema(closes, 20), ema(closes, 50)
        m.atr_4h = atr(c4h, 14)
        m.trend_4h = _trend(m.ema20_4h, m.ema50_4h, m.price)
        rng_n = int((cfg.get("context") or {}).get("range_lookback_4h", 42))
        m.range_high_4h, m.range_low_4h = highest(c4h, rng_n), lowest(c4h, rng_n)
    if c1h:
        closes = [c.close for c in c1h]
        m.ema20_1h, m.ema50_1h = ema(closes, 20), ema(closes, 50)
        m.atr_1h = atr(c1h, 14)
        m.trend_1h = _trend(m.ema20_1h, m.ema50_1h, m.price)
        hs, ls = swings(c1h, 3, 3)
        m.swing_high_1h = hs[-1][1] if hs else None
        m.swing_low_1h = ls[-1][1] if ls else None
        if m.ema20_1h is not None and m.atr_1h and m.price is not None:
            m.extension_atr1h = round((m.price - m.ema20_1h) / m.atr_1h, 3)
    if c15:
        m.atr_15m = atr(c15, 14)
        m.structure_15m = structure(c15, 3, 3)
        hs, ls = swings(c15, 3, 3)
        m.swing_high_15m = hs[-1][1] if hs else None
        m.swing_low_15m = ls[-1][1] if ls else None
        m.last15_close_loc = close_location(c15[-1])
        if m.atr_15m:
            m.last15_range_atr = round((c15[-1].high - c15[-1].low) / m.atr_15m, 3)
        base_n = int((cfg.get("volume") or {}).get("rvol_baseline_candles_15m", 96))
        med = median_quote_volume(c15[:-1], base_n)
        if med and c15[-1].quote_volume is not None:
            m.rvol = round(c15[-1].quote_volume / med, 3)
            m.rvol_basis = f"last closed 15m quote vol / median of prior {min(base_n, len(c15) - 1)}"
        m.taker_buy_ratio = taker_buy_ratio(c15[-4:])
    return m


@dataclass
class FamilyResult:
    family: str
    direction: str
    passed: bool
    conditions: list
    order_type: str = "LIMIT"
    level: float | None = None          # the structural level the plan hangs on
    entry_raw: float | None = None      # before tick rounding
    stop_raw: float | None = None
    invalidation: float | None = None   # a 5m CLOSE beyond this before entry = INVALIDATED
    tp2_cap: float | None = None        # a ceiling/floor for TP2 (range families)
    note: str = ""

    def as_dict(self) -> dict:
        return {"family": self.family, "direction": self.direction, "passed": self.passed, "conditions": self.conditions,
                "order_type": self.order_type, "level": self.level, "entry_raw": self.entry_raw, "stop_raw": self.stop_raw,
                "invalidation": self.invalidation, "tp2_cap": self.tp2_cap, "note": self.note}


def _c(name: str, value, op: str, threshold, passed: bool) -> dict:
    return {"name": name, "value": value, "op": op, "threshold": threshold, "passed": bool(passed)}


def _ge(name, value, threshold):
    return _c(name, value, ">=", threshold, value is not None and value >= threshold)


def _le(name, value, threshold):
    return _c(name, value, "<=", threshold, value is not None and value <= threshold)


def pullback_limit(f: dict, m: Metrics) -> FamilyResult:
    """4h and 1h trend aligned · 15m structure with the trend · price not extended · a structural level
    (1h EMA20 or the last confirmed 15m/1h swing) below (above) the price within reach → a LIMIT at that
    level, stop beyond it by ATR, invalidated by a 5m CLOSE through the stop before the fill."""
    sign = 0
    direction = "—"
    if m.trend_4h == BULL and m.trend_1h == BULL:
        direction, sign = "BUY", 1
    elif m.trend_4h == BEAR and m.trend_1h == BEAR:
        direction, sign = "SELL", -1
    lo_d, hi_d = float(f.get("min_distance_atr1h", 0.2)), float(f.get("max_distance_atr1h", 1.5))
    cands = []
    if sign > 0:
        cands = [("EMA20_1h", m.ema20_1h), ("swing_low_15m", m.swing_low_15m), ("swing_low_1h", m.swing_low_1h)]
    elif sign < 0:
        cands = [("EMA20_1h", m.ema20_1h), ("swing_high_15m", m.swing_high_15m), ("swing_high_1h", m.swing_high_1h)]
    best = None
    if m.price is not None and m.atr_1h:
        for name, lv in cands:
            if lv is None:
                continue
            d = sign * (m.price - lv) / m.atr_1h
            if lo_d <= d <= hi_d and (best is None or d < best[2]):
                best = (name, lv, d)
    want_struct = "HL" if sign > 0 else "LH"
    conds = [
        _c("4h trend", m.trend_4h, "==", "BULL for BUY / BEAR for SELL", direction != "—"),
        _c("1h trend", m.trend_1h, "==", "same as 4h", direction != "—"),
        _c("15m structure", m.structure_15m, "==", want_struct if direction != "—" else "HL/LH",
           (m.structure_15m == want_struct) if f.get("require_m15_structure", True) else True),
        _c("structural level within reach (ATR 1h)", f"{best[0]} {best[1]:.6g} ({best[2]:.2f} ATR)" if best else None,
           "in", f"[{lo_d}, {hi_d}]", best is not None),
        _le("extension from EMA20 1h (ATR)", m.extension_atr1h if m.extension_atr1h is None else abs(m.extension_atr1h),
            float(f.get("max_extension_atr1h", 2.5))),
        _ge("relative volume (15m)", m.rvol, float(f.get("min_rvol", 0.7))),
    ]
    passed = direction != "—" and all(c["passed"] for c in conds)
    if not best or not m.atr_15m:
        return FamilyResult("PULLBACK_LIMIT", direction, False, conds, "LIMIT", note="no structural level within reach")
    level = best[1]
    entry = level + sign * float(f.get("limit_offset_atr15m", 0.1)) * m.atr_15m
    stop = level - sign * float(f.get("stop_beyond_level_atr15m", 1.0)) * m.atr_15m
    return FamilyResult("PULLBACK_LIMIT", direction, passed, conds, "LIMIT", level, entry, stop, invalidation=stop,
                        note=f"LIMIT at the {best[0]} pullback")


def breakout_stop(f: dict, m: Metrics) -> FamilyResult:
    """A CLOSED 15m candle beyond the last confirmed 1h swing high (low) by ≥ buffer·ATR15m with the next
    closed 15m candle holding beyond it, on relative volume, with the aggressor side agreeing; the entry is a
    STOP above (below) the last three closed 5m candles — never far above a running candle — and the level
    itself is the invalidation."""
    buf_mult = float(f.get("break_buffer_atr15m", 0.25))
    buf = buf_mult * (m.atr_15m or 0.0)
    direction, sign, level, brk = "—", 0, None, None
    if m.price is not None and m.atr_15m and len(m.c15) >= 3:
        for d, s, lv in (("BUY", 1, m.swing_high_1h), ("SELL", -1, m.swing_low_1h)):
            if lv is None:
                continue
            c15 = m.c15
            for i in range(len(c15) - 2, max(len(c15) - 6, -1), -1):   # the break within the last 4 closed 15m candles, with a successor
                beyond = (c15[i].close >= lv + buf) if s > 0 else (c15[i].close <= lv - buf)
                prior_inside = all((c.close < lv) if s > 0 else (c.close > lv) for c in c15[max(0, i - 8):i])
                if beyond and prior_inside:
                    held = all((c.close >= lv) if s > 0 else (c.close <= lv) for c in c15[i + 1:])
                    if held and (m.trend_4h != (BEAR if s > 0 else BULL)):
                        direction, sign, level, brk = d, s, lv, i
                    break
            if direction != "—":
                break
    rvol_break = None
    if brk is not None:
        med = median_quote_volume(m.c15[:brk], int((f.get("rvol_baseline_candles_15m") or 96)))
        if med and m.c15[brk].quote_volume:
            rvol_break = round(m.c15[brk].quote_volume / med, 3)
    tbr = taker_buy_ratio(m.c15[brk:]) if brk is not None else None
    last3 = m.c5[-3:]
    conds = [
        _c("4h trend not against", m.trend_4h, "not", "BEAR for BUY / BULL for SELL", direction != "—"),
        _c("closed 15m break of the 1h swing with follow-through", f"{level:.6g} at 15m[{brk - len(m.c15)}]" if level is not None else None,
           "exists", f"close beyond by ≥ {buf_mult} ATR15m, next close holds", level is not None),
        _ge("relative volume of the break candle (15m)", rvol_break, float(f.get("min_rvol_break", 1.5))),
        _c("aggressor side since the break", tbr, ">= / <=", "0.5 (BUY) / 0.5 (SELL)",
           tbr is not None and ((tbr >= 0.5) if sign > 0 else (tbr <= 0.5) if sign < 0 else False)),
        _c("three closed 5m candles after the break", len(last3), ">=", 3, len(last3) >= 3),
    ]
    passed = direction != "—" and all(c["passed"] for c in conds)
    if direction == "—" or not last3 or not m.atr_15m:
        return FamilyResult("BREAKOUT_STOP", direction, False, conds, "STOP", note="no confirmed break")
    hi3, lo3 = max(c.high for c in last3), min(c.low for c in last3)
    entry = (hi3 if sign > 0 else lo3) + sign * float(f.get("stop_entry_buffer_atr15m", 0.05)) * m.atr_15m
    thrust_low = min(c.low for c in m.c15[brk:]) if sign > 0 else max(c.high for c in m.c15[brk:])
    stop = min(thrust_low, level - float(f.get("stop_beyond_level_atr15m", 0.25)) * m.atr_15m) if sign > 0 else \
        max(thrust_low, level + float(f.get("stop_beyond_level_atr15m", 0.25)) * m.atr_15m)
    return FamilyResult("BREAKOUT_STOP", direction, passed, conds, "STOP", level, entry, stop, invalidation=level,
                        note="STOP above/below the post-break consolidation")


def range_edge_limit(f: dict, m: Metrics) -> FamilyResult:
    """4h in a RANGE (EMA20≈EMA50, price inside the lookback range), the price at the range edge with a
    15m rejection candle → a LIMIT just inside the edge, stop beyond it, TP2 capped at the range midpoint."""
    direction, sign = "—", 0
    ranged = (m.ema20_4h is not None and m.ema50_4h is not None and m.atr_4h and
              abs(m.ema20_4h - m.ema50_4h) <= float(f.get("max_ema_gap_atr4h", 0.5)) * m.atr_4h)
    width_ok = (m.range_high_4h is not None and m.range_low_4h is not None and m.atr_1h and
                (m.range_high_4h - m.range_low_4h) >= float(f.get("min_range_width_atr1h", 4.0)) * m.atr_1h)
    edge = float(f.get("edge_band_atr1h", 0.5)) * (m.atr_1h or 0.0)
    rej = float(f.get("rejection_close_location_pct", 60))
    if m.price is not None and ranged and width_ok:
        if m.price <= m.range_low_4h + edge and (m.last15_close_loc or 0) >= rej:
            direction, sign = "BUY", 1
        elif m.price >= m.range_high_4h - edge and (m.last15_close_loc is not None and m.last15_close_loc <= 100 - rej):
            direction, sign = "SELL", -1
    conds = [
        _c("4h regime is a range (EMA20 ≈ EMA50)", round((m.ema20_4h - m.ema50_4h) / m.atr_4h, 3) if (ranged or (m.ema20_4h and m.ema50_4h and m.atr_4h)) else None,
           "<= abs", f.get("max_ema_gap_atr4h", 0.5), bool(ranged)),
        _c("range width (ATR 1h)", round((m.range_high_4h - m.range_low_4h) / m.atr_1h, 2) if (m.range_high_4h and m.range_low_4h and m.atr_1h) else None,
           ">=", f.get("min_range_width_atr1h", 4.0), bool(width_ok)),
        _c("price at the range edge", m.price, "within", f"{f.get('edge_band_atr1h', 0.5)} ATR1h of the edge", direction != "—"),
        _c("15m rejection candle close location %", round(m.last15_close_loc, 1) if m.last15_close_loc is not None else None,
           ">= / <=", f"{rej} (BUY) / {100 - rej} (SELL)", direction != "—"),
        _ge("relative volume (15m)", m.rvol, float(f.get("min_rvol", 0.8))),
    ]
    passed = direction != "—" and all(c["passed"] for c in conds)
    if direction == "—" or not m.atr_15m:
        return FamilyResult("RANGE_EDGE_LIMIT", direction, False, conds, "LIMIT", note="not at a range edge in a range")
    level = m.range_low_4h if sign > 0 else m.range_high_4h
    entry = level + sign * float(f.get("limit_offset_atr15m", 0.1)) * m.atr_15m
    stop = level - sign * float(f.get("stop_beyond_level_atr15m", 0.75)) * m.atr_15m
    mid = (m.range_high_4h + m.range_low_4h) / 2
    return FamilyResult("RANGE_EDGE_LIMIT", direction, passed, conds, "LIMIT", level, entry, stop, invalidation=stop, tp2_cap=mid,
                        note="LIMIT inside the range edge; TP2 capped at the midpoint")


EVALUATORS = {"PULLBACK_LIMIT": pullback_limit, "BREAKOUT_STOP": breakout_stop, "RANGE_EDGE_LIMIT": range_edge_limit}


def evaluate_all(cfg: dict, m: Metrics) -> list[FamilyResult]:
    out = []
    for name in FAMILIES:
        f = (cfg.get("families") or {}).get(name) or {}
        if not f.get("enabled", True):
            continue
        out.append(EVALUATORS[name](f, m))
    return out
