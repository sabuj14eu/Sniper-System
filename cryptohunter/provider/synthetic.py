"""A deterministic market, no network — the scanner's test bench and the
container's stand-in until the real provider is switched on. Every candle
is pure arithmetic from (symbol, index); two runs produce the same
candles. `source` on every stored candle says "synthetic"; the page
labels it TEST DATA and the outbox never alerts it.

Scenario (last closed 5m candle ends at `now`, default 2026-10-21 12:00Z):
  BTCUSDT ETHUSDT  witnesses — trend set by `market` (BULL | BEAR | RANGE)
  SOLUSDT   uptrend pulling back to its 1h EMA20      → PULLBACK_LIMIT BUY
  ADAUSDT   downtrend bouncing to its 1h EMA20        → PULLBACK_LIMIT SELL
  LINKUSDT  range, then a confirmed 15m break up      → BREAKOUT_STOP BUY
  DOGEUSDT  range, then a confirmed 15m break down    → BREAKOUT_STOP SELL
  XRPUSDT   mid-range, nothing to do                   → CANDIDATE (no setup)
  AVAXUSDT  at the low of a wide range with rejection → RANGE_EDGE_LIMIT BUY
  STALEUSDT candles stop three hours before now        → STALE_DATA
  GAPUSDT   six 5m candles missing in the last hours   → integrity gap
  BADUSDT   one candle with high < low                 → integrity refusal
  THINUSDT  24h quote volume 0.5M                      → universe: volume
  WIDEUSDT  spread 60 bps                              → universe: spread
  BTCUPUSDT leveraged token                            → universe: excluded
  HALTUSDT  status BREAK                               → universe: status
  NEWUSDT   three days of history                      → universe: history
"""
from __future__ import annotations

import hashlib
import math
from datetime import datetime, timedelta, timezone

from cryptohunter.clock import aware, candle_close, floor_to_tf, tf_minutes
from cryptohunter.provider.base import AggTrade, BookTicker, Candle, Depth, ServerTime, SymbolInfo, Ticker24h

DEFAULT_NOW = datetime(2026, 10, 21, 12, 0, tzinfo=timezone.utc)
DAYS = 16
N5 = DAYS * 288

# symbol, base, price, pattern, quote_vol_24h, spread_bps, status, history_days, tick
SCENARIO = [
    ("BTCUSDT", "BTC", 60000.0, "witness", 2.0e9, 0.5, "TRADING", 2000, 0.01),
    ("ETHUSDT", "ETH", 3000.0, "witness", 8.0e8, 0.8, "TRADING", 2000, 0.01),
    ("SOLUSDT", "SOL", 150.0, "pullback_buy", 3.0e8, 1.5, "TRADING", 900, 0.01),
    ("ADAUSDT", "ADA", 0.50, "pullback_sell", 1.5e8, 2.0, "TRADING", 1500, 0.0001),
    ("LINKUSDT", "LINK", 15.0, "breakout_buy", 1.2e8, 2.5, "TRADING", 1500, 0.001),
    ("DOGEUSDT", "DOGE", 0.10, "breakout_sell", 2.5e8, 2.0, "TRADING", 1500, 0.00001),
    ("XRPUSDT", "XRP", 0.60, "flat", 4.0e8, 1.5, "TRADING", 1500, 0.0001),
    ("AVAXUSDT", "AVAX", 30.0, "range_low", 9.0e7, 3.0, "TRADING", 1200, 0.01),
    ("STALEUSDT", "STALE", 10.0, "stale", 6.0e7, 3.0, "TRADING", 500, 0.001),
    ("GAPUSDT", "GAP", 5.0, "gap", 6.0e7, 3.0, "TRADING", 500, 0.001),
    ("BADUSDT", "BAD", 8.0, "bad", 6.0e7, 3.0, "TRADING", 500, 0.001),
    ("THINUSDT", "THIN", 1.0, "flat", 5.0e5, 4.0, "TRADING", 500, 0.0001),
    ("WIDEUSDT", "WIDE", 2.0, "flat", 7.0e7, 60.0, "TRADING", 500, 0.0001),
    ("BTCUPUSDT", "BTCUP", 20.0, "flat", 9.0e7, 5.0, "TRADING", 800, 0.001),
    ("HALTUSDT", "HALT", 3.0, "flat", 9.0e7, 3.0, "BREAK", 800, 0.0001),
    ("NEWUSDT", "NEW", 4.0, "flat", 9.0e7, 3.0, "TRADING", 3, 0.0001),
    ("USD1USDT", "USD1", 1.0, "flat", 3.0e8, 0.5, "TRADING", 500, 0.0001),      # a stablecoin base → universe: excluded (2026-10-21 fix)
    ("SPCXBUSDT", "SPCXB", 300.0, "flat", 1.5e8, 3.0, "TRADING", 130, 0.01),    # a tokenized stock → universe: excluded (2026-10-21 fix)
]


def _h(symbol: str, i: int) -> float:
    """Deterministic pseudo-random in [0, 1)."""
    return int(hashlib.md5(f"{symbol}:{i}".encode()).hexdigest()[:8], 16) / 0xFFFFFFFF


def _tri(x: float) -> float:
    """Triangle wave in [-1, 1], peak at integer x, trough at x + 0.5."""
    f = x - math.floor(x)
    return 1.0 - 4.0 * f if f < 0.5 else -3.0 + 4.0 * f


class SyntheticProvider:
    name = "synthetic"
    market = "BINANCE_SPOT"
    delay_min = 0

    def __init__(self, now: datetime | None = None, market: str = "BULL", skew_s: float = 0.0, no_server_time: bool = False,
                 extra_setups: int = 0, stale_witness: bool = False, scenario=None):
        self.now = aware(now or DEFAULT_NOW)
        self.market_mode = market
        self.skew_s = float(skew_s)
        self.no_server_time = no_server_time
        self.stale_witness = stale_witness
        self.scenario = list(scenario or SCENARIO)
        for k in range(extra_setups):      # more pullback BUYs for the cap tests
            self.scenario.append((f"EX{k}USDT", f"EX{k}", 10.0 + k, "pullback_buy", 1.0e8 + k, 2.0, "TRADING", 800, 0.001))
        self._calls = 0
        self._cache: dict[str, list[Candle]] = {}

    # ── plumbing ────────────────────────────────────────────────────────
    def calls_made(self) -> int:
        return self._calls

    def weight_used(self) -> int:
        return 0

    def _spec(self, symbol: str):
        for s in self.scenario:
            if s[0] == symbol:
                return s
        return None

    def ping(self) -> bool:
        self._calls += 1
        return True

    def server_time(self) -> ServerTime:
        self._calls += 1
        if self.no_server_time:
            return ServerTime(None, self.now, self.now)
        return ServerTime(self.now + timedelta(seconds=self.skew_s), self.now, self.now)

    def exchange_info(self) -> list[SymbolInfo]:
        self._calls += 1
        return [SymbolInfo(symbol=s[0], base=s[1], quote="USDT", status=s[6], spot_allowed=True, tick_size=s[8], step_size=0.001,
                           min_notional=5.0, permissions=["SPOT"]) for s in self.scenario]

    # ── the series ──────────────────────────────────────────────────────
    def _closes(self, symbol: str, pattern: str, base: float) -> list[float]:
        n = N5
        drift = {"witness": (0.010 if self.market_mode == "BULL" else -0.010 if self.market_mode == "BEAR" else 0.0),
                 "pullback_buy": 0.015, "pullback_sell": -0.015}.get(pattern, 0.0)
        amp = {"witness": 0.004, "pullback_buy": 0.025, "pullback_sell": 0.025, "flat": 0.004, "range_low": 0.030,
               "breakout_buy": 0.010, "breakout_sell": 0.010}.get(pattern, 0.004)
        period = {"pullback_buy": 72, "pullback_sell": 72, "range_low": 288, "breakout_buy": 96, "breakout_sell": 96}.get(pattern, 96)
        out = []
        for i in range(n):
            d = i / 288.0
            # phase chosen so the LAST candle sits on the wave's descending leg (BUY pullback) / ascending (SELL)
            x = (i - n + 1) / period + (0.30 if pattern != "pullback_sell" else 0.80)
            if pattern == "range_low":
                x = (i - n + 1) / period + 0.50          # the last candle sits AT the trough
            wave = amp * _tri(x)
            noise = (_h(symbol, i) - 0.5) * (0.004 if pattern in ("pullback_buy", "pullback_sell", "range_low") else 0.0008)
            out.append(base * math.exp(drift * d + wave + noise))
        if pattern in ("breakout_buy", "breakout_sell"):
            s = 1 if pattern == "breakout_buy" else -1
            # a calmer tail for the last 12 hours so the last confirmed 1h pivot is the wave peak (trough)
            peak = base * math.exp(amp)
            trough = base * math.exp(-amp)
            level = peak if s > 0 else trough
            tail = 144
            for j in range(n - tail, n):
                out[j] = base * math.exp(amp * 0.3 * _tri((j - n + 1) / 48.0) + (_h(symbol, j) - 0.5) * 0.0006) * (1 + s * 0.001)
            # the break (one 15m candle = three 5m closes), two holding 15m candles, with the last three 5m calm
            pat = [0.0030, 0.0045, 0.0050,   # break candle
                   0.0046, 0.0044, 0.0047,   # hold 1
                   0.0045, 0.0048, 0.0046]   # hold 2 (the last three closed 5m candles)
            for k, p in enumerate(pat):
                out[n - 9 + k] = level * (1 + s * p)
        return out

    def _series(self, symbol: str) -> list[Candle]:
        if symbol in self._cache:
            return self._cache[symbol]
        spec = self._spec(symbol)
        if spec is None:
            return []
        _, base_asset, base, pattern, qv24, spread, status, hist_days, tick = spec
        closes = self._closes(symbol, pattern, base)
        n = len(closes)
        start = floor_to_tf(self.now, "5m") - timedelta(minutes=5 * n)
        qv_per = qv24 / 288.0
        out: list[Candle] = []
        for i in range(n):
            o = closes[i - 1] if i > 0 else closes[i] * (1 - 0.0004)
            c = closes[i]
            wick = (0.0004 + 0.0006 * _h(symbol, 10_000 + i)) * (4 if pattern in ("pullback_buy", "pullback_sell", "range_low") else 1)
            hi = max(o, c) * (1 + wick)
            lo = min(o, c) * (1 - wick)
            vol_mult = 1.0 + 0.6 * (_h(symbol, 20_000 + i) - 0.5)
            if pattern in ("breakout_buy", "breakout_sell") and n - 9 <= i < n - 6:
                vol_mult = 4.0
            if pattern == "range_low" and i >= n - 3:
                # a 15m rejection candle: long lower wick, close near the high
                lo = min(o, c) * (1 - 0.010)
                hi = max(o, c) * (1 + 0.0003)
            if pattern == "bad" and i == n - 20:
                hi, lo = lo, hi            # high < low — refused at ingest
            qv = qv_per * vol_mult
            buy_share = 0.5 + (0.15 if c > o else -0.15) + (0.1 * (_h(symbol, 30_000 + i) - 0.5))
            if pattern in ("breakout_buy", "breakout_sell") and i >= n - 9:
                buy_share = 0.68 if pattern == "breakout_buy" else 0.32
            ot = start + timedelta(minutes=5 * i)
            out.append(Candle(symbol=symbol, tf="5m", open_time=ot, close_time=candle_close(ot, "5m"), open=o, high=hi, low=lo, close=c,
                              volume=qv / c, quote_volume=qv, n_trades=int(200 * vol_mult), taker_buy_base=qv * buy_share / c,
                              taker_buy_quote=qv * buy_share))
        if pattern == "stale" or (self.stale_witness and pattern == "witness"):
            out = [c for c in out if c.close_time <= self.now - timedelta(hours=3)]
        if pattern == "gap":
            out = [c for i, c in enumerate(out) if not (n - 30 <= i < n - 24)]
        self._cache[symbol] = out
        return out

    def _aggregate(self, symbol: str, tf: str) -> list[Candle]:
        base = self._series(symbol)
        if tf == "5m":
            return base
        groups: dict[datetime, list[Candle]] = {}
        for c in base:
            groups.setdefault(floor_to_tf(c.open_time, tf), []).append(c)
        out = []
        for ot in sorted(groups):
            g = groups[ot]
            expected = tf_minutes(tf) // 5
            if len(g) < expected:
                continue                   # a partial group never becomes a candle (the gap stays a gap)
            out.append(Candle(symbol=symbol, tf=tf, open_time=ot, close_time=candle_close(ot, tf), open=g[0].open, high=max(c.high for c in g),
                              low=min(c.low for c in g), close=g[-1].close, volume=sum(c.volume for c in g),
                              quote_volume=sum(c.quote_volume for c in g), n_trades=sum(c.n_trades for c in g),
                              taker_buy_base=sum(c.taker_buy_base for c in g), taker_buy_quote=sum(c.taker_buy_quote for c in g)))
        if tf == "1d":
            # the daily history the universe rule reads: as many days as the scenario says the pair has traded
            spec = self._spec(symbol)
            days = int(spec[7]) if spec else 0
            first = floor_to_tf(self.now, "1d") - timedelta(days=days)
            extra = []
            for k in range(days - DAYS):
                ot = first + timedelta(days=k)
                px = spec[2] * (1 + 0.1 * math.sin(k / 30.0))
                extra.append(Candle(symbol=symbol, tf="1d", open_time=ot, close_time=candle_close(ot, "1d"), open=px, high=px * 1.02,
                                    low=px * 0.98, close=px * 1.001, volume=spec[4] / px, quote_volume=spec[4], n_trades=1000,
                                    taker_buy_base=spec[4] / px / 2, taker_buy_quote=spec[4] / 2))
            out = extra + [c for c in out if c.open_time >= first]
        return out

    # ── market data ─────────────────────────────────────────────────────
    def klines(self, symbol: str, tf: str, start: datetime | None = None, end: datetime | None = None, limit: int = 1000) -> list[Candle]:
        self._calls += 1
        full = self._aggregate(symbol, tf)
        rows = full
        if start is not None:
            rows = [c for c in rows if c.open_time >= aware(start)]
        if end is not None:
            rows = [c for c in rows if c.open_time <= aware(end)]
        truncated = bool(limit) and len(rows) > limit
        rows = (rows[:limit] if start is not None else rows[-limit:]) if limit else rows     # from startTime the OLDEST `limit`, else the newest
        # like the exchange: the FORMING candle rides last (when the page reaches the present), and the caller must drop it
        forming_open = floor_to_tf(self.now, tf)
        if rows and not (truncated and start is not None) and (end is None or forming_open <= aware(end)) and rows[-1].open_time < forming_open:
            last = rows[-1]
            rows = rows + [Candle(symbol=symbol, tf=tf, open_time=forming_open, close_time=candle_close(forming_open, tf), open=last.close,
                                  high=last.close * 1.0005, low=last.close * 0.9995, close=last.close * 1.0002, volume=last.volume * 0.2,
                                  quote_volume=(last.quote_volume or 0) * 0.2, n_trades=10, taker_buy_base=0, taker_buy_quote=0)]
        for c in rows:
            c.received_at = self.now
        return rows

    def tickers_24h(self, symbols: list[str] | None = None) -> list[Ticker24h]:
        self._calls += 1
        out = []
        for s in self.scenario:
            if symbols is not None and s[0] not in symbols:
                continue
            rows = self._series(s[0])[-288:]
            if not rows:
                continue
            last = rows[-1]
            first = rows[0]
            out.append(Ticker24h(symbol=s[0], last_price=last.close, price_change_pct=round((last.close - first.open) / first.open * 100, 3),
                                 high=max(c.high for c in rows), low=min(c.low for c in rows), base_volume=sum(c.volume for c in rows),
                                 quote_volume=s[4], n_trades=sum(c.n_trades for c in rows), open_time=first.open_time,
                                 # the exchange's ticker is live even for the pair whose candle feed lags (the "stale" scenario): the
                                 # universe admits it on the ticker and the SCAN refuses it on its candles — the case the law is about
                                 close_time=self.now if s[3] == "stale" else last.close_time, received_at=self.now))
        return out

    def book_tickers(self, symbols: list[str] | None = None) -> list[BookTicker]:
        self._calls += 1
        out = []
        for s in self.scenario:
            if symbols is not None and s[0] not in symbols:
                continue
            rows = self._series(s[0])
            if not rows:
                continue
            px = rows[-1].close
            half = px * s[5] / 2e4
            out.append(BookTicker(symbol=s[0], bid=px - half, bid_qty=1000 / px, ask=px + half, ask_qty=1000 / px, received_at=self.now))
        return out

    def wall_now(self) -> datetime:
        return self.now

    def depth(self, symbol: str, limit: int = 100) -> Depth:
        self._calls += 1
        s = self._spec(symbol)
        rows = self._series(symbol)
        if s is None or not rows:
            return Depth(symbol, None, [], [], self.now)
        px = rows[-1].close
        half = px * s[5] / 2e4
        per_level_quote = s[4] / 2000.0          # thin pairs show thin books
        bids = [(px - half - k * px * 0.0005, per_level_quote / (px - half - k * px * 0.0005)) for k in range(20)]
        asks = [(px + half + k * px * 0.0005, per_level_quote / (px + half + k * px * 0.0005)) for k in range(20)]
        return Depth(symbol, 1_000_000 + len(rows), bids, asks, self.now)

    def agg_trades(self, symbol: str, limit: int = 500) -> list[AggTrade]:
        self._calls += 1
        rows = self._series(symbol)
        if not rows:
            return []
        last = rows[-1]
        return [AggTrade(id=k, price=last.close * (1 + (_h(symbol, 40_000 + k) - 0.5) * 0.0004), qty=1.0, ts=last.close_time - timedelta(seconds=k),
                         buyer_is_maker=_h(symbol, 50_000 + k) < 0.45) for k in range(min(limit, 50))]
