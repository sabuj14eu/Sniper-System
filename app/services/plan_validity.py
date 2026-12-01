"""Is a confirmed brain plan still standing? (v5.240, audit SE-01)

WHY THIS EXISTS. `planner.build_plan` showed an approved signal as READY
for its whole 12 h life and never looked at price again: a plan whose
stop had already traded was still "the only executable plan", on the
pages and on Telegram. Its order type was re-derived from the newest
close on every render, so one setup read BUY LIMIT, then BUY STOP, then
BUY LIMIT, and `live_opps._through` — which compares that same close
with that same freshly derived type — could never fire.

Two facts, both read from stored CLOSED 15m bars only:

  ORDER TYPE   decided ONCE, from the plan's own birth: the entry against
               the close of the last bar that had closed when the plan was
               made (the very bar the old code read on the first render).
               It never changes afterwards. No such bar → the type is not
               named ("BUY (pending)") rather than guessed from a later
               price.

  STOP         INTACT / INVALIDATED / UNKNOWN over every closed bar from
               the bar the plan was made in to the newest closed one.
               INVALIDATED = a bar's range reached the stop (BUY: low ≤ SL,
               SELL: high ≥ SL). UNKNOWN = the stored series does not
               cover the window (nothing stored, or a hole) — Freshness
               Law: missing candles never keep a plan READY.

A touch is a wick, not a close: the planner cannot know whether the entry
filled, and a stop that has traded ends the setup either way (filled →
stopped out; not filled → price has been where the plan said it must not
go). The bars are the broker's BID series; a SELL stop triggers on the
ask, so a SELL can be stopped a spread before this check sees it.

A hole is judged by the rule the terminal's scorer already uses
(`terminal_v18._gap_ok`: next bar, a ≤ 2 h maintenance break, or a
weekend) — no new threshold.

Pure read model: nothing here writes, records, or changes a level.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.models.trading import Candle
from app.services.market_time import (TF_MINUTES, aware, closed_only,
                                      market_reference_time)
from app.services.precision import px

TF = "15m"
STEP = timedelta(minutes=TF_MINUTES[TF])
INTACT, INVALIDATED, UNKNOWN = "INTACT", "INVALIDATED", "UNKNOWN"


def _floor(ts: datetime) -> datetime:
    ts = aware(ts).astimezone(timezone.utc)
    return ts.replace(minute=ts.minute - ts.minute % TF_MINUTES[TF], second=0, microsecond=0)


def _hm(ts: datetime) -> str:
    return aware(ts).astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M")


def birth_order_type(db: Session, symbol: str, sig) -> str:
    """LIMIT or STOP, from the last bar that had CLOSED when the plan was
    made. Same answer on every render, whatever price does afterwards."""
    from app.services.scanner import STALE_BARS

    born = aware(sig.created_at)
    ref = (db.query(Candle)
           .filter(Candle.symbol == symbol, Candle.tf == TF, Candle.ts <= born - STEP)
           .order_by(Candle.ts.desc()).first())
    # the scanner's own staleness rule, measured at the plan's birth
    if ref is None or ((market_reference_time(symbol, born) - aware(ref.ts)).total_seconds() // 60
                       > TF_MINUTES[TF] * STALE_BARS):
        return f"{sig.direction} (pending)"
    if sig.direction == "BUY":
        return "BUY LIMIT" if sig.entry < ref.close else "BUY STOP"
    return "SELL LIMIT" if sig.entry > ref.close else "SELL STOP"


def stop_check(db: Session, symbol: str, sig, now: datetime) -> dict:
    """{"state": INTACT|INVALIDATED|UNKNOWN, "detail": str, "bar_ts", "bar_price", "bars"}"""
    from app.services.terminal_v18 import _gap_ok

    now = aware(now)
    born = aware(sig.created_at)
    first = _floor(born)                 # the bar the plan was made in
    newest = _floor(now) - STEP          # the newest bar that can have closed
    out = {"state": INTACT, "detail": "", "bar_ts": None, "bar_price": None, "bars": 0}
    if first > newest:
        out["detail"] = "no 15m bar has closed since the plan was made"
        return out
    bars = closed_only(db.query(Candle)
                       .filter(Candle.symbol == symbol, Candle.tf == TF, Candle.ts >= first)
                       .order_by(Candle.ts.asc()).all(), TF, now)
    out["bars"] = len(bars)
    buy = sig.direction == "BUY"
    for b in bars:
        if (b.low <= sig.sl) if buy else (b.high >= sig.sl):
            where = " (the bar the plan was made in)" if _floor(b.ts) == first else ""
            out.update(state=INVALIDATED, bar_ts=aware(b.ts), bar_price=b.low if buy else b.high,
                       detail=(f"stop {px(sig.sl, symbol)} was touched by the closed 15m bar of "
                               f"{_hm(b.ts)} UTC{where} — its {'low' if buy else 'high'} "
                               f"{px(b.low if buy else b.high, symbol)}"))
            return out
    # no touch in what is stored — but is everything stored?
    step = int(STEP.total_seconds())
    prev = int((first - STEP).timestamp())
    hole = None
    for b in bars:
        t = int(aware(b.ts).timestamp())
        if not _gap_ok(prev, t, step):
            hole = (prev + step, t)
            break
        prev = t
    if hole is None and not _gap_ok(prev, int(newest.timestamp()), step):
        hole = (prev + step, int((newest + STEP).timestamp()))
    if hole is not None:
        a, z = (datetime.fromtimestamp(x, timezone.utc) for x in hole)
        out.update(state=UNKNOWN,
                   detail=(f"no closed 15m bar is stored for {_hm(a)} → {_hm(z)} UTC "
                           f"({len(bars)} stored since the plan was made)"))
        return out
    out["detail"] = (f"stop {px(sig.sl, symbol)} untouched in {len(bars)} closed 15m bar"
                     f"{'' if len(bars) == 1 else 's'} since {_hm(first)} UTC")
    return out
