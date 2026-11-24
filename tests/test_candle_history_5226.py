"""v5.226 — the candle history audit: it must give dates and counts, and it must not blame a clean series.

Why this file exists. `scripts.candle_report` samples three moments; run twice on 24 Nov it named a different
disagreeing bar each time, so the fault is a stretch of history and a sample cannot measure it. Shyam asked for
affected instruments, timeframes, exact dates and counts. `scripts.candle_history` reads every bar. Here two
instruments are built from ONE five-minute path each (so every timeframe is the same market), the audit must read
them clean, and then the data is broken in the three ways this platform has really seen — an hour's shift in older
bars, a bar stored again two hours later, an hour missing on several instruments — and each must come back with
its instrument, its timeframe, its first and last stamp and its count.
"""
import re
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import event, insert

from app.database import SessionLocal, engine
from app.models.trading import Candle

CRYPTO, METAL = "BTCHIS", "HISGOLD"            # the first trades 24/7 by its prefix; the second closes for the weekend
DAYS = 14
STEPS = {"15m": 15, "1h": 60, "4h": 240}


def _open(symbol, t):
    if symbol == CRYPTO:
        return True
    wd, h = t.weekday(), t.hour
    return not ((wd == 4 and h >= 22) or wd == 5 or (wd == 6 and h < 22))


def _build(now):
    rows = []
    end = now.replace(minute=0, second=0, microsecond=0) - timedelta(hours=now.hour % 4)      # a 4h boundary: closed bars only
    start = end - timedelta(days=DAYS)
    for symbol in (CRYPTO, METAL):
        five, t, k = [], start, 0
        base = 60000.0 if symbol == CRYPTO else 4100.0
        while t < end:
            if _open(symbol, t):
                o = base + (k * 7919 % 1000) / 10
                c = base + ((k + 1) * 7919 % 1000) / 10
                five.append((t, o, max(o, c) + 0.5, min(o, c) - 0.5, c, float(k % 97 + 1)))
                k += 1
            t += timedelta(minutes=5)
        rows += [dict(symbol=symbol, tf="5m", ts=m[0], open=m[1], high=m[2], low=m[3], close=m[4], volume=m[5], source="test") for m in five]
        for tf, step in STEPS.items():
            buckets = {}
            for m in five:
                key = int(m[0].timestamp()) // (step * 60) * (step * 60)
                buckets.setdefault(key, []).append(m)
            for key, ms in buckets.items():
                if len(ms) != step // 5:
                    continue                                   # a bar the session cut short is not stored: only whole bars
                rows.append(dict(symbol=symbol, tf=tf, ts=datetime.fromtimestamp(key, timezone.utc), open=ms[0][1],
                                 high=max(x[2] for x in ms), low=min(x[3] for x in ms), close=ms[-1][4],
                                 volume=sum(x[5] for x in ms), source="test"))
    return rows


def _rows(cs):
    return [dict(symbol=c.symbol, tf=c.tf, ts=c.ts, open=c.open, high=c.high, low=c.low, close=c.close, volume=c.volume,
                 source=c.source) for c in cs]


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
    yield now
    db.query(Candle).filter(Candle.symbol.in_((CRYPTO, METAL))).delete(synchronize_session=False)
    db.commit()
    db.close()


def _run(capsys, *argv):
    from scripts import candle_history as ch

    ch.RESULTS.clear()
    ch.FAILS.clear()
    code = ch.main(["--symbols", f"{CRYPTO},{METAL}", *argv])
    return code, capsys.readouterr().out, list(ch.FAILS)


def test_a_clean_history_reads_clean_and_the_audit_only_reads(market, capsys):
    seen = []

    def spy(conn, cursor, statement, parameters, context, executemany):
        seen.append(" ".join(statement.split()).upper())

    event.listen(engine, "before_cursor_execute", spy)
    try:
        code, out, fails = _run(capsys)
    finally:
        event.remove(engine, "before_cursor_execute", spy)
    assert [s for s in seen if not s.startswith(("SELECT", "PRAGMA", "BEGIN", "ROLLBACK"))] == []
    assert code == 0 and fails == [], fails
    m = re.search(r"PASS\s+([\d,]+) bars compared with their finer bars .*: ([\d,]+) agree .*; 0 do NOT", out)
    assert m and m.group(1) == m.group(2) and int(m.group(1).replace(",", "")) > 1500        # every bar, not a sample
    assert re.search(r"PASS\s+copies above the height coincidence reaches .*: 0 bar\(s\) in 0 series", out)
    assert re.search(r"PASS\s+instruments that trade 24/7 — bars the feed did not deliver .*: 0", out)
    assert re.search(r"PASS\s+2 of 2 instruments: no timeframe disagreement, no stored-twice bar and no unexplained gap", out)
    assert re.search(r"weekend closures [1-9]", out)                                          # the metal's weekend is seen, and is not a fault


def test_an_hour_shift_in_older_bars_comes_back_with_its_dates_its_count_and_its_size(market, capsys):
    """The fault this platform has really had. Every 1h bar of one instrument older than five days is moved one hour
    later. The audit must say: which pair, how many bars, the first and the last stamp, that reading the finer bars
    one hour EARLIER makes them agree — and that the last three days are clean."""
    db = SessionLocal()
    cut = (market - timedelta(days=5)).replace(minute=0, second=0, microsecond=0)
    q = db.query(Candle).filter(Candle.symbol == CRYPTO, Candle.tf == "1h", Candle.ts < cut)
    original = _rows(q.all())
    shifted = [{**r, "ts": r["ts"] + timedelta(hours=1)} for r in original]
    edge = max(r["ts"] for r in shifted)
    shifted = [r for r in shifted if r["ts"] != edge]            # that stamp is held by a bar that was kept

    def swap(rows):
        q.delete(synchronize_session=False)
        db.commit()
        with engine.begin() as conn:
            conn.execute(insert(Candle), rows)

    try:
        swap(shifted)
        code, out, fails = _run(capsys)
        assert code == 1
        line = next(ln for ln in out.splitlines() if f"{CRYPTO} 1h←15m:" in ln)
        n = int(re.search(r"1h←15m: ([\d,]+) of", line).group(1).replace(",", ""))
        assert n == len(shifted), (n, len(shifted))                                           # every shifted bar, counted
        first, last = min(r["ts"] for r in shifted), max(r["ts"] for r in shifted)
        assert f"first {first:%Y-%m-%d %H:%M}" in line and f"last {last:%Y-%m-%d %H:%M}" in line
        assert f"{n:,} agrees when the 15m bars are read 1 h earlier" in line and "1 run(s)" in line
        assert f"{CRYPTO} 4h←1h:" in out and "agrees when the 1h bars are read 1 h later" in out   # the other pair sees the same clock
        assert METAL not in "".join(ln for ln in out.splitlines() if "←" in ln)               # the untouched instrument is not blamed
        assert re.search(r"PASS\s+2 of 2 instruments: no timeframe disagreement", out)        # the live edge is clean, and says so
        assert "does NOT say which series is right" in out
    finally:
        swap(original)
        db.close()


def test_a_bar_stored_again_two_hours_later_is_found_and_the_control_is_beside_it(market, capsys):
    """`candle_report` 5.225 used 2 h and 3 h as its CONTROL for 1h bars — the very offsets a broker-clock error
    produces — so a real copy two hours later was filed as coincidence. Here 2 h is a finding and 5 / 7 / 11 h are
    the control."""
    db = SessionLocal()
    day = market - timedelta(days=8)
    while day.weekday() >= 5:
        day -= timedelta(days=1)
    src = db.query(Candle).filter_by(symbol=METAL, tf="1h", ts=day.replace(hour=9, minute=0, second=0, microsecond=0)).one()
    twin = db.query(Candle).filter_by(symbol=METAL, tf="1h", ts=src.ts + timedelta(hours=2)).one()
    saved = (twin.open, twin.high, twin.low, twin.close, twin.volume)
    try:
        twin.open, twin.high, twin.low, twin.close, twin.volume = src.open, src.high, src.low, src.close, src.volume
        db.commit()
        code, out, fails = _run(capsys)
        assert code == 1 and any(f.startswith("copies above the height coincidence reaches") and ": 1 bar(s) in 1 series" in f for f in fails)
        stamp = (src.ts + timedelta(hours=2)).strftime("%Y-%m-%d %H:%M")
        assert re.search(rf"{METAL} 1h: 1 bar\(s\) stored again 2 h later \(control at 5 / 7 / 11 h: at most 0\) · first {stamp}", out)
    finally:
        twin.open, twin.high, twin.low, twin.close, twin.volume = saved
        db.commit()
        db.close()


def test_an_hour_missing_on_several_instruments_is_one_dated_event_with_its_bars(market, capsys, monkeypatch):
    from scripts import candle_history as ch

    monkeypatch.setattr(ch, "SHARED_MIN", 2)                     # two instruments in this file; production asks for three
    db = SessionLocal()
    day = market - timedelta(days=6)
    while day.weekday() >= 5:
        day -= timedelta(days=1)
    at = day.replace(hour=10, minute=0, second=0, microsecond=0)
    gone = db.query(Candle).filter(Candle.symbol.in_((CRYPTO, METAL)), Candle.tf == "15m", Candle.ts >= at,
                                   Candle.ts < at + timedelta(hours=1)).all()
    kept = _rows(gone)
    try:
        for c in gone:
            db.delete(c)
        db.commit()
        code, out, fails = _run(capsys)
        assert re.search(rf"15m {at:%Y-%m-%d} 10:00 → {at:%Y-%m-%d} 11:00 on 2 \({CRYPTO}, {METAL}; 8 bars\)", out)
        hit = next(ln for ln in out.splitlines() if "instruments that trade 24/7 — bars the feed did not deliver" in ln)
        assert hit.split()[0] == "WARN" and ": 4 —" in hit and f"{CRYPTO} 15m 4 (shared 4, isolated 0)" in hit
        assert METAL not in hit                                    # for an instrument that closes, a shared silence is not judged as missing
    finally:
        with engine.begin() as conn:
            conn.execute(insert(Candle), kept)
        db.close()


def test_another_venue_decides_which_of_two_disagreeing_series_is_right(market, capsys, monkeypatch):
    """A disagreement between 4h and 1h proves two clocks, not which one was wrong. The Crypto Hunter stores the same
    hours from another exchange, stamped in UTC by that exchange: laid over it at −2 … +2 hours, a series shows how
    late it is stamped. Here the 1h bars older than five days are moved an hour later and that stretch is declared
    the "clock-change weeks": the witness must call 1h ONE HOUR LATE there, 4h on time, and BOTH on time in the
    control — the same test on the recent bars, without which nothing above it is believed."""
    from cryptohunter.models import ChCandle
    from scripts import candle_history as ch

    db = SessionLocal()
    cut = (market - timedelta(days=5)).replace(minute=0, second=0, microsecond=0)
    monkeypatch.setattr(ch, "_gap", lambda ep: ep < cut.timestamp())
    monkeypatch.setattr(ch, "WITNESS_MIN", 20)
    true_1h = db.query(Candle).filter(Candle.symbol == CRYPTO, Candle.tf == "1h").all()
    db.query(ChCandle).filter(ChCandle.symbol == CRYPTO + "USDT").delete(synchronize_session=False)
    db.add_all([ChCandle(symbol=CRYPTO + "USDT", tf="1h", open_time=c.ts, close_time=c.ts + timedelta(hours=1), open=c.open * 1.0003,
                         high=c.high * 1.0003, low=c.low * 1.0003, close=c.close * 1.0003, volume=1.0, source="test") for c in true_1h])
    db.commit()
    q = db.query(Candle).filter(Candle.symbol == CRYPTO, Candle.tf == "1h", Candle.ts < cut)
    original = _rows(q.all())
    shifted = [{**r, "ts": r["ts"] + timedelta(hours=1)} for r in original]
    edge = max(r["ts"] for r in shifted)
    shifted = [r for r in shifted if r["ts"] != edge]

    def swap(rows):
        q.delete(synchronize_session=False)
        db.commit()
        with engine.begin() as conn:
            conn.execute(insert(Candle), rows)

    try:
        _, out, _ = _run(capsys)                                     # first: nothing is shifted
        assert re.search(rf"{CRYPTO} 1h: control on time \(0\.9\d|1\.00", out)
        assert re.search(r"INFO\s+1h against the other venue.*: 1 instrument\(s\) on time · 0 shifted", out)
        swap(shifted)
        code, out, fails = _run(capsys)
        assert re.search(rf"{CRYPTO} 1h: control on time \([\d.]+, \d+ bars\) · in the clock-change weeks \(\d+ bars\) the stamps are 1 h LATE", out)
        assert re.search(rf"{CRYPTO} 4h: control on time \([\d.]+, \d+ bars\) · in the clock-change weeks \(\d+ bars\) the stamps are on time", out)
        assert any(f.startswith("1h against the other venue") and "0 instrument(s) on time · 1 shifted" in f for f in fails)
        assert re.search(r"INFO\s+4h against the other venue.*: 1 instrument\(s\) on time · 0 shifted", out)
        assert METAL not in out.split("== W ·")[1].split("== C ·")[0]      # an instrument the other venue does not hold is not judged
    finally:
        swap(original)
        db.query(ChCandle).filter(ChCandle.symbol == CRYPTO + "USDT").delete(synchronize_session=False)
        db.commit()
        db.close()
