"""v5.183 — RELEASE C: performance records that can be read seven days later (Shyam's §6–§7).
A setup is saved exactly once and its original entry, stop and targets never move; every lifecycle
change is persisted and survives a fresh session; outcomes are measured from the simulated fill, an
unfilled plan is neither a win nor a loss, an ambiguous bar is no result, net R subtracts the gate E
cost ESTIMATE; the seven-day report puts n beside every number and says PRELIMINARY under n=20.
"""
from __future__ import annotations

from datetime import timedelta

from stockhunter.clock import aware
from tests.test_stock_hunter_5162 import _B, _db, _day, _now, _settings

GATE_E = {"gates": {"verdict": "READY", "gates": [{"gate": "E levels/costs", "verdict": "PASS", "values": {"cost_per_share": 0.05}}]}}


def _cand(symbol, direction, trigger, entry, sl, tp1, tp2, price, data_ts, order_type="STOP"):
    from stockhunter.models import ShCandidate

    return ShCandidate(run_id="r", symbol=symbol, name=f"{symbol} Inc", family="BREAKOUT_RVOL", direction=direction, status="QUALIFIED",
                       price=price, data_ts=data_ts, rvol=2.0, pct_change=1.0, atr_5m=0.2, entry=entry, sl=sl, tp1=tp1, tp2=tp2,
                       rr=2.0, r_value=abs(entry - sl), score=50.0, confirmed_1h=True, confirmed_1d=True,
                       evidence={"family": {"trigger_level": trigger, "conditions": []}, "levels": {"order_type": order_type}, **GATE_E})


def _sig(db, sid, day, now, direction="BUY", entry=100.1, sl=99.1, tp1=101.1, tp2=102.1, **kw):
    from stockhunter.models import ShSignal, ShSignalEvent

    base = dict(signal_id=sid, symbol="RC", family="BREAKOUT_RVOL", direction=direction, session_date=_day(day), session_tier="REGULAR",
                qualified_at=now - timedelta(hours=1), trigger_level=entry - 0.1, entry=entry, sl=sl, tp1=tp1, tp2=tp2, rr=2.0,
                r_value=abs(entry - sl), price_at_qualify=entry - 0.2, evidence=dict(GATE_E), alert_eligible=True, data_source="alpaca",
                entry_state="WAITING_FOR_ENTRY", data_label="DELAYED", created_at=now - timedelta(hours=1),
                expires_at=now + timedelta(minutes=30))
    base.update(kw)
    s = ShSignal(**base)
    db.add(s)
    db.add(ShSignalEvent(signal_id=sid, seq=1, kind="NEW"))
    db.commit()
    return s


def test_a_setup_is_saved_once_and_its_original_levels_never_move(client):
    from stockhunter.alerts import enqueue
    from stockhunter.models import ShSignal, ShSignalEvent
    from stockhunter.signals import add_event, open_signal

    db = _db()
    now = _now(40)
    ts = now - timedelta(minutes=5)
    c = _cand("ONCE", "BUY", 50.0, 50.1, 49.6, 50.6, 51.1, 50.0, ts)
    kw = dict(session_date=_day(40), tier="REGULAR", eligible=True, block_reason="", data_source="alpaca", delay_min=16,
              config_version="t", now=now, update_threshold_r=0.25, data_label="DELAYED", entry_window_min=60)
    sig, ev = open_signal(db, c, "r1", **kw)
    db.commit()
    assert ev.kind == "NEW" and sig.entry == 50.1 and sig.sl == 49.6
    created = sig.created_at
    # the same qualification in the next cycle: no second row, no second NEW, nothing changed
    sig2, ev2 = open_signal(db, c, "r2", **kw)
    assert sig2.signal_id == sig.signal_id and ev2 is None
    assert db.query(ShSignal).filter(ShSignal.symbol == "ONCE").count() == 1
    assert db.query(ShSignalEvent).filter_by(signal_id=sig.signal_id, kind="NEW").count() == 1
    # a recomputation that moves the levels: recorded as a revision, NEVER applied — the plan is frozen at writing
    moved = _cand("ONCE", "BUY", 50.0, 50.4, 49.9, 50.9, 51.4, 50.3, ts + timedelta(minutes=5))
    sig3, ev3 = open_signal(db, moved, "r3", **kw)
    db.commit()
    assert sig3.signal_id == sig.signal_id and ev3.kind == "UPDATE" and "NOT applied" in ev3.detail
    assert ev3.levels["proposed"]["entry"] == 50.4 and ev3.levels["frozen"]["entry"] == 50.1
    db.refresh(sig)
    assert (sig.entry, sig.sl, sig.tp1, sig.tp2) == (50.1, 49.6, 50.6, 51.1) and sig.updates == 1
    assert aware(sig.created_at) == aware(created) and aware(sig.qualified_at) == ts
    # the NEW alert goes out once; the same event enqueued again is a duplicate, the revision is never messaged
    s = _settings()
    first = enqueue(db, sig, ev, now, s)
    rows = first["pending"] + first["capped"]                 # one row per recipient (operator + any subscriber), PENDING or CAPPED
    assert rows >= 1 and first["duplicate"] == 0
    again = enqueue(db, sig, ev, now, s)
    assert again["duplicate"] == rows and again["pending"] + again["capped"] == 0
    assert enqueue(db, sig, ev3, now, s)["skipped"] == 1
    db.close()


def test_every_lifecycle_change_is_persisted_and_survives_a_fresh_session(client):
    from stockhunter.models import ShSignal, ShSignalEvent
    from stockhunter.signals import advance

    db = _db()
    now = _now(41)
    sig = _sig(db, "SH-TEST-RC-LIFE", 41, now)
    t = now - timedelta(minutes=50)
    ev = advance(db, sig, [_B(t, 100.0, 100.3, 99.9, 100.2)], "r", now, False)
    db.commit()
    assert ev.kind == "TRIGGERED"
    db.close()
    # a fresh session (a restart) sees the trigger, the fill and the event
    db = _db()
    s = db.query(ShSignal).filter_by(signal_id="SH-TEST-RC-LIFE").one()
    assert s.entry_state == "TRIGGERED" and s.fill_price == 100.1 and aware(s.triggered_at) == t and s.status == "ACTIVE"
    kinds = [e.kind for e in db.query(ShSignalEvent).filter_by(signal_id=s.signal_id).order_by(ShSignalEvent.seq).all()]
    assert kinds == ["NEW", "TRIGGERED"]
    ev = advance(db, s, [_B(t, 100.0, 100.3, 99.9, 100.2), _B(t + timedelta(minutes=5), 100.2, 101.3, 100.1, 101.2)], "r", now, False)
    db.commit()
    assert ev.kind == "TP1" and s.tp1_reached
    ev = advance(db, s, [_B(t, 100.0, 100.3, 99.9, 100.2), _B(t + timedelta(minutes=5), 100.2, 101.3, 100.1, 101.2),
                         _B(t + timedelta(minutes=10), 101.2, 102.3, 101.0, 102.2)], "r", now, False)
    db.commit()
    assert ev.kind == "COMPLETED" and s.result_r == 2.0
    db.close()
    db = _db()
    s = db.query(ShSignal).filter_by(signal_id="SH-TEST-RC-LIFE").one()
    assert s.status == "COMPLETED" and s.result_r == 2.0 and aware(s.status_bar_ts) == t + timedelta(minutes=10) and s.tp1_reached
    assert (s.entry, s.sl, s.tp1, s.tp2) == (100.1, 99.1, 101.1, 102.1)                   # the original record, untouched
    kinds = [e.kind for e in db.query(ShSignalEvent).filter_by(signal_id=s.signal_id).order_by(ShSignalEvent.seq).all()]
    assert kinds == ["NEW", "TRIGGERED", "TP1", "COMPLETED"]
    # a closed signal never advances again
    assert advance(db, s, [_B(t + timedelta(minutes=15), 102.2, 103.0, 98.0, 98.5)], "r", now, False) is None
    assert s.result_r == 2.0
    db.close()


def test_outcomes_are_measured_from_the_fill_and_an_unfilled_plan_has_no_result(client):
    from stockhunter.models import ShOutcome
    from stockhunter.outcomes import compute_for
    from stockhunter.readmodel import outcome_dict

    db = _db()
    now = _now(42)
    t = now - timedelta(minutes=50)
    # an EXPIRED plan: never entered → UNFILLED, no excursion, no R, nothing more to measure
    unf = _sig(db, "SH-TEST-RC-UNF", 42, now, status="EXPIRED", entry_state="EXPIRED", status_reason="entry window ended — UNFILLED",
               status_bar_ts=t)
    o = compute_for(db, unf, now)
    assert o.result_kind == "UNFILLED" and o.result_r is None and o.mae_r is None and o.mfe_r is None and o.status == "complete"
    assert o.horizons["trade"]["final"] == "UNFILLED" and o.horizons["trade"]["entered"] is False
    # a filled winner with the gate E cost estimate: gross 2 R, cost 0.05 / R 1.0 = 0.05 R, net 1.95 R; times from the fill
    win = _sig(db, "SH-TEST-RC-WIN", 42, now, status="COMPLETED", entry_state="TRIGGERED", triggered_at=t, fill_price=100.1,
               status_bar_ts=t + timedelta(minutes=10), result_r=2.0, status_reason="TP2 102.1 hit")
    o = compute_for(db, win, now)
    tr = o.horizons["trade"]
    assert o.result_kind == "TP2" and o.result_r == 2.0
    assert tr["final"] == "WIN" and tr["gross_r"] == 2.0 and tr["cost_r"] == 0.05 and tr["net_r"] == 1.95 and tr["cost_kind"] == "ESTIMATE"
    assert tr["time_to_entry_min"] == 10.0 and tr["time_to_outcome_min"] == 10.0 and tr["fill_price"] == 100.1
    # entry and stop in one bar: AMBIGUOUS, no result claimed either way
    amb = _sig(db, "SH-TEST-RC-AMB", 42, now, status="COMPLETED", entry_state="TRIGGERED", triggered_at=t, fill_price=100.1,
               status_bar_ts=t, result_r=None, status_reason="AMBIGUOUS — stop and target inside one bar")
    o = compute_for(db, amb, now)
    assert o.result_kind == "AMBIGUOUS" and o.result_r is None and o.horizons["trade"]["final"] == "AMBIGUOUS"
    # a signal written before the cost model: the cost is UNKNOWN, never invented, so there is no net figure
    old = _sig(db, "SH-TEST-RC-OLD", 42, now, status="COMPLETED", entry_state="TRIGGERED", triggered_at=t, fill_price=100.1,
               status_bar_ts=t + timedelta(minutes=5), result_r=-1.0, evidence={})
    o = compute_for(db, old, now)
    assert o.horizons["trade"]["final"] == "LOSS" and o.horizons["trade"]["cost_r"] is None and o.horizons["trade"]["net_r"] is None
    assert o.horizons["trade"]["cost_kind"].startswith("UNKNOWN")
    # the read model keeps the trade record apart from the price horizons (the page loops over horizons by R)
    d = outcome_dict(db.query(ShOutcome).filter_by(signal_id=win.signal_id).one())
    assert "trade" not in d["horizons"] and d["trade"]["net_r"] == 1.95
    db.close()


def test_the_seven_day_report_keeps_resolved_apart_and_says_preliminary(user_client, client):
    from stockhunter.models import ShAlert, ShCandidate, ShOutcome, ShScanRun
    from stockhunter.outcomes import compute_for
    from stockhunter.readmodel import performance, performance_7d

    db = _db()
    now = _now(30)
    t = now - timedelta(minutes=50)
    run = ShScanRun(run_id="scan-test-rc7", job="scan", tier="REGULAR", session_date=_day(30), started_at=now - timedelta(hours=2),
                    finished_at=now - timedelta(hours=2), status="COMPLETE", counts={"evaluated": 5, "qualified": 2})
    db.add(run)
    for i, (st, reason) in enumerate((("GATE_FAIL", "gate D volume/liquidity: RVOL 1.1 < 1.5"), ("GATE_FAIL", "gate D volume/liquidity: $vol too small"),
                                      ("BLOCKED_DATA", "gate A: bar 40 min old"), ("QUALIFIED", ""), ("QUALIFIED", ""))):
        db.add(ShCandidate(run_id=run.run_id, symbol=f"R7{i}", family="BREAKOUT_RVOL", direction="BUY", status=st, reject_reason=reason,
                           price=10.0, data_ts=t))
    db.commit()
    win = _sig(db, "SH-TEST-RC7-WIN", 30, now, status="COMPLETED", entry_state="TRIGGERED", triggered_at=t, fill_price=100.1,
               status_bar_ts=t + timedelta(minutes=10), result_r=2.0, status_reason="TP2 102.1 hit", tp1_reached=True)
    loss = _sig(db, "SH-TEST-RC7-LOSS", 30, now, direction="SELL", entry=99.9, sl=100.9, tp1=98.9, tp2=97.9, status="COMPLETED",
                entry_state="TRIGGERED", triggered_at=t, fill_price=99.9, status_bar_ts=t + timedelta(minutes=5), result_r=-1.0,
                status_reason="SL 100.9 hit")
    _sig(db, "SH-TEST-RC7-UNF", 30, now, status="EXPIRED", entry_state="EXPIRED", status_bar_ts=t, status_reason="UNFILLED")
    _sig(db, "SH-TEST-RC7-AMB", 30, now, status="COMPLETED", entry_state="TRIGGERED", triggered_at=t, fill_price=100.1, status_bar_ts=t,
         result_r=None, status_reason="AMBIGUOUS")
    _sig(db, "SH-TEST-RC7-WAIT", 30, now)
    _sig(db, "SH-TEST-RC7-OPEN", 30, now, entry_state="TRIGGERED", triggered_at=t, fill_price=100.1)
    # a synthetic winner never counts
    _sig(db, "SH-TEST-RC7-SYN", 30, now, status="COMPLETED", entry_state="TRIGGERED", triggered_at=t, fill_price=100.1,
         status_bar_ts=t + timedelta(minutes=10), result_r=3.0, data_source="synthetic", data_label="SYNTHETIC")
    db.add(ShAlert(signal_id=win.signal_id, event_seq=1, kind="NEW", recipient="operator", status="SENT", text="x"))
    for s_ in (win, loss):
        compute_for(db, s_, now)
    db.commit()
    r = performance_7d(db, now)
    q = r["resolved"]
    assert r["label"].startswith("PRELIMINARY") and r["from"] <= _day(30).isoformat() <= r["to"]
    assert q["n"] == 2 and q["wins"] == 1 and q["losses"] == 1 and q["breakeven"] == 0
    assert q["win_rate_pct"] == 50.0 and q["win_rate_denominator"] == 2 and q["mean_r"] == 0.5 and q["median_r"] == 0.5
    assert q["expectancy_net_r"] == 0.45 and q["n_with_cost_model"] == 2          # (1.95 − 1.05) / 2
    assert q["profit_factor"] is None and "≥ 20" in q["profit_factor_note"]
    assert q["max_drawdown_r"] is None and q["max_drawdown_note"]
    assert q["hits"] == {"TP1": 1, "TP2": 1, "SL": 1} and q["avg_time_to_entry_min"] == 10.0 and q["avg_time_to_outcome_min"] == 7.5
    sg = r["signals"]
    assert sg["qualified"] == 6 and sg["entered"] == 4 and sg["unfilled"] == 1 and sg["waiting"] == 1 and sg["open"] == 1
    assert sg["resolved"] == 2 and sg["ambiguous"] == 1 and sg["alerted_operator_sent"] == 1
    assert r["candidates"]["runs"] == 1 and r["candidates"]["by_status"] == {"GATE_FAIL": 2, "BLOCKED_DATA": 1, "QUALIFIED": 2}
    assert r["candidates"]["rejections_by_gate"] == {"gate D volume/liquidity": 2, "gate A data": 1}
    assert q["by_exit"] == {"SL": 1, "TP2": 1} and q["stop_target_only"]["n"] == 2 and q["stop_target_only"]["win_rate_pct"] == 50.0
    assert r["data_quality"]["blocked_data_candidates"] == 1 and r["data_quality"]["ambiguous_outcomes"] == 1
    fam = r["by"]["family"]["BREAKOUT_RVOL"]
    assert fam["signals"] == 6 and fam["resolved"] == 2 and fam["label"] == "LUCK — n<20"
    assert r["by"]["direction"]["SELL"] == {"signals": 1, "resolved": 1, "wins": 0, "losses": 1, "mean_r": -1.0, "label": fam["label"]}
    assert any("unfilled" in n for n in r["notes"]) and any("synthetic" in n for n in r["notes"])
    # the older summary agrees: entered, non-synthetic rows only
    p = performance(db, _day(30), _day(30))
    assert p["total"]["n"] == 2 and p["total"]["expectancy_r"] == 0.5
    # the page shows the block with the label and n beside the numbers
    page = user_client.get("/stocks/performance")
    assert page.status_code == 200 and "Seven-day report" in page.text and "PRELIMINARY" in page.text and "(n=" in page.text
    db.query(ShOutcome).filter(ShOutcome.signal_id.like("SH-TEST-RC7-%")).delete(synchronize_session=False)
    db.commit()
    db.close()
