"""v5.225 — the candle report: it must show the last bar of every instrument, and it must catch a series an hour off.

Why this file exists. Shyam, 2026-11-24: verify live candle updates, timestamps and time zones, M1 / M5 / M15 /
H1 / H4, history, no stale / duplicated / missing candles, the source and its delay, market closures — and show the
actual last-candle timestamp and age for each instrument. `scripts.candle_report` is run on production for that.
This file builds two instruments from ONE minute-by-minute price path (so every timeframe is the same market),
runs the report, then breaks the data in the ways that have really happened here — an hour's shift in older bars,
a hole, a copied bar, a bar in the future, a stopped feed — and requires each to be named.
"""
import re
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import event, insert

from app.database import SessionLocal, engine
from app.models.trading import Candle
from app.services import broker_clock, feed_clock

CRYPTO, METAL = "BTCRPT", "RPTGOLD"            # the first trades 24/7 by its prefix; the second closes for the weekend
DAYS = 36
STEP = {"5m": 5, "15m": 15, "1h": 60, "4h": 240}


def _open(symbol, t):
    if symbol == CRYPTO:
        return True
    wd, h = t.weekday(), t.hour                  # the global week: closed Fri 22:00 → Sun 22:00 UTC
    return not ((wd == 4 and h >= 22) or wd == 5 or (wd == 6 and h < 22))


def _build(now):
    """One 1m path per instrument, and every other timeframe aggregated from it on the grid a correct feed uses
    (4h on the broker's own clock, so both seasons sit where they should)."""
    rows = []
    end = now.replace(second=0, microsecond=0) - timedelta(minutes=1)        # the newest CLOSED minute
    start = end - timedelta(days=DAYS)
    for symbol in (CRYPTO, METAL):
        minute, t, k = [], start, 0
        base = 60000.0 if symbol == CRYPTO else 4100.0
        while t <= end:
            if _open(symbol, t):
                o = base + (k * 7919 % 1000) / 10
                c = base + ((k + 1) * 7919 % 1000) / 10
                minute.append((t, o, max(o, c) + 0.5, min(o, c) - 0.5, c))
                k += 1
            t += timedelta(minutes=1)
        rows += [dict(symbol=symbol, tf="1m", ts=m[0], open=m[1], high=m[2], low=m[3], close=m[4], volume=float(i % 9 + 1),
                      source="mt5-reporter-52834417") for i, m in enumerate(minute)]
        for tf, step in STEP.items():
            buckets = {}
            for m in minute:
                ep = int(m[0].timestamp())
                if tf == "4h":
                    off = broker_clock.offset_s(m[0])
                    key = (ep + off) // 14400 * 14400 - off
                else:
                    key = ep // (step * 60) * (step * 60)
                buckets.setdefault(key, []).append(m)
            for key, ms in buckets.items():
                ts = datetime.fromtimestamp(key, timezone.utc)
                if ts + timedelta(minutes=step) > end + timedelta(minutes=1):
                    continue                                                 # closed bars only
                rows.append(dict(symbol=symbol, tf=tf, ts=ts, open=ms[0][1], high=max(x[2] for x in ms),
                                 low=min(x[3] for x in ms), close=ms[-1][4], volume=float(len(ms)), source="mt5-reporter-52834417"))
    return rows


@pytest.fixture(scope="module")
def market(client):
    now = datetime.now(timezone.utc)
    db = SessionLocal()
    db.query(Candle).filter(Candle.symbol.in_((CRYPTO, METAL))).delete(synchronize_session=False)
    db.commit()
    rows = _build(now)
    with engine.begin() as conn:
        for i in range(0, len(rows), 5000):
            conn.execute(insert(Candle), rows[i:i + 5000])
    feed_clock.forget()
    yield now
    db.query(Candle).filter(Candle.symbol.in_((CRYPTO, METAL))).delete(synchronize_session=False)
    db.commit()
    db.close()
    feed_clock.forget()


def _run(capsys, *argv):
    from scripts import candle_report as cr

    cr.RESULTS.clear()
    cr.FAILS.clear()
    feed_clock.forget()
    code = cr.main(["--symbols", f"{CRYPTO},{METAL}", *argv])
    return code, capsys.readouterr().out, list(cr.FAILS)


def test_a_correct_feed_reads_clean_and_every_series_shows_its_last_bar(market, capsys):
    seen = []

    def spy(conn, cursor, statement, parameters, context, executemany):
        seen.append(" ".join(statement.split()).upper())

    event.listen(engine, "before_cursor_execute", spy)
    try:
        code, out, fails = _run(capsys)
    finally:
        event.remove(engine, "before_cursor_execute", spy)
    assert [s for s in seen if not s.startswith(("SELECT", "PRAGMA", "BEGIN", "ROLLBACK"))] == []      # it only reads
    assert fails == [] and code == 0, fails
    # section 1: one line per instrument and timeframe, with the actual stamp, the close, the age and the verdict
    for symbol in (CRYPTO, METAL):
        for tf in ("1m", "5m", "15m", "1h", "4h"):
            line = next(ln for ln in out.splitlines() if re.match(rf"\s+{symbol}\s+{tf}\s", ln))
            assert re.search(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}\s+\d{2}:\d{2}\s+\S+ (min|h|d) ago\s+(ON SCHEDULE|DELAYED|STALE)", line), line
            assert "mt5-reporter-52834417" in line and re.search(r"\d{4}-\d{2}-\d{2}\s+mt5", line)
    crypto_1m = next(ln for ln in out.splitlines() if re.match(rf"\s+{CRYPTO}\s+1m\s", ln))
    assert "ON SCHEDULE" in crypto_1m
    for needle in ("no bar opens later than the server's clock allows",
                   "sits on its timeframe's minute grid",
                   "agree on open, high, low and close",
                   "no timestamp is stored twice",
                   "no bar is stored a second time one hour later",
                   "instruments that close for the weekend hold no bars inside it",
                   "instruments that trade 24/7 kept printing through it",
                   "each comes back oldest-first, no stamp twice, no forming bar"):
        assert re.search(r"PASS\s+.*" + re.escape(needle), out), needle
    assert re.search(r"PASS\s+isolated holes of 3\+ bars .*: 0", out)
    assert re.search(r"PASS\s+shared silences .*: 0 in the window read", out)
    assert re.search(r"PASS\s+daily breaks the learned clock has not caught up with .*: none", out)
    assert re.search(rf"{METAL}: last bar Fri 21:\d\d · first bar Sun 22:\d\d", out)      # the closure, as the bars show it
    assert "NOT TESTED the clock against the feeds" in out          # one 24/7 instrument here: two are needed, and it says so
    assert "RESULT — PASS" in out


def test_older_bars_an_hour_off_are_caught_by_the_other_timeframes(market, capsys):
    """The fault this platform has really had: history written under a wrong clock. Shift the 1h series of one
    instrument by +1h for everything older than five days — every stamp still sits on a perfect grid."""
    db = SessionLocal()
    cut = market - timedelta(days=5)
    q = db.query(Candle).filter(Candle.symbol == CRYPTO, Candle.tf == "1h", Candle.ts < cut)
    original = [dict(symbol=c.symbol, tf=c.tf, ts=c.ts, open=c.open, high=c.high, low=c.low, close=c.close,
                     volume=c.volume, source=c.source) for c in q.all()]
    shifted = [{**r, "ts": r["ts"] + timedelta(hours=1)} for r in original]
    edge = max(r["ts"] for r in shifted)             # the newest shifted stamp lands on a bar that was kept: drop that one copy
    shifted = [r for r in shifted if r["ts"] != edge]

    def swap(rows):
        q.delete(synchronize_session=False)
        db.commit()
        with engine.begin() as conn:
            conn.execute(insert(Candle), rows)

    try:
        swap(shifted)
        code, out, fails = _run(capsys)
        assert code == 1
        hit = next(f for f in fails if "comparisons of a 1h bar" in f)
        assert "do NOT (0 of them in the last 3 days" in hit and f"{CRYPTO} 1h" in hit and f"{CRYPTO} 4h" in hit
        assert "every disagreement is in OLDER bars and the live edge agrees" in out
        assert re.search(r"PASS\s+every stamp of the newest .* sits on its timeframe's minute grid", out)   # the grid cannot see it
    finally:
        swap(original)
        db.close()


def test_a_hole_a_copy_a_future_bar_and_a_stopped_feed_are_each_named(market, capsys):
    db = SessionLocal()
    day = (market - timedelta(days=2)).replace(hour=10, minute=0, second=0, microsecond=0)
    hole = db.query(Candle).filter(Candle.symbol == CRYPTO, Candle.tf == "5m", Candle.ts >= day,
                                   Candle.ts < day + timedelta(minutes=60)).all()
    kept = [dict(symbol=c.symbol, tf=c.tf, ts=c.ts, open=c.open, high=c.high, low=c.low, close=c.close, volume=c.volume,
                 source=c.source) for c in hole]
    src = db.query(Candle).filter(Candle.symbol == METAL, Candle.tf == "15m").order_by(Candle.ts.desc()).offset(40).first()
    twin_target = db.query(Candle).filter_by(symbol=METAL, tf="15m", ts=src.ts + timedelta(hours=1)).first()
    saved = (twin_target.open, twin_target.high, twin_target.low, twin_target.close, twin_target.volume)
    future = Candle(symbol=METAL, tf="1h", ts=(market + timedelta(hours=3)).replace(minute=0, second=0, microsecond=0),
                    open=1, high=2, low=1, close=2, volume=1, source="mt5-reporter-52834417")
    stopped = db.query(Candle).filter(Candle.symbol == CRYPTO, Candle.tf == "15m", Candle.ts >= market - timedelta(hours=9)).all()
    stopped_rows = [dict(symbol=c.symbol, tf=c.tf, ts=c.ts, open=c.open, high=c.high, low=c.low, close=c.close,
                         volume=c.volume, source=c.source) for c in stopped]
    try:
        for c in hole + stopped:
            db.delete(c)
        twin_target.open, twin_target.high, twin_target.low, twin_target.close, twin_target.volume = (
            src.open, src.high, src.low, src.close, src.volume)
        db.add(future)
        db.commit()
        code, out, fails = _run(capsys)
        joined = "\n".join(fails)
        assert code == 1
        assert re.search(rf"holes of 3\+ bars .*{CRYPTO} 5m: 12 bars missing between", joined), joined[:600]
        assert f"SHIFTED COPIES: {METAL} 15m 1" in joined
        assert f"{METAL} 1h opens" in joined and "no bar opens later" in joined
        assert re.search(rf"15m: 1 of 2 instruments on schedule .*{CRYPTO} STALE", joined)
        line = next(ln for ln in out.splitlines() if re.match(rf"\s+{CRYPTO}\s+15m\s", ln))
        assert "STALE" in line and re.search(r"\d\.\d h ago", line)          # the actual age is on the line
    finally:
        db.delete(future)
        twin_target.open, twin_target.high, twin_target.low, twin_target.close, twin_target.volume = saved
        db.commit()
        with engine.begin() as conn:
            conn.execute(insert(Candle), kept + stopped_rows)
        db.close()


def test_bars_inside_a_weekend_closure_are_a_failure_for_an_instrument_that_closes(market, capsys):
    now = market
    days_back = (now.weekday() - 5) % 7 or 7
    sat = (now - timedelta(days=days_back)).replace(hour=0, minute=0, second=0, microsecond=0)
    if sat + timedelta(days=2) > now:
        sat -= timedelta(days=7)
    db = SessionLocal()
    ghosts = [Candle(symbol=METAL, tf="15m", ts=sat + timedelta(hours=12, minutes=15 * i), open=1, high=2, low=1, close=1.5,
                     volume=1, source="mt5-reporter-52834417") for i in range(3)]
    try:
        db.add_all(ghosts)
        db.commit()
        code, out, fails = _run(capsys)
        assert code == 1 and any(f"BARS INSIDE THE CLOSURE: {METAL} 3 bars" in f for f in fails), fails
    finally:
        for g in ghosts:
            db.delete(g)
        db.commit()
        db.close()


def _rows(cs):
    return [dict(symbol=c.symbol, tf=c.tf, ts=c.ts, open=c.open, high=c.high, low=c.low, close=c.close, volume=c.volume,
                 source=c.source) for c in cs]


def test_holes_are_put_in_the_class_their_shape_proves(market, capsys, monkeypatch):
    """The first production run (2026-11-24) printed "299 holes" as one FAIL. The ones it showed were one hour missing
    on every 24/7 instrument at once and one instrument's daily break. A count is not a reading: the same gap on
    several instruments is ONE outage (and the candles are missing), the same hour on several days is a break (and
    none is), and only what neither explains is a fault of its own."""
    from scripts import candle_report as cr

    monkeypatch.setattr(cr, "SHARED_MIN", 2)                     # two instruments in this file; production asks for three
    db = SessionLocal()
    weekday = market - timedelta(days=2)
    while weekday.weekday() >= 5:
        weekday -= timedelta(days=1)
    out_at = weekday.replace(hour=10, minute=0, second=0, microsecond=0)
    outage = db.query(Candle).filter(Candle.symbol.in_((CRYPTO, METAL)), Candle.tf.in_(("5m", "15m")), Candle.ts >= out_at,
                                     Candle.ts < out_at + timedelta(hours=1)).all()
    daily = []
    for d in (4, 5, 6, 7):
        at = (market - timedelta(days=d)).replace(hour=3, minute=0, second=0, microsecond=0)
        daily += db.query(Candle).filter(Candle.symbol == CRYPTO, Candle.tf == "5m", Candle.ts >= at,
                                         Candle.ts < at + timedelta(hours=1)).all()
    kept = _rows(outage + daily)
    try:
        for c in outage + daily:
            db.delete(c)
        db.commit()
        code, out, fails = _run(capsys)
        joined = "\n".join(fails)
        assert code == 1
        hit = next(f for f in fails if f.startswith("shared silences"))
        assert ": 1 in the window read · 1 in the last 7 days" in hit                      # two instruments, two timeframes: ONE event
        assert f"{out_at:%a %m-%d} 10:00 → {out_at:%a %m-%d} 11:00 UTC on 2 instruments ({CRYPTO}, {METAL})" in hit
        assert "those candles ARE missing" in hit
        assert re.search(rf"WARN\s+daily breaks .*{CRYPTO} 5m at 03:00 UTC on 4 days .*no candle is missing", out)
        assert "daily breaks" not in joined                                                # a shut market is not a failure
        assert re.search(r"PASS\s+isolated holes of 3\+ bars .*: 0", out)                # nothing is counted twice
    finally:
        with engine.begin() as conn:
            conn.execute(insert(Candle), kept)
        db.close()


def test_a_repeat_at_the_height_of_coincidence_is_not_called_a_shifted_copy(market, capsys):
    """THE CONTROL. Production named ADA and DOT 1m as shifted copies, eight bars each: a coin quoted to four decimals
    repeats a quiet minute all day. A copy made by a clock error is a peak at exactly sixty minutes; coincidence is
    the same height at 5, 7 and 11 hours, where no clock error can put a copy (5.226: the first control used offsets
    of 2 h and 3 h on a 1h series — sizes a clock error does have). The 15m copy in the test above still fails."""
    db = SessionLocal()
    t0 = (market - timedelta(hours=30)).replace(second=0, microsecond=0)
    src = db.query(Candle).filter_by(symbol=CRYPTO, tf="1m", ts=t0).one()
    targets = [db.query(Candle).filter_by(symbol=CRYPTO, tf="1m", ts=t0 + timedelta(minutes=m)).one() for m in (60, 300)]
    saved = [(c.open, c.high, c.low, c.close, c.volume) for c in targets]
    try:
        for c in targets:
            c.open, c.high, c.low, c.close, c.volume = src.open, src.high, src.low, src.close, src.volume
        db.commit()
        code, out, fails = _run(capsys)
        assert not any("SHIFTED COPIES" in f for f in fails), fails
        assert re.search(r"PASS\s+no bar is stored a second time one hour later", out)
        assert re.search(rf"WARN\s+identical bars an hour apart at the height coincidence produces .*{CRYPTO} 1m 1 \(same test at 5 / 7 / 11 h: at most 1\)", out)
    finally:
        for c, v in zip(targets, saved):
            c.open, c.high, c.low, c.close, c.volume = v
        db.commit()
        db.close()


def test_a_retired_instrument_is_listed_and_judged_by_nothing(market, capsys, monkeypatch):
    """US10Y was retired on 2026-08-27 by a recorded decision; the first production run read its silence as four STALE
    feeds. A retired instrument keeps its line — the last bar is a fact — and every verdict below leaves it out."""
    from app.services import engineering

    monkeypatch.setitem(engineering.RETIRED_SYMBOLS, METAL, ("2026-08-27", "the broker stopped quoting it"))
    db = SessionLocal()
    stopped = db.query(Candle).filter(Candle.symbol == METAL, Candle.ts >= market - timedelta(days=3)).all()
    kept = _rows(stopped)
    try:
        for c in stopped:
            db.delete(c)
        db.commit()
        code, out, fails = _run(capsys)
        assert code == 0 and fails == [], fails                                             # three days of silence, no failure
        line = next(ln for ln in out.splitlines() if re.match(rf"\s+{METAL}\s+15m\s", ln))
        assert "RETIRED" in line and re.search(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}", line) and "not judged" in line
        assert f"{METAL} is RETIRED by a recorded decision (2026-08-27: the broker stopped quoting it)" in out
        assert re.search(r"PASS\s+15m: 1 of 1 instruments on schedule", out)
    finally:
        with engine.begin() as conn:
            conn.execute(insert(Candle), kept)
        db.close()
