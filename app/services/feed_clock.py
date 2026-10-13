"""⏱ THE FEED CLOCK (feed-clock-v1, v5.135) — a symbol's trading week is
LEARNED from its own closed bars, never assumed from a calendar.

WHY THIS EXISTS. On 2026-10-13 at 22:35 UTC the engineering board read
`candle_freshness 🟡 slow: DXY 123m` and opened INC-0046 "candle feed
slow". Nothing was slow: the dollar-index CFD pauses every weekday from
~21:00 to 00:00 UTC (the ICE futures maintenance break), so its newest
15m bar was exactly where a correct feed leaves it. The check measured
the silence against `market_reference_time`, which knows ONE closure — the
FX weekend — and nothing about a symbol's own daily break. A board whose
yellow is the market's timetable teaches the reader to skim yellow, and
the next yellow is the real one.

The fix is not a hand-written table of broker hours (a scalar that lies
twice a year on DST and once per broker change). It is the two-witness
rule applied to time: the symbol's OWN bars over the last 28 days are the
witnesses. An hour-of-week slot in which the symbol printed no 15m bar in
at least two full weeks of stored history is a SCHEDULED BREAK (the daily
pause, the weekend, Saturday for FX); every other slot is OPEN. Silence is
then aged over OPEN minutes only. The same arithmetic learns the FX
weekend without being told it, learns crypto's 24/7 week as "no break",
and follows a broker that moves its hours within four weeks.

WHAT IT MUST NEVER DO — infer from silence that nothing was due (the
feed_diag law, test_screen_honesty_516). Guarded by construction:
- a clock is VALID only when the lookback holds bars on >= MIN_HISTORY_DAYS
  distinct UTC days. A feed dead for the whole lookback learns nothing
  and falls back to the calendar clock — a dead feed cannot excuse itself
  by staying dead;
- a slot is CLOSED only when it is silent in EVERY week of the lookback
  that holds data. One quiet Tuesday evening is a silence, not a break;
- a feed that dies mid-lookback still carries open slots from the weeks it
  was alive, so its open-minute age grows at wall-clock speed and crosses
  the dead threshold exactly as before.
Every verdict names which clock judged it (`learned` / `calendar`), per
the Freshness Law: source → timestamp → freshness → authority.

NOT A GATE ON ANYTHING TRADING. Nothing here reads a signal or a level.
"""
from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

RULE = "feed-clock-v1"
LOOKBACK_DAYS = 28         # four weeks: every slot seen four times when alive
MIN_HISTORY_DAYS = 14      # two witnesses: two weeks of bars before a break is believed
LEARN_TF = "15m"           # the engineering check's own timeframe
_TTL_S = 6 * 3600          # a trading week does not change inside a shift
_CACHE: dict[str, tuple[float, dict]] = {}


def _aware(ts: datetime) -> datetime:
    return ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)


def slot_of(ts: datetime) -> int:
    """Hour-of-week, Monday 00:00 UTC = 0 … Sunday 23:00 UTC = 167."""
    ts = _aware(ts).astimezone(timezone.utc)
    return ts.weekday() * 24 + ts.hour


def learn_from(timestamps, now: datetime, symbol: str = "") -> dict:
    """Pure: the clock a list of bar timestamps teaches. Same keys on
    every branch; `valid` False means "use the calendar, say so"."""
    now = _aware(now)
    since = now - timedelta(days=LOOKBACK_DAYS)
    seen: dict[int, set] = {}        # slot -> set of ISO week keys it was seen in
    days: set = set()
    weeks: set = set()
    for ts in timestamps:
        ts = _aware(ts)
        if ts < since or ts > now:
            continue
        iso = ts.isocalendar()
        wk = (iso[0], iso[1])
        weeks.add(wk)
        days.add(ts.date())
        seen.setdefault(slot_of(ts), set()).add(wk)
    base = {"rule": RULE, "symbol": symbol, "days": len(days), "weeks": len(weeks),
            "lookback_days": LOOKBACK_DAYS, "learned_at": now}
    if len(days) < MIN_HISTORY_DAYS:
        return {**base, "valid": False, "open_slots": frozenset(), "closed_slots": frozenset(),
                "source": "calendar",
                "note": (f"only {len(days)} day(s) with bars in the last {LOOKBACK_DAYS} — "
                         f"fewer than the {MIN_HISTORY_DAYS} needed to believe a break; "
                         "judged on the calendar clock")}
    open_slots = frozenset(seen)
    closed = frozenset(s for s in range(168) if s not in seen)
    return {**base, "valid": True, "open_slots": open_slots, "closed_slots": closed,
            "source": "learned",
            "note": (f"learned from {len(days)} day(s) of {LEARN_TF} bars: "
                     f"{len(closed)} of 168 hour-of-week slots are a scheduled break")}


def learn(db: Session, symbol: str, now: datetime | None = None) -> dict:
    """The clock for one symbol, cached per process for _TTL_S. One read of
    bar timestamps per symbol per six hours — never a per-request scan."""
    from app.models.trading import Candle

    now = _aware(now) if now else datetime.now(timezone.utc)
    hit = _CACHE.get(symbol)
    if hit and hit[0] + _TTL_S > time.monotonic():
        return hit[1]
    since = now - timedelta(days=LOOKBACK_DAYS)
    rows = (db.query(Candle.ts)
            .filter(Candle.symbol == symbol, Candle.tf == LEARN_TF, Candle.ts >= since)
            .all())
    clock = learn_from([r[0] for r in rows], now, symbol)
    _CACHE[symbol] = (time.monotonic(), clock)
    return clock


def forget(symbol: str | None = None) -> None:
    """Tests, and a reader who knows the broker changed its hours."""
    if symbol is None:
        _CACHE.clear()
    else:
        _CACHE.pop(symbol, None)


def open_minutes_between(a: datetime, b: datetime, open_slots, cap: int | None = None) -> int:
    """Minutes of OPEN time in [a, b): walked hour by hour on the UTC
    clock, so a break of any shape is excluded exactly. `cap` stops the
    walk once the answer is already beyond every threshold that reads it."""
    a, b = _aware(a), _aware(b)
    if b <= a:
        return 0
    total = 0
    cur = a
    while cur < b:
        nxt = (cur + timedelta(hours=1)).replace(minute=0, second=0, microsecond=0)
        if nxt > b:
            nxt = b
        if slot_of(cur) in open_slots:
            total += int((nxt - cur).total_seconds() // 60)
            if cap is not None and total > cap:
                return total
        cur = nxt
    return total


def open_age_minutes(db: Session, symbol: str, newest: datetime,
                     now: datetime | None = None, cap: int | None = None) -> tuple[float, str]:
    """How long has this feed been silent while its market was OPEN?
    Returns (minutes, clock) where clock is `learned` or `calendar`. On the
    calendar branch the number is the old `market_reference_time` age, so
    a symbol without enough history is judged exactly as before."""
    from app.services.market_time import market_reference_time

    now = _aware(now) if now else datetime.now(timezone.utc)
    newest = _aware(newest)
    clock = learn(db, symbol, now)
    if not clock["valid"]:
        ref = market_reference_time(symbol, now)
        return max(0.0, (ref - newest).total_seconds() / 60), "calendar"
    return float(open_minutes_between(newest, now, clock["open_slots"], cap=cap)), "learned"
