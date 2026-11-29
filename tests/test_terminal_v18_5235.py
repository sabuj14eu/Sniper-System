"""v5.235 — the Terminal's v18 fires are copied into their OWN table, append-only, and scored from stored closed candles.
Never the `signals` mirror; nothing dispatched; the terminal being down costs the pull only."""
from datetime import datetime, timedelta, timezone

import pytest

from app.database import SessionLocal
from app.models.trading import Candle, Signal, TerminalSignalImmutable, TerminalV18Signal
from app.services import terminal_v18 as tv

T0 = int(datetime(2026, 11, 20, 10, 0, tzinfo=timezone.utc).timestamp())


def _row(i, kind="SMART_SCALP", direction="BUY", sym="TV18TEST", entry=100.0, sl=99.0, tp1=101.0, tp2=102.0, mode="LIVE"):
    sid = f"{'SS' if kind == 'SMART_SCALP' else 'PB'}-{direction}-{i}"
    alert = ('{"system":"BSv18","type":"%s","signal":"%s","direction":"%s","signal_id":"%s","entry":%s,"sl":%s,"tp":%s,"tp1":%s,"tp2":%s,"rr":1,"grade":"B"}'
             % (kind, direction, direction, sid, entry, sl, tp1, tp1, tp2))
    return {"id": f"{sym}|15m|{sid}", "signal_id": sid, "symbol": sym, "tf": "15m", "type": kind, "direction": direction,
            "bar_time": T0 + i * 900, "bar_close": T0 + (i + 1) * 900, "mode": mode, "engine": "v18.12-terminal-1",
            "alert": alert, "payload": {"signal_id": sid, "entry": entry, "sl": sl, "tp1": tp1, "tp2": tp2, "rr": 1.0, "grade": "B"}}


@pytest.fixture(autouse=True)
def _status_file(monkeypatch, tmp_path):
    monkeypatch.setattr(tv, "STATUS_PATH", str(tmp_path / "status.json"))


@pytest.fixture()
def configured(monkeypatch, client):
    from app.config import get_settings
    monkeypatch.setattr(get_settings(), "terminal_key", "k-test")
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def test_pull_copies_once_into_its_own_table_never_the_mirror(configured):
    db = configured
    before = db.query(Signal).count()
    feed = {"state": "OK", "rows": [_row(0), _row(1, "PULLBACK", "SELL", entry=100.0, sl=101.0, tp1=99.0, tp2=98.0)]}
    out = tv.pull(db, get=lambda url, h: feed)
    assert out["state"] == "OK" and out["added"] == 2
    assert tv.pull(db, get=lambda url, h: feed)["added"] == 0                # once only
    assert db.query(Signal).count() == before                                # never the brain/Pine mirror
    r = db.query(TerminalV18Signal).filter_by(signal_id="SS-BUY-0").one()
    assert r.alert.startswith('{"system":"BSv18"') and r.entry == 100.0 and r.mode == "LIVE"


def test_rows_are_append_only(configured):
    db = configured
    tv.pull(db, get=lambda url, h: {"state": "OK", "rows": [_row(5)]})
    r = db.query(TerminalV18Signal).filter_by(signal_id="SS-BUY-5").one()
    r.sl = 1.0
    with pytest.raises(TerminalSignalImmutable):
        db.commit()
    db.rollback()
    db.delete(db.query(TerminalV18Signal).filter_by(signal_id="SS-BUY-5").one())
    with pytest.raises(TerminalSignalImmutable):
        db.commit()
    db.rollback()


def test_terminal_down_or_unconfigured_never_raises(monkeypatch, client):
    from app.config import get_settings
    db = SessionLocal()
    try:
        monkeypatch.setattr(get_settings(), "terminal_key", "")
        assert tv.pull(db)["state"] == "NOT_CONFIGURED"
        monkeypatch.setattr(get_settings(), "terminal_key", "k")

        def down(url, h):
            raise ConnectionError("refused")
        out = tv.pull(db, get=down)
        assert out["state"] == "TERMINAL UNREACHABLE" and "refused" in out["error"]
        # the header carries the key; the URL never does
        seen = {}
        tv.pull(db, get=lambda url, h: seen.update(url=url, h=h) or {"state": "OK", "rows": []})
        assert seen["h"]["X-Terminal-Collect-Key"] == "k" and "X-Terminal-Key" not in seen["h"] and "k" not in seen["url"].split("?")[1].replace("limit", "").replace("since", "")
    finally:
        db.close()


def _bars(*hlc):
    return [{"t": T0 + (k + 1) * 900, "h": h, "l": l, "c": c} for k, (h, l, c) in enumerate(hlc)]


def test_score_rules():
    ss = {"kind": "SMART_SCALP", "direction": "BUY", "entry": 100.0, "sl": 99.0, "tp1": 101.0, "tp2": 102.0, "bar_time": T0}
    assert tv.score(ss, _bars((101.2, 99.8, 101.0), (102.5, 100.5, 102.2)))["result"] == "TP2"
    assert tv.score(ss, _bars((101.5, 98.5, 100.0)))["result"] == "SL"                      # both touched: the stop
    s = tv.score(ss, _bars((101.2, 99.5, 101.0), (100.5, 98.8, 99.0)))
    assert s["result"] == "SL AFTER TP1" and s["win"] is True and s["r"] == 1.0     # TP1 banked first (the terminal's r-v1)
    pb = {"kind": "PULLBACK", "direction": "BUY", "entry": 100.0, "sl": 99.0, "tp1": 101.0, "tp2": 102.0, "bar_time": T0}
    assert tv.score(pb, _bars((101.5, 100.5, 101.2)))["result"] == "WAITING FOR ENTRY"        # never traded the limit
    assert tv.score(pb, _bars((100.5, 98.0, 98.5)))["result"] == "SL"                          # entry bar: the stop counts
    assert tv.score(pb, _bars((100.5, 99.5, 100.2), (102.5, 100.1, 102.0)))["result"] == "TP2"
    assert tv.score({**pb, "entry": 99.5, "sl": 99.0}, _bars((101.0, 99.8, 99.9), (98.9, 98.5, 98.6)))["result"] == "INVALIDATED"   # gapped below the stop, never traded the limit
    many = _bars(*[(100.4, 99.6, 100.0)] * 60)
    assert tv.score(ss, many)["result"] == "EXPIRED" and tv.score(ss, many)["bars_read"] == tv.HORIZON_BARS


def test_page_shows_performance_with_sample_size(configured, user_client):
    db = configured
    tv.pull(db, get=lambda url, h: {"state": "OK", "rows": [_row(20, sym="TV18PAGE")]})
    for k in range(1, 4):
        ts = datetime.fromtimestamp(T0 + (20 + k) * 900, timezone.utc)
        if not db.query(Candle).filter_by(symbol="TV18PAGE", tf="15m", ts=ts).first():
            db.add(Candle(symbol="TV18PAGE", tf="15m", ts=ts, open=100.0, high=102.5 if k == 2 else 100.5, low=99.6, close=100.2))
    db.commit()
    r = user_client.get("/terminal-signals?symbol=TV18PAGE&days=365")
    assert r.status_code == 200
    b = r.text
    assert "Terminal v18 Signals" in b and "SS-BUY-20" in b and "TP2" in b and "LUCK" in b
    assert "never sent to any bot" in b


def test_page_needs_a_login(client):
    r = client.get("/terminal-signals", follow_redirects=False)
    assert r.status_code in (302, 303, 401, 403)


def test_horizon_counts_stored_bars_across_a_market_break():
    # 47 bars, then a 1 h daily break, then more bars: still EXPIRED after 48 STORED bars (not "OPEN" forever)
    ss = {"kind": "SMART_SCALP", "direction": "BUY", "entry": 100.0, "sl": 99.0, "tp1": 101.0, "tp2": 102.0, "bar_time": T0}
    bars = [{"t": T0 + (k + 1) * 900 + (3600 if k >= 20 else 0), "h": 100.4, "l": 99.6, "c": 100.0} for k in range(60)]
    s = tv.score(ss, bars)
    assert s["result"] == "EXPIRED" and s["bars_read"] == tv.HORIZON_BARS and s["finished"]


def test_a_hole_in_the_stored_series_never_becomes_a_result():
    ss = {"kind": "SMART_SCALP", "direction": "BUY", "entry": 100.0, "sl": 99.0, "tp1": 101.0, "tp2": 102.0, "bar_time": T0}
    # Thursday 2026-11-19 10:00: next bar, then 9 hours missing (not a weekend, not a daily break), then TP2
    t0 = int(datetime(2026, 11, 19, 10, 0, tzinfo=timezone.utc).timestamp())
    s = tv.score({**ss, "bar_time": t0}, [{"t": t0 + 900, "h": 100.4, "l": 99.6, "c": 100.0},
                                          {"t": t0 + 900 + 9 * 3600, "h": 102.5, "l": 100.5, "c": 102.0}])
    assert s["result"].startswith("DATA HOLE") and not s["finished"]
    # a weekend is not a hole
    fri = int(datetime(2026, 11, 20, 21, 45, tzinfo=timezone.utc).timestamp())
    s = tv.score({**ss, "bar_time": fri - 900}, [{"t": fri, "h": 100.4, "l": 99.6, "c": 100.0},
                                                {"t": fri + 49 * 3600, "h": 102.5, "l": 100.5, "c": 102.0}])
    assert s["result"] == "TP2"


def test_levels_on_the_wrong_side_are_not_scorable():
    bad = {"kind": "SMART_SCALP", "direction": "BUY", "entry": 100.0, "sl": 101.0, "tp1": 102.0, "tp2": 103.0, "bar_time": T0}
    assert tv.score(bad, [])["result"] == "NOT SCORABLE"


def test_tp1_then_expired_is_labelled_and_counted_as_a_win():
    ss = {"kind": "SMART_SCALP", "direction": "BUY", "entry": 100.0, "sl": 99.0, "tp1": 101.0, "tp2": 102.0, "bar_time": T0}
    bars = [{"t": T0 + (k + 1) * 900, "h": 101.2 if k == 0 else 100.4, "l": 99.6, "c": 100.0} for k in range(50)]
    s = tv.score(ss, bars)
    assert s["result"] == "TP1 → EXPIRED" and s["win"] is True and s["r"] == 1.0


def test_counts_are_compared_and_an_older_backfill_is_reread(configured):
    db = configured
    tv.pull(db, get=lambda url, h: {"state": "OK", "rows": [_row(300, sym="TV18CNT")], "counts": {"LIVE": 1}})
    held0 = db.query(TerminalV18Signal).count()
    old = _row(-500, sym="TV18OLD", mode="BACKFILL")                     # a new instrument's backfill, older than the window
    calls = []

    def get(url, h):
        calls.append(url)
        since = int(url.split("since=")[1].split("&")[0])
        rows = [r for r in (_row(300, sym="TV18CNT"), old) if r["bar_time"] >= since]
        return {"state": "OK", "rows": rows, "counts": {"LIVE": held0, "BACKFILL": 1}}
    out = tv.pull(db, get=get)
    assert any("since=0" in u for u in calls), calls
    assert db.query(TerminalV18Signal).filter_by(symbol="TV18OLD").count() == 1
    assert out["terminal_total"] == out["held"] and out["state"] == "OK"
    assert tv.last_pull()["state"] == "OK" and tv.last_pull()["age_s"] is not None


def test_a_malformed_row_is_skipped_not_fatal(configured):
    db = configured
    bad = {**_row(400, sym="TV18BAD"), "bar_time": "not-a-time"}
    out = tv.pull(db, get=lambda url, h: {"state": "OK", "rows": [bad, _row(401, sym="TV18BAD")]})
    assert out["skipped"] == 1 and out["added"] == 1 and out["state"].startswith(("OK", "INCOMPLETE"))
