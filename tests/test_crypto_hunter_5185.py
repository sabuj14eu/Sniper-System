"""v5.185 — CRYPTO HUNTER, part 1: isolation and DATA INTEGRITY (spec §1, §2, §17 "Data integrity").

The package observes a market and never touches one; stale, forming, gapped, duplicated or broken candles never
become a positive; one clock is not a clock; a dead feed is a recorded fault, never a quiet market.
"""
from __future__ import annotations

import ast
import json
import os
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
import pytest

ROOT = Path(__file__).resolve().parents[1]
NOW = datetime(2026, 10, 21, 12, 0, tzinfo=timezone.utc)


def _db():
    from app.database import SessionLocal

    return SessionLocal()


def _settings(**kw):
    from cryptohunter.settings import CryptoHunterSettings

    base = dict(alert_on_synthetic=True, telegram_bot_token="test-token", telegram_chat_id="test-chat", new_per_day_scanner=5, daily_cap=5)
    base.update(kw)
    return CryptoHunterSettings(**base)


def _scan(db, provider, now=NOW, settings=None):
    from cryptohunter.scanner import run_scan

    return run_scan(db, provider, now, settings or _settings())


def _rows(db, run):
    from cryptohunter.models import ChCandidate

    return {c.symbol: c for c in db.query(ChCandidate).filter_by(run_id=run.run_id).all()}


def _wipe(db):
    """Crypto Hunter rows only — never a Stock Hunter table (the sh_* tables are frozen)."""
    from cryptohunter import models as m

    for t in (m.ChAlert, m.ChSignalEvent, m.ChSignal, m.ChCandidate, m.ChBookSnapshot, m.ChScanRun, m.ChOutcome, m.ChProviderEvent, m.ChHeartbeat,
              m.ChUniverse, m.ChCandle, m.ChCoverage, m.ChControl, m.ChBacktestRun):
        db.query(t).delete(synchronize_session=False)
    db.commit()


# ── isolation ───────────────────────────────────────────────────────────

FORBIDDEN_IMPORTS = ("stockhunter", "app.services.bridge", "app.routers.webhooks", "agents", "app.services.mgmt", "app.services.kill_switch",
                     "app.services.desk", "app.services.v7_view", "app.services.brain_status")
ORDER_WORDS = ("place_order", "cancel_order", "new_order", "/api/v3/order", "/sapi/", "apiKey", "X-MBX-APIKEY", "signature=", "HMAC", "withdraw", "marginType", "/fapi/")


def test_the_package_imports_nothing_that_trades_and_sends_no_order():
    files = list((ROOT / "cryptohunter").rglob("*.py"))
    assert len(files) >= 20
    for f in files:
        src = f.read_text()
        tree = ast.parse(src)
        for node in ast.walk(tree):
            names = []
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module]
            for n in names:
                assert not any(n == bad or n.startswith(bad + ".") for bad in FORBIDDEN_IMPORTS), f"{f.name} imports {n}"
        for w in ORDER_WORDS:
            assert w not in src, f"{f.name} carries {w!r}"
    # the Binance adapter calls only public GET market-data paths
    src = (ROOT / "cryptohunter" / "provider" / "binance.py").read_text()
    assert "self._client.get(" in src and ".post(" not in src and ".delete(" not in src and ".put(" not in src
    for path in ("/api/v3/ping", "/api/v3/time", "/api/v3/exchangeInfo", "/api/v3/klines", "/api/v3/depth", "/api/v3/ticker/24hr", "/api/v3/ticker/bookTicker", "/api/v3/aggTrades"):
        assert path in src


def test_the_tables_are_all_new_prefixed_and_carry_no_order_fields():
    from app.database import Base
    from cryptohunter import models as m

    names = [t.name for t in Base.metadata.sorted_tables if t.name.startswith("ch_")]
    assert len(names) >= 18
    for t in Base.metadata.sorted_tables:
        if not t.name.startswith("ch_"):
            continue
        for col in t.columns:
            assert not re.search(r"\b(order_id|ticket|lot|lots|account|api_key|secret|balance)\b", col.name), f"{t.name}.{col.name}"
    assert m.ChSignal.__table__.columns["executable"].default.arg is False
    # Stock Hunter's tables and config are untouched: their row counts never move under a Crypto Hunter scan (below) and the
    # 5.184 freeze pin test guards the file; here the model module is simply not imported by the package
    assert "stockhunter" not in (ROOT / "cryptohunter" / "models.py").read_text()


def test_a_crypto_scan_never_writes_a_stock_hunter_row(client):
    from stockhunter.models import ShAlert, ShCandidate, ShScanRun, ShSignal, ShSubscription
    from cryptohunter.provider.synthetic import SyntheticProvider

    db = _db()
    _wipe(db)
    before = tuple(db.query(t).count() for t in (ShScanRun, ShCandidate, ShSignal, ShAlert, ShSubscription))
    run = _scan(db, SyntheticProvider())
    assert run.status == "COMPLETE"
    after = tuple(db.query(t).count() for t in (ShScanRun, ShCandidate, ShSignal, ShAlert, ShSubscription))
    assert before == after
    db.close()


# ── candles ─────────────────────────────────────────────────────────────

def _c(symbol, tf, open_time, o, h, l, c, vol=10.0, close_time=None):
    from cryptohunter.clock import candle_close
    from cryptohunter.provider.base import Candle

    return Candle(symbol, tf, open_time, close_time or candle_close(open_time, tf), o, h, l, c, vol, vol * c, 10, vol / 2, vol * c / 2)


def test_forming_candles_are_never_stored_and_stale_ones_never_qualify(client):
    from cryptohunter.candles import load_candles, upsert_candles
    from cryptohunter.clock import is_closed, last_closed_open
    from cryptohunter.models import ChCandle
    from cryptohunter.provider.synthetic import SyntheticProvider

    db = _db()
    _wipe(db)
    now = datetime(2026, 10, 21, 12, 3, 20, tzinfo=timezone.utc)
    forming_open = datetime(2026, 10, 21, 12, 0, tzinfo=timezone.utc)
    assert not is_closed(forming_open, "5m", now) and last_closed_open(now, "5m") == forming_open - timedelta(minutes=5)
    rep = upsert_candles(db, [_c("T1USDT", "5m", forming_open - timedelta(minutes=5), 1, 1.1, 0.9, 1.05), _c("T1USDT", "5m", forming_open, 1.05, 1.2, 1.0, 1.1)], "test", now)
    db.commit()
    assert rep["inserted"] == 1 and rep["forming_dropped"] == 1
    assert [r.open_time for r in load_candles(db, "T1USDT", "5m")] == [forming_open - timedelta(minutes=5)]
    # the synthetic provider serves a forming candle last, like the exchange; the scan drops it: no stored candle ends after now
    run = _scan(db, SyntheticProvider())
    assert run.status == "COMPLETE"
    newest = db.query(ChCandle).filter(ChCandle.tf == "5m").order_by(ChCandle.close_time.desc()).first()
    from cryptohunter.clock import aware

    assert aware(newest.close_time) <= NOW
    # STALEUSDT's candles stop three hours before now: STALE_DATA, never a setup
    rows = _rows(db, run)
    assert rows["STALEUSDT"].status == "STALE_DATA" and "min old" in rows["STALEUSDT"].reject_reason
    assert rows["STALEUSDT"].signal_id is None
    db.close()


def test_missing_candles_duplicates_and_broken_candles_are_refused_and_recorded(client):
    from cryptohunter.candles import check_candle, find_duplicates, find_gaps, upsert_candles, validate_coverage
    from cryptohunter.models import ChProviderEvent
    from cryptohunter.provider.synthetic import SyntheticProvider

    db = _db()
    _wipe(db)
    t0 = datetime(2026, 10, 21, 0, 0, tzinfo=timezone.utc)
    good = [_c("T2USDT", "5m", t0 + timedelta(minutes=5 * i), 1, 1.1, 0.9, 1.0) for i in range(10) if i not in (4, 5)]
    n, gaps = find_gaps(good, "5m")
    assert n == 2 and gaps[0]["after"] == (t0 + timedelta(minutes=15)).isoformat()
    assert check_candle(_c("T2USDT", "5m", t0, 1, 0.8, 0.9, 1.0)).startswith("candle integrity: high")
    assert "off the UTC grid" in check_candle(_c("T2USDT", "5m", t0 + timedelta(minutes=2), 1, 1.1, 0.9, 1.0))
    assert "zero volume" in check_candle(_c("T2USDT", "5m", t0, 1, 1.1, 0.9, 1.0, vol=0))
    assert "not open + 5m" in check_candle(_c("T2USDT", "5m", t0, 1, 1.1, 0.9, 1.0, close_time=t0 + timedelta(minutes=7)))
    rep = upsert_candles(db, good + good[:3], "test", NOW)       # a second delivery of the same keys is a duplicate, never an update
    db.commit()
    assert rep["inserted"] == 8 and rep["duplicates"] == 3
    rep2 = upsert_candles(db, [_c("T2USDT", "5m", t0, 2, 2.2, 1.8, 2.0)], "test", NOW)   # same key, different prices: ignored
    db.commit()
    assert rep2["inserted"] == 0 and rep2["duplicates"] == 1
    from cryptohunter.candles import load_candles

    assert load_candles(db, "T2USDT", "5m")[0].open == 1
    cov = validate_coverage(db, "T2USDT", "5m", "test", NOW)
    db.commit()
    assert cov.status == "GAPPED" and cov.n_gaps == 2 and cov.n_candles == 8 and cov.expected_n == 10
    assert find_duplicates(good + good[:1]) == 1
    # in a scan: GAPUSDT (six 5m candles missing) and BADUSDT (high < low) are REJECTED with the sentence, and the pipe's ledger says why
    run = _scan(db, SyntheticProvider())
    rows = _rows(db, run)
    assert rows["GAPUSDT"].status == "REJECTED" and "missing candle" in rows["GAPUSDT"].reject_reason
    assert rows["BADUSDT"].status == "REJECTED" and rows["BADUSDT"].reject_reason.startswith("candle integrity")
    kinds = {e.kind for e in db.query(ChProviderEvent).filter_by(run_id=run.run_id).all()}
    assert {"GAP", "INTEGRITY"} <= kinds
    db.close()


def test_rest_ws_reconciliation_keeps_rest_as_the_truth():
    from cryptohunter.candles import reconcile_ws_candle

    t0 = datetime(2026, 10, 21, 0, 0, tzinfo=timezone.utc)
    ws = _c("BTCUSDT", "5m", t0, 100, 101, 99, 100.5)
    assert reconcile_ws_candle(ws, None)["state"] == "UNCONFIRMED"
    assert reconcile_ws_candle(ws, _c("BTCUSDT", "5m", t0, 100, 101, 99, 100.5))["state"] == "AGREE"
    r = reconcile_ws_candle(ws, _c("BTCUSDT", "5m", t0, 100, 101, 99, 100.7))
    assert r["state"] == "WS_DISAGREE" and r["stored"] == "rest" and "close" in r["why"]


# ── the clock ───────────────────────────────────────────────────────────

def test_a_clock_discrepancy_or_a_missing_exchange_clock_skips_the_run(client):
    from cryptohunter.models import ChProviderEvent
    from cryptohunter.provider.synthetic import SyntheticProvider

    db = _db()
    _wipe(db)
    run = _scan(db, SyntheticProvider(skew_s=12.0))
    assert run.status == "SKIPPED" and "differ by 12.0 s" in run.reason and run.witness["clock"]["state"] == "SKEW"
    assert db.query(ChProviderEvent).filter_by(run_id=run.run_id, kind="CLOCK_SKEW").count() == 1
    run = _scan(db, SyntheticProvider(no_server_time=True))
    assert run.status == "SKIPPED" and "one clock is not a clock" in run.reason
    assert db.query(ChProviderEvent).filter_by(run_id=run.run_id, kind="CLOCK_UNKNOWN").count() == 1
    assert not _rows(db, run)
    # stale witnesses: nothing qualifies, the reason is on the run
    run = _scan(db, SyntheticProvider(stale_witness=True))
    assert run.status == "STALE" and "witness BTCUSDT" in run.reason and run.counts.get("qualified") is None
    db.close()


# ── the Binance adapter against a fake exchange ─────────────────────────

def _provider(handler, **kw):
    from cryptohunter.provider.binance import BinanceProvider

    sleeps = []
    p = BinanceProvider(base_url="https://data-api.binance.vision", fallback_url="https://api.binance.com", client=httpx.Client(transport=httpx.MockTransport(handler)),
                        sleep=lambda s: sleeps.append(s), clock=lambda: datetime(2026, 10, 21, 12, 0, 30, tzinfo=timezone.utc), **kw)
    return p, sleeps


def test_binance_adapter_parses_klines_and_drops_nothing_silently():
    k = [[1760990400000, "100.0", "101.0", "99.0", "100.5", "12.5", 1760990699999, "1256.0", 42, "6.0", "603.0", "0"]]

    def handler(req):
        assert req.method == "GET" and "X-MBX-APIKEY" not in req.headers
        if req.url.path == "/api/v3/klines":
            assert req.url.params["interval"] == "5m" and req.url.params["limit"] == "1000"
            return httpx.Response(200, json=k, headers={"x-mbx-used-weight-1m": "7"})
        if req.url.path == "/api/v3/time":
            return httpx.Response(200, json={"serverTime": 1760990430000})
        if req.url.path == "/api/v3/ticker/24hr":
            assert json.loads(req.url.params["symbols"]) == ["BTCUSDT", "ETHUSDT"]
            return httpx.Response(200, json=[{"symbol": "BTCUSDT", "lastPrice": "100", "priceChangePercent": "1.5", "highPrice": "102", "lowPrice": "98", "volume": "10",
                                              "quoteVolume": "1000", "count": 5, "openTime": 1760904000000, "closeTime": 1760990400000}])
        if req.url.path == "/api/v3/ticker/bookTicker":
            return httpx.Response(200, json=[{"symbol": "BTCUSDT", "bidPrice": "99.99", "bidQty": "1", "askPrice": "100.01", "askQty": "2"}])
        if req.url.path == "/api/v3/depth":
            return httpx.Response(200, json={"lastUpdateId": 5, "bids": [["99.9", "1"]], "asks": [["100.1", "1"]]})
        if req.url.path == "/api/v3/exchangeInfo":
            return httpx.Response(200, json={"symbols": [{"symbol": "BTCUSDT", "baseAsset": "BTC", "quoteAsset": "USDT", "status": "TRADING", "isSpotTradingAllowed": True,
                                                          "permissionSets": [["SPOT"]], "filters": [{"filterType": "PRICE_FILTER", "tickSize": "0.01"}, {"filterType": "LOT_SIZE", "stepSize": "0.001"},
                                                                                                    {"filterType": "NOTIONAL", "minNotional": "5"}]}]})
        return httpx.Response(404, json={"code": -1, "msg": "no"})

    p, _ = _provider(handler)
    rows = p.klines("BTCUSDT", "5m")
    assert len(rows) == 1 and rows[0].open_time == datetime(2025, 10, 20, 20, 0, tzinfo=timezone.utc) and rows[0].quote_volume == 1256.0 and rows[0].taker_buy_quote == 603.0
    assert rows[0].close_time == rows[0].open_time + timedelta(minutes=5) and rows[0].n_trades == 42 and p.weight_used() == 7
    st = p.server_time()
    assert st.server_time == datetime(2025, 10, 20, 20, 0, 30, tzinfo=timezone.utc)
    t = p.tickers_24h(["BTCUSDT", "ETHUSDT"])[0]
    assert t.quote_volume == 1000 and t.close_time == datetime(2025, 10, 20, 20, 0, tzinfo=timezone.utc)
    b = p.book_tickers(["BTCUSDT"])[0]
    assert abs(b.spread_bps - 2.0) < 0.01
    d = p.depth("BTCUSDT", 100)
    assert d.bids == [(99.9, 1.0)] and d.last_update_id == 5
    info = p.exchange_info()[0]
    assert info.tick_size == 0.01 and info.step_size == 0.001 and info.min_notional == 5 and info.permissions == ["SPOT"]


def test_binance_request_failure_rate_limit_ban_and_invalid_symbol_are_named_faults():
    from cryptohunter.provider.base import ProviderError

    calls = {"n": 0}

    def flaky(req):
        calls["n"] += 1
        if req.url.path == "/api/v3/ping":
            return httpx.Response(503, text="maintenance")
        if req.url.path == "/api/v3/klines" and req.url.params.get("symbol") == "NOPEUSDT":
            return httpx.Response(400, json={"code": -1121, "msg": "Invalid symbol."})
        if req.url.path == "/api/v3/klines":
            return httpx.Response(429, headers={"retry-after": "3"}, json={"code": -1003, "msg": "Too many requests"})
        if req.url.path == "/api/v3/depth":
            return httpx.Response(418, headers={"retry-after": "120"}, json={"code": -1003, "msg": "banned"})
        if req.url.path == "/api/v3/time":
            raise httpx.ReadTimeout("slow")
        return httpx.Response(200, json={})

    p, sleeps = _provider(flaky)
    with pytest.raises(ProviderError) as e:
        p.ping()
    assert e.value.kind == "HTTP_ERROR" and e.value.http_status == 503 and calls["n"] >= 2      # both hosts, retried
    with pytest.raises(ProviderError) as e:
        p.klines("NOPEUSDT", "5m")
    assert e.value.kind == "INVALID_SYMBOL"
    with pytest.raises(ProviderError) as e:
        p.klines("BTCUSDT", "5m")
    assert e.value.kind == "RATE_LIMIT" and e.value.retry_after_s == 3.0 and 3.0 in sleeps     # backed off as Retry-After said
    with pytest.raises(ProviderError) as e:
        p.depth("BTCUSDT")
    assert e.value.kind == "BANNED" and e.value.http_status == 418
    with pytest.raises(ProviderError) as e:
        p.book_tickers()                 # banned: refused locally until the ban lifts, no request made
    assert e.value.kind == "BANNED"
    st = p.server_time()                 # a timeout on /time is "no exchange clock", not a crash
    assert st.server_time is None


def test_the_weight_budget_throttles_before_the_exchange_would():
    def handler(req):
        return httpx.Response(200, json=[], headers={"x-mbx-used-weight-1m": "2990"})

    p, sleeps = _provider(handler, weight_budget=3000)
    p.klines("BTCUSDT", "5m")            # reports 2990 used
    p.tickers_24h(None)                  # weight 80 would exceed the budget: sleeps to the next minute first
    assert sleeps and sleeps[0] >= 1


# ── universe rules ──────────────────────────────────────────────────────

def test_the_universe_excludes_thin_wide_leveraged_halted_and_young_pairs_with_the_reason(client):
    from cryptohunter.models import ChUniverse
    from cryptohunter.provider.synthetic import SyntheticProvider

    db = _db()
    _wipe(db)
    run = _scan(db, SyntheticProvider())
    rows = {u.symbol: u for u in db.query(ChUniverse).filter_by(snapshot_id=run.universe_snapshot_id).all()}
    assert rows["THINUSDT"].admitted is False and "quote volume" in rows["THINUSDT"].reason
    assert rows["WIDEUSDT"].admitted is False and "spread 60.0 bps" in rows["WIDEUSDT"].reason
    assert rows["BTCUPUSDT"].admitted is False and "leveraged" in rows["BTCUPUSDT"].reason
    assert rows["HALTUSDT"].admitted is False and "status BREAK" in rows["HALTUSDT"].reason
    assert rows["NEWUSDT"].admitted is False and "days of history" in rows["NEWUSDT"].reason
    assert rows["BTCUSDT"].admitted and rows["BTCUSDT"].witness and rows["SOLUSDT"].admitted and rows["SOLUSDT"].tick_size == 0.01
    assert run.universe_snapshot_id and all(u.rule_version for u in rows.values())
    # a second scan inside the refresh window reuses the same snapshot (reproducible), a forced rebuild makes a new one
    run2 = _scan(db, SyntheticProvider(now=NOW + timedelta(minutes=5)), NOW + timedelta(minutes=5))
    assert run2.universe_snapshot_id == run.universe_snapshot_id
    db.close()


def test_a_stale_or_missing_order_book_blocks_the_row_in_gate_a_and_wide_spread_fails_gate_d(client):
    from cryptohunter.config import load_thresholds
    from cryptohunter.provider.synthetic import SyntheticProvider

    class NoBook(SyntheticProvider):
        def depth(self, symbol, limit=100):
            from cryptohunter.provider.base import Depth

            return Depth(symbol, None, [], [], self.now)

    db = _db()
    _wipe(db)
    run = _scan(db, NoBook())
    assert run.status == "COMPLETE", (run.status, run.reason)
    rows = _rows(db, run)
    assert "SOLUSDT" in rows, (run.counts, {k: (v.status, v.reject_reason) for k, v in rows.items()})
    sol = rows["SOLUSDT"]
    assert sol.status == "BLOCKED_DATA" and "order book UNAVAILABLE" in sol.reject_reason and sol.signal_id is None
    # the same scenario with an old book: BLOCKED_DATA too (max_book_age_s)
    class OldBook(SyntheticProvider):
        def depth(self, symbol, limit=100):
            d = super().depth(symbol, limit)
            d.received_at = self.now - timedelta(seconds=600)
            return d

    _wipe(db)
    run = _scan(db, OldBook())
    assert _rows(db, run)["SOLUSDT"].status == "BLOCKED_DATA"
    # a live spread wider than the gate: GATE_FAIL on D (the universe already excludes WIDEUSDT; here the book ticker widens at scan time)
    class WideAtScan(SyntheticProvider):
        calls_bt = 0

        def book_tickers(self, symbols=None):
            out = super().book_tickers(symbols)
            WideAtScan.calls_bt += 1
            if WideAtScan.calls_bt < 2:
                return out                 # the universe snapshot sees the normal spread; the SCAN sees it widened
            for b in out:
                if b.symbol == "SOLUSDT":
                    mid = (b.bid + b.ask) / 2
                    b.bid, b.ask = mid * (1 - 0.0015), mid * (1 + 0.0015)
            return out

    _wipe(db)
    run = _scan(db, WideAtScan())
    sol = _rows(db, run)["SOLUSDT"]
    assert sol.status == "GATE_FAIL" and "gate D" in sol.reject_reason and "spread" in sol.reject_reason
    cfg = load_thresholds()
    assert cfg["gates"]["order_book_required"] is True
    db.close()


# ── 5.185.1 — the box's first real scan: -1100 on the batched `symbols` ticker call ──────────────────────

def test_a_symbol_outside_binance_pattern_is_refused_before_any_request_and_excluded_with_the_reason(client):
    from cryptohunter.provider.base import ProviderError
    from cryptohunter.provider.binance import invalid_symbols, sanitized_request

    assert invalid_symbols(["BTCUSDT", "1000SATSUSDT", "A-B_C.D"]) == []
    assert invalid_symbols(["btcusdt", "BTC USDT", "X" * 21, ""]) == ["btcusdt", "BTC USDT", "X" * 21, ""]
    sent = []
    p, _ = _provider(lambda req: sent.append(str(req.url)) or httpx.Response(200, json=[]))
    with pytest.raises(ProviderError) as e:
        p.tickers_24h(["BTCUSDT", "btc usdt"])
    assert e.value.kind == "INVALID_SYMBOL" and "btc usdt" in e.value.detail and sent == []          # nothing was sent
    with pytest.raises(ProviderError):
        p.book_tickers(["BTCUSDT", "bad one"])
    assert sent == []
    assert sanitized_request("/api/v3/ticker/24hr", ["AUSDT", "BUSDT"]) == "/api/v3/ticker/24hr symbols n=2 json_len=17 first=AUSDT last=BUSDT"


def test_a_batched_ticker_refusal_carries_the_sanitized_request_and_the_universe_falls_back_to_the_documented_unbatched_call(client):
    from cryptohunter.provider.base import ProviderError
    from cryptohunter.universe import fetch_tickers

    calls = []

    def handler(req):
        calls.append((req.url.path, "symbols" in req.url.params))
        if req.url.path == "/api/v3/ticker/24hr" and "symbols" in req.url.params:
            return httpx.Response(400, json={"code": -1100, "msg": "Illegal characters found in parameter 'symbols'; legal range is '^\\[(\"[A-Z0-9-_.]{1,20}\",?)*\\]$'."})
        if req.url.path == "/api/v3/ticker/24hr":
            return httpx.Response(200, json=[{"symbol": s, "lastPrice": "1", "priceChangePercent": "0", "highPrice": "1", "lowPrice": "1", "volume": "1",
                                              "quoteVolume": "1", "count": 1, "openTime": 1760904000000, "closeTime": 1760990400000} for s in ("BTCUSDT", "ETHUSDT", "XRPUSDT")])
        return httpx.Response(404, json={})

    p, _ = _provider(handler)
    with pytest.raises(ProviderError) as e:
        p.tickers_24h(["BTCUSDT", "ETHUSDT"])
    assert e.value.kind == "INVALID_SYMBOL" and e.value.http_status == 400
    assert "symbols n=2 json_len=" in e.value.detail and "first=BTCUSDT last=ETHUSDT" in e.value.detail and "-1100" in e.value.detail
    events = []
    got = fetch_tickers(p, ["BTCUSDT", "ETHUSDT"], record=lambda kind, ep, detail, st=None: events.append((kind, detail, st)))
    assert sorted(t.symbol for t in got) == ["BTCUSDT", "ETHUSDT"]                     # XRPUSDT filtered locally
    assert events and events[0][0] == "INVALID_SYMBOL" and "falling back to the unbatched ticker call" in events[0][1] and events[0][2] == 400
    assert calls[-1] == ("/api/v3/ticker/24hr", False)                                    # the documented all-symbols form answered


def test_the_symbols_probe_bisects_to_the_offender():
    from cryptohunter.provider.base import ProviderError, SymbolInfo
    from scripts.crypto_hunter_verify import probe_symbols

    class Fake:
        name = "fake"

        def exchange_info(self):
            return [SymbolInfo(f"S{i}USDT", f"S{i}", "USDT", "TRADING", True) for i in range(60)]

        def tickers_24h(self, symbols):
            if "S37USDT" in symbols:
                raise ProviderError("INVALID_SYMBOL", "400 -1100", "/api/v3/ticker/24hr", 400)
            return []

    verdict, detail = probe_symbols(Fake(), {"quote_assets": ["USDT"]})
    assert verdict == "FAIL" and "n=50: INVALID_SYMBOL" in detail and "smallest refused set: ['S37USDT']" in detail and "n=20: OK" in detail


# ── 2026-10-21 universe defect fix (Shyam): stablecoin and tokenized-stock bases ────────────────────────────

def test_stablecoin_and_tokenized_stock_bases_are_excluded_with_the_reason_and_the_rule_change_is_logged(client):
    from cryptohunter.config import load_universe_rule
    from cryptohunter.models import ChConfigChange, ChConfigVersion, ChUniverse
    from cryptohunter.provider.synthetic import SyntheticProvider
    from cryptohunter.readmodel import rejection_key, universe_summary
    from cryptohunter.universe import build_universe

    db = _db()
    _wipe(db)
    rule = load_universe_rule()
    assert {"USD1", "RLUSD"} <= set(rule["exclude_bases"]) and set(rule["exclude_bases_tokenized_stocks"]) >= {"SPCX", "SPCXB", "SOXL", "SOXLB", "SNDK", "SNDKB", "CRCL", "CRCLB"}
    run = _scan(db, SyntheticProvider())
    rows = {u.symbol: u for u in db.query(ChUniverse).filter_by(snapshot_id=run.universe_snapshot_id).all()}
    assert rows["USD1USDT"].admitted is False and "stablecoin" in rows["USD1USDT"].reason
    # an excluded base is never a CANDIDATE of the run, so no new signal can come from it (history stays, below)
    cands = _rows(db, run)
    assert "USD1USDT" not in cands and "SPCXBUSDT" not in cands and "SOLUSDT" in cands
    assert rows["SPCXBUSDT"].admitted is False and "tokenized stock" in rows["SPCXBUSDT"].reason
    assert rows["USD1USDT"].rule_version == rule["version"] and rows["USD1USDT"].rule.endswith("@" + rule["version"])
    summary = universe_summary(db, run.universe_snapshot_id)
    assert summary["excluded_by"]["stablecoin / fiat / wrapped twin"] >= 1 and summary["excluded_by"]["tokenized stock"] == 1
    assert rejection_key("spread 41.2 bps above 10.0") == "spread" and rejection_key("24h quote volume 3.1M below 20M") == "24h quote volume"
    assert rejection_key("only 12.0 days of history (min 60)") == "history under the minimum"
    # the rule is versioned apart from the thresholds; a changed rule is a NEW snapshot and the OLD rows stay untouched
    assert db.query(ChConfigVersion).filter(ChConfigVersion.version == rule["version"]).count() == 1
    old_rule = {**rule, "exclude_bases": [b for b in rule["exclude_bases"] if b != "USD1"], "version": "oldrule00001"}
    db.query(ChConfigVersion).delete()
    db.query(ChConfigChange).delete()
    db.commit()
    from cryptohunter.config import ensure_config_version

    ensure_config_version(db, old_rule, note="universe rule", kind="universe-rule")
    ensure_config_version(db, rule, note="universe rule", kind="universe-rule", reason="2026-10-21 defect fix: stablecoin and tokenized-stock bases")
    ch = db.query(ChConfigChange).filter(ChConfigChange.key == "universe-rule.exclude_bases").one()
    assert ch.from_version == "oldrule00001" and ch.to_version == rule["version"] and "USD1" in ch.new_value and "USD1" not in ch.old_value and "defect fix" in ch.reason
    # the thresholds' own change log is untouched by a universe-rule version (different kind)
    from cryptohunter.config import load_thresholds

    ensure_config_version(db, load_thresholds())
    assert db.query(ChConfigChange).filter(~ChConfigChange.key.like("universe-rule.%")).count() == 0
    before = {u.id: (u.admitted, u.reason) for u in rows.values()}
    info = build_universe(db, SyntheticProvider(), NOW + timedelta(minutes=5), old_rule, None)
    assert info["snapshot_id"] != run.universe_snapshot_id and info["existing"] is False
    after = {u.id: (u.admitted, u.reason) for u in db.query(ChUniverse).filter_by(snapshot_id=run.universe_snapshot_id).all()}
    assert after == before                                                         # history untouched
    # the box case: snapshots exist under the OLD hash but no universe-rule version row — the previous hash is still
    # recorded (previous → new, timestamp) from the snapshot rows, so the change is never silent
    db.query(ChConfigVersion).delete()
    db.query(ChConfigChange).delete()
    db.commit()
    ensure_config_version(db, rule, note="universe rule", kind="universe-rule", reason="2026-10-21 defect fix")
    ch = db.query(ChConfigChange).filter(ChConfigChange.key == "universe-rule.version").one()
    assert ch.from_version == "oldrule00001" and ch.to_version == rule["version"] and ch.created_at is not None and "not stored" in ch.reason
    db.close()


def test_the_book_snapshot_keeps_a_64_bit_exchange_update_id(client):
    """Production 2026-10-22 10:00Z: Binance's lastUpdateId (BTCUSDT 101,773,543,105) overflowed an INTEGER column on
    postgres and every scan was INCOMPLETE for an hour. The column is BIGINT; a real-sized id round-trips."""
    from sqlalchemy import BigInteger

    from cryptohunter.book import store
    from cryptohunter.models import ChBookSnapshot

    assert isinstance(ChBookSnapshot.__table__.c.last_update_id.type, BigInteger)
    db = _db()
    _wipe(db)
    big = 101_773_543_105
    a = {"status": "OK", "last_update_id": big, "best_bid": 81820.13, "best_ask": 81820.14, "spread_bps": 0.001, "bid_depth_quote": 623821.65,
         "ask_depth_quote": 198859.19, "imbalance": 0.52, "band_pct": 0.5, "levels": 100}
    row = store(db, "BTCUSDT", a, "binance", "scan-test", NOW)
    db.commit()
    assert db.query(ChBookSnapshot).filter_by(id=row.id).one().last_update_id == big
    db.close()


def test_a_book_age_is_measured_on_the_providers_clock_and_a_negative_age_is_never_fresh(client):
    """Production 2026-10-22: the cycle's `now` was captured at the start and the depth arrived ~21 s later, so the gate
    computed -21 s and `<= 120` waved it through. The age is now measured at the fetch on the provider's own clock;
    a negative age is a clock-order fault and blocks the row; the card carries the judged number; the strip judges
    the newest STORED snapshot by the gate's configured limit."""
    from cryptohunter.clock import aware
    from cryptohunter.config import load_thresholds
    from cryptohunter.health import service_health
    from cryptohunter.models import ChBookSnapshot, ChSignal
    from cryptohunter.provider.synthetic import SyntheticProvider

    class StampedAfterTheClock(SyntheticProvider):
        def depth(self, symbol, limit=100):
            d = super().depth(symbol, limit)
            d.received_at = self.now + timedelta(seconds=21)
            return d

    db = _db()
    _wipe(db)
    run = _scan(db, StampedAfterTheClock())
    sol = _rows(db, run)["SOLUSDT"]
    assert sol.status == "BLOCKED_DATA" and "AFTER the evaluation clock" in sol.reject_reason and sol.signal_id is None
    assert sol.evidence["book"]["age_s"] == -21.0

    class LateInTheCycle(SyntheticProvider):
        def wall_now(self):
            return self.now + timedelta(seconds=25)

        def depth(self, symbol, limit=100):
            d = super().depth(symbol, limit)
            d.received_at = self.now + timedelta(seconds=21)
            return d

    _wipe(db)
    run = _scan(db, LateInTheCycle())
    sol = _rows(db, run)["SOLUSDT"]
    assert sol.status == "QUALIFIED" and sol.signal_id, (sol.status, sol.reject_reason)
    sig = db.query(ChSignal).filter_by(signal_id=sol.signal_id).one()
    assert sig.book_age_s == 4.0 and sol.evidence["book"]["age_s"] == 4.0
    snap = db.query(ChBookSnapshot).filter_by(run_id=run.run_id, symbol="SOLUSDT").one()
    assert aware(snap.fetched_at) == NOW + timedelta(seconds=21)          # the receive time, not the cycle start
    cfg = load_thresholds()
    h = service_health(db, NOW + timedelta(seconds=21 + 100), _settings(), cfg)
    assert h["order_book"]["state"] == "LIVE" and h["order_book"]["limit_s"] == 120.0
    h = service_health(db, NOW + timedelta(seconds=21 + 229), _settings(), cfg)
    assert h["order_book"]["state"] == "STALE" and h["order_book"]["age_s"] == 229.0
    db.close()
