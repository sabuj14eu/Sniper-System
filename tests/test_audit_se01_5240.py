"""v5.240 — audit SE-01: a READY plan must not survive its own stop.

Before: `planner.build_plan` showed an approved signal READY for 12 h and
never looked at price again (a stop that had traded stayed "the only
executable plan"), re-derived LIMIT/STOP from the newest close on every
render, and so `live_opps._through` could never fire for the production
plan. After: the stop is checked against every stored CLOSED 15m bar since
the plan was made (INVALIDATED with the bar, or WAIT/UNKNOWN when the bars
are not all there), and the order type is the one the plan was born with.
The round recorder (`ai_analyst.bot_snapshot`) is deliberately NOT moved.

THE CLOCK OF THIS FILE (2 Jan 2027, his word: "fix the two Saturday tests"). Until then the file made its bars at the
REAL clock, and the two tests of (d) failed on every Saturday (UTC) and on no other day: found 19 Dec 2026, seen again
2 Jan 2027. The cause is not the tests' subject but their stage: `plan_validity.stop_check` judges a hole by
`terminal_v18._gap_ok`, which reads a gap that begins on a Saturday as "the weekend" — and on a Saturday the metals
market IS closed, so bars around a hole at that hour cannot exist on the box at all. The stage was impossible on one
day of the week. Now every clock on the plan's path says one Wednesday, so the file reads the same on every day.
No assertion of (a) to (d) was changed. What the weekend rule does on a Saturday, and with a hole that begins before
the Friday close, is pinned at the end of the file as it IS today (`test_KNOWN_GAP_...`), not as it should be.
"""
from datetime import datetime, timedelta, timezone

from app.models.user import utcnow
from app.services.precision import px

SYM = "GOLD"
ENTRY, SL, TP1 = 4095.0, 4080.0, 4125.0     # BUY LIMIT under a market at 4100
STEP = timedelta(minutes=15)


import pytest


@pytest.fixture(scope="module", autouse=True)
def _leave_no_trace(client):
    """After this file: its GOLD candles, its SE01 signals, their events and its decision records are gone, so the
    tests that run after it see the database the suite had before. And no module still holds this file's clock."""
    yield
    assert not _holders(_fixed_now), "a module kept the fixed clock of this file: every later test would read a Wednesday"
    from app.database import SessionLocal
    from app.models.trading import Candle, DecisionRecord, Signal, SignalEvent

    db = SessionLocal()
    try:
        ids = [i for (i,) in db.query(Signal.id).filter(Signal.signal_id.like("SE01-%")).all()]
        if ids:
            db.query(SignalEvent).filter(SignalEvent.signal_id.in_(ids)).delete(synchronize_session=False)
            db.query(Signal).filter(Signal.id.in_(ids)).delete(synchronize_session=False)
        db.query(DecisionRecord).filter(DecisionRecord.symbol == SYM).delete(synchronize_session=False)
        db.query(Candle).filter(Candle.symbol == SYM).delete()
        db.commit()
    finally:
        db.close()


WEDNESDAY = datetime(2026, 12, 16, 10, 7, 30, tzinfo=timezone.utc)     # the market open, far from any break
SATURDAY = datetime(2026, 12, 19, 10, 7, 30, tzinfo=timezone.utc)
_NOW = {"t": WEDNESDAY}


def _fixed_now():
    return _NOW["t"]


def _holders(clock) -> list:
    """The loaded modules of the app (and this file) whose `utcnow` is `clock`."""
    import sys

    return [m for name, m in list(sys.modules.items()) if (name.startswith("app.") or name == __name__) and getattr(m, "utcnow", None) is clock]


@pytest.fixture(autouse=True)
def _one_clock(client, monkeypatch):
    """Every clock the plan's path reads says `_NOW["t"]`: `utcnow` wherever a loaded module of the app (or this file)
    holds it, and `datetime.now` inside `market_time`. A test moves the day with `monkeypatch.setitem(_NOW, "t", ...)`.
    AFTER the test the clock is taken back from EVERY module that holds it — also from one that was imported for the
    first time during the test and so took the fixed clock as its own (that left eight later tests of the suite on a
    Wednesday of December when this fixture was first written)."""
    from app.models import user as users
    from app.services import market_time

    real = users.utcnow
    held = _holders(real)
    assert len(held) >= 4, "the planner, the scanner, the model and this file hold the clock"
    for m in held:
        m.utcnow = _fixed_now

    class Fixed(datetime):
        @classmethod
        def now(cls, tz=None):
            return _NOW["t"] if tz is not None else _NOW["t"].replace(tzinfo=None)

    monkeypatch.setattr(market_time, "datetime", Fixed)
    monkeypatch.setitem(_NOW, "t", WEDNESDAY)
    yield
    for m in _holders(_fixed_now):
        m.utcnow = real


def _db():
    from app.database import SessionLocal
    return SessionLocal()


def _grid(now):
    return now.replace(minute=now.minute - now.minute % 15, second=0, microsecond=0)


def _setup(db, age_h=3.0, direction="BUY", entry=ENTRY, sl=SL, tp1=TP1, n=80):
    """A clean stage: flat closed 15m bars at 4100 (±3) up to the newest
    closed slot, and ONE approved signal made `age_h` hours ago."""
    from app.models.trading import (BrainArtifact, Candle, DecisionRecord,
                                    Signal, SignalEvent)

    # ONLY this symbol's rows: emptying the shared tables broke unrelated tests later in the suite (and sqlite
    # hands a deleted signal's row id out again). The module's own rows are removed again by `_leave_no_trace`.
    ids = [i for (i,) in db.query(Signal.id).filter(Signal.symbol == SYM).all()]
    if ids:
        db.query(SignalEvent).filter(SignalEvent.signal_id.in_(ids)).delete(synchronize_session=False)
        db.query(Signal).filter(Signal.id.in_(ids)).delete(synchronize_session=False)
    db.query(DecisionRecord).filter(DecisionRecord.symbol == SYM).delete(synchronize_session=False)
    db.query(Candle).filter(Candle.symbol == SYM).delete()
    newest = _grid(utcnow()) - STEP
    for i in range(n):
        db.add(Candle(symbol=SYM, tf="15m", ts=newest - STEP * i,
                      open=4100.0, high=4103.0, low=4097.0, close=4100.0, volume=100))
    sig = Signal(signal_id=f"SE01-{utcnow().timestamp()}", system="v18", symbol=SYM, tf="15m",
                 direction=direction, entry=entry, sl=sl, tp1=tp1, grade="A",
                 status="approved", created_at=utcnow() - timedelta(hours=age_h))
    db.add(sig)
    db.commit()
    return sig


def _bar(db, back: int):
    """The closed bar `back` slots before the newest closed one."""
    from app.models.trading import Candle

    ts = (_grid(utcnow()) - STEP * (back + 1)).replace(tzinfo=None)
    rows = db.query(Candle).filter(Candle.symbol == SYM, Candle.tf == "15m").all()
    return next(c for c in rows if c.ts.replace(tzinfo=None) == ts)


def _plan(db, user_id=None):
    from app.routers.planner import build_plan
    return build_plan(db, SYM, utcnow(), user_id=user_id)


def _move_price_below_entry(db):
    """The newest closed bar closes at 4090: under the entry, above the stop."""
    b = _bar(db, 0)
    b.open, b.high, b.low, b.close = 4096.0, 4097.0, 4088.0, 4090.0
    db.commit()


# ------------------------------------------------------------------ (b)
def test_b_untouched_stop_stays_ready(client):
    db = _db()
    _setup(db)
    p = _plan(db)
    assert p["status"] == "READY" and p["order_type"] == "BUY LIMIT"
    assert p["entry"] == ENTRY and p["sl"] == SL and p["tp1"] == TP1
    assert p["validity"]["state"] == "INTACT" and p["validity"]["bars"] >= 12
    gate = next(g for g in p["gates"] if g["gate"] == "STOP_INTACT")
    assert gate["ok"] and not gate["first_block"]
    db.close()


# ------------------------------------------------------------------ (a)
def test_a_wicked_stop_is_invalidated_with_the_bar(client):
    db = _db()
    _setup(db)
    b = _bar(db, 4)                     # one hour ago, two hours after the plan
    b.low = 4078.0                      # a WICK through the stop; the close stays 4100
    db.commit()
    p = _plan(db)
    assert p["status"] == "INVALIDATED" and p["color"] == "red"
    assert "entry" not in p and "order_type" not in p and "rr1" not in p      # no levels to act on
    bar_txt = b.ts.strftime("%Y-%m-%d %H:%M")
    assert f"stop {px(SL, SYM)} was touched by the closed 15m bar of {bar_txt} UTC" in p["reason"]
    assert px(4078.0, SYM) in p["reason"]
    assert p["validity"]["bar_ts"].replace(tzinfo=None) == b.ts.replace(tzinfo=None)
    gate = next(g for g in p["gates"] if g["gate"] == "STOP_INTACT")
    assert not gate["ok"] and gate["first_block"]
    # a SELL is read on the other side: high ≥ stop
    _setup(db, direction="SELL", entry=4105.0, sl=4120.0, tp1=4075.0)
    p = _plan(db)
    assert p["status"] == "READY" and p["order_type"] == "SELL LIMIT"
    _bar(db, 2).high = 4120.0
    db.commit()
    assert _plan(db)["status"] == "INVALIDATED"
    db.close()


def test_a_bar_before_the_plan_does_not_count(client):
    """Only bars SINCE the plan was made: a touch four hours ago says
    nothing about a plan made three hours ago."""
    db = _db()
    _setup(db)
    _bar(db, 16).low = 4070.0           # 4 h 15 m ago — before the plan
    db.commit()
    assert _plan(db)["status"] == "READY"
    db.close()


# ------------------------------------------------------------------ (c)
def test_c_order_type_is_decided_once(client):
    """The old code: last 4100 → BUY LIMIT, last 4090 → BUY STOP for the
    same plan. Now the type is the plan's birth type on every render."""
    db = _db()
    _setup(db)
    first = _plan(db)
    assert first["order_type"] == "BUY LIMIT"
    _move_price_below_entry(db)
    second = _plan(db)
    assert second["snap"]["last_close"] == 4090.0 != first["snap"]["last_close"]
    assert second["status"] == "READY" and second["order_type"] == "BUY LIMIT"
    # what the old derivation said is still what the recorder stores
    assert second["_as_recorded"]["order_type"] == "BUY STOP"
    db.close()


def test_c_traded_through_guard_can_fire_now(client):
    """live_opps._through compared the newest close with an order type
    derived from that same close — always False for the production plan.
    With the birth type it fires: the entry has traded, the row leaves
    the board with the reason, and the setup keeps ONE Telegram key."""
    from app.services import live_opps as lo
    from app.services.decision_snapshot import build_decision_snapshot

    db = _db()
    _setup(db)
    s, why = lo.pine_setup(build_decision_snapshot(db, SYM))
    assert s is not None and why is None
    assert s["key"] == f"{SYM}|PINE|BUY LIMIT|{px(ENTRY, SYM)}"
    _move_price_below_entry(db)
    ds = build_decision_snapshot(db, SYM)
    assert ds["decision"]["status"] == "READY" and ds["decision"]["order_type"] == "BUY LIMIT"
    s, why = lo.pine_setup(ds)
    assert s is None and "traded through the BUY LIMIT level" in why
    db.close()


# ------------------------------------------------------------------ (d)
def test_d_missing_candles_are_not_ready(client):
    from app.models.trading import Candle

    db = _db()
    _setup(db)
    newest = (_grid(utcnow()) - STEP).replace(tzinfo=None)
    for c in db.query(Candle).filter(Candle.symbol == SYM, Candle.tf == "15m").all():
        ts = c.ts.replace(tzinfo=None)
        # keep the newest two bars (the DATA gate stays green) and everything before the plan
        if newest - timedelta(hours=3, minutes=30) < ts < newest - STEP:
            db.delete(c)
    db.commit()
    p = _plan(db)
    assert p["snap"]["candle_fresh"]                       # the feed itself is live
    assert p["status"] == "WAIT" and p["color"] == "yellow" and "entry" not in p
    assert "stop state UNKNOWN" in p["reason"] and "no closed 15m bar is stored for" in p["reason"]
    assert "not shown READY on missing candles" in p["reason"]
    assert p["validity"]["state"] == "UNKNOWN"
    # a touch that IS stored outranks the hole: positive evidence stays evidence
    _bar(db, 0).low = 4079.0
    db.commit()
    assert _plan(db)["status"] == "INVALIDATED"
    db.close()


def test_d_no_candles_at_all_in_the_window(client):
    """A caller handing in a snapshot that calls the feed fresh cannot
    keep READY alive when no bar of the plan's window is stored."""
    from app.models.trading import Candle
    from app.routers.planner import build_plan
    from app.services import scanner

    db = _db()
    _setup(db)
    snap = scanner.build_snapshot(db, SYM, "15m")
    assert snap["candle_fresh"]
    db.query(Candle).filter(Candle.symbol == SYM).delete()
    db.commit()
    p = build_plan(db, SYM, utcnow(), snap=snap)
    assert p["status"] == "WAIT" and "stop state UNKNOWN" in p["reason"]
    assert "(0 stored since the plan was made)" in p["reason"]
    db.close()


def test_plan_younger_than_one_bar_is_ready(client):
    """No bar can have closed yet — that is not missing data."""
    db = _db()
    _setup(db, age_h=0.0)
    p = _plan(db)
    assert p["status"] == "READY" and p["order_type"] == "BUY LIMIT"
    assert p["validity"]["detail"] == "no 15m bar has closed since the plan was made"
    db.close()


# ------------------------------------------------------------ boundary
def test_the_round_recorder_is_not_moved(client):
    """BOUNDARY: DecisionRecord.bot_call is recorded evidence. The display
    fix must not change what it stores — status, levels and the order
    type exactly as before this release."""
    from app.services.ai_analyst import bot_snapshot
    from app.services.decision_snapshot import build_decision_snapshot

    db = _db()
    _setup(db)
    _bar(db, 4).low = 4078.0
    db.commit()
    ds = build_decision_snapshot(db, SYM)
    assert ds["decision"]["status"] == "INVALIDATED" and ds["decision"]["entry"] is None
    bot = bot_snapshot(db, SYM, ds=ds)
    assert bot["status"] == "READY" and bot["direction"] == "BUY" and bot["order_type"] == "BUY LIMIT"
    assert (bot["entry"], bot["sl"], bot["tp1"]) == (ENTRY, SL, TP1) and bot["rr1"] == 2.0
    assert bot["reason"].startswith("confirmed brain plan (v18)")
    db.close()


# ------------------------------------------------------------------ (e)
def _row(page: str) -> str:
    """GOLD's row of the planner's 'Session plans' table."""
    return page.split("Session plans")[-1].split(f'<td class="font-bold">{SYM}</td>')[1].split("</tr>")[0]


def test_e_the_pages_and_the_telegram_board(user_client, client):
    from app.services import live_opps as lo
    from tests.conftest import page_content

    db = _db()
    _setup(db)
    row = _row(page_content(user_client.get("/planner").text))
    assert "🟢 READY" in row and "BUY LIMIT" in row and px(ENTRY, SYM) in row

    b = _bar(db, 4)
    b.low = 4078.0
    db.commit()
    touched = (f"stop {px(SL, SYM)} was touched by the closed 15m bar of "
               f"{b.ts.strftime('%Y-%m-%d %H:%M')} UTC")
    page = page_content(user_client.get("/planner").text)
    row = _row(page)
    assert "🔴 INVALIDATED" in row and "READY" not in row and "BUY LIMIT" not in row
    assert touched in row and "wait for a fresh brain plan" in row
    assert f'<td class="font-mono">{px(ENTRY, SYM)}</td>' not in row          # no Entry cell to copy
    assert "🟢 READY" not in page                                             # nowhere on the page

    for url in ("/ai-trading", "/session", "/three-lane", "/live", "/funnel"):
        r = user_client.get(url)
        assert r.status_code == 200, url
    lanes = page_content(user_client.get("/three-lane").text)
    assert "STOP_INTACT" in lanes and "INVALIDATED" in lanes                  # the gate that stopped it
    assert touched in lanes                                                   # the planner's own reason
    journal = page_content(user_client.get("/live/journal").text)
    assert touched in journal and "INVALIDATED: stop" in journal

    # the board the sweeper sends Telegram from: no production row, the reason quoted
    board = lo.build_board(db, symbols=[SYM])
    assert not [s for s in board["setups"] if s["source"] == "PINE"]
    why = next(i["why"] for i in board["invalid"] if i["source"] == "PINE")
    assert why.startswith("INVALIDATED: stop") and touched in why
    db.close()


# ------------------------------------------------------------------ the weekend rule, as it IS
def test_the_clock_of_this_file_is_a_weekday_whatever_the_real_day(client):
    from app.routers import planner
    from app.services import market_time, scanner

    assert utcnow() == WEDNESDAY == planner.utcnow() == scanner.utcnow() and WEDNESDAY.weekday() == 2
    assert market_time.market_reference_time(SYM) == WEDNESDAY, "the market clock runs: the market is open"


def test_KNOWN_GAP_the_weekend_rule_as_it_is_today(client, monkeypatch):
    """NOT a wish: the behaviour of today, pinned (docs/OPEN_ITEMS.md, OPEN 5 of 19 Dec 2026; audit-area code, the
    owner's word first). A red test here means the rule moved: a finding for the owner, not a number to update.
      1. The stage of (d) on a Saturday: the hole is read as "the weekend" and the plan stays READY. This is why the two
         tests of (d) failed on every Saturday while the file read the real clock.
      2. The rule itself, asked directly (`terminal_v18._gap_ok`, which `plan_validity.stop_check` uses): a gap longer
         than 2 hours is excused when it is at most 3 days AND (it begins on a Saturday OR it is at least 24 hours
         long and a Saturday lies a whole number of days after its first bar). So, as run on 2 Jan 2027:
           - a hole that begins on a Saturday is excused, whatever the symbol (also one that trades on the weekend);
           - bars that stop on Friday 19:00, three hours before the weekly close, read as a HOLE for 24 hours and as
             "the weekend" from Saturday 19:00 until the next bar comes;
           - a COMPLETE Friday (last bar 21:45) also reads as a hole on Saturday until 21:45."""
    from app.models.trading import Candle
    from app.services.terminal_v18 import _gap_ok

    monkeypatch.setitem(_NOW, "t", SATURDAY)
    db = _db()
    _setup(db)
    newest = (_grid(utcnow()) - STEP).replace(tzinfo=None)
    for c in db.query(Candle).filter(Candle.symbol == SYM, Candle.tf == "15m").all():
        if newest - timedelta(hours=3, minutes=30) < c.ts.replace(tzinfo=None) < newest - STEP:
            db.delete(c)
    db.commit()
    p = _plan(db)
    assert p["status"] == "READY" and p["validity"]["state"] == "INTACT", "1: a three-hour hole, excused because it begins on a Saturday"
    db.close()

    def at(day, h, m=0):                                                 # December 2026: the 16th a Wednesday, the 19th a Saturday
        return int(datetime(2026, 12, day, h, m, tzinfo=timezone.utc).timestamp())

    asked = [("Sat 06:00 to Sat 09:45", at(19, 6), at(19, 9, 45), True),
             ("Wed 06:00 to Wed 09:45", at(16, 6), at(16, 9, 45), False),
             ("Fri 19:00 to Sat 09:45", at(18, 19), at(19, 9, 45), False),
             ("Fri 19:00 to Sat 19:00", at(18, 19), at(19, 19), True),
             ("Fri 19:00 to Mon 08:00", at(18, 19), at(21, 8), True),
             ("Fri 21:45 to Sat 09:45", at(18, 21, 45), at(19, 9, 45), False),
             ("Fri 21:45 to Sun 22:00", at(18, 21, 45), at(20, 22), True),
             ("Thu 12:00 to Sat 09:45", at(17, 12), at(19, 9, 45), False)]
    got = [(name, _gap_ok(a, b, 900)) for name, a, b, _ in asked]
    assert got == [(name, want) for name, _, _, want in asked], "2: True = excused as a market break, False = a hole"
