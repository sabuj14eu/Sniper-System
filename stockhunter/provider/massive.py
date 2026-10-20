"""Massive (formerly Polygon.io) REST adapter — Stocks Starter tier.

Endpoints used (all GET, all read):
  /v1/marketstatus/now
  /v3/reference/tickers?market=stocks&active=true          (paginated)
  /v2/aggs/grouped/locale/us/market/stocks/{date}?adjusted=true
  /v2/snapshot/locale/us/markets/stocks/tickers
  /v2/aggs/ticker/{sym}/range/{n}/{span}/{from}/{to}?adjusted=true&sort=asc&limit=50000

Limitations carried into the data (plan §15.2): 15-minute delay on
Starter (`delay_min`), no earnings calendar, snapshot fields absent for
a symbol that has not traded, halts = no new bars. A 429 or 5xx retries
with backoff and is raised as ProviderError so the cycle records it;
nothing here guesses a value for a call that failed.

The API key travels in the `Authorization: Bearer` header, NEVER on the
query string: a URL is what every HTTP library logs, and the first
deploy printed `apiKey=…` in the container log (Iron Rule 4). A 401 or
403 is raised as AUTH — "the provider rejected the key" — not as a
generic HTTP error.
"""
from __future__ import annotations

import time
from datetime import date, datetime, timedelta, timezone

import httpx

from stockhunter.provider.base import Bar, MarketStatus, ProviderError, Snapshot, TickerRef

BACKOFF_S = (1.0, 3.0, 8.0)


def _utc_ms(ms: int | float | None) -> datetime | None:
    if ms is None:
        return None
    return datetime.fromtimestamp(float(ms) / 1000.0, tz=timezone.utc)


def _utc_ns(ns: int | float | None) -> datetime | None:
    if ns is None:
        return None
    return datetime.fromtimestamp(float(ns) / 1e9, tz=timezone.utc)


class MassiveProvider:
    name = "massive"

    def __init__(self, api_key: str, base_url: str = "https://api.polygon.io", delay_min: int = 15,
                 timeout: float = 20.0, client: httpx.Client | None = None):
        if not api_key:
            raise ProviderError("CONFIG", "BB_STOCKHUNTER_MASSIVE_API_KEY is empty — provider NOT CONFIGURED")
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.delay_min = int(delay_min)
        self.timeout = timeout
        self._client = client or httpx.Client(timeout=timeout)
        self._client.headers["Authorization"] = f"Bearer {api_key}"
        self._calls = 0

    prefers_many = False

    def calls_made(self) -> int:
        return self._calls

    def aggregates_many(self, symbols, tf, start, end):
        from stockhunter.provider.base import aggregates_many_default

        return aggregates_many_default(self, symbols, tf, start, end)

    # ── transport ────────────────────────────────────────────────────────
    def _get(self, path: str, params: dict | None = None) -> dict:
        params = dict(params or {})
        url = path if path.startswith("http") else f"{self.base_url}{path}"
        endpoint = path.split("?")[0].replace(self.base_url, "")
        last: ProviderError | None = None
        for attempt, wait in enumerate((0.0,) + BACKOFF_S):
            if wait:
                time.sleep(wait)
            self._calls += 1
            try:
                r = self._client.get(url, params=params)
            except httpx.TimeoutException as exc:
                last = ProviderError("TIMEOUT", f"{type(exc).__name__}", endpoint)
                continue
            except httpx.HTTPError as exc:
                last = ProviderError("HTTP_ERROR", f"{type(exc).__name__}: {str(exc)[:120]}", endpoint)
                continue
            if r.status_code in (401, 403):
                raise ProviderError("AUTH", f"provider rejected the API key ({r.status_code}) — "
                                            "BB_STOCKHUNTER_MASSIVE_API_KEY is wrong or not set", endpoint, r.status_code)
            if r.status_code == 429:
                last = ProviderError("RATE_LIMIT", "429 from provider", endpoint, 429)
                continue
            if r.status_code >= 500:
                last = ProviderError("HTTP_ERROR", f"{r.status_code} from provider", endpoint, r.status_code)
                continue
            if r.status_code != 200:
                raise ProviderError("HTTP_ERROR", f"{r.status_code} from provider", endpoint, r.status_code)
            try:
                return r.json()
            except ValueError:
                raise ProviderError("PARSE", "non-JSON body", endpoint, r.status_code)
        assert last is not None
        raise last

    # ── contract ─────────────────────────────────────────────────────────
    def market_status(self) -> MarketStatus:
        try:
            j = self._get("/v1/marketstatus/now")
        except ProviderError:
            return MarketStatus(None, None, raw={"error": "unavailable"})
        st = None
        try:
            st = datetime.fromisoformat(str(j.get("serverTime")).replace("Z", "+00:00"))
        except (TypeError, ValueError):
            st = None
        return MarketStatus(j.get("market"), st, j.get("earlyHours"), j.get("afterHours"), raw=j)

    def tickers(self) -> list[TickerRef]:
        out: list[TickerRef] = []
        j = self._get("/v3/reference/tickers", {"market": "stocks", "active": "true", "limit": 1000})
        while True:
            for t in j.get("results", []) or []:
                out.append(TickerRef(symbol=t.get("ticker", ""), name=t.get("name", "") or "",
                                     type=t.get("type", "") or "", exchange=t.get("primary_exchange", "") or "",
                                     active=bool(t.get("active", True))))
            nxt = j.get("next_url")
            if not nxt:
                break
            j = self._get(nxt)
        return out

    def grouped_daily(self, d: date) -> list[Bar]:
        j = self._get(f"/v2/aggs/grouped/locale/us/market/stocks/{d.isoformat()}", {"adjusted": "true"})
        out: list[Bar] = []
        for r in j.get("results", []) or []:
            ts = _utc_ms(r.get("t"))
            if ts is None:
                continue
            out.append(Bar(r.get("T", ""), "1d", ts, r["o"], r["h"], r["l"], r["c"], r.get("v", 0.0),
                           r.get("vw"), r.get("n")))
        return out

    def snapshot_all(self) -> list[Snapshot]:
        j = self._get("/v2/snapshot/locale/us/markets/stocks/tickers")
        out: list[Snapshot] = []
        for t in j.get("tickers", []) or []:
            day = t.get("day") or {}
            prev = t.get("prevDay") or {}
            last = t.get("lastTrade") or {}
            mn = t.get("min") or {}
            price = last.get("p") if last.get("p") is not None else mn.get("c")
            pts = _utc_ns(last.get("t")) if last.get("t") else _utc_ms(mn.get("t"))
            if mn.get("t") and not last.get("t"):
                pts = _utc_ms(mn["t"]) + timedelta(minutes=1)
            out.append(Snapshot(t.get("ticker", ""), price, pts, day.get("o"), day.get("h"), day.get("l"),
                                day.get("v"), prev.get("c"), prev.get("v")))
        return out

    def aggregates(self, symbol: str, tf: str, start: datetime, end: datetime) -> list[Bar]:
        mult, span = {"5m": (5, "minute"), "1d": (1, "day")}[tf]
        f = int(start.timestamp() * 1000) if tf == "5m" else start.date().isoformat()
        t = int(end.timestamp() * 1000) if tf == "5m" else end.date().isoformat()
        j = self._get(f"/v2/aggs/ticker/{symbol}/range/{mult}/{span}/{f}/{t}",
                      {"adjusted": "true", "sort": "asc", "limit": 50000})
        out: list[Bar] = []
        for r in j.get("results", []) or []:
            ts = _utc_ms(r.get("t"))
            if ts is None:
                continue
            out.append(Bar(symbol, tf, ts, r["o"], r["h"], r["l"], r["c"], r.get("v", 0.0), r.get("vw"), r.get("n")))
        return out
