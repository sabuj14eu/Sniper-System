"""v5.121 — two findings from the first real read of 5.120 on the box.

1. The newest v7 heartbeat on the platform was 16 days old and carried no
   source_gate; the gate reader said NOT REPORTED and hid DOWN. Staleness
   outranks the shape of the last word.
2. The exit replay replayed the seed's demo rows (BTC at 1007 against bars
   at 65 000) because only they carried a stop; the 195 real rows had
   none. The replay now takes the ENTRY stop from the attributed decision
   row, names the source, skips a price-scale mismatch, and splits the
   skip reasons so "nothing replayed" says why.
"""
from datetime import datetime, timedelta, timezone

from tests.test_routes_5115 import _clear_heartbeats, _heartbeat

T0 = datetime(2026, 9, 5, 8, 0, tzinfo=timezone.utc)


def test_a_dead_heartbeat_is_down_before_it_is_not_reported(client):
    from app.database import SessionLocal
    from app.models.trading import BrainArtifact
    from app.models.user import utcnow
    from app.services import routes as R
    from app.services.v7_view import DOWN_AFTER_S

    db = SessionLocal()
    try:
        _clear_heartbeats(db)
        _heartbeat(client)                                   # no source_gate at all
        row = db.query(BrainArtifact).filter(BrainArtifact.kind == "v7_heartbeat").first()
        row.created_at, row.generated_at = utcnow() - timedelta(days=16), None
        db.commit()
        g = R.gate_state(db)
        assert g["state"] == "DOWN" and g["mode"] == "UNKNOWN"
        assert "not heard v7" in g["note"] and "carries no source_gate" in g["note"] and "h old" in g["note"]
        # fresh and without the word: NOT REPORTED, as before
        _heartbeat(client)
        assert R.gate_state(db)["state"] == "NOT REPORTED"
        assert DOWN_AFTER_S < 16 * 86400
    finally:
        db.close()


def test_entry_levels_come_from_the_decision_row_and_the_seed_is_skipped(client):
    from app.database import SessionLocal
    from app.models.trading import Candle, Signal, Trade
    from app.models.user import User
    from app.services.exit_replay import entry_levels, replay_trade, report

    db = SessionLocal()
    try:
        uid = db.query(User).first().id
        closes = [65000 + 10 * i for i in range(44)]
        db.add_all([Candle(symbol="XR5-BTC", tf="15m", ts=T0 + timedelta(minutes=15 * i),
                           open=c, high=c + 40, low=c - 40, close=c, source="test") for i, c in enumerate(closes)])
        entry_ts = T0 + timedelta(minutes=15 * 40)
        # the v18 decision row carries the EXECUTOR's placed levels; the broker row carries none
        sig = Signal(signal_id="XR5-D1", system="v18", symbol="XR5-BTC", direction="BUY", status="executed",
                     entry=65400.0, sl=65200.0, tp1=65800.0,
                     raw_payload={"exec_sl": 65250.0, "exec_tp": 65700.0, "sl": 65200.0, "tp1": 65800.0})
        db.add(sig)
        db.flush()
        real = Trade(user_id=uid, signal_id=sig.id, ticket="XR5-REAL", symbol="XR5-BTC", direction="BUY",
                     entry_price=65400.0, sl=None, tp=None, exit_price=65700.0, status="closed",
                     open_time=entry_ts, close_time=entry_ts + timedelta(hours=1), profit=30.0)
        # the seed's shape: levels present, price on another planet
        seed = Trade(user_id=uid, ticket="90000999", symbol="XR5-BTC", direction="SELL",
                     entry_price=1007.61, sl=1012.65, tp=1003.58, exit_price=1012.65, status="closed",
                     open_time=entry_ts, close_time=entry_ts + timedelta(hours=1), profit=-5.0)
        bare = Trade(user_id=uid, ticket="XR5-BARE", symbol="XR5-BTC", direction="BUY",
                     entry_price=65400.0, sl=None, tp=None, exit_price=65500.0, status="closed",
                     open_time=entry_ts, close_time=entry_ts + timedelta(hours=1), profit=10.0)
        db.add_all([real, seed, bare])
        db.commit()
        sl, tp, src = entry_levels(real, sig)
        assert (sl, tp, src) == (65250.0, 65700.0, "decision_exec")          # the executor's levels first
        assert entry_levels(seed, None) == (1012.65, 1003.58, "broker_row")
        assert entry_levels(bare, None) == (None, None, "")
        bars = [(T0 + timedelta(minutes=15 * i), c + 40, c - 40, c) for i, c in enumerate(closes)]
        assert replay_trade(seed, bars, 15) == {"skip": "price_scale_mismatch"}
        rep = report(db, days=400, now=T0 + timedelta(days=2))
    finally:
        db.close()
    by = {r["ticket"]: r for r in rep["rows"]}
    assert "XR5-REAL" in by and by["XR5-REAL"]["levels_from"] == "decision_exec"
    assert by["XR5-REAL"]["sl"] == 65250.0 and by["XR5-REAL"]["replay_why"] in ("TP1", "REGIME_FLIP", "TIME_STOP", "SL")
    assert "90000999" not in by and "XR5-BARE" not in by
    assert rep["skipped"].get("price_scale_mismatch", 0) >= 1
    assert rep["skipped"].get("no_sl_tp_on_row_or_decision", 0) >= 1
    assert rep["levels_from"].get("decision_exec", 0) >= 1
    assert "no_levels_or_exit" not in rep["skipped"]                       # the old blanket reason is gone


def test_the_desk_names_why_real_trades_cannot_be_replayed(user_client):
    page = user_client.get("/v7").text
    block = page.split('id="v7-exit-replay"', 1)[1]
    assert "levels from" in block
    assert "no stop/target on the broker row or the decision row" in block and "ASK-ROUTE-4" in block
