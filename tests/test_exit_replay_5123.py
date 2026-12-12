"""v5.123 — the first real read exposed two reader faults.

1. "BSv18" and "v18" are one arm: the label is normalised as the ingest does.
2. On the v18 arm the printed stop is not the placed stop (the council may
   widen it, ISO-19), so a v18 row without exec_sl/exec_tp is set aside and
   counted, never replayed against the print; a v7 row keeps the print
   because v7 places the stop its decision row prints.
"""
from datetime import datetime, timedelta, timezone

# Three days back, on the 15m grid — the same fix as test_exit_replay_5122 (PR #101). This file pinned
# 2026-09-12; `/v7` renders the replay over its default 60-day window, so on 2026-11-11 the fixture's trade
# fell out of it and `test_the_desk_says_how_many_v18_prints_were_set_aside` went red on every later commit.
# A fixed date in a test is a clock with no witness: everything below is built relative to T0.
T0 = (datetime.now(timezone.utc) - timedelta(days=3)).replace(hour=8, minute=0, second=0, microsecond=0)


def test_one_arm_one_name_and_the_v18_print_is_set_aside(client):
    from app.database import SessionLocal
    from app.models.trading import Candle, Signal, Trade
    from app.models.user import User
    from app.services.exit_replay import entry_levels, report

    db = SessionLocal()
    try:
        uid = db.query(User).first().id
        closes = [2000 + 0.5 * i for i in range(44)]
        db.add_all([Candle(symbol="XR23-GOLD", tf="15m", ts=T0 + timedelta(minutes=15 * i),
                           open=c, high=c + 1.0, low=c - 1.0, close=c, source="test") for i, c in enumerate(closes)])
        entry_ts = T0 + timedelta(minutes=15 * 40)
        # the same arm under two spellings: one with the executor's placed levels, one with the print only
        s_exec = Signal(signal_id="XR23-A", system="BSv18", symbol="XR23-GOLD", direction="BUY", status="executed",
                        raw_payload={"exec_sl": 2015.0, "exec_tp": 2030.0, "sl": 2018.0, "tp1": 2030.0})
        s_print = Signal(signal_id="XR23-B", system="v18", symbol="XR23-GOLD", direction="BUY", status="executed",
                         raw_payload={"sl": 2018.0, "tp1": 2030.0})
        s_v7 = Signal(signal_id="XR23-C", system="BSv7", symbol="XR23-GOLD", direction="BUY", status="executed",
                      raw_payload={"sl": 2018.0, "tp": 2030.0})
        db.add_all([s_exec, s_print, s_v7])
        db.flush()
        mk = lambda sig, tk: Trade(user_id=uid, signal_id=sig.id, ticket=tk, symbol="XR23-GOLD", direction="BUY",  # noqa: E731
                                   entry_price=2020.0, sl=None, tp=None, exit_price=2025.0, status="closed",
                                   open_time=entry_ts, close_time=entry_ts + timedelta(hours=1), profit=5.0)
        db.add_all([mk(s_exec, "XR23-A"), mk(s_print, "XR23-B"), mk(s_v7, "XR23-C")])
        db.commit()
        assert entry_levels(mk(s_exec, "x"), s_exec, "v18") == (2015.0, 2030.0, "decision_exec")
        assert entry_levels(mk(s_print, "x"), s_print, "v18") == (None, None, "v18_print_is_not_placed")
        assert entry_levels(mk(s_v7, "x"), s_v7, "v7") == (2018.0, 2030.0, "decision_print")
        rep = report(db, days=400, now=T0 + timedelta(days=2))
    finally:
        db.close()
    by = {r["ticket"]: r for r in rep["rows"]}
    assert by["XR23-A"]["arm"] == "v18" and by["XR23-A"]["levels_from"] == "decision_exec"
    assert "XR23-B" not in by and rep["skipped"].get("v18_no_exec_levels", 0) >= 1
    assert by["XR23-C"]["arm"] == "v7" and by["XR23-C"]["levels_from"] == "decision_print"
    arms = {c["arm"] for c in rep["cells"]}
    assert "BSv18" not in arms and "BSv7" not in arms            # one arm, one name


def test_the_desk_says_how_many_v18_prints_were_set_aside(user_client):
    page = user_client.get("/v7").text
    block = page.split('id="v7-exit-replay"', 1)[1]
    assert "carry only the PRINTED stop" in block and "ISO-19" in block
