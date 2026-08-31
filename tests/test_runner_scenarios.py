"""v4.88 — the five runner situations Shyam ordered tested, walked bar
by bar as a SELL runner (entry 100, risk 1, TP1 long since traded).

1. Huge event trend — stays alive and trails.
2. Trend → 3-bar weakening → resumes — PROTECT_TIGHT must not choke it.
3. TP1 → ≥2R → immediate reversal — exits correctly.
4. Whipsaw around structure — no state churn, wicks never trigger.
5. Normal non-event trend — identical behaviour with an empty calendar.
"""
from datetime import timedelta

from app.database import SessionLocal
from app.models.trading import Candle, EconomicEvent, Trade
from app.models.user import utcnow
from app.services.mgmt import _runner_state, shadow_trail_candidate

SYM = "RNW"
NOW = utcnow().replace(second=0, microsecond=0)
EV = {"TP1_REACHED": NOW, "max_r": 3.0}


def _trade():
    return Trade(user_id=1, symbol=SYM, direction="SELL", status="open",
                 entry_price=100.0, open_time=NOW - timedelta(hours=12))


def _walk(db, bars, start_at=10):
    """Store the full path, then classify at every step from `start_at`
    bars onward — each step sees only the bars closed by its own now."""
    db.query(Candle).filter_by(symbol=SYM).delete()
    t0 = NOW - timedelta(minutes=15 * (len(bars) + 1))
    for i, (o, h, l, c) in enumerate(bars):
        db.add(Candle(symbol=SYM, tf="15m", ts=t0 + timedelta(minutes=15 * i),
                      open=o, high=h, low=l, close=c))
    db.commit()
    trade = _trade()
    states = []
    for k in range(start_at, len(bars) + 1):
        step_now = t0 + timedelta(minutes=15 * k) + timedelta(minutes=15)
        r = _runner_state(db, trade, "SELL", EV, step_now)
        trail = shadow_trail_candidate(db, trade, "SELL", 100.0, 102.0,
                                       EV, step_now)
        states.append((r["state"] if r else None,
                       trail["candidate_sl"] if trail else None))
    return states


def _dn(c):        # a clean falling bar closing at c
    return (c + 0.6, c + 0.9, c - 0.2, c)


def _flat(c):      # a pause bar around c — holds ABOVE the prior low
    return (c, c + 0.4, c - 0.1, c + 0.1)


def test_1_huge_trend_stays_alive_and_the_trail_follows(client):
    db = SessionLocal()
    try:
        bars = [_dn(100 - i * 1.5) for i in range(16)]   # relentless fall
        states = _walk(db, bars)
        assert all(s == "TREND_CONTINUING" for s, _ in states)
        trails = [t for _, t in states if t is not None]
        # the trail candidate only ever RATCHETS DOWN for a SELL —
        # following the run, never widening back up
        assert all(b <= a for a, b in zip(trails, trails[1:]))
    finally:
        db.query(Candle).filter_by(symbol=SYM).delete()
        db.commit()
        db.close()


def test_2_pause_then_resume_protect_tight_does_not_choke_the_winner(client):
    db = SessionLocal()
    try:
        fall = [_dn(100 - i * 1.5) for i in range(10)]    # to ~86.5
        pause = [_flat(86.8), _flat(86.9), _flat(86.7)]   # 3-bar stall, no new low
        resume = [_dn(85.0), _dn(83.5)]                   # fresh lows
        states = _walk(db, fall + pause + resume, start_at=10)
        seq = [s for s, _ in states]
        # the stall is SEEN (weakening appears) …
        assert "TREND_WEAKENING" in seq
        # … the resume re-earns CONTINUING …
        assert seq[-1] == "TREND_CONTINUING"
        # … and at no point did the pause read as a reversal: the tight
        # trail protected without choking the winner
        assert "TREND_REVERSAL" not in seq
        # during weakening the tight 3-bar trail sits ABOVE the pause —
        # the resume runs away from it, not into it
        tight = shadow_trail_candidate(
            db, _trade(), "SELL", 100.0, 102.0, EV,
            NOW, bars_n=3)
        assert tight and tight["candidate_sl"] > 83.5
    finally:
        db.query(Candle).filter_by(symbol=SYM).delete()
        db.commit()
        db.close()


def test_3_immediate_reversal_after_2r_exits(client):
    db = SessionLocal()
    try:
        fall = [_dn(100 - i * 0.5) for i in range(9)]     # to ~96 (>2R hit)
        # one decisive bar CLOSING above the prior 6-bar structure
        spike = [(96.0, 100.2, 95.8, 99.8)]   # closes above prior swing
        states = _walk(db, fall + spike, start_at=9)
        assert states[-1][0] == "TREND_REVERSAL"
        # and through the full envelope the action is EXIT_RUNNER
        from app.services.mgmt import assess_position

        uid = 1
        t = Trade(user_id=uid, symbol=SYM, direction="SELL", status="open",
                  ticket="RNW-3", entry_price=100.0, sl=102.0, tp=99.0,
                  open_time=NOW - timedelta(hours=12))
        db.add(t)
        db.commit()
        msg = assess_position(db, t, now=NOW + timedelta(minutes=30))
        assert msg["state"] == "TREND_REVERSAL"
        assert msg["action"] == "EXIT_RUNNER"
        assert "invalidated" in " ".join(msg["why"]).lower()
        db.delete(t)
        db.commit()
    finally:
        db.query(Trade).filter_by(symbol=SYM).delete()
        db.query(Candle).filter_by(symbol=SYM).delete()
        db.commit()
        db.close()


def test_4_whipsaw_around_structure_does_not_churn_states(client):
    db = SessionLocal()
    try:
        fall = [_dn(100 - i * 1.5) for i in range(10)]    # to ~86.5
        # oscillation UNDER the prior swing: wicks poke up toward it,
        # closes stay inside; no new lows either
        whip = [(86.8, 88.2, 86.5, 86.8), (86.8, 88.4, 86.6, 86.7),
                (86.7, 88.3, 86.5, 86.9), (86.9, 88.1, 86.6, 86.6),
                (86.6, 88.2, 86.5, 86.8)]
        states = _walk(db, fall + whip, start_at=11)
        seq = [s for s, _ in states]
        # wicks toward structure NEVER read as reversal (closes decide)
        assert "TREND_REVERSAL" not in seq
        # no churn: one CONTINUING→WEAKENING hand-off is a measured fact
        # (the stall registering); flapping back and forth would be
        # noise. Once WEAKENING begins it HOLDS through the whipsaw.
        first_weak = seq.index("TREND_WEAKENING")
        assert set(seq[first_weak:]) == {"TREND_WEAKENING"}, seq
    finally:
        db.query(Candle).filter_by(symbol=SYM).delete()
        db.commit()
        db.close()


def test_5_normal_trend_without_any_event_behaves_identically(client):
    from tests.test_macro_freshness import _clean_events

    db = SessionLocal()
    try:
        with _clean_events(db):                 # calendar EMPTY
            assert db.query(EconomicEvent).count() == 0
            bars = [_dn(100 - i * 1.2) for i in range(14)]
            states = _walk(db, bars)
            assert all(s == "TREND_CONTINUING" for s, _ in states)
        # the classifier reads bars and position facts only — an event
        # feed is not among its inputs, so news presence/absence cannot
        # change management behaviour (asserted at the source too)
        import inspect

        src = inspect.getsource(_runner_state)
        assert "EconomicEvent" not in src and "news" not in src.lower()
    finally:
        db.query(Candle).filter_by(symbol=SYM).delete()
        db.commit()
        db.close()


def test_v489_replay_compares_a_and_b_without_calling_either_better(client):
    """One synthetic closed SELL runner: TP1 traded, ran to ~6R, then a
    reversal bar. The replay must produce the ten ordered facts and a
    verdict that refuses the word 'better' under the floor."""
    from app.services.decision_log import runner_replay

    db = SessionLocal()
    try:
        db.query(Candle).filter_by(symbol=SYM).delete()
        db.query(Trade).filter_by(symbol=SYM).delete()
        t0 = NOW - timedelta(hours=8)
        closes = [100 - i * 0.8 for i in range(16)]      # SELL runner
        closes += [96.5]                                  # reversal close
        for i, c in enumerate(closes):
            db.add(Candle(symbol=SYM, tf="15m",
                          ts=t0 + timedelta(minutes=15 * i),
                          open=c + 0.5, high=c + 0.8, low=c - 0.2, close=c))
        t = Trade(user_id=1, symbol=SYM, direction="SELL", status="closed",
                  ticket="RNW-RE", entry_price=100.0, sl=101.0, tp=99.0,
                  exit_price=96.5, open_time=t0,
                  close_time=t0 + timedelta(minutes=15 * len(closes)))
        db.add(t)
        db.commit()
        rep = runner_replay(db, days=2)
        assert rep["label"] == "COUNTERFACTUAL"
        row = next(r for r in rep["rows"] if r["ticket"] == "RNW-RE")
        # the ten ordered facts all present
        for k in ("tp1_at", "mfe_after_tp1_r", "mae_after_tp1_r",
                  "dur_continuing", "dur_weakening", "reversal_seen",
                  "trail_candidates", "hyp_exit_px", "runner_r", "fixed_r"):
            assert k in row, k
        # B captured more than the 1R fixed ladder on this runner
        assert row["fixed_r"] == 1.0
        assert row["runner_r"] > row["fixed_r"]
        # and the verdict refuses to conclude under the floor
        assert "CANNOT SEPARATE" in rep["verdict"]
        assert "better" not in rep["verdict"].split("CANNOT")[0]
    finally:
        db.query(Trade).filter_by(symbol=SYM).delete()
        db.query(Candle).filter_by(symbol=SYM).delete()
        db.commit()
        db.close()


def test_v489_runner_card_shows_broker_and_shadow_stops_apart(user_client, client):
    """CRITICAL rail: the card must render BROKER STOP and SHADOW
    CANDIDATE as separate labelled numbers with SUGGESTION ONLY."""
    from tests.test_scanner import _post_candles

    db = SessionLocal()
    try:
        db.query(Candle).filter_by(symbol=SYM).delete()
        db.query(Trade).filter_by(symbol=SYM).delete()
        # falling bars ending recently, so the classifier sees a live runner
        t0 = NOW - timedelta(hours=4)
        for i in range(14):
            c = 100 - i * 1.0
            db.add(Candle(symbol=SYM, tf="15m",
                          ts=t0 + timedelta(minutes=15 * i),
                          open=c + 0.5, high=c + 0.8, low=c - 0.2, close=c))
        uid = db.execute(__import__("sqlalchemy").text(
            "select id from users limit 1")).scalar()
        t = Trade(user_id=uid, symbol=SYM, direction="SELL", status="open",
                  ticket="RNW-CARD", entry_price=100.0, sl=102.0, tp=99.0,
                  open_time=t0)
        db.add(t)
        db.commit()
        page = user_client.get(f"/chart?symbol={SYM}").text
        assert "RUNNER" in page
        assert "BROKER STOP" in page and "SHADOW CANDIDATE" in page
        assert "SUGGESTION ONLY" in page
        assert "never the broker stop" in page
        # v4.95 — the trade HAS a stop (102.0): the card must show it,
        # not "NONE ON BROKER" (the first live render read a key the
        # envelope never carried and denied a stop that existed while
        # the shadow line printed it — one card, two opposite claims)
        assert "NONE ON BROKER" not in page
        assert "102.0" in page          # the real broker stop rendered
        assert "DIFFERENCE" in page     # and the comparison line with it
    finally:
        db.query(Trade).filter_by(symbol=SYM).delete()
        db.query(Candle).filter_by(symbol=SYM).delete()
        db.commit()
        db.close()


def test_v497_unknown_structure_is_not_described_as_mixed():
    """Live GOLD read: '15m structure UNKNOWN — mixed builds nothing'
    described an UNMEASURED structure with a MEASURED one's words."""
    from app.services.market_map import _requirements

    base = {"freshness": {"candles": "LIVE"}, "blocked": False,
            "candidate": {}, "confirmation": {}}
    unk = _requirements({**base, "structure": "UNKNOWN"},
                        {"phase": "NORMAL_EVALUATION"}, {})
    why = next(r for r in unk if r["name"] == "STRUCTURE")["why"]
    assert "UNKNOWN" in why and "NOT 'mixed'" in why
    mixed = _requirements({**base, "structure": "MIXED"},
                          {"phase": "NORMAL_EVALUATION"}, {})
    why = next(r for r in mixed if r["name"] == "STRUCTURE")["why"]
    assert "MEASURED and MIXED" in why
    good = _requirements({**base, "structure": "HH/HL"},
                         {"phase": "NORMAL_EVALUATION"}, {})
    assert next(r for r in good if r["name"] == "STRUCTURE")["ok"]


def test_v497_pre_ny_wait_still_answers_what_happens_next(client):
    """The ⏭ block vanished in the ONE state where the user is watching
    the clock for the open."""
    from datetime import datetime, timedelta, timezone

    from app.services.mgmt import ny_state

    db = SessionLocal()
    SYMW = "NYWX"
    # 11:24 UTC on a Monday — pre-NY, exactly Shyam's paste
    now = datetime(2026, 8, 31, 11, 24, tzinfo=timezone.utc)
    try:
        db.query(Candle).filter_by(symbol=SYMW).delete()
        for i in range(10, 0, -1):
            t = now - timedelta(minutes=15 * i)
            db.add(Candle(symbol=SYMW, tf="15m", ts=t,
                          open=4450, high=4460, low=4440, close=4455))
        db.commit()
        st = ny_state(db, SYMW, now=now)
        assert st["state"] == "WAIT"
        assert st.get("next"), "pre-NY WAIT must still say what comes next"
        assert any("13:00 UTC arrives" in b["if"] for b in st["next"])
        assert any("WATCH" in b["then"] for b in st["next"])
        # the provisional edges are named, not invented
        assert st["range_high"] == 4460 and st["range_low"] == 4440
    finally:
        db.query(Candle).filter_by(symbol=SYMW).delete()
        db.commit()
        db.close()
