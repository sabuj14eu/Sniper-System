"""A deterministic market, no network — the scanner's test bench and the
container's stand-in until a real key is configured.

Every bar is pure arithmetic from (symbol, day, slot); two runs produce
the same bars, so a test can assert exact statuses. The scenario is
engineered: one breakout, one breakdown, one gap, one expansion, one
flat, one stale symbol, one broken bar, one thin, one cheap, one ETF,
and the two witnesses. `extra_breakouts` adds N more breakouts for the
cap test. `source` on every stored bar says "synthetic", so a page can
never mistake this for a market.

The feed honours its own delay: at wall time `now` it serves only bars
whose END is at or before now - delay_min, like the real tier does.
"""
from __future__ import annotations

import math
from datetime import date, datetime, timedelta, timezone

from stockhunter.clock import (
    ET, PRE_MARKET, REGULAR, AFTER_MARKET, CLOSED, calendar_state, is_trading_day,
    session_bounds, slots_of, trading_days_back,
)
from stockhunter.provider.base import Bar, MarketStatus, Snapshot, TickerRef

# Tuesday 2026-10-20, 15:35 New York (EDT, UTC-4) = 19:35 UTC.
DEFAULT_NOW = datetime(2026, 10, 20, 19, 35, tzinfo=timezone.utc)
DAILY_HISTORY = 70
INTRADAY_HISTORY = 20

# symbol, name, type, exchange, base price, drift/day, base daily volume, pattern
SCENARIO = [
    ("ALPHA", "Alpha Systems Inc", "CS", "XNAS", 100.0, 0.002, 3_000_000, "breakout"),
    ("BRAVO", "Bravo Holdings", "CS", "XNYS", 80.0, -0.002, 2_500_000, "breakdown"),
    ("GAPUP", "Gapup Therapeutics", "CS", "XNAS", 50.0, 0.001, 4_000_000, "gap_up"),
    ("EXPAN", "Expansion Energy", "CS", "XNYS", 120.0, 0.0005, 2_000_000, "expansion"),
    ("FLATS", "Flats Retail Corp", "CS", "XNAS", 60.0, 0.0, 2_000_000, "flat"),
    ("STALE", "Stale Networks", "CS", "XNAS", 90.0, 0.002, 3_000_000, "stale"),
    ("BROKE", "Broken Bar Co", "CS", "XNYS", 70.0, 0.002, 3_000_000, "broken"),
    ("THINN", "Thin Float Ltd", "CS", "XNAS", 30.0, 0.0, 50_000, "flat"),
    ("CHEAP", "Cheap Penny Inc", "CS", "XNAS", 3.0, 0.0, 10_000_000, "flat"),
    ("ETFXX", "Some Sector ETF", "ETF", "ARCX", 45.0, 0.002, 8_000_000, "breakout"),
    ("SPY", "SPDR S&P 500 ETF", "ETF", "ARCX", 500.0, 0.0, 50_000_000, "flat"),
    ("QQQ", "Invesco QQQ", "ETF", "XNAS", 400.0, 0.0, 30_000_000, "flat"),
]


def _u_weight(slot: int, n: int) -> float:
    x = (slot - (n - 1) / 2) / ((n - 1) / 2)
    return 1.0 + 2.0 * x * x


class SyntheticProvider:
    name = "synthetic"

    def __init__(self, delay_min: int = 15, now: datetime | None = None, extra_breakouts: int = 0,
                 market_override: str | None = None, stale_witness: bool = False, scenario=None,
                 pop_slot: int = 66, expansion_slot: int = 69):
        self.delay_min = int(delay_min)
        # The breakout pops in the last available bars (slot 66-69 at the
        # default clock) so the scanner sees a FRESH break, not a day-long
        # ramp it is twelve ATRs late to; the expansion bar is the last one.
        self.pop_slot = pop_slot
        self.expansion_slot = expansion_slot
        self.now = now or DEFAULT_NOW
        self.market_override = market_override
        self.stale_witness = stale_witness
        self._calls = 0
        self.specs = list(scenario or SCENARIO)
        for i in range(extra_breakouts):
            self.specs.append((f"BRK{i + 1:02d}", f"Breakout Co {i + 1}", "CS", "XNAS",
                               100.0 + i, 0.002, 3_000_000 + 10_000 * i, "breakout"))
        self._daily: dict[str, list[Bar]] = {}
        self._intraday: dict[tuple[str, date], list[Bar]] = {}

    prefers_many = False

    def calls_made(self) -> int:
        return self._calls

    def aggregates_many(self, symbols, tf, start, end):
        from stockhunter.provider.base import aggregates_many_default

        return aggregates_many_default(self, symbols, tf, start, end)

    # ── scenario helpers ─────────────────────────────────────────────────
    @property
    def session_date(self) -> date:
        return calendar_state(self.now).session_date

    def _spec(self, symbol: str):
        for s in self.specs:
            if s[0] == symbol:
                return s
        return None

    def _available_until(self) -> datetime:
        return self.now - timedelta(minutes=self.delay_min)

    # ── generation ───────────────────────────────────────────────────────
    def _daily_series(self, symbol: str) -> list[Bar]:
        if symbol in self._daily:
            return self._daily[symbol]
        sym, _name, _t, _x, base, drift, vol, _p = self._spec(symbol)
        days = trading_days_back(self.session_date, DAILY_HISTORY)
        out: list[Bar] = []
        prev_close = base
        pattern = self._spec(symbol)[7]
        for i, d in enumerate(days):
            close = base * (1 + drift * i) * (1 + 0.004 * math.sin(i))
            if pattern in ("breakout", "stale", "broken") and i > 54:
                # a two-week pullback of 0.15%/day: the 20-day high sits ~3% above today's open
                close = base * (1 + drift * 54) * (1 - 0.0015 * (i - 54)) * (1 + 0.002 * math.sin(i))
            elif pattern == "breakdown" and i > 54:
                close = base * (1 + drift * 54) * (1 + 0.0015 * (i - 54)) * (1 + 0.002 * math.sin(i))
            o = prev_close * (1 + 0.001 * math.sin(i * 1.3))
            hi = max(o, close) * 1.006
            lo = min(o, close) * 0.994
            v = vol * (1 + 0.1 * math.sin(i * 0.7))
            ts = session_bounds(d)[0]
            out.append(Bar(sym, "1d", ts, round(o, 4), round(hi, 4), round(lo, 4), round(close, 4), round(v)))
            prev_close = close
        self._daily[symbol] = out
        return out

    def _prev_close(self, symbol: str, d: date) -> float:
        daily = self._daily_series(symbol)
        before = [b for b in daily if b.ts.astimezone(ET).date() < d]
        return before[-1].close if before else self._spec(symbol)[4]

    def _intraday_series(self, symbol: str, d: date) -> list[Bar]:
        key = (symbol, d)
        if key in self._intraday:
            return self._intraday[key]
        sym, _name, _t, _x, _base, _drift, vol, pattern = self._spec(symbol)
        is_today = d == self.session_date
        n = slots_of(d)
        o_utc, _ = session_bounds(d)
        prev_close = self._prev_close(symbol, d)
        weights = [_u_weight(s, n) for s in range(n)]
        wsum = sum(weights)
        day_vol = vol * (1 + 0.05 * math.sin(d.toordinal()))
        pat = pattern if is_today else "flat"
        out: list[Bar] = []
        price = None
        for s in range(n):
            frac = s / max(n - 1, 1)
            wob = 0.001 * math.sin(s * 0.9)
            mult = 1.0
            if pat in ("breakout", "stale", "broken"):
                if s < self.pop_slot:
                    target = prev_close * (1.008 + 0.003 * math.sin(s * 0.4))
                    mult = 1.5
                else:
                    k = (s - self.pop_slot + 1) / 4.0
                    target = prev_close * (1.008 + 0.027 * min(k, 1.0) + 0.004 * max(k - 1.0, 0.0))
                    mult = 15.0 if k <= 1.0 else 6.0
            elif pat == "breakdown":
                if s < self.pop_slot:
                    target = prev_close * (0.992 - 0.003 * math.sin(s * 0.4))
                    mult = 1.5
                else:
                    k = (s - self.pop_slot + 1) / 4.0
                    target = prev_close * (0.992 - 0.027 * min(k, 1.0) - 0.004 * max(k - 1.0, 0.0))
                    mult = 15.0 if k <= 1.0 else 6.0
            elif pat == "gap_up":
                if s < 6:
                    target = prev_close * (1.05 + 0.004 * math.sin(s * 1.7))
                else:
                    target = prev_close * (1.05 + 0.008 * min((s - 6) / 40.0, 1.0))
                mult = 4.0
            elif pat == "expansion":
                if s < self.expansion_slot:
                    target = prev_close * (1 + 0.002 * math.sin(s))
                    mult = 2.6
                elif s == self.expansion_slot:
                    target = prev_close * 1.028
                    mult = 15.0
                else:
                    target = prev_close * (1.028 + 0.001 * math.sin(s))
                    mult = 6.0
            else:
                target = prev_close * (1 + 0.003 * math.sin(s * 0.5))
                mult = 1.0
            c = target * (1 + wob)
            o = price if price is not None else c * (1 - 0.0005)
            if pat == "expansion" and s == self.expansion_slot:
                hi, lo = c * 1.001, o * 0.999
            else:
                hi = max(o, c) * 1.0015
                lo = min(o, c) * 0.9985
            if pat == "broken" and s == 10:
                hi, lo = lo, hi            # the corrupted bar: high below low
            v = day_vol * weights[s] / wsum * mult
            ts = o_utc + timedelta(minutes=5 * s)
            out.append(Bar(sym, "5m", ts, round(o, 4), round(hi, 4), round(lo, 4), round(c, 4), round(v),
                           round((hi + lo + c) / 3, 4), int(v / 100)))
            price = c
        self._intraday[key] = out
        return out

    # ── contract ─────────────────────────────────────────────────────────
    def market_status(self) -> MarketStatus:
        self._calls += 1
        if self.market_override == "unavailable":
            return MarketStatus(None, None)
        cal = calendar_state(self.now)
        market = self.market_override or {REGULAR: "open", PRE_MARKET: "extended-hours",
                                          AFTER_MARKET: "extended-hours", CLOSED: "closed"}[cal.state]
        return MarketStatus(market, self.now, cal.state == PRE_MARKET, cal.state == AFTER_MARKET,
                            raw={"synthetic": True})

    def tickers(self) -> list[TickerRef]:
        self._calls += 1
        return [TickerRef(s[0], s[1], s[2], s[3], True) for s in self.specs]

    def grouped_daily(self, d: date) -> list[Bar]:
        self._calls += 1
        if not is_trading_day(d) or d >= self.session_date:
            return []
        out = []
        for s in self.specs:
            for b in self._daily_series(s[0]):
                if b.ts.astimezone(ET).date() == d:
                    out.append(b)
        return out

    def _bars_until(self, symbol: str, d: date) -> list[Bar]:
        bars = self._intraday_series(symbol, d)
        limit = self._available_until()
        pattern = self._spec(symbol)[7]
        if d == self.session_date and pattern == "stale":
            limit = min(limit, self.now - timedelta(minutes=50))
        return [b for b in bars if b.ts + timedelta(minutes=5) <= limit]

    def snapshot_all(self) -> list[Snapshot]:
        self._calls += 1
        out = []
        d = self.session_date
        cal = calendar_state(self.now)
        for s in self.specs:
            sym = s[0]
            bars = self._bars_until(sym, d) if cal.state != CLOSED or True else []
            prev_close = self._prev_close(sym, d)
            prev_vol = [b for b in self._daily_series(sym) if b.ts.astimezone(ET).date() < d][-1].volume
            if not bars:
                out.append(Snapshot(sym, None, None, None, None, None, None, prev_close, prev_vol))
                continue
            last = bars[-1]
            pts = last.ts + timedelta(minutes=5)
            if self.stale_witness and sym in ("SPY", "QQQ"):
                pts = self.now - timedelta(minutes=60)
            out.append(Snapshot(sym, last.close, pts, bars[0].open, max(b.high for b in bars),
                                min(b.low for b in bars), sum(b.volume for b in bars), prev_close, prev_vol))
        return out

    def aggregates(self, symbol: str, tf: str, start: datetime, end: datetime) -> list[Bar]:
        self._calls += 1
        if self._spec(symbol) is None:
            return []
        if tf == "1d":
            return [b for b in self._daily_series(symbol) if start <= b.ts <= end]
        out: list[Bar] = []
        d = start.astimezone(ET).date()
        while d <= end.astimezone(ET).date():
            if is_trading_day(d) and d <= self.session_date:
                for b in self._bars_until(symbol, d):
                    if start <= b.ts <= end:
                        out.append(b)
            d += timedelta(days=1)
        return out
