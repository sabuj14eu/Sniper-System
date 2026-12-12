"""v5.242 — `agents/mt5_reporter/mt5_compare.py`: MT5's own bars against the platform's, read-only on both sides.

WHY. The November audit's acceptance criterion 1 ("platform candles = broker candles") was NOT VERIFIED:
every check compared the platform with itself, and a uniformly wrong series passes every such check.
The tool runs on the Windows box beside the reporter, imports it (its key, its MT5 path, its per-bar time
conversion, its closed-bar rule) and compares bar by bar. MetaTrader5 does not install on Linux, so it is
faked here the way `tests/test_broker_clock_5213.py` fakes it; the platform is a fake GET.

Pinned here:
- identical series are MATCH only when the independent clock witness agrees as well;
- MISSING, EXTRA, DIFFERENT (with its size in points) and SHIFTED are told apart, and a series stamped one
  hour off is SHIFTED, not hundreds of DIFFERENT bars;
- what could not be read is NOT COMPARED and is never a match; the forming bar is never compared;
- a past window (--from/--to, and the two named windows of a default run) is judged the same way, an extra
  row is said to be a shifted copy or not, and the broker's own daily break is printed from MT5 alone;
- the file writes nothing: no trading call, no HTTP verb but GET, and the key is never printed;
- the platform's side of it: `before` on GET /api/v1/market/candles, and the download route with its hash.
"""
from __future__ import annotations

import hashlib
import importlib.util
import re
import sys
import types
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
AGENT_DIR = ROOT / "agents" / "mt5_reporter"
COMPARE_PATH = AGENT_DIR / "mt5_compare.py"
U = timezone.utc
H = 3600
KEY = "bb_THIS_KEY_MUST_NEVER_BE_PRINTED_5242"
TF_MIN = {"1m": 1, "5m": 5, "15m": 15, "30m": 30, "1h": 60, "4h": 240, "1d": 1440}
POINT = {"BTCUSD": 0.01, "ETHUSD": 0.01, "EURUSD": 0.00001, "XAUUSD": 0.01, "USTEC": 0.01}
BASE = {"BTCUSD": 90000.0, "ETHUSD": 3000.0, "EURUSD": 1.05, "XAUUSD": 4100.0, "USTEC": 25000.0}


def _epoch(*a) -> int:
    return int(datetime(*a, tzinfo=U).timestamp())


NOW = _epoch(2026, 11, 25, 12, 0, 30)                    # a Wednesday; the server is at +2h


class _Obj:
    def __init__(self, **kw):
        self.__dict__.update(kw)


class _Resp:
    def __init__(self, status, body):
        self.status_code, self._body, self.text = status, body, str(body)

    def json(self):
        return self._body


class World:
    """One fake terminal and one fake platform, both built from the same bars."""

    def __init__(self, rep, server_extra_h=0):
        self.rep = rep
        self.server_extra_h = server_extra_h                 # the SERVER is this far from the calendar
        self.mt5: dict = {}                                  # (symbol, tf) -> {raw server time: row}
        self.platform: dict = {}                             # (canon, tf) -> {utc: row}
        self.unknown: set = set()
        self.hidden: set = set()
        self.frozen: set = set()                             # symbols whose tick does not move
        self.honour_before = True
        self.status = 200
        self.calls: list = []
        self.verbs: list = []
        self._tick_calls: dict = {}

    # -- building --
    def raw_of(self, utc):
        return utc + self.rep.calendar_offset_s(utc) + self.server_extra_h * H

    def values(self, symbol, tf, utc):
        pt = POINT[symbol]
        o = round(BASE[symbol] + ((utc // 60) * 7919 % 10007) * pt * 10 + TF_MIN[tf] * pt, 6)
        return {"open": o, "high": round(o + 50 * pt, 6), "low": round(o - 50 * pt, 6),
                "close": round(o + 10 * pt, 6), "tick_volume": float(100 + utc // 60 % 37), "spread": 12.0}

    def fill(self, symbol, tf, first_utc, last_utc, canon, skip=lambda utc: False, mirror=True):
        """MT5 bars on the grid from first to last (inclusive, by OPEN time); the platform gets every one of
        them that is closed, stamped as the reporter converts it."""
        period = TF_MIN[tf] * 60
        m = self.mt5.setdefault((symbol, tf), {})
        p = self.platform.setdefault((canon, tf), {})
        utc = first_utc // period * period
        while utc <= last_utc:
            if not skip(utc):
                raw = self.raw_of(utc)
                m[raw] = dict(self.values(symbol, tf, utc), time=raw)
                conv = self.rep.server_epoch_to_utc(raw)
                if mirror and conv + period <= NOW:
                    v = m[raw]
                    p[conv] = {"open": v["open"], "high": v["high"], "low": v["low"], "close": v["close"],
                               "tick_volume": v["tick_volume"], "source": "mt5:52834417"}
            utc += period
        return m, p

    def newest(self, symbol, tf, canon, bars=1300):
        period = TF_MIN[tf] * 60
        return self.fill(symbol, tf, NOW - bars * period, NOW, canon)

    # -- the fake terminal --
    def module(self):
        m = types.ModuleType("MetaTrader5")
        for nm, val in (("TIMEFRAME_M1", 1), ("TIMEFRAME_M5", 5), ("TIMEFRAME_M15", 15), ("TIMEFRAME_M30", 30),
                        ("TIMEFRAME_H1", 60), ("TIMEFRAME_H4", 240), ("TIMEFRAME_D1", 1440)):
            setattr(m, nm, val)
        tf_name = {v: k for k, v in TF_MIN.items()}

        def rows(symbol, tf_const):
            return [r for _t, r in sorted(self.mt5.get((symbol, tf_name[tf_const]), {}).items())]

        def from_pos(symbol, tf_const, pos, count):
            got = rows(symbol, tf_const)
            return got[max(0, len(got) - pos - count): len(got) - pos] or None

        def from_date(symbol, tf_const, end, count):
            got = [r for r in rows(symbol, tf_const) if r["time"] <= end.timestamp()]
            return got[-count:] or None

        def in_range(symbol, tf_const, d1, d2):
            return [r for r in rows(symbol, tf_const) if d1.timestamp() <= r["time"] <= d2.timestamp()] or None

        def info(symbol):
            if symbol in self.unknown or symbol not in POINT:
                return None
            return _Obj(point=POINT[symbol], digits=2, select=symbol not in self.hidden,
                        visible=symbol not in self.hidden)

        def tick(symbol):
            if symbol in self.unknown or symbol not in POINT:
                return None
            k = self._tick_calls.get(symbol, 0)
            self._tick_calls[symbol] = k + 1
            return _Obj(time=self.raw_of(NOW) + (0 if symbol in self.frozen else k))

        m.initialize = lambda **kw: True
        m.shutdown = lambda: None
        m.last_error = lambda: (1, "Success")
        m.account_info = lambda: _Obj(login=52834417, server="Demo-Server", trade_mode=0)
        m.terminal_info = lambda: _Obj(path="C:\\MT5_v7", connected=True)
        m.symbol_info, m.symbol_info_tick = info, tick
        m.copy_rates_from_pos, m.copy_rates_from, m.copy_rates_range = from_pos, from_date, in_range
        return m

    # -- the fake platform: GET only --
    def get(self, url, params=None, timeout=None):
        self.verbs.append("GET")
        self.calls.append((url, dict(params or {})))
        if self.status != 200:
            return _Resp(self.status, {"detail": "Invalid API key"})
        tf = params["tf"]
        period = TF_MIN[tf] * 60
        rows = {t: r for t, r in self.platform.get((params["symbol"], tf), {}).items() if t + period <= NOW}
        body = {"symbol": params["symbol"], "tf": tf}
        if params.get("before") and self.honour_before:
            cut = datetime.fromisoformat(params["before"]).timestamp()
            rows = {t: r for t, r in rows.items() if t < cut}
            body["before"] = params["before"]
        keep = sorted(rows)[-int(params["n"]):]
        body["candles"] = [dict(rows[t], ts=datetime.fromtimestamp(t, tz=U).isoformat()) for t in keep]
        body["count"] = len(keep)
        return _Resp(200, body)


def _stub_requests():
    m = types.ModuleType("requests")

    class RequestException(Exception):
        pass

    class Session:
        def __init__(self):
            self.headers = {}

        def get(self, *a, **k):                      # pragma: no cover
            raise RequestException("no network in tests")

        post = get

    m.RequestException, m.Session = RequestException, Session
    m.get = Session().get
    return m


@pytest.fixture
def lab(monkeypatch):
    """(compare module, reporter module, make_world). The reporter is loaded exactly as the tool loads it —
    by the name `mt5_reporter` — with a fake MetaTrader5 underneath."""
    monkeypatch.setenv("BB_API_KEY", KEY)
    monkeypatch.setenv("BB_PLATFORM_URL", "https://platform.test")
    monkeypatch.setenv("BB_CANDLE_SYMBOLS", "BTCUSD,EURUSD,XAUUSD")
    monkeypatch.setenv("BB_CANDLE_TFS", "1m,15m,1h,4h,1d")
    for k in ("BB_BROKER_UTC_OFFSET", "BB_BROKER_TZ", "BB_BROKER_TZ_SHIFT_H", "BB_MT5_PATH",
              "BB_LAST_BAR_GRACE_S"):
        monkeypatch.delenv(k, raising=False)
    stub = types.ModuleType("MetaTrader5")
    for nm, val in (("TIMEFRAME_M1", 1), ("TIMEFRAME_M5", 5), ("TIMEFRAME_M15", 15), ("TIMEFRAME_M30", 30),
                    ("TIMEFRAME_H1", 60), ("TIMEFRAME_H4", 240), ("TIMEFRAME_D1", 1440)):
        setattr(stub, nm, val)
    monkeypatch.setitem(sys.modules, "MetaTrader5", stub)
    # the reporter imports `requests`, which the PLATFORM does not depend on (it is the Windows box's package): where
    # it is not installed (GitHub's runner) the reporter is loaded over a stub, as the other reporter tests do. The
    # tool's one HTTP call goes through `rep.session_http`, which every test replaces with the fake platform.
    if "requests" not in sys.modules:
        try:
            import requests  # noqa: F401
        except ImportError:
            monkeypatch.setitem(sys.modules, "requests", _stub_requests())
    spec = importlib.util.spec_from_file_location("mt5_reporter", AGENT_DIR / "mt5_reporter.py")
    rep = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, "mt5_reporter", rep)
    spec.loader.exec_module(rep)
    # the reporter's own clock reads, frozen at NOW; nothing sleeps
    rep.time = types.SimpleNamespace(time=lambda: float(NOW), sleep=lambda s: None, monotonic=lambda: 0.0)
    spec = importlib.util.spec_from_file_location("_bb_compare_5242", COMPARE_PATH)
    mc = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mc)
    monkeypatch.setattr(mc, "_now", lambda: float(NOW))
    monkeypatch.setattr(mc, "terminal_running", lambda path: True)
    monkeypatch.setattr(mc, "load_reporter", lambda path="": rep)

    def make(**kw):
        world = World(rep, **kw)
        rep.mt5 = world.module()
        rep._LAST_TICKS.clear()
        rep.session_http = types.SimpleNamespace(get=world.get, headers={"Authorization": "Bearer " + KEY})
        return world

    return mc, rep, make


ARGS = ["--tick-wait", "0", "--pause", "0", "--no-named-windows"]


def _standard(world, tfs=("1m", "15m")):
    for sym, canon in (("BTCUSD", "BTC"), ("EURUSD", "EURUSD"), ("XAUUSD", "GOLD")):
        for tf in tfs:
            world.newest(sym, tf, canon)
    world.newest("ETHUSD", "1m", "ETH")                      # a second 24/7 tick for the reporter's detection
    return world


def _run(mc, capsys, *extra):
    code = mc.main(ARGS + list(extra))
    return code, capsys.readouterr().out


def _line(out, start):
    return next(l for l in out.splitlines() if l.startswith(start))


# ── 1. the verdicts ─────────────────────────────────────────────────────

def test_identical_series_and_an_agreeing_clock_are_a_match(lab, capsys):
    mc, rep, make = lab
    _standard(make())
    code, out = _run(mc, capsys, "--tfs", "1m,15m")
    assert code == 0, out
    assert "OVERALL VERDICT: MATCH: 6 series" in out
    line = _line(out, "XAUUSD>GOLD 15m")
    assert "compared 300" in line and "identical 300" in line
    assert "MISSING 0" in line and "EXTRA 0" in line and "DIFFERENT 0" in line and "SHIFTED 0" in line
    assert line.split(" \u00b7 ")[7].startswith("MATCH")
    assert "CLOCK: AGREE" in out
    # the first line says which file ran
    first = out.splitlines()[0]
    assert first.startswith("mt5_compare ") and hashlib.sha256(COMPARE_PATH.read_bytes()).hexdigest() in first
    assert "this reporter pushes 1m,15m,1h,4h,1d" in out


def test_one_bar_the_platform_does_not_hold_is_missing_one(lab, capsys):
    mc, rep, make = lab
    world = _standard(make())
    gone = sorted(world.platform[("GOLD", "15m")])[-40]
    del world.platform[("GOLD", "15m")][gone]
    code, out = _run(mc, capsys, "--tfs", "15m")
    assert code == 1
    assert "MISSING 1" in _line(out, "XAUUSD>GOLD 15m")
    assert "MISSING   " + mc.iso(gone) in out
    assert "OVERALL VERDICT: DIFFERENCES FOUND: 1 of 3 series differ" in out
    assert "MISSING 0" in _line(out, "BTCUSD>BTC 15m")


def test_a_bar_only_the_platform_holds_is_extra_one_and_is_said_to_be_no_copy(lab, capsys):
    mc, rep, make = lab
    world = make()
    hole = (NOW - 50 * 900) // 900 * 900
    world.fill("XAUUSD", "15m", NOW - 1300 * 900, NOW, "GOLD", skip=lambda utc: utc == hole)
    for sym, canon in (("BTCUSD", "BTC"), ("ETHUSD", "ETH"), ("EURUSD", "EURUSD")):
        world.newest(sym, "1m", canon)
    world.platform[("GOLD", "15m")][hole] = {"open": 1.0, "high": 2.0, "low": 0.5, "close": 1.5,
                                             "tick_volume": 9.0, "source": "mt5:52834417"}
    code, out = _run(mc, capsys, "--symbols", "XAUUSD", "--tfs", "15m")
    assert code == 1
    line = _line(out, "XAUUSD>GOLD 15m")
    assert "EXTRA 1" in line and "MISSING 0" in line and "DIFFERENT 0" in line and "SHIFTED 0" in line
    assert "EXTRA     " + mc.iso(hole) + " UTC -- not a copy of any MT5 bar within 12 h" in out


def test_a_price_two_points_off_is_different_with_its_size(lab, capsys):
    mc, rep, make = lab
    world = _standard(make())
    at = sorted(world.platform[("GOLD", "15m")])[-30]
    world.platform[("GOLD", "15m")][at]["high"] += 2 * POINT["XAUUSD"]
    code, out = _run(mc, capsys, "--symbols", "XAUUSD", "--tfs", "15m")
    assert code == 1
    assert "DIFFERENT 1 (max 2.0 points = 0.02)" in _line(out, "XAUUSD>GOLD 15m")
    assert "(2.0 points on h)" in out
    # the same data at a loosened tolerance: identical, said to be loosened, and NOT exit code 0
    code, out = _run(mc, capsys, "--symbols", "XAUUSD", "--tfs", "15m", "--tolerance-points", "3")
    assert code == 3
    assert "DIFFERENT 0" in _line(out, "XAUUSD>GOLD 15m")
    assert "MATCH ONLY AT A LOOSENED TOLERANCE (--tolerance-points 3; the acceptance rule is 0.5)" in out
    assert "LOOSENED FOR DIAGNOSIS" in out


def test_half_a_point_is_the_whole_tolerance(lab):
    mc, rep, make = lab
    bar = {"ts": 0, "raw": 0, "o": 10.0, "h": 11.0, "l": 9.0, "c": 10.5, "v": 1.0}
    near = {"o": 10.0, "h": 11.004, "l": 9.0, "c": 10.5, "v": 1.0, "source": ""}
    far = dict(near, h=11.006)
    assert mc.compare_series([bar], {0: bar}, {0: near}, 0.01)["identical"] == 1
    c = mc.compare_series([bar], {0: bar}, {0: far}, 0.01)
    assert c["identical"] == 0 and len(c["different"]) == 1


def test_a_series_one_hour_late_is_shifted_not_hundreds_of_different_bars(lab, capsys):
    mc, rep, make = lab
    world = _standard(make())
    right = world.platform[("GOLD", "15m")]
    world.platform[("GOLD", "15m")] = {t + H: r for t, r in right.items()}
    code, out = _run(mc, capsys, "--symbols", "XAUUSD", "--tfs", "15m")
    assert code == 1
    line = _line(out, "XAUUSD>GOLD 15m")
    assert "DIFFERENT 0" in line and "identical 0" in line and "MISSING 0" in line and "EXTRA 0" in line
    n = int(re.search(r"SHIFTED (\d+) \(by \+1 h", line).group(1))
    assert n >= 290
    assert "holds MT5's bar of" in out and "(platform +1 h)" in out


def test_a_symbol_mt5_cannot_read_is_not_compared_and_the_run_is_not_a_match(lab, capsys):
    mc, rep, make = lab
    world = _standard(make())
    world.unknown.add("XAUUSD")
    code, out = _run(mc, capsys, "--tfs", "15m")
    assert code == 2
    assert "XAUUSD>GOLD 15m \u00b7 NOT COMPARED: XAUUSD is not known to this terminal" in out
    assert "OVERALL VERDICT: NOT COMPARABLE: 1 of 3 series could not be compared" in out
    assert "MATCH" not in out.split("OVERALL VERDICT:")[1]
    assert "  NOT COMPARED XAUUSD 15m" in out


def test_a_symbol_outside_market_watch_is_not_selected_only_listed(lab, capsys):
    mc, rep, make = lab
    world = _standard(make())
    world.hidden.add("EURUSD")
    code, out = _run(mc, capsys, "--tfs", "15m", "--witness-fx", "XAUUSD")
    assert code == 2
    assert "EURUSD 15m \u00b7 NOT COMPARED: EURUSD is not in Market Watch (this tool never selects a symbol)" in out
    assert not hasattr(rep.mt5, "symbol_select")              # the fake has none: a call would have raised


def test_the_forming_bar_and_the_bars_still_settling_are_never_compared(lab, capsys):
    mc, rep, make = lab
    world = _standard(make())
    forming_raw = max(world.mt5[("XAUUSD", "15m")])
    assert not rep.bar_is_closed(forming_raw, "15m", now_utc=NOW)     # MT5 holds it; the platform does not
    assert rep.server_epoch_to_utc(forming_raw) not in world.platform[("GOLD", "15m")]
    got = mc.read_mt5(rep, "XAUUSD", "15m", 300, float(NOW))
    assert got["forming"] == 1
    assert rep.server_epoch_to_utc(forming_raw) not in got["all"]
    assert all(b["end"] <= NOW - mc.SETTLE_S for b in got["bars"]) and len(got["bars"]) == 300
    # 1m: the bars that closed in the last five minutes may simply not have been pushed yet
    for t in sorted(world.platform[("GOLD", "1m")])[-3:]:
        del world.platform[("GOLD", "1m")][t]
    code, out = _run(mc, capsys, "--symbols", "XAUUSD", "--tfs", "1m,15m")
    line = _line(out, "XAUUSD>GOLD 1m")
    assert "MISSING 0" in line and "settling bar(s) left out" in line
    assert code == 0, out


def test_the_platform_refusing_the_key_is_not_comparable(lab, capsys):
    mc, rep, make = lab
    world = _standard(make())
    world.status = 401
    code, out = _run(mc, capsys, "--tfs", "15m")
    assert code == 2
    assert "OVERALL VERDICT: NOT COMPARABLE: the platform refused the key (HTTP 401)" in out


def test_mt5_not_attached_and_a_terminal_that_is_not_running(lab, capsys, monkeypatch):
    mc, rep, make = lab
    _standard(make())
    rep.mt5.initialize = lambda **kw: False
    code, out = _run(mc, capsys)
    assert code == 2 and "NOT COMPARABLE: MT5 not attached" in out
    monkeypatch.setattr(mc, "terminal_running", lambda path: False)
    rep.mt5.initialize = lambda **kw: pytest.fail("the tool attached to a terminal that was not running")
    code, out = _run(mc, capsys)
    assert code == 2 and "attaching would START one" in out


# ── 2. the independent clock witness ────────────────────────────────────

def test_a_server_one_hour_from_the_calendar_is_caught_though_every_series_is_identical(lab, capsys):
    """The trap the tool exists for: the platform holds exactly what the reporter's conversion produced, so
    every bar is 'identical' — and the conversion is an hour wrong. Only the machine clock can say so."""
    mc, rep, make = lab
    _standard(make(server_extra_h=1))
    code, out = _run(mc, capsys, "--tfs", "15m")
    assert code == 1, out
    assert "DISAGREE (the tick says +3.00h, the calendar applied +2h)" in out
    assert "CLOCK: DISAGREE" in out
    assert "OVERALL VERDICT: DIFFERENCES FOUND: THE CLOCK WITNESSES DISAGREE" in out
    assert "OVERALL VERDICT: MATCH" not in out


def test_a_shut_market_cannot_witness_the_clock_and_that_is_not_a_match(lab, capsys):
    mc, rep, make = lab
    world = _standard(make())
    world.frozen.update(POINT)                                # nothing ticks: the weekend
    code, out = _run(mc, capsys, "--tfs", "15m")
    assert code == 2
    assert "CLOCK: CANNOT MEASURE" in out
    assert "has no independent witness in this run" in out


def test_the_witness_prints_the_three_clocks_and_the_platforms_newest_bar(lab, capsys):
    mc, rep, make = lab
    _standard(make())
    code, out = _run(mc, capsys, "--tfs", "15m")
    for words in ("MT5 raw server time of the newest closed 1m bar : 2026-11-25 13:59:00",
                  "the reporter's conversion of it (UTC)           : 2026-11-25 11:59:00   -> the calendar applied +2h",
                  "this machine's own UTC clock (third witness)    : 2026-11-25 12:00:30",
                  "the platform's newest closed 1m bar (UTC)       : 2026-11-25 11:59:00",
                  "pair TICK+MACHINE CLOCK vs REPORTER CALENDAR  : AGREE (+2h both)",
                  "BTCUSD (24/7, platform BTC)", "EURUSD (FX, platform EURUSD)",
                  "reporter's own detection: +2h; its calendar America/New_York+7h says +2h -> AGREE"):
        assert words in out, words


# ── 3. past windows ─────────────────────────────────────────────────────

def _break(utc):
    """The metals break: 17:00-18:00 New York, which is server hour 00 on a New York + 7 h server."""
    from zoneinfo import ZoneInfo

    return datetime.fromtimestamp(utc, tz=U).astimezone(ZoneInfo("America/New_York")).hour == 17


def _october(world, late_copies=True):
    lo, hi = _epoch(2026, 10, 25), _epoch(2026, 10, 31, 23)
    for tf in ("15m", "1h"):
        m, p = world.fill("XAUUSD", tf, lo, hi, "GOLD", skip=_break)
        if late_copies:
            # history converted under the European calendar that week: one hour LATE. Where a right bar
            # exists it was overwritten later; inside the break nothing overwrote it, so it still stands.
            for t in [t for t in list(p) if _break(t + H) and _epoch(2026, 10, 26) <= t < _epoch(2026, 10, 31)]:
                p[t + H] = dict(p[t])
    for sym, canon in (("BTCUSD", "BTC"), ("ETHUSD", "ETH"), ("EURUSD", "EURUSD")):
        world.newest(sym, "1m", canon)
    return world


def test_a_past_window_finds_the_late_copies_left_inside_the_break(lab, capsys):
    mc, rep, make = lab
    world = _october(make())
    code, out = _run(mc, capsys, "--symbols", "XAUUSD", "--tfs", "15m,1h",
                     "--from", "2026-10-26", "--to", "2026-10-30")
    assert code == 1
    assert "== WINDOW: 2026-10-26..2026-10-30  (2026-10-26 00:00:00 to 2026-10-30 23:59:59 UTC) ==" in out
    line = _line(out, "XAUUSD>GOLD 1h")
    assert "MISSING 0" in line and "EXTRA 0" in line and "DIFFERENT 0" in line
    assert "SHIFTED 5 (by +1 h; 5 extra rows beside the series, 0 in place of MT5's own bar)" in line
    assert "server-UTC +3h" in line                           # that week the server was three hours ahead
    assert "SHIFTED 20 (by +1 h; 20 extra rows" in _line(out, "XAUUSD>GOLD 15m")
    assert ("SHIFTED   2026-10-26 21:00:00 UTC holds MT5's bar of 2026-10-26 20:00:00 UTC (platform +1 h) "
            "-- EXTRA ROW: MT5 has no bar at this time") in out
    # the window was asked for with `before`, and only with GET
    assert any(c[1].get("before") for c in world.calls) and set(world.verbs) == {"GET"}
    # the break, from MT5 alone
    assert "Mon 2026-10-26  server 00:00  = UTC 21:00 by the reporter's rule" in out
    assert "the break sits at server hour(s) 00:00 on 5 day(s)" in out


def test_a_clean_past_window_is_identical(lab, capsys):
    mc, rep, make = lab
    _october(make(), late_copies=False)
    code, out = _run(mc, capsys, "--symbols", "XAUUSD", "--tfs", "1h", "--from", "2026-10-26", "--to", "2026-10-30")
    line = _line(out, "XAUUSD>GOLD 1h")
    assert code == 0, out
    assert "compared 115" in line and "identical 115" in line and "SHIFTED 0" in line   # 5 days of 23 hours


def test_a_window_the_read_route_cannot_reach_is_said_so_with_what_is_needed(lab, capsys):
    mc, rep, make = lab
    world = _october(make())
    world.newest("XAUUSD", "15m", "GOLD")                     # the newest 1000 bars end long after October
    world.honour_before = False                               # a platform build without `before`
    code, out = _run(mc, capsys, "--symbols", "XAUUSD", "--tfs", "15m", "--from", "2026-10-26", "--to", "2026-10-30")
    assert code == 2
    assert "NOT COMPARED: this window" in out and "has no `before` parameter. NEEDED INSTEAD:" in out
    assert "OVERALL VERDICT: NOT COMPARABLE" in out


def test_a_default_run_adds_the_two_named_windows_and_lists_what_it_could_not_read(lab, capsys):
    mc, rep, make = lab
    world = _october(_standard(make(), tfs=("15m",)))
    code = mc.main(["--tick-wait", "0", "--pause", "0", "--tfs", "15m"])
    out = capsys.readouterr().out
    assert "== WINDOW: DST-mismatch week 2026-10-26..2026-10-30" in out
    assert "== WINDOW: winter week 2026-01-12..2026-01-16" in out
    assert "SHIFTED 5 (by +1 h" in _line(out, "XAUUSD>GOLD 1h")
    # SILVER has no name on this terminal; USTEC is known but holds no bars there: both are listed, never passed
    assert "SILVER 15m \u00b7 NOT COMPARED: no MT5 name for SILVER is known to this terminal" in out
    assert "USTEC>US100 1h \u00b7 NOT COMPARED: MT5 returned 0 bars" in out
    assert code == 1 and "DIFFERENCES FOUND" in out


def test_shifted_copies_are_told_apart_extra_row_in_place_and_a_lone_phantom(lab):
    mc, rep, make = lab

    def bar(t, o):
        return {"ts": t, "raw": t + 2 * H, "o": o, "h": o + 1, "l": o - 1, "c": o + 0.5, "v": 5.0}

    def row(b):
        return {"o": b["o"], "h": b["h"], "l": b["l"], "c": b["c"], "v": b["v"], "source": "mt5:1"}

    hours = [h for h in range(40) if h % 8 != 7]              # MT5 has no bar in every eighth hour
    m = {h * H: bar(h * H, 100.0 + h) for h in hours}
    p = {t: row(b) for t, b in m.items()}
    for h in range(40):                                       # a late copy survives where nothing overwrote it
        if h % 8 == 7:
            p[h * H] = row(m[(h - 1) * H])
    p[12 * H] = row(m[11 * H])                                # one right bar overwritten by its neighbour
    c = mc.compare_series(sorted(m.values(), key=lambda b: b["ts"]), m, p, 0.01, lo=0, hi=40 * H)
    kinds = sorted((r["ts"] // H, r["kind"], r["shift_h"]) for r in c["shifted"])
    assert kinds == [(7, "EXTRA ROW", 1), (12, "IN PLACE", 1), (15, "EXTRA ROW", 1), (23, "EXTRA ROW", 1),
                     (31, "EXTRA ROW", 1), (39, "EXTRA ROW", 1)]
    assert c["extra"] == [] and c["different"] == [] and c["missing"] == []
    assert c["identical"] == len(hours) - 1
    # a lone extra row that is no copy, and one that IS a copy but stands alone: both stay EXTRA, each said
    p2 = {t: row(b) for t, b in m.items()}
    p2[7 * H] = {"o": 1.0, "h": 2.0, "l": 0.5, "c": 1.5, "v": 1.0, "source": ""}
    p2[15 * H] = row(m[14 * H])
    c = mc.compare_series(sorted(m.values(), key=lambda b: b["ts"]), m, p2, 0.01, lo=0, hi=40 * H)
    assert [(r["ts"] // H, r["copy_h"]) for r in c["extra"]] == [(7, None), (15, 1)]
    assert c["shifted"] == []
    text = "\n".join(mc.offender_lines(c, 5))
    assert "not a copy of any MT5 bar within 12 h" in text
    assert "equals MT5's bar -1 h away, but fewer than 3 rows show that shift" in text


def test_the_break_is_read_from_mt5_alone_and_moves_if_the_server_keeps_another_calendar(lab):
    """What the owner reads off it: a New York + 7 h server shuts at server 00:00 every week; a server on
    the European calendar shows 23:00 in the week the calendars differ."""
    mc, rep, make = lab
    world = make()
    lo, hi = mc.day_bounds("2026-10-26", "2026-10-30")
    world.fill("XAUUSD", "1h", lo - 2 * 86400, hi + 86400, "GOLD", skip=_break)
    text = "\n".join(mc.break_hours(rep, "XAUUSD", lo, hi))
    assert "the break sits at server hour(s) 00:00 on 5 day(s)" in text
    before = len(world.calls)
    eet = make(server_extra_h=-1)                             # that week Athens is at +2h, New York + 7 at +3h
    eet.fill("XAUUSD", "1h", lo - 2 * 86400, hi + 86400, "GOLD", skip=_break)
    text = "\n".join(mc.break_hours(rep, "XAUUSD", lo, hi))
    assert "the break sits at server hour(s) 23:00 on 5 day(s)" in text
    assert len(world.calls) == before and eet.calls == []     # the platform was not asked


# ── 4. it writes nothing, and it keeps the key ──────────────────────────

def test_the_file_holds_no_trading_call_and_no_http_verb_but_get_and_the_one_report_post():
    src = COMPARE_PATH.read_text(encoding="utf-8")
    for word in ("order_" + "send", "order_" + "check", "order_" + "calc", "positions_" + "get",
                 "orders_" + "get", "history_", "symbol_" + "select", "market_book", "login="):
        assert word not in src, word
    for verb in ("put", "patch", "delete", "request"):
        assert not re.search(r"\.%s\s*\(" % verb, src), verb
    assert src.count(".get(rep.PLATFORM_URL") == 1            # one GET call site in the whole file
    # 1.1.0 -- ONE POST, the summary of --report, and it is reached only under that flag (tests/test_outside_witness.py
    # reads the payload: counts, no bars). Without the flag the file sends nothing but GET, as before.
    assert len(re.findall(r"\.post\s*\(", src)) == 1 and "rep.session_http.post(rep.PLATFORM_URL + REPORT_PATH" in src
    assert len(re.findall(r"\bsend_report\(", src)) == 2      # its definition, and one call
    assert re.search(r"if args\.report:\n(?:.*\n){0,2}?.*out\(send_report\(", src)
    # every attribute it takes from the terminal is one of the reads its docstring lists
    used = set(re.findall(r"\bmt5\.([a-z_0-9]+)", src))
    allowed = {"initialize", "shutdown", "terminal_info", "account_info", "symbol_info", "symbol_info_tick",
               "copy_rates_from_pos", "copy_rates_from", "copy_rates_range", "last_error"}
    assert used <= allowed, used - allowed
    doc = src.split('"""')[1]
    for name in allowed:
        assert name + "(" in doc, name
    assert max(src.encode("utf-8")) < 128                     # plain ASCII: PowerShell 5.1 and its code page


def test_the_key_is_never_printed_whatever_happens(lab, capsys):
    mc, rep, make = lab
    world = _standard(make())
    outs = [_run(mc, capsys, "--tfs", "15m")[1]]
    world.status = 403
    outs.append(_run(mc, capsys, "--tfs", "15m")[1])
    world.status = 200
    world.unknown.add("BTCUSD")
    outs.append(_run(mc, capsys, "--tfs", "15m", "--csv", "")[1])
    for out in outs:
        assert KEY not in out and "Bearer" not in out
        assert "key set (never printed)" in out
    assert set(world.verbs) == {"GET"}
    assert all(u == "https://platform.test/api/v1/market/candles" for u, _p in world.calls)


def test_the_service_settings_are_read_into_the_process_and_only_their_names_are_shown(lab, capsys, monkeypatch):
    mc, rep, make = lab
    _standard(make())

    class _Key:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    reg = types.SimpleNamespace(
        HKEY_LOCAL_MACHINE=1, OpenKey=lambda root, path: _Key(),
        QueryValueEx=lambda key, name: (["BB_API_KEY=" + KEY, "BB_PLATFORM_URL=https://platform.test",
                                         "PATH=C:\\x"], 7) if name == "AppEnvironmentExtra"
        else (_ for _ in ()).throw(OSError("absent")))
    assert mc.service_environment("BrotherBotReporter", reg) == {
        "BB_API_KEY": KEY, "BB_PLATFORM_URL": "https://platform.test"}
    monkeypatch.setattr(mc, "service_environment", lambda name: mc.__dict__["_svc"](name))
    mc._svc = lambda name: {"BB_API_KEY": KEY, "BB_MT5_PATH": ""}
    code, out = _run(mc, capsys, "--tfs", "15m", "--service", "BrotherBotReporter")
    assert "settings taken from service BrotherBotReporter (names only): BB_API_KEY, BB_MT5_PATH" in out
    assert KEY not in out


def test_the_csv_holds_every_offender(lab, capsys, tmp_path):
    mc, rep, make = lab
    world = _standard(make())
    rows = world.platform[("GOLD", "15m")]
    for t in sorted(rows)[-30:-20]:
        del rows[t]
    path = tmp_path / "offenders.csv"
    copy = tmp_path / "paste.txt"
    code, out = _run(mc, capsys, "--symbols", "XAUUSD", "--tfs", "15m", "--csv", str(path), "--show", "2",
                     "--out", str(copy))
    text = copy.read_text(encoding="utf-8")
    assert text.splitlines()[0].startswith("mt5_compare ") and "OVERALL VERDICT: DIFFERENCES FOUND" in text
    assert KEY not in text and text.strip() in out
    assert "MISSING   ... and 8 more (use --csv for all)" in out
    lines = path.read_text().splitlines()
    assert len(lines) == 11 and lines[0].startswith("window,symbol,platform_symbol,tf,kind,utc")
    assert lines[1].startswith("newest,XAUUSD,GOLD,15m,MISSING,")


# ── 5. the platform's side ──────────────────────────────────────────────

def test_the_tools_alias_map_is_the_platforms(lab):
    from app.routers import webhooks

    mc, rep, make = lab
    assert mc.SYMBOL_ALIASES == webhooks.SYMBOL_ALIASES
    for name in ("XAUUSD", "USTEC", "DXY_Z6", "OANDA:XAUUSD", "EURUSD", "AAPL.NAS", "btcusd"):
        assert mc.canonical_symbol(name) == webhooks.canonical_symbol(name), name
    from app.routers import api_v1

    assert mc.PLATFORM_MAX_N == api_v1.MAX_CANDLES


def test_the_tool_is_served_like_the_reporter_with_the_hash_of_its_own_bytes(client):
    r = client.get("/downloads/mt5-compare.py")
    assert r.status_code == 200 and "mt5_compare.py" in r.headers.get("content-disposition", "")
    h = client.get("/downloads/mt5-compare.py.sha256")
    assert h.status_code == 200
    assert h.text.strip() == hashlib.sha256(r.content).hexdigest() == hashlib.sha256(
        COMPARE_PATH.read_bytes()).hexdigest()


def test_before_pages_the_read_route_back_and_says_that_it_did(user_client):
    from app.database import SessionLocal
    from app.models.trading import Candle

    r = user_client.post("/api-access/keys/new", data={"label": "compare-5242", "permissions": ""},
                         follow_redirects=False)
    api = {"Authorization": "Bearer " + r.text.split("data-new-key>")[1].split("<")[0]}
    base = datetime(2026, 10, 26, tzinfo=U)
    db = SessionLocal()
    try:
        for i in range(48):
            db.add(Candle(symbol="CMP5242", tf="1h", ts=base + timedelta(hours=i), open=10.0 + i, high=11.0 + i,
                          low=9.0 + i, close=10.5 + i, volume=5, spread=1.0, source="mt5:test"))
        db.commit()
        def ask(**more):
            return user_client.get("/api/v1/market/candles", headers=api,
                                   params=dict({"symbol": "CMP5242", "tf": "1h", "n": 5}, **more))

        plain = ask().json()
        assert "before" not in plain                          # silence stays silence
        assert plain["candles"][-1]["ts"].startswith("2026-10-27T23:00")
        got = ask(before=(base + timedelta(hours=24)).isoformat()).json()
        assert got["before"].startswith("2026-10-27T00:00")
        assert [c["ts"][:13] for c in got["candles"]] == ["2026-10-26T%02d" % h for h in range(19, 24)]
        assert got["candles"][-1]["open"] == 33.0
        epoch = ask(before=str(int((base + timedelta(hours=24)).timestamp()))).json()
        assert [c["ts"] for c in epoch["candles"]] == [c["ts"] for c in got["candles"]]
        none = ask(before=base.isoformat()).json()
        assert none["count"] == 0 and none["before"]
        assert ask(before="last tuesday").status_code == 400
    finally:
        db.query(Candle).filter(Candle.symbol == "CMP5242").delete()
        db.commit()
        db.close()


# ── 6. the deep window, and the terminal check ──────────────────────────

def test_deep_reads_a_second_window_weeks_back_or_says_it_cannot(lab, capsys):
    mc, rep, make = lab
    world = _standard(make(), tfs=("1m",))
    world.fill("XAUUSD", "15m", NOW - 45 * 86400, NOW, "GOLD")
    code, out = _run(mc, capsys, "--symbols", "XAUUSD", "--tfs", "15m", "--deep")
    assert code == 0, out
    line = _line(out, "XAUUSD>GOLD deep 15m")
    assert "compared 300" in line and "identical 300" in line
    assert "server-UTC +3h" in line                           # forty days back: the other side of 1 November
    assert "server-UTC +2h" in _line(out, "XAUUSD>GOLD 15m")
    world.honour_before = False
    code, out = _run(mc, capsys, "--symbols", "XAUUSD", "--tfs", "15m", "--deep")
    assert code == 2
    assert "XAUUSD>GOLD deep 15m \u00b7 NOT COMPARED: this window" in out and "NEEDED INSTEAD" in out


def test_the_terminal_check_refuses_a_terminal_that_is_absent_or_someone_elses(monkeypatch):
    spec = importlib.util.spec_from_file_location("_bb_compare_5242_b", COMPARE_PATH)
    real = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(real)

    def psutil_with(procs, me="box\\administrator"):
        m = types.ModuleType("psutil")
        m.Process = lambda: _Obj(username=lambda: me)
        m.process_iter = lambda attrs: [_Obj(info=p) for p in procs]
        return m

    v7 = {"name": "terminal64.exe", "exe": "/mt5_v7/terminal64.exe", "username": "BOX\\Administrator"}
    v18 = {"name": "terminal64.exe", "exe": "/mt5_v18/terminal64.exe", "username": "BOX\\Administrator"}
    other = {"name": "python.exe", "exe": "/py/python.exe", "username": "BOX\\Administrator"}
    monkeypatch.setitem(sys.modules, "psutil", psutil_with([v7, v18, other]))
    assert real.terminal_running("/mt5_v7/terminal64.exe") is True
    assert real.terminal_running("/mt5_real/terminal64.exe") is False
    assert "2 different terminals are running" in real.terminal_running("")
    monkeypatch.setitem(sys.modules, "psutil", psutil_with([dict(v7, username="NT AUTHORITY\\SYSTEM")]))
    assert "another Windows account (nt authority\\system)" in real.terminal_running("/mt5_v7/terminal64.exe")
    monkeypatch.setitem(sys.modules, "psutil", psutil_with([dict(v7, exe="")]))
    assert real.terminal_running("/mt5_v7/terminal64.exe") is None     # seen, not readable: cannot tell
    monkeypatch.setitem(sys.modules, "psutil", psutil_with([other]))
    assert real.terminal_running("") is False


def test_the_terminal_check_refuses_a_terminal_in_another_windows_session(monkeypatch):
    """5.243. Witnessed on the box 2026-12-02: the reporter's terminal runs
    in session 0 (a service started it), the desktop shell is session 1,
    same account. The owner check passed; a second terminal of one path was
    already running across the two sessions."""
    spec = importlib.util.spec_from_file_location("_bb_compare_5243", COMPARE_PATH)
    real = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(real)
    me = "box\\administrator"

    def psutil_with(procs):
        m = types.ModuleType("psutil")
        m.Process = lambda: _Obj(username=lambda: me)
        m.process_iter = lambda attrs: [_Obj(info=p) for p in procs]
        return m

    t = {"name": "terminal64.exe", "exe": "/mt5_v7/terminal64.exe", "username": "BOX\\Administrator"}
    monkeypatch.setattr(real.os, "getpid", lambda: 999)

    def sessions(table):
        monkeypatch.setattr(real, "_session_of", lambda pid: table.get(pid))

    monkeypatch.setitem(sys.modules, "psutil", psutil_with([dict(t, pid=5016)]))
    sessions({999: 1, 5016: 0})
    said = real.terminal_running("/mt5_v7/terminal64.exe")
    assert "Windows session 0 and this shell is in session 1" in said and "second terminal" in said
    sessions({999: 0, 5016: 0})
    assert real.terminal_running("/mt5_v7/terminal64.exe") is True
    sessions({999: 1})                                    # the terminal's session not readable
    assert real.terminal_running("/mt5_v7/terminal64.exe") is None
    sessions({})                                          # not Windows / nothing readable: as before
    assert real.terminal_running("/mt5_v7/terminal64.exe") is True
    # two copies of one path, one in each session: there IS one here to join
    monkeypatch.setitem(sys.modules, "psutil", psutil_with([dict(t, pid=6204), dict(t, pid=4984)]))
    sessions({999: 1, 6204: 0, 4984: 1})
    assert real.terminal_running("/mt5_v7/terminal64.exe") is True


def test_a_terminal_started_by_the_attach_is_named(monkeypatch):
    spec = importlib.util.spec_from_file_location("_bb_compare_5243_b", COMPARE_PATH)
    real = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(real)
    assert real.started_by_attach({5016}, {5016}) == ""
    assert real.started_by_attach(None, {5016}) == "" and real.started_by_attach({5016}, None) == ""
    said = real.started_by_attach({5016}, {5016, 7001})
    assert "ATTACHING STARTED A TERMINAL (pid 7001)" in said and "does not close it" in said
    m = types.ModuleType("psutil")
    t = {"name": "terminal64.exe", "exe": "/mt5_v7/terminal64.exe"}
    m.process_iter = lambda attrs: [_Obj(info=dict(t, pid=1)), _Obj(info=dict(t, pid=2, exe="/mt5_v18/terminal64.exe")),
                                    _Obj(info={"name": "python.exe", "exe": "/py", "pid": 3})]
    monkeypatch.setitem(sys.modules, "psutil", m)
    assert real.terminal_pids("/mt5_v7/terminal64.exe") == {1}
    assert real.terminal_pids("") == {1, 2}


# -- 1.1.1: a row that is right in its own place is never a shifted copy (3 Dec 2026) -------------------------

def _flat_bar(t, o, step=900):
    return {"ts": t, "raw": t + 2 * H, "o": o, "h": o + 1, "l": o - 1, "c": o + 0.5, "v": 5.0}


def _flat_row(b):
    return {"o": b["o"], "h": b["h"], "l": b["l"], "c": b["c"], "v": b["v"], "source": "mt5:1"}


def test_a_margin_row_equal_to_mt5s_own_bar_is_not_called_shifted_in_a_thin_market(lab):
    """DOTUSD 1m on the box: compared 8673, identical 8673, yet SHIFTED 15. A thin market prints flat bars, so a
    platform row in the look-up margin (outside the compared window, where `identical` is not built) equalled
    some bar k hours away AND its own bar. A row that is right in its own place is not a candidate."""
    mc, rep, make = lab
    m = {t: _flat_bar(t, 100.0, 60) for t in range(0, 40 * H, 60)}          # every bar identical: 1m, flat
    p = {t: _flat_row(b) for t, b in m.items()}
    window = [b for t, b in sorted(m.items()) if 12 * H <= t < 28 * H]
    c = mc.compare_series(window, m, p, 0.01, lo=12 * H, hi=28 * H - 60)
    assert c["shifted"] == [] and c["shift_hours"] == []
    assert c["identical"] == len(window) and c["different"] == [] and c["extra"] == [] and c["missing"] == []
    assert mc.pair_verdict(c) == "MATCH"


def test_sixty_four_rows_holding_the_bar_one_hour_earlier_are_still_shifted(lab):
    """BTCUSD 15m: 64 rows each hold the values of MT5's bar an hour earlier. Not right in their own place, so
    they are still found (and the margin rule above must not hide them)."""
    mc, rep, make = lab
    m = {t: _flat_bar(t, 100.0 + (t // 900) * 0.37) for t in range(0, 200 * 900, 900)}
    p = {t: _flat_row(b) for t, b in m.items()}
    late = list(range(60 * 900, 124 * 900, 900))
    assert len(late) == 64
    for t in late:
        p[t] = _flat_row(m[t - H])
    window = [b for t, b in sorted(m.items()) if 20 * 900 <= t <= 180 * 900]
    c = mc.compare_series(window, m, p, 0.01, lo=20 * 900, hi=180 * 900)
    assert sorted(r["ts"] for r in c["shifted"]) == late
    assert {r["shift_h"] for r in c["shifted"]} == {1} and {r["kind"] for r in c["shifted"]} == {"IN PLACE"}
    assert c["different"] == [] and mc.pair_verdict(c) == "DIFFERENCES"
