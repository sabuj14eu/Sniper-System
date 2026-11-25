"""The read-only cut of the NRTR EAs' closed plans by the context the EA stated BEFORE the outcome (25 Nov 2026).

Laws under test: context comes from the plan's FIRST logged event and never from its ending (a lost BUY closes
under a BEARISH context — reading it there explains the loss by its own effect); a cell under 100 says TOO SMALL;
a difference is FOUND on the first 80 % of days and CONFIRMED only on the last 20 %; the script writes nothing.
"""
from datetime import timedelta

import pytest

from app.database import SessionLocal
from app.models.platform import WebhookLog
from app.models.trading import Signal
from app.models.user import utcnow
from scripts import ea_context_cut as C

SYM = "ECCUTA"


@pytest.fixture(autouse=True)
def _schema(client):
    """The session's database is built by the `client` fixture."""


def test_side_version_and_radar_words():
    assert C.side_word("BUY", "BULLISH") == "with" and C.side_word("SELL", "BULLISH") == "against"
    assert C.side_word("BUY", "NEUTRAL") == "neutral" and C.side_word("BUY", "") == "not stated"
    assert C.version_tuple("1.10.0") < (1, 11, 0) <= C.version_tuple("1.11.0") < C.version_tuple("1.12.2")
    assert [C.radar_bucket(s) for s in (5, 6, 7, 8, 9, 10, None)] == ["6 or less", "6 or less", "7", "8", "9-10", "9-10", "not stated"]
    assert C.kind_of("QML", "", "15") == "SWING QML" and C.kind_of("PULLBACK", "", "5") == "PULLBACK"


def _plans(n_days=10, per_day=60):
    """RADAR: WITH the H1 context wins 2 of 3 on every day; AGAINST wins 1 of 6 — on FIND and on CONFIRM alike."""
    plans, first, placed = [], {}, set()
    for d in range(n_days):
        for i in range(per_day):
            sid = f"NQ:{SYM}:R{d}-{i}"
            with_ctx = i % 2 == 0
            win = (i // 2) % 3 != 0 if with_ctx else (i // 2) % 6 == 0
            plans.append({"signal_id": sid, "day": f"2026-11-{d + 1:02d}", "kind": "RADAR", "win": win, "direction": "BUY",
                          "symbol": SYM, "ea_version": "1.12.2" if d >= 5 else "1.10.0", "magic": 180915})
            first[sid] = {"event": "armed", "h1_ctx": "BULLISH" if with_ctx else "BEARISH", "h4_ctx": "NEUTRAL",
                          "session": "NY", "vol_regime": "NORMAL", "radar_score": 7 + i % 3}
            if i % 4 == 0:
                placed.add(sid)
    return plans, first, placed


def test_a_real_difference_is_found_and_confirmed_and_small_cells_say_so():
    r = C.build(*_plans())
    assert r["find_until"] == "2026-11-08" and r["confirm_from"] == "2026-11-09"       # 80 % of ten days
    b = r["base"]["RADAR"]
    with_cell, against = r["cells"][("RADAR", C.DIMS[0], "with")], r["cells"][("RADAR", C.DIMS[0], "against")]
    assert with_cell["F"][1] == 240 and with_cell["C"][1] == 60
    assert C.verdict(with_cell, b).startswith("FOUND ABOVE") and "TOO SMALL" in C.verdict(with_cell, b)   # confirm half n=60
    assert C.verdict(against, b).startswith("FOUND BELOW")
    text = C.render(r)
    assert "too small" in text and "SELECTION, DISCLOSED" in text and "levels, not money" in text
    assert "magic 180915 · from 1.11.0 · placed" in text and "magic 180915 · from 1.11.0 · NOT placed" in text
    assert "magic 180915 · before 1.11.0" in text


def test_confirmed_needs_the_second_half_to_agree():
    plans, first, placed = _plans(n_days=10, per_day=240)                               # confirm half n = 240 a side
    r = C.build(plans, first, placed)
    assert C.verdict(r["cells"][("RADAR", C.DIMS[0], "with")], r["base"]["RADAR"]).endswith("· CONFIRMED")
    for p in plans:                                                                     # the last two days: no difference at all
        if p["day"] >= "2026-11-09":
            p["win"] = int(p["signal_id"].split("-")[-1]) % 2 == 0
            first[p["signal_id"]]["h1_ctx"] = "BULLISH" if int(p["signal_id"].split("-")[-1]) % 4 < 2 else "BEARISH"
    r = C.build(plans, first, placed)
    assert C.verdict(r["cells"][("RADAR", C.DIMS[0], "with")], r["base"]["RADAR"]).endswith("· NOT CONFIRMED")


def test_context_is_never_read_from_the_ending():
    plans = [{"signal_id": "a", "day": "2026-11-01", "kind": "QML", "win": False, "direction": "BUY", "symbol": SYM,
              "ea_version": "1.10.0", "magic": 1},
             {"signal_id": "b", "day": "2026-11-01", "kind": "QML", "win": True, "direction": "BUY", "symbol": SYM,
              "ea_version": "1.10.0", "magic": 1}]
    first = {"a": {"event": "sl", "h1_ctx": "BEARISH"}, "b": {"event": "armed", "h1_ctx": "BULLISH"}}
    r = C.build(plans, first, set())
    assert r["cover"] == {"plans": 2, "with_pre_outcome_context": 1, "first_event_is_the_ending": 1, "no_logged_event": 0}
    assert ("QML", C.DIMS[0], "against") not in r["cells"] and r["cells"][("QML", C.DIMS[0], "with")]["F"] == [1, 1]
    assert r["cells"][("QML", C.DIMS[4], SYM)]["F"] == [1, 2]                           # the symbol cut needs no context


def test_it_reads_the_two_tables_and_writes_nothing():
    db = SessionLocal()
    db.query(Signal).filter(Signal.symbol == SYM).delete(synchronize_session=False)
    now = utcnow()
    base = {"system": "NQ-EA", "symbol": SYM, "plan_kind": "RADAR", "tf": "5", "ea_version": "1.12.2", "magic": 180915,
            "h1_ctx": "BEARISH", "h4_ctx": "BEARISH", "session": "NY", "vol_regime": "NORMAL", "radar_score": 8}
    logs = []
    for sid, ending, status in (("NQ:ECCUTA:1", "tp1", "reached TP1"), ("NQ:ECCUTA:2", "sl", "hit SL"), ("NQ:ECCUTA:3", "", "active")):
        armed = {**base, "signal_id": sid, "event": "armed", "h1_ctx": "BULLISH", "plan_status": "active"}
        final = {**base, "signal_id": sid, "event": ending or "armed", "plan_status": status}
        db.add(Signal(signal_id=sid, system="NQ-EA", symbol=SYM, direction="BUY", grade="RADAR", status="closed",
                      created_at=now - timedelta(days=1), raw_payload=final))
        for body in (armed, {**armed, "event": "placed"}, final):
            row = WebhookLog(source="brain", endpoint="/webhooks/brain/signal", payload=body)
            db.add(row)
            logs.append(row)
    db.commit()
    try:
        before = (db.query(Signal).count(), db.query(WebhookLog).count())
        plans, first, placed = C.read(db)
        mine = [p for p in plans if p["symbol"] == SYM]
        assert len(mine) == 2 and {p["win"] for p in mine} == {True, False}             # the running plan has no outcome
        assert first["NQ:ECCUTA:2"]["event"] == "armed" and first["NQ:ECCUTA:2"]["h1_ctx"] == "BULLISH"   # not the ending's BEARISH
        assert {"NQ:ECCUTA:1", "NQ:ECCUTA:2"} <= placed
        assert "RADAR" in C.render(C.build(mine, first, placed))
        assert before == (db.query(Signal).count(), db.query(WebhookLog).count())
    finally:
        for row in logs:
            db.delete(row)
        db.query(Signal).filter(Signal.symbol == SYM).delete(synchronize_session=False)
        db.commit()
        db.close()
