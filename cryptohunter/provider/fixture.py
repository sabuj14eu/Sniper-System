"""Recorded JSON answers from the real adapter, replayed without a network — for reproducing a day on
the box exactly. Files: exchange_info.json, tickers_24h.json, book_tickers.json, server_time.json,
depth/<SYMBOL>.json, klines/<SYMBOL>_<tf>.json (raw Binance kline arrays). Missing file = ProviderError."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from cryptohunter.clock import aware
from cryptohunter.provider.base import BookTicker, Candle, Depth, ProviderError, ServerTime, SymbolInfo, Ticker24h


def _dt(ms) -> datetime:
    return datetime.fromtimestamp(int(ms) / 1000, tz=timezone.utc)


class FixtureProvider:
    name = "fixture"
    market = "BINANCE_SPOT"
    delay_min = 0

    def __init__(self, directory: str, now: datetime | None = None):
        self.dir = Path(directory)
        self.now = aware(now) if now else datetime.now(timezone.utc)
        self._calls = 0

    def _load(self, rel: str):
        p = self.dir / rel
        if not p.exists():
            raise ProviderError("EMPTY", f"fixture missing: {rel}", rel)
        self._calls += 1
        return json.loads(p.read_text())

    def calls_made(self) -> int:
        return self._calls

    def weight_used(self) -> int:
        return 0

    def ping(self) -> bool:
        return True

    def server_time(self) -> ServerTime:
        try:
            js = self._load("server_time.json")
            return ServerTime(_dt(js["serverTime"]), self.now, self.now)
        except ProviderError:
            return ServerTime(None, self.now, self.now)

    def exchange_info(self) -> list[SymbolInfo]:
        from cryptohunter.provider.binance import BinanceProvider

        js = self._load("exchange_info.json")
        fake = BinanceProvider.__new__(BinanceProvider)
        fake._get = lambda *a, **k: js     # type: ignore[attr-defined]
        return BinanceProvider.exchange_info(fake)

    def tickers_24h(self, symbols=None) -> list[Ticker24h]:
        js = self._load("tickers_24h.json")
        out = []
        for t in js:
            if symbols is not None and t["symbol"] not in symbols:
                continue
            out.append(Ticker24h(t["symbol"], float(t["lastPrice"]), float(t["priceChangePercent"]), float(t["highPrice"]), float(t["lowPrice"]),
                                 float(t["volume"]), float(t["quoteVolume"]), int(t["count"]), _dt(t["openTime"]), _dt(t["closeTime"]), self.now))
        return out

    def book_tickers(self, symbols=None) -> list[BookTicker]:
        js = self._load("book_tickers.json")
        return [BookTicker(b["symbol"], float(b["bidPrice"]), float(b["bidQty"]), float(b["askPrice"]), float(b["askQty"]), self.now)
                for b in js if symbols is None or b["symbol"] in symbols]

    def wall_now(self) -> datetime:
        return self.now

    def depth(self, symbol: str, limit: int = 100) -> Depth:
        js = self._load(f"depth/{symbol}.json")
        return Depth(symbol, js.get("lastUpdateId"), [(float(p), float(q)) for p, q in js["bids"]], [(float(p), float(q)) for p, q in js["asks"]], self.now)

    def klines(self, symbol: str, tf: str, start=None, end=None, limit: int = 1000) -> list[Candle]:
        js = self._load(f"klines/{symbol}_{tf}.json")
        out = []
        for k in js:
            c = Candle(symbol, tf, _dt(k[0]), _dt(k[6]) + timedelta(milliseconds=1), float(k[1]), float(k[2]), float(k[3]), float(k[4]), float(k[5]),
                       float(k[7]), int(k[8]), float(k[9]), float(k[10]), self.now)
            if start is not None and c.open_time < aware(start):
                continue
            if end is not None and c.open_time > aware(end):
                continue
            out.append(c)
        return out[-limit:]

    def agg_trades(self, symbol: str, limit: int = 500):
        return []
