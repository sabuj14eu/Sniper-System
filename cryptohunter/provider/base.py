"""The provider contract. Every adapter returns these shapes and nothing
else; the scanner never sees a vendor's JSON.

Two timestamps travel with every market object: the EXCHANGE's own time
(candle open/close, trade time) and the LOCAL receipt time, so an age is
always "exchange stamp vs box clock" and never a guess.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Protocol


@dataclass
class Candle:
    symbol: str
    tf: str
    open_time: datetime            # UTC, tz-aware
    close_time: datetime           # UTC, tz-aware (open + tf)
    open: float
    high: float
    low: float
    close: float
    volume: float                  # base asset
    quote_volume: float | None = None
    n_trades: int | None = None
    taker_buy_base: float | None = None
    taker_buy_quote: float | None = None
    received_at: datetime | None = None


@dataclass
class SymbolInfo:
    symbol: str
    base: str
    quote: str
    status: str                    # TRADING | BREAK | HALT | … (the exchange's word)
    spot_allowed: bool | None = None
    tick_size: float | None = None
    step_size: float | None = None
    min_notional: float | None = None
    permissions: list = field(default_factory=list)
    note: str = ""


@dataclass
class Ticker24h:
    symbol: str
    last_price: float | None
    price_change_pct: float | None
    high: float | None
    low: float | None
    base_volume: float | None
    quote_volume: float | None
    n_trades: int | None
    open_time: datetime | None
    close_time: datetime | None
    received_at: datetime | None = None


@dataclass
class BookTicker:
    symbol: str
    bid: float | None
    bid_qty: float | None
    ask: float | None
    ask_qty: float | None
    received_at: datetime | None = None

    @property
    def spread_bps(self) -> float | None:
        if self.bid and self.ask and self.bid > 0 and self.ask >= self.bid:
            mid = (self.bid + self.ask) / 2
            return round((self.ask - self.bid) / mid * 1e4, 3)
        return None


@dataclass
class Depth:
    symbol: str
    last_update_id: int | None
    bids: list                     # [(price, qty)] best first
    asks: list
    received_at: datetime | None = None


@dataclass
class AggTrade:
    id: int
    price: float
    qty: float
    ts: datetime
    buyer_is_maker: bool           # True = the AGGRESSOR was a seller (Binance `m`)


@dataclass
class ServerTime:
    server_time: datetime | None
    local_before: datetime
    local_after: datetime


class ProviderError(Exception):
    def __init__(self, kind: str, detail: str, endpoint: str = "", http_status: int | None = None,
                 retry_after_s: float | None = None):
        super().__init__(detail)
        self.kind = kind
        self.detail = detail
        self.endpoint = endpoint
        self.http_status = http_status
        self.retry_after_s = retry_after_s


class Provider(Protocol):
    name: str
    market: str
    delay_min: int

    def ping(self) -> bool: ...
    def server_time(self) -> ServerTime: ...
    def exchange_info(self) -> list[SymbolInfo]: ...
    def tickers_24h(self, symbols: list[str] | None = None) -> list[Ticker24h]: ...
    def book_tickers(self, symbols: list[str] | None = None) -> list[BookTicker]: ...
    def depth(self, symbol: str, limit: int = 100) -> Depth: ...
    def klines(self, symbol: str, tf: str, start: datetime | None = None, end: datetime | None = None,
               limit: int = 1000) -> list[Candle]: ...
    def agg_trades(self, symbol: str, limit: int = 500) -> list[AggTrade]: ...
    def calls_made(self) -> int: ...
    def weight_used(self) -> int: ...
