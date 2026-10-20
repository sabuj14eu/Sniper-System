"""Recorded JSON as a provider — replay a real day with no network.

Layout of `fixture_dir`:
  market_status.json          {"market": "open", "serverTime": "...", "earlyHours": false, "afterHours": false}
  tickers.json                [{"ticker","name","type","primary_exchange","active"}]
  grouped/<YYYY-MM-DD>.json   {"results": [{"T","o","h","l","c","v","vw","n","t"}]}
  snapshot.json               {"tickers": [ ...vendor shape... ]}
  bars/<SYMBOL>_<tf>.json     {"results": [{"t","o","h","l","c","v","vw","n"}]}

The shapes are the vendor's, so a recording made with `scripts` later
replays through the same parser as the live adapter.
"""
from __future__ import annotations

import json
from datetime import date, datetime, timezone
from pathlib import Path

from stockhunter.provider.base import Bar, MarketStatus, ProviderError, Snapshot, TickerRef
from stockhunter.provider.massive import _utc_ms, _utc_ns


class FixtureProvider:
    name = "fixture"

    def __init__(self, fixture_dir: str, delay_min: int = 15):
        if not fixture_dir:
            raise ProviderError("CONFIG", "BB_STOCKHUNTER_FIXTURE_DIR is empty — fixture provider NOT CONFIGURED")
        self.dir = Path(fixture_dir)
        self.delay_min = int(delay_min)
        self._calls = 0

    prefers_many = False

    def calls_made(self) -> int:
        return self._calls

    def aggregates_many(self, symbols, tf, start, end):
        from stockhunter.provider.base import aggregates_many_default

        return aggregates_many_default(self, symbols, tf, start, end)

    def _read(self, rel: str) -> dict | list:
        self._calls += 1
        p = self.dir / rel
        if not p.exists():
            raise ProviderError("EMPTY", f"fixture missing: {rel}", rel)
        try:
            return json.loads(p.read_text())
        except ValueError as exc:
            raise ProviderError("PARSE", f"fixture unreadable: {rel}: {exc}", rel)

    def market_status(self) -> MarketStatus:
        try:
            j = self._read("market_status.json")
        except ProviderError:
            return MarketStatus(None, None)
        st = None
        try:
            st = datetime.fromisoformat(str(j.get("serverTime")).replace("Z", "+00:00"))
        except (TypeError, ValueError):
            pass
        return MarketStatus(j.get("market"), st, j.get("earlyHours"), j.get("afterHours"), raw=j)

    def tickers(self) -> list[TickerRef]:
        return [TickerRef(t["ticker"], t.get("name", ""), t.get("type", ""), t.get("primary_exchange", ""),
                          bool(t.get("active", True))) for t in self._read("tickers.json")]

    def grouped_daily(self, d: date) -> list[Bar]:
        try:
            j = self._read(f"grouped/{d.isoformat()}.json")
        except ProviderError:
            return []
        return [Bar(r["T"], "1d", _utc_ms(r["t"]), r["o"], r["h"], r["l"], r["c"], r.get("v", 0.0), r.get("vw"), r.get("n"))
                for r in j.get("results", [])]

    def snapshot_all(self) -> list[Snapshot]:
        j = self._read("snapshot.json")
        out = []
        for t in j.get("tickers", []):
            day, prev, last, mn = t.get("day") or {}, t.get("prevDay") or {}, t.get("lastTrade") or {}, t.get("min") or {}
            price = last.get("p") if last.get("p") is not None else mn.get("c")
            pts = _utc_ns(last["t"]) if last.get("t") else (_utc_ms(mn["t"]) if mn.get("t") else None)
            out.append(Snapshot(t.get("ticker", ""), price, pts, day.get("o"), day.get("h"), day.get("l"),
                                day.get("v"), prev.get("c"), prev.get("v")))
        return out

    def aggregates(self, symbol: str, tf: str, start: datetime, end: datetime) -> list[Bar]:
        try:
            j = self._read(f"bars/{symbol}_{tf}.json")
        except ProviderError:
            return []
        out = []
        for r in j.get("results", []):
            ts = _utc_ms(r["t"])
            if start <= ts <= end:
                out.append(Bar(symbol, tf, ts, r["o"], r["h"], r["l"], r["c"], r.get("v", 0.0), r.get("vw"), r.get("n")))
        return out
