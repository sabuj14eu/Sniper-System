"""🧭 MARKET OUTLOOK (v5.209, phase S1 of docs/MARKET_SCENARIOS_SPEC_2026-11-20.md) — three questions, answered
from closed DAILY candles and nothing else:

    1. Where has price been heading?            the daily structure, measured (structure-v1)
    2. At which level does it get interesting?   the nearest measured levels above and below, in daily ATRs
    3. What would prove this reading wrong?      the daily close that breaks the structure it was read from

Shyam, 2026-11-20: "One thing I want SignalMesh to become particularly good at is answering three questions."

WHAT THIS IS NOT, and why the first question says "has been" and not "will be". This platform tested whether
price patterns predict the next move on its own candles — two models, 1h and daily — and closed it: no robust
edge (OPEN_ITEMS 2026-11-19). And `intel._system_monthly` already refuses to turn "timeframes agree" into a
direction word, because agreement between indicators is not evidence about an outcome until the two have been
measured together. So this module MEASURES a state and names the levels that would continue it or break it —
a scenario, in the Outlook model's own sense: a level, a side, and what crossing it would mean. It prints no
probability and no confidence word.

NO NEW RULE. Structure is `structure.classify`, ATR is `scanner.atr`, both unchanged; the levels are highs and
lows of closed daily bars, each named with its date. A series that carries two daily bars on one date (US100,
2026-11-20: two clocks under one name) is WITHHELD — a reading from a corrupted series would be worse than none.

Read-only: no write, no table. Nothing here imports `trend_context` (the law: context reaches a page through
its router) and nothing that can reach an executor, a gate or a lane reads this.
"""
from __future__ import annotations

from datetime import datetime, timedelta

RULE = "market-scenarios-v1"
TF = "1d"
FETCH_BARS = 260              # about a year of daily bars
MIN_BARS = 60                 # the desk's own floor before a structure read is trusted
STALE_DAYS = 4                # newest closed daily bar older than this on the market clock → STALE
RANGES = (20, 60)             # closed-bar ranges named as levels
UP, DOWN, NO_TREND, UNKNOWN = "UP", "DOWN", "NO CLEAR TREND", "UNKNOWN"

AUTHORITY = ("a description of closed daily bars and the levels on them — scenarios, not a forecast. "
             "Information only: no engine, lane, gate, v7 or brain reads it")


BROKER_DAY_SHIFT_H = 3        # the broker's midnight is 21:00 UTC (summer) or 22:00 UTC (winter): +3 h lands both on the
                              # trading day they open, so a bar is named by the day it trades, not the evening before


class _Bar:
    __slots__ = ("ts", "high", "low", "close", "day")

    def __init__(self, ts, high, low, close):
        self.ts, self.high, self.low, self.close = ts, high, low, close
        self.day = (ts + timedelta(hours=BROKER_DAY_SHIFT_H)).date()


def _levels(rows, st: dict) -> list[dict]:
    """Every named level, from closed daily bars only: {name, value, date}."""
    out = []

    def add(name, value, bar):
        out.append({"name": name, "value": float(value), "date": bar.day})

    last = rows[-1]
    add("prior day high", last.high, last)
    add("prior day low", last.low, last)
    # the last COMPLETED week before the newest bar's own week
    wk = lambda b: b.day.isocalendar()[:2]
    this_week = wk(last)
    prev = [b for b in rows if wk(b) != this_week]
    if prev:
        pw = wk(prev[-1])
        week = [b for b in prev if wk(b) == pw]
        hi, lo = max(week, key=lambda b: b.high), min(week, key=lambda b: b.low)
        add("prior week high", hi.high, hi)
        add("prior week low", lo.low, lo)
    for n in RANGES:
        if len(rows) >= n:
            window = rows[-n:]
            hi, lo = max(window, key=lambda b: b.high), min(window, key=lambda b: b.low)
            add(f"{n}-day high", hi.high, hi)
            add(f"{n}-day low", lo.low, lo)
    # the classifier's own confirmed swings — values from structure-v1, dated by the bar that made them
    for kind, vals, attr in (("swing high", st.get("swing_highs") or [], "high"), ("swing low", st.get("swing_lows") or [], "low")):
        for k, v in enumerate(reversed(vals)):
            bar = next((b for b in reversed(rows) if float(getattr(b, attr)) == float(v)), None)
            if bar is not None:
                add(f"{'last' if k == 0 else 'previous'} daily {kind}", v, bar)
    return out


def _nearest(levels: list[dict], close: float, atr: float | None) -> tuple[list[dict], list[dict]]:
    """Levels above and below the close, nearest first, same-price names merged, with distance."""
    def pack(side):
        merged: dict[float, dict] = {}
        for lv in side:
            m = merged.setdefault(lv["value"], {"value": lv["value"], "names": [], "date": lv["date"]})
            if lv["name"] not in m["names"]:
                m["names"].append(lv["name"])
        res = []
        for v, m in merged.items():
            res.append({**m, "name": " · ".join(m["names"]), "dist": abs(v - close),
                        "dist_pct": abs(v - close) / close * 100 if close else None,
                        "dist_atr": abs(v - close) / atr if atr else None})
        return res
    above = sorted(pack([l for l in levels if l["value"] > close]), key=lambda l: l["value"])
    below = sorted(pack([l for l in levels if l["value"] < close]), key=lambda l: -l["value"])
    return above, below


def daily_read(db, symbol: str, now: datetime) -> dict:
    """The three answers for one symbol. Every key exists in every state."""
    from app.models.trading import Candle
    from app.services import structure as S
    from app.services.market_time import aware, closed_only, market_reference_time
    from app.services.scanner import atr as _atr
    from app.services.series_identity import split as _id_split

    base = {"rule": RULE, "symbol": symbol, "tf": TF, "as_of": now, "state": UNKNOWN, "reason": "",
            "structure": S.UNKNOWN, "structure_rule": S.RULE, "bars": 0, "bar_ts": None, "bar_day": None,
            "bar_age_days": None,
            "close": None, "atr": None, "above": [], "below": [], "heading": None, "interesting": [], "wrong": None,
            "series_fault": ""}
    rows = (db.query(Candle).filter(Candle.symbol == symbol, Candle.tf == TF)
            .order_by(Candle.ts.desc()).limit(FETCH_BARS + 2).all())
    rows = closed_only(list(reversed(rows)), TF, now)
    # plain copies with a timezone-aware ts: the ORM rows themselves are never touched (this module writes nothing)
    rows = [_Bar(aware(b.ts), float(b.high), float(b.low), float(b.close)) for b in _id_split(symbol, rows)["kept"]]
    base["bars"] = len(rows)
    if len(rows) < MIN_BARS:
        return {**base, "reason": f"only {len(rows)} closed daily bars stored — {MIN_BARS} needed before a daily "
                                  f"structure is trustworthy"}
    last = rows[-1]
    age_days = (market_reference_time(symbol, now) - (last.ts + timedelta(days=1))).total_seconds() / 86400
    base.update({"bar_ts": last.ts, "bar_day": last.day, "bar_age_days": round(age_days, 1), "close": float(last.close)})
    # by the broker's day: a bar stamped an hour early or late, or with no offset at all, lands on a day that
    # already has its bar (the three wrong stamps found on US100, 2026-11-20)
    dates = [b.day for b in rows]
    twins = len(dates) - len(set(dates))
    if twins:
        return {**base, "series_fault": f"{twins} date(s) carry TWO daily bars in the last {len(rows)} — two series "
                                        f"under one name",
                "reason": "the daily series is not one clean series; a structure read from it would be wrong, so it "
                          "is withheld until the series is repaired"}
    if age_days > STALE_DAYS:
        return {**base, "reason": f"the newest closed daily bar is {age_days:.1f} days old on the market clock "
                                  f"(limit {STALE_DAYS}) — STALE, so no state is read from it"}
    st = S.classify(rows)
    atr = _atr(rows)
    above, below = _nearest(_levels(rows, st), float(last.close), atr)
    state = {S.HH_HL: UP, S.LH_LL: DOWN, S.MIXED: NO_TREND}.get(st["state"], UNKNOWN)
    out = {**base, "state": state, "structure": st["state"], "atr": atr, "above": above, "below": below,
           "swing_highs": st.get("swing_highs") or [], "swing_lows": st.get("swing_lows") or [],
           "reason": st.get("reason", "")}
    out["heading"], out["interesting"], out["wrong"] = _answers(out)
    return out


def _answers(r: dict) -> tuple[dict, list[dict], dict | None]:
    """The three answers in words, each built only from numbers already on `r`."""
    state, above, below = r["state"], r["above"], r["below"]
    sh, sl = r.get("swing_highs") or [], r.get("swing_lows") or []
    if state == DOWN:
        heading = {"word": "DOWN so far", "why": "lower highs and lower lows on the daily chart: the last two confirmed "
                                                   "swing highs fell and the last two swing lows fell"}
    elif state == UP:
        heading = {"word": "UP so far", "why": "higher highs and higher lows on the daily chart: the last two confirmed "
                                                 "swing highs rose and the last two swing lows rose"}
    elif state == NO_TREND:
        heading = {"word": "NO CLEAR TREND", "why": "the last two daily swing highs and swing lows disagree — measured, "
                                                      "and it is not a direction"}
    else:
        heading = {"word": UNKNOWN, "why": r.get("reason") or "not enough confirmed daily swings"}
    interesting = []
    r1, r2 = (above + [None, None])[:2]
    s1, s2 = (below + [None, None])[:2]
    if state == DOWN:
        if r1:
            interesting.append({"kind": "WITH THE TREND", "level": r1, "then": r2,
                                "text": "a rally up into this resistance is where a seller of rallies looks"})
        if s1:
            interesting.append({"kind": "CONTINUATION", "level": s1, "then": s2,
                                "text": "a daily close below this support continues the structure" +
                                        ("; the next level under it is named beside it" if s2 else "")})
    elif state == UP:
        if s1:
            interesting.append({"kind": "WITH THE TREND", "level": s1, "then": s2,
                                "text": "a dip down into this support is where a buyer of dips looks"})
        if r1:
            interesting.append({"kind": "CONTINUATION", "level": r1, "then": r2,
                                "text": "a daily close above this resistance continues the structure" +
                                        ("; the next level over it is named beside it" if r2 else "")})
    else:
        if r1:
            interesting.append({"kind": "NEAREST ABOVE", "level": r1, "then": r2, "text": "the nearest measured level over price"})
        if s1:
            interesting.append({"kind": "NEAREST BELOW", "level": s1, "then": s2, "text": "the nearest measured level under price"})
    wrong = None
    if state == DOWN and sh:
        wrong = {"side": "above", "value": float(sh[-1]),
                 "text": "a daily CLOSE above the last confirmed swing high: the lower-highs structure this reading "
                         "rests on would be broken"}
    elif state == UP and sl:
        wrong = {"side": "below", "value": float(sl[-1]),
                 "text": "a daily CLOSE below the last confirmed swing low: the higher-lows structure this reading "
                         "rests on would be broken"}
    if wrong is not None:
        c, a = r["close"], r["atr"]
        wrong["dist_pct"] = abs(wrong["value"] - c) / c * 100 if c else None
        wrong["dist_atr"] = abs(wrong["value"] - c) / a if a else None
    return heading, interesting, wrong


def overview(db, symbols: list[str], now: datetime) -> list[dict]:
    """One line per symbol for the table at the top of the page."""
    out = []
    for s in symbols:
        r = daily_read(db, s, now)
        out.append({"symbol": s, "state": r["state"], "structure": r["structure"], "close": r["close"],
                    "bar_ts": r["bar_ts"], "bar_day": r["bar_day"], "reason": r["series_fault"] or (r["reason"] if r["state"] == UNKNOWN else ""),
                    "above": r["above"][0] if r["above"] else None, "below": r["below"][0] if r["below"] else None,
                    "wrong": r["wrong"]})
    return out
