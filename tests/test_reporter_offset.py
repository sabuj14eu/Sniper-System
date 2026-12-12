"""v1.4.0 reporter — broker-offset detection after the 2026-08-20 incident.

The reporter is Windows-only (MetaTrader5), so these tests stub the
terminal and exercise the pure decision logic. The first test replays
the incident exactly: a stale gold tick during the metals rollover
break next to live crypto ticks. The old code answered +2h. Anything
other than +3h or a refusal here means the corruption can happen again.
"""
import importlib.util
import sys
import time
import types
from pathlib import Path

import pytest

# agents/ is not a package — the reporter is copied to the Windows box as
# a standalone file, so it is loaded here the same way: by path.
REPORTER_PATH = (Path(__file__).resolve().parents[1] / "agents"
                 / "mt5_reporter" / "mt5_reporter.py")


class _Tick:
    def __init__(self, t):
        self.time = t


def _stub_requests():
    """The agent's HTTP layer, absent from this venv and irrelevant here:
    these tests exercise the clock decision, not the wire."""
    m = types.ModuleType("requests")

    class RequestException(Exception):
        pass

    class Session:
        def __init__(self):
            self.headers = {}

        def post(self, *a, **k):                     # pragma: no cover
            raise RequestException("no network in tests")

    m.RequestException = RequestException
    m.Session = Session
    return m


def _stub_mt5(ticks: dict):
    m = types.ModuleType("MetaTrader5")
    m.symbol_info_tick = lambda sym: (_Tick(ticks[sym]) if sym in ticks else None)
    for name, val in (("TIMEFRAME_M1", 1), ("TIMEFRAME_M5", 5),
                      ("TIMEFRAME_M15", 15), ("TIMEFRAME_M30", 30),
                      ("TIMEFRAME_H1", 60), ("TIMEFRAME_H4", 240),
                      ("TIMEFRAME_D1", 1440)):
        setattr(m, name, val)
    m.last_error = lambda: (0, "ok")
    return m


@pytest.fixture
def reporter(monkeypatch):
    """Import the agent against a stubbed terminal, with the same symbol
    list the box actually runs."""
    monkeypatch.setenv("BB_CANDLE_SYMBOLS", "XAUUSD,XAGUSD,BTCUSD,ETHUSD")
    monkeypatch.delenv("BB_BROKER_UTC_OFFSET", raising=False)
    monkeypatch.delenv("BB_BROKER_TZ", raising=False)
    monkeypatch.delenv("BB_BROKER_TZ_SHIFT_H", raising=False)
    monkeypatch.setitem(sys.modules, "MetaTrader5", _stub_mt5({}))
    if "requests" not in sys.modules:
        monkeypatch.setitem(sys.modules, "requests", _stub_requests())
    spec = importlib.util.spec_from_file_location("_bb_reporter_under_test",
                                                  REPORTER_PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    yield mod
    sys.modules.pop("_bb_reporter_under_test", None)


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


def test_stale_gold_no_longer_wins_the_vote(reporter):
    """THE INCIDENT. Broker is +3h. Gold's last tick is an hour old
    because metals are in the rollover break; crypto is live. The old
    code asked gold first and returned +2h."""
    now = time.time()
    _ticks(reporter, {
        "XAUUSD": int(now + 3 * 3600 - 3600),   # +3h offset, 1h stale
        "XAGUSD": int(now + 3 * 3600 - 3600),   # same break, same lie
        "BTCUSD": int(now + 3 * 3600),          # 24/7, fresh
        "ETHUSD": int(now + 3 * 3600 - 5),      # 24/7, fresh
    })
    assert reporter.detect_broker_offset() == 3 * 3600


def test_stale_symbol_is_excluded_before_it_can_vote(reporter):
    """The staleness filter is the FIRST line: gold trailing crypto by an
    hour never reaches the ballot, so consensus is clean."""
    now = time.time()
    _ticks(reporter, {
        "BTCUSD": int(now + 3 * 3600),
        "ETHUSD": int(now + 3 * 3600),
        "XAUUSD": int(now + 2 * 3600),   # one hour behind the newest tick
    })
    assert reporter.detect_broker_offset() == 3 * 3600


def test_disagreement_refuses_if_the_staleness_window_is_ever_widened(
        reporter, monkeypatch):
    """The DISAGREE branch is a BACKSTOP, and this test says so honestly.

    At the shipped TICK_STALE_S (120s) it cannot fire: two ticks close
    enough to both be 'fresh' cannot imply offsets an hour apart. It
    exists because that constant is one edit away from being widened —
    so the test widens it and proves the backstop still refuses rather
    than picking a camp. Documenting the dependency between the two
    constants is the point."""
    monkeypatch.setattr(reporter, "TICK_STALE_S", 2 * 3600)
    now = time.time()
    _ticks(reporter, {
        "BTCUSD": int(now + 3 * 3600),
        "ETHUSD": int(now + 3 * 3600),
        "XAUUSD": int(now + 2 * 3600),   # now counted as "fresh"
    })
    with pytest.raises(reporter.OffsetUndetectable) as exc:
        reporter.detect_broker_offset()
    assert "DISAGREE" in str(exc.value)


def test_single_witness_is_not_enough(reporter):
    now = time.time()
    _ticks(reporter, {"BTCUSD": int(now + 3 * 3600)})
    with pytest.raises(reporter.OffsetUndetectable) as exc:
        reporter.detect_broker_offset()
    assert "must agree" in str(exc.value)


def test_closable_markets_alone_cannot_carry_the_vote(reporter):
    """Gold and silver agreeing means nothing at 3am — they can be
    stale together, which is exactly what happened."""
    now = time.time()
    _ticks(reporter, {"XAUUSD": int(now + 2 * 3600),
                      "XAGUSD": int(now + 2 * 3600)})
    with pytest.raises(reporter.OffsetUndetectable) as exc:
        reporter.detect_broker_offset()
    assert "24/7" in str(exc.value)


def test_no_ticks_at_all_refuses(reporter):
    _ticks(reporter, {})
    with pytest.raises(reporter.OffsetUndetectable):
        reporter.detect_broker_offset()


def test_pinned_override_wins_and_is_logged(reporter, monkeypatch):
    """Shyam's stopgap must always work, with no detection at all."""
    monkeypatch.setenv("BB_BROKER_UTC_OFFSET", "3")
    _ticks(reporter, {})            # terminal silent; pin still applies
    assert reporter.detect_broker_offset() == 3 * 3600


def test_refusal_exits_with_instructions_never_zero(reporter):
    """The old fallback was 'Assuming 0' — a guess that stamps every bar
    hours wrong. Now it stops and says how to fix it."""
    _ticks(reporter, {})
    with pytest.raises(SystemExit) as exc:
        reporter.resolve_broker_offset()
    msg = str(exc.value)
    assert "REFUSING TO RUN" in msg and "BB_BROKER_UTC_OFFSET" in msg
    assert "corrupts" in msg


def test_reporter_never_assumes_zero_offset_anywhere():
    """Structural: no code path may fall back to a zero offset."""
    src = REPORTER_PATH.read_text()
    assert "Assuming 0" not in src
    assert "return 0" not in src.split("def detect_broker_offset")[1].split("def ")[0]


def test_a_clock_that_leaves_its_calendar_stops_candle_pushes(reporter):
    """v1.12.0 restates the v1.4.0 rule. The offset is re-checked every
    cycle AGAINST THE CALENDAR (it was compared only with the offset in
    use). A terminal that moves an hour while the calendar says nothing
    changes, with no calendar change anywhere near, is a wrong clock or
    a wrong calendar: pushes STOP."""
    now = time.time()
    reporter.calendar_offset_s = lambda at=None: 3 * 3600     # no change, ever
    live = {"BTCUSD": int(now + 3 * 3600), "ETHUSD": int(now + 3 * 3600)}
    _ticks(reporter, live)
    reporter.BROKER_OFFSET_S = reporter.detect_broker_offset()
    reporter.verify_broker_offset()
    assert reporter.CANDLE_PUSH_PAUSED == "", "a stable clock must not pause"

    # The terminal falls back an hour; both witnesses agree on the NEW
    # offset, and the calendar still says the old one.
    _ticks(reporter, {"BTCUSD": int(now + 2 * 3600),
                      "ETHUSD": int(now + 2 * 3600)})
    reporter.verify_broker_offset()
    assert reporter.CANDLE_PUSH_PAUSED, "a clock off its calendar must halt candle pushes"
    assert "DISAGREE" in reporter.CANDLE_PUSH_PAUSED
    assert "+2h" in reporter.CANDLE_PUSH_PAUSED and "+3h" in reporter.CANDLE_PUSH_PAUSED

    # And the pause is enforced where it matters: nothing is pushed.
    pushed = []
    reporter._push_rates = lambda *a, **k: pushed.append(a) or 0
    reporter.PUSH_CANDLES = True
    reporter.CANDLE_SYMBOLS = ["BTCUSD"]
    reporter.report_candles("mt5:test")
    assert pushed == [], "paused means paused"


def test_failed_revalidation_does_not_halt_a_validated_clock(reporter):
    """A quiet moment with no consensus is not evidence the clock moved.
    The established offset stands; pushes continue."""
    now = time.time()
    reporter.calendar_offset_s = lambda at=None: 3 * 3600
    _ticks(reporter, {"BTCUSD": int(now + 3 * 3600),
                      "ETHUSD": int(now + 3 * 3600)})
    reporter.BROKER_OFFSET_S = reporter.detect_broker_offset()
    _ticks(reporter, {})                      # terminal goes quiet
    reporter.verify_broker_offset()
    assert reporter.CANDLE_PUSH_PAUSED == "" and reporter.CANDLE_PUSH_HELD == ""


def test_pinned_offset_is_never_second_guessed_by_a_tick(reporter, monkeypatch):
    """A human pin outranks detection — including re-validation. (It does
    not outrank the calendar: tests/test_broker_clock_5213.py.)"""
    monkeypatch.setenv("BB_BROKER_UTC_OFFSET", "3")
    reporter.calendar_offset_s = lambda at=None: 3 * 3600
    reporter.BROKER_OFFSET_S = 3 * 3600
    now = time.time()
    _ticks(reporter, {"BTCUSD": int(now + 2 * 3600),
                      "ETHUSD": int(now + 2 * 3600)})
    reporter.verify_broker_offset()
    assert reporter.CANDLE_PUSH_PAUSED == ""


# ── v1.5.0 PER-BAR CONVERSION ──────────────────────────────────────────
# The scalar is gone. These tests are the ones that would have prevented
# a database of tidy, self-consistent, half-wrong candles.

def test_winter_and_summer_bars_convert_by_different_amounts(reporter):
    """THE FIX, stated as arithmetic. A broker daily bar opens at server
    00:00. In summer that is 21:00 UTC the previous day; in winter it is
    22:00. One subtraction cannot produce both — which is exactly why
    every deep backfill so far is an hour wrong for half the year."""
    from datetime import datetime, timezone

    def server_midnight(y, m, d):
        # MT5 hands back a value whose UTC rendering is the wall clock.
        return int(datetime(y, m, d, tzinfo=timezone.utc).timestamp())

    summer = reporter.server_epoch_to_utc(server_midnight(2026, 6, 15))
    winter = reporter.server_epoch_to_utc(server_midnight(2026, 1, 15))
    assert datetime.fromtimestamp(summer, tz=timezone.utc).hour == 21
    assert datetime.fromtimestamp(winter, tz=timezone.utc).hour == 22
    # And the two conversions genuinely differ by the DST hour.
    assert (server_midnight(2026, 6, 15) - summer) == 3 * 3600
    assert (server_midnight(2026, 1, 15) - winter) == 2 * 3600


def test_conversion_is_not_a_scalar_anywhere_in_the_push_path():
    """Structural: no candle timestamp may be built by subtracting the
    offset. That line is what put two decades of half-wrong bars in the
    table, and a future edit must not quietly restore it."""
    src = REPORTER_PATH.read_text()
    assert 'int(r["time"]) - BROKER_OFFSET_S' not in src
    assert '"ts": server_epoch_to_utc(r["time"])' in src


def test_wrong_timezone_is_refused_not_silently_applied(reporter):
    """If the configured calendar disagrees with the measured clock,
    every converted bar would be wrong by the difference — so refuse."""
    reporter.validate_broker_tz(_expected_offset(reporter))   # agrees: no raise
    with pytest.raises(SystemExit) as exc:
        reporter.validate_broker_tz(_expected_offset(reporter) + 3600)
    msg = str(exc.value)
    assert "REFUSING TO RUN" in msg and "BB_BROKER_TZ" in msg
    assert "America/New_York" in msg


def _expected_offset(reporter) -> int:
    return reporter.calendar_offset_s()


# ── v1.6.0: transient HTTP errors are retried like timeouts ────────────

def test_a_502_is_retried_not_discarded(reporter, monkeypatch):
    """OBSERVED 2026-08-21 17:13. A deploy restarted the app container
    mid-backfill; nginx answered 502 for ~15 seconds and the reporter
    dropped every batch instantly — 30,750 bars of a 60,000-bar run
    lost. Timeouts were already retried; a gateway error is just as
    transient and must be too."""
    calls = []

    class _Resp:
        def __init__(self, code):
            self.status_code = code
            self.text = "boom"

        def json(self):
            return {"ok": True, "stored": 7}

    class _Session:
        headers = {}

        def post(self, *a, **k):
            calls.append(1)
            return _Resp(502 if len(calls) < 3 else 200)

    monkeypatch.setattr(reporter, "session_http", _Session())
    monkeypatch.setattr(reporter.time, "sleep", lambda *_: None)

    ok, _ms, body = reporter.post("/api/v1/heartbeat/candles", {})
    assert ok is True and body["stored"] == 7
    assert len(calls) == 3, "two 502s should be retried, the third succeeds"


def test_a_401_is_not_retried(reporter, monkeypatch):
    """A bad key will be just as bad the second time — retrying a 4xx
    only delays an honest failure."""
    calls = []

    class _Resp:
        status_code = 401
        text = "Bad key"

    class _Session:
        headers = {}

        def post(self, *a, **k):
            calls.append(1)
            return _Resp()

    monkeypatch.setattr(reporter, "session_http", _Session())
    monkeypatch.setattr(reporter.time, "sleep", lambda *_: None)

    ok, _ms, body = reporter.post("/api/v1/heartbeat/candles", {})
    assert ok is False and body == {}
    assert len(calls) == 1, "a 4xx must fail immediately"


# ── v1.12.1: A TICK IS A WITNESS ONLY IF IT ADVANCES ───────────────────
# Friday 2026-11-20, 22:40:21 UTC, the V18 reporter's own log: "+1h (agreed
# by BTCUSD, ETHUSD, XRPUSD)", then "broker offset CHANGED … was +2h, now
# reads +1h … Candle pushes are STOPPED" — for seventeen hours. Nothing had
# changed. Every market, crypto included, had stopped ticking at the weekly
# close; an hour later three equally old ticks agreed on an hour less.

def test_ticks_that_all_stopped_together_are_not_a_measurement(reporter):
    now = time.time()
    hour_old = int(now + 2 * 3600 - 3600)               # the truth is +2h; the ticks are an hour old
    frozen = {"BTCUSD": hour_old, "ETHUSD": hour_old, "XRPUSD": hour_old}
    _ticks(reporter, frozen, frozen=tuple(frozen))
    with pytest.raises(reporter.OffsetUndetectable) as exc:
        reporter.detect_broker_offset()
    assert "advanced between two reads" in str(exc.value)

    # …and in a running process it is "cannot measure", never "the clock moved"
    reporter.BROKER_OFFSET_S = 2 * 3600
    reporter.calendar_offset_s = lambda at=None: 2 * 3600
    _ticks(reporter, frozen, frozen=tuple(frozen))
    reporter.verify_broker_offset()
    reporter.verify_broker_offset()
    assert reporter.CANDLE_PUSH_PAUSED == "" and reporter.CANDLE_PUSH_HELD == ""


def test_a_symbol_that_answers_but_does_not_move_is_not_a_witness(reporter):
    now = time.time()
    t = int(now + 2 * 3600)
    _ticks(reporter, {"BTCUSD": t, "ETHUSD": t}, frozen=("ETHUSD",))
    with pytest.raises(reporter.OffsetUndetectable) as exc:
        reporter.detect_broker_offset()
    assert "only 1 symbol" in str(exc.value), "one moving symbol is one witness; the still one adds nothing"
    _ticks(reporter, {"BTCUSD": t, "ETHUSD": t, "XRPUSD": t}, frozen=("XRPUSD",))
    assert reporter.detect_broker_offset() == 2 * 3600


def test_the_first_read_after_the_server_clock_steps_back_waits_one_read(reporter):
    """The server's tick times jump back an hour at the autumn change. Against the previous read nothing
    "advanced", so that one read cannot measure; the next one can."""
    now = time.time()
    _ticks(reporter, {"BTCUSD": int(now + 3 * 3600), "ETHUSD": int(now + 3 * 3600)})
    assert reporter.detect_broker_offset() == 3 * 3600
    calls = {}

    def tick(sym):                                       # same process, memory kept: the clock steps back
        k = calls.get(sym, 0)
        calls[sym] = k + 1
        return _Tick(int(now + 2 * 3600) + k)

    reporter.mt5.symbol_info_tick = tick
    with pytest.raises(reporter.OffsetUndetectable):
        reporter.detect_broker_offset()
    assert reporter.detect_broker_offset() == 2 * 3600


def test_no_read_trusts_a_tick_only_for_its_age_among_the_others():
    src = REPORTER_PATH.read_text()
    body = src.split("def detect_broker_offset")[1].split("\ndef ")[0]
    assert "if sym not in moving:" in body and "_LAST_TICKS.update(ticks)" in body

