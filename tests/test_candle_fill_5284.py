"""v5.284 — a hole in the candles is filled, and only a hole (`agents/mt5_reporter/mt5_fill.py`, the
`only_missing` rule of POST /api/v1/heartbeat/candles).

16 Dec 2026: the outside witness counted 12,962 bars MT5 holds and the platform does not. Three kinds: one
hour on every symbol at once (a silence longer than the reporter's 100-bar re-send), the history of a series
added the day before, and the gap at a contract's new name. The repair tool SETS a window, so it would also
have overwritten the bars stored from the contract before the rename. What is pinned here:

- the RECEIVER stores a bar only where no row is held, whatever the sender sends; a held row keeps its
  values and its source, also when it appears between the sender's read and its write;
- every other caller's reply and behaviour are unchanged;
- the tool fills a hole only when the stored series beside it is MT5's own on one side; holes among bars
  that differ are left and said so; a range with SHIFTED rows is left whole;
- it never sends a bar to a platform build that does not know the rule, nor under a clock that is not
  witnessed, nor a bar MT5 answers differently the second time;
- a dry run sends no bar; an apply reads the platform back and lists exactly what it filled.
"""
from __future__ import annotations

import csv
import hashlib
import importlib.util
import re
import sys
import types
from datetime import datetime, timezone

import pytest

from tests.test_mt5_compare_5242 import AGENT_DIR, BASE, H, NOW, POINT, World, _Resp, _stub_requests

FILL_PATH = AGENT_DIR / "mt5_fill.py"
U = timezone.utc
KEY = "bb_THIS_KEY_MUST_NEVER_BE_PRINTED_5284"
ROUTE = "/api/v1/heartbeat/candles"
T0 = NOW // 60 * 60 - 400 * 60                            # a 1m grid time well before the settle edge
ARGS = ["--tick-wait", "0", "--pause", "0"]


# ------------------------------------------------------------------------------------------ the receiver
def _candle(ts: int, o: float = 100.0, **more) -> dict:
    return dict({"ts": ts, "o": o, "h": o + 2, "l": o - 2, "c": o + 1, "v": 7.0, "spread": 3.0}, **more)


def _held(symbol: str, tf: str = "1m") -> dict:
    from app.database import SessionLocal
    from app.models.trading import Candle

    db = SessionLocal()
    try:
        return {int(r.ts.replace(tzinfo=U).timestamp()): (r.open, r.high, r.low, r.close, r.volume, r.spread,
                                                         r.source)
                for r in db.query(Candle).filter(Candle.symbol == symbol, Candle.tf == tf)}
    finally:
        db.close()


def _audits(needle: str) -> int:
    from app.database import SessionLocal
    from app.models.user import AuditLog

    db = SessionLocal()
    try:
        return (db.query(AuditLog).filter(AuditLog.action == "candles.fill",
                                          AuditLog.detail.like("%" + needle + "%")).count())
    finally:
        db.close()


@pytest.fixture(scope="module")
def api(user_client):
    r = user_client.post("/api-access/keys/new", data={"label": "fill-5284", "permissions": "write"},
                         follow_redirects=False)
    yield {"Authorization": "Bearer " + r.text.split("data-new-key>")[1].split("<")[0]}
    from app.database import SessionLocal
    from app.models.platform import ApiKey
    from app.models.trading import Candle
    from app.models.user import AuditLog

    db = SessionLocal()
    try:
        db.query(Candle).filter(Candle.symbol.like("ZZFILL%")).delete(synchronize_session=False)
        db.query(AuditLog).filter(AuditLog.action == "candles.fill",
                                  AuditLog.detail.like("ZZFILL%")).delete(synchronize_session=False)
        db.query(ApiKey).filter(ApiKey.label == "fill-5284").delete(synchronize_session=False)
        db.commit()
    finally:
        db.close()


def _push(user_client, api, symbol, candles, **more):
    r = user_client.post(ROUTE, json=dict({"symbol": symbol, "tf": "1m", "candles": candles,
                                           "source": "mt5:fill-test"}, **more), headers=api)
    assert r.status_code == 200, r.text
    return r.json()


def test_only_missing_stores_where_nothing_is_held_and_leaves_a_held_bar_exactly_as_it_is(user_client, api):
    _push(user_client, api, "ZZFILLA", [_candle(T0, 100.0), _candle(T0 + 120, 102.0)], source="mt5:first")
    before = _held("ZZFILLA")
    rep = _push(user_client, api, "ZZFILLA",
                [_candle(T0, 555.0), _candle(T0 + 60, 101.0), _candle(T0 + 120, 777.0), _candle(T0 + 180, 103.0)],
                only_missing=True)
    assert rep["ok"] and rep["only_missing"] is True
    assert rep["stored"] == 2 and rep["skipped_existing"] == 2 and rep["received"] == 4
    assert rep["skipped_existing_ts"] == [datetime.fromtimestamp(t, tz=U).isoformat() for t in (T0, T0 + 120)]
    now = _held("ZZFILLA")
    assert now[T0] == before[T0] and now[T0 + 120] == before[T0 + 120]       # values AND source untouched
    assert now[T0][6] == "mt5:first"
    assert now[T0 + 60] == (101.0, 103.0, 99.0, 102.0, 7.0, 3.0, "mt5:fill-test")
    assert now[T0 + 180][0] == 103.0 and len(now) == 4
    assert _audits("ZZFILLA 1m: 2 missing bar(s) stored, 2 already held") == 1


def test_every_other_callers_reply_and_behaviour_are_unchanged(user_client, api):
    _push(user_client, api, "ZZFILLB", [_candle(T0, 100.0)])
    rep = _push(user_client, api, "ZZFILLB", [_candle(T0, 200.0), _candle(T0 + 60, 201.0)])
    assert rep == {"ok": True, "stored": 2, "rejected_future": 0, "rejected_forming": 0, "rejected_malformed": 0,
                   "received": 2, "rejected_invalid": 0, "rejected_reasons": {}, "rejected_examples": []}
    assert _held("ZZFILLB")[T0][0] == 200.0                                  # the live push still has the last word
    assert _audits("ZZFILLB") == 0


def test_an_empty_only_missing_batch_answers_that_the_rule_is_known_and_writes_nothing(user_client, api):
    rep = _push(user_client, api, "ZZFILLC", [], only_missing=True)
    assert rep["ok"] and rep["only_missing"] is True and rep["stored"] == 0 and rep["skipped_existing"] == 0
    assert _held("ZZFILLC") == {} and _audits("ZZFILLC") == 0


def test_the_value_and_clock_refusals_still_stand_under_only_missing(user_client, api):
    future = int(datetime.now(U).timestamp()) + 6 * H
    rep = _push(user_client, api, "ZZFILLD",
                [_candle(T0, 100.0, h=90.0), _candle(future, 100.0), _candle(T0 + 60, 100.0)], only_missing=True)
    assert rep["stored"] == 1 and rep["rejected_malformed"] == 1 and rep["rejected_future"] == 1
    assert sorted(_held("ZZFILLD")) == [T0 + 60]


def test_a_row_another_writer_stores_between_the_read_and_the_write_is_left_alone(user_client, api, monkeypatch):
    from app.routers import webhooks

    _push(user_client, api, "ZZFILLE", [_candle(T0, 100.0)], source="mt5:winner")
    # the batch read sees nothing held (the other writer has not committed yet); the insert then meets its row
    monkeypatch.setattr(webhooks, "_find_candles", lambda db, symbol, tf, stamps: {})
    rep = _push(user_client, api, "ZZFILLE", [_candle(T0, 999.0), _candle(T0 + 60, 101.0)], only_missing=True)
    assert rep["stored"] == 1 and rep["skipped_existing"] == 1 and rep["rejected_malformed"] == 0
    now = _held("ZZFILLE")
    assert now[T0][0] == 100.0 and now[T0][6] == "mt5:winner" and now[T0 + 60][0] == 101.0


# ---------------------------------------------------------------------------------------------- the tool
class Box(World):
    """The comparison's fake terminal and platform, plus the candle route with the `only_missing` rule."""

    def __init__(self, rep, **kw):
        super().__init__(rep, **kw)
        self.posts, self.knows_rule, self.before_write = [], True, None

    def post(self, url, json=None, timeout=None):
        self.verbs.append("POST")
        self.posts.append((url, json))
        if self.status != 200:
            return _Resp(self.status, {"detail": "Invalid API key"})
        if json["candles"] and self.before_write:
            self.before_write(json)
            self.before_write = None
        rows = self.platform.setdefault((json["symbol"], json["tf"]), {})
        only = bool(json.get("only_missing")) and self.knows_rule
        body = {"ok": True, "stored": 0, "rejected_future": 0, "rejected_forming": 0, "rejected_malformed": 0,
                "received": len(json["candles"])}
        skipped = []
        for c in json["candles"]:
            if only and c["ts"] in rows:
                skipped.append(c["ts"])
                continue
            rows[c["ts"]] = {"open": c["o"], "high": c["h"], "low": c["l"], "close": c["c"],
                             "tick_volume": c["v"], "spread": c.get("spread"), "source": json["source"]}
            body["stored"] += 1
        if only:
            body.update(only_missing=True, skipped_existing=len(skipped),
                        skipped_existing_ts=[datetime.fromtimestamp(t, tz=U).isoformat() for t in skipped])
        return _Resp(200, body)

    def sent(self) -> list:
        return [(j["symbol"], j["tf"], c["ts"]) for _u, j in self.posts for c in j["candles"]]

    def drop(self, canon, tf, first, n, period=60):
        """Take n bars out of the platform, as a silence would have."""
        for i in range(n):
            self.platform[(canon, tf)].pop(first + i * period, None)


@pytest.fixture
def tool(monkeypatch):
    """(fill module, compare module, reporter module, make_box): loaded as the Windows box loads them."""
    monkeypatch.setenv("BB_API_KEY", KEY)
    monkeypatch.setenv("BB_PLATFORM_URL", "https://platform.test")
    monkeypatch.setenv("BB_CANDLE_SYMBOLS", "BTCUSD,EURUSD,XAUUSD")
    monkeypatch.setenv("BB_CANDLE_TFS", "1m,15m")
    for k in ("BB_BROKER_UTC_OFFSET", "BB_BROKER_TZ", "BB_BROKER_TZ_SHIFT_H", "BB_MT5_PATH", "BB_LAST_BAR_GRACE_S"):
        monkeypatch.delenv(k, raising=False)
    stub = types.ModuleType("MetaTrader5")
    for nm, val in (("TIMEFRAME_M1", 1), ("TIMEFRAME_M5", 5), ("TIMEFRAME_M15", 15), ("TIMEFRAME_M30", 30),
                    ("TIMEFRAME_H1", 60), ("TIMEFRAME_H4", 240), ("TIMEFRAME_D1", 1440)):
        setattr(stub, nm, val)
    monkeypatch.setitem(sys.modules, "MetaTrader5", stub)
    if "requests" not in sys.modules:
        try:
            import requests  # noqa: F401
        except ImportError:
            monkeypatch.setitem(sys.modules, "requests", _stub_requests())
    spec = importlib.util.spec_from_file_location("mt5_reporter", AGENT_DIR / "mt5_reporter.py")
    rep = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, "mt5_reporter", rep)
    spec.loader.exec_module(rep)
    rep.time = types.SimpleNamespace(time=lambda: float(NOW), sleep=lambda s: None, monotonic=lambda: 0.0)
    spec = importlib.util.spec_from_file_location("mt5_compare", AGENT_DIR / "mt5_compare.py")
    mc = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, "mt5_compare", mc)                  # the tool imports it by this name
    spec.loader.exec_module(mc)
    monkeypatch.setattr(mc, "_now", lambda: float(NOW))
    monkeypatch.setattr(mc, "terminal_running", lambda path: True)
    monkeypatch.setattr(mc, "load_reporter", lambda path="": rep)
    spec = importlib.util.spec_from_file_location("_bb_fill_5284", FILL_PATH)
    mf = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mf)
    assert mf.mc is mc

    def make(**kw):
        box = Box(rep, **kw)
        rep.mt5 = box.module()
        rep._LAST_TICKS.clear()
        rep.session_http = types.SimpleNamespace(get=box.get, post=box.post,
                                                 headers={"Authorization": "Bearer " + KEY})
        return box

    return mf, mc, rep, make


def _standard(box):
    for sym, canon in (("BTCUSD", "BTC"), ("EURUSD", "EURUSD"), ("XAUUSD", "GOLD")):
        for tf in ("1m", "15m"):
            box.newest(sym, tf, canon)
    box.newest("ETHUSD", "1m", "ETH")                        # a second 24/7 tick for the reporter's detection
    return box


def _run(mf, capsys, *extra):
    code = mf.main(ARGS + list(extra))
    return code, capsys.readouterr().out


def _line(text, start):
    return next(l for l in text.splitlines() if l.startswith(start))


HOLE = NOW // 60 * 60 - 200 * 60                          # 30 one-minute bars, inside the newest 300


def test_a_dry_run_names_the_hole_and_sends_no_bar(tool, capsys):
    mf, _mc, _rep, make = tool
    box = _standard(make())
    box.drop("BTC", "1m", HOLE, 30)
    held = dict(box.platform[("BTC", "1m")])
    code, text = _run(mf, capsys, "--past-days", "0")
    assert code == 0, text
    assert "MODE: DRY RUN -- no bar is sent" in text and "CLOCK: AGREE" in text
    assert "FILL-ONLY DOOR (one empty POST): OPEN" in text
    line = _line(text, "BTCUSD>BTC 1m")
    assert "missing 30" in line and "to fill 30" in line and "left 0" in line and line.endswith("WOULD FILL")
    assert "series 6" in text and "with missing bars 1" in text and "VERDICT: DRY RUN COMPLETE" in text
    assert box.sent() == [] and len(box.posts) == 1 and box.posts[0][1]["candles"] == []
    assert box.platform[("BTC", "1m")] == held
    assert "EURUSD 1m" not in text                                        # a series with no hole is not printed


def test_an_apply_fills_the_hole_with_mt5s_bars_reads_them_back_and_lists_them(tool, capsys, tmp_path):
    mf, _mc, rep, make = tool
    box = _standard(make())
    box.drop("BTC", "1m", HOLE, 30)
    untouched = dict(box.platform[("BTC", "1m")])
    listed = tmp_path / "filled.csv"
    code, text = _run(mf, capsys, "--past-days", "0", "--apply", "--yes", "--list", str(listed))
    assert code == 0, text
    line = _line(text, "BTCUSD>BTC 1m")
    assert "FILLED 30: platform stored 30, already held 0, refused by its value rule 0" in line
    assert "read back 30 of 30 held and equal" in line
    assert "VERDICT: FILLED" in text and "NOT ACCOUNTED FOR 0" in text
    stamps = [HOLE + i * 60 for i in range(30)]
    assert box.sent() == [("BTC", "1m", t) for t in stamps]               # the hole and not one bar more
    for _url, body in box.posts:
        assert body["only_missing"] is True and body["source"] == "mt5:52834417" and _url.endswith(ROUTE)
    rows = box.platform[("BTC", "1m")]
    for t in stamps:
        want = box.values("BTCUSD", "1m", t)
        assert (rows[t]["open"], rows[t]["high"], rows[t]["low"], rows[t]["close"]) == (
            want["open"], want["high"], want["low"], want["close"])
        assert rows[t]["tick_volume"] == want["tick_volume"] and rows[t]["spread"] == 12.0
    assert all(rows[t] == v for t, v in untouched.items())                # no held bar was touched
    got = list(csv.DictReader(listed.open(encoding="utf-8")))
    assert [int(r["ts_epoch"]) for r in got] == stamps and {r["symbol"] for r in got} == {"BTC"}
    assert float(got[0]["open"]) == box.values("BTCUSD", "1m", stamps[0])["open"]
    # a second run finds nothing left to do
    code, text = _run(mf, capsys, "--past-days", "0", "--apply", "--yes", "--list", str(tmp_path / "second.csv"))
    assert code == 0 and "with missing bars 0" in text and "VERDICT: NOTHING TO FILL" in text
    assert not (tmp_path / "second.csv").exists()


def test_a_hole_days_back_is_found_in_the_past_days_range(tool, capsys, tmp_path):
    mf, _mc, _rep, make = tool
    box = _standard(make())
    box.fill("BTCUSD", "1m", NOW - 8 * 24 * H, NOW, "BTC")
    old = NOW // 60 * 60 - 3 * 24 * H
    box.drop("BTC", "1m", old, 56)
    code, text = _run(mf, capsys, "--apply", "--yes", "--list", str(tmp_path / "f.csv"))
    assert code == 0, text
    assert "FILLED 56" in _line(text, "BTCUSD>BTC 1m")
    assert sorted(t for _s, _tf, t in box.sent()) == [old + i * 60 for i in range(56)]


def test_the_history_of_a_new_series_is_filled_back_from_the_bars_the_reporter_started_it_with(tool, capsys, tmp_path):
    mf, _mc, _rep, make = tool
    box = _standard(make())
    rows = box.platform[("EURUSD", "15m")]
    for t in sorted(rows)[:-100]:                                         # the reporter's first push: 100 bars
        del rows[t]
    code, text = _run(mf, capsys, "--past-days", "0", "--apply", "--yes", "--list", str(tmp_path / "f.csv"))
    assert code == 0, text
    line = _line(text, "EURUSD 15m")
    # 300 bars are looked at; of the platform's 100 the newest closed 30 s ago and is still settling, so 99 count
    assert "missing 201" in line and "FILLED 201" in line and "left 0" in line


def test_a_hole_among_bars_of_another_contract_is_left_and_the_gap_at_the_new_name_is_filled(tool, capsys, tmp_path):
    mf, _mc, _rep, make = tool
    box = _standard(make())
    rows = box.platform[("GOLD", "1m")]
    seam = NOW // 60 * 60 - 150 * 60
    for t in list(rows):
        if t < seam:                                                      # stored from the contract before
            rows[t] = dict(rows[t], open=rows[t]["open"] + 5, high=rows[t]["high"] + 5,
                           low=rows[t]["low"] + 5, close=rows[t]["close"] + 5)
    inside = seam - 100 * 60
    box.drop("GOLD", "1m", inside, 6)                                     # differs on both sides
    box.drop("GOLD", "1m", seam - 20 * 60, 20)                            # the gap: differs before, equal after
    code, text = _run(mf, capsys, "--past-days", "0", "--apply", "--yes", "--list", str(tmp_path / "f.csv"))
    assert code == 0, text
    line = _line(text, "XAUUSD>GOLD 1m")
    assert "missing 26" in line and "to fill 20" in line and "left 6" in line and "FILLED 20" in line
    assert "left 6: the held bars beside it differ from MT5's (another contract, or a clock question)" in text
    assert sorted(t for _s, _tf, t in box.sent()) == [seam - 20 * 60 + i * 60 for i in range(20)]
    assert all(inside + i * 60 not in rows for i in range(6))             # still a hole, by decision
    assert "bars: missing 26" in text and "left as they are 6" in text


def test_a_range_with_shifted_rows_is_left_whole(tool, capsys):
    mf, _mc, _rep, make = tool
    box = _standard(make())
    rows = box.platform[("BTC", "1m")]
    late = NOW // 60 * 60 - 250 * 60
    for i in range(10):                                                   # ten bars stamped one hour late, in place
        t = late + i * 60
        v = rows.pop(t)
        rows[t + H] = dict(v)
    box.drop("BTC", "1m", HOLE - 3000, 12)
    code, text = _run(mf, capsys, "--past-days", "0", "--apply", "--yes")
    line = _line(text, "BTCUSD>BTC 1m")
    assert "to fill 0" in line and line.endswith("NOTHING TO FILL")
    assert "the comparison finds SHIFTED rows in this range: a clock question first" in text
    assert box.sent() == [] and code == 0


def test_no_bar_is_sent_to_a_platform_build_that_does_not_know_the_rule(tool, capsys):
    mf, _mc, _rep, make = tool
    box = _standard(make())
    box.knows_rule = False
    box.drop("BTC", "1m", HOLE, 30)
    code, text = _run(mf, capsys, "--past-days", "0", "--apply", "--yes")
    assert code == 2 and "FILL-ONLY DOOR (one empty POST): CLOSED" in text and "it would OVERWRITE held bars" in text
    assert "STOPPED: the fill-only door is closed. No bar was sent." in text
    assert box.sent() == []
    code, text = _run(mf, capsys, "--past-days", "0")
    assert "but it would STOP first" in text and box.sent() == []


def test_no_bar_is_sent_under_a_clock_that_is_not_witnessed(tool, capsys):
    mf, _mc, _rep, make = tool
    box = _standard(make(server_extra_h=1))
    box.drop("BTC", "1m", HOLE, 30)
    code, text = _run(mf, capsys, "--past-days", "0", "--apply", "--yes")
    assert code == 2 and "CLOCK: DISAGREE" in text
    assert "a bar stamped by a doubtful clock is not added. No bar was sent." in text
    assert box.sent() == []


def test_a_bar_stored_by_someone_else_since_the_read_is_left_and_not_listed(tool, capsys, tmp_path):
    mf, _mc, _rep, make = tool
    box = _standard(make())
    box.drop("BTC", "1m", HOLE, 30)
    theirs = {"open": 1.0, "high": 2.0, "low": 0.5, "close": 1.5, "tick_volume": 1.0, "source": "someone"}
    box.before_write = lambda body: box.platform[("BTC", "1m")].__setitem__(HOLE + 60, dict(theirs))
    listed = tmp_path / "f.csv"
    code, text = _run(mf, capsys, "--past-days", "0", "--apply", "--yes", "--list", str(listed))
    line = _line(text, "BTCUSD>BTC 1m")
    assert "FILLED 29: platform stored 29, already held 1" in line and "read back 29 of 30" in line
    assert code == 0 and "NOT ACCOUNTED FOR 0" in text
    assert box.platform[("BTC", "1m")][HOLE + 60] == theirs
    assert HOLE + 60 not in [int(r["ts_epoch"]) for r in csv.DictReader(listed.open(encoding="utf-8"))]


def test_a_bar_mt5_answers_differently_the_second_time_is_not_sent(tool, capsys, tmp_path):
    mf, _mc, rep, make = tool
    box = _standard(make())
    box.drop("BTC", "1m", HOLE, 30)
    real = rep.mt5.copy_rates_range

    def moved(symbol, tf_const, d1, d2):
        rows = [dict(r) for r in real(symbol, tf_const, d1, d2)]
        for r in rows:
            if rep.server_epoch_to_utc(r["time"]) == HOLE + 120:
                r["close"] += 0.5
        return [r for r in rows if rep.server_epoch_to_utc(r["time"]) != HOLE + 180]

    rep.mt5.copy_rates_range = moved
    code, text = _run(mf, capsys, "--past-days", "0", "--apply", "--yes", "--list", str(tmp_path / "f.csv"))
    line = _line(text, "BTCUSD>BTC 1m")
    assert "FILLED 28" in line
    assert "not sent 2 (MT5 did not return 1 a second time, 1 changed between two reads)" in line
    sent = [t for _s, _tf, t in box.sent()]
    assert HOLE + 120 not in sent and HOLE + 180 not in sent and len(sent) == 28
    assert code == 0 and "not sent 2" in text


def test_a_series_that_cannot_be_read_is_said_and_the_run_is_not_clean(tool, capsys):
    mf, _mc, _rep, make = tool
    box = _standard(make())
    box.unknown.add("XAUUSD")
    code, text = _run(mf, capsys, "--past-days", "0")
    assert code == 2 and "XAUUSD>GOLD 1m" in text and "NOT READ: XAUUSD is not known to this terminal" in text
    assert "VERDICT: DRY RUN, NOT EVERY SERIES READ" in text


def test_apply_needs_yes_and_the_key_is_never_printed(tool, capsys, tmp_path):
    mf, _mc, _rep, make = tool
    box = _standard(make())
    box.drop("BTC", "1m", HOLE, 30)
    code, text = _run(mf, capsys, "--apply")
    assert code == 2 and "--apply needs --yes" in text and box.posts == []
    code, text = _run(mf, capsys, "--past-days", "0", "--apply", "--yes", "--list", str(tmp_path / "f.csv"))
    assert KEY not in text and "key set (never printed)" in text


def test_the_hole_rule_itself():
    spec = importlib.util.spec_from_file_location("_bb_fill_rule", FILL_PATH)
    src = FILL_PATH.read_text(encoding="utf-8")
    assert "NEAR = 5" in src and "NEAR_AGREE = 0.8" in src and spec is not None
    ns: dict = {"math": __import__("math"), "NEAR": 5, "NEAR_AGREE": 0.8,
                "LEFT_ALONE": "alone", "LEFT_DIFFER": "differ"}
    for name in ("side_of", "plan_holes"):
        body = re.search(r"^def %s\(.*?(?=^def |\Z)" % name, src, re.S | re.M).group(0)
        exec(body, ns)                                                    # the two pure functions, as written
    side, plan = ns["side_of"], ns["plan_holes"]
    assert side([]) == "none" and side(list("IIIII")) == "agree" and side(list("IIIID")) == "agree"
    assert side(list("IIIDD")) == "differ" and side(list("ID")) == "differ" and side(["I"]) == "agree"

    def run(states):
        scope = [{"ts": i} for i in range(len(states))]
        fill, left = plan(scope, list(states))
        return [b["ts"] for b in fill], [([b["ts"] for b in bars], why) for bars, why in left]

    assert run("IIIMMIII") == ([3, 4], [])
    assert run("MMMIII") == ([0, 1, 2], [])                               # history before the first held bar
    assert run("DDDMMIII") == ([3, 4], [])                                # the gap at a new contract's name
    assert run("DDDMDDD") == ([], [([3], "differ")])
    assert run("MMM") == ([], [([0, 1, 2], "alone")])
    assert run("IIIIDMMMIIIII") == ([5, 6, 7], [])                        # one differing bar at the hole's edge
    assert run("DMDMDIIIII") == ([3], [([1], "differ")])                  # 3 is next to the series that agrees


# ------------------------------------------------------------------------------------ the file itself
def test_the_tool_holds_no_trading_call_and_posts_only_to_the_candle_route_with_only_missing():
    src = FILL_PATH.read_text(encoding="utf-8")
    for word in ("order_" + "send", "order_" + "check", "order_" + "calc", "positions_" + "get",
                 "orders_" + "get", "history_", "symbol_" + "select", "market_book", "login="):
        assert word not in src, word
    for verb in ("put", "patch", "delete", "request", "get"):
        assert not re.search(r"session_http\.%s\s*\(" % verb, src), verb
    assert len(re.findall(r"\.post\s*\(", src)) == 1 and "rep.session_http.post(rep.PLATFORM_URL + INGEST_PATH" in src
    payloads = re.findall(r"post\(rep, \{[^}]*\}\)", src)
    assert len(payloads) == 2 and all('"only_missing": True' in p for p in payloads)
    used = set(re.findall(r"\b(?:mt5|attach)\.([a-z_0-9]+)\s*\(", src))
    assert used == {"initialize", "shutdown", "last_error", "account_info", "symbol_info", "copy_rates_range"}
    assert max(src.encode("utf-8")) < 128                                 # plain ASCII, like the comparison


def test_the_tool_is_served_with_the_hash_of_its_own_bytes(client):
    r = client.get("/downloads/mt5-fill.py")
    assert r.status_code == 200 and "mt5_fill.py" in r.headers.get("content-disposition", "")
    h = client.get("/downloads/mt5-fill.py.sha256")
    assert h.status_code == 200
    assert h.text.strip() == hashlib.sha256(r.content).hexdigest() == hashlib.sha256(
        FILL_PATH.read_bytes()).hexdigest()


# ------------------------------------------------------------- the tool against the platform's own route
def test_the_tool_and_the_real_route_together(tool, capsys, tmp_path, user_client, api, monkeypatch):
    from app.database import SessionLocal
    from app.models.trading import Candle

    mf, _mc, rep, make = tool
    monkeypatch.setitem(POINT, "ZZFILLUSD", 0.01)
    monkeypatch.setitem(BASE, "ZZFILLUSD", 500.0)
    box = _standard(make())
    m, _p = box.fill("ZZFILLUSD", "1m", NOW - 500 * 60, NOW, "ZZFILLUSD", mirror=False)
    hole = set(HOLE + i * 60 for i in range(40))
    db = SessionLocal()
    try:
        for raw, v in m.items():
            utc = rep.server_epoch_to_utc(raw)
            if utc in hole or utc + 60 > NOW:
                continue
            db.add(Candle(symbol="ZZFILLUSD", tf="1m", ts=datetime.fromtimestamp(utc, tz=U), open=v["open"],
                          high=v["high"], low=v["low"], close=v["close"], volume=v["tick_volume"], spread=1.5,
                          source="mt5:old"))
        db.commit()
    finally:
        db.close()
    before = _held("ZZFILLUSD")

    def get(url, params=None, timeout=None):
        if not params["symbol"].startswith("ZZFILL"):
            return box.get(url, params=params, timeout=timeout)
        r = user_client.get(url.replace("https://platform.test", ""), params=params, headers=api)
        return _Resp(r.status_code, r.json())

    def post(url, json=None, timeout=None):
        box.posts.append((url, json))
        r = user_client.post(url.replace("https://platform.test", ""), json=json, headers=api)
        return _Resp(r.status_code, r.json())

    rep.session_http = types.SimpleNamespace(get=get, post=post, headers={})
    listed = tmp_path / "real.csv"
    code, text = _run(mf, capsys, "--symbols", "ZZFILLUSD", "--tfs", "1m", "--past-days", "0", "--apply", "--yes",
                      "--list", str(listed))
    assert code == 0, text
    line = _line(text, "ZZFILLUSD 1m")
    assert "missing 40" in line and "FILLED 40: platform stored 40, already held 0" in line
    assert "read back 40 of 40 held and equal" in line
    now = _held("ZZFILLUSD")
    assert set(now) - set(before) == hole and all(now[t] == before[t] for t in before)
    for t in hole:
        want = box.values("ZZFILLUSD", "1m", t)
        assert now[t] == (want["open"], want["high"], want["low"], want["close"], want["tick_volume"], 12.0,
                          "mt5:52834417")
    assert _audits("ZZFILLUSD 1m: 40 missing bar(s) stored, 0 already held") == 1
    assert len(list(csv.DictReader(listed.open(encoding="utf-8")))) == 40
