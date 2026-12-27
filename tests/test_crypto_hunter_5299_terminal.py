"""CRYPTO HUNTER TERMINAL, v5.299 — a trading screen: a person's own studies, his own drawings, Details, Performance.

Shyam's word of 26 Dec 2026: "make terminal more informatic as tradingview ... this terminal not look professional
trading platforms sir. Need more flexibility". What these tests hold:
- every added study is its textbook formula (held against a second, plain computation) on CLOSED bars, and a later
  candle never changes an earlier value (the series cut short gives the same numbers);
- a request is bounded and never "corrected": a number outside its range is an error with the range in it;
- the studies are computed on exactly the bars the chart draws (same times), say UNTESTED, and are stored nowhere;
- Details shows a change only from whole, fresh stored bars — otherwise the reason — and carries no score or verdict;
- Performance is the Performance page's own numbers and the running sum of result R; synthetic rows never enter it,
  cells are in name order (never ranked), and n below the Evidence Law floor says so;
- the three new routes are GET-only, signed-in only, closed to a standard account, and write nothing;
- the page's new scripts open no connection of their own, send nothing, and keep a person's drawings in his browser;
- no engine module reads any of it.
"""
from __future__ import annotations

import math
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
NOW = datetime(2026, 10, 21, 12, 0, tzinfo=timezone.utc)
TPL = ROOT / "app" / "templates" / "dash" / "cryptohunter"
TEMPLATE = TPL / "terminal.html"
SCRIPTS = ("_terminal_studies.js", "_terminal_draw.js", "_terminal_panels.js")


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


def _bars(n, step=15, start=datetime(2026, 10, 20, tzinfo=timezone.utc)):
    """A series that trends, turns and ranges, with bars of uneven size — nothing in it is flat or symmetric."""
    out = []
    for i in range(n):
        mid = 100 + 12 * math.sin(i / 17.0) + 5 * math.sin(i / 5.3) + i * 0.03
        rng = 0.6 + 0.5 * abs(math.sin(i * 1.7))
        op, cl = mid - 0.3 * math.cos(i), mid + 0.3 * math.cos(i * 0.9)
        out.append(SimpleNamespace(open_time=start + timedelta(minutes=step * i), open=op, high=max(op, cl) + rng, low=min(op, cl) - rng, close=cl,
                                   volume=10.0 + (i % 7), quote_volume=1000.0 + 10 * (i % 11), taker_buy_quote=500.0, n_trades=5, source="binance"))
    return out


def _close(a, b):
    return (a is None and b is None) or (a is not None and b is not None and abs(a - b) < 1e-9)


# ── the arithmetic, each against a second plain computation ─────────────

def test_weighted_average_donchian_and_keltner_are_their_definitions_and_nothing_before_n_bars():
    from cryptohunter.terminal import atr_series, ema_series
    from cryptohunter.terminal_studies import donchian_series, keltner_series, wma_series

    rows = _bars(120)
    closes = [r.close for r in rows]
    w = wma_series(closes, 10)
    assert w[:9] == [None] * 9 and len(w) == 120
    for i in (9, 40, 119):
        assert abs(w[i] - sum(closes[i - 9 + j] * (j + 1) for j in range(10)) / 55.0) < 1e-9          # 1 + 2 + … + 10 = 55; the newest weighs most
    assert wma_series(closes[:5], 10) == [None] * 5 and wma_series([1.0, 2.0, 3.0], 3)[2] == pytest.approx((1 + 4 + 9) / 6)

    up, lo, mid = donchian_series(rows, 20)
    assert up[18] is None and lo[18] is None and mid[18] is None
    for i in (19, 77, 119):
        assert up[i] == max(r.high for r in rows[i - 19:i + 1]) and lo[i] == min(r.low for r in rows[i - 19:i + 1]) and mid[i] == (up[i] + lo[i]) / 2

    kmid, kup, klo = keltner_series(rows, 20, 1.5)
    e, a = ema_series(closes, 20), atr_series(rows, 20)
    for i in range(120):
        if e[i] is None or a[i] is None:
            assert kmid[i] is None and kup[i] is None and klo[i] is None                              # no band, and no middle line alone either
        else:
            assert _close(kmid[i], e[i]) and _close(kup[i], e[i] + 1.5 * a[i]) and _close(klo[i], e[i] - 1.5 * a[i])


def test_supertrend_trails_the_close_and_turns_only_on_a_close_through_the_line_of_the_bar_before():
    from cryptohunter.terminal import atr_series
    from cryptohunter.terminal_studies import supertrend_series

    rows = _bars(400)
    line, dirs = supertrend_series(rows, 10, 3.0)
    atr = atr_series(rows, 10)
    first = next(i for i, a in enumerate(atr) if a is not None)
    assert all(v is None for v in line[:first]) and all(d is None for d in dirs[:first]) and line[first] is not None
    assert set(d for d in dirs if d is not None) == {1, -1}                                           # the series turns both ways
    turns = 0
    for i in range(first + 1, 400):
        if dirs[i] == dirs[i - 1]:
            # the line only ever follows: up in an up trend, down in a down trend
            assert (line[i] >= line[i - 1] - 1e-9) if dirs[i] == 1 else (line[i] <= line[i - 1] + 1e-9), i
            assert (rows[i].close >= line[i - 1] - 1e-9) if dirs[i] == 1 else (rows[i].close <= line[i - 1] + 1e-9), i
        else:
            turns += 1
            assert (rows[i].close > line[i - 1]) if dirs[i] == 1 else (rows[i].close < line[i - 1]), i   # a CLOSE through yesterday's line, nothing less
    assert turns >= 4


def test_ichimoku_values_are_at_the_bar_they_were_computed_on_and_the_page_is_told_how_far_to_move_them():
    from cryptohunter.terminal_studies import compute, ichimoku_series, parse_spec

    rows = _bars(150)
    s = ichimoku_series(rows, 9, 26, 52)
    mid = lambda i, n: (max(r.high for r in rows[i - n + 1:i + 1]) + min(r.low for r in rows[i - n + 1:i + 1])) / 2     # noqa: E731
    for i in (51, 90, 149):
        assert _close(s["tenkan"][i], mid(i, 9)) and _close(s["kijun"][i], mid(i, 26)) and _close(s["span_b"][i], mid(i, 52))
        assert _close(s["span_a"][i], (mid(i, 9) + mid(i, 26)) / 2) and s["chikou"][i] == rows[i].close
    assert s["span_b"][50] is None and s["kijun"][24] is None and s["tenkan"][7] is None
    one = compute(parse_spec("ichimoku:9:26:52")[0], rows, "15m", "#fff")
    shifts = {p["name"]: p["shift"] for p in one["plots"]}
    assert shifts == {"tenkan": 0, "kijun": 0, "span_a": 26, "span_b": 26, "chikou": -26} and one["cloud"] == ["span_a", "span_b"]
    assert "26 bars AHEAD" in one["note"]                                                              # the screen says the spans are drawn ahead


def test_stochastic_rsi_adx_and_obv_are_their_definitions():
    from cryptohunter.terminal import rsi_series
    from cryptohunter.terminal_studies import adx_series, obv_series, stoch_rsi_series

    rows = _bars(300)
    closes = [r.close for r in rows]
    kk, dd = stoch_rsi_series(closes, 14, 14, 3, 3)
    rsi = rsi_series(closes, 14)
    raw = lambda i: (rsi[i] - min(rsi[i - 13:i + 1])) / (max(rsi[i - 13:i + 1]) - min(rsi[i - 13:i + 1])) * 100     # noqa: E731
    for i in (60, 150, 299):
        assert _close(kk[i], (raw(i) + raw(i - 1) + raw(i - 2)) / 3) and _close(dd[i], (kk[i] + kk[i - 1] + kk[i - 2]) / 3)
    assert all(v is None or 0 <= v <= 100 for v in kk + dd) and kk[26] is None
    flat = stoch_rsi_series([100.0 + i for i in range(80)], 14, 14, 3, 3)                              # an RSI that never moved has no place inside its own range
    assert all(v is None for v in flat[0])

    up = [SimpleNamespace(high=100 + i + 1, low=100 + i - 1, close=100 + i + 0.5) for i in range(80)]
    adx, pdi, mdi = adx_series(up, 14)
    assert adx[26] is None and adx[27] is not None and pdi[13] is None and pdi[14] is not None          # +DI after n bars, ADX after 2n
    assert pdi[-1] > 40 and mdi[-1] == 0 and adx[-1] > 95                                               # only up moves: all the direction is on one side
    dn = [SimpleNamespace(high=200 - i + 1, low=200 - i - 1, close=200 - i - 0.5) for i in range(80)]
    adx2, pdi2, mdi2 = adx_series(dn, 14)
    assert mdi2[-1] > 40 and pdi2[-1] == 0 and adx2[-1] > 95
    a3, p3, m3 = adx_series(rows, 14)
    assert all(v is None or 0 <= v <= 100 for v in a3 + p3 + m3)
    still = [SimpleNamespace(high=5.0, low=5.0, close=5.0) for _ in range(60)]
    assert adx_series(still, 14) == ([None] * 60, [None] * 60, [None] * 60)                             # a market that did not move has no direction

    obv, restarts = obv_series(rows[:50], "15m")
    run, plain = 0.0, [0.0]
    for i in range(1, 50):
        run += rows[i].volume if rows[i].close > rows[i - 1].close else -rows[i].volume if rows[i].close < rows[i - 1].close else 0.0
        plain.append(run)
    assert restarts == 0 and all(_close(a, b) for a, b in zip(obv, plain))
    holed = rows[:20] + rows[25:50]                                                                     # five bars missing: a sum across the hole is not a sum
    obv2, restarts2 = obv_series(holed, "15m")
    assert restarts2 == 1 and obv2[20] == 0.0 and obv2[19] == plain[19]
    novol = [SimpleNamespace(**{**vars(r), "volume": None if i == 10 else r.volume}) for i, r in enumerate(rows[:30])]
    obv3, restarts3 = obv_series(novol, "15m")
    assert obv3[10] is None and obv3[11] == 0.0 and restarts3 == 1


def test_a_later_candle_never_changes_an_earlier_value_of_any_study():
    """CLOSED bars only, and no look-ahead: the same study on the series cut short gives the same numbers."""
    from cryptohunter.terminal_studies import KINDS, compute, parse_spec

    rows = _bars(360)
    items = (parse_spec("ma:sma:20;ma:ema:34;ma:wma:25;bb:20:2;donchian:20;keltner:20:2;supertrend:10:3") +
             parse_spec("ichimoku:9:26:52;rsi:7;stochrsi:14:14:3:3;macd:12:26:9;atr:14;adx:14;obv"))
    assert sorted({i["kind"] for i in items}) == sorted(KINDS) and not any(i.get("error") for i in items)
    for it in items:
        whole = compute(it, rows, "15m", "#fff")
        cut = compute(it, rows[:240], "15m", "#fff")
        assert whole["label"] and whole["where"] == KINDS[it["kind"]][1] and whole["plots"]
        for a, b in zip(whole["plots"], cut["plots"]):
            assert a["name"] == b["name"] and len(a["values"]) == 360 and len(b["values"]) == 240
            assert all(_close(x, y) for x, y in zip(a["values"][:240], b["values"])), (it["key"], a["name"])
            assert any(v is not None for v in a["values"]), (it["key"], a["name"])


# ── the request: bounded, and never corrected ───────────────────────────

def test_a_request_is_bounded_and_a_number_outside_its_range_is_an_error_not_a_clamp():
    from cryptohunter.terminal_studies import KINDS, MAX_ITEMS, catalogue, parse_spec

    ok = parse_spec("MA:EMA:34; bb:20:2.5 ;rsi:7;obv")
    assert [(i["kind"], i["params"]) for i in ok] == [("ma", {"type": "ema", "n": 34}), ("bb", {"n": 20, "k": 2.5}), ("rsi", {"n": 7}), ("obv", {})]
    assert [i["key"] for i in parse_spec("rsi:7;RSI:7;rsi:7")] == ["rsi:7"]                             # a repeated item is answered once
    bad = {i["key"]: i.get("error") for i in parse_spec("ma:ema:5000;ma:hull:20;rsi:1;rsi:x;foo:1;macd:26:12:9;ichimoku:30:26:52;rsi:7:9;ma:ema:20.5")}
    assert all(bad.values()), bad                                                                      # every one of them refused
    assert "500" in bad["ma:ema:5000"] and "2" in bad["rsi:1"] and bad["foo:1"] == "unknown study"      # the range is in the answer
    assert bad["macd:26:12:9"] == "fast must be below slow" and "tenkan" in bad["ichimoku:30:26:52"]
    assert parse_spec("bb:20")[0]["params"] == {"n": 20, "k": 2.0} and parse_spec("macd")[0]["params"] == {"fast": 12, "slow": 26, "signal": 9}     # a number left out is the declared default
    assert len(parse_spec(";".join("ma:ema:%d" % n for n in range(10, 60)))) == MAX_ITEMS == 12
    assert parse_spec("") == [] and parse_spec(None) == []
    cat = catalogue()
    assert [c["kind"] for c in cat] == list(KINDS)
    for c in cat:                                                                                      # the page's own default is a request the server accepts
        key = ":".join([c["kind"]] + [str(p["default"]) for p in c["params"]])
        assert not parse_spec(key)[0].get("error"), key
        for p in c["params"]:
            assert (p["choices"] and p["default"] in p["choices"]) if p["type"] == "choice" else (p["min"] <= p["default"] <= p["max"])


# ── the routes ──────────────────────────────────────────────────────────

def test_the_studies_route_answers_on_the_bars_the_chart_draws_says_untested_and_stores_nothing(scanned, user_client, monkeypatch):
    _at(monkeypatch)
    db, _ = scanned
    sql = __import__("sqlalchemy").text
    count = lambda: [db.execute(sql(f"select count(*) from {t}")).scalar() for t in ("ch_candles", "ch_candidates", "ch_signals", "ch_scan_runs", "ch_outcomes")]   # noqa: E731
    before = count()
    chart = user_client.get("/crypto-hunter/terminal/data?symbol=SOLUSDT&tfs=15m&bars=300").json()["charts"]["15m"]
    r = user_client.get("/crypto-hunter/terminal/studies?symbol=solusdt&tf=15m&bars=300&spec=ma:ema:20;rsi:14;supertrend:10:3;ma:ema:5000;ichimoku:9:26:52")
    assert r.status_code == 200 and r.headers["cache-control"] == "no-store"
    d = r.json()
    assert d["symbol"] == "SOLUSDT" and d["tf"] == "15m" and d["executable"] is False and d["tested"] is False and "UNTESTED" in d["note"]
    assert d["times"] == [c["time"] for c in chart["candles"]] and d["n"] == chart["n"] and d["step"] == 900 and d["test_data"] is True
    by = {i["key"]: i for i in d["items"]}
    assert list(by) == ["ma:ema:20", "rsi:14", "supertrend:10:3", "ma:ema:5000", "ichimoku:9:26:52"]
    assert by["ma:ema:5000"]["error"] and by["ma:ema:5000"]["plots"] == []                              # refused, and nothing of it is drawn
    for key in ("ma:ema:20", "rsi:14", "supertrend:10:3", "ichimoku:9:26:52"):
        assert all(len(p["values"]) == d["n"] for p in by[key]["plots"]) and by[key]["empty"] is False
    # the same arithmetic as the chart's own EMA 20 and RSI 14 lines, bar for bar
    ema20 = {x["time"]: x["value"] for x in chart["lines"]["ema20"]}
    for t, v in zip(d["times"], by["ma:ema:20"]["plots"][0]["values"]):
        assert (v is None and t not in ema20) or abs(v - ema20[t]) < 1e-6
    rsi = {x["time"]: x["value"] for x in chart["rsi"]}
    for t, v in zip(d["times"], by["rsi:14"]["plots"][0]["values"]):
        assert (v is None and t not in rsi) or abs(v - rsi[t]) < 1e-6
    assert by["rsi:14"]["range"] == [0, 100] and by["rsi:14"]["levels"] == [70, 30] and by["rsi:14"]["where"] == "pane"

    short = user_client.get("/crypto-hunter/terminal/studies?symbol=SOLUSDT&tf=1d&spec=ma:sma:400").json()["items"][0]
    assert short["empty"] is True and "NOT ENOUGH STORED BARS" in short["note"]                         # said, not drawn as a guess
    assert user_client.get("/crypto-hunter/terminal/studies?symbol=SOLUSDT&tf=1w&spec=rsi:14").json()["error"] == "unknown timeframe"
    none = user_client.get("/crypto-hunter/terminal/studies?symbol=NOPEUSDT&tf=15m&spec=rsi:14").json()
    assert none["n"] == 0 and none["items"][0]["error"] == "no stored candles"
    assert user_client.get("/crypto-hunter/terminal/studies?symbol=SOLUSDT&tf=15m&bars=abc").json()["items"] == []
    db.expire_all()
    assert count() == before


def test_details_shows_a_change_only_from_whole_fresh_stored_bars_and_carries_no_score(scanned, user_client, monkeypatch):
    from cryptohunter.terminal import TIMEFRAMES
    from cryptohunter.terminal_panels import SPANS

    _at(monkeypatch)
    r = user_client.get("/crypto-hunter/terminal/overview?symbol=btcusdt")
    assert r.status_code == 200 and r.headers["cache-control"] == "no-store"
    d = r.json()
    assert d["symbol"] == "BTCUSDT" and d["executable"] is False and d["tested"] is False and [x["tf"] for x in d["rows"]] == list(TIMEFRAMES)
    assert [s["label"] for s in d["spans"]] == [s[0] for s in SPANS] and "No total and no verdict" in d["note"]
    for forbidden in ("score", "verdict", "signal", "rating", "recommendation", "direction"):          # measurements only: nothing that reads as a call
        assert forbidden not in d and all(forbidden not in row for row in d["rows"]), forbidden
    chart = user_client.get("/crypto-hunter/terminal/data?symbol=BTCUSDT&tfs=15m,1h&bars=300").json()["charts"]
    row = {x["tf"]: x for x in d["rows"]}
    assert row["15m"]["close"] == chart["15m"]["candles"][-1]["close"] and row["15m"]["freshness"]["state"] == "LIVE"
    assert abs(row["15m"]["rsi"] - chart["15m"]["rsi"][-1]["value"]) < 1e-6 and abs(row["15m"]["atr"] - chart["15m"]["atr_last"]) < 1e-6
    assert row["15m"]["trend"] in ("UP", "DOWN", "FLAT") and row["15m"]["rvol"] == pytest.approx(chart["15m"]["candles"][-1]["rvol"], abs=1e-3)
    for x in d["rows"]:                                                                                # no EMA 200, no opinion about it
        assert (x["ema200"] is None) == (x["vs_ema200"] is None)
    day = d["spans"][2]
    bars = chart["1h"]["candles"]
    assert day["label"] == "24h" and day["pct"] == pytest.approx((bars[-1]["close"] - bars[-25]["close"]) / bars[-25]["close"] * 100, abs=1e-3)
    assert d["range_24h"]["high"] == max(b["high"] for b in bars[-24:]) and d["range_24h"]["low"] == min(b["low"] for b in bars[-24:])
    for s in d["spans"]:
        assert (s["pct"] is None) == bool(s["why"])                                                    # a number, or the reason there is none

    # two hours later the same stored bars are STALE: no change is shown from them, and the row says so
    _at(monkeypatch, NOW + timedelta(hours=2))
    late = user_client.get("/crypto-hunter/terminal/overview?symbol=BTCUSDT").json()
    assert {x["tf"]: x["freshness"]["state"] for x in late["rows"]}["5m"] == "STALE"
    assert late["spans"][0]["pct"] is None and "STALE" in late["spans"][0]["why"] and late["spans"][1]["pct"] is None
    assert user_client.get("/crypto-hunter/terminal/overview?symbol=").json()["error"] == "no such pair"
    empty = user_client.get("/crypto-hunter/terminal/overview?symbol=NOPEUSDT").json()
    assert all(x["n"] == 0 and x["close"] is None and x["freshness"]["state"] == "UNKNOWN" for x in empty["rows"]) and empty["range_24h"] is None


def _resolved_rows(db, results):
    """Real (non-synthetic) resolved signals, copied from a scanned row so every column has a lawful value."""
    from cryptohunter.models import ChSignal

    src = db.query(ChSignal).first()
    cols = [c.name for c in ChSignal.__table__.columns if c.name != "id"]
    made = []
    for i, (sym, fam, side, r, source) in enumerate(results):
        row = ChSignal(**{c: getattr(src, c) for c in cols})
        row.signal_id, row.symbol, row.family, row.direction = "T5299-%02d" % i, sym, fam, side
        row.status, row.status_reason, row.entry_state, row.result_r = "COMPLETED", ("TP2 hit" if r > 0 else "SL hit"), "TRIGGERED", r
        row.data_source, row.data_label = source, ""
        row.status_candle_ts = NOW - timedelta(hours=100 - i)
        row.created_at = row.updated_at = NOW - timedelta(hours=200 - i)
        db.add(row)
        made.append(row)
    db.commit()
    return made


def test_performance_is_the_performance_pages_own_numbers_and_synthetic_rows_never_enter(scanned, user_client, monkeypatch):
    from cryptohunter.readmodel import EVIDENCE_LUCK, VALIDATION_NOTE, performance

    _at(monkeypatch)
    db, _ = scanned
    first = user_client.get("/crypto-hunter/terminal/performance?symbol=SOLUSDT")
    assert first.status_code == 200 and first.headers["cache-control"] == "no-store"
    d0 = first.json()
    assert d0["total"]["n"] == 0 and d0["curve"] == [] and d0["cells"] == [] and d0["synthetic_excluded"] is True     # the scan was SYNTHETIC: none of it counts
    assert d0["validation"] == VALIDATION_NOTE and d0["executable"] is False and d0["pair"]["n"] == 0 and d0["total"]["label"] == EVIDENCE_LUCK

    results = [("SOLUSDT", "RANGE_EDGE_LIMIT", "SELL", -1.0, "binance"), ("BTCUSDT", "PULLBACK_LIMIT", "BUY", 2.0, "binance"), ("SOLUSDT", "PULLBACK_LIMIT", "BUY", 1.5, "binance"),
               ("ETHUSDT", "PULLBACK_LIMIT", "SELL", -1.0, "binance"), ("SOLUSDT", "PULLBACK_LIMIT", "BUY", -1.0, "binance"), ("SOLUSDT", "PULLBACK_LIMIT", "BUY", 9.0, "synthetic")]
    _resolved_rows(db, results)
    d = user_client.get("/crypto-hunter/terminal/performance?symbol=solusdt").json()
    page = performance(db)
    real = [r for r in results if r[4] != "synthetic"]
    assert d["total"]["n"] == page["total"]["n"] == len(real) == d["curve_total"] == len(d["curve"])
    for k in ("wins", "losses", "win_rate_pct", "mean_r", "gross_r", "profit_factor", "max_drawdown_r", "label", "verdict"):
        assert d["total"][k] == page["total"][k], k                                                    # the page's numbers, not a second arithmetic
    assert d["total"]["profit_factor"] is None and d["total"]["max_drawdown_r"] is None                # n < 20: neither is claimed
    assert d["total"]["label"] == EVIDENCE_LUCK and "CANNOT SEPARATE" in d["total"]["verdict"]
    run, seen = 0.0, []
    for r in real:                                                                                     # in the order the outcome candles closed
        run += r[3]
        seen.append(round(run, 3))
    assert [c["cum"] for c in d["curve"]] == seen and [c["r"] for c in d["curve"]] == [r[3] for r in real]
    assert d["curve"][-1]["cum"] == pytest.approx(d["total"]["gross_r"]) and all(c["dd"] <= 0 for c in d["curve"])
    assert all(9.0 != c["r"] for c in d["curve"])                                                      # the synthetic +9 R is nowhere
    names = [(c["family"], c["direction"]) for c in d["cells"]]
    assert names == sorted(names) and len(names) == 3                                                  # in name order — never ranked by result
    assert d["pair"]["n"] == 3 and [r["result_r"] for r in d["pair_rows"]] == [-1.0, 1.5, -1.0] and d["symbol"] == "SOLUSDT"
    assert "rank" not in d and "best" not in d and "score" not in d
    assert user_client.get("/crypto-hunter/terminal/performance").json()["pair"] is None


def test_the_new_routes_are_get_only_signed_in_only_closed_to_a_standard_account_and_write_nothing(scanned, user_client, monkeypatch):
    from fastapi.testclient import TestClient

    from app.main import app
    from app.services.access import standard_allows

    _at(monkeypatch)
    db, _ = scanned
    sql = __import__("sqlalchemy").text
    tables = [r[0] for r in db.execute(sql("select name from sqlite_master where type='table' and name like 'ch_%'")).all()]
    count = lambda: {t: db.execute(sql(f"select count(*) from {t}")).scalar() for t in tables}          # noqa: E731
    audit = lambda: db.execute(sql("select count(*) from audit_logs")).scalar()                         # noqa: E731
    before, audit_before = count(), audit()
    anon = TestClient(app)
    for path in ("/crypto-hunter/terminal/studies?symbol=BTCUSDT&tf=15m&spec=rsi:14", "/crypto-hunter/terminal/overview?symbol=BTCUSDT",
                 "/crypto-hunter/terminal/performance?symbol=BTCUSDT"):
        assert user_client.get(path).status_code == 200
        r = anon.get(path, follow_redirects=False)
        assert r.status_code in (302, 303, 307) and "/login" in r.headers["location"], path
        assert anon.post(path.split("?")[0], follow_redirects=False).status_code == 405
        assert user_client.post(path.split("?")[0], follow_redirects=False).status_code == 405
        assert standard_allows("GET", path.split("?")[0]) is False
    db.expire_all()
    assert count() == before and audit() == audit_before


def test_the_read_models_only_read_and_no_engine_module_reads_them():
    for name in ("terminal_studies.py", "terminal_panels.py"):
        src = (ROOT / "cryptohunter" / name).read_text()
        for word in ("db.add(", ".commit(", ".delete(", ".flush(", ".merge(", "requests.", "httpx", "urlopen", "socket", "subprocess", "open("):
            assert word not in src, (name, word)
    users = []
    for path in list((ROOT / "cryptohunter").rglob("*.py")) + list((ROOT / "app").rglob("*.py")) + list((ROOT / "agents").rglob("*.py")):
        if "terminal_studies" in path.read_text() or "terminal_panels" in path.read_text():
            users.append(str(path.relative_to(ROOT)))
    # the terminal's own routes — and, since 5.304, the Any Asset Chart's read model: a second SCREEN, display only
    # (`tests/test_crypto_viewer_5304.py` holds that it writes nothing and that no engine module knows it). No engine module.
    assert sorted(users) == ["app/routers/crypto_hunter.py", "app/services/asset_viewer.py"]


# ── the page ────────────────────────────────────────────────────────────

def test_the_page_carries_the_new_screen_and_the_status_line_is_the_strips_own_reading(scanned, user_client, monkeypatch):
    _at(monkeypatch)
    html = user_client.get("/crypto-hunter/terminal").text
    assert html.count('data-ch-strip="1"') == 1 and html.count('data-ch-stripline="1"') == 1
    strip = user_client.get("/crypto-hunter/terminal/strip").text
    assert strip.count('data-ch-strip="1"') == 1 and strip.count('data-ch-stripline="1"') == 1         # the reading and its one-line form arrive together
    for mark in ('id="cht-draw"', 'data-draw="trend"', 'data-draw="fib"', 'data-draw="long"', 'data-draw="short"', 'data-draw="measure"', 'id="cht-type"', 'value="ha"',
                 'data-layout="2"', 'data-stab="details"', 'data-stab="perf"', 'id="cht-us-kind"', 'id="cht-search"', 'id="cht-ws-save"', 'id="cht-shot"',
                 'id="cht-split-right"', 'id="cht-split-dock"', 'data-show="hist"'):
        assert mark in html, mark
    assert "{% raw %}" not in html and "{% include" not in html and "function usApply(" in html and "function drawBind(" in html and "function renderPerf(" in html
    assert '"kind": "supertrend"' in html and "US_MAX = 12" in html                                     # the page offers what the server reads, with its ranges
    assert "<form" not in html.split('id="cht"')[1].split("<script")[0]
    assert re.findall(r'<button type="button" data-mview="(\w+)"', html) == ["chart", "watch", "plans", "tools"]
    assert html.count("RESEARCH — NON-EXECUTABLE") >= 2                                                # on a desk (the bottom line) and on a phone (the top bar)


def test_the_new_scripts_send_nothing_and_a_drawing_stays_in_the_browser():
    """SOURCE. The three script files are part of the page: the same words are forbidden in them as in the page."""
    page = TEMPLATE.read_text()
    for name in SCRIPTS:
        assert '{% include "dash/cryptohunter/' + name + '" %}' in page
        src = (TPL / name).read_text()
        assert src.lstrip().startswith("{% raw %}") and src.rstrip().endswith("{% endraw %}") and src.count("{%") == 2     # Jinja reads none of it
        for word in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "new Function", ".send(", "new WebSocket(", "XMLHttpRequest",
                     "sendBeacon", "binance", "http://", "https://", "method:", "'POST'", '"POST"', "document.cookie"):
            assert word not in src, (name, word)
    studies, draw, panels = [(TPL / n).read_text() for n in SCRIPTS]
    # the only addresses the new scripts read are this server's own three readers
    assert re.findall(r"fetch\(([^,]+),", studies) == ["PREFIX + '/terminal/studies?symbol=' + encodeURIComponent(sym) + '&tf=' + encodeURIComponent(p.tf) + '&bars=' + state.bars + '&spec=' + encodeURIComponent(state.us.join(';'))"]
    assert "fetch(" not in draw and re.findall(r"fetch\(([^,]+),", panels) == ["PREFIX + path"]
    assert "jsonGet('/terminal/' + (tab === 'details' ? 'overview' : 'performance')" in panels
    assert "credentials: 'same-origin'" in studies and "credentials: 'same-origin'" in panels
    # drawings: this browser's own storage and nothing else
    assert "var DKEY = 'bb-ch-terminal-draw'" in draw and draw.count("localStorage.setItem(DKEY") == 1 and "PREFIX" not in draw
    assert "YOUR drawing, not the scanner\\'s plan" in draw                                              # a drawn position is never taken for the plan
    assert "never sent to the server" in draw and "kept in this browser only" in draw
    # an answer that did not arrive takes the old lines off the chart; a refused item says why
    assert "usDrop(p); p.usData = null;" in studies and "MY STUDIES NOT READ" in studies and "'NOT DRAWN — ' + it.error" in studies and "'UNTESTED'" in studies
    assert "notRead(host, tab === 'details' ? 'DETAILS' : 'PERFORMANCE', e)" in panels                  # an old reading is not left on the screen
    assert "in name order, not ranked" in panels and "real data only, synthetic excluded" in panels and "d.validation" in panels
    assert "NOT SHOWN — ' + s.why" in panels                                                            # a change that cannot be computed gives its reason
    # the picture is made in the browser and names what it shows
    assert "takeScreenshot(true)" in panels and "RESEARCH, NON-EXECUTABLE" in panels and "TEST DATA — SYNTHETIC MARKET" in panels


def test_the_chart_keeps_the_real_prices_under_every_way_of_drawing_them():
    """SOURCE. Heikin Ashi bars are averages: the legend and the price axis keep the real bar, and the screen says so."""
    src = TEMPLATE.read_text()
    assert "var TYPES = ['candles', 'hollow', 'bars', 'line', 'area', 'ha'];" in src
    assert "p.candle.setData(state.type === 'ha' ? haOf(all) : all.map(ohlc));" in src
    assert "averaged bars, not traded prices; the numbers above are the real bar" in src
    legend = src.split("function drawLegend(p) {")[1].split("function applyShow()")[0]
    assert "haOf" not in legend and "fmt(b.open, d)" in legend                                          # the legend prints the bar itself, never the average
    assert "title: 'close'" in src.split("function altSeries(chart) {")[1].split("function haOf")[0]    # the axis label under Heikin Ashi is the real close
    # the layout remembered from the older screen is not carried into this one, and the chart starts with the room
    assert "if (saved.v !== 2) { delete saved.panels; }" in src and "var PANELS0 = {status: false, watch: true, side: true, toolbox: false, smc: false}" in src
    assert "function paneTfs() { return state.layout === '4' ? GRID4 : state.layout === '2' ? [state.tf, PAIR2[state.tf]] : [state.tf]; }" in src
