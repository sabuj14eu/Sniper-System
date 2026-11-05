"""Binance SPOT public market data over REST — no key, no account, no
order endpoint exists in this module (docs/CRYPTO_HUNTER_BINANCE.md).

Facts this adapter is built on (binance/binance-spot-api-docs, read
2026-10-21): public market-data host data-api.binance.vision (general
host api.binance.com as fallback); REQUEST_WEIGHT limit published in
exchangeInfo (6000 per minute per IP); every response carries
X-MBX-USED-WEIGHT-1M; 429 = back off, 418 = IP ban (2 min … 3 days),
both with Retry-After; weights: ping 1, time 1, exchangeInfo 20,
klines 2 (limit ≤ 1000), depth 5/25/50/250 by limit, ticker/24hr 2 per
symbol (≤ 20 symbols), 40 (21–100), 80 (all), bookTicker 2 (one) / 4
(many or all), aggTrades 4. Timestamps are milliseconds UTC. The kline
array is [openTime, open, high, low, close, volume, closeTime,
quoteVolume, trades, takerBuyBase, takerBuyQuote, ignore].

The forming candle is the LAST element of a klines answer; this
adapter marks every candle with the local receipt time and the caller
keeps only candles whose closeTime is at or before now.
"""
from __future__ import annotations

import json
import logging
import re
import time
from datetime import datetime, timedelta, timezone

import httpx

from cryptohunter.clock import aware, tf_minutes
from cryptohunter.provider.base import (AggTrade, BookTicker, Candle, Depth, ProviderError, ServerTime,
                                        SymbolInfo, Ticker24h)

log = logging.getLogger("cryptohunter.binance")

INTERVALS = {"1m": "1m", "5m": "5m", "15m": "15m", "30m": "30m", "1h": "1h", "4h": "4h", "1d": "1d"}
# Binance's published legal range for one entry of the `symbols` parameter (error -1100 names it:
# ^\[("[A-Z0-9-_.]{1,20}",?)*\]$). Checked BEFORE a request is built; an offender is a named fault, never sent.
SYMBOL_RE = re.compile(r"^[A-Z0-9\-_.]{1,20}$")


def invalid_symbols(symbols: list[str]) -> list[str]:
    return [s for s in symbols if not isinstance(s, str) or not SYMBOL_RE.match(s)]


def symbols_param(symbols: list[str]) -> str:
    return json.dumps(symbols, separators=(",", ":"))


def sanitized_request(path: str, symbols: list[str]) -> str:
    """What was asked, without the whole list: count, encoded length, first and last entries."""
    enc = symbols_param(symbols)
    return f"{path} symbols n={len(symbols)} json_len={len(enc)} first={symbols[0] if symbols else None} last={symbols[-1] if symbols else None}"
W_PING, W_TIME, W_EXCHANGE_INFO, W_KLINES, W_AGG = 1, 1, 20, 2, 4
HARD_LIMIT = 6000


def _ms(dt: datetime) -> int:
    return int(aware(dt).timestamp() * 1000)


def _dt(ms) -> datetime:
    return datetime.fromtimestamp(int(ms) / 1000, tz=timezone.utc)


def _f(x) -> float | None:
    try:
        return float(x) if x is not None else None
    except (TypeError, ValueError):
        return None


def depth_weight(limit: int) -> int:
    return 5 if limit <= 100 else 25 if limit <= 500 else 50 if limit <= 1000 else 250


def ticker_weight(n: int | None) -> int:
    if n is None:
        return 80
    return 2 if n <= 20 else 40 if n <= 100 else 80


class BinanceProvider:
    name = "binance"
    market = "BINANCE_SPOT"
    delay_min = 0

    def __init__(self, base_url: str = "https://data-api.binance.vision", fallback_url: str = "https://api.binance.com",
                 timeout_s: float = 10.0, weight_budget: int = 3000, client: httpx.Client | None = None, sleep=time.sleep,
                 clock=None):
        self.base_url = base_url.rstrip("/")
        self.fallback_url = fallback_url.rstrip("/")
        self.weight_budget = int(weight_budget)
        self._client = client or httpx.Client(timeout=timeout_s, headers={"User-Agent": "BrotherBot-CryptoHunter/1 (research; public data)"})
        self._sleep = sleep
        self._clock = clock or (lambda: datetime.now(timezone.utc))
        self._calls = 0
        self._used_1m = 0
        self._used_at: datetime | None = None
        self._banned_until: datetime | None = None
        self.last_headers: dict = {}

    def wall_now(self) -> datetime:
        """The clock that stamps every `received_at`; an age is measured against THIS, never against a cycle's start time."""
        return self._clock()

    # ── plumbing ────────────────────────────────────────────────────────
    def calls_made(self) -> int:
        return self._calls

    def weight_used(self) -> int:
        """Used weight this minute as the exchange last reported it (0 once the minute rolled)."""
        if self._used_at and (self._clock() - self._used_at) >= timedelta(seconds=60):
            return 0
        return self._used_1m

    def _throttle(self, weight: int) -> None:
        now = self._clock()
        if self._banned_until and now < self._banned_until:
            raise ProviderError("BANNED", f"IP banned by Binance until {self._banned_until.isoformat()} — the loop waits", "")
        if self.weight_used() + weight > self.weight_budget:
            wait = 60 - (now.second) + 1
            log.warning("weight budget: used %s + %s > %s — sleeping %ss", self.weight_used(), weight, self.weight_budget, wait)
            self._sleep(wait)
            self._used_1m = 0

    def _get(self, path: str, params: dict | None = None, weight: int = 1, retries: int = 2):
        self._throttle(weight)
        last_exc: ProviderError | None = None
        for attempt in range(retries + 1):
            for host in (self.base_url, self.fallback_url):
                url = f"{host}{path}"
                self._calls += 1
                try:
                    resp = self._client.get(url, params=params)
                except httpx.TimeoutException as exc:
                    last_exc = ProviderError("TIMEOUT", f"{type(exc).__name__} after timeout", path)
                    continue
                except httpx.HTTPError as exc:
                    last_exc = ProviderError("HTTP_ERROR", f"{type(exc).__name__}: {str(exc)[:160]}", path)
                    continue
                self.last_headers = dict(resp.headers)
                used = resp.headers.get("x-mbx-used-weight-1m")
                if used is not None:
                    try:
                        self._used_1m, self._used_at = int(used), self._clock()
                    except ValueError:
                        pass
                if resp.status_code == 200:
                    try:
                        return resp.json()
                    except json.JSONDecodeError as exc:
                        raise ProviderError("PARSE", f"invalid JSON from {path}: {str(exc)[:120]}", path, 200)
                retry_after = _f(resp.headers.get("retry-after"))
                if resp.status_code == 429:
                    wait = retry_after or 60.0
                    log.warning("429 on %s — backing off %ss", path, wait)
                    last_exc = ProviderError("RATE_LIMIT", f"429 rate limited on {path}; Retry-After {wait}s", path, 429, wait)
                    self._sleep(min(wait, 120))
                    break           # retry the loop after the wait (same host order)
                if resp.status_code == 418:
                    wait = retry_after or 120.0
                    self._banned_until = self._clock() + timedelta(seconds=wait)
                    raise ProviderError("BANNED", f"418 IP ban on {path}; Retry-After {wait}s — repeated 429s were not honoured", path, 418, wait)
                body = resp.text[:200]
                code = None
                try:
                    code = resp.json().get("code")
                except Exception:  # noqa: BLE001
                    pass
                if resp.status_code == 400 and code in (-1121, -1100, -1130):
                    raise ProviderError("INVALID_SYMBOL", f"400 {body}", path, 400)
                if 500 <= resp.status_code < 600 or resp.status_code in (403, 451):
                    last_exc = ProviderError("HTTP_ERROR", f"HTTP {resp.status_code} on {host}{path}: {body}", path, resp.status_code)
                    continue        # try the other host
                raise ProviderError("HTTP_ERROR", f"HTTP {resp.status_code} on {path}: {body}", path, resp.status_code)
            if attempt < retries:
                self._sleep(1.5 * (attempt + 1))
        raise last_exc or ProviderError("HTTP_ERROR", f"no answer from {path}", path)

    # ── general ─────────────────────────────────────────────────────────
    def ping(self) -> bool:
        self._get("/api/v3/ping", weight=W_PING)
        return True

    def server_time(self) -> ServerTime:
        t0 = self._clock()
        try:
            js = self._get("/api/v3/time", weight=W_TIME)
            st = _dt(js["serverTime"])
        except ProviderError:
            return ServerTime(None, t0, self._clock())
        return ServerTime(st, t0, self._clock())

    def exchange_info(self) -> list[SymbolInfo]:
        js = self._get("/api/v3/exchangeInfo", {"permissions": "SPOT"}, weight=W_EXCHANGE_INFO)
        out = []
        for s in js.get("symbols", []):
            tick = step = min_notional = None
            for f in s.get("filters", []):
                if f.get("filterType") == "PRICE_FILTER":
                    tick = _f(f.get("tickSize"))
                elif f.get("filterType") == "LOT_SIZE":
                    step = _f(f.get("stepSize"))
                elif f.get("filterType") in ("NOTIONAL", "MIN_NOTIONAL"):
                    min_notional = _f(f.get("minNotional"))
            perms = s.get("permissions") or [p for ps in (s.get("permissionSets") or []) for p in ps]
            out.append(SymbolInfo(symbol=s["symbol"], base=s.get("baseAsset", ""), quote=s.get("quoteAsset", ""),
                                  status=s.get("status", ""), spot_allowed=s.get("isSpotTradingAllowed"),
                                  tick_size=tick, step_size=step, min_notional=min_notional, permissions=list(perms)))
        if not out:
            raise ProviderError("EMPTY", "exchangeInfo returned no symbols", "/api/v3/exchangeInfo")
        return out

    # ── market data ─────────────────────────────────────────────────────
    def tickers_24h(self, symbols: list[str] | None = None) -> list[Ticker24h]:
        out: list[Ticker24h] = []
        if symbols is not None:
            bad = invalid_symbols(symbols)
            if bad:
                raise ProviderError("INVALID_SYMBOL", f"refused before the request: {len(bad)} symbol(s) outside Binance's pattern "
                                                      f"[A-Z0-9-_.]{{1,20}}: {bad[:5]}", "/api/v3/ticker/24hr")
        batches = [None] if symbols is None else [symbols[i:i + 100] for i in range(0, len(symbols), 100)]
        for batch in batches:
            params = {"type": "FULL"}
            if batch is not None:
                params["symbols"] = symbols_param(batch)
            try:
                js = self._get("/api/v3/ticker/24hr", params, weight=ticker_weight(None if batch is None else len(batch)))
            except ProviderError as exc:
                if batch is not None and exc.http_status == 400:
                    # the sanitized request rides with the fault so the ledger says exactly what was asked and answered
                    raise ProviderError(exc.kind, f"{sanitized_request('/api/v3/ticker/24hr', batch)} → {exc.detail}", exc.endpoint, exc.http_status)
                raise
            rec = self._clock()
            for t in (js if isinstance(js, list) else [js]):
                out.append(Ticker24h(symbol=t["symbol"], last_price=_f(t.get("lastPrice")), price_change_pct=_f(t.get("priceChangePercent")),
                                     high=_f(t.get("highPrice")), low=_f(t.get("lowPrice")), base_volume=_f(t.get("volume")),
                                     quote_volume=_f(t.get("quoteVolume")), n_trades=int(t["count"]) if t.get("count") is not None else None,
                                     open_time=_dt(t["openTime"]) if t.get("openTime") else None,
                                     close_time=_dt(t["closeTime"]) if t.get("closeTime") else None, received_at=rec))
        return out

    def book_tickers(self, symbols: list[str] | None = None) -> list[BookTicker]:
        params = {}
        weight = 4
        if symbols is not None:
            bad = invalid_symbols(symbols)
            if bad:
                raise ProviderError("INVALID_SYMBOL", f"refused before the request: {bad[:5]} outside Binance's symbol pattern", "/api/v3/ticker/bookTicker")
            if len(symbols) == 1:
                params["symbol"] = symbols[0]
                weight = 2
            else:
                params["symbols"] = symbols_param(symbols[:100])
        js = self._get("/api/v3/ticker/bookTicker", params or None, weight=weight)
        rec = self._clock()
        rows = js if isinstance(js, list) else [js]
        return [BookTicker(symbol=b["symbol"], bid=_f(b.get("bidPrice")), bid_qty=_f(b.get("bidQty")), ask=_f(b.get("askPrice")),
                           ask_qty=_f(b.get("askQty")), received_at=rec) for b in rows]

    def depth(self, symbol: str, limit: int = 100) -> Depth:
        js = self._get("/api/v3/depth", {"symbol": symbol, "limit": limit}, weight=depth_weight(limit))
        return Depth(symbol=symbol, last_update_id=js.get("lastUpdateId"),
                     bids=[(float(p), float(q)) for p, q in js.get("bids", [])],
                     asks=[(float(p), float(q)) for p, q in js.get("asks", [])], received_at=self._clock())

    def klines(self, symbol: str, tf: str, start: datetime | None = None, end: datetime | None = None,
               limit: int = 1000) -> list[Candle]:
        params = {"symbol": symbol, "interval": INTERVALS[tf], "limit": max(1, min(int(limit), 1000))}
        if start is not None:
            params["startTime"] = _ms(start)
        if end is not None:
            params["endTime"] = _ms(end)
        js = self._get("/api/v3/klines", params, weight=W_KLINES)
        rec = self._clock()
        out = []
        for k in js:
            try:
                out.append(Candle(symbol=symbol, tf=tf, open_time=_dt(k[0]), close_time=_dt(k[6]) + timedelta(milliseconds=1),
                                  open=float(k[1]), high=float(k[2]), low=float(k[3]), close=float(k[4]), volume=float(k[5]),
                                  quote_volume=_f(k[7]), n_trades=int(k[8]) if k[8] is not None else None,
                                  taker_buy_base=_f(k[9]), taker_buy_quote=_f(k[10]), received_at=rec))
            except (IndexError, TypeError, ValueError) as exc:
                raise ProviderError("PARSE", f"kline row malformed for {symbol} {tf}: {exc}", "/api/v3/klines")
        return out

    def klines_history(self, symbol: str, tf: str, start: datetime, end: datetime, page_limit: int = 1000,
                       max_pages: int = 200) -> list[Candle]:
        """Page forward from `start` until `end` (closeTime-exclusive windows); the caller validates the grid."""
        out: list[Candle] = []
        cur = aware(start)
        step = timedelta(minutes=tf_minutes(tf))
        for _ in range(max_pages):
            if cur >= aware(end):
                break
            page = self.klines(symbol, tf, cur, end, page_limit)
            if not page:
                break
            out.extend(page)
            nxt = page[-1].open_time + step
            if nxt <= cur:
                break
            cur = nxt
            if len(page) < page_limit:
                break
        return out

    def agg_trades(self, symbol: str, limit: int = 500) -> list[AggTrade]:
        js = self._get("/api/v3/aggTrades", {"symbol": symbol, "limit": max(1, min(int(limit), 1000))}, weight=W_AGG)
        return [AggTrade(id=int(t["a"]), price=float(t["p"]), qty=float(t["q"]), ts=_dt(t["T"]), buyer_is_maker=bool(t["m"])) for t in js]
