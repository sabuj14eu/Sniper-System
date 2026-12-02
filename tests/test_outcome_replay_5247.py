"""v5.247 -- the read-only outcome replay (scripts/outcome_replay.py).

Proofs: its walk IS the frozen resolver (property, random series, both engines); the hand case
of the five checks is found as a fill-bar TP; the 1m look inside the bar names each of its four
answers; a row scored on candles that have since changed reads CHANGED; and nothing is written."""
import ast
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

from scripts import outcome_replay as R

T0 = datetime(2026, 6, 1, tzinfo=timezone.utc)


def _bar(i, o, h, l, c, step=900):
    return R.Bar(T0 + timedelta(seconds=step * i), o, h, l, c)


def _random_series(rng, n=40):
    out, price = [], 100.0
    for i in range(n):
        o = price
        c = o + rng.uniform(-1.5, 1.5)
        out.append(_bar(i, o, max(o, c) + rng.uniform(0, 1.2), min(o, c) - rng.uniform(0, 1.2), c))
        price = c
    return out


def test_the_walk_is_the_frozen_resolver_on_random_series():
    from app.services.ai_analyst import _resolve
    from app.services.collector import resolve_detailed

    rng = random.Random(5247)
    seen = set()
    for _ in range(3000):
        bars = _random_series(rng)
        direction = rng.choice(("BUY", "SELL"))
        entry = 100.0 + rng.uniform(-3, 3)
        risk, reward = rng.uniform(0.3, 2.5), rng.uniform(0.3, 4.0)
        sl = entry - risk if direction == "BUY" else entry + risk
        tp = entry + reward if direction == "BUY" else entry - reward
        got = R.probe(direction, entry, sl, tp, bars)
        want = resolve_detailed(direction, entry, sl, tp, bars)
        assert (got["frozen"], got["frozen_r"]) == (want["outcome"], want["r"])
        assert (got["frozen"], got["frozen_r"]) == _resolve(
            {"status": "OK", "direction": direction, "entry": entry, "sl": sl, "tp1": tp}, bars)
        seen.add(got["frozen"])
        # the conservative reading may only differ where the frozen one took profit on the fill bar
        if not (got["frozen"] == "TP1" and got["exit_i"] == got["fill_i"]):
            assert (got["cons"], got["cons_r"]) == (got["frozen"], got["frozen_r"])
    assert seen == {"TP1", "SL", "TIMEOUT", "NO-FILL"}       # every branch was entered


def test_the_hand_case_of_the_five_checks_is_a_fill_bar_tp():
    # BUY entry 100, SL 99, TP 103; one bar O 103.5 H 104 L 100 C 100.2 -> the frozen rule says TP1 +3R
    bars = [_bar(0, 103.5, 104.0, 100.0, 100.2), _bar(1, 100.2, 100.4, 99.5, 99.8)]
    got = R.probe("BUY", 100.0, 99.0, 103.0, bars)
    assert (got["frozen"], got["frozen_r"], got["fill_i"], got["exit_i"]) == ("TP1", 3.0, 0, 0)
    assert got["cons"] == "TIMEOUT" and got["cons_r"] < 0   # filled, never reached the target after


def test_the_look_inside_the_bar_names_four_answers():
    def m(i, o, h, l, c):
        return _bar(i, o, h, l, c, step=60)
    # high first, then the fall to the entry: the target was NOT reached after the fill
    assert R.inside_bar("BUY", 100, 99, 103, [m(0, 103.5, 104, 102.8, 102.9), m(1, 102.9, 102.9, 100, 100.2),
                                              m(2, 100.2, 100.5, 100.1, 100.3)]) == R.TARGET_NOT_AFTER
    # the fall first, then the rise: a true take-profit
    assert R.inside_bar("BUY", 100, 99, 103, [m(0, 101, 101, 99.9, 100.4),
                                              m(1, 100.4, 103.4, 100.3, 103.1)]) == R.TARGET_AFTER
    # one minute holds both: not knowable from 1m either
    assert R.inside_bar("BUY", 100, 99, 103, [m(0, 103.5, 104, 100, 100.2)]) == R.CANNOT
    assert R.inside_bar("BUY", 100, 99, 103, []) == R.NO_1M
    # the mirror: SELL at 100, stop 101, target 97; low first, then the rise to the entry
    assert R.inside_bar("SELL", 100, 101, 97, [m(0, 96.5, 97.2, 96, 97.2), m(1, 97.2, 100, 97.1, 99.8),
                                               m(2, 99.8, 99.9, 99.5, 99.7)]) == R.TARGET_NOT_AFTER


def test_window_class_follows_the_scoring_window_not_the_birth_bar():
    fri = datetime(2026, 10, 23, 20, 0, tzinfo=timezone.utc)
    assert R.window_class("15m", fri, fri + timedelta(hours=24)) == "outside"
    sat = datetime(2026, 10, 24, 12, 0, tzinfo=timezone.utc)
    assert R.window_class("15m", sat, sat + timedelta(hours=24)) == "SHIFTED 2026-10"
    assert R.window_class("1h", sat, sat + timedelta(hours=48)) == "STRAY-1h 2026-10"
    assert R.window_class("4h", sat, sat + timedelta(hours=120)).startswith("in period, coarse tf")
    nov = datetime(2026, 11, 3, tzinfo=timezone.utc)
    assert R.window_class("15m", nov, nov + timedelta(hours=24)) == "outside"


def test_measure_reads_changed_and_fill_bar_and_writes_nothing(client):
    from app.database import SessionLocal
    from app.models.trading import Candle, LaneObservation

    db = SessionLocal()
    try:
        sym, t0 = "RPLY5247", datetime(2026, 10, 26, 10, 0, tzinfo=timezone.utc)
        for i, (o, h, l, c) in enumerate(((103.5, 104.0, 100.0, 100.2), (100.2, 100.4, 99.5, 99.8))):
            db.add(Candle(symbol=sym, tf="15m", ts=t0 + timedelta(minutes=15 * (i + 1)),
                          open=o, high=h, low=l, close=c, volume=10))
        # row 1 was scored TP1 on these candles; row 2 was scored SL on candles that are gone
        for k, (outcome, r) in enumerate((("TP1", 3.0), ("SL", -1.0))):
            db.add(LaneObservation(symbol=sym, engine=("auto-v1", "scalp-v1")[k], tf="15m", bar_ts=t0,
                                   decision="BUY", entry=100.0, sl=99.0, tp1=103.0, outcome=outcome,
                                   outcome_r=r, evaluated_at=t0 + timedelta(days=2)))
        db.commit()
        before = [(o.id, o.outcome, o.outcome_r, o.evaluated_at) for o in
                  db.query(LaneObservation).filter_by(symbol=sym).order_by(LaneObservation.id)]
        m = R.measure(db, days=36500, now=datetime(2026, 12, 3, tzinfo=timezone.utc))
        mine = {k: v for k, v in m["cells"].items() if any(d["symbol"] == sym and d["group"] == k[1]
                                                            for d in m["detail"])}
        auto = m["cells"][("lane_observations", "auto-v1", "SHIFTED 2026-10")]
        scalp = m["cells"][("lane_observations", "scalp-v1", "SHIFTED 2026-10")]
        assert mine and auto["FILL-BAR TP"] >= 1 and auto["fill-bar: " + R.NO_1M] >= 1
        assert scalp["CHANGED"] >= 1 and scalp["changed SL -> TP1"] >= 1
        lines = []
        R.report(m, out=lines.append)
        assert any(line.startswith("A. shifted weeks") for line in lines)
        assert lines[-1].startswith("NOTHING WAS WRITTEN")
        db.rollback()
        after = [(o.id, o.outcome, o.outcome_r, o.evaluated_at) for o in
                 db.query(LaneObservation).filter_by(symbol=sym).order_by(LaneObservation.id)]
        assert after == before
    finally:
        db.query(LaneObservation).filter_by(symbol="RPLY5247").delete()
        db.query(Candle).filter_by(symbol="RPLY5247").delete()
        db.commit()
        db.close()


def test_the_file_cannot_write_by_construction():
    """No commit, no flush, no add, no delete, no engine import that scores: parsed, not grepped."""
    tree = ast.parse(Path(R.__file__).read_text())
    called = {n.func.attr for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)}
    assert not called & {"commit", "flush", "add", "add_all", "delete", "merge", "execute", "update"}
    imported = {a.name for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) for a in n.names}
    assert not imported & {"resolve_all", "evaluate", "evaluate_records", "resolve_detailed", "_resolve"}
