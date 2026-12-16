"""v5.285 — plan-compare-v1: AI plans and lane plans in one cell shape. Read-only; it decides nothing.

Pinned: a lane plan is counted once, at its FIRST bar, filled or not; engines are never pooled and v2 lanes are
not read; an AI plan's depth comes from the context stored with its question and is DEPTH UNKNOWN when that is
missing; a hole in the data is never a result; under 20 finished plans the comparison reads CANNOT SEPARATE;
"computing" is never shown as zero; the route needs a login; the module cannot write or reach an executor.
"""
from __future__ import annotations

import pathlib
from datetime import datetime, timedelta, timezone

import pytest

from app.services import plan_compare as pc

ROOT = pathlib.Path(__file__).resolve().parents[1]
SYM, OTHER = "PC5285", "PC5285X"
ENG = "session-v1"
T0 = datetime(2026, 6, 1, 12, tzinfo=timezone.utc)
MODEL = "pc5285-model"


def _bar(db, ts, entry, outcome, r=None, *, engine=ENG, symbol=SYM, decision="SELL", dist=0.3, bias="bearish"):
    from app.models.trading import LaneObservation

    db.add(LaneObservation(symbol=symbol, engine=engine, tf="15m", lookback=24, bar_ts=ts, decision=decision,
                           order_type=f"{decision} LIMIT", entry=entry, sl=entry + 1.0, tp1=entry - 2.0,
                           structure="LH/LL", atr=1.0, last_close=entry - (dist or 0.0), entry_dist_atr=dist, bias=bias,
                           outcome=outcome, outcome_r=r,
                           evaluated_at=None if outcome == "PENDING" else ts + timedelta(hours=48)))


def _clean(db):
    from app.models.trading import LaneObservation

    db.query(LaneObservation).filter(LaneObservation.symbol.in_((SYM, OTHER))).delete(synchronize_session=False)
    db.commit()


@pytest.fixture()
def db(client):
    from app.database import SessionLocal

    s = SessionLocal()
    _clean(s)
    yield s
    _clean(s)
    s.close()


def _lane(db, engine=ENG, symbol=SYM):
    snap = pc.compute_lanes(db)
    flat = pc._lane_flat(snap["cells"].get(engine, {}), symbol)
    return {c["bucket"]: c for c in pc.cuts(flat, True)}


def test_depth_bucket_never_guesses():
    assert pc.depth_bucket(0.0) == "≤0.5 ATR" and pc.depth_bucket(0.5) == "0.5–1 ATR"
    assert pc.depth_bucket(2.99) == "1.5–3 ATR" and pc.depth_bucket(3.0) == ">3 ATR"
    for bad in (None, "", "x", -0.1):
        assert pc.depth_bucket(bad) == pc.DEPTH_UNKNOWN
    assert pc.ai_depth(101.0, {"last_close": 100.0, "atr": 2.0}) == 0.5
    for market in (None, {}, {"last_close": 100.0}, {"last_close": 100.0, "atr": 0}, {"last_close": "?", "atr": 1}):
        assert pc.ai_depth(101.0, market) is None


def test_a_lane_plan_is_counted_once_at_its_first_bar_filled_or_not(db):
    # plan A stands three bars: born NO-FILL, a later bar of the SAME plan filled -> the birth speaks: not filled
    _bar(db, T0, 100.0, "NO-FILL")
    _bar(db, T0 + timedelta(minutes=15), 100.0, "TP1", 2.0)
    _bar(db, T0 + timedelta(minutes=30), 100.0, "TP1", 2.0)
    # plan B: born TP1; plan C: born SL; plan D: TIMEOUT with an R; plan E: still PENDING; plan F: NO_DATA
    _bar(db, T0 + timedelta(hours=1), 101.0, "TP1", 2.0)
    _bar(db, T0 + timedelta(hours=2), 102.0, "SL", -1.0)
    _bar(db, T0 + timedelta(hours=3), 103.0, "TIMEOUT", 0.5)
    _bar(db, T0 + timedelta(hours=4), 104.0, "PENDING")
    _bar(db, T0 + timedelta(hours=5), 105.0, "NO_DATA")
    db.commit()
    c = _lane(db)["≤0.5 ATR"]["all"]
    assert (c["plans"], c["waiting"], c["not_scored"], c["resolved"]) == (6, 1, 1, 4)
    assert (c["filled"], c["no_fill"], c["tp1"], c["sl"], c["held"], c["n"]) == (3, 1, 1, 1, 1, 2)
    assert c["fill_pct"] == 75.0 and c["tp1_rate"] == 50.0 and c["avg_r"] == 0.5
    assert c["avg_r_with_held"] == 0.5                       # (2 - 1 + 0.5) / 3
    assert c["word"].startswith("LUCK")


def test_cuts_by_depth_side_and_alignment_and_engines_are_not_pooled(db):
    _bar(db, T0, 100.0, "TP1", 2.0, dist=0.3, decision="SELL", bias="bearish")
    _bar(db, T0 + timedelta(hours=1), 101.0, "SL", -1.0, dist=2.0, decision="BUY", bias="bearish")
    _bar(db, T0 + timedelta(hours=2), 102.0, "SL", -1.0, dist=None, decision="SELL", bias="")
    _bar(db, T0, 100.0, "SL", -1.0, engine="scalp-v1")
    _bar(db, T0, 100.0, "SL", -1.0, engine="session-v2")     # a v2 lane: v1 readers never read it
    _bar(db, T0, 100.0, "SL", -1.0, symbol=OTHER)
    db.commit()
    cut = _lane(db)
    assert cut["≤0.5 ATR"]["by_side"]["SELL"]["tp1"] == 1 and cut["≤0.5 ATR"]["by_side"]["BUY"]["plans"] == 0
    assert cut["≤0.5 ATR"]["by_alignment"]["WITH-TREND"]["plans"] == 1
    assert cut["1.5–3 ATR"]["by_alignment"]["AGAINST-BIAS"]["sl"] == 1
    assert cut[pc.DEPTH_UNKNOWN]["by_alignment"]["UNKNOWN"]["plans"] == 1
    assert _lane(db, engine="scalp-v1")["≤0.5 ATR"]["all"]["plans"] == 1
    assert "session-v2" not in pc.compute_lanes(db)["cells"]
    assert _lane(db, symbol=None)["≤0.5 ATR"]["all"]["plans"] >= 2     # all symbols: SYM and OTHER together


def _ai_plan(s, user_id, outcome, r=None, *, side="SELL", entry=100.0, turn=None, bias="bearish", symbol=SYM,
             verdict="ACCEPTED"):
    from app.models.trading import AIChatTurn, AIPlan

    turn_id = 0
    if turn is not None:
        t = AIChatTurn(user_id=user_id, thread_id="pc5285", model_key_id=0, provider="anthropic", model=MODEL,
                       symbol=symbol, question="q", context={"market": turn})
        s.add(t)
        s.flush()
        turn_id = t.id
    s.add(AIPlan(turn_id=turn_id, user_id=user_id, model_key_id=0, provider="anthropic", model=MODEL, symbol=symbol,
                 side=side, entry=entry, sl=entry + 1, tp1=entry - 2, verdict=verdict, bias_at_plan=bias, stamps={},
                 outcome=outcome, r=r, scored_at=datetime.now(timezone.utc),
                 finished_at=datetime.now(timezone.utc) if outcome in ("TP1", "SL", "NO_FILL", "EXPIRED") else None))


def test_ai_half_and_the_route(db, user_client):
    from app.models.user import User

    uid = db.query(User).filter(User.phone == "+10000000001").first().id
    near = {"last_close": 99.8, "atr": 1.0}                   # 0.2 ATR away
    _ai_plan(db, uid, "TP1", 2.0, turn=near)
    _ai_plan(db, uid, "SL", -1.0, turn=near)
    _ai_plan(db, uid, "NO_FILL", turn=near)
    _ai_plan(db, uid, "EXPIRED", turn=near)
    _ai_plan(db, uid, "DATA_HOLE", turn=near)                 # a hole is never a result
    _ai_plan(db, uid, "TP1", 2.0)                             # no stored context -> DEPTH UNKNOWN, never bucket one
    _ai_plan(db, uid, "NOT SCORED", verdict="INVALID", turn=near)   # not ACCEPTED: not in the table at all
    _bar(db, T0, 100.0, "TP1", 2.0)
    db.commit()

    assert user_client.get("/ai/plan-compare.json").status_code == 200
    card = user_client.get(f"/ai/plan-compare.json?symbol={SYM.lower()}").json()
    assert card["rule"] == "plan-compare-v1" and card["symbol"] == SYM
    assert "CANNOT SEPARATE" in card["law"] and len(card["differences"]) >= 5
    assert card["lanes_state"]["state"] == "FRESH"
    assert card["lanes"][0]["engine"] == "session-v1"
    m = next(x for x in card["models"] if x["model"] == f"anthropic:{MODEL} · prompt NOT STAMPED")
    cut = {c["bucket"]: c for c in m["cuts"]}
    a = cut["≤0.5 ATR"]["all"]
    assert (a["plans"], a["not_scored"], a["resolved"], a["filled"], a["no_fill"], a["held"]) == (5, 1, 4, 3, 1, 1)
    assert a["fill_pct"] == 75.0 and a["tp1_rate"] == 50.0 and a["avg_r"] == 0.5 and "avg_r_with_held" not in a
    assert cut[pc.DEPTH_UNKNOWN]["all"]["plans"] == 1
    assert m["all"]["plans"] == 6
    pair = next(p for p in m["against"][0]["cells"] if p["bucket"] == "≤0.5 ATR" and p["cut"] == "all")
    assert m["against"][0]["engine"] == "session-v1"
    assert pair["verdict"].startswith("CANNOT SEPARATE") and "n=2" in pair["verdict"] and "n=1" in pair["verdict"]
    assert pair["ai"]["n"] == 2 and pair["lane"]["n"] == 1


def test_the_verdict_needs_the_floor_on_both_sides():
    big, small = [30, 0, 0, 5, 15, 10, 0, 20.0, 0.0], [30, 0, 0, 11, 10, 9, 0, 11.0, 0.0]
    a = pc.cuts({"≤0.5 ATR|SELL|WITH-TREND": big}, False)
    b = pc.cuts({"≤0.5 ATR|SELL|WITH-TREND": small}, True)
    v = {p["cut"]: p["verdict"] for p in pc._pairs("m", a, "session-v1", b)}
    assert v["all"].startswith("CANNOT SEPARATE") and "session-v1 n=19" in v["all"] and "m n=" not in v["all"]
    b2 = pc.cuts({"≤0.5 ATR|SELL|WITH-TREND": big}, True)
    v2 = pc._pairs("m", a, "session-v1", b2)[0]["verdict"]
    assert v2.startswith("BOTH AT OR OVER THE FLOOR") and "not a rule" in v2
    assert "better" not in v2.lower() and "winner" not in v2.lower()


def test_computing_is_never_shown_as_zero(db, monkeypatch):
    monkeypatch.setattr(pc.LANES, "cached", lambda _db: None)
    out = pc.compare(db, user_id=-1)
    assert out["lanes_state"]["state"] == "COMPUTING" and out["lanes_state"]["plans"] is None
    assert out["lanes"] == [] and "NOT zero" in out["lanes_state"]["note"]


def test_the_route_needs_a_login(client):
    assert client.get("/ai/plan-compare.json", follow_redirects=False).status_code in (302, 303, 401)


def test_read_only_and_not_warmed_by_the_sweeper():
    src = (ROOT / "app/services/plan_compare.py").read_text()
    for word in ("db.add(", "db.commit(", ".delete(", ".update(", "requests.", "httpx", "dispatch(", "order_send"):
        assert word not in src, word
    assert pc.LANES.warm_in_sweep is False                    # the freeze: no new standing load on the sweeper
    assert "plan_compare" not in (ROOT / "app/services/sweeper.py").read_text()


def test_nothing_but_its_own_route_imports_the_table():
    """Iron Rule 1 / no model in the decision path: no lane, gate, desk, sweeper or notifier reads this table."""
    app = ROOT / "app"
    users = {str(p.relative_to(app)) for p in app.rglob("*.py") if "plan_compare" in p.read_text()}
    assert users == {"routers/ai_chart.py"}
