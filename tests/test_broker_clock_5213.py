"""v5.213 / reporter 1.12.0 — the broker's clock is New York + 7 h; the last bar before a break; change B.

WHY (2026-11-21). The reporter's own log on the Windows box: the last "offset detected: +3h" line is
2026-11-01 06:22:48 UTC and the first "CHANGED … now reads +2h" is 06:55:13 UTC — the morning of the US
clock change, a week after Europe's. Reporter 1.5.0–1.11.0 and `candle_audit` both used Europe/Athens, so
in the weeks between the two calendars every bar was stamped one hour late and the audit called it right.

Pinned here:
- the rule itself, on the dates of the log, and on the weeks the old calendar got wrong;
- the reporter's standalone copy of the rule equals the platform's over twenty-five years;
- the calendar is checked against the measured clock EVERY cycle; a change the terminal has not followed
  yet HOLDS candles, a disagreement with no change near STOPS them, a change both agree on is adopted;
- the last bar before a break is sent when its own period is over by the clock, a forming bar never is;
- the three account fields (change B) travel reporter -> heartbeat -> /accounts, null until reported.
"""
from __future__ import annotations

import importlib.util
import sys
import time
import types
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

ROOT = Path(__file__).resolve().parents[1]
REPORTER_PATH = ROOT / "agents" / "mt5_reporter" / "mt5_reporter.py"
U = timezone.utc
H = 3600


def _epoch(*a) -> int:
    return int(datetime(*a, tzinfo=U).timestamp())


class _Tick:
    def __init__(self, t):
        self.time = t


def _stub_requests():
    m = types.ModuleType("requests")

    class RequestException(Exception):
        pass

    class Session:
        def __init__(self):
            self.headers = {}

        def post(self, *a, **k):                     # pragma: no cover
            raise RequestException("no network in tests")

    m.RequestException, m.Session = RequestException, Session
    return m


def _load(monkeypatch, name="_bb_reporter_5213", **env):
    monkeypatch.setenv("BB_CANDLE_SYMBOLS", "XAUUSD,XAGUSD,BTCUSD,ETHUSD")
    for k in ("BB_BROKER_UTC_OFFSET", "BB_BROKER_TZ", "BB_BROKER_TZ_SHIFT_H", "BB_CLOCK_CHANGE_WINDOW_H",
              "BB_LAST_BAR_GRACE_S"):
        monkeypatch.delenv(k, raising=False)
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    m = types.ModuleType("MetaTrader5")
    m.symbol_info_tick = lambda sym: None
    for nm, val in (("TIMEFRAME_M1", 1), ("TIMEFRAME_M5", 5), ("TIMEFRAME_M15", 15), ("TIMEFRAME_M30", 30),
                    ("TIMEFRAME_H1", 60), ("TIMEFRAME_H4", 240), ("TIMEFRAME_D1", 1440)):
        setattr(m, nm, val)
    m.last_error = lambda: (0, "ok")
    m.symbol_select = lambda s, on: True
    monkeypatch.setitem(sys.modules, "MetaTrader5", m)
    if "requests" not in sys.modules:
        monkeypatch.setitem(sys.modules, "requests", _stub_requests())
    spec = importlib.util.spec_from_file_location(name, REPORTER_PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture
def reporter(monkeypatch):
    mod = _load(monkeypatch)
    yield mod
    sys.modules.pop("_bb_reporter_5213", None)


def _ticks(mod, mapping, frozen=()):
    """Stub the terminal's ticks. v1.12.1: a tick is a witness only if it ADVANCES between two reads, so
    every symbol here moves one second per read unless named in `frozen`. Each call starts a new sequence
    (the reporter's memory of earlier reads is cleared), as a fresh process would."""
    calls = {}

    def tick(sym):
        if sym not in mapping:
            return None
        k = calls.get(sym, 0)
        calls[sym] = k + 1
        return _Tick(mapping[sym] + (0 if sym in frozen else k))

    mod.mt5.symbol_info_tick = tick
    mod._LAST_TICKS.clear()
    mod.TICK_RESAMPLE_S = 0


# ── 1. the rule, on the dates of the log ───────────────────────────────

def test_the_week_the_log_proved_is_plus_three_until_the_us_change(reporter):
    """25 October to 1 November 2026: Europe is on winter time, the terminal measured +3h all week."""
    from app.services import broker_clock

    athens = ZoneInfo("Europe/Athens")
    for day in range(26, 32):
        at = datetime(2026, 10, day, 12, tzinfo=U)
        assert broker_clock.offset_s(at) == 3 * H
        assert reporter.calendar_offset_s(at.timestamp()) == 3 * H
        # what versions 1.5.0-1.11.0 asked instead, and got wrong
        assert int(at.astimezone(athens).utcoffset().total_seconds()) == 2 * H
    assert broker_clock.offset_s(datetime(2026, 11, 1, 5, 59, tzinfo=U)) == 3 * H
    assert broker_clock.offset_s(datetime(2026, 11, 1, 6, 55, 13, tzinfo=U)) == 2 * H   # the CHANGED line
    assert reporter.calendar_offset_s(_epoch(2026, 11, 2, 12)) == 2 * H


def test_a_daily_bar_in_the_weeks_between_the_calendars_opens_at_21_utc(reporter):
    """Server midnight is 17:00 New York. In the gap weeks that is 21:00 UTC; the European calendar said 22:00."""
    for y, m, d in ((2026, 10, 27), (2026, 3, 17), (2025, 3, 20), (2024, 10, 30), (2019, 3, 12)):
        utc = reporter.server_epoch_to_utc(_epoch(y, m, d))
        assert datetime.fromtimestamp(utc, tz=U).hour == 21, (y, m, d)
    # and the ordinary seasons are what they always were
    assert datetime.fromtimestamp(reporter.server_epoch_to_utc(_epoch(2026, 6, 15)), tz=U).hour == 21
    assert datetime.fromtimestamp(reporter.server_epoch_to_utc(_epoch(2026, 1, 15)), tz=U).hour == 22
    assert datetime.fromtimestamp(reporter.server_epoch_to_utc(_epoch(2026, 11, 3)), tz=U).hour == 22


def test_the_reporters_copy_of_the_rule_equals_the_platforms(reporter):
    """The reporter is one standalone file on a Windows box; it cannot import the platform. Two copies, one test."""
    from app.services import broker_clock

    assert (reporter.BROKER_REF_TZ_NAME, reporter.BROKER_SHIFT_H) == (broker_clock.REF_TZ_NAME, broker_clock.SHIFT_S // H)
    t, end, n = _epoch(2005, 1, 1), _epoch(2030, 1, 1), 0
    while t < end:
        assert reporter.server_epoch_to_utc(t) == broker_clock.wall_to_utc(t), t
        assert reporter.calendar_offset_s(t) == broker_clock.offset_s(datetime.fromtimestamp(t, tz=U)), t
        t += 5 * H + 1800
        n += 1
    assert n > 35_000


def test_a_broker_truly_on_eastern_european_time_is_one_setting(monkeypatch):
    mod = _load(monkeypatch, "_bb_reporter_5213_ath", BB_BROKER_TZ="Europe/Athens")
    try:
        assert mod.BROKER_SHIFT_H == 0 and mod.BROKER_TZ_NAME == "Europe/Athens"
        assert mod.calendar_offset_s(_epoch(2026, 10, 28, 12)) == 2 * H
        assert datetime.fromtimestamp(mod.server_epoch_to_utc(_epoch(2026, 10, 27)), tz=U).hour == 22
    finally:
        sys.modules.pop("_bb_reporter_5213_ath", None)


def test_the_audit_asks_the_same_rule_and_keeps_its_two_grids():
    from app.services import broker_clock
    from app.services.candle_audit import BROKER_TZ_NAME, expected_residues, is_summer

    assert BROKER_TZ_NAME == broker_clock.NAME
    assert expected_residues("1d") == {"tf": "1d", "period": 86400, "summer": 75600, "winter": 79200}
    assert expected_residues("4h") == {"tf": "4h", "period": 14400, "summer": 3600, "winter": 7200}
    assert broker_clock.season(datetime(2026, 10, 28, 12, tzinfo=U)) == "summer"
    assert broker_clock.season(datetime(2026, 11, 1, 6, 22, 48, tzinfo=U)) is None    # the log's own hour
    assert is_summer(datetime(2026, 11, 1, 9, 0, tzinfo=U)) is False


def test_a_bar_one_hour_late_in_a_gap_week_is_no_longer_called_right(client):
    """THE FAULT THE REPAIR WOULD HAVE MADE PERMANENT. A daily series converted through Europe/Athens puts
    its gap-week bars at 22:00 UTC. The audit used to count those among the winter bars at their expected
    hour; it now files them under the broker's summer, where 22:00 is the wrong hour."""
    from app.database import SessionLocal
    from app.models.trading import Candle
    from app.services.candle_audit import season_check

    sym, athens, ny = "CLK5213", ZoneInfo("Europe/Athens"), ZoneInfo("America/New_York")
    db = SessionLocal()
    try:
        db.query(Candle).filter(Candle.symbol == sym).delete()
        day, late = datetime(2026, 1, 5), 0
        while day < datetime(2026, 11, 20):
            if day.weekday() < 5:
                true_utc = datetime(day.year, day.month, day.day, 17, tzinfo=ny).astimezone(U)
                server_wall = (true_utc + timedelta(seconds=int(true_utc.astimezone(ny).utcoffset().total_seconds()) + 7 * H))
                stored = server_wall.replace(tzinfo=athens).astimezone(U)       # what 1.11.0 wrote
                late += stored != true_utc
                db.add(Candle(symbol=sym, tf="1d", ts=stored, open=1, high=2, low=0.5, close=1.5, volume=1))
            day += timedelta(days=1)
        db.commit()
        assert late == 20, "three weeks in March and one in autumn, five bars each"
        sc = season_check(db, sym, "1d")
        assert sc["summer_residues"].get(79200) == late, sc
        assert sc["winter_residues"] == {79200: sc["winter_residues"][79200]}
    finally:
        db.query(Candle).filter(Candle.symbol == sym).delete()
        db.commit()
        db.close()


# ── 2. the every-cycle check ───────────────────────────────────────────

def test_the_week_of_25_october_would_have_stopped_within_hours(reporter):
    """The replay. The calendar (Athens, then) moved to +2h; the terminal stayed at +3h. Inside the change
    window that is a HOLD; once the window has passed with the two still apart it is a STOP."""
    now = time.time()
    changed_at = {"t": now - 600}                                  # the calendar moved ten minutes ago
    reporter.calendar_offset_s = lambda at=None: (2 * H if (now if at is None else at) >= changed_at["t"] else 3 * H)
    reporter.BROKER_OFFSET_S = 3 * H
    _ticks(reporter, {"BTCUSD": int(now + 3 * H), "ETHUSD": int(now + 3 * H)})
    reporter.verify_broker_offset()
    assert reporter.CANDLE_PUSH_PAUSED == "" and "has not followed yet" in reporter.CANDLE_PUSH_HELD

    pushed = []
    reporter._push_rates = lambda *a, **k: pushed.append(a) or 0
    reporter.PUSH_CANDLES, reporter.CANDLE_SYMBOLS = True, ["BTCUSD"]
    reporter.report_candles("mt5:test")
    assert pushed == [], "held means nothing is stamped on the disputed clock"

    changed_at["t"] = now - reporter.CLOCK_CHANGE_WINDOW_S - 60    # ...and seven hours later still apart
    reporter.verify_broker_offset()
    assert "DISAGREE" in reporter.CANDLE_PUSH_PAUSED and reporter.CANDLE_PUSH_HELD == ""
    reporter.report_candles("mt5:test")
    assert pushed == []


def test_a_change_the_terminal_and_the_calendar_agree_on_is_adopted(reporter, caplog):
    """1 November 2026 as it should have gone: held while the server lagged, then both read +2h, pushes
    resume with no human and no four-day gap."""
    import logging

    now = time.time()
    reporter.calendar_offset_s = lambda at=None: (2 * H if (now if at is None else at) >= now - 1200 else 3 * H)
    reporter.BROKER_OFFSET_S = 3 * H
    _ticks(reporter, {"BTCUSD": int(now + 3 * H), "ETHUSD": int(now + 3 * H)})    # 06:22 — still +3h
    reporter.verify_broker_offset()
    assert reporter.CANDLE_PUSH_HELD and not reporter.CANDLE_PUSH_PAUSED
    _ticks(reporter, {})                                                           # the quiet half hour
    reporter.verify_broker_offset()
    assert "cannot be measured" in reporter.CANDLE_PUSH_HELD and not reporter.CANDLE_PUSH_PAUSED
    _ticks(reporter, {"BTCUSD": int(now + 2 * H), "ETHUSD": int(now + 2 * H)})    # 06:55 — now +2h
    with caplog.at_level(logging.WARNING, logger="mt5_reporter"):
        reporter.verify_broker_offset()
    assert reporter.CANDLE_PUSH_HELD == "" and reporter.CANDLE_PUSH_PAUSED == ""
    assert reporter.BROKER_OFFSET_S == 2 * H
    assert any("MOVED WITH ITS CALENDAR" in r.getMessage() for r in caplog.records)

    pushed = []
    reporter._push_rates = lambda *a, **k: pushed.append(a) or 0
    reporter.PUSH_CANDLES, reporter.CANDLE_SYMBOLS = True, ["BTCUSD"]
    reporter.report_candles("mt5:test")
    assert pushed, "pushes continue once two witnesses agree"


def test_a_pin_the_calendar_has_left_stops_pushes(reporter, monkeypatch):
    monkeypatch.setenv("BB_BROKER_UTC_OFFSET", "3")
    reporter.BROKER_OFFSET_S = 3 * H
    reporter.calendar_offset_s = lambda at=None: 2 * H
    reporter.verify_broker_offset()
    assert "pinned" in reporter.CANDLE_PUSH_PAUSED and "+2h" in reporter.CANDLE_PUSH_PAUSED


def test_the_calendar_is_asked_every_cycle_not_only_at_start():
    src = REPORTER_PATH.read_text()
    body = src.split("def verify_broker_offset()")[1].split("\ndef ")[0]
    assert "calendar_offset_s()" in body and "calendar_change_near()" in body
    assert "verify_broker_offset()      # the clock can move under us" in src


# ── 3. the last bar before a break ─────────────────────────────────────

def _bars(server_times):
    return [{"time": t, "open": 1.0, "high": 2.0, "low": 0.5, "close": 1.5, "tick_volume": 10, "spread": 1}
            for t in server_times]


def _capture(reporter, monkeypatch, rates, now_utc):
    sent, calls = [], []

    def copy(symbol, tf, pos, count):
        calls.append((pos, count))
        return rates[-(pos + count):len(rates) - pos] if pos else rates[-count:]

    monkeypatch.setattr(reporter.mt5, "copy_rates_from_pos", copy, raising=False)
    monkeypatch.setattr(reporter, "post", lambda path, payload: sent.extend(payload["candles"]) or (
        True, 1.0, {"stored": len(payload["candles"])}))
    monkeypatch.setattr(reporter.time, "time", lambda: now_utc)
    return sent, calls


def test_the_last_bar_before_a_break_is_sent_once_its_period_is_over(reporter, monkeypatch):
    """Gold, 18 November 2026 (winter: server = UTC+2). The 15m bars run to the one that opens 21:45 UTC;
    the break starts at 22:00 and no new bar is created. At 22:42 UTC that bar is position 0 and finished."""
    opens_utc = [_epoch(2026, 11, 18, 21, 0) + 900 * i for i in range(4)]            # 21:00 … 21:45 UTC
    rates = _bars([t + 2 * H for t in opens_utc])                                    # as the terminal serves them
    sent, calls = _capture(reporter, monkeypatch, rates, _epoch(2026, 11, 18, 22, 42))
    assert reporter._push_rates("XAUUSD", "15m", 15, 3) == 3
    assert calls == [(0, 4)], "position 0 is read, one bar more than asked"
    assert [c["ts"] for c in sent] == opens_utc[1:], "the newest three, the 21:45 bar among them"


def test_a_forming_bar_is_never_sent(reporter, monkeypatch):
    opens_utc = [_epoch(2026, 11, 18, 14, 0) + 900 * i for i in range(4)]            # … 14:45 UTC, market open
    rates = _bars([t + 2 * H for t in opens_utc])
    sent, _ = _capture(reporter, monkeypatch, rates, _epoch(2026, 11, 18, 14, 52))   # seven minutes into 14:45
    assert reporter._push_rates("XAUUSD", "15m", 15, 3) == 3
    assert [c["ts"] for c in sent] == opens_utc[:3], "position 0 is still forming: left out, as before"


def test_closed_means_the_bars_own_end_plus_grace(reporter):
    opened_server = _epoch(2026, 11, 18, 21, 45) + 2 * H
    end = _epoch(2026, 11, 18, 22, 0)
    assert reporter.LAST_BAR_GRACE_S == 5
    assert reporter.bar_is_closed(opened_server, "15m", now_utc=end + 4) is False
    assert reporter.bar_is_closed(opened_server, "15m", now_utc=end + 5) is True
    assert reporter.bar_is_closed(opened_server, "nope", now_utc=end + 99999) is False


def test_the_week_s_last_bar_goes_out_on_friday_not_on_sunday(reporter, monkeypatch):
    opens_utc = [_epoch(2026, 11, 20, 21, 0) + 900 * i for i in range(4)]            # Friday, … 21:45 UTC
    rates = _bars([t + 2 * H for t in opens_utc])
    sent, _ = _capture(reporter, monkeypatch, rates, _epoch(2026, 11, 21, 9, 0))     # Saturday morning
    reporter._push_rates("XAUUSD", "15m", 15, 3)
    assert sent[-1]["ts"] == opens_utc[-1]


def test_the_25_hour_day_is_not_called_closed_an_hour_early(reporter):
    """Sunday 1 November 2026, server day 00:00 to 24:00, twenty-five real hours (BTC trades through it).
    `opened + 86400` is an hour before its true end; the end is computed in server time, then converted."""
    opened_server = _epoch(2026, 11, 1)                           # server midnight
    opened_utc = reporter.server_epoch_to_utc(opened_server)
    true_end = reporter.server_epoch_to_utc(_epoch(2026, 11, 2))
    assert true_end - opened_utc == 25 * H
    assert reporter.bar_is_closed(opened_server, "1d", now_utc=opened_utc + 24 * H + 600) is False
    assert reporter.bar_is_closed(opened_server, "1d", now_utc=true_end + 5) is True


def test_paused_or_held_pushes_send_no_last_bar_either(reporter, monkeypatch):
    pushed = []
    reporter._push_rates = lambda *a, **k: pushed.append(a) or 0
    reporter.PUSH_CANDLES, reporter.CANDLE_SYMBOLS = True, ["XAUUSD"]
    reporter.CANDLE_PUSH_HELD = "held for the test"
    reporter.report_candles("mt5:test")
    reporter.CANDLE_PUSH_HELD, reporter.CANDLE_PUSH_PAUSED = "", "paused for the test"
    reporter.report_candles("mt5:test")
    assert pushed == []


def test_no_tick_decides_whether_a_bar_is_closed():
    """A tick stops at the start of the break — the moment the answer is needed. That was 2026-08-20."""
    body = REPORTER_PATH.read_text().split("def bar_is_closed(")[1].split("\ndef ")[0]
    assert "symbol_info_tick" not in body and "BROKER_OFFSET_S" not in body
    assert "server_epoch_to_utc(int(server_time) + period)" in body


# ── 4. change B: the account fields ────────────────────────────────────

def test_the_reporter_sends_the_three_fields_and_never_invents_one(reporter, monkeypatch):
    sent = {}
    monkeypatch.setattr(reporter, "post", lambda path, payload: sent.update({path: payload}) or (True, 1.0, {}))
    monkeypatch.setattr(reporter, "CANDLE_SYMBOLS", [])
    full = types.SimpleNamespace(balance=1000.0, equity=990.0, margin_free=900.0, profit=-10.0, server="Demo",
                                 margin=90.0, margin_level=1100.0, trade_mode=0)
    monkeypatch.setattr(reporter.mt5, "account_info", lambda: full, raising=False)
    assert reporter.report_account("52834417") is True
    p = sent["/api/v1/heartbeat/account"]
    assert (p["margin"], p["margin_level"], p["trade_mode"]) == (90.0, 1100.0, 0)
    assert p["free_margin"] == 900.0, "used margin is read, never equity minus free margin"

    bare = types.SimpleNamespace(balance=1.0, equity=1.0, margin_free=1.0, profit=0.0, server="Demo")
    monkeypatch.setattr(reporter.mt5, "account_info", lambda: bare, raising=False)
    reporter.report_account("52834417")
    p = sent["/api/v1/heartbeat/account"]
    assert not {"margin", "margin_level", "trade_mode"} & set(p), "absent on the terminal is absent on the wire"


def test_the_fields_reach_accounts_and_are_null_until_reported(user_client):
    r = user_client.post("/api-access/keys/new", data={"label": "b5213", "permissions": "write"}, follow_redirects=False)
    api = {"Authorization": f"Bearer {r.text.split('data-new-key>')[1].split('<')[0]}"}
    login = user_client.get("/api/v1/accounts", headers=api).json()[0]["login"]
    base = {"account_login": login, "balance": 100.0, "equity": 100.0, "free_margin": 90.0, "floating_pnl": 0.0}

    def row():
        return next(a for a in user_client.get("/api/v1/accounts", headers=api).json() if a["login"] == login)

    from app.database import SessionLocal
    from app.models.trading import MT5Account

    db = SessionLocal()
    try:
        db.query(MT5Account).filter_by(login=login).update(
            {"used_margin": None, "margin_level": None, "trade_mode": None})
        db.commit()
    finally:
        db.close()
    assert user_client.post("/api/v1/heartbeat/account", headers=api, json=base).status_code == 200   # an old reporter
    assert (row()["margin"], row()["margin_level"], row()["trade_mode"]) == (None, None, None)

    r = user_client.post("/api/v1/heartbeat/account", headers=api,
                         json={**base, "margin": 12.5, "margin_level": 800.0, "trade_mode": 0})
    assert r.status_code == 200
    got = row()
    assert (got["margin"], got["margin_level"], got["trade_mode"]) == (12.5, 800.0, 0)
    assert got["trade_mode"] is not None and got["trade_mode"] == 0, "0 is DEMO, a value — never read as missing"

    user_client.post("/api/v1/heartbeat/account", headers=api, json=base)       # an old reporter beside a new one
    assert row()["margin"] == 12.5, "a heartbeat without the fields changes nothing"

    db = SessionLocal()                                                         # leave the shared row as found
    try:
        db.query(MT5Account).filter_by(login=login).update(
            {"used_margin": None, "margin_level": None, "trade_mode": None})
        db.commit()
    finally:
        db.close()


def test_the_migration_is_written_where_the_schema_guard_will_ask_for_it():
    src = (ROOT / "app" / "models" / "trading.py").read_text()
    log = (ROOT / "docs" / "CHANGELOG.md").read_text()
    for col in ("used_margin", "margin_level", "trade_mode"):
        assert f"ALTER TABLE mt5_accounts ADD COLUMN IF NOT EXISTS {col}" in src
        assert f"ALTER TABLE mt5_accounts ADD COLUMN IF NOT EXISTS {col}" in log
