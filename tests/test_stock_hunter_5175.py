"""v5.175 — RELEASE A of the strict trade-quality gate (docs/STOCK_HUNTER_QUALITY_GATE_PLAN.md):
a setup is a PLAN until a later closed bar reaches its entry; DY is MISSED by arithmetic; FTAI's
kind of row is UNFILLED with no R; three NEW alerts a day across the scanner; no level-update
messages; every row and alert says DELAYED and how old its bar is.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from tests.test_stock_hunter_5162 import _B, _db, _day, _now, _settings


def test_dy_is_missed_by_arithmetic_and_a_passed_target_rejects():
    from stockhunter.config import load_thresholds
    from stockhunter.levels import compute

    lcfg = load_thresholds()["levels"]
    assert float(lcfg["max_past_entry_r"]) == 0.0
    # DY 2026-10-21 09:50: SELL, trigger (20d low) 245.80, structure high 249.82, price 240.60, daily ATR 9.5
    lv = compute("SELL", 245.80, 249.82, 240.60, 9.5, lcfg)
    assert lv.status == "MISSED" and "R past entry" in lv.reason and "do not chase" in lv.reason
    assert lv.entry == pytest.approx(245.33, abs=0.02)
    # the same setup with the price still above the entry is a plan
    assert compute("SELL", 245.80, 249.82, 246.10, 9.5, lcfg).status == "OK"
    # a BUY whose price already sits beyond TP1 is MISSED whatever the ATR (target passed before entry)
    lv = compute("BUY", 100.0, 99.0, 101.9, 2.0, {**lcfg, "max_past_entry_r": 5.0, "chase_guard_atr1d": 5.0})
    assert lv.status == "MISSED" and "beyond TP1" in lv.reason
    # AVEX's protection stays: far past the entry in ATR terms is MISSED by the first guard
    assert compute("SELL", 12.0, 12.5, 9.8, 0.6, lcfg).status == "MISSED"


def test_a_plan_is_not_a_trade_until_a_bar_reaches_the_entry(client):
    from stockhunter.models import ShSignal, ShSignalEvent
    from stockhunter.signals import advance

    db = _db()
    now = _now(19)
    q = now - timedelta(hours=1)

    def mk(sid, direction, entry, sl, tp1, tp2, trigger, price, expires=None):
        s = ShSignal(signal_id=sid, symbol="T", family="BREAKOUT_RVOL", direction=direction, session_date=_day(19),
                     qualified_at=q, trigger_level=trigger, entry=entry, sl=sl, tp1=tp1, tp2=tp2, rr=2.0,
                     r_value=abs(entry - sl), price_at_qualify=price, evidence={}, alert_eligible=True,
                     entry_state="WAITING_FOR_ENTRY", expires_at=expires or (q + timedelta(minutes=60)), data_label="SYNTHETIC")
        db.add(s)
        db.add(ShSignalEvent(signal_id=sid, seq=1, kind="NEW"))
        db.commit()
        return s

    t = q + timedelta(minutes=5)
    # FTAI's shape: SELL STOP below the price; the bars never reach it, the "stop" level is touched → nothing happens
    s1 = mk("SH-TEST-A1", "SELL", 165.30, 167.77, 162.84, 160.37, 165.80, 166.17)
    assert advance(db, s1, [_B(t, 166.2, 167.9, 165.5, 165.7)], "r", now, False) is None
    assert s1.status == "ACTIVE" and s1.entry_state == "WAITING_FOR_ENTRY" and s1.result_r is None
    # ...and the session ends: EXPIRED, UNFILLED, no R
    ev = advance(db, s1, [_B(t + timedelta(minutes=5), 166.5, 167.0, 165.6, 166.0)], "r", now, True)
    assert ev.kind == "EXPIRED" and s1.entry_state == "EXPIRED" and s1.result_r is None and "UNFILLED" in s1.status_reason
    # a bar that reaches the entry → TRIGGERED with a simulated fill at the entry; then the stop on a LATER bar
    s2 = mk("SH-TEST-A2", "BUY", 100.1, 99.1, 101.1, 102.1, 100.0, 99.9)
    ev = advance(db, s2, [_B(t, 99.9, 100.3, 99.8, 100.2)], "r", now, False)
    assert ev.kind == "TRIGGERED" and s2.entry_state == "TRIGGERED" and s2.fill_price == 100.1 and s2.triggered_at == t
    assert s2.status == "ACTIVE"
    ev = advance(db, s2, [_B(t, 99.9, 100.3, 99.8, 100.2), _B(t + timedelta(minutes=5), 100.2, 100.4, 99.0, 99.2)], "r", now, False)
    assert ev.kind == "COMPLETED" and s2.result_r == -1.0
    # a gap past the entry fills at the open
    s3 = mk("SH-TEST-A3", "BUY", 50.0, 49.0, 51.0, 52.0, 49.9, 49.8)
    ev = advance(db, s3, [_B(t, 50.6, 50.9, 50.4, 50.7)], "r", now, False)
    assert ev.kind == "TRIGGERED" and s3.fill_price == 50.6 and "gap" in s3.entry_state_reason
    # entry and stop inside one bar → AMBIGUOUS, no result claimed
    s4 = mk("SH-TEST-A4", "BUY", 20.0, 19.5, 20.5, 21.0, 19.9, 19.8)
    ev = advance(db, s4, [_B(t, 19.8, 20.2, 19.3, 19.6)], "r", now, False)
    assert ev.kind == "COMPLETED" and "AMBIGUOUS" in s4.status_reason and s4.result_r is None and s4.entry_state == "TRIGGERED"
    # a close back through the trigger before the entry → INVALIDATED, UNFILLED, no R
    s5 = mk("SH-TEST-A5", "BUY", 30.1, 29.6, 30.6, 31.1, 30.0, 30.0)
    ev = advance(db, s5, [_B(t, 30.0, 30.05, 29.7, 29.8)], "r", now, False)
    assert ev.kind == "INVALIDATED" and s5.entry_state == "INVALIDATED" and s5.result_r is None
    # the entry window: a bar at/after expires_at closes it unfilled
    s6 = mk("SH-TEST-A6", "BUY", 40.1, 39.6, 40.6, 41.1, 40.0, 39.9, expires=q + timedelta(minutes=10))
    ev = advance(db, s6, [_B(q + timedelta(minutes=10), 39.9, 40.0, 39.8, 39.9)], "r", now, False)
    assert ev.kind == "EXPIRED" and "entry window ended" in s6.status_reason
    db.close()


def test_legacy_rows_are_classified_beside_their_untouched_record(client):
    from stockhunter.bars import upsert_bars
    from stockhunter.models import ShSignal, ShSignalEvent
    from stockhunter.provider.base import Bar
    from stockhunter.signals import advance, reclassify_closed_legacy

    db = _db()
    now = _now(20)
    q = now - timedelta(hours=1)
    # a closed legacy row (no entry_state) that reported −1 R although its SELL entry was never reached
    old = ShSignal(signal_id="SH-TEST-LEG1", symbol="LEG", family="VOLATILITY_EXPANSION", direction="SELL", session_date=_day(20),
                   qualified_at=q, trigger_level=165.8, entry=165.30, sl=167.77, tp1=162.84, tp2=160.37, rr=2.0, r_value=2.47,
                   price_at_qualify=166.17, evidence={}, status="COMPLETED", status_reason="SL 167.77 hit (bar low/high)",
                   status_bar_ts=q + timedelta(minutes=10), result_r=-1.0)
    db.add(old)
    db.add(ShSignalEvent(signal_id=old.signal_id, seq=1, kind="NEW"))
    db.commit()
    upsert_bars(db, [Bar("LEG", "5m", q + timedelta(minutes=5 * i), 166.2 + i * .3, 167.9 + i * .3, 165.5 + i * .3, 167.5, 100, None, None)
                     for i in range(3)], "synthetic")
    db.commit()
    assert reclassify_closed_legacy(db, now, "r") == 1
    db.refresh(old)
    assert old.entry_state == "UNFILLED_LEGACY" and old.status == "COMPLETED" and old.result_r == -1.0   # record untouched
    assert db.query(ShSignalEvent).filter_by(signal_id=old.signal_id, kind="RECLASSIFIED").count() == 1
    assert reclassify_closed_legacy(db, now, "r") == 0            # once
    # an ACTIVE legacy row is classified on its next advance, from stored bars
    act = ShSignal(signal_id="SH-TEST-LEG2", symbol="LEG", family="BREAKOUT_RVOL", direction="BUY", session_date=_day(20),
                   qualified_at=q, trigger_level=10.0, entry=10.1, sl=9.6, tp1=10.6, tp2=11.1, rr=2.0, r_value=0.5,
                   price_at_qualify=10.0, evidence={}, alert_eligible=True)
    db.add(act)
    db.add(ShSignalEvent(signal_id=act.signal_id, seq=1, kind="NEW"))
    db.commit()
    ev = advance(db, act, [_B(q + timedelta(minutes=5), 10.0, 10.05, 9.95, 10.0)], "r", now, False)
    assert ev.kind == "RECLASSIFIED" and act.entry_state == "WAITING_FOR_ENTRY" and act.status == "ACTIVE"
    db.close()


def test_three_new_alerts_a_day_across_the_scanner_and_updates_are_never_capped_or_repeated(client):
    from stockhunter.alerts import enqueue
    from stockhunter.models import ShAlert, ShSignal, ShSignalEvent
    from stockhunter.signals import add_event

    db = _db()
    now = _now(21)
    s = _settings()
    sigs = []
    for i in range(4):
        sg = ShSignal(signal_id=f"SH-TEST-CAP{i}", symbol=f"C{i}", family="BREAKOUT_RVOL", direction="BUY", session_date=_day(21),
                      qualified_at=now - timedelta(minutes=10), trigger_level=10, entry=10.1, sl=9.6, tp1=10.6, tp2=11.1, rr=2.0,
                      r_value=0.5, price_at_qualify=10.0, evidence={"family": {"conditions": []}, "metrics": {}}, alert_eligible=True,
                      entry_state="WAITING_FOR_ENTRY", data_label="SYNTHETIC", data_age_min=7.0, created_at=now,
                      expires_at=now + timedelta(minutes=50))
        db.add(sg)
        db.flush()
        ev = add_event(db, sg, "NEW", "qualified", sg.qualified_at, "r", now)
        out = enqueue(db, sg, ev, now, s)
        sigs.append((sg, ev))
        assert out["pending" if i < 3 else "capped"] == 1
    op = db.query(ShAlert).filter(ShAlert.recipient == "operator", ShAlert.kind == "NEW", ShAlert.signal_id.like("SH-TEST-CAP%"))
    assert op.filter(ShAlert.status == "PENDING").count() == 3 and op.filter(ShAlert.status == "CAPPED").count() == 1
    # the alert text says what the data is and how old
    text = op.filter(ShAlert.status == "PENDING").first().text
    assert "WAIT FOR ENTRY" in text and "BUY STOP" in text and "SYNTHETIC" in text and "data age 7.0 min" in text
    assert "INFORMATION ONLY" in text and "no order is placed" in text
    # a level-move UPDATE is recorded as an event and never messaged
    sg0, _ = sigs[0]
    upd = add_event(db, sg0, "UPDATE", "levels moved", sg0.qualified_at, "r", now)
    assert enqueue(db, sg0, upd, now, s) == {"pending": 0, "capped": 0, "duplicate": 0, "skipped": 1}
    # TRIGGERED on an alerted setup goes out even though the day's NEW cap is spent; a second enqueue is a duplicate
    trig = add_event(db, sg0, "TRIGGERED", "entry reached", sg0.qualified_at, "r", now)
    assert enqueue(db, sg0, trig, now, s)["pending"] == 1
    assert enqueue(db, sg0, trig, now, s)["duplicate"] == 1
    # the CAPPED setup was never alerted, so its lifecycle update goes nowhere
    sg3, _ = sigs[3]
    trig3 = add_event(db, sg3, "TRIGGERED", "entry reached", sg3.qualified_at, "r", now)
    assert enqueue(db, sg3, trig3, now, s)["pending"] == 0
    db.close()


def test_rows_and_pages_say_the_decision_and_the_data_label(user_client, client):
    from stockhunter.models import ShSignal
    from stockhunter.provider.synthetic import SyntheticProvider
    from stockhunter.readmodel import decision_of, signal_dict
    from stockhunter.scanner import data_label_of, run_scan

    db = _db()
    now = _now(22)
    p = SyntheticProvider(now=now)
    assert data_label_of(p) == "SYNTHETIC"
    run = run_scan(db, p, now, _settings(alert_on_synthetic=False))
    assert run.status == "COMPLETE" and run.counts["qualified"] >= 1
    sg = db.query(ShSignal).filter(ShSignal.session_date == _day(22)).first()
    assert sg.entry_state == "WAITING_FOR_ENTRY" and sg.data_label == "SYNTHETIC" and sg.data_age_min is not None and sg.expires_at
    d = signal_dict(sg, now)
    # 5.182: a signal whose gates A–F all passed reads READY FOR REVIEW; one created without that reads WAIT FOR ENTRY
    expected = "READY FOR REVIEW" if ((sg.evidence or {}).get("gates") or {}).get("verdict") == "READY" else "WAIT FOR ENTRY"
    assert d["decision"] == expected and d["order_type"] in ("BUY STOP", "SELL STOP", "BUY LIMIT", "SELL LIMIT") and d["result_valid"] is False
    sg.entry_state, sg.status, sg.result_r = "UNFILLED_LEGACY", "COMPLETED", -1.0
    assert decision_of(sg) == "CLOSED — ENTRY NEVER VERIFIED" and signal_dict(sg, now)["result_note"].startswith("UNFILLED")
    sg.entry_state, sg.status, sg.result_r = "WAITING_FOR_ENTRY", "ACTIVE", None
    db.commit()
    page = user_client.get("/stocks/signals?days=30").text
    assert ("WAIT FOR ENTRY" in page or "READY FOR REVIEW" in page) and "SYNTHETIC" in page
    assert user_client.get(f"/stocks/signal/{sg.signal_id}").status_code == 200
    # the scanner's own label for the free feed
    class Alp:
        name, delay_min, feed = "alpaca", 15, "sip"
    assert data_label_of(Alp()) == "DELAYED"
    Alp.delay_min, Alp.feed = 0, "iex"
    assert data_label_of(Alp()) == "REAL-TIME (IEX only)"
    db.close()


def test_the_pending_order_card_is_one_page_of_the_signals_own_numbers(user_client, client):
    """5.176 — the card a human reads before placing an order BY HAND; never an order."""
    from stockhunter.models import ShSignal
    from stockhunter.readmodel import trade_card

    db = _db()
    now = _now(22)
    sg = db.query(ShSignal).filter(ShSignal.session_date == _day(22)).first()
    assert sg is not None, "the 5.175 page test scans day 22 first"
    d = trade_card(db, sg.signal_id, now)
    c = d["card"]
    assert c["order_type"] in ("BUY STOP", "SELL STOP") and c["risk_per_share"] > 0 and c["tp2_r"] == pytest.approx(2.0, abs=0.05)
    assert c["rr_after_costs"] is None and "release B" in c["rr_after_costs_note"]
    assert any("CLOSES back through" in x for x in c["cancel_if"]) and ("NOT VERIFIED" in c["news_status"] or "NOT CHECKED" in c["news_status"])
    assert c["broker_name"] == "IC Markets EU MT5"
    # stale now → the decision is BLOCKED, the plan is not presented as current
    late = trade_card(db, sg.signal_id, now + timedelta(hours=2))["card"]
    assert late["stale_now"] and late["decision"].startswith("BLOCKED")
    page = user_client.get(f"/stocks/signal/{sg.signal_id}/card")
    assert page.status_code == 200
    for word in ("INFORMATION ONLY", "NOT AN ORDER", "PENDING-ORDER PLAN", "DECISION:", "Cancel / invalid if", "never real time"):
        assert word in page.text, word
    assert user_client.get("/stocks/signal/SH-NOPE/card").status_code == 200
    assert trade_card(db, "SH-NOPE", now) is None
    db.close()


def test_the_session_page_lists_todays_cards_alerted_first_and_never_synthetic(user_client, client):
    """5.177 — one page of the session's pending-order cards; zero cards is a valid day."""
    from stockhunter.models import ShSignal
    from stockhunter.readmodel import session_cards

    db = _db()
    now = _now(22)
    sg = db.query(ShSignal).filter(ShSignal.session_date == _day(22)).first()
    assert sg is not None
    p = session_cards(db, now)
    assert p["session_date"] == _day(22).isoformat() and p["counts"]["session_signals"] == 0   # synthetic rows never make a card
    sg.data_source, sg.data_label = "fixture-pretend", "DELAYED"     # a synthetic label never qualifies as pending
    db.commit()
    p = session_cards(db, now)
    assert p["counts"]["session_signals"] >= 1 and p["all_cards"][0]["chain"][0]["kind"] == "NEW" and "card" in p["all_cards"][0]
    assert p["all_cards"][0]["valid"] and p["counts"]["pending"] == len(p["pending"]) >= 1
    # a card that is no longer valid disappears (stays in the ledger; ?all=1 shows it)
    late = session_cards(db, now + timedelta(hours=3))
    assert late["counts"]["pending"] == 0 and late["pending"] == [] and late["counts"]["gone"] >= 1
    assert len(session_cards(db, now + timedelta(hours=3), show_all=True)["gone"]) >= 1
    # the page reads the REAL current session (not the test day): it renders, and says NO CARD or lists cards
    r = user_client.get("/stocks/cards")
    assert r.status_code == 200 and "Pending-order cards" in r.text and "not an automatic order" in r.text
    assert ("NO CARD" in r.text) or ("decision chain" in r.text)
    sg.data_source = "synthetic"
    db.commit()
    assert session_cards(db, now)["counts"]["session_signals"] == 0
    db.close()


# ── 5.178: the session page after Shyam's review of the first real day ──

def _sig(db, sid, now, **kw):
    from stockhunter.models import ShSignal, ShSignalEvent

    base = dict(signal_id=sid, symbol=sid[-4:], family="VOLATILITY_EXPANSION", direction="BUY", session_date=now.date(),
                qualified_at=now - timedelta(minutes=12), trigger_level=10.0, entry=10.1, sl=9.6, tp1=10.6, tp2=11.1, rr=2.0,
                r_value=0.5, price_at_qualify=10.0, evidence={"metrics": {"atr_1d": 1.0}, "family": {"conditions": []}},
                alert_eligible=True, entry_state="WAITING_FOR_ENTRY", data_label="DELAYED", data_age_min=7.0,
                created_at=now - timedelta(minutes=6), expires_at=now + timedelta(minutes=48), data_source="fixture-pretend",
                provider_delay_min=15, score=50.0)
    base.update(kw)
    s = ShSignal(**base)
    db.add(s)
    db.flush()
    db.add(ShSignalEvent(signal_id=sid, seq=1, kind="NEW", bar_ts=base["qualified_at"], created_at=base["created_at"]))
    db.commit()
    return s


def _run(db, now, status="COMPLETE", data_age_min=12):
    from stockhunter.models import ShScanRun

    r = ShScanRun(run_id=f"scan-test-{int(now.timestamp())}-{status}", job="scan", started_at=now - timedelta(minutes=2),
                  finished_at=now - timedelta(minutes=1), status=status, reason="" if status == "COMPLETE" else "fault: test",
                  data_ts=now - timedelta(minutes=data_age_min), counts={"qualified": 1}, provider={"name": "alpaca", "delay_min": 15},
                  config_version="c", rule="r")
    db.add(r)
    db.commit()
    return r


def test_session_page_pending_eligibility_cases(client, user_client):
    """Shyam's cases: fresh valid pending · entry reached · target reached · expired · stale · unknown data ·
    missing expiry · refresh failure · the best-N cap. Every non-pending card names why."""
    from stockhunter.readmodel import session_cards

    db = _db()
    now = _now(24, hour_et=11, minute=0)
    _run(db, now)
    fresh = _sig(db, "SH-TEST-P-FRSH", now)
    reached = _sig(db, "SH-TEST-P-RCHD", now, entry_state="TRIGGERED", triggered_at=now - timedelta(minutes=10), fill_price=10.1)
    target = _sig(db, "SH-TEST-P-TGT1", now, tp1_reached=True)
    expired = _sig(db, "SH-TEST-P-EXPD", now, expires_at=now - timedelta(minutes=1))
    stale = _sig(db, "SH-TEST-P-STAL", now, qualified_at=now - timedelta(minutes=40))
    unknown = _sig(db, "SH-TEST-P-UNKN", now, data_label=None)
    nowindow = _sig(db, "SH-TEST-P-NOWN", now, expires_at=None)
    closed = _sig(db, "SH-TEST-P-CLSD", now, status="EXPIRED", entry_state="EXPIRED", status_reason="window ended — UNFILLED")
    p = session_cards(db, now)
    by = {c["signal_id"]: c for c in p["all_cards"]}
    assert by[fresh.signal_id]["valid"] and p["pending"][0]["signal_id"] == fresh.signal_id and p["counts"]["pending"] == 1
    assert "in progress" in by[reached.signal_id]["pending_block"] and p["in_progress"][0]["signal_id"] == reached.signal_id
    assert "target was already reached" in by[target.signal_id]["pending_block"]
    assert "window ended" in by[expired.signal_id]["pending_block"]
    assert "too stale" in by[stale.signal_id]["pending_block"]
    assert "UNKNOWN" in by[unknown.signal_id]["pending_block"]
    assert "no expiry window" in by[nowindow.signal_id]["pending_block"]
    assert by[closed.signal_id]["pending_block"].startswith("EXPIRED")
    assert p["counts"]["session_signals"] == 8 and p["counts"]["gone"] == 6 and p["run"]["ok"]
    # the best-N cap: six fresh plans → four pending by score, the rest named as beyond the cap
    for i, sc in enumerate((90, 80, 70, 60, 55)):
        _sig(db, f"SH-TEST-P-CAP{i}", now, score=sc)
    p = session_cards(db, now)
    assert p["counts"]["pending"] == 4 and [c["score"] for c in p["pending"]] == [90, 80, 70, 60]
    assert sum(1 for c in p["all_cards"] if "beyond the best 4" in c["pending_block"]) == 2
    # refresh failure: the last scan INCOMPLETE → nothing pending, the reason on every card and the page
    _run(db, now + timedelta(minutes=5), status="INCOMPLETE")
    p = session_cards(db, now + timedelta(minutes=5))
    assert p["counts"]["pending"] == 0 and not p["run"]["ok"] and all("refresh failure" in c["pending_block"] for c in p["all_cards"])
    # a COMPLETE scan whose data is old is a refresh failure too (a completed scan is not current quotes)
    _run(db, now + timedelta(minutes=6), status="COMPLETE", data_age_min=60)
    assert session_cards(db, now + timedelta(minutes=6))["run"]["reason"].startswith("last scan's data is")
    r = user_client.get("/stocks/cards")
    assert r.status_code == 200 and "PENDING" in r.text and "not a fill record" in r.text
    # the fake runs would become the screener's "latest run" for later tests: remove them
    from stockhunter.models import ShScanRun
    db.query(ShScanRun).filter(ShScanRun.run_id.like("scan-test-%")).delete(synchronize_session=False)
    db.commit()
    db.close()


def test_ambiguous_candle_sequencing_never_guesses(client):
    from stockhunter.signals import advance

    db = _db()
    now = _now(25)
    q = now - timedelta(hours=1)
    s = _sig(db, "SH-TEST-P-AMBG", now, entry_state="TRIGGERED", triggered_at=q, qualified_at=q, session_date=now.date())
    # one bar touches the stop (9.6) and TP1 (10.6): AMBIGUOUS, no R
    ev = advance(db, s, [_B(q + timedelta(minutes=5), 10.1, 10.7, 9.5, 10.0)], "r", now, False)
    assert ev.kind == "COMPLETED" and "AMBIGUOUS" in s.status_reason and s.result_r is None
    s2 = _sig(db, "SH-TEST-P-CLR1", now, entry_state="TRIGGERED", triggered_at=q, qualified_at=q, session_date=now.date())
    # a bar that only reaches TP1, then a bar that only hits the stop: clear sequence, result −1 R
    assert advance(db, s2, [_B(q + timedelta(minutes=5), 10.1, 10.65, 10.0, 10.5)], "r", now, False).kind == "TP1"
    ev = advance(db, s2, [_B(q + timedelta(minutes=5), 10.1, 10.65, 10.0, 10.5), _B(q + timedelta(minutes=10), 10.5, 10.55, 9.5, 9.7)], "r", now, False)
    assert ev.kind == "COMPLETED" and s2.result_r == -1.0
    db.close()
