"""A stand-in for Binance's public market data, for the any-asset viewer's tests (v5.304). MADE-UP bars from a fixed
formula: never data, never shown outside a test. One `httpx.MockTransport` answers the four questions the viewer asks
and counts them. A question that is not a SPOT market-data path gets no answer (and a test counts that none is asked)."""
from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone

import httpx

from cryptohunter.clock import TF_MINUTES

KNOWN = {"spot": {"BTCUSDT": 60000.0, "ETHUSDT": 3000.0, "PAXGUSDT": 2600.0, "XAUTUSDT": 2605.0, "SOLUSDT": 150.0, "THINUSDT": 0.012},
         "other": {}}


def price(base: float, t: datetime, trend: float = 0.00002) -> float:
    m = t.timestamp() / 60.0
    return base * (1 + trend * (m % 20000) / 5) * (1 + 0.012 * math.sin(m / 180.0) + 0.004 * math.sin(m / 23.0))


def kline(base: float, start: datetime, mins: int) -> list:
    o, c = price(base, start), price(base, start + timedelta(minutes=mins))
    hi, lo = max(o, c) * 1.0012, min(o, c) * 0.9988
    vol = 100.0 + 40.0 * math.sin(start.timestamp() / 3600.0)
    ms = int(start.timestamp() * 1000)
    return [ms, f"{o:.8f}", f"{hi:.8f}", f"{lo:.8f}", f"{c:.8f}", f"{vol:.4f}", ms + mins * 60000 - 1, f"{vol * c:.4f}", 321, f"{vol * 0.55:.4f}",
            f"{vol * 0.55 * c:.4f}", "0"]


class FakeBinance:
    def __init__(self, now: datetime, fail: dict | None = None, used_weight: int | None = None):
        self.now, self.fail, self.used_weight = now, dict(fail or {}), used_weight
        self.asked: list[tuple[str, str, dict]] = []

    def client(self) -> httpx.Client:
        return httpx.Client(transport=httpx.MockTransport(self._answer))

    def _market(self, request) -> str:
        return "spot" if request.url.path.startswith("/api/v3/") else "other"

    def _answer(self, request: httpx.Request) -> httpx.Response:
        market, path, q = self._market(request), request.url.path, dict(request.url.params)
        self.asked.append((market, path, q))
        what = path.rsplit("/", 1)[-1]
        headers = {} if self.used_weight is None else {"x-mbx-used-weight-1m": str(self.used_weight)}
        f = self.fail.get((market, what)) or self.fail.get((request.url.host, what))
        if f:
            return httpx.Response(f[0], json=f[1] if len(f) > 1 else {}, headers={**headers, **(f[2] if len(f) > 2 else {})})
        known = KNOWN[market]
        sym = q.get("symbol")
        if sym is not None and sym not in known:
            return httpx.Response(400, json={"code": -1121, "msg": "Invalid symbol."}, headers=headers)
        if what == "klines":
            mins, n = TF_MINUTES[q["interval"]], int(q["limit"])
            first = datetime.fromtimestamp((int(self.now.timestamp()) // (mins * 60)) * mins * 60, tz=timezone.utc) - timedelta(minutes=mins * (n - 1))
            return httpx.Response(200, json=[kline(known[sym], first + timedelta(minutes=mins * i), mins) for i in range(n)], headers=headers)
        if what == "24hr":
            def one(s):
                p = price(known[s], self.now)
                return {"symbol": s, "lastPrice": f"{p:.8f}", "priceChangePercent": "1.25", "highPrice": f"{p * 1.02:.8f}", "lowPrice": f"{p * 0.97:.8f}",
                        "volume": "1000", "quoteVolume": f"{p * 1000:.2f}", "count": 0 if s == "THINUSDT" else 5000,
                        "openTime": int((self.now - timedelta(days=1)).timestamp() * 1000), "closeTime": int(self.now.timestamp() * 1000)}
            return httpx.Response(200, json=one(sym) if sym else [one(s) for s in known], headers=headers)
        if what == "bookTicker":
            p = price(known[sym], self.now)
            return httpx.Response(200, json={"symbol": sym, "bidPrice": f"{p * 0.9999:.8f}", "bidQty": "2", "askPrice": f"{p * 1.0001:.8f}", "askQty": "3"}, headers=headers)
        if what == "exchangeInfo":
            def one(s):
                return {"symbol": s, "status": "TRADING", "baseAsset": s[:-4], "quoteAsset": "USDT",
                        "filters": [{"filterType": "PRICE_FILTER", "tickSize": "0.01000000" if known[s] > 10 else "0.00000100"}]}
            return httpx.Response(200, json={"symbols": [one(sym)] if sym else [one(s) for s in known]}, headers=headers)
        return httpx.Response(404, json={}, headers=headers)
