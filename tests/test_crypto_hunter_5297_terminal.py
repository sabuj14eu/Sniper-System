"""v5.297 — CRYPTO HUNTER TERMINAL: a VIEW over what Crypto Hunter already holds.

What these tests hold:
- the chart draws stored CLOSED candles only, oldest first, and never invents a bar (a gap is counted, not filled);
- freshness is said by the engine's own rule (LIVE / STALE / UNKNOWN), and an unknown pair is UNKNOWN, not an error page;
- the EMA and ATR lines are the engine's arithmetic at every bar, not a second formula;
- the plans drawn are the scanner's stored levels, unchanged, with no order field;
- the four routes are GET-only, signed-in only, closed to a standard account, and write nothing;
- the live price is the browser's alone (this server opens no stream) and only beside real stored candles;
- the Smart Money studies are the Terminal's file copied, computed on the stored closed bars the chart draws;
- every existing Crypto Hunter page keeps the shape the terminal's tabs read (heading, then the strip marker);
- the chart library is ONE pinned file served from this server, with its licence and its credit link.
"""
from __future__ import annotations

import hashlib
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
NOW = datetime(2026, 10, 21, 12, 0, tzinfo=timezone.utc)
VENDOR = ROOT / "app" / "static" / "vendor" / "lightweight-charts-5.4.0.standalone.production.js"
VENDOR_SHA256 = "c46c8cf0ece6dbb2c827220ac3c4f530b839766b3f87ec604c6e4a4587f48cbd"
TEMPLATE = ROOT / "app" / "templates" / "dash" / "cryptohunter" / "terminal.html"
TABS = ("", "/cards", "/signals", "/performance", "/alerts", "/universe", "/investment", "/runs", "/settings")


def _db():
    from app.database import SessionLocal

    return SessionLocal()


def _wipe(db):
    from cryptohunter import models as m

    for t in (m.ChAlert, m.ChSignalEvent, m.ChSignal, m.ChCandidate, m.ChBookSnapshot, m.ChScanRun, m.ChOutcome, m.ChProviderEvent, m.ChHeartbeat,
              m.ChUniverse, m.ChCandle, m.ChCoverage, m.ChControl, m.ChBacktestRun):
        db.query(t).delete(synchronize_session=False)
    db.commit()


@pytest.fixture()
def scanned(client):
    """One synthetic scan at NOW: candles on five timeframes, candidates, signals."""
    from cryptohunter.provider.synthetic import SyntheticProvider
    from cryptohunter.scanner import run_scan
    from cryptohunter.settings import CryptoHunterSettings

    db = _db()
    _wipe(db)
    run = run_scan(db, SyntheticProvider(), NOW, CryptoHunterSettings(alert_on_synthetic=True, telegram_bot_token="test-token", telegram_chat_id="test-chat",
                                                                     new_per_day_scanner=5, daily_cap=5))
    assert run.status == "COMPLETE"
    yield db, run
    _wipe(db)
    db.close()


def _at(monkeypatch, when=NOW):
    import app.routers.crypto_hunter as r

    monkeypatch.setattr(r, "_now", lambda: when)


# ── the lines are the engine's arithmetic ───────────────────────────────

def test_the_ema_and_atr_lines_equal_the_engines_own_functions_at_every_bar():
    from cryptohunter.indicators import atr, ema
    from cryptohunter.terminal import ATR_PERIOD, INDICATORS, atr_series, ema_series, sma_series

    closes = [100 + ((i * 37) % 23) * 0.7 - (i % 5) * 1.3 for i in range(140)]
    candles = [SimpleNamespace(high=c + 1 + (i % 3) * 0.4, low=c - 1 - (i % 4) * 0.3, close=c) for i, c in enumerate(closes)]
    assert [(i[0], i[2], i[3]) for i in INDICATORS] == [("sma20", "sma", 20), ("ema20", "ema", 20), ("ema50", "ema", 50), ("ema100", "ema", 100),
                                                        ("ema200", "ema", 200), ("vwap", "vwap", 0)]   # the Terminal's five in its order, then VWAP
    assert [i[0] for i in INDICATORS if i[5]] == ["ema20", "ema50", "ema200", "vwap"]             # on at first: his crypto package of 25 Dec
    sma = sma_series(closes, 20)
    assert sma[:19] == [None] * 19 and all(sma[i] == pytest.approx(sum(closes[i - 19:i + 1]) / 20, rel=1e-12) for i in range(19, len(closes)))
    for n in (20, 50, 100):
        line = ema_series(closes, n)
        assert len(line) == len(closes)
        for i in range(len(closes)):
            want = ema(closes[:i + 1], n)
            assert (line[i] is None) == (want is None)
            if want is not None:
                assert line[i] == pytest.approx(want, rel=1e-12)
    line = atr_series(candles, ATR_PERIOD)
    for i in range(len(candles)):
        want = atr(candles[:i + 1], ATR_PERIOD)
        assert (line[i] is None) == (want is None)
        if want is not None:
            assert line[i] == pytest.approx(want, rel=1e-12)
    assert ema_series([1.0, 2.0], 20) == [None, None] and atr_series(candles[:5], 14) == [None] * 5      # too short: no line, never a guess


# ── the chart: closed candles only, oldest first, nothing invented ──────

def test_the_chart_draws_stored_closed_candles_only_and_says_their_freshness(scanned):
    from cryptohunter.clock import TF_MINUTES
    from cryptohunter.models import ChCandle
    from cryptohunter.terminal import TIMEFRAMES, chart

    db, _run = scanned
    for tf in TIMEFRAMES:
        c = chart(db, "BTCUSDT", tf, NOW)
        stored = db.query(ChCandle).filter_by(symbol="BTCUSDT", tf=tf).count()
        assert c["executable"] is False and c["symbol"] == "BTCUSDT" and c["tf"] == tf
        assert 0 < c["n"] == len(c["candles"]) <= stored
        times = [b["time"] for b in c["candles"]]
        assert times == sorted(times) and len(set(times)) == len(times)
        assert all(t + TF_MINUTES[tf] * 60 <= NOW.timestamp() for t in times)            # every bar had closed at `now`
        assert all(b["low"] <= min(b["open"], b["close"]) and b["high"] >= max(b["open"], b["close"]) for b in c["candles"])
        assert c["source"] == "synthetic" and c["test_data"] is True                     # a synthetic market is named, never passed off
        assert datetime.fromisoformat(c["last_close"]).timestamp() == times[-1] + TF_MINUTES[tf] * 60
    live = chart(db, "BTCUSDT", "5m", NOW)
    assert live["freshness"]["state"] == "LIVE" and live["gaps"] == 0
    assert set(live["lines"]) == {"sma20", "ema20", "ema50", "ema100", "ema200", "vwap"}
    bar_times = {b["time"] for b in live["candles"]}
    assert live["lines"]["ema20"] and all(pt["time"] in bar_times for line in live["lines"].values() for pt in line)     # a line never has a point without a bar
    from cryptohunter.indicators import ema
    from cryptohunter.models import ChCandle as _C
    rows = db.query(_C).filter_by(symbol="BTCUSDT", tf="5m").filter(_C.open_time <= NOW - timedelta(minutes=5)).order_by(_C.open_time.desc()).limit(live["n"] + 400).all()
    assert live["lines"]["ema20"][-1]["value"] == pytest.approx(ema([r.close for r in reversed(rows)], 20), rel=1e-12)     # the drawn EMA 20 is the engine's EMA 20
    stale = chart(db, "BTCUSDT", "5m", NOW + timedelta(hours=2))
    assert stale["freshness"]["state"] == "STALE" and stale["freshness"]["age_min"] >= 120          # the same bars, two hours later, are STALE
    assert [b["time"] for b in stale["candles"]] == [b["time"] for b in live["candles"]]


def test_a_forming_candle_is_never_drawn_and_a_gap_stays_a_gap(scanned):
    from cryptohunter.models import ChCandle
    from cryptohunter.terminal import chart

    db, _run = scanned
    before = chart(db, "ETHUSDT", "15m", NOW)
    forming_open = NOW - timedelta(minutes=5)                                             # closes 10 minutes AFTER `now`
    db.add(ChCandle(symbol="ETHUSDT", tf="15m", open_time=forming_open, close_time=forming_open + timedelta(minutes=15), open=1.0, high=2.0, low=0.5,
                    close=1.5, volume=1.0, quote_volume=1.5, source="synthetic"))
    db.commit()
    after = chart(db, "ETHUSDT", "15m", NOW)
    assert [b["time"] for b in after["candles"]] == [b["time"] for b in before["candles"]]
    victim = db.query(ChCandle).filter_by(symbol="ETHUSDT", tf="15m").filter(ChCandle.open_time < forming_open).order_by(ChCandle.open_time.desc()).offset(10).first()
    gone = int(victim.open_time.replace(tzinfo=victim.open_time.tzinfo or timezone.utc).timestamp())
    db.delete(victim)
    db.commit()
    holed = chart(db, "ETHUSDT", "15m", NOW)
    assert holed["gaps"] == 1 and holed["n"] == before["n"] - 1 and gone not in [b["time"] for b in holed["candles"]]


def test_an_unknown_pair_a_bad_timeframe_and_a_huge_request_are_answered_without_a_guess(scanned):
    from cryptohunter.terminal import MAX_BARS, chart, clean_symbol

    db, _run = scanned
    nothing = chart(db, "NOPEUSDT", "15m", NOW)
    assert nothing["candles"] == [] and nothing["n"] == 0 and nothing["freshness"]["state"] == "UNKNOWN" and nothing["last_close"] is None
    assert chart(db, "BTCUSDT", "3m", NOW)["error"] == "unknown timeframe" and chart(db, "BTCUSDT", "3m", NOW)["candles"] == []
    assert chart(db, "BTC/USDT; drop", "15m", NOW)["error"] == "no such pair"
    assert clean_symbol(" btcusdt ") == "BTCUSDT" and clean_symbol("BTC-USDT") == "" and clean_symbol("A" * 25) == "" and clean_symbol("ＢＴＣ") == ""
    assert chart(db, "BTCUSDT", "5m", NOW, bars=10 ** 9)["n"] <= MAX_BARS
    assert chart(db, "BTCUSDT", "5m", NOW, bars=7)["n"] == 7


# ── the plans drawn are the scanner's stored rows ───────────────────────

def test_the_plans_are_the_stored_levels_unchanged_and_carry_no_order_field(scanned):
    from cryptohunter.models import ChCandidate, ChSignal
    from cryptohunter.terminal import plans, watchlist

    db, run = scanned
    sig = db.query(ChSignal).order_by(ChSignal.created_at.desc()).first()
    assert sig is not None
    p = plans(db, sig.symbol, NOW)
    assert p["run_id"] == run.run_id and p["symbol"] == sig.symbol
    stored = {c.family: c for c in db.query(ChCandidate).filter_by(run_id=run.run_id, symbol=sig.symbol).all()}
    assert {c["family"] for c in p["candidates"]} == set(stored)
    for c in p["candidates"]:
        row = stored[c["family"]]
        assert c["levels"] == {"entry": row.entry, "sl": row.sl, "tp1": row.tp1, "tp2": row.tp2} and c["status"] == row.status
    s = next(x for x in p["signals"] if x["signal_id"] == sig.signal_id)
    assert s["levels"] == {"entry": sig.entry, "sl": sig.sl, "tp1": sig.tp1, "tp2": sig.tp2} and s["status"] == sig.status
    assert s["events"] and s["events"][0]["kind"] == "NEW"
    flat = repr(p).lower() + repr(watchlist(db, NOW)).lower()
    for word in ("order_id", "lot", "qty", "quantity", "account", "api_key", "executor"):
        assert f"'{word}'" not in flat
    wl = watchlist(db, NOW)
    symbols = [r["symbol"] for r in wl["rows"]]
    assert len(symbols) == len(set(symbols)) == wl["total"] and wl["run"]["run_id"] == run.run_id
    assert wl["rows"][0]["status"] == "QUALIFIED"                                        # ordered as the screener reads: qualified first
    assert plans(db, "NOPEUSDT", NOW)["candidates"] == [] and plans(db, "", NOW)["symbol"] == ""


def test_the_terminal_module_reads_and_never_writes():
    src = (ROOT / "cryptohunter" / "terminal.py").read_text()
    for word in ("db.add(", ".commit(", ".delete(", ".flush(", ".merge(", "requests.", "httpx", "urlopen"):
        assert word not in src, word
        assert word not in (ROOT / "cryptohunter" / "terminal_smc.py").read_text(), word
    router = (ROOT / "app" / "routers" / "crypto_hunter.py").read_text()
    block = router.split("# ── terminal (v5.297)")[1].split("# ── admin")[0]
    # five routes at 5.297 / 5.298; 5.299 adds three more READERS (studies, overview, performance), 5.300 one (volume), 5.301 three (research: the Tester tab; market: the overview; zigzag: the recorded study); no writer
    assert block.count("@router.get(") == 12 and "@router.post(" not in block and "audit(" not in block and ".commit(" not in block


# ── the routes ──────────────────────────────────────────────────────────

def test_the_terminal_page_and_its_two_readings_answer_a_signed_in_user(scanned, user_client, monkeypatch):
    _at(monkeypatch)
    page = user_client.get("/crypto-hunter/terminal")
    assert page.status_code == 200
    html = page.text
    assert "CRYPTO HUNTER TERMINAL" in html and "RESEARCH — NON-EXECUTABLE · READ ONLY" in html and html.count('data-ch-strip="1"') == 1
    assert '/static/vendor/lightweight-charts-5.4.0.standalone.production.js' in html
    # its OWN screen: the dashboard's menu is not on it, and the dashboard's menu leads to it
    assert "bb-nav-group" not in html and 'href="/dashboard"' in html and 'href="/terminal/' not in html      # and no link to the SignalMesh Terminal
    assert 'href="/crypto-hunter/terminal"' in user_client.get("/crypto-hunter/runs").text
    # the two public market-data addresses the BROWSER may read the forming bar from are the scanner's own settings
    assert 'data-ws="wss://data-stream.binance.vision"' in html and 'data-rest="https://data-api.binance.vision"' in html
    for path in TABS:
        assert f'data-url="/crypto-hunter{path}"' in html
    assert "<form" not in html.split('id="cht"')[1].split("<script")[0]                     # the terminal itself has no form: it posts nothing

    r = user_client.get("/crypto-hunter/terminal/data?symbol=btcusdt&tfs=4h,1h,15m,5m,3m,15m")
    assert r.status_code == 200 and r.headers["cache-control"] == "no-store"
    d = r.json()
    assert d["symbol"] == "BTCUSDT" and d["executable"] is False and list(d["charts"]) == ["4h", "1h", "15m", "5m"]     # junk and repeats dropped
    assert all(c["n"] > 0 and c["freshness"]["state"] == "LIVE" for c in d["charts"].values())
    assert d["plans"]["symbol"] == "BTCUSDT" and d["as_of"].startswith("2026-10-21T12:00")

    sid = scanned[0].execute(__import__("sqlalchemy").text("select signal_id, symbol from ch_signals limit 1")).first()
    by_signal = user_client.get(f"/crypto-hunter/terminal/data?signal={sid[0]}&tfs=5m").json()
    assert by_signal["symbol"] == sid[1] and by_signal["charts"]["5m"]["n"] > 0
    assert user_client.get(f"/crypto-hunter/terminal?signal={sid[0]}").text.count(f'data-symbol="{sid[1]}"') == 1

    empty = user_client.get("/crypto-hunter/terminal/data?symbol=NOPEUSDT&bars=abc").json()
    assert empty["charts"]["15m"]["candles"] == [] and empty["charts"]["15m"]["freshness"]["state"] == "UNKNOWN"

    wl = user_client.get("/crypto-hunter/terminal/watchlist")
    assert wl.status_code == 200 and wl.json()["total"] == len(wl.json()["rows"]) > 0 and wl.json()["executable"] is False


def test_real_time_two_hours_on_the_same_candles_read_stale_through_the_route(scanned, user_client, monkeypatch):
    _at(monkeypatch, NOW + timedelta(hours=2))
    d = user_client.get("/crypto-hunter/terminal/data?symbol=BTCUSDT&tfs=5m,15m").json()
    assert d["charts"]["5m"]["freshness"]["state"] == "STALE" and d["charts"]["15m"]["freshness"]["state"] == "STALE"


def test_the_terminal_is_get_only_signed_in_only_and_closed_to_a_standard_account(client):
    from fastapi.testclient import TestClient

    from app.main import app
    from app.services.access import standard_allows

    anon = TestClient(app)
    for path in ("/crypto-hunter/terminal", "/crypto-hunter/terminal/data?symbol=BTCUSDT", "/crypto-hunter/terminal/watchlist", "/crypto-hunter/terminal/strip"):
        r = anon.get(path, follow_redirects=False)
        assert r.status_code in (302, 303, 307) and "/login" in r.headers["location"], path
        assert anon.post(path.split("?")[0], follow_redirects=False).status_code == 405
        assert standard_allows("GET", path.split("?")[0]) is False


# ── the tabs read the existing pages: their shape is held here ──────────

def test_every_crypto_hunter_page_keeps_the_shape_the_terminal_tabs_read(scanned, user_client, monkeypatch):
    """A tab fetches the page from its own route and shows what follows the heading, minus the strip. So each page must
    have: <main>, a heading inside it, and the strip marker AFTER that heading. A page that loses one fails HERE, not
    on the screen as an empty tab."""
    _at(monkeypatch)
    db, run = scanned
    from cryptohunter.models import ChCandidate, ChSignal

    cand = db.query(ChCandidate).filter_by(run_id=run.run_id).first()
    sig = db.query(ChSignal).first()
    pages = [f"/crypto-hunter{p}" for p in TABS] + [f"/crypto-hunter/candidate/{cand.run_id}/{cand.symbol}/{cand.family}", f"/crypto-hunter/signal/{sig.signal_id}",
                                                     f"/crypto-hunter/signal/{sig.signal_id}/card"]
    for url in pages:
        r = user_client.get(url)
        assert r.status_code == 200, url
        main = r.text.split("<main", 1)[1].split("</main>", 1)[0]
        h1, strip = main.find("<h1"), main.find('data-ch-strip="1"')
        assert 0 <= h1 < strip, url
        assert main.count('data-ch-strip="1"') == 1, url


# ── the chart library: one pinned file, from this server ────────────────

def test_the_chart_library_is_one_pinned_local_file_with_its_licence_and_credit(client):
    assert hashlib.sha256(VENDOR.read_bytes()).hexdigest() == VENDOR_SHA256
    assert "Apache License" in (VENDOR.parent / "lightweight-charts-LICENSE.txt").read_text()[:200]
    assert b"Licensed under Apache License 2.0" in VENDOR.read_bytes()[:400]
    src = TEMPLATE.read_text()
    base = Path("app/templates/dash/_base.html").read_text()
    scripts = re.findall(r'<script src="([^"]+)"', src)
    assert scripts == ["https://cdn.tailwindcss.com", "/static/vendor/lightweight-charts-5.4.0.standalone.production.js"]
    assert f'<script src="{scripts[0]}"></script>' in base                                        # the style script is the dashboard's own, nothing new
    assert 'href="https://www.tradingview.com/"' in src and "attributionLogo: true" in src        # the credit its licence asks for
    served = client.get("/static/vendor/lightweight-charts-5.4.0.standalone.production.js")
    assert served.status_code == 200 and hashlib.sha256(served.content).hexdigest() == VENDOR_SHA256


def test_the_page_never_writes_untrusted_text_as_html():
    src = TEMPLATE.read_text()
    assert "innerHTML" not in src and "document.write" not in src and "eval(" not in src


def test_the_live_price_is_the_browsers_alone_and_only_beside_real_stored_candles():
    """The forming bar comes from Binance's public market-data stream IN THE BROWSER. This server opens no connection
    for it, stores nothing of it, and hands a page only an address that is wss:// or https://. The page opens the stream
    only when every drawn series is Binance's own: never beside the synthetic test market, never for an unknown pair."""
    from cryptohunter import terminal
    from cryptohunter.terminal import live_addresses

    class S:
        binance_ws_url = "wss://data-stream.binance.vision/"
        binance_base_url = "https://data-api.binance.vision"

    assert live_addresses(S()) == ("wss://data-stream.binance.vision", "https://data-api.binance.vision")
    for bad_ws, bad_rest in (("ws://plain.example", "http://plain.example"), ("", ""), ('wss://a"b', "https://a b"), ("javascript:alert(1)", "//x")):
        S.binance_ws_url, S.binance_base_url = bad_ws, bad_rest
        assert live_addresses(S()) == ("", "")
    code = Path(terminal.__file__).read_text()
    assert "websocket" not in code.lower().replace("public market-data stream", "") and "requests" not in code and "httpx" not in code and "urllib" not in code

    src = TEMPLATE.read_text()
    assert "binance.vision" not in src and "binance.com" not in src                    # no address is written into the page: both come from the settings
    # two streams since 5.298, both to the ONE configured public address: the chart's pair, and the Market Watch mini-tickers
    assert src.count("new WebSocket(") == 2 and src.count("new WebSocket(WS.replace(") == 2
    outside = [m for m in re.findall(r"fetch\(([^,]+),", src) if not m.startswith("PREFIX") and m != "url"]
    # two outside readings: public candles (REST) and, since 5.298, the perpetual's public funding / open interest (PERP)
    assert len(outside) == 2 and sorted(o.split(".")[0] for o in outside) == ["REST", "perpAddress"] and "fetch(REST.replace(/\\/+$/, '') + '/api/v3/klines?symbol='" in src
    assert re.findall(r"getJson\((\w+) ", src) == ["PERP", "PERP"]
    assert src.count("{credentials: 'omit', cache: 'no-store'}") == 2                  # and no cookie of this site goes with either
    assert ".send(" not in src                                                         # nothing is ever sent up the stream
    gate = src.split("function liveWhyNot()")[1].split("\n  }")[0]
    assert "p.c.test_data" in gate and "p.c.source !== 'binance'" in gate and "no stored candles for this pair" in gate and "!state.show.live" in gate
    for words in ("display only", "NOT STORED YET", "this is the LAST STORED CLOSE, not a live price", "STALE · no message for", "CLOSED BARS ONLY"):
        assert words in src, words


# ── the Smart Money studies: the Terminal's, copied, on the bars the chart draws ─────────────────

def test_the_smart_money_studies_read_the_same_closed_bars_the_chart_draws(scanned):
    from cryptohunter import terminal_smc as S
    from cryptohunter.models import ChCandle
    from cryptohunter.terminal import SMC_STUDIES, chart, smc

    db, _ = scanned
    assert [k for k, _ in SMC_STUDIES] == ["sr", "fvg", "bos", "choch", "ob", "liq", "idm"]             # the Terminal's seven, in its order
    c, d = chart(db, "BTCUSDT", "15m", NOW, 300), smc(db, "BTCUSDT", "15m", NOW, 300)
    assert d["state"] == "OK" and d["executable"] is False and d["test_data"] is True and "display-only" in d["rule"]
    assert d["bars_used"] == c["n"] > 200 and d["through_bar"] == c["candles"][-1]["time"]             # exactly the drawn bars: no warm-up, no other bar
    assert d["through_close"] == int(NOW.timestamp()) and d["as_of"] == d["calculated_at"] == NOW.isoformat()
    # it is the copied function on those bars and nothing else
    bars = [{"t": b["time"], "o": b["open"], "h": b["high"], "l": b["low"], "c": b["close"]} for b in c["candles"]]
    direct = S.analyse("BTCUSDT", "15m", bars, source="synthetic")
    for k in ("swings", "structure", "pending", "fvg", "order_blocks", "liquidity", "inducement", "sr", "trend", "atr", "last_close"):
        assert d[k] == direct[k], k
    first, last = c["candles"][0]["time"], int(NOW.timestamp())
    for k in ("structure", "fvg", "order_blocks", "liquidity", "inducement", "sr"):
        assert all(first <= r["time"] <= last and r["confirmed_at"] <= last for r in d[k]), k           # nothing dated outside what is drawn, nothing from the future
    assert sum(len(d[k]) for k in ("structure", "fvg", "order_blocks", "liquidity", "sr")) > 0
    assert {r["kind"] for r in d["key_levels"]} >= {"PDH", "PDL"} and all(r["confirmed_at"] <= last for r in d["key_levels"])

    # a bar that is still forming is not a bar: the answer does not move when one is written
    step = timedelta(minutes=15)
    newest = db.query(ChCandle).filter_by(symbol="BTCUSDT", tf="15m").order_by(ChCandle.open_time.desc()).first()
    db.add(ChCandle(symbol="BTCUSDT", tf="15m", open_time=NOW, close_time=NOW + step, open=newest.close, high=newest.close * 3, low=newest.close / 3,
                    close=newest.close * 2, volume=1.0, quote_volume=1.5, source="synthetic"))
    db.commit()
    again = smc(db, "BTCUSDT", "15m", NOW, 300)
    assert all(again[k] == d[k] for k in ("structure", "fvg", "order_blocks", "liquidity", "inducement", "sr", "through_bar"))

    # too few bars, an unknown pair, a bad timeframe: a stated state and nothing drawn
    assert smc(db, "BTCUSDT", "15m", NOW, 10)["state"] == "TOO_FEW_BARS" and smc(db, "BTCUSDT", "15m", NOW, 10)["fvg"] == []
    nope = smc(db, "NOPEUSDT", "15m", NOW)
    assert nope["state"] == "NO_CANDLES" and nope["key_levels"] == [] and nope["sr"] == []
    assert smc(db, "BTCUSDT", "3m", NOW)["state"] == "NOT_AVAILABLE" and smc(db, "", "15m", NOW)["state"] == "NOT_AVAILABLE"


def test_the_smart_money_route_reads_and_changes_nothing(scanned, user_client, client, monkeypatch):
    _at(monkeypatch)
    db, _ = scanned
    count = lambda: [db.execute(__import__("sqlalchemy").text(f"select count(*) from {t}")).scalar() for t in ("ch_candles", "ch_candidates", "ch_signals", "ch_scan_runs")]
    before, plans_before = count(), user_client.get("/crypto-hunter/terminal/data?symbol=SOLUSDT&tfs=15m").json()["plans"]
    r = user_client.get("/crypto-hunter/terminal/smc?symbol=solusdt&tf=15m&bars=abc")
    assert r.status_code == 200 and r.headers["cache-control"] == "no-store"
    d = r.json()
    assert d["symbol"] == "SOLUSDT" and d["tf"] == "15m" and d["state"] == "OK" and d["executable"] is False and 200 < d["bars_used"] <= 300
    assert user_client.get("/crypto-hunter/terminal/smc?symbol=SOLUSDT&tf=1w").json()["state"] == "NOT_AVAILABLE"
    assert user_client.post("/crypto-hunter/terminal/smc", follow_redirects=False).status_code == 405
    db.expire_all()
    assert count() == before and user_client.get("/crypto-hunter/terminal/data?symbol=SOLUSDT&tfs=15m").json()["plans"] == plans_before
    assert client.get("/crypto-hunter/terminal/smc?symbol=SOLUSDT", follow_redirects=False).status_code in (302, 303, 307, 401)       # signed in only

    src = TEMPLATE.read_text()
    assert 'data-smc="{{ id }}"' in src and "state.smc = {}" in src and "smc: Object.assign({}, saved.smc || {})" in src     # all off until a person switches one on
    assert "attachPrimitive(smcPrimitive(p))" in src and "p.smc = null; p.smcErr" in src                # a failed reading leaves no old drawing
    for words in ("copied from the SignalMesh Terminal, not linked", "Display only", "display only, no rule reads it"):
        assert words in src, words
    # no Crypto Hunter engine module reads the studies
    for path in (ROOT / "cryptohunter").glob("*.py"):
        if path.name not in ("terminal.py", "terminal_smc.py", "terminal_studies.py", "terminal_panels.py", "terminal_volume.py", "terminal_research.py", "terminal_market.py", "terminal_zigzag.py"):      # the screen's own read models (5.299)
            assert "terminal_smc" not in path.read_text() and "from cryptohunter.terminal" not in path.read_text() and "from .terminal" not in path.read_text(), path.name


# ── his crypto package: VWAP, RSI 14, volume confirmation — each from the stored closed bars alone ─────────────

def _bars(n, tf_min=15, start=datetime(2026, 10, 20, 0, 0, tzinfo=timezone.utc), price=lambda i: 100.0 + i, vol=lambda i: 10.0 + i % 7):
    return [SimpleNamespace(open_time=start + timedelta(minutes=tf_min * i), open=price(i), high=price(i) + 1, low=price(i) - 1, close=price(i),
                            volume=vol(i), quote_volume=vol(i) * price(i), source="t") for i in range(n)]


def test_rsi_is_wilders_at_every_bar_and_a_flat_series_has_none():
    from cryptohunter.terminal import rsi_series

    import random
    rnd = random.Random(5)
    closes = [100.0]
    for _ in range(400):
        closes.append(closes[-1] * (1 + rnd.uniform(-0.01, 0.01)))
    out = rsi_series(closes, 14)
    assert out[:14] == [None] * 14 and all(v is not None and 0.0 <= v <= 100.0 for v in out[14:])
    # an independent writing of the same definition: seed = plain means of the first 14 changes, then alpha = 1/14
    ch = [closes[i] - closes[i - 1] for i in range(1, len(closes))]
    up, dn = [max(c, 0.0) for c in ch], [max(-c, 0.0) for c in ch]
    au, ad = sum(up[:14]) / 14, sum(dn[:14]) / 14
    want = {14: 100 - 100 / (1 + au / ad)}
    for k in range(14, len(ch)):
        au, ad = au + (up[k] - au) / 14, ad + (dn[k] - ad) / 14
        want[k + 1] = 100 - 100 / (1 + au / ad)
    assert all(out[i] == pytest.approx(w, rel=1e-9) for i, w in want.items())
    assert rsi_series([float(i) for i in range(40)], 14)[14:] == [100.0] * 26          # only gains
    assert rsi_series([float(-i) for i in range(40)], 14)[14:] == [0.0] * 26           # only losses
    assert rsi_series([7.0] * 40, 14) == [None] * 40                                    # flat: no RSI, not 50 and not 100
    assert rsi_series([1.0] * 14, 14) == [None] * 14 and rsi_series([], 14) == []


def test_vwap_is_the_days_traded_average_and_is_not_drawn_where_it_would_be_false():
    from cryptohunter.terminal import vwap_series

    bars = _bars(96 * 2 + 10)                                       # two whole UTC days of 15m bars and ten bars of a third
    v = vwap_series(bars, "15m")
    for i in (0, 1, 57, 95, 96, 150, 191, 192, 201):
        day0 = i - i % 96
        want = sum(b.quote_volume for b in bars[day0:i + 1]) / sum(b.volume for b in bars[day0:i + 1])
        assert v[i] == pytest.approx(want, rel=1e-12), i
    assert v[96] == pytest.approx(bars[96].close, rel=1e-12)                             # it starts again at 00:00 UTC
    # a series that begins in the middle of a day: nothing until the next 00:00 UTC, because the day's start was not read
    late = vwap_series(bars[40:], "15m")
    assert late[:56] == [None] * 56 and late[56] is not None
    # a missing bar: the rest of that day is not drawn, the next day is
    holed = bars[:120] + bars[121:]
    h = vwap_series(holed, "15m")
    assert h[119] is not None and all(x is None for x in h[120:191]) and h[191] is not None and holed[191].open_time.hour == 0
    # a bar with no volume figure: the same
    bars[10].quote_volume = None
    assert vwap_series(bars, "15m")[9] is not None and all(x is None for x in vwap_series(bars, "15m")[10:96]) and vwap_series(bars, "15m")[96] is not None
    assert vwap_series(_bars(30, tf_min=1440), "1d") == [None] * 30 and vwap_series(bars, "3m") == [None] * len(bars)


def test_volume_confirmation_is_the_scanners_own_baseline(scanned):
    from cryptohunter.indicators import median_quote_volume
    from cryptohunter.models import ChCandle
    from cryptohunter.terminal import RVOL_BASE, chart, volume_median_series

    db, _ = scanned
    assert RVOL_BASE == 96                                                               # config/crypto_hunter.yaml: rvol_baseline_candles_15m
    c = chart(db, "BTCUSDT", "15m", NOW, 300)
    rows = db.query(ChCandle).filter_by(symbol="BTCUSDT", tf="15m").filter(ChCandle.open_time <= NOW - timedelta(minutes=15)).order_by(ChCandle.open_time).all()
    med = median_quote_volume(rows[:-1], 96)                                             # exactly what families.metrics divides by
    assert c["vol_median"][-1]["value"] == pytest.approx(med, rel=1e-12) and c["vol_median"][-1]["time"] == c["candles"][-1]["time"]
    assert c["candles"][-1]["rvol"] == round(rows[-1].quote_volume / med, 3)
    m = volume_median_series(rows, 96)
    assert m[0] is None and m[47] is None and m[48] is not None                          # the scanner's floor: half the baseline, never fewer
    assert all(b["rvol"] is None or b["rvol"] >= 0 for b in c["candles"])
    assert c["rsi"] and c["rsi"][-1]["time"] == c["candles"][-1]["time"] and 0 <= c["rsi"][-1]["value"] <= 100
    times = {b["time"] for b in c["candles"]}
    assert all(pt["time"] in times for k in ("rsi", "vol_median", "atr") for pt in c[k])
    src = TEMPLATE.read_text()
    assert "last stored closed bar:" in src and 'data-show="rsi"' in src and "Volume (USDT) + median of" in src
