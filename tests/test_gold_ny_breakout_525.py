"""v5.25 — the correctness/hardening pass on the v5.24 GOLD Trade Desk.

THE FAILING CASE, reproduced first. The v5.24 GOLD desk read
`RETEST · UP · price back within 0.5 ATR of the broken edge 4495.33`
while the latest closed 15m close was 4474.53 with ATR(15m) 6.8014 —
3.06 ATR away. Test I below builds that exact session bar by bar, shows
ny-v1's fault is now impossible, and shows the 19:15 closed bar moving
the state to BACK_IN_RANGE with the same distance the explanation
prints.

Then the rest of the order, in its own numbering:
  A–I   the RETEST invariant, the failure transition, determinism, reload
  7     the canonical session window and the 12:45 / 13:00 / 13:15 boundary
  3     the evidence verdict at +0.001 / 0 / −0.001 and under the floor
  5     one structure vocabulary
  6     structure ↔ EMA200 reconciliation never forces a verdict
  8     one bias freshness source, labelled the same on every surface
  9/10  position vs plan separation, and the plan → position → outcome chain
  11    journal percentages carry their inputs
  12    R:R provenance
  13    no directional zone from MIXED structure
  14    one event window, UNKNOWN on a dead calendar
  20    the invariant checker fails loudly
  21    the same snapshot through Desk / Chart / Brain View / Radar agrees
"""
from __future__ import annotations

import re
import time
from datetime import datetime, timedelta, timezone

import pytest

from app.models.user import utcnow

H = {"X-Brain-Secret": "test-brain-secret"}

# the v5.24 GOLD inputs, verbatim from the screen
GOLD_HI, GOLD_LO = 4495.33, 4425.09
GOLD_CLOSE_1915 = 4474.53
GOLD_ATR = 6.8014


# ----------------------------------------------------------------- helpers

def _tuesday(hour: int, minute: int) -> datetime:
    """The most recent Tuesday whose NY session has already CLOSED on the
    real clock. v5.35: on a Tuesday MORNING this used to pick today, so
    the seeded 13:00–19:15 bars sat in the future, `closed_only` refused
    them, and the invariant checker (rightly) failed the page — a
    calendar failure, not a code one. A Tuesday counts only once its
    20:00 UTC has passed."""
    now = utcnow().replace(hour=hour, minute=minute, second=0, microsecond=0)
    while now.weekday() != 1:
        now -= timedelta(days=1)
    if now.replace(hour=20, minute=0) > utcnow():
        now -= timedelta(days=7)
    return now


def _ny_open(dt):
    """v5.101 — the New York open for dt's day from the exchange clock."""
    from app.services.session_window import ny_window

    return ny_window(dt)["open_ts"]


def _ny_close(dt):
    from app.services.session_window import ny_window

    return ny_window(dt)["close_ts"]


def _clean(db, *symbols):
    from app.models.trading import (Candle, DeskMessage, EconomicEvent,
                                    MarketBias, Signal, Trade)

    for s in symbols:
        db.query(Candle).filter_by(symbol=s).delete()
        db.query(Trade).filter_by(symbol=s).delete()
        db.query(DeskMessage).filter_by(symbol=s).delete()
        db.query(Signal).filter_by(symbol=s).delete()
        db.query(MarketBias).filter_by(symbol=s).delete()
    for e in db.query(EconomicEvent).all():
        if any(s in (e.affected_symbols or []) for s in symbols):
            db.delete(e)
    db.commit()


def _bar(db, symbol, ts, close, half_range=3.4):
    from app.models.trading import Candle

    db.add(Candle(symbol=symbol, tf="15m", ts=ts, open=close, high=close + half_range,
                  low=close - half_range, close=close, volume=10))


def _gold_session(db, symbol, closes_after_open: list[float], *, open_dt):
    """The v5.24 GOLD day: history + a pre-NY range with the screen's
    exact high/low, then the NY closes given (13:00 onward). Every bar's
    range is 6.8 so ATR(14) sits at GOLD's 6.80."""
    mid = (GOLD_HI + GOLD_LO) / 2
    # 24 bars of history before the pre-window (ATR warm-up)
    for i in range(24, 0, -1):
        _bar(db, symbol, open_dt - timedelta(minutes=15 * (8 + i)), mid)
    # the 8 canonical pre-NY slots 11:00 … 12:45: the range extremes live
    # in the bars' highs/lows exactly as on the screen
    for i in range(8):
        ts = open_dt - timedelta(minutes=15 * (8 - i))
        c = mid
        db.add(__import__("app.models.trading", fromlist=["Candle"]).Candle(
            symbol=symbol, tf="15m", ts=ts, open=c,
            high=GOLD_HI if i == 3 else c + 3.4,
            low=GOLD_LO if i == 5 else c - 3.4, close=c, volume=10))
    for i, c in enumerate(closes_after_open):
        _bar(db, symbol, open_dt + timedelta(minutes=15 * i), c)
    db.commit()


def _seed_http(client, symbol, tf, bars, base=100.0, drift=0.0, minutes_back=0):
    step = {"15m": 900, "1h": 3600, "4h": 14400, "1d": 86400}[tf]
    end = int(time.time()) - minutes_back * 60
    candles, price = [], base
    for i in range(bars):
        nxt = base * (1 + drift) ** (i + 1) if drift else base
        candles.append({"ts": end - (bars + 1 - i) * step, "o": price,
                        "h": max(price, nxt) * 1.0005, "l": min(price, nxt) * 0.9995,
                        "c": nxt, "v": 100})
        price = nxt
    for j in range(0, len(candles), 450):
        assert client.post("/webhooks/brain/candles", headers=H,
                           json={"symbol": symbol, "tf": tf,
                                 "candles": candles[j:j + 450]}).status_code == 200


# ═══════════════════════════════════ P0 — the state machine (A–I) ═════

def _bars(closes, atr=GOLD_ATR, t0=None):
    t0 = t0 or datetime(2026, 9, 3, 13, 0, tzinfo=timezone.utc)
    return [{"ts": t0 + timedelta(minutes=15 * i), "close": c, "atr": atr,
             "atr_vintage_ts": t0 + timedelta(minutes=15 * i), "atr_bars": 30}
            for i, c in enumerate(closes)]


def test_A_within_half_atr_is_a_retest():
    from app.services.session_state import walk

    obs = walk(GOLD_HI, GOLD_LO, _bars([4497.0, 4499.0, GOLD_HI - 0.3 * GOLD_ATR]))
    assert obs[-1]["phase"] == "RETEST_UP" and obs[-1]["distance_atr"] == 0.3


def test_B_exactly_half_atr_is_still_a_retest():
    from app.services.session_state import walk

    obs = walk(GOLD_HI, GOLD_LO, _bars([4497.0, 4499.0, GOLD_HI - 0.5 * GOLD_ATR]))
    assert obs[-1]["phase"] == "RETEST_UP"
    assert obs[-1]["distance_atr"] <= 0.5


def test_C_more_than_half_atr_cannot_be_a_retest():
    from app.services.session_state import walk

    obs = walk(GOLD_HI, GOLD_LO, _bars([4497.0, 4499.0, GOLD_HI - 0.51 * GOLD_ATR]))
    assert obs[-1]["phase"] == "BACK_IN_RANGE"
    assert "RETEST" not in obs[-1]["phase"]


def test_D_three_atr_away_is_never_a_retest_the_v524_arithmetic():
    from app.services.session_state import walk

    obs = walk(GOLD_HI, GOLD_LO, _bars([4497.0, 4499.0, GOLD_CLOSE_1915]))
    o = obs[-1]
    assert o["phase"] == "BACK_IN_RANGE"
    assert o["distance_atr"] == round(abs(GOLD_HI - GOLD_CLOSE_1915) / GOLD_ATR, 2) == 3.06
    assert "3.06 ATR" in o["explanation"] and str(GOLD_CLOSE_1915) in o["explanation"]


def test_E_close_back_through_the_edge_follows_the_published_rule():
    """Unconfirmed break + back inside → BREAKOUT_FAILED. Confirmed break +
    back inside beyond 0.5 ATR → BACK_IN_RANGE. Confirmed + back inside
    within 0.5 ATR → RETEST (the exam, not a failure yet)."""
    from app.services.session_state import walk

    assert walk(GOLD_HI, GOLD_LO, _bars([4497.0, 4460.0]))[-1]["phase"] == "BREAKOUT_FAILED"
    assert walk(GOLD_HI, GOLD_LO, _bars([4497.0, 4499.0, 4460.0]))[-1]["phase"] == "BACK_IN_RANGE"
    assert walk(GOLD_HI, GOLD_LO, _bars([4497.0, 4499.0, 4494.0]))[-1]["phase"] == "RETEST_UP"
    # the memory resets: a later break needs two closes again
    obs = walk(GOLD_HI, GOLD_LO, _bars([4497.0, 4499.0, 4460.0, 4497.5]))
    assert obs[-1]["phase"] == "BREAKOUT_UP" and obs[-1]["confirmed"] is False


def test_F_the_next_closed_bar_moving_away_kills_the_old_retest():
    from app.services.session_state import walk

    obs = walk(GOLD_HI, GOLD_LO, _bars([4497.0, 4499.0, 4494.0, GOLD_CLOSE_1915]))
    assert obs[-2]["phase"] == "RETEST_UP"
    assert obs[-1]["phase"] == "BACK_IN_RANGE"
    # and the exam can be PASSED too: a close beyond the edge again
    obs = walk(GOLD_HI, GOLD_LO, _bars([4497.0, 4499.0, 4494.0, 4500.0]))
    assert obs[-1]["phase"] == "CONTINUATION_UP"


def test_G_same_fact_pack_same_state_same_explanation():
    from app.services.session_state import walk

    a = walk(GOLD_HI, GOLD_LO, _bars([4497.0, 4499.0, 4494.0, GOLD_CLOSE_1915]))
    b = walk(GOLD_HI, GOLD_LO, _bars([4497.0, 4499.0, 4494.0, GOLD_CLOSE_1915]))
    assert a == b
    assert [o["explanation"] for o in a] == [o["explanation"] for o in b]


def test_H_reloading_the_same_snapshot_is_identical(client):
    from app.database import SessionLocal
    from app.services.mgmt import ny_state

    db = SessionLocal()
    _clean(db, "NY525H")
    now = _tuesday(19, 32)
    open_dt = _ny_open(now)
    inside = (GOLD_HI + GOLD_LO) / 2
    _gold_session(db, "NY525H", [inside] * 22 + [4497.0, 4499.0, 4494.0, GOLD_CLOSE_1915],
                  open_dt=open_dt)
    one = ny_state(db, "NY525H", now=now)
    two = ny_state(db, "NY525H", now=now)
    for k in ("state", "phase", "side", "level", "detail", "facts", "timeline",
              "range_high", "range_low"):
        assert one[k] == two[k], k
    _clean(db, "NY525H")
    db.close()


def test_I_the_1915_closed_bar_changes_the_state(client):
    """The exact v5.24 GOLD case through the real engine, from stored
    candles: at 19:17 UTC the latest CLOSED bar is 19:00 (RETEST, 0.2
    ATR from the edge); at 19:32 the 19:15 bar has closed at 4474.53 and
    the state MUST move — to BACK_IN_RANGE, 3.06 ATR away — with the
    explanation carrying the same numbers the facts carry."""
    from app.database import SessionLocal
    from app.services.mgmt import ny_state
    from app.services.session_state import check

    db = SessionLocal()
    _clean(db, "NY525I")
    open_dt = _ny_open(_tuesday(13, 0))
    inside = (GOLD_HI + GOLD_LO) / 2
    # 13:00 … 18:15 inside, 18:30 + 18:45 above (confirm), 19:00 retest
    # inside at 0.2 ATR, 19:15 the screen's close
    closes = [inside] * 22 + [4497.0, 4499.0, GOLD_HI - 0.2 * GOLD_ATR, GOLD_CLOSE_1915]
    _gold_session(db, "NY525I", closes, open_dt=open_dt)

    # v5.101 — times are RELATIVE to the open (the 23rd bar opens at open+6h): 19:17/19:32 UTC when NY opens 13:00
    before = ny_state(db, "NY525I", now=open_dt + timedelta(hours=6, minutes=17))
    assert before["state"] == "RETEST" and before["phase"] == "RETEST_UP"
    assert before["facts"]["bar_open_ts"] == open_dt + timedelta(hours=6)
    assert before["facts"]["distance_atr"] <= 0.5

    after = ny_state(db, "NY525I", now=open_dt + timedelta(hours=6, minutes=32))
    f = after["facts"]
    assert f["bar_open_ts"] == open_dt + timedelta(hours=6, minutes=15)          # the bar was processed
    assert f["close"] == GOLD_CLOSE_1915
    assert after["state"] == "BACK_IN_RANGE" and after["phase"] == "BACK_IN_RANGE"
    assert "RETEST" not in after["state"]
    assert f["broken_edge"] == GOLD_HI and f["breakout_direction"] == "UP"
    # rendered distance == computed distance, from the pack's own ATR
    assert f["distance_atr"] == round(abs(GOLD_HI - GOLD_CLOSE_1915) / f["atr"], 2)
    assert f["distance_atr"] > 0.5
    assert f"{f['distance_atr']:.2f} ATR" in after["detail"]
    assert str(GOLD_CLOSE_1915) in after["detail"]
    # ATR vintage is the bar the ATR was measured through, named
    assert f["atr_vintage_ts"] == f["bar_open_ts"] and f["atr_tf"] == "15m"
    assert check(f) == [] and after["invariant_failures"] == []
    # the timeline shows the transition, one observation per closed bar
    tl = after["timeline"]
    assert [t["phase"] for t in tl[-4:]] == ["BREAKOUT_UP", "BREAKOUT_UP",
                                             "RETEST_UP", "BACK_IN_RANGE"]
    assert len(tl) == len(closes)
    assert after["rule"] == "ny-v2" and after["session_window"]["rule"] == "session-window-v2"
    _clean(db, "NY525I")
    db.close()


def test_the_retest_invariant_fails_loudly_in_test():
    from app.services.invariants import InvariantError, check_pack, enforce

    fp = {"breakout": {"phase": "RETEST_UP",
                       "facts": {"phase": "RETEST_UP", "distance_atr": 3.06,
                                 "close": 4474.53, "retest_atr": 0.5,
                                 "explanation": "close 4474.53 … 3.06 ATR"}}}
    bad = check_pack(fp)
    assert any("RETEST" in b and "3.06" in b for b in bad)
    with pytest.raises(InvariantError):
        enforce(fp)


def test_expired_session_never_reports_as_today_active_state(client):
    from app.database import SessionLocal
    from app.services.mgmt import ny_state

    db = SessionLocal()
    _clean(db, "NY525X")
    open_dt = _ny_open(_tuesday(13, 0))
    inside = (GOLD_HI + GOLD_LO) / 2
    _gold_session(db, "NY525X", [inside] * 30 + [4497.0, 4499.0], open_dt=open_dt)
    st = ny_state(db, "NY525X", now=_ny_close(open_dt) + timedelta(minutes=5))
    assert st["state"] == "EXPIRED" and st["phase"] == "EXPIRED"
    # the close is 16:00 New York = 21:00 UTC in summer, 22:00 UTC in winter: read it from the session window, not a literal
    assert st["final_phase"] == "BREAKOUT_UP" and f"NY closed at {_ny_close(open_dt):%H:%M} UTC" in st["detail"]
    assert st["side"] is None            # history carries no live side
    _clean(db, "NY525X")
    db.close()


# ═══════════════════════════════ 7 — the canonical session window ═════

class _B:
    def __init__(self, ts, hi=101.0, lo=99.0):
        self.ts, self.high, self.low, self.close = ts, hi, lo, 100.0


def test_the_window_is_defined_once_and_the_boundary_bars_land_where_published():
    from app.services.session_window import (PRE_RANGE_BARS, ny_window,
                                             pre_range, pre_range_bars,
                                             session_bars)

    # v5.101 — the window follows the New York clock: 3 Sep is EDT, so
    # 08:00–17:00 New York is 12:00–21:00 UTC and the pre-range is 10:00–11:45
    now = datetime(2026, 9, 3, 15, 0, tzinfo=timezone.utc)
    win = ny_window(now)
    assert win["open_ts"].strftime("%H:%M") == "12:00"
    assert win["close_ts"].strftime("%H:%M") == "21:00"
    assert win["pre_start_ts"].strftime("%H:%M") == "10:00"
    assert win["clock_rule"] == "session-clock-v2" and win["phase"] == "IN"
    d = now.replace(hour=0, minute=0)
    b1145 = _B(d + timedelta(hours=11, minutes=45))
    b1200 = _B(d + timedelta(hours=12))
    b1215 = _B(d + timedelta(hours=12, minutes=15))
    b0945 = _B(d + timedelta(hours=9, minutes=45))
    bars = [b0945, b1145, b1200, b1215]
    assert pre_range_bars(bars, win) == [b1145]           # 11:45 is pre-NY
    assert session_bars(bars, win) == [b1200, b1215]      # 12:00 is NY's first bar
    # eight slots exactly: 10:00 … 11:45
    slots = [_B(d + timedelta(hours=10) + timedelta(minutes=15 * i)) for i in range(8)]
    pr = pre_range(slots + [b1200, b0945], win)
    assert pr["bars"] == PRE_RANGE_BARS and pr["complete"] is True
    assert pr["first_ts"].strftime("%H:%M") == "10:00"
    assert pr["last_ts"].strftime("%H:%M") == "11:45"
    # a missing slot is NOT MEASURABLE, never gap-filled from 09:45
    pr2 = pre_range(slots[1:] + [b0945], win)
    assert pr2["bars"] == 7 and pr2["complete"] is False
    assert ny_window(now.replace(hour=11))["phase"] == "PRE"
    assert ny_window(now.replace(hour=21))["phase"] == "POST"
    # winter: 15 Jan is EST → 13:00–22:00 UTC, the legacy table's numbers only then
    w = ny_window(datetime(2026, 1, 15, 15, 0, tzinfo=timezone.utc))
    assert w["open_ts"].strftime("%H:%M") == "13:00" and w["close_ts"].strftime("%H:%M") == "22:00"


def test_mgmt_reads_the_window_from_the_service_not_its_own_copy():
    from pathlib import Path

    src = (Path(__file__).resolve().parents[1] / "app" / "services" / "mgmt.py").read_text()
    assert "from app.services.session_window import" in src
    assert "NY_OPEN_H, NY_CLOSE_H = 13, 21" not in src


# ═══════════════════════════════════ 3 — the evidence verdict ═════════

@pytest.mark.parametrize("e,n,expect", [
    (0.001, 25, "POSITIVE"), (0.0, 25, "NEGATIVE"), (-0.001, 25, "NEGATIVE"),
    (0.5, 19, "UNKNOWN"), (None, 100, "UNKNOWN"), (-0.094, 725, "NEGATIVE"),
])
def test_the_verdict_is_derived_from_the_number(e, n, expect):
    from app.services.verdict import evidence_verdict

    v = evidence_verdict(e, n)
    assert v["verdict"] == expect
    assert v["icon"] == {"POSITIVE": "✓", "NEGATIVE": "✗", "UNKNOWN": "?"}[expect]
    assert v["tone"] == {"POSITIVE": "good", "NEGATIVE": "bad", "UNKNOWN": "unknown"}[expect]


def test_a_zero_expectancy_cell_is_never_a_positive_cell():
    from types import SimpleNamespace

    from app.services.adaptive_profile import profile_verdict

    rows = [SimpleNamespace(decision="BUY", bias="bullish", session="NEW YORK",
                            entry_dist_atr=0.4, news="low", outcome="TP1",
                            outcome_r=r) for r in ([1.0] * 12 + [-1.0] * 12)]
    v = profile_verdict(rows, {"side": "UNKNOWN", "aligned": "UNKNOWN",
                               "session": "UNKNOWN", "dist": "UNKNOWN",
                               "news": "UNKNOWN"})
    assert v["expectancy_r"] == 0.0 and v["cell"] == "NEGATIVE CELL"
    assert v["verdict"]["verdict"] == "NEGATIVE" and v["population"]["n"] == 24


def test_the_measured_history_row_never_ticks_a_negative_expectancy():
    from app.services.desk import validity

    c = {"decision": "SELL", "structure": "LH/LL", "rr1": 2.0, "tf": "4h",
         "freshness": "LIVE", "distance": {"state": "FAR", "atr_away": 4.5}}
    v = validity(c, news="LOW", bias="neutral",
                 history={"key": "LH/LL-SELL", "n": 23, "expectancy": -0.47,
                          "verdict": "MODERATE SAMPLE"})
    row = next(ch for ch in v["checks"] if ch["label"] == "Measured history")
    assert row["ok"] is False and "NEGATIVE ✗" in row["detail"]
    v2 = validity(c, news="LOW", bias="neutral",
                  history={"key": "HH/HL-BUY", "n": 20, "expectancy": 0.27,
                           "verdict": "MODERATE SAMPLE"})
    row2 = next(ch for ch in v2["checks"] if ch["label"] == "Measured history")
    assert row2["ok"] is True and "POSITIVE ✓" in row2["detail"]


# ═══════════════════════════════ 5 — one structure vocabulary ═════════

def test_one_structure_vocabulary_and_two_reason_codes():
    from app.services.structure import (MIXED, UNKNOWN, VOCABULARY, canonical,
                                        classify, reason_for)

    assert canonical(None) == UNKNOWN and canonical("STRUCTURE_MIXED") == MIXED
    assert canonical("STRUCTURE UNKNOWN") == UNKNOWN and canonical("hh/hl") == "HH/HL"
    assert set(VOCABULARY) == {"UNKNOWN", "HH/HL", "LH/LL", "MIXED"}
    assert reason_for(None) == "STRUCTURE_UNKNOWN" and reason_for("MIXED") == "STRUCTURE_MIXED"
    short = [_B(datetime(2026, 9, 3, tzinfo=timezone.utc) + timedelta(minutes=15 * i))
             for i in range(8)]
    c = classify(short)
    assert c["state"] == UNKNOWN and c["rule"] == "structure-v1" and "needed" in c["reason"]
    # a flat series has equal swings on both sides: MEASURED and MIXED,
    # which is a different fact from UNKNOWN
    flat = [_B(datetime(2026, 9, 3, tzinfo=timezone.utc) + timedelta(minutes=15 * i))
            for i in range(30)]
    assert classify(flat)["state"] == MIXED


def test_the_radar_never_spells_unknown_as_mixed():
    from pathlib import Path

    root = Path(__file__).resolve().parents[1] / "app"
    assert "or 'MIXED'" not in (root / "templates" / "dash" / "_radar_table.html").read_text()
    assert 'or "MIXED"' not in (root / "routers" / "session_center.py").read_text()


# ═══════════════════════ 6 — structure ↔ EMA200 reconciliation ═════════

def test_reconciliation_explains_and_never_forces_a_verdict():
    from app.services.structure_ema import reconcile_one

    ema_up = {"tf": "15m", "ema200": 100.0, "price": 101.0, "slope": "rising",
              "label_state": "TREND", "state": "OK", "bar_ts": 1}
    assert reconcile_one({"state": "HH/HL", "bar_ts": 1}, ema_up)["result"] == "ALIGNED"
    assert reconcile_one({"state": "LH/LL"}, ema_up)["result"] == "CONFLICTING"
    assert reconcile_one({"state": "MIXED"}, ema_up)["result"] == "NO DIRECTIONAL STRUCTURE"
    assert reconcile_one({"state": "UNKNOWN"}, ema_up)["result"] == "STRUCTURE INSUFFICIENT"
    assert reconcile_one({"state": "HH/HL"}, {"tf": "1d"})["result"] == "EMA INSUFFICIENT"
    stale = {**ema_up, "label_state": "WITHHELD", "state": "STALE"}
    assert reconcile_one({"state": "HH/HL"}, stale)["result"] == "EMA WITHHELD"
    r = reconcile_one({"state": "HH/HL", "bar_ts": 1}, ema_up)
    assert r["same_bar"] is True and r["price_vs_ema"] == "above"


# ═══════════════════════════════ 8 — one freshness source ═════════════

def test_bias_freshness_is_one_fact_with_one_timestamp(client):
    from app.database import SessionLocal
    from app.models.trading import MarketBias
    from app.services.market_facts import bias_fact, zone_view

    db = SessionLocal()
    _clean(db, "BF525")
    db.add(MarketBias(symbol="BF525", trend="bullish", confidence=70,
                      updated_at=utcnow() - timedelta(days=3)))
    db.commit()
    bf = bias_fact(db, "BF525")
    assert bf["state"] == "STALE" and bf["gate_input"] == "INVALID"
    assert bf["trend"] is None and bf["raw_trend"] == "bullish"
    assert "bias age:" in bf["label"] and bf["as_of"] is not None
    assert zone_view(bf, "HH/HL")["label"] == "STALE"          # stale → no zone
    _clean(db, "BF525")
    db.close()


def test_the_radar_labels_say_which_age_they_mean(user_client, client):
    from app.database import SessionLocal
    from app.models.trading import MarketBias

    db = SessionLocal()
    _clean(db, "RD525")
    _seed_http(client, "RD525", "15m", 70, base=50.0, drift=0.0)
    db.add(MarketBias(symbol="RD525", trend="bullish", confidence=70,
                      updated_at=utcnow() - timedelta(days=3)))
    db.commit()
    page = user_client.get("/radar").text
    assert "bias age" in page and "decision age" in page
    # the council's own timestamp is labelled as the council opinion's
    # age, never as the bias age or the decision age (bot side, d440187)
    assert "council opinion age" in page or "council opinion" not in page
    _clean(db, "RD525")
    db.close()


# ═══════════════════════ 9/10/11/12 — position, plan, journal, R:R ═════

def test_plan_outcome_chain_joins_plan_position_journal_and_outcome(client):
    from app.database import SessionLocal
    from app.models.trading import DeskMessage, Signal, Trade
    from app.models.user import User
    from app.services.plan_history import plan_outcome

    db = SessionLocal()
    _clean(db, "PH525")
    uid = db.query(User).filter_by(phone="+10000000001").one().id
    born = utcnow() - timedelta(hours=53)
    sig = Signal(signal_id="PH525-SELL-1", system="v18", symbol="PH525",
                 direction="SELL", entry=100.0, sl=102.0, tp1=96.0, tp2=94.0,
                 rr=2.0, status="approved", created_at=born, fired_at=born)
    db.add(sig)
    db.commit()
    t = Trade(user_id=uid, signal_id=sig.id, ticket="777001", symbol="PH525",
              direction="SELL", entry_price=100.0, exit_price=103.0, sl=102.0,
              status="closed", open_time=born + timedelta(hours=1),
              close_time=born + timedelta(hours=20))
    db.add(t)
    db.add(DeskMessage(ticket="777001", symbol="PH525", origin="V18",
                       state="STOP_THROUGH", action="EXIT", why=["x"],
                       invalidation={"hard": 102.0}, levels={}, position={},
                       rule="mgmt-v1", created_at=born + timedelta(hours=19),
                       valid_until=born + timedelta(hours=20)))
    db.commit()
    ph = plan_outcome(db, "PH525")
    assert ph["plan"]["state"] == "EXPIRED"
    assert ph["positions"][0]["position_state"] == "CLOSED"
    assert ph["positions"][0]["outcome"] == "STOP_THROUGH"
    assert "PLAN: EXPIRED → POSITION: CLOSED" in ph["chain"] and "STOP_THROUGH" in ph["chain"]
    # R:R provenance from the SAME prices
    from app.services.market_facts import signal_fact

    sf = signal_fact(db, "PH525")
    assert sf["state"] == "EXPIRED" and sf["rr"]["computed"] == 2.0
    assert sf["rr"]["agrees"] is True and sf["rr"]["entry"] == 100.0
    _clean(db, "PH525")
    db.close()


def test_rr_provenance_flags_a_reported_ratio_that_disagrees():
    from app.services.verdict import rr_provenance

    p = rr_provenance(100.0, 98.0, 106.0, reported=6.67, source="engine")
    assert p["computed"] == 3.0 and p["agrees"] is False and "DISAGREES" in p["note"]
    assert rr_provenance(100.0, None, 106.0)["computed"] is None


def test_stop_through_journals_its_inputs(client):
    from app.database import SessionLocal
    from app.models.trading import Trade
    from app.models.user import User
    from app.services.mgmt import assess_position

    db = SessionLocal()
    _clean(db, "ST525")
    uid = db.query(User).filter_by(phone="+10000000001").one().id
    now = utcnow()
    for i in range(40):
        _bar(db, "ST525", now - timedelta(minutes=15 * (40 - i)), 90.0, half_range=0.1)
    db.commit()
    t = Trade(user_id=uid, symbol="ST525", direction="BUY", ticket="777002",
              entry_price=100.0, sl=97.0, status="open", open_time=now - timedelta(hours=2))
    db.add(t)
    db.commit()
    msg = assess_position(db, t, now=now)
    assert msg["state"] == "STOP_THROUGH"
    st = msg["levels"]["stop_through"]
    assert st["fill_price"] == 100.0 and st["current_broker_stop"] == 97.0
    assert st["current_price"] == 90.0 and st["risk_distance"] == 3.0
    assert st["distance_beyond_stop"] == 7.0
    assert st["pct_of_risk_beyond"] == round(7.0 / 3.0 * 100, 1)
    assert st["ticket"] == "777002"
    assert any("inputs:" in w for w in msg["why"])
    _clean(db, "ST525")
    db.close()


# ═══════════════════════════ 13 — no directional zone from MIXED ═══════

def test_no_directional_zone_from_mixed_or_unknown_structure():
    from app.services.market_facts import zone_view

    live = {"state": "LIVE", "trend": "bullish", "label": "bias BULLISH"}
    assert zone_view(live, "HH/HL") == {**zone_view(live, "HH/HL"), "directional": True}
    assert zone_view(live, "HH/HL")["label"] == "BUY ZONE"
    m = zone_view(live, "MIXED")
    assert m["directional"] is False and "NO DIRECTIONAL ZONE" in m["label"]
    u = zone_view(live, None)
    assert u["directional"] is False and "STRUCTURE UNKNOWN" in u["label"]
    assert zone_view({"state": "LIVE", "trend": "neutral"}, "HH/HL")["label"] == "WAIT"


# ═══════════════════════════ 14 — one event window ═════════════════════

def test_event_window_is_unknown_on_a_dead_calendar_and_event_within_30m(client):
    from app.database import SessionLocal
    from app.models.trading import EconomicEvent
    from app.services.event_window import event_window
    from app.services.adaptive_profile import news_regime

    db = SessionLocal()
    _clean(db, "EW525")
    # a live calendar (some row newer than the dead-feed limit) + one
    # HIGH event mapped to EW525 in 10 minutes
    now = utcnow()
    db.add(EconomicEvent(title="EW525 payrolls", impact="high", currency="USD",
                         affected_symbols=["EW525"], event_time=now + timedelta(minutes=10)))
    db.commit()
    ew = event_window(db, "EW525", now)
    assert ew["phase"] == "EVENT" and ew["in_event_window"] is True
    assert ew["window_start"] == ew["event_ts"] - timedelta(minutes=30)
    assert ew["windows"] == {"event_min": 30, "prepost_min": 120, "census_h": 24}
    assert news_regime(db, "EW525")["regime"] == "EVENT"
    ew2 = event_window(db, "EW525", now + timedelta(minutes=100))
    assert ew2["phase"] == "POST_EVENT" and ew2["in_event_window"] is False
    _clean(db, "EW525")
    db.close()


def test_event_window_unknown_on_empty_calendar(client, monkeypatch):
    from app.database import SessionLocal
    from app.services import event_window as ewm
    from app.routers import workspace

    monkeypatch.setattr(workspace, "news_risk", lambda db: ("UNKNOWN", None))
    db = SessionLocal()
    ew = ewm.event_window(db, "GOLD")
    assert ew["phase"] == "UNKNOWN" and ew["calendar_state"] == "UNKNOWN"
    assert ew["in_event_window"] is None
    db.close()


# ═══════════════ 21 — the same snapshot through every surface ═════════

def test_desk_chart_brain_view_and_radar_agree_on_the_facts(user_client, client):
    """Seed one symbol on every timeframe the lanes read, then render
    the Trade Desk, the chart, the Live Brain and the Radar and compare
    the fact-pack fingerprint (the shared truth: latest bar, session,
    range, breakout, structure, ATR + vintage, bias, event phase,
    evidence verdict, position, signal). Wording may differ; the
    fingerprint may not."""
    from app.database import SessionLocal
    from app.services.market_facts import fact_pack, shared_truth

    db = SessionLocal()
    _clean(db, "FP525")
    db.close()
    for tf, n in (("15m", 130), ("1h", 80), ("4h", 70)):
        _seed_http(client, "FP525", tf, n, base=100.0, drift=0.0005)
    pages = {"desk": user_client.get("/desk?symbol=FP525").text,
             "chart": user_client.get("/chart?symbol=FP525").text,
             "brain": user_client.get("/brain-view?symbol=FP525").text}
    fps = {}
    for name, html in pages.items():
        assert "📦 Market Fact Pack — FP525" in html, name
        assert "INVARIANTS OK" in html, name
        m = re.search(r"fingerprint ([0-9a-f]{12})", html)
        assert m, name
        fps[name] = m.group(1)
    assert len(set(fps.values())) == 1, fps
    # the radar lists symbols the brain has a bias row for: give it one,
    # then the row must print the same structure word the pack holds and
    # the same bias label the pack holds (one bias fact, item 8)
    from app.models.trading import MarketBias

    db = SessionLocal()
    db.add(MarketBias(symbol="FP525", trend="bullish", confidence=70,
                      updated_at=utcnow()))
    db.commit()
    fp = fact_pack(db, "FP525", enforce=False)
    truth = shared_truth(fp)
    radar = user_client.get("/radar").text
    i = radar.index("FP525")
    row = radar[i:i + 6000]
    assert truth["structure"]["15m"] in row
    assert fp["bias"]["state"] == "LIVE" and "BULLISH" in row
    # a directional zone only with directional structure (item 13)
    if truth["structure"]["15m"] in ("MIXED", "UNKNOWN"):
        assert "NO DIRECTIONAL ZONE" in row or "STRUCTURE UNKNOWN" in row
    _clean(db, "FP525")
    db.close()


def test_the_fact_pack_carries_atr_vintage_and_the_live_price_separately(user_client, client):
    from app.database import SessionLocal
    from app.services.market_facts import fact_pack

    db = SessionLocal()
    _clean(db, "FP525B")
    db.close()
    for tf, n in (("15m", 130), ("1h", 80), ("4h", 70)):
        _seed_http(client, "FP525B", tf, n, base=100.0, drift=0.0005)
    db = SessionLocal()
    fp = fact_pack(db, "FP525B")
    assert fp["invariants"]["state"] == "OK"
    for tf, a in fp["atr"].items():
        assert a["value"] is not None and a["vintage_ts"] is not None, tf
    for lvl in fp["ladder"]:
        assert lvl["atr_vintage_ts"] is not None
    # every lane prints its vintage as ready text — templates never format
    # a timestamp that may arrive as ISO text from the snapshot
    from app.services.desk import desk_view

    for lane in desk_view(db, "FP525B")["lanes"]:
        c = lane["c"]
        if c.get("atr_vintage_ts"):
            assert isinstance(c.get("atr_vintage"), str) and "UTC" in c["atr_vintage"]
    assert "display only" in fp["live_price"]["label"]
    assert fp["latest_closed_bar"]["open_ts"] is not None
    assert fp["structure"]["15m"]["state"] in ("UNKNOWN", "HH/HL", "LH/LL", "MIXED")
    _clean(db, "FP525B")
    db.close()


# ═══════════════════ audit round 2 — the page, the clock, seven surfaces ═════

def test_no_page_can_render_retest_up_from_the_gold_fact_set(client, user_client, monkeypatch):
    """The reproduced GOLD session rendered through the REAL /desk page,
    with the management clock frozen at 19:32 on the seeded Tuesday. The
    New York card must print BACK_IN_RANGE with 3.06 ATR and must not
    contain the word RETEST as a state — the fact set that produced
    `RETEST · UP` in v5.24 cannot produce it on any page now."""
    from app.database import SessionLocal
    from app.services import mgmt

    db = SessionLocal()
    _clean(db, "NY525P")
    open_dt = _ny_open(_tuesday(13, 0))
    inside = (GOLD_HI + GOLD_LO) / 2
    closes = [inside] * 22 + [4497.0, 4499.0, GOLD_HI - 0.2 * GOLD_ATR, GOLD_CLOSE_1915]
    _gold_session(db, "NY525P", closes, open_dt=open_dt)
    frozen = open_dt.replace(hour=19, minute=32)
    monkeypatch.setattr(mgmt, "utcnow", lambda: frozen)
    page = user_client.get("/desk?symbol=NY525P").text
    i = page.index("🗽 New York")
    card = page[i:i + 20000]
    assert "BACK_IN_RANGE" in card and "4474.53" in card
    # the state's own distance, printed once in the facts line and once
    # in the explanation, from the SAME observation (the seeded bars'
    # own ATR — a 19-point close-to-close move cannot carry the screen's
    # 6.8014 ATR, so the exact 3.06 arithmetic is proven by test D on the
    # pure engine; here the page proves it prints what it computed)
    m = re.search(r"dist ([0-9.]+) ATR", card)
    assert m, "the facts line is missing"
    dist = float(m.group(1))
    assert dist > 0.5 and f"{dist:.2f} ATR" in card
    assert "RETEST · " not in card and ">RETEST<" not in card
    assert "INVARIANTS OK" in page
    _clean(db, "NY525P")
    db.close()


def test_last_bar_ts_round_trips_through_json_as_the_same_instant(client):
    """datetime → ISO text (what DecisionRecord.context stores) → datetime
    is the same instant, aware, UTC. Naive text is read as UTC (aware()),
    never mixed with an aware value."""
    from app.services.market_facts import _ts

    t = datetime(2026, 9, 3, 19, 15, tzinfo=timezone.utc)
    assert _ts(t.isoformat()) == t and _ts(t.isoformat()).tzinfo is not None
    assert _ts(t) == t
    assert _ts("2026-09-03T19:15:00") == t              # naive text is UTC
    assert _ts("2026-09-03T21:15:00+02:00") == t        # offset preserved as an instant
    assert _ts(None) is None and _ts("not a date") is None
    # the snapshot's own stored text parses back to its own datetime
    from app.database import SessionLocal
    from app.services.decision_snapshot import build_decision_snapshot
    from app.services.scanner import build_snapshot

    db = SessionLocal()
    _clean(db, "JS525")
    for i in range(70):
        _bar(db, "JS525", utcnow() - timedelta(minutes=15 * (71 - i)), 100.0, half_range=0.1)
    db.commit()
    ds = build_decision_snapshot(db, "JS525")
    snap = build_snapshot(db, "JS525", "15m")
    assert isinstance(ds["market"]["last_bar_ts"], str)
    assert _ts(ds["market"]["last_bar_ts"]) == snap["last_bar_ts"]
    import json
    json.dumps(ds["market"])                              # JSON-safe by construction
    _clean(db, "JS525")
    db.close()


def test_seven_surfaces_agree_on_the_same_snapshot(client):
    """Desk view, chart bot state, Market Map, Adaptive Decision, Position
    Management, the State Timeline and the fact pack — built in-process
    from ONE mgmt/view/adaptive set, exactly as the chart route builds
    them — must agree on every shared fact, whatever their wording."""
    from app.database import SessionLocal
    from app.routers.chart import _bot_state
    from app.services.adaptive_profile import symbol_card
    from app.services.desk import desk_view
    from app.services.market_facts import fact_pack
    from app.services.market_map import market_map, side_cards
    from app.services.mgmt import panel
    from app.services.position_state import position_state
    from app.services.structure import canonical

    db = SessionLocal()
    _clean(db, "SV525")
    db.close()
    for tf, n in (("15m", 130), ("1h", 80), ("4h", 70)):
        _seed_http(client, "SV525", tf, n, base=100.0, drift=0.0005)
    db = SessionLocal()
    mgmt = panel(db, "SV525")
    view = desk_view(db, "SV525")
    bot = _bot_state(db, "SV525", mgmt, view=view)
    adaptive = symbol_card(db, "SV525", bot)
    mmap = market_map(db, "SV525", bot, adaptive)
    cards = side_cards(db, "SV525", bot, mmap)
    fp = fact_pack(db, "SV525", view=view, mgmt=mgmt, adaptive=adaptive,
                   bot=bot, cards=cards)
    assert fp["invariants"]["state"] == "OK"
    # structure: desk lane, chart bot, market map requirement, pack
    st = fp["structure"]["15m"]["state"]
    assert canonical(bot["structure"]) == st
    assert canonical(view["intraday"].get("structure")) == st
    req = next(r for r in mmap["requirements"] if r["name"] == "STRUCTURE")
    assert st in req["why"]
    # breakout / state timeline: the pack's phase IS the last timeline row
    tl = mgmt["ny"]["timeline"]
    if tl:
        # after 21:00 UTC the pack's phase is EXPIRED and the timeline's
        # last row is the session's final observation, carried as such
        assert tl[-1]["phase"] == (fp["breakout"]["final_phase"] or fp["breakout"]["phase"])
        assert tl[-1]["close"] == fp["breakout"]["facts"]["close"]
    # latest closed bar: desk view and pack
    assert view["last_close"] == fp["latest_closed_bar"]["close"]
    # ATR: desk header, bot candidate (if any), pack
    assert view["atr"] == fp["atr"]["15m"]["value"]
    # evidence verdict: adaptive card and pack
    assert adaptive["overall"]["verdict"]["verdict"] == fp["evidence"]["verdicts"]["overall"]["verdict"]
    # position: management panel, bot state, cards, pack
    ps = position_state(mgmt["positions"])
    assert ps["state"] == bot["position_state"]["state"] == fp["position"]["state"] == "NONE"
    assert not any("POSITION OPEN" in str(c.get("state")) for c in cards.values())
    # signal: bot's lifecycle word and the pack
    assert {"ACTIVE": "ACTIVE", "EXPIRED": "EXPIRED", "NONE": "NONE"}[bot["signal_state"]] == fp["signal"]["state"]
    # bias freshness: bot, desk view, pack, gates all read the same gate
    assert (view["bias"] or None) == fp["bias"]["trend"]
    # news phase: market map's canonical window and the pack's
    assert mmap["event_window"]["phase"] == fp["news"]["event_window"]["phase"]
    assert "intentionally" in mmap["event_window_note"]
    _clean(db, "SV525")
    db.close()


# v5.32 (merge): the three market-clock tests below use 24/7 symbols
# (ETH-prefixed). With 24/5 names they assumed a weekday — on a Saturday
# the market clock is honestly frozen at Friday 22:00 UTC, so a bias 30h
# old and candles 90m behind both read fresh, and the tests failed on
# the calendar, not on the code. Same finding as v5.25/v5.25.4.
def test_bias_age_has_one_clock_desk_chart_radar_and_gates(client):
    """A bias 30h old: the pack's bias fact, the snapshot the gates read
    (bias_freshness → validated_bias None, bias_stale_h set), the
    freshness service and the radar row all say STALE from the same
    function and the same column."""
    from app.database import SessionLocal
    from app.models.trading import MarketBias
    from app.routers.workspace import radar_rows
    from app.services.freshness import bias_status
    from app.services.market_facts import bias_fact
    from app.services.scanner import build_snapshot

    db = SessionLocal()
    _clean(db, "ETHBA525")
    _seed_http(client, "ETHBA525", "15m", 70, base=50.0)
    db.add(MarketBias(symbol="ETHBA525", trend="bearish", confidence=60,
                      updated_at=utcnow() - timedelta(hours=30)))
    db.commit()
    snap = build_snapshot(db, "ETHBA525", "15m")
    assert snap["trend"] is None and snap["bias_stale_h"]        # the gate input
    assert bias_status(snap).state == "STALE"
    bf = bias_fact(db, "ETHBA525")
    assert bf["state"] == "STALE" and bf["gate_input"] == "INVALID"
    row = next(r for r in radar_rows(db, ["ETHBA525"]) if r["symbol"] == "ETHBA525")
    assert row["stale_h"] and row["zone"] == "STALE" and row["zone_view"]["label"] == "STALE"
    assert row["bias_fact"]["as_of"] == bf["as_of"]
    _clean(db, "ETHBA525")
    db.close()


def test_an_expired_plan_never_populates_the_current_setup(client, user_client):
    from app.database import SessionLocal
    from app.models.trading import Signal
    from app.services.market_facts import fact_pack

    db = SessionLocal()
    _clean(db, "EX525")
    db.close()
    for tf, n in (("15m", 130), ("1h", 80), ("4h", 70)):
        _seed_http(client, "EX525", tf, n, base=100.0, drift=0.0005)
    db = SessionLocal()
    born = utcnow() - timedelta(hours=53)
    db.add(Signal(signal_id="EX525-BUY-53H", system="v18", symbol="EX525",
                  direction="BUY", entry=100.0, sl=98.0, tp1=104.0, tp2=106.0,
                  rr=2.0, status="approved", created_at=born, fired_at=born))
    db.commit()
    fp = fact_pack(db, "EX525")
    assert fp["signal"]["state"] == "EXPIRED" and fp["signal"]["age_h"] >= 52
    assert fp["production_plan"].get("entry") is None
    assert fp["invariants"]["state"] == "OK"
    lv = user_client.get("/chart/levels.json?symbol=EX525").json()
    assert lv["stale"] is True and "EXPIRED PLAN" in lv["note"]
    page = user_client.get("/brain-view?symbol=EX525").text
    assert "EXPIRED" in page and "never as a current plan" in page
    _clean(db, "EX525")
    db.close()


# ═══════════════════════ audit round 3 — the live GOLD page findings ═════

def test_radar_stale_candles_are_not_no_data_and_not_dead(client):
    """GOLD, SILVER, US30, US100 sat in the dead-feeds strip as NO DATA
    during their daily broker break. Stored-but-stale candles are STALE
    with their age; NO DATA is only for no candles at all."""
    from app.database import SessionLocal
    from app.models.trading import MarketBias
    from app.routers.workspace import radar_rows

    db = SessionLocal()
    _clean(db, "ETHRS525", "ETHRN525")
    _seed_http(client, "ETHRS525", "15m", 70, base=50.0, minutes_back=90)   # feed 90m behind
    db.add(MarketBias(symbol="ETHRS525", trend="bullish", confidence=70, updated_at=utcnow()))
    db.add(MarketBias(symbol="ETHRN525", trend="bullish", confidence=70, updated_at=utcnow()))
    db.commit()
    rows = {r["symbol"]: r for r in radar_rows(db, ["ETHRS525", "ETHRN525"])}
    assert rows["ETHRS525"]["market"]["state"] == "STALE" and rows["ETHRS525"]["dead"] is False
    assert rows["ETHRN525"]["market"]["state"] == "NO_DATA" and rows["ETHRN525"]["dead"] is True
    _clean(db, "ETHRS525", "ETHRN525")
    db.close()


def test_a_lane_cannot_be_fresher_than_its_symbols_finest_feed():
    from app.services.desk import validity

    c = {"decision": "BUY", "structure": "HH/HL", "rr1": 2.0, "tf": "1h",
         "freshness": "LIVE", "feed_freshness": "STALE", "feed_age_min": 67,
         "distance": {"state": "NEAR", "atr_away": 0.8}}
    v = validity(c, news="LOW", bias="neutral", history=None)
    row = next(ch for ch in v["checks"] if ch["label"] == "Fresh data")
    assert row["ok"] is False and "symbol 15m feed STALE" in row["detail"]
    assert v["verdict"] == "CONDITIONS NOT MET"
    news = next(ch for ch in v["checks"] if ch["label"] == "News window")
    assert "calendar risk" in news["detail"] and "symbol news" not in news["detail"]
    ok = validity({**c, "feed_freshness": "LIVE"}, news="LOW", bias="neutral")
    assert next(ch for ch in ok["checks"] if ch["label"] == "Fresh data")["ok"] is True


def test_structure_withheld_on_stale_candles_is_named_beside_the_lane_read(client):
    from app.database import SessionLocal
    from app.services.market_facts import fact_pack

    db = SessionLocal()
    _clean(db, "ETHSW525")
    db.close()
    _seed_http(client, "ETHSW525", "15m", 130, base=100.0, drift=0.0005, minutes_back=90)
    db = SessionLocal()
    fp = fact_pack(db, "ETHSW525")
    st = fp["structure"]["15m"]
    assert st["state"] == "UNKNOWN" and st["withheld"] == "candles STALE"
    assert st["lane_read"]["state"] in ("HH/HL", "LH/LL", "MIXED", "UNKNOWN")
    assert fp["invariants"]["state"] == "OK"
    _clean(db, "ETHSW525")
    db.close()
