"""v5.119 — EXIT REPLAY C (exit-replay-v1): regime-flip close + time stop,
counterfactual, per arm / route / symbol.

Pinned: the NRTR regime is pure and flips on a close through its level; a
trade that reaches TP1 before any rule fires replays as TP1; a trade whose
regime turns against it replays at that bar's close with the reason named;
a bar that touches SL and TP1 together is AMBIGUOUS and never summed; the
cell says "decides nothing" under n=20; the page and the paste carry it;
the word "better" is never printed.
"""
from datetime import datetime, timedelta, timezone

from tests.test_routes_5115 import H, _v7

T0 = datetime(2026, 9, 1, 8, 0, tzinfo=timezone.utc)


def _bars(db, symbol, closes, start=T0, spread=0.5):
    """15m bars with the given closes; high/low wrap the close by `spread`."""
    from app.models.trading import Candle

    rows = []
    for i, c in enumerate(closes):
        rows.append(Candle(symbol=symbol, tf="15m", ts=start + timedelta(minutes=15 * i),
                           open=c, high=c + spread, low=c - spread, close=c, source="test"))
    db.add_all(rows)
    db.commit()


def test_the_regime_is_pure_and_flips_on_a_close_through_its_level():
    from app.services.exit_replay import nrtr_regimes

    up = [(i, 100 + i + 0.5, 100 + i - 0.5, 100 + i) for i in range(30)]
    reg = nrtr_regimes(up)
    assert reg[:13] == [0] * 13 and reg[-1] == 1                   # warm-up, then up
    # a 2-ATR drop closes through the level: the regime turns down
    down = up + [(30 + j, 130 - 3 * j + 0.5, 130 - 3 * j - 0.5, 130 - 3 * j) for j in range(1, 6)]
    assert nrtr_regimes(down)[-1] == -1


def test_three_trades_three_exits_and_one_ambiguous(client):
    from app.database import SessionLocal
    from app.models.trading import Signal, Trade
    from app.models.user import User
    from app.services.exit_replay import AMBIGUOUS, FLOOR, as_text, report, replay_trade

    db = SessionLocal()
    try:
        uid = db.query(User).first().id
        # SILVER: 40 warm-up bars drifting up, then the trade bars
        warm = [100 + 0.1 * i for i in range(40)]
        # trade 1 (BUY at 104, SL 103, TP1 106): bar after entry reaches 106 → TP1
        _bars(db, "XR-SILVER", warm + [104.0, 104.8, 106.2, 106.5], start=T0)
        # trade 2 (BUY at 104, SL 100, TP1 109): a close 2 ATR under the high flips the regime → REGIME_FLIP
        _bars(db, "XR-GBPUSD", warm + [104.0, 103.0, 101.5, 101.4, 101.3], start=T0)
        # trade 4 (BUY at 104, SL 102, TP1 107): flat bars, nothing touched, regime holds → TIME_STOP
        _bars(db, "XR-US100", warm + [104.0, 104.1, 103.9, 104.05, 104.0, 104.0], start=T0)
        # trade 3 (BUY at 104, SL 103.9, TP1 104.1, spread 0.5): both touched in one bar → AMBIGUOUS
        _bars(db, "XR-US30", warm + [104.0, 104.0, 104.0], start=T0)
        entry_ts = T0 + timedelta(minutes=15 * 40)
        v7sig = Signal(signal_id="XR-SIG-1", system="v7", symbol="XR-SILVER", direction="BUY", status="executed")
        db.add(v7sig)
        db.flush()
        trades = [
            Trade(user_id=uid, signal_id=v7sig.id, ticket="XR1", symbol="XR-SILVER", direction="BUY",
                  entry_price=104.0, sl=103.0, tp=106.0, exit_price=105.0, status="closed",
                  open_time=entry_ts, close_time=entry_ts + timedelta(hours=1), profit=10.0),
            Trade(user_id=uid, ticket="XR2", symbol="XR-GBPUSD", direction="BUY",
                  entry_price=104.0, sl=100.0, tp=109.0, exit_price=100.0, status="closed",
                  open_time=entry_ts, close_time=entry_ts + timedelta(hours=2), profit=-40.0),
            Trade(user_id=uid, ticket="XR4", symbol="XR-US100", direction="BUY",
                  entry_price=104.0, sl=102.0, tp=107.0, exit_price=104.5, status="closed",
                  open_time=entry_ts, close_time=entry_ts + timedelta(hours=2), profit=5.0),
            Trade(user_id=uid, ticket="XR3", symbol="XR-US30", direction="BUY",
                  entry_price=104.0, sl=103.9, tp=104.1, exit_price=104.1, status="closed",
                  open_time=entry_ts, close_time=entry_ts + timedelta(minutes=45), profit=1.0),
        ]
        db.add_all(trades)
        db.commit()
        _v7(client, "XR-SIG-1", "SILVER", "ok", "accepted", route="pine_mirror")
        rep = report(db, days=400, now=T0 + timedelta(days=2))
    finally:
        db.close()
    by = {r["ticket"]: r for r in rep["rows"]}
    assert by["XR1"]["replay_why"] == "TP1" and by["XR1"]["replay_r"] == 2.0 and by["XR1"]["actual_r"] == 1.0
    assert by["XR1"]["arm"] == "v7" and by["XR1"]["route"] == "pine_mirror"      # cut by arm and route
    assert by["XR2"]["replay_why"] == "REGIME_FLIP" and by["XR2"]["replay_r"] > by["XR2"]["actual_r"] == -1.0
    assert by["XR4"]["replay_why"] == "TIME_STOP" and abs(by["XR4"]["replay_r"]) < 0.1   # the 4th bar's close
    assert by["XR4"]["bars_replayed"] == 4                                               # entry bar + 3 closed bars
    assert by["XR3"]["replay_why"] == AMBIGUOUS and by["XR3"]["replay_r"] is None
    assert by["XR2"]["arm"] == "UNATTRIBUTED"
    cells = {(c["arm"], c["route"]): c for c in rep["cells"]}
    v7c = cells[("v7", "pine_mirror")]
    assert v7c["n"] >= 1 and "decides nothing" in v7c["verdict"] and v7c["n"] < FLOOR
    una = cells[("UNATTRIBUTED", "")]
    assert una["ambiguous"] >= 1                                     # counted apart, never summed
    assert all(s["key"] for s in una["by_symbol"])
    txt = as_text(rep)
    assert "EXIT REPLAY C" in txt and "[v7 / pine_mirror]" in txt and "decides nothing" in txt
    assert "better" not in txt.lower()
    # the pure function refuses a trade without an exit price
    class _T:  # noqa: D401 - a bare trade stand-in
        entry_price, sl, tp, exit_price, direction, open_time, close_time = 1.0, 0.9, 1.2, None, "BUY", T0, None
    assert replay_trade(_T(), [], 15) is None


def test_the_desk_carries_the_replay_and_the_script_prints(user_client, capsys):
    from scripts.exit_replay import main

    page = user_client.get("/v7").text
    assert 'id="v7-exit-replay"' in page and "exit-replay-v1" in page
    assert "decides nothing" in page and "better" not in page.split('id="v7-exit-replay"', 1)[1].split("</div>", 1)[0].lower()
    assert main(["--days", "400"]) == 0
    assert "EXIT REPLAY C" in capsys.readouterr().out
