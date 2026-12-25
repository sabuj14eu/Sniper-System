"""v5.297 — CRYPTO HUNTER TERMINAL: a VIEW over what Crypto Hunter already holds.

What these tests hold:
- the chart draws stored CLOSED candles only, oldest first, and never invents a bar (a gap is counted, not filled);
- freshness is said by the engine's own rule (LIVE / STALE / UNKNOWN), and an unknown pair is UNKNOWN, not an error page;
- the EMA and ATR lines are the engine's arithmetic at every bar, not a second formula;
- the plans drawn are the scanner's stored levels, unchanged, with no order field;
- the three routes are GET-only, signed-in only, closed to a standard account, and write nothing;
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
VENDOR = ROOT / "app" / "static" / "vendor" / "lightweight-charts-4.2.3.standalone.production.js"
VENDOR_SHA256 = "c7dda807d662a95b3d257119ed315cec669e3bdf5aaece75c480a39307f23540"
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
                                                        ("ema200", "ema", 200)]                 # the Terminal's five, in its order
    assert [i[0] for i in INDICATORS if i[5]] == ["ema20", "ema50"]                               # on by default: the scanner's own two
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
    assert set(live["lines"]) == {"sma20", "ema20", "ema50", "ema100", "ema200"}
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
    router = (ROOT / "app" / "routers" / "crypto_hunter.py").read_text()
    block = router.split("# ── terminal (v5.297)")[1].split("# ── admin")[0]
    assert block.count("@router.get(") == 3 and "@router.post(" not in block and "audit(" not in block and ".commit(" not in block


# ── the routes ──────────────────────────────────────────────────────────

def test_the_terminal_page_and_its_two_readings_answer_a_signed_in_user(scanned, user_client, monkeypatch):
    _at(monkeypatch)
    page = user_client.get("/crypto-hunter/terminal")
    assert page.status_code == 200
    html = page.text
    assert "Crypto Hunter — Terminal" in html and "RESEARCH — NON-EXECUTABLE" in html and 'data-ch-strip="1"' in html
    assert '/static/vendor/lightweight-charts-4.2.3.standalone.production.js' in html
    assert re.search(r'<details class="bb-nav-group" data-group="CRYPTO HUNTER" data-active="1" open', html)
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
    for path in ("/crypto-hunter/terminal", "/crypto-hunter/terminal/data?symbol=BTCUSDT", "/crypto-hunter/terminal/watchlist"):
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
    assert re.findall(r'<script src="([^"]+)"', src) == ["/static/vendor/lightweight-charts-4.2.3.standalone.production.js"]     # no new outside script
    assert 'href="https://www.tradingview.com/"' in src and "attributionLogo: true" in src        # the credit its licence asks for
    assert "fetch(" in src and all("http" not in m for m in re.findall(r"fetch\(([^,)]+)", src))   # the page reads this server only
    served = client.get("/static/vendor/lightweight-charts-4.2.3.standalone.production.js")
    assert served.status_code == 200 and hashlib.sha256(served.content).hexdigest() == VENDOR_SHA256


def test_the_page_never_writes_untrusted_text_as_html():
    src = TEMPLATE.read_text()
    assert "innerHTML" not in src and "document.write" not in src and "eval(" not in src
