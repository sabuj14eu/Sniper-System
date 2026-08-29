"""v4.84 — Week-2 autonomy collection, platform side.

- daily AUTONOMY_SCORECARD docs render VERBATIM (uncounted, uncoloured
  by explicit bot-session instruction), with feed-freshness only;
- /webhooks/brain/scenario: state changes stored verbatim and
  append-only, as_of REQUIRED (a state without its own clock cannot
  pass the Freshness Law), symbol canonicalized like every ingest;
- the 🎬 chart card shows the state's own words, ages on the market
  clock, and refuses to show a stale state as current.
"""
from datetime import timedelta

from app.database import SessionLocal
from app.models.trading import BrainArtifact
from app.models.user import utcnow

H = {"X-Brain-Secret": "test-brain-secret"}


def _clean(db):
    db.query(BrainArtifact).filter(
        BrainArtifact.kind == "scenario").delete(synchronize_session=False)
    db.query(BrainArtifact).filter(
        BrainArtifact.title.contains("AUTONOMY_SCORECARD")).delete(
        synchronize_session=False)
    db.commit()


def test_scenario_ingest_contract(client):
    db = SessionLocal()
    try:
        _clean(db)
        as_of = utcnow().isoformat()
        r = client.post("/webhooks/brain/scenario", headers=H, json=[
            {"symbol": "XAGUSD", "state": "🟢 ARMED", "as_of": as_of,
             "detail": "retest held", "extra_key": "passes through"},
            {"symbol": "US30", "state": "🟡 WATCHING"},   # no as_of
        ])
        assert r.status_code == 200
        body = r.json()
        assert body["stored"] == 1
        assert body["rejected"][0]["why"] == "missing as_of"
        row = db.query(BrainArtifact).filter_by(kind="scenario").one()
        assert row.payload["symbol"] == "SILVER"          # canonicalized
        assert row.payload["extra_key"] == "passes through"  # verbatim
        # unauthenticated is refused
        assert client.post("/webhooks/brain/scenario", json=[]).status_code in (401, 403)
    finally:
        _clean(db)
        db.close()


def test_scenario_card_shows_own_words_and_refuses_stale_as_current(client, user_client):
    from app.services.readiness import scenario_state

    db = SessionLocal()
    try:
        _clean(db)
        r = scenario_state(db, "SILVER")
        assert not r["present"] and "never scraped" in r["note"]

        fresh = utcnow().isoformat()
        client.post("/webhooks/brain/scenario", headers=H, json={
            "symbol": "SILVER", "state": "🔴 SELL SETUP VALID",
            "as_of": fresh, "detail": "break + failed retest"})
        r = scenario_state(db, "SILVER")
        assert r["present"] and not r["stale"]
        assert r["state"] == "🔴 SELL SETUP VALID"        # its OWN words

        _clean(db)
        # age against the MARKET clock, not the wall clock: on a weekend
        # the reference freezes at Friday 22:00, so a wall-clock "3h ago"
        # legitimately has zero market age (v4.82 law).
        from app.services.market_time import market_reference_time

        old = (market_reference_time("SILVER") - timedelta(hours=3)).isoformat()
        client.post("/webhooks/brain/scenario", headers=H, json={
            "symbol": "SILVER", "state": "🟢 ARMED", "as_of": old})
        r = scenario_state(db, "SILVER")
        assert r["stale"] and "LAST known state" in r["stale_note"]
    finally:
        _clean(db)
        db.close()


def test_daily_scorecard_renders_verbatim_uncounted(user_client):
    db = SessionLocal()
    try:
        _clean(db)
        text = ("AUTONOMY SCORECARD 2026-08-31\n"
                "PINE-DEPENDENT: 0\nDRY-RUN DECISIONS: 14\n")
        db.add(BrainArtifact(kind="doc", system="v7",
                             title="AUTONOMY_SCORECARD_2026-08-31.md",
                             payload={"title": "AUTONOMY_SCORECARD_2026-08-31.md",
                                      "markdown": text}))
        db.commit()
        from app.services.readiness import scorecards

        sc = scorecards(db)
        assert sc["present"] and not sc["overdue"]
        assert sc["current"]["text"] == text              # verbatim
        assert "counts" not in sc["current"]              # uncounted
        page = user_client.get("/readiness").text
        assert "PINE-DEPENDENT: 0" in page
        assert "uncounted, uncoloured" in page
    finally:
        _clean(db)
        db.close()


def test_v485_full_week2_record_renders_verbatim(client):
    """The bot's real record (their dry-run sample) — every known field
    shown in its own words, nothing manufactured for absent ones."""
    from app.services.readiness import scenario_state

    db = SessionLocal()
    try:
        _clean(db)
        client.post("/webhooks/brain/scenario", headers=H, json={
            "symbol": "GBPUSD", "state": "⛔ DATA FRESHNESS",
            "as_of": utcnow().isoformat(),
            "scenario_id": "SC2-GBPUSD-1787949000",
            "pine_dependency": "NONE",
            "event_phase": "UNKNOWN (event feed not wired into scenario v1)",
            "macro_context": "UNKNOWN (never manufactured)",
            "freshness": "STALE >3 bars", "bias": "UNKNOWN",
            "missing_confirmation": [], "invalidation": None,
            "next_thing_to_watch": "candle feed recovering",
            "current_state": "DECISION BLOCKED — DATA FRESHNESS"})
        r = scenario_state(db, "GBPUSD")
        assert r["state"] == "⛔ DATA FRESHNESS"
        assert r["extras"]["pine_dependency"] == "NONE"
        assert r["extras"]["next_thing_to_watch"] == "candle feed recovering"
        # empty list / None fields do NOT render as manufactured values
        assert "invalidation" not in r["extras"]
        assert r["missing_confirmation"] == []
    finally:
        _clean(db)
        db.close()


def test_v486_event_move_tiers_and_teach_lines(client):
    """The PCE lesson: SELL 5618, TP1 5550, real move 4445 — the map
    must SAY what size of day it is, in fixed vocabulary."""
    from datetime import timedelta

    from app.models.trading import Candle, EconomicEvent
    from app.services.market_map import event_phase
    from tests.test_macro_freshness import _clean_events

    db = SessionLocal()
    now = utcnow().replace(second=0, microsecond=0)
    et = now - timedelta(hours=2)
    SYM = "EVMV"
    try:
        with _clean_events(db):
            db.add(EconomicEvent(title="CPI", impact="high", currency="USD",
                                 affected_symbols=[SYM], event_time=et))
            for i in range(4, 0, -1):
                db.add(Candle(symbol=SYM, tf="15m",
                              ts=et - timedelta(minutes=15 * i),
                              open=100, high=101, low=99, close=100))
            # post-event: a huge one-way run (~10 ATR down)
            px = 99.0
            for i in range(4):
                db.add(Candle(symbol=SYM, tf="15m",
                              ts=et + timedelta(minutes=15 * i),
                              open=px, high=px + 0.3, low=px - 5, close=px - 4.8))
                px -= 4.8
            db.commit()
            ph = event_phase(db, SYM, now=now)
            mv = ph.get("move")
            assert mv and mv["tier"] == "TREND MOVE" and mv["direction"] == "DOWN"
            assert "breaks the normal TP ladder" in mv["teach"]
    finally:
        db.query(Candle).filter_by(symbol=SYM).delete()
        db.commit()
        db.close()


def test_v486_trail_rule_fires_only_on_a_proven_runner_and_never_widens():
    from datetime import timedelta

    from app.models.trading import Candle, Trade
    from app.services.mgmt import shadow_trail_candidate

    db = SessionLocal()
    SYM = "TRLX"
    now = utcnow()
    try:
        for i in range(8, 0, -1):
            db.add(Candle(symbol=SYM, tf="15m",
                          ts=now - timedelta(minutes=15 * (i + 1)),
                          open=95 - i, high=95.5 - i, low=94.5 - i,
                          close=95 - i))
        db.commit()
        trade = Trade(user_id=1, symbol=SYM, direction="SELL", status="open",
                      entry_price=100.0, open_time=now - timedelta(hours=4))
        ev = {"TP1_REACHED": now, "max_r": 3.1}
        sh = shadow_trail_candidate(db, trade, "SELL", 100.0, 102.0, ev, now)
        assert sh and sh["rule"] == "TRAIL_STRUCTURE_AFTER_TP1"
        # SELL trail = highest high of the last closed bars, tighter than 102
        assert sh["candidate_sl"] < 102.0
        assert "SHADOW ONLY" in sh["status"]
        # not a runner (max_r < 2) -> no candidate
        assert shadow_trail_candidate(db, trade, "SELL", 100.0, 102.0,
                                      {"TP1_REACHED": now, "max_r": 1.5},
                                      now) is None
        # TP1 never traded -> no candidate, whatever the excursion
        assert shadow_trail_candidate(db, trade, "SELL", 100.0, 102.0,
                                      {"TP1_REACHED": None, "max_r": 5.0},
                                      now) is None
        # never-widen: candidate above current SL for a SELL is refused
        sh = shadow_trail_candidate(db, trade, "SELL", 100.0, 80.0, ev, now)
        assert sh is None
    finally:
        db.query(Candle).filter_by(symbol=SYM).delete()
        db.commit()
        db.close()


def test_v487_runner_classifier_walks_its_three_states():
    """The management addition, walked bar by bar for a SELL runner:
    fresh lows = CONTINUING; stalling = WEAKENING; a closed bar back
    above the prior swing = REVERSAL. Distance from entry appears in
    none of the conditions — by contract."""
    from datetime import timedelta

    from app.models.trading import Candle, Trade
    from app.services.mgmt import RUNNER_EXPLAIN, _runner_state

    db = SessionLocal()
    SYM = "RNRX"
    now = utcnow()
    ev = {"TP1_REACHED": now, "max_r": 3.0}
    trade = Trade(user_id=1, symbol=SYM, direction="SELL", status="open",
                  entry_price=100.0, open_time=now - timedelta(hours=6))

    def _bars(closes):
        db.query(Candle).filter_by(symbol=SYM).delete()
        t0 = now - timedelta(minutes=15 * (len(closes) + 1))
        for i, c in enumerate(closes):
            db.add(Candle(symbol=SYM, tf="15m",
                          ts=t0 + timedelta(minutes=15 * i),
                          open=c + 0.2, high=c + 0.5, low=c - 0.3, close=c))
        db.commit()

    try:
        # ten falling closes: fresh lows -> CONTINUING
        _bars([100 - i for i in range(10)])
        r = _runner_state(db, trade, "SELL", ev, now)
        assert r["state"] == "TREND_CONTINUING"
        # falls then flat: no new low in last 3 -> WEAKENING
        _bars([100, 98, 96, 94, 92, 90, 89, 89.2, 89.1, 89.3])
        r = _runner_state(db, trade, "SELL", ev, now)
        assert r["state"] == "TREND_WEAKENING"
        # newest bar CLOSES above the prior 6-bar high -> REVERSAL
        _bars([100, 98, 96, 94, 92, 90, 89, 88.5, 88.8, 95.0])
        r = _runner_state(db, trade, "SELL", ev, now)
        assert r["state"] == "TREND_REVERSAL"
        # not a runner -> classifier stays silent
        assert _runner_state(db, trade, "SELL",
                             {"TP1_REACHED": None, "max_r": 5.0}, now) is None
        # the fixed explanations exist for all three states
        assert set(RUNNER_EXPLAIN) == {"TREND_CONTINUING", "TREND_WEAKENING",
                                       "TREND_REVERSAL"}
    finally:
        db.query(Candle).filter_by(symbol=SYM).delete()
        db.commit()
        db.close()
