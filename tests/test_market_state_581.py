"""v5.81 — MARKET STATE: measured by the platform on closed bars against the
asset's own baseline; percentiles, never a hand-picked label; NORMAL /
HIGH / EXTREME / UNKNOWN; LATE per print; a CUT for the evidence, never a
gate. And the desk renders it."""
import math
from datetime import datetime, timedelta, timezone


class _B:
    def __init__(self, ts, o, h, l, c):
        self.ts, self.open, self.high, self.low, self.close = ts, o, h, l, c


def _series(n=600, seed=7):
    """A deterministic, gently wandering series with unit-ish ranges."""
    t0 = datetime(2026, 9, 1, tzinfo=timezone.utc)
    bars, price = [], 1000.0
    for i in range(n):
        drift = math.sin(i / 37.0) * 0.3 + math.sin(i / 7.0 + seed) * 0.2
        rng = 1.0 + 0.4 * abs(math.sin(i / 11.0 + seed))
        o = price
        c = price + drift
        h, l = max(o, c) + rng / 2, min(o, c) - rng / 2
        bars.append(_B(t0 + timedelta(minutes=15 * i), o, h, l, c))
        price = c
    return bars


def test_normal_extreme_unknown_and_late_by_the_rule():
    from app.services.market_state import EXTREME, NORMAL, UNKNOWN, compute, late_for_entry

    bars = _series()
    # flatten the tail so the last bars are typical: median ranges, no displacement
    for b in bars[-40:]:
        b.open = b.close = 1000.0
        b.high, b.low = 1000.6, 999.4
    st = compute(bars, bars[-1].ts + timedelta(minutes=15))
    assert st["state"] == NORMAL, st["reason"]
    assert st["measures"]["disp8_pct"] is not None and st["baseline_bars"] > 500
    # an impulse: one bar with a range 15x the norm, then three closes back ≥ 50% → EXTREME
    t = bars[-1].ts
    bars2 = bars + [_B(t + timedelta(minutes=15), 1000.0, 1015.0, 999.5, 1014.5),
                    _B(t + timedelta(minutes=30), 1014.5, 1014.8, 1008.0, 1008.5),
                    _B(t + timedelta(minutes=45), 1008.5, 1009.0, 1006.0, 1006.5),
                    _B(t + timedelta(minutes=60), 1006.5, 1007.0, 1005.0, 1005.5)]
    st2 = compute(bars2, bars2[-1].ts + timedelta(minutes=15))
    assert st2["state"] == EXTREME, st2["reason"]
    assert st2["impulse"]["direction"] == "UP" and st2["impulse"]["rejected"] is True
    assert "not a fresh trend" in st2["reason"]
    late = late_for_entry(st2, 1014.6)                       # entry on the impulse extreme, 3 bars later
    assert late["late"] is True and "LATE" in late["why"]
    assert late_for_entry(st2, 990.0)["late"] is False       # far from the extreme
    # UNKNOWN: too few bars, or stale bars — each names its reason
    assert compute(bars[:150], t)["state"] == UNKNOWN and "fewer than" in compute(bars[:150], t)["reason"]
    st3 = compute(bars, t, fresh=False)
    assert st3["state"] == UNKNOWN and "stale" in st3["reason"]
    assert "never a gate" in st["authority"]


def test_the_desk_renders_the_state_and_the_hit_check_cuts_by_it(client, user_client):
    from app.database import SessionLocal
    from app.models.trading import Candle
    from scripts.signal_hit_check import as_text, run

    H = {"X-Brain-Secret": "test-brain-secret"}
    now = datetime.now(timezone.utc).replace(second=0, microsecond=0)
    db = SessionLocal()
    try:
        for i in range(3):
            db.add(Candle(symbol="MSTATE", tf="1h", ts=now - timedelta(hours=i + 1),
                          open=100.0, high=101.0, low=99.0, close=100.5, volume=1, source="t581"))
        db.commit()
        page = user_client.get("/desk/context?symbol=MSTATE").text
        assert "📶 MARKET STATE" in page and "UNKNOWN" in page and "fewer than" in page
        t0 = (now - timedelta(hours=6)).replace(minute=(now.minute // 15) * 15)
        r = client.post("/webhooks/brain/signal", headers=H, json={
            "signal_id": "MS-1", "system": "v18", "symbol": "MSTATE", "direction": "BUY", "entry": 100.0,
            "sl": 99.0, "tp1": 102.0, "status": "approved", "fired_at": t0.isoformat()})
        assert r.status_code == 200
        # the window ends at a clock read AFTER the post. Until 9 Dec 2026 it ended one minute after the
        # minute this test began in; a test that began in a minute's last seconds stored its signal past that
        # end and found no row (StopIteration on CI, 15:17 UTC, a docs-only commit).
        rep = run(db, now=max(now, datetime.now(timezone.utc)) + timedelta(minutes=1), days=1)
        row = next(x for x in rep["rows"] if x["signal_id"] == "MS-1")
        assert row["market_state"] == "UNKNOWN" and row["late"] is None      # 0 bars before the print
        assert "state UNKNOWN" in rep["cells"]["ALL"] and "LATE" in rep["cells"]["ALL"]
        assert "late" in as_text(rep)
    finally:
        db.query(Candle).filter(Candle.source == "t581").delete(synchronize_session=False)
        db.commit()
        db.close()
