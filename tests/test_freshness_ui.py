"""v4.57 — autonomy-phase UI: reference drift, the third desk state,
shadow-gate evidence, news cut.

Proofs:
- reference_drift is a data-refresh safeguard, not a gate: MOVED when
  the newest stored bar sits beyond the OPERATIONAL threshold from the
  snapshot reference, UNKNOWN without an ATR (never guessed), and every
  recorded field the banner shows is present;
- the desk renders ⚠️ REFERENCE MOVED and ⛔ DECISION BLOCKED — DATA
  FRESHNESS while the underlying verdicts and levels stay untouched;
- freshness_shadow_report counts v7 rows tagged freshness_shadow and
  says COLLECTING below n=20 — enforce is a page-read, not a grep;
- news_cut buckets resolved-filled expectancy by news state at birth,
  UNKNOWN for missing state, never assumed low.
"""
from datetime import timedelta

from app.models.user import utcnow

SYM = "FRSHSYM"


def _candles(db, symbol=SYM, n=30, base=100.0, forming_close=None):
    from app.models.trading import Candle

    now = utcnow()
    for i in range(n):
        db.add(Candle(symbol=symbol, tf="15m",
                      ts=now - timedelta(minutes=15 * (n + 1 - i)),
                      open=base, high=base + 1, low=base - 1, close=base))
    if forming_close is not None:
        # bar opened just now — still forming, excluded from every
        # statistic, but the drift check may read it for display
        db.add(Candle(symbol=symbol, tf="15m", ts=now - timedelta(minutes=1),
                      open=base, high=max(base, forming_close) + 1,
                      low=min(base, forming_close) - 1, close=forming_close))
    db.commit()


def test_reference_drift_states_and_recorded_fields(client):
    from app.database import SessionLocal
    from app.services.desk import reference_drift

    db = SessionLocal()
    try:
        _candles(db, forming_close=130.0)
        moved = reference_drift(db, SYM, ref_price=100.0, atr_val=10.0)
        ok = reference_drift(db, SYM, ref_price=129.0, atr_val=10.0)
        unknown = reference_drift(db, SYM, ref_price=100.0, atr_val=None)
    finally:
        db.close()
    assert moved["state"] == "MOVED" and moved["drift_atr"] == 3.0
    for field in ("snapshot_price", "current_price", "delta", "delta_pct",
                  "latest_bar_ts", "reason", "threshold_atr"):
        assert field in moved                    # everything the banner shows
    assert "not a trading rule" in moved["reason"]
    assert ok["state"] == "OK"
    assert unknown["state"] == "UNKNOWN" and "never guessed" in unknown["reason"]


def test_desk_renders_moved_banner_and_blocked_state(client, user_client):
    from app.database import SessionLocal

    db = SessionLocal()
    try:
        # closed bars at 100, forming bar far away → reference left behind
        _candles(db, forming_close=200.0)
    finally:
        db.close()
    page = user_client.get(f"/desk?symbol={SYM}").text
    assert "REFERENCE MOVED — WAITING FOR THE NEXT 15m CLOSE" in page   # v5.24 wording: when, not "reload"
    assert "DECISION BLOCKED — DATA FRESHNESS" in page
    assert "not a trading rule" in page
    assert "snapshot price" in page              # the recorded fields render


def test_quiet_market_shows_ok_not_banner(client, user_client):
    from app.database import SessionLocal

    db = SessionLocal()
    try:
        _candles(db, symbol="FRSHCALM")          # no forming excursion
    finally:
        db.close()
    page = user_client.get("/desk?symbol=FRSHCALM").text
    assert "REFERENCE MOVED — WAITING FOR THE NEXT 15m CLOSE" not in page
    assert "reference drift" in page             # the OK line still shows


def test_freshness_shadow_report_counts_and_renders(client, user_client):
    from app.database import SessionLocal
    from app.models.trading import DecisionEvent
    from app.services.v7_view import freshness_shadow_report

    db = SessionLocal()
    try:
        db.query(DecisionEvent).filter(
            DecisionEvent.reason.contains("freshness_shadow")).delete(
            synchronize_session=False)
        empty = freshness_shadow_report(db)
        for i in range(3):
            db.add(DecisionEvent(
                system="v7", symbol="GOLD", status="rejected",
                direction="BUY",
                reason=f"freshness_shadow: signal fired {200 + i}s ago "
                       f"(limit 180s)"))
        db.commit()
        got = freshness_shadow_report(db)
    finally:
        db.close()
    assert empty["total"] == 0 and empty["state"] == "NO ROWS YET"
    assert got["total"] == 3 and got["state"] == "COLLECTING"
    assert got["by_symbol"][0] == {"symbol": "GOLD", "n": 3}
    assert "COLLECTING" in got["verdict"]        # n<20 never says enforce
    page = user_client.get("/v7").text
    assert "shadow would-have-blocked" in page
    assert "SHADOW — blocks nothing" in page


def test_news_cut_buckets_by_birth_state_unknown_never_low(client):
    from app.database import SessionLocal
    from app.models.trading import LaneObservation
    from app.services.evidence_integrity import news_cut

    db = SessionLocal()
    try:
        db.query(LaneObservation).filter_by(lookback=78).delete()
        now = utcnow()

        def obs(news, r, minutes=[0]):
            minutes[0] += 15                     # unique bar_ts per row
            return LaneObservation(
                symbol="NEWSSYM", engine="auto-v1", tf="15m", lookback=78,
                bar_ts=now - timedelta(minutes=minutes[0]),
                created_at=now, decision="BUY", entry=100.0,
                sl=90.0, tp1=115.0, bias="bullish", last_close=140.0,
                atr=10.0, entry_dist_atr=4.0, news=news,
                outcome="SL", outcome_r=r, evaluated_at=now)
        db.add(obs("high", -1.0))
        db.add(obs("low", -1.0))
        db.add(obs("", -1.0))                    # missing → UNKNOWN
        db.commit()
        cut = news_cut(db)
    finally:
        db.close()
    assert "fault" not in cut
    far = next(r for r in cut["table"] if r["bucket"] == ">3 ATR")
    assert far["cells"]["high"]["resolved"] >= 1
    assert far["cells"]["low"]["resolved"] >= 1
    assert far["cells"]["UNKNOWN"]["resolved"] >= 1
    assert "human decision" in cut["note"]


def test_source_split_attributes_only_v7s_own_words(client, user_client):
    """v4.58 — 'who is better' by source is a page-read: attribution
    from the payload's system field, else the id prefix, else UNSTATED
    (never invented); closed outcomes counted in account money with an
    under-the-floor label."""
    from app.database import SessionLocal
    from app.models.trading import Signal, Trade
    from app.models.user import User
    from app.services.v7_view import source_split

    db = SessionLocal()
    try:
        for sid in ("SS-BUY-SRCTEST1", "SC-BUY-SRCTEST2", "SRCTEST3"):
            db.query(Signal).filter_by(signal_id=sid).delete()
        s1 = Signal(signal_id="SS-BUY-SRCTEST1", system="v7",
                    symbol="GOLD", direction="BUY", status="executed",
                    raw_payload={"system": "SMART_SCALP"})
        s2 = Signal(signal_id="SC-BUY-SRCTEST2", system="v7",
                    symbol="GOLD", direction="BUY", status="approved",
                    raw_payload={})                # attributed by id prefix
        s3 = Signal(signal_id="SRCTEST3", system="v7", symbol="GOLD",
                    direction="SELL", status="rejected", raw_payload={})
        db.add_all([s1, s2, s3])
        db.commit()
        uid = db.query(User).first().id
        db.add(Trade(user_id=uid, signal_id=s1.id, symbol="GOLD",
                     direction="BUY", status="closed", profit=25.0))
        db.commit()
        out = source_split(db)
    finally:
        db.close()
    by = {r["source"]: r for r in out["rows"]}
    assert by["SMART_SCALP"]["closed"] == 1
    assert by["SMART_SCALP"]["wins"] == 1 and by["SMART_SCALP"]["net_profit"] == 25.0
    assert "under the floor" in by["SMART_SCALP"]["verdict"]   # n<20
    assert "SESSION_CALLER (from id)" in by
    assert by["UNSTATED"]["signals"] >= 1
    page = user_client.get("/v7").text
    assert "Decisions &amp; outcomes by source" in page or "Decisions & outcomes by source" in page
    assert "no source is ranked" in page
