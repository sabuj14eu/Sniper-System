"""v5.257 — the hit check's state-at-print is read from plain numbers, and it is THE SAME ANSWER.

Why: `hits-14` took 4,741 s on the box (6 Dec 2026) for a snapshot allowed to live 600 s, and the sweeper held
2.3-2.6 GB while it ran. A profile of the same code put 97 % of the time in `market_state.compute`, asked once per
signal. The rule (market-state-v1) is not changed: `compute` is untouched, and the fast reading must equal it key
for key and bit for bit. These tests are that proof; they fail if either side is changed alone."""
import random
import time
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from app.services import market_state as M

T0 = datetime(2026, 9, 1, tzinfo=timezone.utc)


def _bars(n, seed, shock_every=0, flat=False, naive=False):
    rnd = random.Random(seed)
    px, out = 1000.0, []
    for i in range(n):
        o = px
        move = 0.0 if flat else rnd.uniform(-3, 3)
        if shock_every and i % shock_every == shock_every - 1:
            move = rnd.choice((-1, 1)) * rnd.uniform(25, 60)                 # an impulse bar, then a retrace
        px = max(5.0, px + move)
        hi, lo = max(o, px) + (0 if flat else rnd.uniform(0, 2)), min(o, px) - (0 if flat else rnd.uniform(0, 2))
        ts = T0 + timedelta(minutes=15 * i)
        out.append(SimpleNamespace(ts=ts.replace(tzinfo=None) if naive else ts, open=o, high=hi, low=lo, close=px))
    return out


def test_the_fast_state_is_the_slow_state_bit_for_bit():
    cases = 0
    for seed, n, kw in ((1, 700, {}), (2, 900, {"shock_every": 37}), (3, 6400, {"shock_every": 211}),
                        (4, 400, {"flat": True}), (5, 650, {"shock_every": 5, "naive": True})):
        bars = _bars(n, seed, **kw)
        s = M.Series(bars)
        rnd = random.Random(seed)
        cuts = {n, n - 1, 199, 200, 201, 0, 1, 121} | {rnd.randint(150, n) for _ in range(25 if n < 2000 else 6)}
        for hi in sorted(cuts):
            lo = max(0, hi - M.BASELINE_BARS)
            now = T0 + timedelta(days=90)
            slow = M.compute(bars[lo:hi], now, "15m")
            fast = M.compute_series(s, lo, hi, now, "15m")
            assert fast == slow, (seed, hi, {k: (slow[k], fast[k]) for k in slow if slow[k] != fast.get(k)})
            assert list(fast) == list(slow) and list(fast["measures"]) == list(slow["measures"])
            cases += 1
    assert cases > 80
    # and it was not vacuous: the cases reached every state the rule can say
    seen = {M.compute_series(M.Series(b), 0, len(b), T0)["state"]
            for b in (_bars(900, 2, shock_every=37), _bars(700, 1), _bars(150, 9))}
    assert M.UNKNOWN in seen and len(seen) >= 2


def test_a_window_inside_a_longer_series_is_the_window_alone():
    """The hit check cuts each print's window out of ONE series per symbol: the 60-day baseline must not see a bar
    before its own first bar (the first true range of a window is not the series' true range at that bar)."""
    bars = _bars(7000, 11, shock_every=97)
    s = M.Series(bars)
    for hi in (5760, 5761, 6500, 7000):
        lo = hi - M.BASELINE_BARS
        assert M.compute_series(s, lo, hi, T0) == M.compute(bars[lo:hi], T0)


def test_the_hit_checks_state_at_print_is_unchanged_and_shared_inside_one_bar():
    from scripts import signal_hit_check as H

    bars = _bars(1200, 21, shock_every=41)
    sb = H._SymbolBars(bars)
    rnd = random.Random(3)
    for _ in range(40):
        start = T0 + timedelta(minutes=rnd.uniform(15 * 150, 15 * 1300))
        entry = rnd.choice((None, 0, rnd.uniform(900, 1100)))
        old, new = H._state_at(bars, start, entry), sb.state_at(start, entry)
        assert new[0] == old[0] and new[2] == old[2]
        assert {k: v for k, v in new[1].items() if k != "as_of"} == {k: v for k, v in old[1].items() if k != "as_of"}
    # two prints inside one 15m bar: one computation
    sb2 = H._SymbolBars(bars)
    a = sb2.state_at(T0 + timedelta(minutes=15 * 800 + 1), 1000.0)
    b = sb2.state_at(T0 + timedelta(minutes=15 * 800 + 14), 1001.0)
    assert a[1] is b[1] and len(sb2.memo) == 1
    # a print exactly on a bar's close reads that bar (the old rule: ts + 15 min <= start)
    edge = T0 + timedelta(minutes=15 * 500)
    assert sb2.state_at(edge, None)[1]["bars"] == H._state_at(bars, edge, None)[1]["bars"] == 500


def test_a_series_that_cannot_be_built_falls_back_to_the_old_reading():
    from scripts import signal_hit_check as H

    bars = _bars(300, 5)
    bars[10].close = None                                                    # a bar with no price
    sb = H._SymbolBars(bars)
    assert sb.series is None
    start = T0 + timedelta(minutes=15 * 290)
    assert sb.state_at(start, None)[0] == H._state_at(bars, start, None)[0]


def test_it_is_faster_by_more_than_the_box_needs():
    """Measured on the same bars in the same process, so the ratio does not depend on the machine. These bars are
    plain objects; through real candle rows the slow side costs about three times more again (measured on a
    PostgreSQL copy of 1,000 signals: see docs/CHANGELOG.md 5.257)."""
    bars = _bars(M.BASELINE_BARS, 31)
    t = time.perf_counter()
    slow = M.compute(bars, T0)
    t_slow = time.perf_counter() - t
    s = M.Series(bars)
    t = time.perf_counter()
    for _ in range(3):
        fast = M.compute_series(s, 0, len(bars), T0)
    t_fast = (time.perf_counter() - t) / 3
    assert fast == slow and t_slow / t_fast > 3, (t_slow, t_fast)


def test_the_replay_bars_cut_from_the_list_are_the_bars_the_read_returned():
    from scripts import signal_hit_check as H

    bars = _bars(600, 41)
    sb = H._SymbolBars(bars, loaded_from=T0)
    for minutes, n in ((15 * 100, 192), (15 * 100 + 7, 192), (15 * 590, 192), (15 * 700, 5), (0, 3)):
        start = T0 + timedelta(minutes=minutes)
        assert sb.after(start, n) == [b for b in bars if b.ts > start][:n]       # `ts > start`, oldest first, limit n
    assert sb.after(T0 - timedelta(minutes=1), 192) is None                       # older than the list: read it
    assert H._SymbolBars(bars).after(T0 + timedelta(hours=1), 192) is None        # a list that does not say its reach


def test_the_whole_report_is_the_same_with_and_without_the_shared_read(client, monkeypatch):
    """Every signal and candle the suite has stored so far, replayed both ways: one report."""
    import json

    from app.database import SessionLocal
    from scripts import signal_hit_check as H

    now = datetime.now(timezone.utc)
    db = SessionLocal()
    try:
        fast = H.run(db, now=now, days=14, include_all=True)
        monkeypatch.setattr(H._SymbolBars, "after", lambda self, start, n: None)             # the read, per signal
        monkeypatch.setattr(H._SymbolBars, "state_at",
                            lambda self, start, entry: H._state_at(self.bars, start, entry))  # the old state cut
        slow = H.run(db, now=now, days=14, include_all=True)
    finally:
        db.close()
    assert json.dumps(fast, default=str, sort_keys=True) == json.dumps(slow, default=str, sort_keys=True)
