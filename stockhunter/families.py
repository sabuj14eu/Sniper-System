"""The four setup families — predefined, hard-capped, every condition
reported with the value it saw.

A family never decides anything; it returns PASS/FAIL per condition and
the two prices the level engine needs (trigger, structure). Thresholds
come from config/stock_hunter.yaml and are UNTESTED until the harness
says otherwise; nothing here knows or claims what works.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta

from stockhunter.clock import REGULAR, aware, slot_of, slots_of
from stockhunter.indicators import atr, default_cum_fraction, ema, highest, lowest, median_tr, true_range, vwap

FAMILIES = ("BREAKOUT_RVOL", "BREAKDOWN_RVOL", "GAP_CONTINUATION", "VOLATILITY_EXPANSION", "PULLBACK_RETEST")
LEVEL_FAMILIES = {"BREAKOUT_RVOL", "BREAKDOWN_RVOL", "GAP_CONTINUATION", "PULLBACK_RETEST"}   # families with a structural level
LIMIT_FAMILIES = {"PULLBACK_RETEST"}                                                          # entered by a LIMIT at the retest
BULL, BEAR, FLAT = "BULL", "BEAR", "FLAT"


@dataclass
class Metrics:
    symbol: str
    name: str
    tier: str
    price: float | None = None
    data_ts: datetime | None = None
    age_min: float | None = None
    freshness: str = "UNKNOWN"
    prev_close: float | None = None
    pct_change: float | None = None
    day_open: float | None = None
    day_high: float | None = None
    day_low: float | None = None
    day_volume: float | None = None
    dollar_volume_today: float | None = None
    avg_dollar_volume: float | None = None
    avg_daily_volume: float | None = None
    rvol: float | None = None
    rvol_basis: str = ""
    expected_cum_volume: float | None = None
    atr_5m: float | None = None
    atr_1d: float | None = None
    median_tr_5m: float | None = None
    day_range_atr: float | None = None
    ema20_1d: float | None = None
    ema50_1d: float | None = None
    trend_1d: str = ""
    vwap: float | None = None
    high_20d: float | None = None
    low_20d: float | None = None
    gap_pct: float | None = None
    first30_fill_pct: float | None = None
    first30_high: float | None = None
    first30_low: float | None = None
    confirmed_1h_buy: bool | None = None
    confirmed_1h_sell: bool | None = None
    # 5.182 — structure for the slower strategy
    pdh: float | None = None                 # previous session's regular high / low
    pdl: float | None = None
    orh: float | None = None                 # opening range (first 30 min) high / low
    orl: float | None = None
    h1_slope: str = ""                       # UP | DOWN | FLAT from 1-hour aggregates of 5m bars
    m15_structure: str = ""                  # HL (higher lows) | LH (lower highs) | MIXED from 15-minute aggregates
    slot: int | None = None
    bars_today: list = field(default_factory=list)
    n_daily: int = 0
    notes: list = field(default_factory=list)

    def as_dict(self) -> dict:
        out = {k: v for k, v in self.__dict__.items() if k not in ("bars_today",)}
        out["data_ts"] = self.data_ts.isoformat() if self.data_ts else None
        out["bars_today_n"] = len(self.bars_today)
        return out


def compute_metrics(symbol: str, name: str, tier: str, daily_bars: list, today_bars: list, prev_day_bars: list,
                    snapshot, profile: dict | None, cfg: dict, now: datetime, delay_min: int,
                    session_date, lookback_days: int = 20) -> Metrics:
    m = Metrics(symbol=symbol, name=name, tier=tier)
    fcfg = cfg.get("freshness") or {}
    grace = float(fcfg.get("bar_grace_min", 3))
    now = aware(now)
    m.n_daily = len(daily_bars)
    if today_bars:
        last = today_bars[-1]
        m.price = last.close
        m.data_ts = aware(last.ts) + timedelta(minutes=5)
        m.age_min = round((now - m.data_ts).total_seconds() / 60, 1)
        m.freshness = "LIVE" if m.age_min <= delay_min + 5 + grace else "STALE"
        m.day_open = today_bars[0].open
        m.day_high = max(b.high for b in today_bars)
        m.day_low = min(b.low for b in today_bars)
        m.day_volume = sum(b.volume for b in today_bars)
        m.vwap = vwap(today_bars)
        m.slot = slot_of(last.ts, session_date) if tier == REGULAR else None
    else:
        m.freshness = "UNKNOWN"
        m.notes.append("no closed bars today in this tier")
    m.bars_today = today_bars
    if daily_bars:
        m.prev_close = daily_bars[-1].close
        closes = [b.close for b in daily_bars]
        m.ema20_1d = ema(closes, 20)
        m.ema50_1d = ema(closes, 50)
        if m.ema20_1d is not None and m.ema50_1d is not None:
            m.trend_1d = BULL if m.ema20_1d > m.ema50_1d else BEAR if m.ema20_1d < m.ema50_1d else FLAT
        m.atr_1d = atr(daily_bars, 14)
        m.high_20d = highest(daily_bars, lookback_days, "high")
        m.low_20d = lowest(daily_bars, lookback_days, "low")
        n = min(20, len(daily_bars))
        m.avg_daily_volume = sum(b.volume for b in daily_bars[-n:]) / n
        m.avg_dollar_volume = sum(b.close * b.volume for b in daily_bars[-n:]) / n
    elif snapshot is not None and snapshot.prev_close:
        m.prev_close = snapshot.prev_close
    if m.price is not None and m.prev_close:
        m.pct_change = round((m.price - m.prev_close) / m.prev_close * 100, 3)
        m.dollar_volume_today = (m.day_volume or 0) * m.price
    if m.day_open is not None and m.prev_close:
        m.gap_pct = round((m.day_open - m.prev_close) / m.prev_close * 100, 3)
    if m.day_high is not None and m.atr_1d:
        m.day_range_atr = round((m.day_high - m.day_low) / m.atr_1d, 3)
    # 5m ATR seeded by the previous session so the first bars of the day have one.
    seq = list(prev_day_bars) + list(today_bars)
    m.atr_5m = atr(seq, 14)
    m.median_tr_5m = median_tr(seq[-80:]) if len(seq) >= 2 else None
    # Time-of-day relative volume.
    if m.day_volume is not None:
        if tier == REGULAR and m.slot is not None:
            if profile and m.slot in profile and profile[m.slot] > 0:
                m.expected_cum_volume = profile[m.slot]
                m.rvol_basis = "20d-profile"
            elif m.avg_daily_volume:
                m.expected_cum_volume = m.avg_daily_volume * default_cum_fraction(m.slot, slots_of(session_date))
                m.rvol_basis = "default-curve"
        elif m.avg_daily_volume:
            m.expected_cum_volume = m.avg_daily_volume
            m.rvol_basis = "ext-hours/20d-avg-daily"   # ≤ 24 chars: ShCandidate.rvol_basis is String(24) (5.173)
        if m.expected_cum_volume:
            m.rvol = round(m.day_volume / m.expected_cum_volume, 3)
    # Gap fill over the first 30 minutes (6 bars).
    if m.gap_pct is not None and len(today_bars) >= 6 and m.prev_close:
        first = today_bars[:6]
        m.first30_high = max(b.high for b in first)
        m.first30_low = min(b.low for b in first)
        gap = m.day_open - m.prev_close
        if gap > 0:
            m.first30_fill_pct = round(max(0.0, (m.day_open - m.first30_low) / gap) * 100, 1)
        elif gap < 0:
            m.first30_fill_pct = round(max(0.0, (m.first30_high - m.day_open) / -gap) * 100, 1)
    # Higher-timeframe confirmation: the last complete hour of bars.
    if len(today_bars) >= 12:
        hour = today_bars[-12:]
        m.confirmed_1h_buy = hour[-1].close > hour[0].open
        m.confirmed_1h_sell = hour[-1].close < hour[0].open
    # 5.182 — structure levels and the two coarser timeframes, from closed 5m bars only
    if prev_day_bars:
        m.pdh = max(b.high for b in prev_day_bars)
        m.pdl = min(b.low for b in prev_day_bars)
    if len(today_bars) >= 6:
        m.orh = max(b.high for b in today_bars[:6])
        m.orl = min(b.low for b in today_bars[:6])
    h1 = aggregate(list(prev_day_bars) + list(today_bars), 12)
    if len(h1) >= 3:
        m.h1_slope = "UP" if h1[-1]["close"] > h1[-3]["close"] else "DOWN" if h1[-1]["close"] < h1[-3]["close"] else "FLAT"
    m15 = aggregate(list(today_bars), 3)
    if len(m15) >= 3:
        a, b, c = m15[-3], m15[-2], m15[-1]
        hl = c["low"] > b["low"] > a["low"]
        lh = c["high"] < b["high"] < a["high"]
        m.m15_structure = "HL" if hl and not lh else "LH" if lh and not hl else "MIXED"
    return m


def aggregate(bars: list, n: int) -> list[dict]:
    """Consecutive groups of n closed 5m bars → OHLC dicts (a partial last group is dropped)."""
    out = []
    for i in range(0, len(bars) - n + 1, n):
        g = bars[i:i + n]
        out.append({"open": g[0].open, "high": max(b.high for b in g), "low": min(b.low for b in g), "close": g[-1].close,
                    "ts": g[0].ts})
    return out


def breakout_bars(bars: list, level: float, direction: str, buffer: float) -> tuple[int | None, bool]:
    """(index of the first CLOSED bar whose close is beyond `level` by ≥ buffer, whether the NEXT closed bar held
    beyond the level) — the closed-candle confirmation and the follow-through of gate C. Wick-only is not a break."""
    for i, b in enumerate(bars):
        beyond = (b.close >= level + buffer) if direction == "BUY" else (b.close <= level - buffer)
        if beyond:
            held = False
            if i + 1 < len(bars):
                nb = bars[i + 1]
                held = (nb.close >= level) if direction == "BUY" else (nb.close <= level)
            return i, held
    return None, False


@dataclass
class FamilyResult:
    family: str
    direction: str
    passed: bool
    conditions: list
    trigger_level: float | None = None
    structure_level: float | None = None
    note: str = ""

    def as_dict(self) -> dict:
        return {"family": self.family, "direction": self.direction, "passed": self.passed,
                "conditions": self.conditions, "trigger_level": self.trigger_level,
                "structure_level": self.structure_level, "note": self.note}


def _c(name: str, value, op: str, threshold, passed: bool) -> dict:
    return {"name": name, "value": value, "op": op, "threshold": threshold, "passed": bool(passed)}


def _ge(name, value, threshold):
    return _c(name, value, ">=", threshold, value is not None and value >= threshold)


def _le(name, value, threshold):
    return _c(name, value, "<=", threshold, value is not None and value <= threshold)


def _gt(name, value, threshold):
    return _c(name, value, ">", threshold, value is not None and threshold is not None and value > threshold)


def _lt(name, value, threshold):
    return _c(name, value, "<", threshold, value is not None and threshold is not None and value < threshold)


def _structure_low(m: Metrics) -> float | None:
    """The low of the breakout thrust (last three closed bars)."""
    bars = m.bars_today[-3:]
    return min(b.low for b in bars) if bars else m.day_low


def _structure_high(m: Metrics) -> float | None:
    bars = m.bars_today[-3:]
    return max(b.high for b in bars) if bars else m.day_high


def breakout(f: dict, m: Metrics) -> FamilyResult:
    conds = [
        _gt("close above prior 20d high", m.price, m.high_20d),
        _ge("rvol (time-adjusted)", m.rvol, float(f.get("min_rvol", 2.0))),
        _ge("pct change", m.pct_change, float(f.get("min_pct_change", 3.0))),
        _ge("day range / ATR(1d)", m.day_range_atr, float(f.get("min_day_range_atr", 1.0))),
    ]
    if f.get("require_above_vwap", True):
        conds.append(_gt("close above session VWAP", m.price, m.vwap))
    if f.get("require_trend"):
        conds.append(_c("daily trend EMA20 vs EMA50", m.trend_1d, "==", f["require_trend"], m.trend_1d == f["require_trend"]))
    return FamilyResult("BREAKOUT_RVOL", "BUY", all(c["passed"] for c in conds), conds, m.high_20d, _structure_low(m))


def breakdown(f: dict, m: Metrics) -> FamilyResult:
    conds = [
        _lt("close below prior 20d low", m.price, m.low_20d),
        _ge("rvol (time-adjusted)", m.rvol, float(f.get("min_rvol", 2.0))),
        _le("pct change", m.pct_change, -float(f.get("min_pct_change", 3.0))),
        _ge("day range / ATR(1d)", m.day_range_atr, float(f.get("min_day_range_atr", 1.0))),
    ]
    if f.get("require_below_vwap", True):
        conds.append(_lt("close below session VWAP", m.price, m.vwap))
    if f.get("require_trend"):
        conds.append(_c("daily trend EMA20 vs EMA50", m.trend_1d, "==", f["require_trend"], m.trend_1d == f["require_trend"]))
    return FamilyResult("BREAKDOWN_RVOL", "SELL", all(c["passed"] for c in conds), conds, m.low_20d, _structure_high(m))


def gap_continuation(f: dict, m: Metrics) -> FamilyResult:
    min_gap = float(f.get("min_gap_pct", 4.0))
    direction = "BUY" if (m.gap_pct is not None and m.gap_pct >= min_gap) else \
        "SELL" if (m.gap_pct is not None and m.gap_pct <= -min_gap) else "—"
    conds = [_c("abs gap pct", m.gap_pct, ">=", min_gap, direction != "—"),
             _le("first-30-min fill of the gap, pct", m.first30_fill_pct, float(f.get("max_fill_pct", 50))),
             _ge("rvol (time-adjusted)", m.rvol, float(f.get("min_rvol", 3.0)))]
    if f.get("require_gap_side_of_vwap", True):
        if direction == "SELL":
            conds.append(_lt("close below session VWAP", m.price, m.vwap))
        else:
            conds.append(_gt("close above session VWAP", m.price, m.vwap))
    if direction == "SELL":
        trig, struct = m.first30_low, m.vwap if (m.vwap and m.first30_low and m.vwap > m.first30_low) else m.first30_high
    else:
        trig, struct = m.first30_high, m.vwap if (m.vwap and m.first30_high and m.vwap < m.first30_high) else m.first30_low
    return FamilyResult("GAP_CONTINUATION", direction, direction != "—" and all(c["passed"] for c in conds), conds, trig, struct)


def volatility_expansion(f: dict, m: Metrics) -> FamilyResult:
    last = m.bars_today[-1] if m.bars_today else None
    prev = m.bars_today[-2] if len(m.bars_today) > 1 else None
    tr = true_range(last, prev) if last else None
    mult = (tr / m.median_tr_5m) if (tr is not None and m.median_tr_5m) else None
    rng = (last.high - last.low) if last else None
    loc = ((last.close - last.low) / rng * 100) if (last and rng) else None
    pct = float(f.get("close_location_pct", 25))
    direction = "BUY" if (loc is not None and loc >= 100 - pct) else "SELL" if (loc is not None and loc <= pct) else "—"
    conds = [_ge("last bar true range / median 5m TR", round(mult, 3) if mult is not None else None, float(f.get("min_tr_multiple", 2.0))),
             _c("close location in bar, pct", round(loc, 1) if loc is not None else None,
                "top/bottom", pct, direction != "—"),
             _ge("rvol (time-adjusted)", m.rvol, float(f.get("min_rvol", 2.5)))]
    if f.get("trend_not_against", True):
        against = (direction == "BUY" and m.trend_1d == BEAR) or (direction == "SELL" and m.trend_1d == BULL)
        conds.append(_c("daily trend not against", m.trend_1d, "not against", direction, not against))
    if last is None:
        return FamilyResult("VOLATILITY_EXPANSION", "—", False, conds, None, None, "no bars")
    trig = last.high if direction == "BUY" else last.low
    struct = last.low if direction == "BUY" else last.high
    return FamilyResult("VOLATILITY_EXPANSION", direction, direction != "—" and all(c["passed"] for c in conds), conds, trig, struct)


def pullback_retest(f: dict, m: Metrics) -> FamilyResult:
    """5.182 — the slower strategy (Shyam, 30 min – 2 h): daily trend · 1-hour slope · 15-minute structure · a
    CLOSED 5m break of a structural level with follow-through · relative volume; the entry is a LIMIT at the
    retest of the level, so the price must still be beyond the level, within reach. One large candle alone
    never qualifies: the break needs the next bar to hold."""
    buf_mult = float(f.get("breakout_buffer_atr5m", 0.25))
    buf = buf_mult * (m.atr_5m or 0.0)
    cands_buy = [("PDH", m.pdh), ("ORH", m.orh), ("20D_HIGH", m.high_20d)]
    cands_sell = [("PDL", m.pdl), ("ORL", m.orl), ("20D_LOW", m.low_20d)]
    best = None
    direction = "—"
    if m.price is not None and m.trend_1d == BULL and m.h1_slope == "UP":
        direction = "BUY"
        for name, lv in cands_buy:
            if lv is None or m.price <= lv:
                continue
            i, held = breakout_bars(m.bars_today, lv, "BUY", buf)
            if i is not None and held and (best is None or lv > best[1]):
                best = (name, lv, i, held)
    elif m.price is not None and m.trend_1d == BEAR and m.h1_slope == "DOWN":
        direction = "SELL"
        for name, lv in cands_sell:
            if lv is None or m.price >= lv:
                continue
            i, held = breakout_bars(m.bars_today, lv, "SELL", buf)
            if i is not None and held and (best is None or lv < best[1]):
                best = (name, lv, i, held)
    level = best[1] if best else None
    dist_atr = (abs(m.price - level) / m.atr_1d) if (best and m.atr_1d) else None
    want_struct = "HL" if direction == "BUY" else "LH"
    conds = [
        _c("daily trend", m.trend_1d, "==", "BULL for BUY / BEAR for SELL", direction != "—"),
        _c("1h slope", m.h1_slope, "==", "UP for BUY / DOWN for SELL", direction != "—"),
        _c("closed 5m break of a level with follow-through", f"{best[0]} {best[1]:.2f}" if best else None, "exists",
           f"close beyond by ≥ {buf_mult} ATR5m, next close holds", best is not None),
        _c("15m structure", m.m15_structure, "==", want_struct if direction != "—" else "HL/LH",
           (m.m15_structure == want_struct) if f.get("require_m15_structure", True) else True),
        _le("price distance from the level, daily ATR", round(dist_atr, 3) if dist_atr is not None else None,
            float(f.get("max_limit_distance_atr1d", 0.5))),
        _ge("rvol (time-adjusted)", m.rvol, float(f.get("min_rvol", 1.5))),
    ]
    passed = direction != "—" and all(c["passed"] for c in conds)
    return FamilyResult("PULLBACK_RETEST", direction, passed, conds, level, level,
                        note=f"LIMIT at the retest of {best[0]}" if best else "no confirmed break of PDH/ORH/20d (or PDL/ORL/20d)")


EVALUATORS = {"BREAKOUT_RVOL": breakout, "BREAKDOWN_RVOL": breakdown,
              "GAP_CONTINUATION": gap_continuation, "VOLATILITY_EXPANSION": volatility_expansion,
              "PULLBACK_RETEST": pullback_retest}


def evaluate_all(cfg: dict, m: Metrics) -> list[FamilyResult]:
    out = []
    for name in FAMILIES:
        f = (cfg.get("families") or {}).get(name) or {}
        if not f.get("enabled", True):
            continue
        out.append(EVALUATORS[name](f, m))
    return out
