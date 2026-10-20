"""The provider contract. Every adapter returns these shapes and nothing
else; the scanner never sees a vendor's JSON.

`delay_min` is the adapter's own word about how late its data is. It is
printed on every row and alert, and every freshness window adds it.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Protocol


@dataclass
class Bar:
    symbol: str
    tf: str                 # 5m | 1d
    ts: datetime            # bar START, UTC, tz-aware
    open: float
    high: float
    low: float
    close: float
    volume: float
    vwap: float | None = None
    n_trades: int | None = None


@dataclass
class Snapshot:
    symbol: str
    price: float | None            # last trade (or last minute close) — delayed by delay_min
    price_ts: datetime | None      # when that price was true, UTC
    day_open: float | None
    day_high: float | None
    day_low: float | None
    day_volume: float | None
    prev_close: float | None
    prev_volume: float | None


@dataclass
class MarketStatus:
    market: str | None             # open | closed | extended-hours | None (unavailable)
    server_time: datetime | None
    early_hours: bool | None = None
    after_hours: bool | None = None
    raw: dict = field(default_factory=dict)


@dataclass
class TickerRef:
    symbol: str
    name: str
    type: str                      # CS | ETF | ADRC | ...
    exchange: str                  # XNYS | XNAS | ARCX | ...
    active: bool = True
    note: str = ""                 # why the adapter classified it so (5.171: the matched name word), or ""


class ProviderError(Exception):
    def __init__(self, kind: str, detail: str, endpoint: str = "", http_status: int | None = None):
        super().__init__(detail)
        self.kind = kind
        self.detail = detail
        self.endpoint = endpoint
        self.http_status = http_status


class Provider(Protocol):
    name: str
    delay_min: int
    # True when one call can carry many symbols (Alpaca); the scanner and
    # the universe builder then batch instead of calling per symbol.
    prefers_many: bool

    def market_status(self) -> MarketStatus: ...
    def tickers(self) -> list[TickerRef]: ...
    def grouped_daily(self, d: date) -> list[Bar]: ...
    def snapshot_all(self) -> list[Snapshot]: ...
    def aggregates(self, symbol: str, tf: str, start: datetime, end: datetime) -> list[Bar]: ...
    def aggregates_many(self, symbols: list[str], tf: str, start: datetime, end: datetime) -> dict[str, list[Bar]]: ...
    def calls_made(self) -> int: ...


def aggregates_many_default(provider, symbols: list[str], tf: str, start: datetime, end: datetime) -> dict[str, list[Bar]]:
    """Per-symbol fallback for adapters without a batched endpoint."""
    return {s: provider.aggregates(s, tf, start, end) for s in symbols}
