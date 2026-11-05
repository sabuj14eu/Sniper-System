"""v5.185 — CRYPTO HUNTER, part 2: STRATEGY and SIGNAL LIFECYCLE (spec §4–§8, §17 "Strategy and signal lifecycle").

A qualified BUY and SELL; a rejected and a no-setup cycle; entry never reached; entry reached then TP1, TP2, the
stop; stop and target in one candle; a gap through the entry or the stop; expiry; invalidation; a repeated scan
that creates no duplicate; a recomputation that preserves the original levels as a REVISION event.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from tests.test_crypto_hunter_5185 import NOW, _db, _rows, _scan, _settings, _wipe


def _cand(symbol, direction, order_type, level, entry, sl, tp1, tp2, price, data_ts, family="PULLBACK_LIMIT", invalidation=None, tick=0.01):
    from cryptohunter.models import ChCandidate

    return ChCandidate(run_id="r", symbol=symbol, family=family, direction=direction, status="QUALIFIED", price=price, data_ts=data_ts, rvol=1.2,
                       entry=entry, sl=sl, tp1=tp1, tp2=tp2, rr=2.5, rr_net=1.8, r_value=abs(entry - sl), order_type=order_type, score=50.0,
                       atr_1h=1.0, atr_15m=0.4, spread_bps=2.0, market_regime="RANGE", trend_4h="BULL" if direction == "BUY" else "BEAR",
                       trend_1h="BULL" if direction == "BUY" else "BEAR",
                       evidence={"family": {"level": level, "invalidation": invalidation if invalidation is not None else sl, "conditions": [], "order_type": order_type},
                                 "levels": {"order_type": order_type}, "cost": {"cost_r": 0.1, "total_bps": 25.0}, "gates": {"verdict": "READY", "gates": []}})


def _open(db, cand, run_id="r1", now=NOW, window_h=4, hold_h=12, tick=0.01):
    from cryptohunter.signals import open_signal

    return open_signal(db, cand, run_id, date(2026, 10, 21), "NEW_YORK", True, "", "test", "LIVE", "cfgv", "uni-1", now,
                       {"entry_window_h": window_h, "max_hold_h": hold_h}, {"revision_threshold_r": 0.25}, tick, 5.0)


def _B(t, o, h, l, c):
    from cryptohunter.provider.base import Candle

    return Candle("X", "5m", t, t + timedelta(minutes=5), o, h, l, c, 10.0, 10.0 * c, 5, 5.0, 5.0 * c)


def _advance(db, sig, candles, now=None):
    from cryptohunter.signals import advance

    return advance(db, sig, candles, "r2", now or (candles[-1].open_time + timedelta(minutes=10)))


def test_a_qualified_buy_and_sell_come_from_the_synthetic_market_with_every_check_on_the_row(client):
    from cryptohunter.models import ChSignal, ChSignalEvent
    from cryptohunter.provider.synthetic import SyntheticProvider

    db = _db()
    _wipe(db)
    run = _scan(db, SyntheticProvider(market="BULL"))
    rows = _rows(db, run)
    sol, link = rows["SOLUSDT"], rows["LINKUSDT"]
    assert sol.status == "QUALIFIED" and sol.direction == "BUY" and sol.family == "PULLBACK_LIMIT" and sol.order_type == "LIMIT"
    assert link.status == "QUALIFIED" and link.direction == "BUY" and link.family == "BREAKOUT_STOP" and link.order_type == "STOP"
    for c in (sol, link):
        g = c.evidence["gates"]
        assert g["verdict"] == "READY" and [x["gate"][0] for x in g["gates"]] == ["A", "B", "C", "D", "E"] and all(x["verdict"] == "PASS" for x in g["gates"])
        assert c.evidence["cost"]["status"] == "OK" and c.rr_net >= 1.5 and c.entry and c.sl and c.tp1 and c.tp2
        assert c.evidence["book"]["status"] == "OK" and c.evidence["family"]["passed"] is True
        sig = db.query(ChSignal).filter_by(signal_id=c.signal_id).one()
        assert sig.status == "NEW" and sig.entry_state == "WAITING_FOR_ENTRY" and sig.executable is False and sig.entry == c.entry and sig.sl == c.sl
        assert sig.expires_at > sig.qualified_at and sig.universe_snapshot_id == run.universe_snapshot_id and sig.config_version == run.config_version
        assert db.query(ChSignalEvent).filter_by(signal_id=sig.signal_id, kind="NEW").count() == 1
    # against the market regime, a SELL is CONFLICT_REVIEW — shown, never a signal
    assert rows["ADAUSDT"].status == "CONFLICT_REVIEW" and rows["ADAUSDT"].direction == "SELL" and rows["ADAUSDT"].signal_id is None
    # SELL setups qualify when the witnesses trend down (market=BEAR); the BUYs become the reviewed ones
    _wipe(db)
    run = _scan(db, SyntheticProvider(market="BEAR"))
    rows = _rows(db, run)
    assert run.witness["market"]["regime"] == "TRENDING_DOWN"
    assert rows["ADAUSDT"].status == "QUALIFIED" and rows["ADAUSDT"].direction == "SELL" and rows["ADAUSDT"].signal_id
    assert rows["DOGEUSDT"].status == "QUALIFIED" and rows["DOGEUSDT"].direction == "SELL" and rows["DOGEUSDT"].order_type == "STOP"
    assert rows["SOLUSDT"].status == "CONFLICT_REVIEW"
    sell = db.query(ChSignal).filter_by(signal_id=rows["ADAUSDT"].signal_id).one()
    assert sell.sl > sell.entry > sell.tp1 > sell.tp2
    db.close()


def test_rejected_rows_and_a_cycle_with_no_qualifying_setup_say_so(client):
    from cryptohunter.models import ChSignal
    from cryptohunter.provider.synthetic import SCENARIO, SyntheticProvider
    from cryptohunter.readmodel import session_cards

    db = _db()
    _wipe(db)
    run = _scan(db, SyntheticProvider())
    rows = _rows(db, run)
    assert rows["XRPUSDT"].status == "CANDIDATE" and rows["XRPUSDT"].reject_reason.startswith("failed:")       # a pair with nothing to do
    assert rows["BTCUSDT"].status == "GATE_FAIL" and "gate E" in rows["BTCUSDT"].reject_reason                # too small a stop for the costs
    assert run.counts["rejected_by"]["candle integrity"] == 2
    # only the witnesses and a flat pair: no setup, no signal, the cards page says NO CARD — a valid outcome
    _wipe(db)
    quiet = [s for s in SCENARIO if s[0] in ("BTCUSDT", "ETHUSDT", "XRPUSDT")]
    run = _scan(db, SyntheticProvider(scenario=quiet))
    assert run.status == "COMPLETE" and run.counts["qualified"] == 0 and db.query(ChSignal).count() == 0
    page = session_cards(db, NOW)
    assert page["pending"] == [] and page["counts"]["pending"] == 0
    db.close()


def test_entry_never_reached_is_unfilled_with_no_result(client):
    from cryptohunter.models import ChSignal, ChSignalEvent

    db = _db()
    _wipe(db)
    t = NOW - timedelta(hours=1)
    sig, ev = _open(db, _cand("LIM", "BUY", "LIMIT", 100.0, 100.1, 99.0, 101.2, 102.85, 101.0, t), window_h=1)
    db.commit()
    assert ev.kind == "NEW" and sig.status == "NEW"
    # the price stays above the limit for the whole window: first ACTIVE, then UNFILLED at the window's end
    candles = [_B(t + timedelta(minutes=5 * i), 101.0, 101.4, 100.6, 101.1) for i in range(1, 14)]
    ev = _advance(db, sig, candles)
    db.commit()
    assert sig.status == "UNFILLED" and sig.entry_state == "UNFILLED" and sig.result_r is None and sig.fill_price is None
    kinds = [e.kind for e in db.query(ChSignalEvent).filter_by(signal_id=sig.signal_id).order_by(ChSignalEvent.seq).all()]
    assert kinds == ["NEW", "ACTIVE", "UNFILLED"]
    assert _advance(db, sig, candles + [_B(t + timedelta(minutes=70), 100.0, 100.2, 98.0, 98.5)]) is None      # terminal: never judged again
    db.close()


def test_entry_reached_then_tp1_then_tp2_and_a_limit_touch_is_not_a_fill(client):
    from cryptohunter.models import ChSignalEvent

    db = _db()
    _wipe(db)
    t = NOW - timedelta(hours=1)
    sig, _ = _open(db, _cand("LIM", "BUY", "LIMIT", 100.0, 100.1, 99.0, 101.2, 102.85, 101.0, t))
    db.commit()
    touch = _B(t + timedelta(minutes=5), 101.0, 101.2, 100.1, 100.6)        # low == the limit: a touch, not a fill
    assert _advance(db, sig, [touch]).kind == "ACTIVE" and sig.entry_state == "WAITING_FOR_ENTRY"
    through = _B(t + timedelta(minutes=10), 100.6, 100.7, 100.05, 100.3)    # traded one tick through: filled at the limit, never better
    ev = _advance(db, sig, [touch, through])
    db.commit()
    assert ev.kind == "TRIGGERED" and sig.status == "TRIGGERED" and sig.fill_price == 100.1 and sig.triggered_at == through.open_time
    tp1 = _B(t + timedelta(minutes=15), 100.3, 101.3, 100.2, 101.1)
    ev = _advance(db, sig, [touch, through, tp1])
    db.commit()
    assert ev.kind == "TP1" and sig.tp1_reached and sig.status == "TRIGGERED"
    tp2 = _B(t + timedelta(minutes=20), 101.1, 102.9, 101.0, 102.7)
    ev = _advance(db, sig, [touch, through, tp1, tp2])
    db.commit()
    assert ev.kind == "COMPLETED" and sig.status == "COMPLETED" and sig.result_r == 2.5 and "TP2" in sig.status_reason
    kinds = [e.kind for e in db.query(ChSignalEvent).filter_by(signal_id=sig.signal_id).order_by(ChSignalEvent.seq).all()]
    assert kinds == ["NEW", "ACTIVE", "TRIGGERED", "TP1", "COMPLETED"]
    db.close()


def test_entry_then_stop_a_gap_through_a_stop_entry_and_the_same_candle_ambiguities(client):
    db = _db()
    _wipe(db)
    t = NOW - timedelta(hours=1)
    # STOP BUY, reached, then the stop: −1 R exactly from the fill
    sig, _ = _open(db, _cand("STP", "BUY", "STOP", 100.0, 100.2, 99.2, 101.2, 102.7, 99.9, t, family="BREAKOUT_STOP", invalidation=100.0))
    db.commit()
    hit = _B(t + timedelta(minutes=5), 99.9, 100.4, 99.8, 100.3)
    assert _advance(db, sig, [hit]).kind == "TRIGGERED" and sig.fill_price == 100.2
    stop = _B(t + timedelta(minutes=10), 100.3, 100.35, 99.1, 99.3)
    ev = _advance(db, sig, [hit, stop])
    db.commit()
    assert ev.kind == "COMPLETED" and sig.result_r == -1.0 and sig.status_reason.startswith("SL")
    # a candle that OPENS past a STOP entry fills at the open (worse), and the recorded R is measured from that fill
    sig2, _ = _open(db, _cand("GAP", "BUY", "STOP", 100.0, 100.2, 99.2, 101.2, 102.7, 99.9, t, family="BREAKOUT_STOP", invalidation=100.0))
    db.commit()
    gap = _B(t + timedelta(minutes=5), 100.6, 100.9, 100.5, 100.8)
    ev = _advance(db, sig2, [gap])
    assert ev.kind == "TRIGGERED" and sig2.fill_price == 100.6 and "filled at the open" in sig2.entry_state_reason
    ev = _advance(db, sig2, [gap, _B(t + timedelta(minutes=10), 100.8, 100.9, 99.0, 99.1)])
    db.commit()
    assert sig2.status == "COMPLETED" and sig2.result_r == -1.4        # (100.6 − 99.2) / 1.0 R: the gap cost is in the number
    # the candle that reaches the entry also reaches the stop: AMBIGUOUS, no result
    sig3, _ = _open(db, _cand("AMB", "BUY", "STOP", 100.0, 100.2, 99.2, 101.2, 102.7, 99.9, t, family="BREAKOUT_STOP", invalidation=100.0))
    db.commit()
    ev = _advance(db, sig3, [_B(t + timedelta(minutes=5), 99.9, 100.5, 99.0, 99.5)])
    db.commit()
    assert ev.kind == "AMBIGUOUS" and sig3.status == "AMBIGUOUS" and sig3.result_r is None and sig3.entry_state == "TRIGGERED"
    # after the fill, stop and target in one candle: AMBIGUOUS, no result, nothing assumed in our favour
    sig4, _ = _open(db, _cand("AMB2", "SELL", "STOP", 100.0, 99.8, 100.8, 98.8, 97.3, 100.1, t, family="BREAKOUT_STOP", invalidation=100.0))
    db.commit()
    f = _B(t + timedelta(minutes=5), 100.1, 100.2, 99.7, 99.75)
    assert _advance(db, sig4, [f]).kind == "TRIGGERED"
    ev = _advance(db, sig4, [f, _B(t + timedelta(minutes=10), 99.75, 100.9, 98.7, 99.0)])
    db.commit()
    assert ev.kind == "AMBIGUOUS" and sig4.result_r is None
    db.close()


def test_invalidation_before_entry_and_expiry_after_entry_are_kept_apart(client):
    from cryptohunter.outcomes import exit_kind

    db = _db()
    _wipe(db)
    t = NOW - timedelta(hours=1)
    # a 5m CLOSE through the invalidation level before the fill: INVALIDATED, UNFILLED, no R
    sig, _ = _open(db, _cand("INV", "BUY", "LIMIT", 100.0, 100.1, 99.0, 101.2, 102.85, 101.0, t))
    db.commit()
    ev = _advance(db, sig, [_B(t + timedelta(minutes=5), 101.0, 101.1, 100.2, 100.5), _B(t + timedelta(minutes=10), 100.5, 100.6, 98.5, 98.9)])
    db.commit()
    # the second candle traded through the limit (low 98.5 < 100.09) before closing through the invalidation — the fill comes first,
    # and the same candle reached the stop: AMBIGUOUS. Use a candle that closes through the invalidation without trading through the limit first:
    _wipe(db)
    sig, _ = _open(db, _cand("INV", "BUY", "LIMIT", 100.0, 100.1, 99.0, 101.2, 102.85, 101.0, t, invalidation=100.5))
    db.commit()
    ev = _advance(db, sig, [_B(t + timedelta(minutes=5), 101.0, 101.1, 100.2, 100.4)])
    db.commit()
    assert ev.kind == "INVALIDATED" and sig.status == "INVALIDATED" and sig.entry_state == "UNFILLED" and sig.result_r is None
    # filled, then neither stop nor target before the max hold: EXPIRED, marked to the close, exit kind EXPIRED_MTM — never pooled with SL/TP2
    sig2, _ = _open(db, _cand("HOLD", "BUY", "LIMIT", 100.0, 100.1, 99.0, 101.2, 102.85, 101.0, t), hold_h=1)
    db.commit()
    fill = _B(t + timedelta(minutes=5), 101.0, 101.0, 100.0, 100.5)
    assert _advance(db, sig2, [fill]).kind == "TRIGGERED"
    flat = [fill] + [_B(t + timedelta(minutes=5 * i), 100.5, 100.9, 100.2, 100.6) for i in range(2, 15)]
    ev = _advance(db, sig2, flat)
    db.commit()
    assert ev.kind == "EXPIRED" and sig2.status == "EXPIRED" and exit_kind(sig2) == "EXPIRED_MTM" and abs(sig2.result_r - 0.455) < 0.01
    db.close()


def test_a_repeated_scan_creates_no_duplicate_and_a_recomputation_is_a_revision_never_applied(client):
    from cryptohunter.models import ChSignal, ChSignalEvent
    from cryptohunter.provider.synthetic import SyntheticProvider

    db = _db()
    _wipe(db)
    run1 = _scan(db, SyntheticProvider())
    n1 = db.query(ChSignal).count()
    assert n1 >= 2
    ids = {s.signal_id for s in db.query(ChSignal).all()}
    run2 = _scan(db, SyntheticProvider(now=NOW + timedelta(minutes=5)), NOW + timedelta(minutes=5))
    assert run2.status == "COMPLETE" and db.query(ChSignal).count() == n1 and {s.signal_id for s in db.query(ChSignal).all()} == ids
    assert db.query(ChSignalEvent).filter(ChSignalEvent.kind == "NEW").count() == n1
    # the same qualification again with moved levels: a REVISION event with original and proposed, accepted False, plan untouched
    sig = db.query(ChSignal).filter_by(symbol="SOLUSDT").first()
    original = (sig.entry, sig.sl, sig.tp1, sig.tp2, sig.created_at, sig.qualified_at)
    moved = _cand("SOLUSDT", "BUY", "LIMIT", sig.level, sig.entry * 1.01, sig.sl * 1.01, sig.tp1 * 1.01, sig.tp2 * 1.01, sig.price_at_qualify, sig.qualified_at + timedelta(minutes=5))
    from cryptohunter.signals import open_signal

    sig2, ev = open_signal(db, moved, "r9", sig.utc_day, "LATE", True, "", "synthetic", "SYNTHETIC", "cfgv", "uni", NOW + timedelta(minutes=10),
                           {"entry_window_h": 4, "max_hold_h": 12}, {"revision_threshold_r": 0.25}, 0.01, None)
    db.commit()
    assert sig2.signal_id == sig.signal_id and ev.kind == "REVISION" and ev.levels["accepted"] is False and ev.levels["active_plan"] == "original"
    assert ev.levels["original"]["entry"] == original[0] and ev.levels["proposed"]["entry"] == moved.entry and ev.levels["reason"]
    db.refresh(sig)
    assert (sig.entry, sig.sl, sig.tp1, sig.tp2, sig.created_at, sig.qualified_at) == original and sig.revisions == 1
    db.close()


def test_the_daily_new_setup_limit_and_the_missed_entry_rule(client):
    from cryptohunter.models import ChSignal
    from cryptohunter.provider.synthetic import SyntheticProvider

    from cryptohunter.config import load_thresholds
    from cryptohunter.models import ChAlert
    from cryptohunter.scanner import run_scan

    db = _db()
    _wipe(db)
    # 2026-10-22 (Shyam): NO daily setup limit — every qualified plan is written and judged on paper for the 7-day review;
    # the ALERT cap (5 NEW-setup alerts per UTC day) is a different rule and still holds
    run = _scan(db, SyntheticProvider(extra_setups=8))
    rows = _rows(db, run)
    assert run.counts["qualified"] >= 6 and run.counts["day_limit"] == 0 and not any(c.status == "DAY_LIMIT" for c in rows.values())
    written = db.query(ChSignal).filter_by(utc_day=date(2026, 10, 21)).count()
    assert written >= 6
    op = db.query(ChAlert).filter(ChAlert.kind == "NEW", ChAlert.recipient == "operator").all()
    assert len(op) == written and sum(1 for a in op if a.status in ("PENDING", "SENT")) == 5 and sum(1 for a in op if a.status == "CAPPED") == written - 5
    # a configured limit still works the old way
    _wipe(db)
    cfg = load_thresholds()
    cfg["limits"] = {**cfg["limits"], "max_new_setups_per_utc_day": 5}
    run = run_scan(db, SyntheticProvider(extra_setups=8), NOW, _settings(), cfg=cfg)
    rows = _rows(db, run)
    assert run.counts["qualified"] + run.counts["day_limit"] >= 6
    assert db.query(ChSignal).filter_by(utc_day=date(2026, 10, 21)).count() == 5 and run.counts["day_limit"] >= 1
    assert all("new-setup limit" in c.reject_reason for c in rows.values() if c.status == "DAY_LIMIT")
    # a LIMIT the price has already passed through, or a STOP the price has already crossed, is MISSED — DO NOT CHASE
    from cryptohunter.families import FamilyResult
    from cryptohunter.levels import compute

    fr = FamilyResult("PULLBACK_LIMIT", "BUY", True, [], "LIMIT", 100.0, 100.1, 99.0, 99.0)
    lv = compute("BUY", fr, 99.5, 1.0, 0.01, {"sl_min_atr1h": 0.4, "sl_max_atr1h": 1.5, "tp1_r": 1, "tp2_r": 2.5, "min_rr": 1.5})
    assert lv.status == "MISSED" and "do not chase" in lv.reason
    fr = FamilyResult("BREAKOUT_STOP", "BUY", True, [], "STOP", 100.0, 100.2, 99.0, 100.0)
    lv = compute("BUY", fr, 100.9, 1.0, 0.01, {"sl_min_atr1h": 0.4, "sl_max_atr1h": 1.5, "tp1_r": 1, "tp2_r": 2.5, "min_rr": 1.5, "max_past_entry_r": 0.0})
    assert lv.status == "MISSED" and "past the STOP" in lv.reason
    lv = compute("BUY", fr, 99.0, 1.0, 0.01, {"sl_min_atr1h": 0.4, "sl_max_atr1h": 1.5, "tp1_r": 1, "tp2_r": 2.5, "min_rr": 1.5, "max_stop_distance_atr1h": 0.75})
    assert lv.status == "WAIT" and "too far" in lv.reason
    lv = compute("BUY", fr, 100.0, 1.0, None, {})
    assert lv.status == "REJECTED" and "tick size unknown" in lv.reason
    db.close()
