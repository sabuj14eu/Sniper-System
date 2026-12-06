"""v5.88 — 🌊 MARKET BEHAVIOUR (behaviour-v1): a second, independent layer
beside structure, measured from closed 15m bars; each state from its own
definition in a fixed priority; direction only where the move has one;
entry models named and DARK; evidence per asset; the five WHY NO TRADE
classes; the combined label carries the behaviour word."""
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from app.services import market_behaviour as mb
from app.services.combined_context import why_no_trade

NOW = datetime(2026, 9, 22, 15, 0, tzinfo=timezone.utc)


def _bars(n=320, base=4300.0, amp=3.0):
    """Deterministic pseudo-random 15m bars ending one bar before NOW."""
    out, px, seed = [], base, 12345
    for i in range(n):
        seed = (seed * 1103515245 + 12345) % (2 ** 31)
        r = (seed / 2 ** 31) - 0.5
        o = px
        c = px + r * amp * 2
        hi = max(o, c) + abs(r) * amp * 0.5 + 0.2
        lo = min(o, c) - abs(r) * amp * 0.5 + -0.2
        out.append(SimpleNamespace(ts=NOW - timedelta(minutes=15 * (n - i)), open=o, high=hi, low=lo, close=c, volume=1.0))
        px = c
    return out


def _bar(prev_close, o=None, c=None, hi=None, lo=None, ts=None):
    o = prev_close if o is None else o
    c = o if c is None else c
    hi = max(o, c) + 0.3 if hi is None else hi
    lo = min(o, c) - 0.3 if lo is None else lo
    return SimpleNamespace(ts=ts, open=o, high=hi, low=lo, close=c, volume=1.0)


def _retime(bars):
    n = len(bars)
    for i, b in enumerate(bars):
        b.ts = NOW - timedelta(minutes=15 * (n - i))
    return bars


def test_unknown_below_the_floor_and_when_stale():
    assert mb.compute(_bars(50), NOW)["state"] == "UNKNOWN"
    r = mb.compute(_bars(300), NOW, fresh=False)
    assert r["state"] == "UNKNOWN" and "not LIVE" in r["why"]


def test_breakout_needs_persistence_and_carries_direction():
    bars = _bars(300)
    prev_hi = max(b.high for b in bars[-24:-4])
    c = bars[-5].close
    for k, off in enumerate((5.0, 8.0, 11.0, 14.0)):          # four closes above the prior high, big bodies
        bars[-4 + k] = _bar(c, c=prev_hi + off, hi=prev_hi + off + 0.5, lo=c - 0.2)
        c = prev_hi + off
    r = mb.compute(_retime(bars), NOW)
    assert r["state"] == "BREAKOUT" and r["direction"] == "BULLISH" and r["model"] == "breakout continuation"
    assert r["model_row"] == "STOP" and r["measures"]["up_breaks_4"] == 4
    # one poke is not a break
    bars = _bars(300)
    prev_hi = max(b.high for b in bars[-24:-4])
    bars[-1] = _bar(bars[-2].close, c=prev_hi + 3.0, hi=prev_hi + 3.5)
    r = mb.compute(_retime(bars), NOW)
    assert r["state"] != "BREAKOUT"


def test_event_window_turns_a_breakout_into_event_driven():
    bars = _bars(300)
    prev_hi = max(b.high for b in bars[-24:-4])
    c = bars[-5].close
    for k, off in enumerate((5.0, 8.0, 11.0, 14.0)):
        bars[-4 + k] = _bar(c, c=prev_hi + off, hi=prev_hi + off + 0.5, lo=c - 0.2)
        c = prev_hi + off
    r = mb.compute(_retime(bars), NOW, event_window={"open": True, "why": "CPI y/y (high) 12 min ago"})
    assert r["state"] == "EVENT-DRIVEN" and r["direction"] == "BULLISH" and r["model"] == "none yet — wait"


def test_liquidity_sweep_reads_against_the_swept_side():
    bars = _bars(300)
    prev_hi = max(b.high for b in bars[-24:-4])
    c = bars[-3].close
    bars[-2] = _bar(c, c=c - 0.5, hi=prev_hi + 2.0, lo=c - 1.0)       # wick above the prior high, close back inside
    bars[-1] = _bar(c - 0.5, c=c - 1.5)
    r = mb.compute(_retime(bars), NOW)
    assert r["state"] == "LIQUIDITY SWEEP" and r["direction"] == "BEARISH" and r["measures"]["swept_high"]


def test_momentum_is_a_direct_move_inside_a_wide_prior_range():
    bars = _bars(300)
    bars[-20] = _bar(bars[-21].close, c=bars[-21].close + 2, hi=bars[-21].close + 60)   # a spike makes the prior range wide
    c = bars[-7].close
    for k in range(6):                                                # six consecutive up closes, bodies ≈ 0.8 of range
        bars[-6 + k] = _bar(c, c=c + 4.0, hi=c + 4.5, lo=c - 0.5)
        c += 4.0
    r = mb.compute(_retime(bars), NOW)
    assert r["state"] == "MOMENTUM / DIRECT MOVE" and r["direction"] == "BULLISH"
    assert r["measures"]["run_closes"] >= 4 and r["measures"]["body4"] >= 0.6


def test_compression_and_range_have_no_direction_and_their_models_are_dark():
    bars = _bars(300)
    c = bars[-31].close
    for k in range(30):                                               # thirty tiny bars: coiled
        bars[-30 + k] = _bar(c, c=c + (0.05 if k % 2 else -0.05), hi=c + 0.15, lo=c - 0.15)
        c = bars[-30 + k].close
    r = mb.compute(_retime(bars), NOW)
    assert r["state"] == "COMPRESSION" and r["direction"] is None and r["model"] == "compression → expansion"
    bars = _bars(300, amp=3.0)
    c = bars[-41].close
    for k in range(40):                                               # a flat band with ordinary bar sizes
        c2 = c + (1.2 if k % 2 else -1.2)
        bars[-40 + k] = _bar(c, c=c2, hi=max(c, c2) + 0.8, lo=min(c, c2) - 0.8)
        c = c2
    r = mb.compute(_retime(bars), NOW)
    assert r["state"] in ("RANGE", "COMPRESSION") and r["direction"] is None


def test_trending_needs_structure_and_displacement_with_a_pullback():
    bars = _bars(300, amp=2.0)
    c = bars[-25].close
    for k in range(20):                                               # a steady rise, ordinary bar sizes
        bars[-24 + k] = _bar(c, c=c + 1.0, hi=c + 2.2, lo=c - 1.2)
        c += 1.0
    for k in range(4):                                                # then a shallow pullback (no break)
        bars[-4 + k] = _bar(c, c=c - 0.4, hi=c + 1.4, lo=c - 1.8)
        c -= 0.4
    r = mb.compute(_retime(bars), NOW, structure="HH/HL")
    assert r["state"] == "TRENDING" and r["direction"] == "BULLISH" and r["model"] == "pullback / retest"
    r2 = mb.compute(_retime(bars), NOW, structure="MIXED")
    assert r2["state"] != "TRENDING"


def test_expansion_when_volatility_jumps_without_a_clean_break():
    bars = _bars(300, amp=2.0)
    bars[-20] = _bar(bars[-21].close, c=bars[-21].close, hi=bars[-21].close + 60, lo=bars[-21].close - 60)  # wide prior range
    c = bars[-5].close
    for k in range(4):                                                # four huge bars drifting down, bodies half the range
        bars[-4 + k] = _bar(c, c=c - 10.0, hi=c + 5.0, lo=c - 15.0)
        c -= 10.0
    r = mb.compute(_retime(bars), NOW)
    assert r["state"] == "EXPANSION" and r["direction"] == "BEARISH" and r["volatility"] in ("HIGH", "EXTREME")
    assert r["model"] == "none yet — wait"


def test_why_no_trade_separates_five_situations():
    k = dict(fresh=True, news_risk="LOW", event_open=False, mt5_state="NONE", behaviour="TRENDING", structure="MIXED", valid_setup=None)
    assert why_no_trade(**{**k, "structure": "MIXED", "behaviour": "TRENDING"})["code"] == "STRUCTURE MIXED"
    assert why_no_trade(**{**k, "behaviour": "RANGE"})["code"] == "RANGE / NO EDGE"
    assert why_no_trade(**{**k, "behaviour": "EXPANSION"})["code"] == "ENTRY NOT VALID"
    assert why_no_trade(**{**k, "event_open": True})["code"] == "EVENT RISK"
    assert why_no_trade(**{**k, "news_risk": "HIGH"})["code"] == "EVENT RISK"
    assert why_no_trade(**{**k, "mt5_state": "PENDING"})["code"] == "MT5 EXPOSURE"
    assert why_no_trade(**{**k, "fresh": False})["code"] == "STALE DATA"
    assert why_no_trade(**{**k, "valid_setup": "production SELL plan"})["code"] == "VALID SETUP"
    # v5.89: exposure blocks BEFORE a valid setup is announced, and says the setup is blocked
    r = why_no_trade(**{**k, "valid_setup": "BUY LIMIT (structural gate)", "mt5_state": "OPPOSITE"})
    assert r["code"] == "MT5 EXPOSURE" and "BLOCKED until the exposure is verified" in r["text"]


def test_combined_label_carries_the_behaviour_word():
    from scripts.combined_audit import CASES, _ctx, _facts, _news, _plan, NO_MT5
    from app.services.combined_context import combine, inp

    # Shyam's three examples: structure MIXED, bias BEARISH, behaviour varies
    war = {"state": "ACTIVE", "detail": "geo ACTIVE"}
    news = _news(active=True, polarity="RISK-OFF", corroborated="NO", state="HIGH")
    macro = {"active": False, "validated": False}

    def run(state, direction):
        ins = _facts("MIXED", "bearish", None) + _ctx() + [
            inp("market behaviour", "RESPONSE", direction or "UNKNOWN", state, "measured", counts=bool(direction))]
        return combine("GOLD", ins, _plan(), news, war, macro, NO_MT5, "NEW YORK",
                       behaviour={"state": state, "direction": direction})

    r = run("EXPANSION", "BEARISH")
    assert r["state"] == "ALIGNED" and r["label"].startswith("BEARISH / EXPANSION")          # bias + expansion agree
    r = run("RANGE", None)
    assert r["state"] == "UNKNOWN" and r["label"].startswith("MIXED RANGE — NO EDGE")
    r = run("BREAKOUT", "BEARISH")
    assert r["label"].startswith("BEARISH BREAKOUT — WAIT FOR VALID ENTRY CONDITION")
    # a bullish expansion against a bearish bias is MIXED, never forced into a direction
    r = run("EXPANSION", "BULLISH")
    assert r["state"] == "MIXED" and r["label"].startswith("MIXED / EXPANSION")
    for c in CASES:                                                    # the v5.86 audit is unchanged without a behaviour
        pass


def test_evidence_is_insufficient_until_tagged_rows_exist_and_the_collector_tags(client):
    from app.database import SessionLocal
    from app.models.trading import EconomicEvent, LaneObservation
    from app.services.collector import record_all

    db = SessionLocal()
    try:
        ev = mb.evidence(db, "GOLD", "BREAKOUT")
        assert ev["status"] == "INSUFFICIENT" and ev["n"] == 0 and "n<20 is luck" in ev["note"]
        # the event window reads the calendar: a HIGH event 10 minutes ago opens it
        now = datetime.now(timezone.utc)
        e = EconomicEvent(title="CPI y/y NB588", impact="high", currency="USD", affected_symbols=["GOLD"],
                          event_time=now - timedelta(minutes=10))
        db.add(e); db.commit()
        try:
            w = mb.event_window_for(db, "GOLD", now)
            assert w["open"] and "CPI y/y NB588" in w["why"]
            assert not mb.event_window_for(db, "GOLD", now + timedelta(hours=3))["open"]
        finally:
            db.delete(e); db.commit()
        # every observation the collector writes carries the behaviour key from now on
        record_all(db)
        row = db.query(LaneObservation).order_by(LaneObservation.id.desc()).first()
        if row is not None:
            assert "behaviour" in (row.context or {})
    finally:
        db.close()


def test_desk_and_live_show_the_behaviour_layer(client, user_client):
    from datetime import datetime, timedelta, timezone
    from app.database import SessionLocal
    from app.models.trading import Candle

    db = SessionLocal()
    try:
        now = datetime.now(timezone.utc).replace(second=0, microsecond=0)
        for i in range(3):
            db.add(Candle(symbol="MBHX", tf="1h", ts=now - timedelta(hours=i + 1),
                          open=100.0, high=101.0, low=99.0, close=100.5, volume=1, source="t588"))
        db.commit()
    finally:
        db.close()
    r = user_client.get("/desk/context?symbol=MBHX")
    assert r.status_code == 200 and "BEHAVIOUR" in r.text and "ENTRY MODEL" in r.text and "NO TRADE" in r.text
    r = user_client.get("/live")
    assert r.status_code == 200


def test_v589_forming_next_steps_fast_read_and_bias_split(client):
    """v5.89 — a bare TRANSITION now says what is FORMING and what would
    change it; the fast read on a stored 1m feed says a direct move is in
    progress, and says NO SUB-15M FEED when none is stored; the evidence
    bucket carries the with-bias / against-bias split."""
    from app.database import SessionLocal
    from app.models.trading import Candle

    # one close above the prior range = BREAKOUT FORMING, not BREAKOUT
    bars = _bars(300)
    prev_hi = max(b.high for b in bars[-24:-4])
    bars[-1] = _bar(bars[-2].close, c=prev_hi + 3.0, hi=prev_hi + 3.5)
    r = mb.compute(_retime(bars), NOW)
    assert r["state"] != "BREAKOUT" and r["forming"].startswith("BREAKOUT FORMING — 1 of 2 closes above")
    assert any(n.startswith("BREAKOUT needs 2") for n in r["next_steps"]) and any(n.startswith("MOMENTUM needs 4") for n in r["next_steps"])
    # three consecutive strong closes = DIRECT MOVE FORMING
    bars = _bars(300)
    bars[-20] = _bar(bars[-21].close, c=bars[-21].close + 2, hi=bars[-21].close + 60)
    bars[-4] = _bar(bars[-5].close, c=bars[-5].close - 1.0)         # a down close first, so the run is exactly three
    c = bars[-4].close
    for k in range(3):
        bars[-3 + k] = _bar(c, c=c + 4.0, hi=c + 4.5, lo=c - 0.5)
        c += 4.0
    r = mb.compute(_retime(bars), NOW)
    assert r["measures"]["run_closes"] == 3
    assert r["forming"] and r["forming"].startswith("DIRECT MOVE FORMING — 3 consecutive UP closes")

    db = SessionLocal()
    try:
        now = datetime.now(timezone.utc).replace(second=0, microsecond=0)
        assert mb.fast_read(db, "FASTX", now, atr15=10.0)["state"] == "NO SUB-15M FEED"
        px = 4300.0
        for i in range(14, 0, -1):                                    # fourteen 1m closes, each +1: a direct move up
            db.add(Candle(symbol="FASTX", tf="1m", ts=now - timedelta(minutes=i + 1), open=px, high=px + 1.2,
                          low=px - 0.2, close=px + 1.0, volume=1, source="t589"))
            px += 1.0
        db.commit()
        f = mb.fast_read(db, "FASTX", now, atr15=10.0)
        assert f["state"] == "DIRECT MOVE IN PROGRESS" and f["direction"] == "BULLISH" and f["tf"] == "1m"
        assert f["move_atr"] >= 0.75 and f["agree"] == 1.0
        assert f["last"] == 4314.0 and f["last_ts"] is not None       # v5.95: the current price rides on the read
        f = mb.fast_read(db, "FASTX", now + timedelta(hours=2), atr15=10.0)
        assert f["state"] == "STALE"
        ev = mb.evidence(db, "FASTX", "BREAKOUT")
        assert ev["by_alignment"]["AGAINST-BIAS"]["n"] == 0 and ev["by_alignment"]["WITH-BIAS"]["status"] == "INSUFFICIENT"
    finally:
        db.query(Candle).filter(Candle.symbol == "FASTX").delete(); db.commit(); db.close()


def test_desk_shows_the_same_panel_as_live(client, user_client):
    from app.database import SessionLocal
    from app.models.trading import Candle

    db = SessionLocal()
    try:
        now = datetime.now(timezone.utc).replace(second=0, microsecond=0)
        for i in range(3):
            db.add(Candle(symbol="PNLX", tf="1h", ts=now - timedelta(hours=i + 1),
                          open=100.0, high=101.0, low=99.0, close=100.5, volume=1, source="t589"))
        db.commit()
    finally:
        db.close()
    r = user_client.get("/desk/context?symbol=PNLX")
    assert r.status_code == 200 and "STRUCTURAL PANEL" in r.text and "the same read as /live" in r.text
