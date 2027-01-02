"""v5.326 — the PROVING GROUND: where each strategy stands by its own record, decided by printed rules.

Shyam, 2 Jan 2027: "automatic validation, automatic strategy selection … 20 successful observations are not
automatically permission to trade. The system must evaluate actual performance, not merely the number of
observations … automatically suspend a strategy when its validation or risk conditions deteriorate. It must never
silently resume a suspended strategy without satisfying the recovery criteria."

What these tests hold:
  1. his three stages, and that the count alone never passes anything;
  2. the review: costs known, the oldest 80 % above zero by its whole interval, the newest 20 % above zero, the
     worst fall inside the limit, enough days, a live record;
  3. suspension is automatic and recovery is never silent;
  4. the record is counted by PLANS, exactly as the lanes' own cells count it;
  5. every change of state is written down once, and a hold is a person's act in the audit log;
  6. no unit is eligible to trade, and nothing that plans, gates or sends an order reads this module.
"""
import ast
from datetime import datetime, timedelta, timezone
from pathlib import Path

from app.database import SessionLocal

UTC = timezone.utc
ROOT = Path(__file__).resolve().parents[1]
NOW = datetime(2013, 9, 2, 12, 0, tzinfo=UTC)          # years away from every other test's lane rows
GOOD = [1.0, 1.0, -1.0]                                  # mean +0.333R: two wins of 1R for each loss of 1R


def _series(rs, end=NOW, cost=0.01, step_days=1):
    n = len(rs)
    return [(end - timedelta(days=(n - i) * step_days), float(r), cost) for i, r in enumerate(rs)]


def _cycle(pattern, n):
    return [pattern[i % len(pattern)] for i in range(n)]


# ── 1. the stages ─────────────────────────────────────────────────────────────────────────────
def test_his_three_stages_and_the_count_alone_passes_nothing():
    from app.services import proving as pv

    m = pv.measure(_series([1.0] * 19), NOW)
    assert pv.decide(m)[0] == pv.INSUFFICIENT and "under 20" in pv.decide(m)[1][0]
    # twenty wins out of twenty is PROVISIONAL, not a pass: "20 successful observations are not permission"
    m = pv.measure(_series([1.0] * 20), NOW)
    assert pv.decide(m)[0] == pv.PROVISIONAL
    m = pv.measure(_series([1.0] * 99), NOW)
    state, why = pv.decide(m)
    assert state == pv.PROVISIONAL and "nothing is assumed" in why[0]
    # a hundred plans of a LOSING record: reviewed, and failed on the numbers
    m = pv.measure(_series(_cycle([-1.0, -1.0, 1.0], 150)), NOW)
    state, why = pv.decide(m)
    assert state == pv.FAILED and any("not wholly above zero" in w for w in why)
    # a hundred and fifty of a winning one: passed ON PAPER
    m = pv.measure(_series(_cycle(GOOD, 150)), NOW)
    assert pv.decide(m) == (pv.PASSED, [])
    assert m["n"] == 150 and m["wins"] == 100 and m["win_pct"] == 66.7 and m["net"]["word"] == "POSITIVE"
    assert m["search"]["n"] == 120 and m["tail"]["n"] == 30 and m["cost_r"] == 0.01
    assert m["gross_mean"] == 0.333 and m["net"]["mean"] == 0.323 and m["avg_win"] == 1.0 and m["avg_loss"] == -1.0
    assert pv.STAGE[pv.INSUFFICIENT].startswith("stage 1") and "trading prohibited" in pv.STAGE[pv.INSUFFICIENT]


# ── 2. the review ─────────────────────────────────────────────────────────────────────────────
def test_the_cost_must_be_known_and_it_is_taken_off_every_plan():
    from app.services import proving as pv

    m = pv.measure(_series(_cycle(GOOD, 150), cost=None), NOW)
    state, why = pv.decide(m)
    assert state == pv.FAILED and why == [pv.review(m)[0]] and "NOT KNOWN refuses" in why[0]
    assert m["net"]["word"] == "UNKNOWN" and m["gross_mean"] == 0.333 and m["max_dd_r"] is None
    # a record that only wins before costs: +0.333R gross and 0.40R of spread — it loses, and it does not pass
    assert pv.decide(pv.measure(_series(_cycle(GOOD, 150), cost=0.001), NOW))[0] == pv.PASSED
    # a cost of exactly zero is not a known cost (5.327): the broker shows no spread, so the cost is a commission
    state, why = pv.decide(pv.measure(_series(_cycle(GOOD, 150), cost=0.0), NOW))
    assert state == pv.FAILED and "commission" in why[0]
    m = pv.measure(_series(_cycle(GOOD, 150), cost=0.40), NOW)
    assert m["gross_mean"] == 0.333 and m["net"]["mean"] == -0.067 and pv.decide(m)[0] == pv.FAILED
    # the median of what is stored, applied to every plan — plans with no stored spread included
    mixed = [(t, r, 0.02 if i % 2 else None) for i, (t, r, _) in enumerate(_series(_cycle(GOOD, 150)))]
    m = pv.measure(mixed, NOW)
    assert m["cost_r"] == 0.02 and m["cost_known"] == 75 and m["net"]["n"] == 150


def test_the_newest_fifth_is_judged_apart_from_the_part_that_chose():
    from app.services import proving as pv

    # a fine first 80 % and a losing newest 20 %: the whole record still looks good, and it does not pass
    rs = _cycle(GOOD, 160) + _cycle([-1.0, 1.0], 40)
    m = pv.measure(_series(rs), NOW)
    assert m["net"]["mean"] > 0 and m["search"]["lo"] > 0 and m["tail"]["mean"] < 0
    state, why = pv.decide(m)
    assert state == pv.FAILED and len(why) == 1 and "the newest 40 plans" in why[0] and "did not see" in why[0]
    # a losing first part is not rescued by a fine newest part
    rs = _cycle([-1.0, 1.0], 160) + _cycle(GOOD, 40)
    state, why = pv.decide(pv.measure(_series(rs), NOW))
    assert state == pv.FAILED and "the oldest 80 %" in why[0]


def test_the_worst_fall_the_days_and_a_record_that_stopped():
    from app.services import proving as pv

    assert pv.max_drawdown([1, 1, -1, -1, -1, 1, 1]) == 3.0 and pv.max_drawdown([]) == 0.0
    assert pv.max_drawdown([-2, -1, 5, -1]) == 3.0                 # a fall from the start counts: 0 is a peak
    # a winning record with one run of 25 losses inside its newest 200 plans: over the limit of twenty R
    rs = _cycle([2.0, 2.0, -1.0], 120) + [-1.0] * 25 + _cycle([2.0, 2.0, -1.0], 150)
    m = pv.measure(_series(rs), NOW)
    assert m["max_dd_r"] > pv.MAX_DD_R and m["worst_streak"] >= 25
    assert any("worst fall" in w and "over the limit of 20R" in w for w in pv.decide(m)[1])
    # the same run, 300 plans ago: it is outside the window — remembered (max_dd_all), not held against today
    m = pv.measure(_series(_cycle([2.0, 2.0, -1.0], 60) + [-1.0] * 25 + _cycle([2.0, 2.0, -1.0], 300)), NOW)
    assert m["max_dd_all"] > pv.MAX_DD_R and m["max_dd_r"] < 5 and pv.decide(m)[0] == pv.PASSED
    # 150 plans born on 15 days (ten a day) are one stretch of market
    packed = [(NOW - timedelta(days=15 - i // 10, minutes=i), r, 0.01) for i, r in enumerate(_cycle(GOOD, 150))]
    m = pv.measure(sorted(packed), NOW)
    assert m["days"] <= 16 and any("under the floor of 20" in w for w in pv.decide(m)[1])
    # a fine record whose newest result is a month old cannot be watched
    m = pv.measure(_series(_cycle(GOOD, 150), end=NOW - timedelta(days=30)), NOW)
    assert m["age_days"] > 14 and any("cannot be watched" in w for w in pv.decide(m)[1])


# ── 3. suspension and recovery ────────────────────────────────────────────────────────────────
def test_a_passed_unit_is_suspended_by_itself_and_comes_back_only_by_the_rule():
    from app.services import proving as pv

    good = _cycle(GOOD, 150)
    assert pv.decide(pv.measure(_series(good), NOW), pv.PASSED)[0] == pv.PASSED
    # thirty plans of loss after it passed: the last thirty read NEGATIVE — suspended, by itself
    worse = good + _cycle([-1.0, -1.0, -1.0, 1.0], 30)
    m = pv.measure(_series(worse), NOW)
    state, why = pv.decide(m, pv.PASSED)
    assert state == pv.SUSPENDED and why
    # the SAME numbers from a unit that never passed read REVIEW FAILED, not SUSPENDED
    assert pv.decide(m, pv.FAILED)[0] == pv.FAILED
    # suspended at n=180. Ten good plans later: not enough new evidence, whatever the record says
    ten = worse + _cycle(GOOD, 10)
    m = pv.measure(_series(ten), NOW, since_n=180)
    state, why = pv.decide(m, pv.SUSPENDED, 180)
    assert state == pv.SUSPENDED and "10 plan(s) resolved since the suspension, 20 needed" in why[0]
    # twenty-one new plans that LOSE: still suspended, and it says why
    lose = worse + _cycle([-1.0, 1.0, -1.0], 21)
    m = pv.measure(_series(lose), NOW, since_n=180)
    state, why = pv.decide(m, pv.SUSPENDED, 180)
    assert state == pv.SUSPENDED and "since the suspension" in why[0] and "not above zero" in why[0]
    # sixty new good plans: the new ones are positive AND the whole review passes again — recovered
    back = worse + _cycle(GOOD, 60)
    m = pv.measure(_series(back), NOW, since_n=180)
    assert m["since"]["n"] == 60 and m["since"]["mean"] > 0
    assert pv.decide(m, pv.SUSPENDED, 180) == (pv.PASSED, [])
    # a hold by the administrator keeps it suspended whatever the numbers say
    state, why = pv.decide(m, pv.SUSPENDED, 180, hold=True)
    assert state == pv.SUSPENDED and why[0] == "held by the administrator"


def test_no_unit_is_eligible_to_trade_under_this_rule():
    from app.services import proving as pv

    for state in pv.STATES:
        ok, why = pv.trading_eligible(state)
        assert ok is False and pv.NOT_ELIGIBLE in why
    ok, why = pv.trading_eligible(pv.PASSED)
    assert why == [pv.NOT_ELIGIBLE] and "never a gate authority" in why[0]
    assert "its record reads REVIEW FAILED" in pv.trading_eligible(pv.FAILED)[1]


# ── 4. the record, by plans ───────────────────────────────────────────────────────────────────
def _wipe(db, symbols):
    from app.models.trading import Candle, InstrumentSpec, LaneObservation, ProvingEvent, ProvingUnit

    db.query(Candle).filter(Candle.symbol.in_(symbols)).delete(synchronize_session=False)
    db.query(InstrumentSpec).filter(InstrumentSpec.symbol.in_(symbols)).delete(synchronize_session=False)
    ids = [u.id for u in db.query(ProvingUnit).filter(ProvingUnit.symbol.in_(symbols)).all()]
    if ids:
        db.query(ProvingEvent).filter(ProvingEvent.unit_id.in_(ids)).delete(synchronize_session=False)
    db.query(ProvingUnit).filter(ProvingUnit.symbol.in_(symbols)).delete(synchronize_session=False)
    db.query(LaneObservation).filter(LaneObservation.symbol.in_(symbols)).delete(synchronize_session=False)
    db.commit()


def _plans(db, engine, symbol, rs, end=NOW, points=10.0, start_entry=1000.0, digits=2, lane_spread=820.0):
    """Plans with the bar each was born on. The bar carries its spread in MT5 POINTS (10 points at 2 digits = 0.1
    of price; over a stop of 10 that is 0.01R). The lane row's own `spread` column carries a number that must
    NOT be read (820: what the box printed for SOL on 2 Jan 2027)."""
    from app.models.trading import Candle, InstrumentSpec, LaneObservation

    if digits is not None and not db.query(InstrumentSpec).filter_by(symbol=symbol).first():
        db.add(InstrumentSpec(symbol=symbol, server="test", contract_size=1.0, digits=digits, source="test"))
    n = len(rs)
    for i, r in enumerate(rs):
        entry = start_entry + i
        ts = end - timedelta(days=n - i)
        db.add(LaneObservation(symbol=symbol, engine=engine, tf="1h", bar_ts=ts,
                               decision="BUY", entry=entry, sl=entry - 10.0, structure="HH/HL",
                               outcome="TP1" if r > 0 else "SL", outcome_r=r, spread=lane_spread))
        if not db.query(Candle.id).filter_by(symbol=symbol, tf="1h", ts=ts).first():
            db.add(Candle(symbol=symbol, tf="1h", ts=ts, open=entry, high=entry, low=entry, close=entry,
                          spread=points, source="mt5:test"))
    db.commit()


def test_one_plan_is_one_result_exactly_as_the_lanes_cells_count_it(client):
    from app.models.trading import LaneObservation
    from app.services import lane_cells, proving as pv

    with SessionLocal() as db:
        _wipe(db, ["PRVA"])
        _plans(db, "auto-v1", "PRVA", _cycle(GOOD, 30))
        # the plan at entry 1000 stood for three more bars, each resolved differently: the FIRST bar speaks
        for k in range(1, 4):
            db.add(LaneObservation(symbol="PRVA", engine="auto-v1", tf="1h", bar_ts=NOW - timedelta(days=30, hours=-k),
                                   decision="BUY", entry=1000.0, sl=990.0, structure="HH/HL", outcome="SL",
                                   outcome_r=-1.0, spread=0.1))
        # a WAIT, a pending plan and a plan that never filled are not results
        db.add(LaneObservation(symbol="PRVA", engine="auto-v1", tf="1h", bar_ts=NOW - timedelta(hours=5), decision="WAIT"))
        db.add(LaneObservation(symbol="PRVA", engine="auto-v1", tf="1h", bar_ts=NOW - timedelta(hours=4), decision="BUY",
                               entry=5.0, sl=4.0, structure="HH/HL", outcome="PENDING"))
        db.add(LaneObservation(symbol="PRVA", engine="auto-v1", tf="1h", bar_ts=NOW - timedelta(hours=3), decision="BUY",
                               entry=6.0, sl=5.0, structure="HH/HL", outcome="NO_FILL", outcome_r=None))
        db.commit()
        series = pv.paper_lane_series(db)[("auto-v1", "PRVA")]
        assert len(series) == 30 and series[0][1] == 1.0 and series == sorted(series)
        assert series[0][2] == 0.01          # the BAR's 10 points x 0.01 a point = 0.1, over a stop of 10
        cells = lane_cells.compute_plans(db)["cells"]
        theirs = sum(part[0] for group in cells.values() for sym, part in group.items() if sym == "PRVA")
        assert theirs == len(series)
        _wipe(db, ["PRVA"])


def test_the_cost_is_the_bars_points_through_the_point_size_never_the_lane_rows_number(client):
    """5.327. On the box the lane row's `spread` held MT5 POINTS (SOL 820.0 on a price of 57.9) and proving-v1
    divided it by the stop as a price: "cost 2107R". The cost is now read from the candle of the plan's own bar,
    through the broker's point size. What cannot be converted is NOT KNOWN; it is never a number."""
    from app.models.trading import Candle, InstrumentSpec, ProvingUnit
    from app.services import proving as pv

    syms = ["PRVP", "PRVQ", "PRVR", "PRVS"]
    with SessionLocal() as db:
        _wipe(db, syms)
        _plans(db, "auto-v1", "PRVP", _cycle(GOOD, 150), points=820.0, digits=3)      # 0.82 of price over 10: 0.082R
        _plans(db, "auto-v1", "PRVQ", _cycle(GOOD, 150), digits=None)                  # no point size anywhere
        _plans(db, "auto-v1", "PRVR", _cycle(GOOD, 150), points=0.0)                   # the broker shows no spread
        _plans(db, "auto-v1", "PRVS", _cycle(GOOD, 150))
        db.query(Candle).filter(Candle.symbol == "PRVS").delete()                      # the bars are gone
        db.commit()
        notes: dict = {}
        series = pv.paper_lane_series(db, notes)
        assert {round(c, 4) for _, _, c in series[("auto-v1", "PRVP")]} == {0.082}
        assert notes["PRVP"]["point"] == 0.001 and "digits=3" in notes["PRVP"]["source"]
        assert all(c is None for _, _, c in series[("auto-v1", "PRVQ")]) and notes["PRVQ"]["point"] is None
        assert all(c is None for _, _, c in series[("auto-v1", "PRVR")])     # 5.328: 0 points states no cost
        assert all(c is None for _, _, c in series[("auto-v1", "PRVS")])
        pv.run(db, NOW)
        u = {x.symbol: x for x in db.query(ProvingUnit).filter(ProvingUnit.symbol.in_(syms), ProvingUnit.rule == pv.RULE)}
        assert u["PRVP"].state == pv.PASSED and u["PRVP"].metrics["cost_r"] == 0.082
        assert "digits=3" in u["PRVP"].metrics["cost_source"]
        assert u["PRVQ"].state == pv.FAILED and "NOT KNOWN" in u["PRVQ"].reasons[0]
        assert u["PRVS"].state == pv.FAILED and "NOT KNOWN" in u["PRVS"].reasons[0]
        # a spread of zero points is not "no cost": the cost is a commission nobody stored
        assert u["PRVR"].state == pv.FAILED and "0 of 150 plans have a bar that states a spread" in u["PRVR"].reasons[0]
        assert u["PRVR"].metrics["cost_r"] is None
        src = (ROOT / "app/services/proving.py").read_text()
        assert "L.spread" not in src and "C.spread" in src and "point_size" in src
        _wipe(db, syms)


def test_a_bar_that_says_zero_points_is_left_out_of_the_median(client):
    """5.328. His U38 paste: scalp-v1 XRP "0.000R of 2023" while its newest bar said 21 points. A stored 0 is
    "not kept" as often as "free": it states no cost, and it may not pull the median to nothing."""
    from app.models.trading import Candle, ProvingUnit
    from app.services import proving as pv

    with SessionLocal() as db:
        _wipe(db, ["PRVU", "PRVV"])
        _plans(db, "auto-v1", "PRVU", _cycle(GOOD, 150), points=10.0)
        _plans(db, "auto-v1", "PRVV", _cycle(GOOD, 150), points=10.0)
        bars = db.query(Candle).filter(Candle.symbol == "PRVU").order_by(Candle.ts).all()
        for b in bars[:100]:                       # 100 of 150 bars say 0 points: the median of all would be 0
            b.spread = 0.0
        for b in db.query(Candle).filter(Candle.symbol == "PRVV").order_by(Candle.ts).all()[:140]:
            b.spread = 0.0                         # only 10 bars state a spread: under the floor of 20
        db.commit()
        pv.run(db, NOW)
        u = {x.symbol: x for x in db.query(ProvingUnit).filter(ProvingUnit.symbol.in_(["PRVU", "PRVV"]), ProvingUnit.rule == pv.RULE)}
        assert u["PRVU"].metrics["cost_r"] == 0.01 and u["PRVU"].metrics["cost_known"] == 50
        assert u["PRVU"].state == pv.PASSED
        assert u["PRVV"].metrics["cost_r"] is None and u["PRVV"].metrics["cost_known"] == 10
        assert u["PRVV"].state == pv.FAILED and "10 of 150 plans have a bar that states a spread" in u["PRVV"].reasons[0]
        _wipe(db, ["PRVU", "PRVV"])


def test_the_second_reading_is_a_record_of_its_own_and_comes_first(client, monkeypatch):
    """5.328. lane-resolve-v2 does not count a target on the bar that fills the limit (FIVE_CHECKS, 2 Dec 2026:
    993 of 16,252 wins were shown false). It scores every engine, v1 and v2, in its own columns; on the box
    144,665 rows of the v2 engines were read by nothing here."""
    from app.models.trading import LaneObservation, ProvingUnit
    from app.services import collector_v2, proving as pv

    with SessionLocal() as db:
        _wipe(db, ["PRVW"])
        _plans(db, "auto-v1", "PRVW", _cycle(GOOD, 150))                       # the first reading: +0.333R
        rows = db.query(LaneObservation).filter_by(symbol="PRVW", engine="auto-v1").order_by(LaneObservation.bar_ts).all()
        for i, o in enumerate(rows):                                           # the second: every third win was on the fill bar
            r = o.outcome_r if not (o.outcome_r > 0 and i % 3 == 0) else -1.0
            o.outcome_v2, o.outcome_r_v2 = ("TP1" if r > 0 else "SL"), r
        _plans(db, "auto-v2", "PRVW", _cycle(GOOD, 30), start_entry=8000.0)    # a v2 engine: only the second reading has it
        for o in db.query(LaneObservation).filter_by(symbol="PRVW", engine="auto-v2").all():
            o.outcome_v2, o.outcome_r_v2, o.outcome, o.outcome_r = o.outcome, o.outcome_r, "PENDING", None
        db.commit()
        one, two = pv.paper_lane_series(db), pv.paper_lane_series_r2(db)
        assert set(k for k in one if k[1] == "PRVW") == {("auto-v1", "PRVW")}
        assert set(k for k in two if k[1] == "PRVW") == {("auto-v1", "PRVW"), ("auto-v2", "PRVW")}
        assert len(two[("auto-v1", "PRVW")]) == 150 and len(two[("auto-v2", "PRVW")]) == 30
        assert sum(r for _, r, _ in two[("auto-v1", "PRVW")]) < sum(r for _, r, _ in one[("auto-v1", "PRVW")])
        pv.run(db, NOW)
        units = {(u.source, u.strategy): u for u in db.query(ProvingUnit).filter_by(symbol="PRVW", rule=pv.RULE)}
        assert set(units) == {("paper-lane", "auto-v1"), ("paper-lane-r2", "auto-v1"), ("paper-lane-r2", "auto-v2")}
        assert units[("paper-lane", "auto-v1")].state == pv.PASSED             # the flattering reading passes
        assert units[("paper-lane-r2", "auto-v1")].state == pv.FAILED          # the stricter one does not
        assert units[("paper-lane-r2", "auto-v1")].metrics["gross_mean"] < 0 < units[("paper-lane", "auto-v1")].metrics["gross_mean"]
        assert units[("paper-lane-r2", "auto-v2")].state == pv.PROVISIONAL
        mine = [r for r in pv.board(db, NOW)["rows"] if r["symbol"] == "PRVW"]
        assert [r["source"] for r in mine][:2] == ["paper-lane-r2", "paper-lane-r2"] and mine[-1]["source"] == "paper-lane"
        assert list(pv.SOURCES) == ["paper-lane-r2", "paper-lane"]
        # the columns are not in the database (code ahead of its migration): empty, never a crash
        monkeypatch.setattr(collector_v2, "v2_columns_present", lambda db: False)
        assert pv.paper_lane_series_r2(db) == {}
        monkeypatch.undo()
        # a source that cannot be read costs itself only: the other one is still measured and stored
        def boom(db, notes=None):
            raise RuntimeError("columns gone")
        monkeypatch.setitem(pv.SOURCES["paper-lane-r2"], "series", boom)
        out = pv.run(db, NOW)
        assert out["faults"] == ["paper-lane-r2: RuntimeError"] and out["units"] >= 1
        _wipe(db, ["PRVW"])


def test_the_rows_of_the_first_rule_stay_stored_and_are_shown_nowhere(client):
    from app.models.trading import ProvingEvent, ProvingUnit
    from app.services import proving as pv

    assert pv.RULE == "proving-v3"
    with SessionLocal() as db:
        _wipe(db, ["PRVT"])
        old = ProvingUnit(rule="proving-v1", source="paper-lane", strategy="scalp-v1", symbol="PRVT",
                          state=pv.FAILED, n=1761, metrics={"cost_r": 1987.041}, reasons=["net -1987.049R"])
        db.add(old)
        db.flush()
        db.add(ProvingEvent(unit_id=old.id, from_state="", to_state=pv.FAILED, reason="first reading"))
        db.commit()
        _plans(db, "scalp-v1", "PRVT", _cycle(GOOD, 30))
        pv.run(db, NOW)
        b = pv.board(db, NOW)
        mine = [r for r in b["rows"] if r["symbol"] == "PRVT"]
        assert len(mine) == 1 and mine[0]["n"] == 30 and mine[0]["m"]["cost_r"] == 0.01
        assert all("unit " not in e["unit"] for e in b["events"])            # no event of a unit the page cannot name
        assert db.query(ProvingUnit).filter_by(symbol="PRVT", rule="proving-v1").count() == 1   # kept, not deleted
        _wipe(db, ["PRVT"])


# ── 5. the pass, its events, the hold ─────────────────────────────────────────────────────────
def test_the_pass_moves_states_and_writes_each_move_once(client):
    from app.models.trading import ProvingEvent, ProvingUnit
    from app.services import proving as pv

    syms = ["PRVB", "PRVC", "PRVD"]
    with SessionLocal() as db:
        _wipe(db, syms)
        _plans(db, "auto-v1", "PRVB", _cycle(GOOD, 150))                 # passes
        _plans(db, "scalp-v1", "PRVC", _cycle([-1.0, 1.0, -1.0], 150))   # fails
        _plans(db, "swing-v1", "PRVD", [1.0] * 12)                       # under 20
        _plans(db, "swing-v2", "PRVD", [1.0] * 30, start_entry=7000.0)   # a v2 engine: its results live elsewhere
        out = pv.run(db, NOW)
        assert out["units"] >= 3 and out["created"] >= 3
        units = {u.symbol: u for u in db.query(ProvingUnit).filter(ProvingUnit.symbol.in_(syms)).all()}
        assert units["PRVB"].state == pv.PASSED and units["PRVC"].state == pv.FAILED
        assert units["PRVD"].state == pv.INSUFFICIENT and units["PRVD"].strategy == "swing-v1" and units["PRVD"].n == 12
        assert not [k for k in pv.paper_lane_series(db) if k[0].endswith("-v2")]      # the v2 engines are not read
        assert units["PRVB"].n == 150 and units["PRVB"].metrics["net"]["word"] == "POSITIVE" and units["PRVB"].reasons == []
        ids = [u.id for u in units.values()]
        ev = db.query(ProvingEvent).filter(ProvingEvent.unit_id.in_(ids)).all()
        assert len(ev) == 3 and all(e.from_state == "" and e.reason == "first reading" and e.actor == "sweeper" for e in ev)
        # a second pass over the same record moves nothing and writes nothing
        assert pv.run(db, NOW)["moved"] == 0
        assert db.query(ProvingEvent).filter(ProvingEvent.unit_id.in_(ids)).count() == 3
        # the passed unit deteriorates: thirty losing plans — suspended by the next pass, with the numbers
        later = NOW + timedelta(days=31)
        _plans(db, "auto-v1", "PRVB", _cycle([-1.0, -1.0, -1.0, 1.0], 30), end=later, start_entry=5000.0)
        pv.run(db, later)
        db.expire_all()
        b = db.query(ProvingUnit).filter_by(symbol="PRVB").one()
        assert b.state == pv.SUSPENDED and b.suspended_n == 180 and b.reasons
        e = db.query(ProvingEvent).filter_by(unit_id=b.id).order_by(ProvingEvent.id.desc()).first()
        assert e.from_state == pv.PASSED and e.to_state == pv.SUSPENDED and e.numbers["n"] == 180
        # sixty good plans later it recovers, and that is written too
        much = later + timedelta(days=61)
        _plans(db, "auto-v1", "PRVB", _cycle(GOOD, 60), end=much, start_entry=9000.0)
        pv.run(db, much)
        db.expire_all()
        b = db.query(ProvingUnit).filter_by(symbol="PRVB").one()
        assert b.state == pv.PASSED and b.suspended_n is None and b.suspended_at is None
        e = db.query(ProvingEvent).filter_by(unit_id=b.id).order_by(ProvingEvent.id.desc()).first()
        assert e.from_state == pv.SUSPENDED and e.to_state == pv.PASSED and "recovered" in e.reason
        assert db.query(ProvingEvent).filter_by(unit_id=b.id).count() == 3
        _wipe(db, syms)


def test_a_hold_is_a_persons_act_and_lifting_it_never_makes_a_unit_pass(client, admin_client, user_client):
    from app.models.user import AuditLog
    from app.models.trading import ProvingEvent, ProvingUnit
    from app.services import proving as pv

    with SessionLocal() as db:
        _wipe(db, ["PRVE", "PRVF"])
        _plans(db, "auto-v1", "PRVE", _cycle(GOOD, 150))
        _plans(db, "auto-v1", "PRVF", _cycle(GOOD, 40))
        pv.run(db, NOW)
        e_id = db.query(ProvingUnit).filter_by(symbol="PRVE").one().id
        f_id = db.query(ProvingUnit).filter_by(symbol="PRVF").one().id
        before = db.query(AuditLog).filter(AuditLog.action.like("proving.hold.%")).count()
    # a standard user may read the page and may not hold anything
    assert user_client.get("/proving").status_code == 200
    assert user_client.post("/proving/hold", data={"unit_id": e_id, "on": 1}, follow_redirects=False).status_code == 403
    r = admin_client.post("/proving/hold", data={"unit_id": e_id, "on": 1, "note": "checking the feed"}, follow_redirects=False)
    assert r.status_code == 303 and "done" in r.headers["location"]
    admin_client.post("/proving/hold", data={"unit_id": f_id, "on": 1}, follow_redirects=False)
    with SessionLocal() as db:
        e = db.get(ProvingUnit, e_id)
        assert e.state == pv.SUSPENDED and e.hold and e.hold_note == "checking the feed" and e.suspended_n == 150
        assert db.query(AuditLog).filter(AuditLog.action == "proving.hold.set").count() >= before + 2
        pv.run(db, NOW)                                   # the pass does not undo a person's hold
        db.expire_all()
        assert db.get(ProvingUnit, e_id).state == pv.SUSPENDED
        assert db.get(ProvingUnit, e_id).reasons[0] == "held by the administrator"
    # the same hold twice is refused; lifting it is logged and the unit STAYS suspended
    again = admin_client.post("/proving/hold", data={"unit_id": e_id, "on": 1}, follow_redirects=False)
    assert "refused" in again.headers["location"]
    admin_client.post("/proving/hold", data={"unit_id": e_id, "on": 0}, follow_redirects=False)
    admin_client.post("/proving/hold", data={"unit_id": f_id, "on": 0}, follow_redirects=False)
    with SessionLocal() as db:
        assert db.query(AuditLog).filter(AuditLog.action == "proving.hold.lift").count() >= 2
        pv.run(db, NOW)
        db.expire_all()
        e, f = db.get(ProvingUnit, e_id), db.get(ProvingUnit, f_id)
        assert e.hold is False and e.state == pv.SUSPENDED
        assert "0 plan(s) resolved since the suspension, 20 needed" in e.reasons[0]
        # the unit that never had a pass goes back to its own stage
        assert f.state == pv.PROVISIONAL and f.hold is False
        last = db.query(ProvingEvent).filter_by(unit_id=e_id).order_by(ProvingEvent.id.desc()).first()
        assert "hold lifted" in last.reason and last.actor.startswith("admin #")
        _wipe(db, ["PRVE", "PRVF"])


def test_the_page_says_where_each_unit_stands_and_that_none_may_trade(client, user_client, admin_client):
    from app.services import proving as pv

    with SessionLocal() as db:
        _wipe(db, ["PRVG", "PRVH"])
        _plans(db, "auto-v1", "PRVG", _cycle(GOOD, 150))
        _plans(db, "scalp-v1", "PRVH", _cycle([-1.0, 1.0, -1.0], 150))
        pv.run(db)                                         # the real clock: the page reads "last pass" from it
    html = user_client.get("/proving").text
    assert "Proving Ground" in html and "Eligible to trade: 0 of" in html and "never a gate authority" in html
    assert 'data-unit="auto-v1|PRVG"' in html and 'data-unit="scalp-v1|PRVH"' in html
    assert html.count('class="proving-count') == 5 and "would pass by luck alone" in html
    assert "trading prohibited" in html and "never the count alone" in html and "first reading" in html
    assert 'action="/proving/hold"' not in html            # the hold is the administrator's
    assert 'action="/proving/hold"' in admin_client.get("/proving").text
    assert 'href="/proving"' in user_client.get("/dashboard").text
    with SessionLocal() as db:
        b = pv.board(db)
        assert b["eligible"] == 0 and b["stale"] is False and all(r["eligible"] is False for r in b["rows"])
        # a pass that is three hours old is said, not shown as fresh
        assert pv.board(db, datetime.now(UTC) + timedelta(hours=4))["stale"] is True
        _wipe(db, ["PRVG", "PRVH"])


def test_a_faulting_context_source_of_the_asset_reading_rolls_the_session_back():
    """5.327, known since 5.325: on Postgres one failed statement refuses the whole transaction."""
    from app.services import asset_reading as ar

    class Db:
        rolled = 0

        def rollback(self):
            self.rolled += 1

    db = Db()

    def boom():
        raise RuntimeError("statement failed")

    value, fault = ar._safe("positioning", boom, {}, db)
    assert value == {} and "positioning unavailable (RuntimeError" in fault and db.rolled == 1
    assert ar._safe("calendar", lambda: 7, None, db) == (7, "") and db.rolled == 1
    assert ar._safe("old caller", boom, None)[1]                      # without a session it still says why
    src = (ROOT / "app/services/asset_reading.py").read_text()
    calls = [line for line in src.splitlines() if "= _safe(" in line]
    assert len(calls) == 6 and src.count(", db)") >= 6


# ── 6. the fence ──────────────────────────────────────────────────────────────────────────────
def _imports(path: Path) -> set[str]:
    names = set()
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module)
            names.update(f"{node.module}.{a.name}" for a in node.names)
        elif isinstance(node, ast.Import):
            names.update(a.name for a in node.names)
    return names


def test_nothing_that_plans_gates_or_sends_reads_the_proving_ground():
    readers = set()
    for top in ("app", "agents", "investplan", "cryptohunter", "stockhunter", "turning_point", "scripts"):
        for path in (ROOT / top).rglob("*.py"):
            rel = path.relative_to(ROOT).as_posix()
            text = path.read_text()
            if rel != "app/services/proving.py" and ("services.proving" in text or "import proving" in text):
                readers.add(rel)
    assert readers == {"app/routers/proving_page.py", "app/services/sweeper.py"}, readers
    mine = _imports(ROOT / "app/services/proving.py")
    whole = {"planner", "risk", "desk", "autonomous", "algo", "tt", "notify", "telegram", "orders", "bridge"}
    inside = ("executor", "dispatch", "mt5", "ai_")
    for name in mine:
        for part in name.split("."):
            assert part not in whole and not any(b in part for b in inside), name
    # it reads the lanes' tape and writes only its own two tables
    src = (ROOT / "app/services/proving.py").read_text()
    assert "db.delete(" not in src and "LaneObservation(" not in src
    from app.models.trading import ProvingEvent, ProvingUnit

    for table in (ProvingUnit.__table__, ProvingEvent.__table__):
        cols = set(table.columns.keys())
        assert not cols & {"lot", "lots", "volume", "ticket", "order_id", "account_id", "sl", "tp", "entry"}
    for rel in ("app/services/tt", "app/routers/trade_terminal.py", "app/routers/planner.py", "app/services/desk.py"):
        p = ROOT / rel
        for f in ([p] if p.is_file() else p.rglob("*.py")):
            assert "proving" not in f.read_text(), f


def test_the_sweeper_runs_the_pass_on_its_own_session_once_an_hour(client, monkeypatch):
    from app.services import proving as pv

    src = (ROOT / "app/services/sweeper.py").read_text()
    i = src.index("from app.services.proving import maybe_run")
    block = src[i - 300:i + 500]
    assert "SessionLocal" in block and "pdb.close()" in block and 'log.exception("proving ground pass failed")' in block
    with SessionLocal() as db:
        monkeypatch.setattr(pv, "_last_run", {"at": -1e12})
        assert pv.maybe_run(db) is not None and pv.maybe_run(db) is None      # inside the hour: nothing

        def boom(*a, **k):
            raise RuntimeError("tape offline")

        monkeypatch.setattr(pv, "run", boom)
        assert pv.maybe_run(db, force=True)["fault"] is True


def test_the_two_new_tables_ship_with_their_migration_note():
    from app.database import Base

    assert "proving_units" in Base.metadata.tables and "proving_events" in Base.metadata.tables
    log = (ROOT / "docs/CHANGELOG.md").read_text()
    entry = log[log.index("## 5.326 —"):log.index("## 5.325")]
    assert "proving_units" in entry and "proving_events" in entry and "create_all" in entry and "ALTER" in entry
    assert "What it is NOT" in entry
    plan = (ROOT / "docs/AUTONOMOUS_SYSTEM_PLAN.md").read_text()
    for step in ("STEP 1", "STEP 2", "STEP 3", "STEP 4"):
        assert step in plan
