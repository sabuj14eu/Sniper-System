"""The ONLY place the Investment Plan reads tables. Three stored daily sources, read-only:

  CRYPTO  `ch_candles` tf 1d   — Binance spot, written by the cryptohunter service
  STOCK   `sh_bars`    tf 1d   — Alpaca daily bars, written by the stockhunter service
  MT5     `candles`    tf 1d   — the broker's own bars, sent by the Windows reporter

Only CLOSED bars are returned (`closed_at <= now`). No signal, candidate, lane or trade table is read,
and nothing is written. `tests/test_investplan_guard_5321.py` keeps that true.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from investplan.rules import MARKETS, RULES, Bar

UTC = timezone.utc


@dataclass
class Series:
    market: str
    symbol: str
    source: str = ""
    bars: list[Bar] = field(default_factory=list)          # every closed bar: the last close, the plan, the judgement
    hist_bars: list[Bar] = field(default_factory=list)     # the bars the HISTORY table may use (stocks stop at the cap)
    expected_days: list[date] | None = None                # the market's own calendar from the first to the last bar
    sessions_behind: int | None = None                     # stocks only
    not_witnessed: bool = False                            # stocks only: the last bar is dated after the cap
    periods_per_year: float = 365.0
    notes: list[str] = field(default_factory=list)


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


aware = _aware


def _sound(o, h, lo, c) -> bool:
    return None not in (o, h, lo, c)


def _crypto(db: Session, symbol: str, now: datetime) -> Series:
    from cryptohunter.models import ChCandle

    s = Series("CRYPTO", symbol, periods_per_year=365.0)
    rows = db.execute(select(ChCandle.open_time, ChCandle.close_time, ChCandle.open, ChCandle.high, ChCandle.low, ChCandle.close, ChCandle.quote_volume,
                             ChCandle.source).where(ChCandle.symbol == symbol, ChCandle.tf == "1d").order_by(ChCandle.open_time)).all()
    for ot, ct, o, h, lo, c, qv, src in rows:
        if not _sound(o, h, lo, c) or _aware(ct) > now:
            continue
        s.bars.append(Bar(_aware(ot).astimezone(UTC).date(), _aware(ct), float(o), float(h), float(lo), float(c), float(qv) if qv is not None else None))
        s.source = src or s.source
    s.hist_bars = s.bars
    if s.bars:
        d, last = s.bars[0].day, s.bars[-1].day
        s.expected_days = [d + timedelta(days=i) for i in range((last - d).days + 1)]
    s.notes.append("Binance spot daily candles (UTC days); returns are price returns")
    return s


def _stock(db: Session, symbol: str, now: datetime) -> Series:
    from stockhunter.clock import is_trading_day, previous_trading_day, session_bounds, to_et
    from stockhunter.models import ShBar

    s = Series("STOCK", symbol, periods_per_year=252.0)
    rows = db.execute(select(ShBar.ts, ShBar.open, ShBar.high, ShBar.low, ShBar.close, ShBar.volume, ShBar.source)
                      .where(ShBar.symbol == symbol, ShBar.tf == "1d").order_by(ShBar.ts, ShBar.id)).all()
    seen: set[date] = set()
    for ts, o, h, lo, c, v, src in rows:
        d = to_et(ts).date()
        if d in seen or not is_trading_day(d) or not _sound(o, h, lo, c):
            continue                                        # the first stored bar of a session wins; a duplicate is never averaged
        closed = session_bounds(d)[1]
        if closed > now:
            continue
        seen.add(d)
        s.bars.append(Bar(d, closed, float(o), float(h), float(lo), float(c), float(v) * float(c) if v is not None else None))
        s.source = src or s.source
    cap = date.fromisoformat(RULES["stock_history_cap"])
    witnessed = RULES["stock_after_23x5_witnessed"]
    s.hist_bars = s.bars if witnessed else [b for b in s.bars if b.day <= cap]
    s.notes.append("daily bars are split-adjusted but NOT dividend-adjusted: returns are price returns")
    s.notes.append("survivorship: a name that was delisted is not in this store")
    if not witnessed:
        s.notes.append(f"the history table uses stock bars up to {cap} only: what a daily bar means since the overnight session began on 2026-12-06 is NOT WITNESSED")
    if s.bars:
        first, last = s.bars[0].day, s.bars[-1].day
        s.expected_days = [first + timedelta(days=i) for i in range((last - first).days + 1) if is_trading_day(first + timedelta(days=i))]
        s.not_witnessed = (not witnessed) and last > cap
        done = to_et(now).date()                            # the last session that has CLOSED at `now`
        while not is_trading_day(done) or session_bounds(done)[1] > now:
            done = previous_trading_day(done)
        n, d = 0, done
        while d > last and n < 400:
            n += 1
            d = previous_trading_day(d)
        s.sessions_behind = n
    return s


MT5_PREFIX = "mt5:"      # the reporter labels the broker's own bars "mt5:<login>"; the table holds other daily series too


def _mt5(db: Session, symbol: str, now: datetime) -> Series:
    """The BROKER's daily bars of one symbol, from ONE feed: the `mt5:` source whose closed bars are the newest. Rows of any
    other source (another account's feed, a TradingView series, a Treasury yield) are not read, and the page says how many."""
    from app.models.trading import Candle
    from app.services.broker_clock import offset_s

    s = Series("MT5", symbol, periods_per_year=252.0)
    rows = db.execute(select(Candle.ts, Candle.open, Candle.high, Candle.low, Candle.close, Candle.source)
                      .where(Candle.symbol == symbol, Candle.tf == "1d").order_by(Candle.ts)).all()
    by_feed: dict[str, list[Bar]] = {}
    for ts, o, h, lo, c, src in rows:
        ts = _aware(ts)
        closed = ts + timedelta(days=1)
        if not (src or "").startswith(MT5_PREFIX) or not _sound(o, h, lo, c) or closed > now:
            continue
        by_feed.setdefault(src, []).append(Bar((ts + timedelta(seconds=offset_s(ts))).date(), closed, float(o), float(h), float(lo), float(c), None))
    if by_feed:
        s.source = max(by_feed, key=lambda k: (by_feed[k][-1].closed_at, len(by_feed[k]), k))
        s.bars = by_feed[s.source]
        other = sum(1 for r in rows if r[5] != s.source)
        if other:
            s.notes.append(f"{other} daily rows of this symbol from other feeds are not read (one feed only: {s.source}, the broker feed with the newest closed bar)")
    s.hist_bars = s.bars
    s.notes.append("the broker's own daily bars; a bar's day is the BROKER's day (New York + 7 hours), not the UTC day")
    s.notes.append("a CFD price is the broker's quote: spread and the swap for holding overnight are NOT KNOWN here and are not counted")
    return s


def market_day(market: str, when: datetime) -> date:
    """The market's own day at a moment: the UTC day for crypto, the New York day for stocks, the broker's day for MetaTrader."""
    when = _aware(when)
    if market == "STOCK":
        from stockhunter.clock import to_et

        return to_et(when).date()
    if market == "MT5":
        from app.services.broker_clock import offset_s

        return (when + timedelta(seconds=offset_s(when))).date()
    return when.astimezone(UTC).date()


_LOADERS = {"CRYPTO": _crypto, "STOCK": _stock, "MT5": _mt5}


def load(db: Session, market: str, symbol: str, now: datetime) -> Series:
    """The stored closed daily bars of one asset. An unknown market or asset is an empty series, never an error."""
    now = _aware(now)
    fn = _LOADERS.get(market)
    return fn(db, symbol, now) if fn else Series(market, symbol)


def choices(db: Session, market: str, limit: int = 400) -> list[str]:
    """Assets of a market that have at least one stored daily bar, by name."""
    if market not in MARKETS:
        return []
    if market == "CRYPTO":
        from cryptohunter.models import ChCandle as T
    elif market == "STOCK":
        from stockhunter.models import ShBar as T
    else:
        from app.models.trading import Candle as T
    feed = T.source.like(MT5_PREFIX + "%") if market == "MT5" else (T.tf == "1d")      # MetaTrader: the broker's own rows only
    return [r[0] for r in db.execute(select(T.symbol).where(T.tf == "1d", feed).distinct().order_by(T.symbol).limit(limit)).all()]
