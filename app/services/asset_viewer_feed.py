"""ANY-ASSET VIEWER — the reader (v5.304). It lives on the APP side: the `cryptohunter` package (the scanner) does not
know it, and this module imports from that package only the shapes of a bar and a quote.

Shyam, 26 Dec 2026: "Build any asset view only and show what indicator exitis. no store or nothing modifying old
anything. as like trading view so i can see any asset in phone." and "even gold silver any binace asset".

This module asks Binance's PUBLIC market data (no key, no account) for ONE pair at the moment a person opens its
chart, and hands the answer on in the scanner's own shapes (`provider.base.Candle`, `Ticker24h`, `BookTicker`).
It writes to no table and to no file. What it keeps is in this process's memory for seconds, so that one open page
does not ask the exchange the same question twice in a row.

SPOT ONLY. A rule recorded at 5.185 and 5.298 says this server never calls Binance's futures addresses (the
perpetual numbers on the terminal are read by the person's browser). That rule is not changed here: plain gold and
silver exist on Binance only as futures, so they are NOT on this page until Shyam decides otherwise. Gold is on spot
as PAXG and XAUT.

The scanner and this page leave the box from the SAME address, and the exchange counts both together. So this
reader is deliberately the weaker party:
- ONE attempt per question. No retry loop. A refusal is shown to the person, never repeated.
- Its own ceiling per minute (`BUDGET`, per app worker), far under the exchange's, and under the scanner's own.
- It reads the exchange's own count for this address from every answer, and above `HEADROOM` it waits out the
  minute: the scanner goes first.
- After a 429 or a 418 it asks nothing on that market until the time the exchange named.
"""
from __future__ import annotations

import threading
from datetime import datetime, timedelta, timezone

import httpx

from cryptohunter.provider.base import BookTicker, Candle, Ticker24h

SPOT = "spot"
MARKETS = (SPOT,)                               # one market today; the tables below are keyed by market so a second is one decision
MARKET_LABEL = {SPOT: "Binance spot"}
SOURCE = {SPOT: "binance"}
PATHS = {SPOT: {"klines": "/api/v3/klines", "ticker": "/api/v3/ticker/24hr", "book": "/api/v3/ticker/bookTicker", "info": "/api/v3/exchangeInfo"}}
INTERVALS = ("5m", "15m", "1h", "4h", "1d")
BUDGET = {SPOT: 300}                            # request weight a minute ONE app worker may spend here (4 workers; the exchange allows 6000)
HEADROOM = {SPOT: 4000}                         # the exchange's own count for this address above which the page waits
TTL_BARS, TTL_QUOTE, TTL_LIST, TTL_INFO = 20, 20, 60, 6 * 3600        # seconds an answer is reused in memory
MAX_CACHE = 400                                 # answers held at once; the oldest goes first
TIMEOUT_S = 8.0
INVALID_CODES = (-1121, -1100, -1130)


class FeedError(Exception):
    """Why a question got no answer. `kind`: INVALID_SYMBOL · LIMIT (this page's own ceiling) · BLOCKED (the exchange
    said wait) · REFUSED (403 / 451: this address is not served) · UNREACHABLE · PARSE · HTTP."""

    def __init__(self, kind: str, detail: str, retry_s: float | None = None):
        super().__init__(detail)
        self.kind, self.detail, self.retry_s = kind, detail, retry_s


def _dt(ms) -> datetime:
    return datetime.fromtimestamp(int(ms) / 1000, tz=timezone.utc)


def _f(x) -> float | None:
    try:
        return None if x is None or x == "" else float(x)
    except (TypeError, ValueError):
        return None


WEIGHT = {SPOT: {"klines": 2, "ticker": 2, "book": 2, "info": 20, "tickers": 80}}


def clean_symbol(symbol: str) -> str:
    """A symbol as the exchange may spell one: letters and digits of any script, `_`, `-`, `.`; at most 24. Anything
    else is no symbol, and is never sent."""
    s = (symbol or "").strip().upper()
    return s if 2 <= len(s) <= 24 and all(ch.isalnum() or ch in "_-." for ch in s) else ""


class ViewerFeed:
    def __init__(self, spot_url: str = "https://data-api.binance.vision", spot_fallback: str = "https://api.binance.com",
                 client: httpx.Client | None = None, clock=None):
        self._hosts = {SPOT: [u.rstrip("/") for u in dict.fromkeys((spot_url, spot_fallback)) if u]}
        self._client = client or httpx.Client(timeout=TIMEOUT_S, headers={"User-Agent": "BrotherBot-CryptoHunter/1 (research; public data)"})
        self._clock = clock or (lambda: datetime.now(timezone.utc))
        self._lock = threading.Lock()
        self._cache: dict = {}
        self._spent: dict = {}            # market -> (minute, weight this page asked for)
        self._seen: dict = {}             # market -> (minute, weight the exchange reported for this address)
        self._blocked: dict = {}          # market -> datetime until which nothing is asked
        self.calls = 0

    # ── the one door out ────────────────────────────────────────────────
    def _get(self, market: str, what: str, params: dict | None, weight: int):
        if market not in MARKETS or not self._hosts.get(market):
            raise FeedError("UNREACHABLE", f"no address is configured for {MARKET_LABEL.get(market, market)}")
        now = self._clock()
        minute = int(now.timestamp() // 60)
        left = 60 - now.second
        with self._lock:
            until = self._blocked.get(market)
            if until and now < until:
                wait = (until - now).total_seconds()
                raise FeedError("BLOCKED", f"{MARKET_LABEL[market]} told this server to wait; nothing is asked for another {wait:.0f} s", wait)
            spent = self._spent.get(market, (minute, 0))
            spent = spent if spent[0] == minute else (minute, 0)
            if spent[1] + weight > BUDGET[market]:
                raise FeedError("LIMIT", f"this page's own limit ({BUDGET[market]} request weight a minute on {MARKET_LABEL[market]}) is used; "
                                         f"it reads again in {left} s", left)
            seen = self._seen.get(market)
            if seen and seen[0] == minute and seen[1] + weight > HEADROOM[market]:
                raise FeedError("LIMIT", f"{MARKET_LABEL[market]} counts {seen[1]} request weight from this server this minute; the page waits "
                                         f"{left} s so the scanner is not held up", left)
            self._spent[market] = (minute, spent[1] + weight)
        last: FeedError | None = None
        path = PATHS[market][what]
        for host in self._hosts[market]:
            name = host.split("//", 1)[-1]
            try:
                resp = self._client.get(host + path, params=params)
            except httpx.TimeoutException:
                last = FeedError("UNREACHABLE", f"{name} did not answer in {TIMEOUT_S:g} s")
                continue
            except httpx.HTTPError as exc:
                last = FeedError("UNREACHABLE", f"{name} could not be reached ({type(exc).__name__})")
                continue
            self.calls += 1
            used = resp.headers.get("x-mbx-used-weight-1m")
            if used is not None:
                try:
                    with self._lock:
                        self._seen[market] = (int(self._clock().timestamp() // 60), int(used))
                except ValueError:
                    pass
            code = resp.status_code
            if code == 200:
                try:
                    return resp.json()
                except ValueError:
                    raise FeedError("PARSE", f"{name} answered {path} with something that is not JSON")
            if code in (429, 418):
                wait = _f(resp.headers.get("retry-after")) or (60.0 if code == 429 else 120.0)
                with self._lock:
                    self._blocked[market] = self._clock() + timedelta(seconds=wait)
                raise FeedError("BLOCKED", f"{name} answered HTTP {code}: wait {wait:.0f} s. This page asks nothing on {MARKET_LABEL[market]} until then.", wait)
            if code == 400:
                try:
                    bcode = resp.json().get("code")
                except ValueError:
                    bcode = None
                if bcode in INVALID_CODES:
                    raise FeedError("INVALID_SYMBOL", f"{MARKET_LABEL[market]} does not list this symbol")
                raise FeedError("HTTP", f"{name} refused the question (HTTP 400, code {bcode})")
            if code in (403, 451):
                last = FeedError("REFUSED", f"{name} does not serve this server's address (HTTP {code})")
                continue
            if 500 <= code < 600:
                last = FeedError("UNREACHABLE", f"{name} answered HTTP {code}")
                continue
            raise FeedError("HTTP", f"{name} answered HTTP {code}")
        raise last or FeedError("UNREACHABLE", "no answer")

    # ── seconds of memory ───────────────────────────────────────────────
    def _cached(self, key: tuple, ttl: float, make):
        now = self._clock()
        with self._lock:
            hit = self._cache.get(key)
            if hit and hit[0] > now:
                return hit[1], hit[2]
        value = make()
        with self._lock:
            self._cache[key] = (now + timedelta(seconds=ttl), value, now)
            while len(self._cache) > MAX_CACHE:
                self._cache.pop(min(self._cache, key=lambda k: self._cache[k][2]))
        return value, now

    # ── questions ───────────────────────────────────────────────────────
    def klines(self, market: str, symbol: str, tf: str, limit: int) -> tuple[list[Candle], datetime]:
        """The newest `limit` bars as the exchange holds them, oldest first; the last one may still be FORMING. With the
        moment they were read."""
        if tf not in INTERVALS:
            raise FeedError("HTTP", f"timeframe {tf} is not read here")
        limit = max(1, min(int(limit), 1000))

        def make():
            js = self._get(market, "klines", {"symbol": symbol, "interval": tf, "limit": limit}, WEIGHT[market]["klines"])
            rec, out = self._clock(), []
            try:
                for k in js:
                    out.append(Candle(symbol=symbol, tf=tf, open_time=_dt(k[0]), close_time=_dt(k[6]) + timedelta(milliseconds=1),
                                      open=float(k[1]), high=float(k[2]), low=float(k[3]), close=float(k[4]), volume=float(k[5]),
                                      quote_volume=_f(k[7]), n_trades=int(k[8]) if k[8] is not None else None,
                                      taker_buy_base=_f(k[9]), taker_buy_quote=_f(k[10]), received_at=rec))
            except (IndexError, TypeError, ValueError, KeyError):
                raise FeedError("PARSE", f"a bar of {symbol} {tf} is not in the shape Binance documents")
            return out
        return self._cached((market, "k", symbol, tf, limit), TTL_BARS, make)

    def ticker(self, market: str, symbol: str) -> Ticker24h:
        def make():
            t = self._get(market, "ticker", {"symbol": symbol}, WEIGHT[market]["ticker"])
            return self._ticker(t)
        return self._cached((market, "t", symbol), TTL_QUOTE, make)[0]

    def _ticker(self, t: dict) -> Ticker24h:
        return Ticker24h(symbol=t.get("symbol", ""), last_price=_f(t.get("lastPrice")), price_change_pct=_f(t.get("priceChangePercent")),
                         high=_f(t.get("highPrice")), low=_f(t.get("lowPrice")), base_volume=_f(t.get("volume")), quote_volume=_f(t.get("quoteVolume")),
                         n_trades=int(t["count"]) if t.get("count") is not None else None,
                         open_time=_dt(t["openTime"]) if t.get("openTime") else None, close_time=_dt(t["closeTime"]) if t.get("closeTime") else None,
                         received_at=self._clock())

    def book(self, market: str, symbol: str) -> BookTicker:
        def make():
            b = self._get(market, "book", {"symbol": symbol}, WEIGHT[market]["book"])
            return BookTicker(symbol=symbol, bid=_f(b.get("bidPrice")), bid_qty=_f(b.get("bidQty")), ask=_f(b.get("askPrice")),
                              ask_qty=_f(b.get("askQty")), received_at=self._clock())
        return self._cached((market, "b", symbol), TTL_QUOTE, make)[0]

    def info(self, market: str, symbol: str) -> dict:
        """The exchange's own facts about one symbol: tick size, status, base and quote. {} when it has none."""
        def one(s: dict) -> dict:
            tick = next((_f(f.get("tickSize")) for f in s.get("filters", []) if f.get("filterType") == "PRICE_FILTER"), None)
            return {"tick": tick if tick and tick > 0 else None, "status": s.get("status") or "", "base": s.get("baseAsset") or "",
                    "quote": s.get("quoteAsset") or ""}

        def make():
            js = self._get(market, "info", {"symbol": symbol}, WEIGHT[market]["info"])
            rows = [s for s in js.get("symbols", []) if s.get("symbol") == symbol]
            return one(rows[0]) if rows else {}
        return self._cached((market, "i", symbol), TTL_INFO, make)[0]

    def tickers(self, market: str) -> tuple[list[Ticker24h], datetime]:
        """Every symbol's 24-hour ticker in one question, with the moment it was read."""
        def make():
            js = self._get(market, "ticker", None, WEIGHT[market]["tickers"])
            if not isinstance(js, list):
                raise FeedError("PARSE", "the ticker list is not a list")
            return [self._ticker(t) for t in js if isinstance(t, dict) and t.get("symbol")]
        return self._cached((market, "T"), TTL_LIST, make)


_feed: ViewerFeed | None = None
_feed_lock = threading.Lock()


def get_feed() -> ViewerFeed:
    """The one reader of this process, on the addresses the scanner's settings name."""
    global _feed
    with _feed_lock:
        if _feed is None:
            from cryptohunter.settings import CryptoHunterSettings
            s = CryptoHunterSettings()
            ok = lambda u: u if (u or "").startswith("https://") else ""        # noqa: E731
            _feed = ViewerFeed(spot_url=ok(getattr(s, "binance_base_url", "")) or "https://data-api.binance.vision",
                               spot_fallback=ok(getattr(s, "binance_fallback_url", "")) or "https://api.binance.com")
        return _feed
