"""ANY-ASSET VIEWER, v5.304 — any Binance pair as a chart, display only.

Shyam, 26 Dec 2026: "Maret overview if any asset i click then show chart and wt indicator we have then show entry sl
tp1 and tp2 only display sir" · "even gold silver any binace asset" · "no store or nothing modifying old anything."

What these tests hold, against a MADE-UP Binance (`tests/_viewer_fake.py`; no real market data is in a test):
- the lines are the terminal's own: the chart answer equals `terminal.chart` on the same closed bars, the bar that is
  still forming is handed over apart and is in no series;
- entry / SL / TP1 / TP2 are the scanner's own chain (metrics -> three rules -> level rule) on the scanner's own
  windows; a plan needs every condition met AND fresh bars; stale bars, a missing tick size or a failed condition
  give no plan, never a made-up level;
- NOTHING is stored: no row in any table after the page and its readings, and the modules cannot write;
- the reader is the weaker party at the exchange: one attempt, its own ceiling, silence after a 429, seconds of
  memory so an open page does not ask twice;
- the routes are GET only and signed-in only; the page loads no address but this server's;
- SPOT only: the server asks no futures address (a rule of 5.185 / 5.298, not changed by this page).
"""
from __future__ import annotations

import gzip
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from tests._viewer_fake import FakeBinance

ROOT = Path(__file__).resolve().parents[1]
NOW = datetime(2026, 10, 21, 12, 7, 30, tzinfo=timezone.utc)            # 7.5 minutes into a 15m bar
CFG = None


def _cfg():
    global CFG
    if CFG is None:
        from cryptohunter.config import load_thresholds
        CFG = load_thresholds(str(ROOT / "config" / "crypto_hunter.yaml")) if (ROOT / "config" / "crypto_hunter.yaml").exists() else load_thresholds()
    return CFG


def _feed(now=NOW, **kw):
    from app.services.asset_viewer_feed import ViewerFeed

    clock = {"now": now}
    fb = FakeBinance(now, **kw)
    return ViewerFeed(client=fb.client(), clock=lambda: clock["now"]), fb, clock


# ── the lines are the terminal's own ────────────────────────────────────────────────────────────────────────────

def test_the_chart_is_the_terminals_own_answer_on_the_same_closed_bars():
    from cryptohunter import terminal
    from cryptohunter.clock import candle_close
    from app.services.asset_viewer import KEY, _memory, view

    feed, fb, _ = _feed()
    d = view(feed, "spot", "BTCUSDT", "15m", NOW, 300, cfg=_cfg())
    assert "error" not in d and d["stored"] is False and d["is_signal"] is False and d["executable"] is False
    bars, _at = feed.klines("spot", "BTCUSDT", "15m", 701)               # the same question, answered from memory
    closed = [c for c in bars if candle_close(c.open_time, "15m") <= NOW]
    assert len(closed) == len(bars) - 1                                    # the last bar of the answer is still forming
    db, eng = _memory({"15m": closed}, "binance")
    want = terminal.chart(db, KEY, "15m", NOW, 300, _cfg())
    db.close(), eng.dispose()
    got = d["chart"]
    for k in ("candles", "lines", "rsi", "atr", "bb", "macd", "vol_median", "delta", "cvd", "ribbon", "n", "gaps", "freshness", "last_close", "atr_last"):
        assert got[k] == want[k], k
    assert got["n"] == 300 and got["gaps"] == 0 and got["freshness"]["state"] == "LIVE" and got["test_data"] is False
    assert got["symbol"] == "BTCUSDT" and got["source"] == "binance"
    # the forming bar: apart, later than every closed bar, and in no series
    f = d["forming"]
    assert f and f["time"] > got["candles"][-1]["time"] and f["closes_at"] > NOW.isoformat()
    assert all(pt["time"] < f["time"] for line in got["lines"].values() for pt in line)
    assert all(pt["time"] < f["time"] for pt in got["rsi"])


def test_a_line_drawn_here_is_the_scanners_own_number():
    from cryptohunter.indicators import ema
    from app.services.asset_viewer import view

    feed, _, _ = _feed()
    d = view(feed, "spot", "ETHUSDT", "1h", NOW, 300, cfg=_cfg())
    closes = [c.close for c in feed.klines("spot", "ETHUSDT", "1h", 701)[0][:-1]]
    assert d["chart"]["lines"]["ema20"][-1]["value"] == pytest.approx(ema(closes, 20), rel=1e-12)
    assert d["chart"]["lines"]["ema50"][-1]["value"] == pytest.approx(ema(closes, 50), rel=1e-12)


def test_more_studies_and_structures_come_from_the_terminals_readers():
    from app.services.asset_viewer import view

    feed, fb, _ = _feed()
    d = view(feed, "spot", "XAUTUSDT", "1h", NOW, 300, spec="supertrend;adx:14;ma:ema:5000", smc=True, cfg=_cfg())
    assert "error" not in d and d["market"] == "spot" and d["chart"]["source"] == "binance"
    items = {i["key"]: i for i in d["studies"]["items"]}
    assert [p["name"] for p in items["supertrend"]["plots"]] == ["up", "down"] and len(items["adx:14"]["plots"]) == 3
    assert "between" in items["ma:ema:5000"]["error"]                     # a number outside its range is refused, not clamped
    assert len(d["studies"]["times"]) == d["chart"]["n"] and d["studies"]["symbol"] == "XAUTUSDT"
    assert d["smc"]["state"] == "OK" and d["smc"]["executable"] is False and d["smc"]["key_levels"]
    assert fb.asked and all(a[0] == "spot" and a[1].startswith("/api/v3/") for a in fb.asked)      # public spot market data, nothing else


# ── entry / SL / TP1 / TP2 ──────────────────────────────────────────────────────────────────────────────────────

def test_the_windows_are_the_scanners_own():
    from cryptohunter.scanner import WINDOWS
    from app.services.asset_viewer import PLAN_WINDOWS

    assert PLAN_WINDOWS == WINDOWS


def _closed(feed, symbol="BTCUSDT", market="spot", now=NOW):
    from cryptohunter.clock import candle_close
    from app.services.asset_viewer import PLAN_WINDOWS

    out = {}
    for tf, n in (("4h", 92), ("1h", 146), ("15m", 290), ("5m", 578)):
        out[tf] = [c for c in feed.klines(market, symbol, tf, n)[0] if candle_close(c.open_time, tf) <= now]
    return out, PLAN_WINDOWS


def test_the_levels_are_the_scanners_chain_and_nothing_else():
    from cryptohunter.clock import aware
    from cryptohunter.families import compute_metrics, evaluate_all
    from cryptohunter.levels import compute as compute_levels
    from app.services.asset_viewer import plan, view

    feed, _, _ = _feed()
    cfg = _cfg()
    d = view(feed, "spot", "BTCUSDT", "15m", NOW, 300, cfg=cfg)
    closed, win = _closed(feed)
    tfs = {tf: [c for c in rows if aware(c.open_time) >= NOW - win[tf]] for tf, rows in closed.items()}
    ticker, book, tick = feed.ticker("spot", "BTCUSDT"), feed.book("spot", "BTCUSDT"), feed.info("spot", "BTCUSDT")["tick"]
    m = compute_metrics("BTCUSDT", tfs["4h"], tfs["1h"], tfs["15m"], tfs["5m"], ticker, book, cfg, NOW)
    assert d["plan"]["price"] == m.price and d["plan"]["freshness"] == "LIVE" and d["plan"]["atr_1h"] == m.atr_1h
    want = evaluate_all(cfg, m)
    assert [i["family"] for i in d["plan"]["items"]] == [r.family for r in want]
    for item, r in zip(d["plan"]["items"], want):
        lv = compute_levels(r.direction, r, m.price, m.atr_1h, tick, cfg.get("levels") or {})
        assert item["met"] == sum(1 for c in r.conditions if c["passed"]) and item["of"] == len(r.conditions)
        assert item["is_plan"] == (r.passed and lv.status == "OK")
        if lv.entry is None:
            assert item["levels"] is None
        else:
            assert item["levels"] == {"entry": lv.entry, "sl": lv.sl, "tp1": lv.tp1, "tp2": lv.tp2} and item["rr"] == lv.rr
        if not r.passed:
            assert item["state"] == "NO_PLAN" and not item["is_plan"]
    assert d["plan"]["plans"] == sum(1 for i in d["plan"]["items"] if i["is_plan"])
    assert d["plan"]["is_signal"] is False and d["plan"]["executable"] is False and "NEGATIVE" in d["plan"]["note"]
    assert plan("BTCUSDT", closed, ticker, book, tick, cfg, NOW)["items"] == d["plan"]["items"]


def test_stale_bars_are_never_a_plan():
    """FRESHNESS LAW: a rule whose every condition is met on OLD bars is not a plan."""
    from app.services.asset_viewer import plan

    feed, _, _ = _feed()
    closed, _ = _closed(feed)
    later = NOW + timedelta(hours=2)
    out = plan("BTCUSDT", closed, feed.ticker("spot", "BTCUSDT"), feed.book("spot", "BTCUSDT"), 0.01, _cfg(), later)
    assert out["freshness"] == "STALE" and out["plans"] == 0
    assert {i["state"] for i in out["items"]} == {"STALE"} and not any(i["is_plan"] for i in out["items"])


def test_no_tick_size_and_no_bars_give_no_plan_and_no_made_up_level():
    from app.services.asset_viewer import plan

    feed, _, _ = _feed()
    closed, _ = _closed(feed)
    out = plan("BTCUSDT", closed, None, None, None, _cfg(), NOW)          # the exchange gave no tick size, ticker or book
    assert out["plans"] == 0 and all(i["levels"] is None for i in out["items"])
    empty = plan("BTCUSDT", {}, None, None, 0.01, _cfg(), NOW)
    assert empty["price"] is None and empty["plans"] == 0 and {i["state"] for i in empty["items"]} == {"NO_DATA"}
    assert all(i["levels"] is None for i in empty["items"])


def test_a_plan_is_shown_only_when_every_condition_is_met(monkeypatch):
    """Both branches rendered: the same bars, the rule's verdict forced each way."""
    import cryptohunter.families as fam
    from app.services.asset_viewer import plan

    feed, _, _ = _feed()
    closed, _ = _closed(feed)
    args = ("BTCUSDT", closed, feed.ticker("spot", "BTCUSDT"), feed.book("spot", "BTCUSDT"), 0.01, _cfg(), NOW)

    def forced(passed):
        def one(cfg, m):
            p = m.price
            return [fam.FamilyResult("PULLBACK_LIMIT", "BUY", passed, [{"name": "c", "value": 1, "op": ">=", "threshold": 1, "passed": passed}], "LIMIT",
                                     level=p * 0.997, entry_raw=p * 0.997, stop_raw=p * 0.992, invalidation=p * 0.992)]
        return one

    monkeypatch.setattr(fam, "evaluate_all", forced(True))
    yes = plan(*args)["items"][0]
    assert yes["is_plan"] and yes["state"] == "PLAN" and yes["levels"]["sl"] < yes["levels"]["entry"] < yes["levels"]["tp1"] < yes["levels"]["tp2"]
    monkeypatch.setattr(fam, "evaluate_all", forced(False))
    no = plan(*args)["items"][0]
    assert not no["is_plan"] and no["state"] == "NO_PLAN" and no["levels"] == yes["levels"]      # the page draws them only on request, grey, "not a plan"


# ── what a person can open, and what a fault looks like ─────────────────────────────────────────────────────────

def test_any_listed_symbol_opens_and_an_unknown_one_is_an_answer_not_a_guess():
    from app.services.asset_viewer import market_list, view

    feed, fb, _ = _feed()
    for market, symbol in (("spot", "PAXGUSDT"), ("spot", "XAUTUSDT"), ("spot", "SOLUSDT")):
        d = view(feed, market, symbol, "4h", NOW, cfg=_cfg())
        assert "error" not in d and d["chart"]["n"] > 0 and d["info"]["listed"], (market, symbol)
    n = len(fb.asked)
    bad = view(feed, "spot", "NOPEUSDT", "15m", NOW, cfg=_cfg())
    assert bad["kind"] == "INVALID_SYMBOL" and "chart" not in bad and "plan" not in bad
    assert len(fb.asked) == n + 1                                         # one question, no second try
    for junk in ("", "a", "BTC USDT", "BTC/USDT", "<script>", "X" * 30, "BTC;DROP"):
        r = view(feed, "spot", junk, "15m", NOW, cfg=_cfg())
        assert r["kind"] == "INPUT" and "chart" not in r
    assert view(feed, "margin", "BTCUSDT", "15m", NOW)["kind"] == "INPUT" and view(feed, "spot", "BTCUSDT", "1m", NOW)["kind"] == "INPUT"
    assert len(fb.asked) == n + 1                                         # nothing that is not a symbol was sent
    lst = market_list(feed, "spot", NOW)
    assert [r["s"] for r in lst["rows"]][0] == "BTCUSDT" and "THINUSDT" not in [r["s"] for r in lst["rows"]] and lst["quiet"] == 1
    assert lst["stored"] is False and "NOT a pair the scanner admits" in lst["note"]
    assert {"PAXGUSDT", "XAUTUSDT"} <= {r["s"] for r in lst["rows"]} and "futures" in lst["no_silver"]      # gold is on spot; silver is said, not faked


def test_the_reader_asks_once_remembers_for_seconds_and_goes_quiet_when_told():
    from app.services.asset_viewer_feed import BUDGET, HEADROOM, FeedError, ViewerFeed

    feed, fb, clock = _feed()
    feed.klines("spot", "BTCUSDT", "15m", 300), feed.klines("spot", "BTCUSDT", "15m", 300)
    assert len(fb.asked) == 1                                             # the second answer came from memory
    clock["now"] = NOW + timedelta(seconds=21)
    feed.klines("spot", "BTCUSDT", "15m", 300)
    assert len(fb.asked) == 2                                             # memory is seconds long: the exchange is asked again
    # a 429: one attempt, then silence until the time named
    feed2, fb2, clock2 = _feed(fail={("spot", "klines"): (429, {}, {"retry-after": "30"})})
    with pytest.raises(FeedError) as e1:
        feed2.klines("spot", "ETHUSDT", "5m", 100)
    assert e1.value.kind == "BLOCKED" and len(fb2.asked) == 1
    with pytest.raises(FeedError) as e2:
        feed2.ticker("spot", "ETHUSDT")
    assert e2.value.kind == "BLOCKED" and len(fb2.asked) == 1             # nothing was sent while told to wait
    clock2["now"] = NOW + timedelta(seconds=31)
    assert feed2.ticker("spot", "ETHUSDT").last_price                     # after the wait it reads again
    # its own ceiling: the question that would pass it is not sent
    feed3, fb3, _ = _feed()
    for i in range(BUDGET["spot"] // 2):
        feed3.klines("spot", "BTCUSDT", "5m", 100 + i)
    sent = len(fb3.asked)
    with pytest.raises(FeedError) as e3:
        feed3.klines("spot", "BTCUSDT", "5m", 999)
    assert e3.value.kind == "LIMIT" and len(fb3.asked) == sent and e3.value.retry_s
    # the exchange's own count for this address is high (the scanner is busy): the page waits
    feed4, fb4, _ = _feed(used_weight=HEADROOM["spot"])
    feed4.klines("spot", "BTCUSDT", "15m", 10)
    with pytest.raises(FeedError) as e4:
        feed4.klines("spot", "ETHUSDT", "15m", 10)
    assert e4.value.kind == "LIMIT" and "scanner" in e4.value.detail and len(fb4.asked) == 1
    # an address that is refused: the second spot address is tried once, and a refusal by both is said
    feed5, fb5, _ = _feed(fail={("data-api.binance.vision", "klines"): (451, {})})
    assert feed5.klines("spot", "BTCUSDT", "1h", 10)[0] and [a[1] for a in fb5.asked] == ["/api/v3/klines"] * 2
    feed6, fb6, _ = _feed(fail={("spot", "klines"): (451, {})})
    with pytest.raises(FeedError) as e6:
        feed6.klines("spot", "BTCUSDT", "1h", 10)
    assert e6.value.kind == "REFUSED" and len(fb6.asked) == 2
    assert ViewerFeed.__init__.__defaults__[0].startswith("https://") and not hasattr(feed, "retry")


def test_a_fault_at_the_exchange_is_shown_as_a_fault():
    from app.services.asset_viewer import market_list, view

    feed, _, _ = _feed(fail={("spot", "klines"): (500, {}), ("api.binance.com", "klines"): (500, {})})
    d = view(feed, "spot", "BTCUSDT", "15m", NOW, cfg=_cfg())
    assert d["kind"] == "UNREACHABLE" and "chart" not in d and "plan" not in d and d["stored"] is False
    feed2, _, _ = _feed(fail={("spot", "24hr"): (500, {}), ("spot", "bookTicker"): (500, {})})
    d2 = view(feed2, "spot", "BTCUSDT", "15m", NOW, cfg=_cfg())
    assert "error" not in d2 and d2["ticker"] is None and d2["book"] is None and len(d2["problems"]) == 2     # the bars are shown, the gap is said
    assert d2["plan"]["spread_bps"] is None
    assert market_list(feed2, "spot", NOW)["kind"] == "UNREACHABLE" and market_list(feed2, "spot", NOW)["rows"] == []


# ── nothing is stored, nothing is a signal ──────────────────────────────────────────────────────────────────────

def _counts():
    from sqlalchemy import text

    from app.database import Base, SessionLocal

    db = SessionLocal()
    try:
        return {t.name: db.execute(text(f'SELECT COUNT(*) FROM "{t.name}"')).scalar() for t in Base.metadata.sorted_tables}
    finally:
        db.close()


def test_the_routes_are_signed_in_get_only_and_write_no_row(client, user_client, monkeypatch):
    import app.routers.crypto_viewer as r
    import app.services.asset_viewer_feed as vf

    feed, fb, _ = _feed(now=datetime.now(timezone.utc))
    fb.now = datetime.now(timezone.utc)
    monkeypatch.setattr(vf, "_feed", feed)
    assert {m for route in r.router.routes for m in route.methods} <= {"GET", "HEAD"} and len(r.router.routes) == 3
    for path in ("/crypto-hunter/viewer", "/crypto-hunter/viewer/list?market=spot", "/crypto-hunter/viewer/data?symbol=BTCUSDT"):
        fresh = client.__class__(client.app)
        assert fresh.get(path, follow_redirects=False).status_code in (302, 303, 401), path
        assert client.post(path.split("?")[0], follow_redirects=False).status_code == 405
    assert not fb.asked                                                   # a stranger costs the exchange nothing
    before = _counts()
    page = user_client.get("/crypto-hunter/viewer?market=spot&symbol=XAUTUSDT&tf=1h")
    assert page.status_code == 200 and "DISPLAY ONLY" in page.text and '"symbol": "XAUTUSDT"' in page.text and "no-store" in page.headers["cache-control"]
    lst = user_client.get("/crypto-hunter/viewer/list?market=spot").json()
    assert {x["s"] for x in lst["rows"]} >= {"XAUTUSDT", "PAXGUSDT"}
    assert user_client.get("/crypto-hunter/viewer/list?market=perp").json()["kind"] == "INPUT"          # the futures market is not read here
    assert user_client.get("/crypto-hunter/viewer/data?market=perp&symbol=XAUUSDT").json()["kind"] == "INPUT"
    resp = user_client.get("/crypto-hunter/viewer/data?market=spot&symbol=XAUTUSDT&tf=1h&studies=supertrend&smc=1", headers={"Accept-Encoding": "gzip"})
    d = resp.json()
    assert resp.status_code == 200 and resp.headers["content-encoding"] == "gzip" and "no-store" in resp.headers["cache-control"]
    assert d["stored"] is False and d["is_signal"] is False and d["executable"] is False and d["chart"]["n"] > 0 and len(d["plan"]["items"]) == 3
    plain = user_client.get("/crypto-hunter/viewer/data?market=spot&symbol=NOPEUSDT", headers={"Accept-Encoding": "identity"})
    assert plain.status_code == 200 and "content-encoding" not in plain.headers and plain.json()["kind"] == "INVALID_SYMBOL"
    assert user_client.get("/crypto-hunter/viewer/data?market=spot&symbol=BTCUSDT&bars=abc&tf=zz").json()["kind"] == "INPUT"
    assert _counts() == before                                            # not one row, in any table


def test_the_modules_cannot_write_or_signal_and_the_old_code_is_untouched():
    viewer, feed, router = (ROOT / "app" / "services" / "asset_viewer.py").read_text(), (ROOT / "app" / "services" / "asset_viewer_feed.py").read_text(), \
        (ROOT / "app" / "routers" / "crypto_viewer.py").read_text()
    code = lambda s: "\n".join(line.split("#")[0] for line in re.sub(r'"""[\s\S]*?"""', "", s).splitlines())      # noqa: E731
    for name, src in (("viewer", code(viewer)), ("feed", code(feed)), ("router", code(router))):
        for word in ("commit(", ".add(", ".delete(", "enqueue", "ChSignal", "ChAlert", "ChCandidate", "open_signal", "telegram", "notify", "get_db",
                     "SessionLocal", "open(", "@router.post", "@router.put", "@router.delete", "api_key", "apikey", "X-MBX-APIKEY", "/order", "/account"):
            assert word not in src, (name, word)
    assert "sqlite://" in viewer and "StaticPool" in viewer            # the one database it touches exists in memory only
    assert "from cryptohunter.scanner" not in viewer and "import cryptohunter.scanner" not in viewer
    # the engine and the terminal do not know this page exists
    for f in ("scanner.py", "families.py", "levels.py", "gates.py", "signals.py", "alerts.py", "terminal.py", "terminal_studies.py", "terminal_smc.py", "run.py"):
        assert "asset_viewer" not in (ROOT / "cryptohunter" / f).read_text() and "crypto_viewer" not in (ROOT / "cryptohunter" / f).read_text(), f
    old = (ROOT / "app" / "routers" / "crypto_hunter.py").read_text()
    assert "crypto_viewer" not in old and "asset_viewer" not in old and "/viewer" not in old
    assert not list((ROOT / "cryptohunter").rglob("*viewer*.py"))          # the scanner's package holds no part of this page
    # SPOT only: a rule of 5.185 / 5.298 says this server never calls Binance's futures addresses. Not changed here.
    for src in (viewer, feed, router):
        assert "/fapi" not in src and "fapi." not in src and "binance_perp_url" not in src and "/dapi" not in src and "/sapi" not in src
    from app.services.asset_viewer_feed import MARKETS, PATHS
    assert MARKETS == ("spot",) and all(p.startswith("/api/v3/") for paths in PATHS.values() for p in paths.values())


def test_the_page_loads_nothing_from_another_address_and_sends_nothing():
    html = (ROOT / "app" / "templates" / "dash" / "cryptohunter" / "viewer.html").read_text()
    assert re.findall(r'(?:src|href)="(https?:)?//[^"]+"', html) == []
    assert html.count("<script src=") == 1 and "/static/vendor/lightweight-charts-5.4.0.standalone.production.js" in html
    script = html.split("<script>")[1]
    assert "method:" not in script and "POST" not in script and "WebSocket" not in script and "binance" not in script.lower().replace("from binance", "").replace("ask binance", "").replace("binance ", "")
    assert "innerHTML" not in script and "document.write" not in script and "eval(" not in script     # a symbol is the exchange's text: never markup
    assert "localStorage" in script and "DISPLAY ONLY" in (ROOT / "app" / "services" / "asset_viewer.py").read_text()
    assert "('ch_viewer','/crypto-hunter/viewer'" in (ROOT / "app" / "templates" / "dash" / "_base.html").read_text()


def test_the_answer_is_json_a_browser_can_read():
    from app.services.asset_viewer import view

    feed, _, _ = _feed()
    d = view(feed, "spot", "BTCUSDT", "5m", NOW, 500, spec="ichimoku;obv", smc=True, cfg=_cfg())
    raw = json.dumps(d, allow_nan=False, default=str).encode()
    assert len(gzip.compress(raw, 5)) < 200_000 and d["chart"]["n"] == 500
