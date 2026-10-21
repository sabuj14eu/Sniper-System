"""v5.182 — release B, part two: gates A–E and the PULLBACK_RETEST strategy (a LIMIT at the retest of a
confirmed break). One large candle alone never qualifies; every gate records its values; a LIMIT order
fills on the pullback, never on a chase.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from tests.test_stock_hunter_5162 import _B, _db, _day, _now, _settings


class _Bar:
    def __init__(self, ts, o, h, l, c, v=1000):
        self.ts, self.open, self.high, self.low, self.close, self.volume, self.vwap, self.n_trades = ts, o, h, l, c, v, None, None
        self.session_tier = "REGULAR"


def _day_bars(start, prices, step=5):
    """Closed 5m bars from (o,h,l,c) tuples, 5 minutes apart."""
    return [_Bar(start + timedelta(minutes=step * i), *p) for i, p in enumerate(prices)]


def test_limit_levels_need_the_price_beyond_the_level_and_within_reach():
    from stockhunter.config import load_thresholds
    from stockhunter.levels import compute_limit

    lcfg = load_thresholds()["levels"]
    lv = compute_limit("BUY", 100.0, 100.8, 2.0, 0.2, lcfg)          # level 100, price 0.8 above (0.4 ATR): placeable
    assert lv.status == "OK" and lv.order_type == "LIMIT" and lv.entry == pytest.approx(100.04, abs=0.01)
    assert lv.sl < 100.0 and lv.tp1 > lv.entry and lv.rr == pytest.approx(2.0, abs=0.05)
    assert compute_limit("BUY", 100.0, 99.9, 2.0, 0.2, lcfg).status == "REJECTED"          # price below the level: break failed
    assert compute_limit("BUY", 100.0, 101.5, 2.0, 0.2, lcfg).status == "WAIT"             # 0.75 ATR away: unlikely to fill
    s = compute_limit("SELL", 50.0, 49.6, 1.0, 0.1, lcfg)
    assert s.status == "OK" and s.entry < 50.0 and s.sl > 50.0 and s.tp2 < s.tp1 < s.entry


def test_the_pullback_family_requires_a_closed_break_with_follow_through_and_structure():
    from stockhunter.config import load_thresholds
    from stockhunter.families import Metrics, breakout_bars, pullback_retest

    f = load_thresholds()["families"]["PULLBACK_RETEST"]
    t0 = datetime(2026, 10, 21, 13, 30, tzinfo=timezone.utc)
    # PDH 100: bars grind up, close above 100 by ≥ 0.25*ATR5m (0.05) at bar 6, the next holds, then a shallow pullback with
    # higher lows on the 15-minute aggregates
    seq = [(99.0, 99.4, 98.9, 99.2), (99.2, 99.6, 99.1, 99.5), (99.5, 99.8, 99.3, 99.6), (99.6, 99.9, 99.4, 99.7),
           (99.7, 99.9, 99.5, 99.8), (99.8, 100.0, 99.6, 99.9), (99.9, 100.4, 99.8, 100.3), (100.3, 100.6, 100.1, 100.4),
           (100.4, 100.7, 100.3, 100.6), (100.6, 100.8, 100.4, 100.7), (100.7, 100.9, 100.5, 100.8), (100.8, 101.0, 100.6, 100.9)]
    bars = _day_bars(t0, seq)
    i, held = breakout_bars(bars, 100.0, "BUY", 0.05)
    assert i == 6 and held
    # a wick-only touch is not a break
    assert breakout_bars(_day_bars(t0, [(99, 100.3, 98.9, 99.2)]), 100.0, "BUY", 0.05) == (None, False)
    m = Metrics(symbol="T", name="T", tier="REGULAR", price=100.9, atr_1d=2.0, atr_5m=0.2, trend_1d="BULL", h1_slope="UP",
                m15_structure="HL", pdh=100.0, pdl=97.0, orh=99.9, orl=98.9, high_20d=103.0, low_20d=90.0, rvol=2.1,
                bars_today=bars)
    r = pullback_retest(f, m)
    assert r.passed and r.direction == "BUY" and r.trigger_level == 100.0 and "PDH" in r.note
    m.m15_structure = "LH"
    assert not pullback_retest(f, m).passed                      # structure against
    m.m15_structure, m.h1_slope = "HL", "DOWN"
    assert not pullback_retest(f, m).passed                      # 1h slope against
    m.h1_slope, m.price = "UP", 102.5
    assert not pullback_retest(f, m).passed                      # too far from the level to fill


def test_gates_a_to_e_each_record_values_and_the_verdict_names_the_gate():
    from stockhunter.config import load_thresholds
    from stockhunter.families import Metrics
    from stockhunter.gates import run_gates
    from stockhunter.levels import Levels

    cfg = load_thresholds()
    now = datetime(2026, 10, 21, 15, 0, tzinfo=timezone.utc)
    t0 = now - timedelta(minutes=60)
    bars = _day_bars(t0, [(49, 49.5, 48.9, 49.3), (49.3, 49.8, 49.2, 49.7), (49.7, 50.4, 49.6, 50.3), (50.3, 50.6, 50.1, 50.5),
                          (50.5, 50.8, 50.3, 50.7), (50.7, 50.9, 50.5, 50.8), (50.8, 51.0, 50.6, 50.9), (50.9, 51.1, 50.7, 51.0),
                          (51.0, 51.2, 50.8, 51.1), (51.1, 51.3, 50.9, 51.2), (51.2, 51.4, 51.0, 51.3), (51.3, 51.5, 51.1, 51.4)])
    m = Metrics(symbol="T", name="T", tier="REGULAR", price=51.4, data_ts=now - timedelta(minutes=12), age_min=12.0, freshness="LIVE",
                atr_1d=1.0, atr_5m=0.2, trend_1d="BULL", rvol=2.4, rvol_basis="20d-profile", high_20d=50.0, bars_today=bars)
    lv = Levels("OK", "", 50.05, 49.55, 50.55, 51.05, 2.0, 0.5, [], "STOP")
    g = run_gates("BREAKOUT_RVOL", "BUY", m, lv, bars, 0.4, "DELAYED", now, 15, cfg, 50_000_000)
    by = {x["gate"][0]: x for x in g["gates"]}
    assert by["A"]["verdict"] == "PASS" and by["B"]["verdict"] == "PASS" and by["C"]["verdict"] == "PASS" and by["D"]["verdict"] == "PASS"
    assert by["E"]["verdict"] == "FAIL" and "room to TP1" in by["E"]["why"]          # price 51.4 is already past TP1 51.05
    assert g["verdict"] == "GATE_FAIL" and "gate E" in g["reason"]
    assert by["E"]["values"]["cost_per_share"] > 0 and by["D"]["values"]["spread_kind"] == "ESTIMATE"
    # fresh plan: price just under the entry → E passes → READY
    m.price = 50.0
    g = run_gates("BREAKOUT_RVOL", "BUY", m, lv, bars, 0.4, "DELAYED", now, 15, cfg, 50_000_000)
    assert g["verdict"] == "READY", g["reason"]
    # A: stale → BLOCKED_DATA
    m.age_min, m.freshness = 40.0, "STALE"
    assert run_gates("BREAKOUT_RVOL", "BUY", m, lv, bars, 0.4, "DELAYED", now, 15, cfg, 50_000_000)["verdict"] == "BLOCKED_DATA"
    m.age_min, m.freshness = 12.0, "LIVE"
    # B: trend against, market against, market unknown
    m.trend_1d = "BEAR"
    assert "gate B" in run_gates("BREAKOUT_RVOL", "BUY", m, lv, bars, 0.4, "DELAYED", now, 15, cfg, 50_000_000)["reason"]
    m.trend_1d = "BULL"
    assert run_gates("BREAKOUT_RVOL", "BUY", m, lv, bars, -1.2, "DELAYED", now, 15, cfg, 50_000_000)["verdict"] == "GATE_FAIL"
    g = run_gates("BREAKOUT_RVOL", "BUY", m, lv, bars, None, "DELAYED", now, 15, cfg, 50_000_000)
    assert g["verdict"] == "GATE_FAIL" and "UNKNOWN" in g["reason"]                  # unknown is never PASS
    # C: break without follow-through waits; wick-only fails
    short = bars[:3]
    g = run_gates("BREAKOUT_RVOL", "BUY", m, lv, short, 0.4, "DELAYED", now, 15, cfg, 50_000_000)
    assert g["verdict"] == "WAITING_CONFIRMATION" and "NEXT closed bar" in g["reason"]
    wick = _day_bars(t0, [(49, 50.4, 48.9, 49.5), (49.5, 49.9, 49.3, 49.6)])
    g = run_gates("BREAKOUT_RVOL", "BUY", m, lv, wick, 0.4, "DELAYED", now, 15, cfg, 50_000_000)
    assert "wick-only" in g["reason"]
    # a single-candle family needs the next bar to continue
    g = run_gates("VOLATILITY_EXPANSION", "BUY", m, lv, bars[:1], 0.4, "DELAYED", now, 15, cfg, 50_000_000)
    assert g["verdict"] == "WAITING_CONFIRMATION"
    # D: thin liquidity
    assert "avg $vol" in run_gates("BREAKOUT_RVOL", "BUY", m, lv, bars, 0.4, "DELAYED", now, 15, cfg, 5_000_000)["reason"]


def test_a_limit_order_fills_on_the_pullback_and_a_stop_on_the_breakout(client):
    from stockhunter.models import ShSignal, ShSignalEvent
    from stockhunter.readmodel import decision_of, signal_dict
    from stockhunter.signals import advance, order_type_label

    db = _db()
    now = _now(70)
    q = now - timedelta(hours=1)

    def mk(sid, direction, entry, sl, tp1, tp2, trigger, price, kind, ready=True):
        s = ShSignal(signal_id=sid, symbol="T", family="PULLBACK_RETEST" if kind == "LIMIT" else "BREAKOUT_RVOL", direction=direction,
                     session_date=_day(70), qualified_at=q, trigger_level=trigger, entry=entry, sl=sl, tp1=tp1, tp2=tp2, rr=2.0,
                     r_value=abs(entry - sl), price_at_qualify=price, alert_eligible=True, entry_state="WAITING_FOR_ENTRY",
                     expires_at=q + timedelta(minutes=120), data_label="DELAYED",
                     evidence={"levels": {"order_type": kind}, "gates": {"verdict": "READY" if ready else "GATE_FAIL", "gates": []},
                               "metrics": {"atr_1d": 1.0}, "family": {"conditions": []}})
        db.add(s)
        db.flush()
        db.add(ShSignalEvent(signal_id=sid, seq=1, kind="NEW"))
        db.commit()
        return s

    t = q + timedelta(minutes=5)
    lim = mk("SH-TEST-LIM1", "BUY", 100.04, 99.6, 100.48, 100.92, 100.0, 100.8, "LIMIT")
    assert order_type_label(lim) == "BUY LIMIT" and decision_of(lim) == "READY FOR REVIEW" and signal_dict(lim, now)["order_type"] == "BUY LIMIT"
    # price stays above: nothing; a bar whose LOW reaches the limit fills it at the limit
    assert advance(db, lim, [_B(t, 100.8, 101.0, 100.3, 100.9)], "r", now, False) is None
    ev = advance(db, lim, [_B(t, 100.8, 101.0, 100.3, 100.9), _B(t + timedelta(minutes=5), 100.9, 100.95, 100.0, 100.5)], "r", now, False)
    assert ev.kind == "TRIGGERED" and lim.fill_price == 100.04
    # a gap below the limit fills at the open (better); a close back under the level before the fill invalidates
    lim2 = mk("SH-TEST-LIM2", "BUY", 100.04, 99.6, 100.48, 100.92, 100.0, 100.8, "LIMIT")
    ev = advance(db, lim2, [_B(t, 99.9, 100.3, 99.85, 100.2)], "r", now, False)
    assert ev.kind == "TRIGGERED" and lim2.fill_price == 99.9 and "gap" in lim2.entry_state_reason
    lim3 = mk("SH-TEST-LIM3", "BUY", 100.04, 99.6, 100.48, 100.92, 100.0, 100.8, "LIMIT")
    ev = advance(db, lim3, [_B(t, 100.8, 100.85, 100.1, 99.8)], "r", now, False)   # low 100.1 never reached 100.04; close < level
    assert ev.kind == "INVALIDATED" and lim3.entry_state == "INVALIDATED" and lim3.result_r is None
    # a STOP still fills when the HIGH reaches it; a signal created without READY gates reads WAIT FOR ENTRY
    stp = mk("SH-TEST-STP1", "BUY", 100.1, 99.1, 101.1, 102.1, 100.0, 99.9, "STOP", ready=False)
    assert decision_of(stp) == "WAIT FOR ENTRY" and order_type_label(stp) == "BUY STOP"
    assert advance(db, stp, [_B(t, 99.9, 100.3, 99.8, 100.2)], "r", now, False).kind == "TRIGGERED"
    db.close()


def test_the_scanner_gates_every_qualifying_row_and_only_ready_rows_signal(client):
    from stockhunter.models import ShCandidate, ShSignal
    from stockhunter.provider.synthetic import SyntheticProvider
    from stockhunter.scanner import run_scan

    db = _db()
    found = False
    for k in range(71, 90):
        now = _now(k)
        run = run_scan(db, SyntheticProvider(now=now), now, _settings(alert_on_synthetic=False))
        if run.status == "STALE":
            continue
        assert run.status == "COMPLETE", run.reason
        qg = run.counts.get("quality_gates") or {}
        if sum(qg.values()):
            found = True
            break
    assert found, "no synthetic day reached the gates"
    rows = db.query(ShCandidate).filter_by(run_id=run.run_id).all()
    gated = [r for r in rows if (r.evidence or {}).get("gates")]
    assert gated and all(r.evidence["gates"]["verdict"] in ("READY", "BLOCKED_DATA", "WAITING_CONFIRMATION", "GATE_FAIL") for r in gated)
    assert all(len(r.evidence["gates"]["gates"]) == 5 for r in gated)
    for r in rows:
        if r.status in ("WAITING_CONFIRMATION", "BLOCKED_DATA", "GATE_FAIL"):
            assert r.reject_reason.startswith("gate ") and r.signal_id is None
        if r.status == "QUALIFIED":
            assert r.evidence["gates"]["verdict"] == "READY"
            sig = db.query(ShSignal).filter_by(signal_id=r.signal_id).one()
            assert sig.evidence["gates"]["verdict"] == "READY"
    assert "PULLBACK_RETEST" in {f["family"] for r in rows for f in (r.evidence.get("all_families") or [])}
    db.close()
