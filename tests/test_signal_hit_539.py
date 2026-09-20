"""v5.39 — did the printed levels really get hit? Two witnesses side by
side: the platform's closed 15m candles replayed over Pine's printed
entry/SL/TP1, and the executor's own word from the mirror. AGREE /
DISAGREE / ONE WITNESS / NOT MEASURED — absence of candles is never a
fill, and a ticket beside NO-FILL is a disagreement to read, not a merge.
"""
from datetime import datetime, timedelta, timezone

H = {"X-Brain-Secret": "test-brain-secret"}
# Six hours ago, on a 15m boundary: the window filters on created_at (when
# the platform HEARD the print, i.e. test time), so T0 must be near now.
_n = datetime.now(timezone.utc).replace(second=0, microsecond=0)
T0 = (_n - timedelta(hours=6)).replace(minute=(_n.minute // 15) * 15)


def _post(client, sid, symbol, direction, entry, sl, tp1, **extra):
    body = {"system": "v18", "signal_id": sid, "symbol": symbol, "direction": direction,
            "entry": entry, "sl": sl, "tp1": tp1, "tf": "15", "status": "approved",
            "fired_at": T0.isoformat(), **extra}
    r = client.post("/webhooks/brain/signal", headers=H, json=body)
    assert r.status_code == 200, r.text


def _bars(symbol, path):
    from app.database import SessionLocal
    from app.models.trading import Candle

    db = SessionLocal()
    try:
        for i, (lo, hi) in enumerate(path, start=1):
            db.add(Candle(symbol=symbol, tf="15m", ts=T0 + timedelta(minutes=15 * i),
                          open=(lo + hi) / 2, high=hi, low=lo, close=(lo + hi) / 2, source="test"))
        db.commit()
    finally:
        db.close()


def _run(**kw):
    from app.database import SessionLocal
    from scripts.signal_hit_check import as_text, run

    db = SessionLocal()
    try:
        rep = run(db, now=T0 + timedelta(hours=72), days=3, **kw)
        return rep, as_text(rep)
    finally:
        db.close()


def _row(rep, sid):
    return next(r for r in rep["rows"] if r["signal_id"] == sid)


def test_tp_hit_agrees_with_executor_and_sl_hit_with_no_word_is_one_witness(client):
    _post(client, "HIT-TP", "HITGOLD", "BUY", 100.0, 99.0, 102.0,
          ticket="777001", executor_account="52901228", outcome="TP", exit_reason="take_profit")
    _bars("HITGOLD", [(99.9, 100.5), (100.2, 101.0), (100.8, 102.3)])   # fill, then TP1
    _post(client, "HIT-SL", "HITSILV", "SELL", 50.0, 51.0, 48.0)
    _bars("HITSILV", [(49.8, 50.1), (50.0, 51.2)])                       # fill, then SL
    rep, text = _run()
    tp, sl = _row(rep, "HIT-TP"), _row(rep, "HIT-SL")
    assert tp["candle_outcome"] == "TP1" and tp["exec_end"] == "TP" and tp["verdict"] == "AGREE"
    assert tp["r"] == 2.0
    assert sl["candle_outcome"] == "SL" and sl["exec_end"] == "" and sl["verdict"] == "ONE WITNESS"
    assert rep["by_verdict"]["AGREE"] >= 1 and rep["by_verdict"]["ONE WITNESS"] >= 1
    assert "verdict: " in text                                   # other modules add rows in the window


def test_no_candles_is_not_measured_never_no_fill_and_a_ticket_beside_no_fill_disagrees(client):
    _post(client, "HIT-NODATA", "HITEMPTY", "BUY", 10.0, 9.0, 12.0)
    _post(client, "HIT-RANAWAY", "HITRUN", "BUY", 200.0, 198.0, 204.0,
          ticket="777002", executor_account="52901228")
    _bars("HITRUN", [(200.5, 201.5), (201.0, 202.0)])                    # never touched 200.0
    rep, text = _run()
    nd, ra = _row(rep, "HIT-NODATA"), _row(rep, "HIT-RANAWAY")
    assert nd["candle_outcome"] == "NO_DATA" and nd["verdict"] == "NOT MEASURED"
    assert ra["candle_outcome"] == "NO-FILL" and ra["verdict"] == "DISAGREE"
    assert "ticket" in ra["note"]
    assert "n<20 is luck" in text


def test_open_inside_horizon_and_rejected_prints_only_with_all(client):
    _post(client, "HIT-OPEN", "HITOPEN", "SELL", 30.0, 31.0, 28.0)
    _bars("HITOPEN", [(29.9, 30.2), (29.5, 30.1)])                       # filled, nothing hit
    _post(client, "HIT-REJ", "HITOPEN", "SELL", 30.0, 31.0, 28.0, status="rejected")
    from app.database import SessionLocal
    from scripts.signal_hit_check import run

    now = datetime.now(timezone.utc) + timedelta(minutes=1)   # after the posts, not at import
    db = SessionLocal()
    try:
        rep = run(db, now=now, days=1)                                  # horizon (48h) still running
        assert _row(rep, "HIT-OPEN")["candle_outcome"] == "OPEN"
        assert all(r["signal_id"] != "HIT-REJ" for r in rep["rows"])
        rep_all = run(db, now=now, days=1, include_all=True)
        assert _row(rep_all, "HIT-REJ")["status"] == "rejected"
    finally:
        db.close()


# ---- v5.40: bars not wall-clock, same-bar is CANNOT SEPARATE, the broker is a witness ----

def test_a_thin_weekend_horizon_is_open_not_timeout_and_same_bar_cannot_separate(client):
    _post(client, "HIT-FRIDAY", "HITFRI", "SELL", 30.0, 31.0, 28.0)
    _bars("HITFRI", [(29.9, 30.2), (29.5, 30.1)])                       # two bars, then the weekend
    _post(client, "HIT-SAMEBAR", "HITSAME", "BUY", 100.0, 99.0, 102.0)
    _bars("HITSAME", [(99.95, 100.3), (98.5, 102.5)])                    # fill, then one bar spans both
    rep, text = _run()                                                   # now = T0+72h: wall-clock horizon long gone
    fri, same = _row(rep, "HIT-FRIDAY"), _row(rep, "HIT-SAMEBAR")
    assert fri["candle_outcome"] == "OPEN" and fri["verdict"] == "OPEN" and fri["bars"] == 2
    assert same["candle_outcome"] == "SL" and same["verdict"] == "CANNOT SEPARATE"
    assert "cannot order" in same["note"]
    assert "CANNOT SEPARATE 1" in text


def test_the_broker_row_joined_by_attribution_is_a_witness_of_its_own(client):
    from app.database import SessionLocal
    from app.models.trading import MT5Account, Signal, Trade
    from app.models.user import User

    _post(client, "HIT-BROKER", "HITBRK", "BUY", 100.0, 99.0, 102.0)
    _bars("HITBRK", [(99.9, 100.5), (100.8, 102.3)])
    _post(client, "v7-HIT-NOLEVELS", "HITBRK", "BUY", 100.0, 0, 0, status="closed")
    db = SessionLocal()
    try:
        uid = db.query(User).filter_by(phone="+10000000001").first().id
        acc = db.query(MT5Account).filter_by(user_id=uid).first()   # dashboards read trade.account
        for sid, profit in (("HIT-BROKER", 4.0), ("v7-HIT-NOLEVELS", -3.0)):
            sig = db.query(Signal).filter_by(signal_id=sid).first()
            db.add(Trade(user_id=uid, account_id=acc.id, signal_id=sig.id, ticket=f"T{sig.id}",
                         symbol="HITBRK", direction="BUY", status="closed", profit=profit,
                         commission=-0.5, entry_price=100.0, exit_price=102.0,
                         open_time=T0, close_time=T0 + timedelta(hours=1)))   # a closed row has a close time
        db.commit()
    finally:
        db.close()
    rep, text = _run(include_all=True)
    brk, nolev = _row(rep, "HIT-BROKER"), _row(rep, "v7-HIT-NOLEVELS")
    assert brk["broker_state"] == "WIN" and brk["broker_net"] == 3.5
    assert brk["witness2"] == "TP" and brk["witness2_who"] == "broker" and brk["verdict"] == "AGREE"
    assert nolev["candle_outcome"] == "NO_LEVELS" and nolev["broker_state"] == "LOSS"
    assert "only witness" in nolev["note"]
    assert "v7" in rep["cells"] and "WIN +3.50" in text
