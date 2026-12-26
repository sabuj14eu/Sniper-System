"""CRYPTO HUNTER TERMINAL, v5.300 — Volume Profile and Anchored VWAP on the screen (plan 5.3, 5.4: MEASUREMENTS).

Shyam's order of 26 Dec 2026: "build Volume Profile and Anchored VWAP on the screen". What these tests hold:
- the profile keeps every unit of volume (the rows add up to the bars), a bar's volume goes only to the rows its own
  range touches, the point of control is the fullest row, and the value area is the smallest run of rows around it
  that the declared rule reaches with at least 70 %;
- the anchored VWAP is exactly sum(quote volume) / sum(base volume) since the anchor, bar by bar, and a later bar
  never changes an earlier value;
- what cannot be computed is REFUSED with its reason and draws nothing: an anchor older than the stored bars, an
  anchor that is not a bar of the timeframe, a hole after the anchor, a bar without a stored volume;
- the profile says from which bars it was built, never from bars rougher than the chart's, and says APPROXIMATE;
- the route is GET-only, signed-in only, closed to a standard account, writes nothing; the script sends nothing;
- they are levels: the answer carries no entry, stop, target, score or verdict, and no engine module reads it.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
NOW = datetime(2026, 10, 21, 12, 0, tzinfo=timezone.utc)                # a Wednesday
TPL = ROOT / "app" / "templates" / "dash" / "cryptohunter"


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


def _bar(low, high, qv, v=None):
    return SimpleNamespace(low=low, high=high, quote_volume=qv, volume=v)


# ── the arithmetic ──────────────────────────────────────────────────────

def test_the_profile_keeps_every_unit_of_volume_and_puts_it_only_where_the_bar_traded():
    from cryptohunter.terminal_volume import profile

    bars = [_bar(100, 110, 1000.0), _bar(105, 106, 3000.0), _bar(120, 120, 500.0)]
    p = profile(bars, rows=4)                                           # rows of 5: 100-105, 105-110, 110-115, 115-120
    assert (p["low"], p["high"], p["step"]) == (100, 120, 5.0)
    assert p["rows"] == [500.0, 3500.0, 0.0, 500.0]                     # half of bar 1 below 105, half above; bar 2 whole in row 1; the bar with no range in the top row
    assert sum(p["rows"]) == p["total"] == 4500.0                       # nothing lost, nothing invented
    assert p["poc_row"] == 1 and p["poc"] == 107.5 and (p["val"], p["vah"]) == (105.0, 110.0) and p["va_share"] == pytest.approx(3500 / 4500)

    import math
    many = [_bar(100 + 8 * math.sin(i / 9.0) - 1 - (i % 3), 100 + 8 * math.sin(i / 9.0) + 1 + (i % 4), 1000.0 + 37 * (i % 11)) for i in range(400)]
    q = profile(many)
    assert len(q["rows"]) == 40 and sum(q["rows"]) == pytest.approx(sum(b.quote_volume for b in many), rel=1e-6) and q["total"] == pytest.approx(sum(b.quote_volume for b in many), rel=1e-12)     # the rows are sent rounded to a cent
    assert q["rows"][q["poc_row"]] == max(q["rows"]) and q["low"] == min(b.low for b in many) and q["high"] == max(b.high for b in many)
    a, b = q["va_rows"]
    inside = sum(q["rows"][a:b + 1])
    assert a <= q["poc_row"] <= b and inside / q["total"] == pytest.approx(q["va_share"]) and q["va_share"] >= 0.70
    assert (inside - min(q["rows"][a], q["rows"][b])) / q["total"] < 0.70 or a == b      # the last row taken was needed
    assert q["val"] == pytest.approx(q["low"] + a * q["step"]) and q["vah"] == pytest.approx(q["low"] + (b + 1) * q["step"])
    one = profile([_bar(10, 20, 100.0)], rows=4)                         # a single bar: its volume in equal parts over its own range
    assert one["rows"] == [25.0, 25.0, 25.0, 25.0] and one["poc_row"] == 0     # a tie goes to the LOWER row, as declared
    assert profile([]) is None and profile([_bar(5, 5, 100.0)]) is None and profile([_bar(1, 2, None), _bar(1, 2, 0.0)]) is None


def test_the_anchored_vwap_is_quote_volume_over_base_volume_and_a_later_bar_changes_nothing_earlier():
    from cryptohunter.terminal_volume import anchored_vwap

    bars = [_bar(0, 0, 1000.0, 10.0), _bar(0, 0, 3000.0, 28.0), _bar(0, 0, 0.0, 0.0), _bar(0, 0, 500.0, 4.0)]
    pts = anchored_vwap(bars)
    assert [p["vwap"] for p in pts] == pytest.approx([100.0, 4000 / 38, 4000 / 38, 4500 / 42])      # a bar in which nothing traded keeps the value
    prices, vols = [100.0, 3000 / 28, 125.0], [10.0, 28.0, 4.0]
    mean = sum(p * v for p, v in zip(prices, vols)) / sum(vols)
    assert pts[3]["sd"] == pytest.approx((sum(v * (p - mean) ** 2 for p, v in zip(prices, vols)) / sum(vols)) ** 0.5)
    assert pts[0]["sd"] == 0.0
    assert anchored_vwap(bars[:2]) == pts[:2]                            # no look-ahead
    assert anchored_vwap([_bar(0, 0, 0.0, 0.0)]) == [{"vwap": None, "sd": None}]
    with pytest.raises(ValueError):
        anchored_vwap([_bar(0, 0, 1000.0, 10.0), _bar(0, 0, None, None)])


def test_calendar_anchors_are_utc_and_the_request_is_bounded_not_corrected():
    from cryptohunter.terminal_volume import MAX_ANCHORS, calendar_start, parse_anchors

    assert calendar_start("day", NOW) == datetime(2026, 10, 21, tzinfo=timezone.utc)
    assert calendar_start("week", NOW) == datetime(2026, 10, 19, tzinfo=timezone.utc)                 # Monday 00:00 UTC
    assert calendar_start("week", datetime(2026, 10, 19, 0, 0, tzinfo=timezone.utc)) == datetime(2026, 10, 19, tzinfo=timezone.utc)
    assert calendar_start("month", NOW) == datetime(2026, 10, 1, tzinfo=timezone.utc)
    got = parse_anchors("day, WEEK ,t:1798200000,day,foo")
    assert [(a["key"], a["kind"], a.get("error")) for a in got] == [("day", "day", None), ("week", "week", None), ("t:1798200000", "bar", None), ("foo", None, "unknown anchor")]
    assert got[2]["t"] == 1798200000 and parse_anchors("") == [] and parse_anchors(None) == []
    assert all(a.get("error") for a in parse_anchors("t:abc,t:-5,t:1.5,t:99999999999999999999,year"))
    assert len(parse_anchors("day,week,month,t:1,t:2,t:3")) == MAX_ANCHORS == 4


# ── the route ───────────────────────────────────────────────────────────

def test_the_profile_is_built_from_stored_bars_says_which_and_the_lines_are_the_exchanges_own_sums(scanned, user_client, monkeypatch):
    from cryptohunter.clock import TF_MINUTES
    from cryptohunter.models import ChCandle
    from cryptohunter.terminal import TIMEFRAMES

    _at(monkeypatch)
    db, _ = scanned
    chart = user_client.get("/crypto-hunter/terminal/data?symbol=SOLUSDT&tfs=15m&bars=300").json()["charts"]["15m"]
    r = user_client.get("/crypto-hunter/terminal/volume?symbol=solusdt&tf=15m&bars=300&profile=visible&anchors=day,week,month,t:1,foo")
    assert r.status_code == 200 and r.headers["cache-control"] == "no-store"
    d = r.json()
    assert d["symbol"] == "SOLUSDT" and d["executable"] is False and d["tested"] is False
    for word in ("entry", "sl", "tp1", "tp2", "score", "verdict", "direction", "signal"):               # levels, not a setup
        assert word not in d and word not in d["profile"] and all(word not in a for a in d["anchors"]), word
    pr = d["profile"]
    assert pr["kind"] == "visible" and "APPROXIMATE" in pr["note"] and "NOT MEASURED" in pr["note"] and pr["unit"].startswith("USDT")
    assert pr["built_from"] in TIMEFRAMES and TF_MINUTES[pr["built_from"]] <= TF_MINUTES["15m"]        # never rougher than the chart's own bars
    assert datetime.fromisoformat(pr["from"]).timestamp() == chart["candles"][0]["time"] == datetime.fromisoformat(pr["first_bar"]).timestamp()
    start = datetime.fromisoformat(pr["from"])
    used = [c for c in db.query(ChCandle).filter(ChCandle.symbol == "SOLUSDT", ChCandle.tf == pr["built_from"], ChCandle.open_time >= start).all()
            if c.open_time.replace(tzinfo=timezone.utc) + timedelta(minutes=TF_MINUTES[pr["built_from"]]) <= NOW]
    assert pr["bars"] == len(used) and len(pr["rows"]) == 40 and pr["holes"] == 0 and pr["partial"] == "" and pr["test_data"] is True and pr["source"] == "synthetic"
    assert sum(pr["rows"]) == pytest.approx(sum(c.quote_volume for c in used), rel=1e-6) == pytest.approx(pr["total"], rel=1e-6)
    assert pr["low"] == min(c.low for c in used) and pr["high"] == max(c.high for c in used) and pr["val"] <= pr["poc"] <= pr["vah"] and pr["va_share"] >= 0.70

    by = {a["key"]: a for a in d["anchors"]}
    assert list(by) == ["day", "week", "month", "t:1"]                                                  # at most four are read; the fifth is not answered at all
    day = by["day"]
    rows = (db.query(ChCandle).filter(ChCandle.symbol == "SOLUSDT", ChCandle.tf == "15m", ChCandle.open_time >= datetime(2026, 10, 21, tzinfo=timezone.utc))
            .order_by(ChCandle.open_time).all())
    rows = [c for c in rows if c.open_time.replace(tzinfo=timezone.utc) + timedelta(minutes=15) <= NOW]
    assert day["bars"] == len(rows) == len(day["points"]) == 48 and day["anchor"].startswith("2026-10-21T00:00") and "bands" in day["note"]
    sq = sb = 0.0
    for c, pt in zip(rows, day["points"]):                                                              # bar by bar: the exchange's own sums, nothing else
        sq, sb = sq + c.quote_volume, sb + c.volume
        assert pt["time"] == int(c.open_time.replace(tzinfo=timezone.utc).timestamp()) and pt["vwap"] == pytest.approx(sq / sb, rel=1e-9) and pt["sd"] >= 0
    assert {pt["time"] for pt in day["points"]} <= {c["time"] for c in chart["candles"]} and day["last"] == day["points"][-1]
    # refused, with the reason, and nothing to draw
    assert by["month"]["points"] == [] and "NOT AVAILABLE" in by["month"]["error"] and "after the anchor" in by["month"]["error"]      # older than the stored bars
    assert by["t:1"]["points"] == [] and "NOT AVAILABLE" in by["t:1"]["error"]
    odd = int(datetime(2026, 10, 21, 3, 7, tzinfo=timezone.utc).timestamp())                            # 03:07 is not the opening time of a 15m bar
    off = user_client.get(f"/crypto-hunter/terminal/volume?symbol=SOLUSDT&tf=15m&anchors=t:{odd}").json()["anchors"][0]
    assert off["points"] == [] and "not a bar of this timeframe" in off["error"]
    ahead = int((NOW + timedelta(hours=2)).timestamp())
    assert "in the future" in user_client.get(f"/crypto-hunter/terminal/volume?symbol=SOLUSDT&tf=15m&anchors=t:{ahead}").json()["anchors"][0]["error"]

    # the UTC-day profile comes from the finest stored bars of the day
    dayp = user_client.get("/crypto-hunter/terminal/volume?symbol=SOLUSDT&tf=1h&profile=day").json()["profile"]
    assert dayp["built_from"] == "5m" and dayp["from"].startswith("2026-10-21T00:00") and dayp["bars"] == 144 and d["anchors"] is not None
    assert user_client.get("/crypto-hunter/terminal/volume?symbol=SOLUSDT&tf=15m&profile=year").json()["profile"]["error"] == "unknown profile"
    assert user_client.get("/crypto-hunter/terminal/volume?symbol=SOLUSDT&tf=1w&profile=day").json()["error"] == "unknown timeframe"
    none = user_client.get("/crypto-hunter/terminal/volume?symbol=NOPEUSDT&tf=15m&profile=visible&anchors=day").json()
    assert none["profile"]["error"] == "no stored candles" and "NOT AVAILABLE" in none["anchors"][0]["error"]
    quiet = user_client.get("/crypto-hunter/terminal/volume?symbol=SOLUSDT&tf=15m").json()
    assert quiet["profile"] is None and quiet["anchors"] == []                                           # nothing asked, nothing computed


def test_a_hole_after_the_anchor_refuses_the_line_and_is_said_on_the_profile(scanned, user_client, monkeypatch):
    from cryptohunter.models import ChCandle

    _at(monkeypatch)
    db, _ = scanned
    for tf in ("5m", "15m"):
        db.query(ChCandle).filter(ChCandle.symbol == "ETHUSDT", ChCandle.tf == tf, ChCandle.open_time == datetime(2026, 10, 21, 6, 0)).delete(synchronize_session=False)
    db.commit()
    d = user_client.get("/crypto-hunter/terminal/volume?symbol=ETHUSDT&tf=15m&profile=day&anchors=day").json()
    assert d["anchors"][0]["points"] == [] and "a sum across a hole is not a sum" in d["anchors"][0]["error"]
    assert d["profile"]["holes"] == 1 and "NOT in this profile" in d["profile"]["partial"]              # drawn from what exists, and it says what is missing
    after = int(datetime(2026, 10, 21, 6, 15, tzinfo=timezone.utc).timestamp())                         # an anchor AFTER the hole is whole again
    ok = user_client.get(f"/crypto-hunter/terminal/volume?symbol=ETHUSDT&tf=15m&anchors=t:{after}").json()["anchors"][0]
    assert ok.get("error") is None and ok["bars"] == 23 and ok["kind"] == "bar"
    # a bar without a stored volume: refused, never read as zero
    row = db.query(ChCandle).filter(ChCandle.symbol == "BTCUSDT", ChCandle.tf == "15m", ChCandle.open_time == datetime(2026, 10, 21, 8, 0)).first()
    row.quote_volume = None
    db.commit()
    assert "without a stored volume" in user_client.get("/crypto-hunter/terminal/volume?symbol=BTCUSDT&tf=15m&anchors=day").json()["anchors"][0]["error"]


def test_the_volume_route_is_get_only_signed_in_only_closed_to_a_standard_account_and_writes_nothing(scanned, user_client, monkeypatch):
    from fastapi.testclient import TestClient

    from app.main import app
    from app.services.access import standard_allows

    _at(monkeypatch)
    db, _ = scanned
    sql = __import__("sqlalchemy").text
    tables = [r[0] for r in db.execute(sql("select name from sqlite_master where type='table' and name like 'ch_%'")).all()]
    count = lambda: {t: db.execute(sql(f"select count(*) from {t}")).scalar() for t in tables}          # noqa: E731
    before, audit_before = count(), db.execute(sql("select count(*) from audit_logs")).scalar()
    path = "/crypto-hunter/terminal/volume"
    assert user_client.get(path + "?symbol=BTCUSDT&tf=15m&profile=week&anchors=day,week").status_code == 200
    anon = TestClient(app)
    r = anon.get(path + "?symbol=BTCUSDT", follow_redirects=False)
    assert r.status_code in (302, 303, 307) and "/login" in r.headers["location"]
    assert anon.post(path, follow_redirects=False).status_code == 405 and user_client.post(path, follow_redirects=False).status_code == 405
    assert standard_allows("GET", path) is False
    db.expire_all()
    assert count() == before and db.execute(sql("select count(*) from audit_logs")).scalar() == audit_before


def test_the_read_model_only_reads_and_no_engine_module_reads_it():
    src = (ROOT / "cryptohunter" / "terminal_volume.py").read_text()
    for word in ("db.add(", ".commit(", ".delete(", ".flush(", ".merge(", "requests.", "httpx", "urlopen", "socket", "subprocess", "open("):
        assert word not in src, word
    users = sorted(str(p.relative_to(ROOT)) for base in ("cryptohunter", "app", "agents") for p in (ROOT / base).rglob("*.py")
                   if "terminal_volume" in p.read_text() and p.name != "terminal_volume.py")
    assert users == ["app/routers/crypto_hunter.py"]


# ── the page ────────────────────────────────────────────────────────────

def test_the_page_offers_them_as_measurements_and_the_script_sends_nothing(scanned, user_client, monkeypatch):
    import re

    _at(monkeypatch)
    html = user_client.get("/crypto-hunter/terminal").text
    for mark in ('id="cht-vp"', '<option value="visible">', '<option value="day">', '<option value="week">', 'data-avwap="day"', 'data-avwap="week"', 'data-avwap="month"',
                 'id="cht-avwap-pick"', "Volume — measurements (levels, no entry)", "function volPaint(", "function volLegend("):
        assert mark in html, mark
    page = (TPL / "terminal.html").read_text()
    assert '{% include "dash/cryptohunter/_terminal_volume.js" %}' in page and "volLegend(p, sb);" in page and "loadVol();" in page
    assert "p.candle.attachPrimitive(volPrimitive(p));" in page and "state.vp = ''; state.avwap = [];" in page         # "Reset the layout" switches them off too
    # the top bar lies above the chart library's pane separators (z-index 50): a menu row under one of them could not be clicked
    assert int(re.search(r"\.t-top \{[^}]*z-index: (\d+);", page).group(1)) > 50
    src = (TPL / "_terminal_volume.js").read_text()
    assert src.lstrip().startswith("{% raw %}") and src.rstrip().endswith("{% endraw %}") and src.count("{%") == 2
    for word in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "new Function", ".send(", "new WebSocket(", "XMLHttpRequest", "sendBeacon",
                 "binance", "http://", "https://", "method:", "'POST'", '"POST"', "document.cookie", "localStorage"):
        assert word not in src, word
    assert re.findall(r"fetch\(([^,]+),", src) == ["PREFIX + '/terminal/volume?symbol=' + encodeURIComponent(sym) + '&tf=' + encodeURIComponent(p.tf) + '&bars=' + state.bars + '&profile=' + encodeURIComponent(state.vp) + '&anchors=' + encodeURIComponent(state.avwap.join('"]
    assert "credentials: 'same-origin'" in src
    assert "volDrop(p); p.volData = null; p.volErr =" in src and "NOT READ" in src                       # an old drawing is not left on the chart
    assert "'APPROXIMATE'" in src and "line exact · bands approximate · UNTESTED" in src and "an.error" in src and "pr.error" in src
    assert "autoscaleInfoProvider: function () { return null; }" in src                                  # the lines never squeeze the candles
