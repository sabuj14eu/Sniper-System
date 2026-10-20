"""Alpaca Market Data adapter — the FREE provider (Basic plan, 5.165).

Why this one (docs/STOCK_HUNTER_FREE_DATA.md): the Basic plan costs
nothing and serves the consolidated SIP tape for anything older than
15 minutes. HOW THE DELAY WORKS ON THIS PLAN (learned on the box,
5.168): there is no `delayed_sip` feed value — the data host answers
`400 invalid feed` — the delay is enforced by REFUSING SIP requests that
reach into the last 15 minutes. So this adapter asks for `feed=sip`
with every request's `end` clipped to now − 16 min, and builds the
snapshot from bars (today's partial daily bar, plus closed 5-minute
bars for the witnesses) instead of from the latest-trade endpoint,
which the plan withholds. The IEX feed is real time but IEX-only volume
(a small share of the tape); `BB_STOCKHUNTER_ALPACA_FEED=iex` allows it
and every row then says so. 200 calls per minute; this adapter counts
its calls and sleeps before the limit.

Endpoints (all GET):
  data   https://data.alpaca.markets/v2/stocks/snapshots?symbols=…&feed=…
         https://data.alpaca.markets/v2/stocks/bars?symbols=…&timeframe=5Min|1Day&start&end&limit=10000&feed=…&adjustment=split&sort=asc
  trading https://paper-api.alpaca.markets/v2/assets?status=active&asset_class=us_equity
          https://paper-api.alpaca.markets/v2/clock

Credentials travel in the APCA-API-KEY-ID / APCA-API-SECRET-KEY headers,
never on a URL (Iron Rule 4). Alpaca's asset list has no ETF field, so
a fund is recognised by its NAME (heuristic) and the universe row says
so; the witnesses SPY and QQQ are named explicitly.
"""
from __future__ import annotations

import re
import time
from collections import deque
from datetime import date, datetime, timedelta, timezone

import httpx

from stockhunter.clock import ET, session_bounds
from stockhunter.provider.base import Bar, MarketStatus, ProviderError, Snapshot, TickerRef

DATA_URL = "https://data.alpaca.markets"
TRADING_URL = "https://paper-api.alpaca.markets"
FEEDS = ("sip", "iex")
# sip on the Basic plan = the consolidated tape with the last 15 minutes
# withheld; requests are clipped to now − CLIP_MIN so none is refused.
FEED_DELAY = {"sip": 15, "iex": 0}
CLIP_MIN = {"sip": 16, "iex": 0}
FEED_NOTE = {"sip": "consolidated SIP tape; the last 15 minutes are withheld on the Basic plan (requests end at now − 16 min)",
             "iex": "IEX only — real time, but IEX volume is a small share of the tape"}
EXCHANGE_MIC = {"NYSE": "XNYS", "NASDAQ": "XNAS", "ARCA": "ARCX", "AMEX": "XASE", "BATS": "BATS", "OTC": "OTC"}
FUND_WORDS = re.compile(r"\b(ETF|ETN|ETFs|Fund|Funds|Trust Series|iShares|SPDR|Vanguard|ProShares|Direxion|"
                        r"Invesco|WisdomTree|VanEck|Global X|ARK |Index|Bitcoin Trust|Ether Trust|"
                        r"Shares Trust|Strategy Trust|Leveraged|Inverse|2X|3X)\b", re.I)
SNAPSHOT_BATCH = 100
BARS_BATCH = 200
PAGE_LIMIT = 10000
RATE_PER_MIN = 190


def _iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _ts(s: str | None) -> datetime | None:
    if not s:
        return None
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(timezone.utc)
    except ValueError:
        return None


def _bar(symbol: str, tf: str, r: dict) -> Bar | None:
    ts = _ts(r.get("t"))
    if ts is None:
        return None
    if tf == "1d":
        # Alpaca stamps a daily bar at 04:00 New York; the store keys daily bars at the session open.
        ts = session_bounds(ts.astimezone(ET).date())[0]
    return Bar(symbol, tf, ts, r["o"], r["h"], r["l"], r["c"], r.get("v", 0.0), r.get("vw"), r.get("n"))


class AlpacaProvider:
    name = "alpaca"
    prefers_many = True

    def __init__(self, key: str, secret: str, feed: str = "sip", data_url: str = DATA_URL,
                 trading_url: str = TRADING_URL, timeout: float = 20.0, client: httpx.Client | None = None,
                 sleep=time.sleep):
        if not key or not secret:
            raise ProviderError("CONFIG", "BB_STOCKHUNTER_ALPACA_KEY / _SECRET are empty — provider NOT CONFIGURED")
        if feed not in FEEDS:
            raise ProviderError("CONFIG", f"BB_STOCKHUNTER_ALPACA_FEED must be one of {FEEDS}, not {feed!r}")
        self.feed = feed
        self.delay_min = FEED_DELAY[feed]
        self.clip_min = CLIP_MIN[feed]
        self.feed_note = FEED_NOTE[feed]
        self.data_url = data_url.rstrip("/")
        self.trading_url = trading_url.rstrip("/")
        self._client = client or httpx.Client(timeout=timeout)
        self._client.headers["APCA-API-KEY-ID"] = key
        self._client.headers["APCA-API-SECRET-KEY"] = secret
        self._calls = 0
        self._stamps: deque = deque()
        self._sleep = sleep

    def calls_made(self) -> int:
        return self._calls

    # ── transport ────────────────────────────────────────────────────────
    def _throttle(self) -> None:
        now = time.monotonic()
        while self._stamps and now - self._stamps[0] > 60:
            self._stamps.popleft()
        if len(self._stamps) >= RATE_PER_MIN:
            self._sleep(max(0.0, 60 - (now - self._stamps[0]) + 0.2))
        self._stamps.append(time.monotonic())

    def _get(self, url: str, params: dict | None = None) -> dict | list:
        endpoint = url.replace(self.data_url, "").replace(self.trading_url, "").split("?")[0]
        last: ProviderError | None = None
        for wait in (0.0, 1.0, 3.0, 8.0):
            if wait:
                self._sleep(wait)
            self._throttle()
            self._calls += 1
            try:
                r = self._client.get(url, params=params)
            except httpx.TimeoutException as exc:
                last = ProviderError("TIMEOUT", type(exc).__name__, endpoint)
                continue
            except httpx.HTTPError as exc:
                last = ProviderError("HTTP_ERROR", f"{type(exc).__name__}: {str(exc)[:120]}", endpoint)
                continue
            if r.status_code in (401, 403):
                raise ProviderError("AUTH", f"Alpaca rejected the credentials ({r.status_code}) — "
                                            "BB_STOCKHUNTER_ALPACA_KEY / _SECRET are wrong, or this feed is not on "
                                            "your plan", endpoint, r.status_code)
            if r.status_code == 429:
                last = ProviderError("RATE_LIMIT", "429 from Alpaca", endpoint, 429)
                continue
            if r.status_code >= 500:
                last = ProviderError("HTTP_ERROR", f"{r.status_code} from Alpaca", endpoint, r.status_code)
                continue
            if r.status_code != 200:
                detail = ""
                try:
                    detail = str(r.json().get("message", ""))[:160]
                except ValueError:
                    pass
                raise ProviderError("HTTP_ERROR", f"{r.status_code} from Alpaca {detail}", endpoint, r.status_code)
            try:
                return r.json()
            except ValueError:
                raise ProviderError("PARSE", "non-JSON body", endpoint, r.status_code)
        assert last is not None
        raise last

    # ── contract ─────────────────────────────────────────────────────────
    def market_status(self) -> MarketStatus:
        try:
            j = self._get(f"{self.trading_url}/v2/clock")
        except ProviderError:
            return MarketStatus(None, None, raw={"error": "unavailable"})
        is_open = bool(j.get("is_open"))
        # Alpaca's clock knows open/closed only. "closed-or-extended" lets the
        # calendar name the extended tier while still contradicting a
        # calendar that claims REGULAR.
        return MarketStatus("open" if is_open else "closed-or-extended", _ts(j.get("timestamp")), raw=j)

    def tickers(self) -> list[TickerRef]:
        j = self._get(f"{self.trading_url}/v2/assets", {"status": "active", "asset_class": "us_equity"})
        out: list[TickerRef] = []
        for a in j or []:
            sym = a.get("symbol", "")
            name = a.get("name", "") or ""
            if not sym or not a.get("tradable", False):
                continue
            kind = "ETF?" if FUND_WORDS.search(name) else "CS"
            out.append(TickerRef(sym, name, kind, EXCHANGE_MIC.get(a.get("exchange", ""), a.get("exchange", "")), True))
        return out

    def grouped_daily(self, d: date) -> list[Bar]:
        """One day for every tradable symbol — many batched calls. The
        universe builder prefers aggregates_many over this."""
        syms = [t.symbol for t in self.tickers()]
        lo, hi = session_bounds(d)
        out: list[Bar] = []
        for sym, bars in self.aggregates_many(syms, "1d", lo, hi).items():
            out.extend(bars)
        return out

    def _clip(self, end: datetime) -> datetime:
        limit = datetime.now(timezone.utc) - timedelta(minutes=self.clip_min)
        return min(end, limit) if self.clip_min else end

    def snapshot_all(self, symbols: list[str] | None = None) -> list[Snapshot]:
        """Built from BARS, not from the latest-trade endpoint the Basic
        plan withholds: today's partial daily bar (open, high, low, last
        close, volume so far) and yesterday's daily bar (prev close,
        prev volume). For the witnesses (SPY, QQQ) the closed 5-minute
        bars give a real `price_ts`; for every other symbol `price_ts`
        is None and the scanner measures freshness from the survivor's
        own 5-minute bars, never from this snapshot."""
        from stockhunter import WITNESSES
        from stockhunter.clock import previous_trading_day, to_et

        syms = symbols if symbols is not None else [t.symbol for t in self.tickers()]
        now = datetime.now(timezone.utc)
        end = self._clip(now)
        today = to_et(end).date()
        prev = previous_trading_day(today)
        start = datetime(prev.year, prev.month, prev.day, 0, 0, tzinfo=ET).astimezone(timezone.utc)
        daily = self.aggregates_many(syms, "1d", start, end)
        wit = [w for w in WITNESSES if w in syms]
        wit_bars = self.aggregates_many(wit, "5m", end - timedelta(hours=8), end) if wit else {}
        out: list[Snapshot] = []
        for sym in syms:
            bars = sorted(daily.get(sym, []), key=lambda b: b.ts)
            today_bar = next((b for b in bars if to_et(b.ts).date() == today), None)
            prev_bar = next((b for b in reversed(bars) if to_et(b.ts).date() < today), None)
            price = today_bar.close if today_bar else None
            pts = None
            wb = wit_bars.get(sym) or []
            if wb:
                price = wb[-1].close
                pts = wb[-1].ts + timedelta(minutes=5)
            out.append(Snapshot(sym, price, pts, today_bar.open if today_bar else None, today_bar.high if today_bar else None,
                                today_bar.low if today_bar else None, today_bar.volume if today_bar else None,
                                prev_bar.close if prev_bar else None, prev_bar.volume if prev_bar else None))
        return out

    def aggregates_many(self, symbols: list[str], tf: str, start: datetime, end: datetime) -> dict[str, list[Bar]]:
        timeframe = {"5m": "5Min", "1d": "1Day"}[tf]
        end = self._clip(end)
        if tf == "1d":
            # Alpaca stamps a daily bar at 04:00 New York. A request that
            # starts at the session open misses the FIRST day's bar every
            # time (5.170: 7,099 symbols refused for "only 19 daily bars").
            from stockhunter.clock import to_et

            d0 = to_et(start).date()
            start = datetime(d0.year, d0.month, d0.day, 0, 0, tzinfo=ET).astimezone(timezone.utc)
        if end <= start:
            return {s: [] for s in symbols}
        out: dict[str, list[Bar]] = {s: [] for s in symbols}
        for i in range(0, len(symbols), BARS_BATCH):
            batch = symbols[i:i + BARS_BATCH]
            params = {"symbols": ",".join(batch), "timeframe": timeframe, "start": _iso(start), "end": _iso(end),
                      "limit": PAGE_LIMIT, "feed": self.feed, "adjustment": "split", "sort": "asc"}
            token = None
            for _page in range(200):
                if token:
                    params["page_token"] = token
                j = self._get(f"{self.data_url}/v2/stocks/bars", params)
                for sym, rows in ((j or {}).get("bars") or {}).items():
                    for r in rows or []:
                        b = _bar(sym, tf, r)
                        if b is not None:
                            out.setdefault(sym, []).append(b)
                token = (j or {}).get("next_page_token")
                if not token:
                    break
        return out

    def aggregates(self, symbol: str, tf: str, start: datetime, end: datetime) -> list[Bar]:
        return self.aggregates_many([symbol], tf, start, end).get(symbol, [])
