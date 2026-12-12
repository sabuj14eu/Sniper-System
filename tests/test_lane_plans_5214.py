"""v5.214 — lane-cells-v2: one plan, one result; a floor on days; v1 untouched beside it.

Why (the box, 2026-11-21): `lane_observations` is one row per bar and a lane holds one plan across several
bars. Counted by bars, 122 cells read POSITIVE or NEGATIVE; counted by plans, 72 of them do not keep the word.

Pinned: a plan is one entry level in a cell, whatever its stop does; its FIRST resolved fill speaks; a plan
that returns after a pause is the same plan; rows that are not fills never count; the bar count and the day
count ride beside the plan count; under 20 days the word is UNKNOWN whatever the interval says; a single stock
is never pooled; `lane_history` (v1, bars) returns exactly what it did; the board, the lane payload and the
WHY row carry the plan reading as NEW keys; nothing that decides reads it.
"""
from __future__ import annotations

import pathlib
from datetime import datetime, timedelta, timezone

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SYM, OTHER, STOCK = "LP5214", "LP5214X", "AAPL"
U = timezone.utc
T0 = datetime(2026, 6, 1, 12, tzinfo=U)


def _bar(db, engine, symbol, ts, entry, r, *, sl=None, structure="LH/LL", decision="SELL", outcome=None):
    from app.models.trading import LaneObservation

    db.add(LaneObservation(symbol=symbol, engine=engine, tf="15m", lookback=24, bar_ts=ts, decision=decision,
                           order_type=f"{decision} LIMIT", entry=entry, sl=sl if sl is not None else entry + 1.0,
                           tp1=entry - 2.0, structure=structure, atr=1.0, last_close=entry - 0.5,
                           outcome=outcome or ("TP1" if (r or 0) > 0 else "SL" if (r or 0) < 0 else "TIMEOUT"),
                           outcome_r=r, evaluated_at=ts + timedelta(hours=12)))


def _clean(db):
    from app.models.trading import LaneObservation

    db.query(LaneObservation).filter(LaneObservation.symbol.in_((SYM, OTHER)) |
                                     ((LaneObservation.symbol == STOCK) & (LaneObservation.engine == "lp5214-eng"))
                                     ).delete(synchronize_session=False)
    db.commit()


@pytest.fixture()
def db(client):
    from app.database import SessionLocal

    s = SessionLocal()
    _clean(s)
    yield s
    _clean(s)
    s.close()


def _plans(db, engine, symbol, n, days, r, *, bars_each=3, structure="LH/LL", decision="SELL", start=0):
    """n plans (distinct entry levels) born on `days` distinct days, each standing `bars_each` bars."""
    for i in range(n):
        born = T0.replace(hour=0) + timedelta(days=i % days, minutes=15 * (i // days) * bars_each)   # stays inside its day
        for b in range(bars_each):
            _bar(db, engine, symbol, born + timedelta(minutes=15 * b), 100.0 + start + i, r(i) if callable(r) else r,
                 sl=101.0 + start + i + b * 0.01, structure=structure, decision=decision)
    db.commit()


# ── 1. what a plan is ───────────────────────────────────────────────────

def test_one_entry_level_is_one_plan_whatever_its_stop_does_and_its_first_fill_speaks(db):
    from app.services import lane_cells

    # plan A stands four bars; the stop drifts with ATR every bar; the bars resolve to DIFFERENT results
    for b, (r, sl) in enumerate([(-1.0, 51.00), (2.0, 51.03), (2.0, 51.07), (-1.0, 51.02)]):
        _bar(db, "scalp-v1", SYM, T0 + timedelta(minutes=15 * b), 50.0, r, sl=sl)
    # plan B: one bar. Plan A returns at the same entry two days later — the same plan, on purpose
    _bar(db, "scalp-v1", SYM, T0 + timedelta(days=1), 60.0, 1.5)
    _bar(db, "scalp-v1", SYM, T0 + timedelta(days=2), 50.0, 2.0, sl=50.9)
    # not fills: never counted
    _bar(db, "scalp-v1", SYM, T0 + timedelta(days=3), 70.0, None, outcome="NO-FILL")
    db.commit()

    part = lane_cells.compute_plans(db)["cells"]["scalp-v1|LH/LL|SELL"][SYM]
    assert part[0] == 2, "two entry levels are two plans; six fills are not six results"
    assert part[5] == 6, "…and the six bars they stood for ride beside the count"
    assert (part[1], part[3], part[4]) == (-1.0 + 1.5, 1, 1), "plan A speaks with its FIRST fill, −1.0, not with a later +2.0"
    assert len(part[6]) == 2, "plans were born on two days (the return of plan A is not a third)"
    # the bar-counted cell beside it is what it always was
    bars = lane_cells.compute(db)["cells"]["scalp-v1|LH/LL|SELL"][SYM]
    assert bars[0] == 6 and bars[1] == pytest.approx(-1.0 + 2.0 + 2.0 - 1.0 + 1.5 + 2.0)


def test_plan_stats_unions_days_and_matches_spread_of(db):
    from app.services import lane_cells
    from app.services.verdict import spread_of

    rs = [1.2, -1.0, 0.4, -1.0, 2.0, 0.0, -0.3]
    _plans(db, "session-v1", SYM, len(rs), 4, lambda i: rs[i])
    _plans(db, "session-v1", OTHER, 5, 4, 1.0, start=500)
    group = lane_cells.compute_plans(db)["cells"]["session-v1|LH/LL|SELL"]
    own = lane_cells.plan_stats([group[SYM]])
    sp = spread_of(rs)
    assert own["n"] == 7 and own["mean"] == pytest.approx(sp["mean"]) and own["sd"] == pytest.approx(sp["sd"])
    assert own["bars"] == 21 and own["days"] == 4
    both = lane_cells.plan_stats(list(group.values()))
    assert both["n"] == 12 and both["days"] == 4, "the same four days in two symbols are four days, not eight"


# ── 2. the reading the desk gives ───────────────────────────────────────

def test_the_days_floor_holds_a_word_the_interval_alone_would_give(db):
    from app.services.desk import lane_history, lane_history_plans

    _plans(db, "auto-v1", SYM, 30, 3, -1.0)                       # thirty losing plans in three days
    p = lane_history_plans(db, "auto-v1", SYM, "LH/LL", "SELL")
    assert (p["n"], p["days"], p["bars_n"], p["unit"]) == (30, 3, 90, "plans")
    assert p["verdict"]["verdict"] == "UNKNOWN" and p["verdict"]["held_by"] == "days floor"
    assert "3 day(s)" in p["verdict"]["why"] and "20 days" in p["verdict"]["why"]
    assert p["hi_r"] is not None and p["hi_r"] < 0, "the interval is still printed; it is the WORD that is held"
    # the bar-counted cell, unchanged: 90 results and a cross
    h = lane_history(db, "auto-v1", SYM, "LH/LL", "SELL")
    assert h["n"] == 90 and h["rule"] == "lane-history-v2" and "bars_n" not in h and "days" not in h


def test_enough_plans_on_enough_days_speak(db):
    from app.services.desk import lane_history_plans, plans_sentence

    _plans(db, "auto-v1", SYM, 30, 30, lambda i: -1.0 if i % 5 else 0.2)
    p = lane_history_plans(db, "auto-v1", SYM, "LH/LL", "SELL")
    assert (p["n"], p["days"]) == (30, 30) and p["verdict"]["verdict"] == "NEGATIVE" and "held_by" not in p["verdict"]
    assert p["rule"] == "lane-history-v3" and p["cells_rule"] == "lane-cells-v2" and p["days_floor"] == 20
    line = plans_sentence(p)
    assert "by plans (lane-cells-v2): NEGATIVE" in line and "30 plan(s) on 30 day(s)" in line and "90 bar(s)" in line


def test_under_twenty_plans_backs_off_to_all_symbols_but_a_single_stock_never_does(db):
    from app.services.desk import lane_history_plans

    _plans(db, "lp5214-eng", SYM, 4, 4, 1.0)
    _plans(db, "lp5214-eng", OTHER, 25, 25, 1.0, start=300)
    _plans(db, "lp5214-eng", STOCK, 3, 3, 1.0, start=900)
    p = lane_history_plans(db, "lp5214-eng", SYM, "LH/LL", "SELL")
    assert p["backed_off"] is True and p["symbol_n"] == 4 and p["n"] == 32 and "all symbols" in p["level"]
    s = lane_history_plans(db, "lp5214-eng", STOCK, "LH/LL", "SELL")
    assert s["backed_off"] is False and s["n"] == 3 and s["verdict"]["verdict"] == "UNKNOWN"
    none = lane_history_plans(db, "lp5214-eng", SYM, "HH/HL", "BUY")
    assert none["n"] == 0 and none["verdict"]["verdict"] == "UNKNOWN" and none["expectancy_r"] is None


def test_not_loaded_is_a_state_not_a_zero(db, monkeypatch):
    from app.services import lane_cells
    from app.services.desk import lane_history_plans, plans_sentence

    monkeypatch.setattr(lane_cells, "read_plans", lambda _db: None)
    monkeypatch.setattr(lane_cells, "plans_status", lambda: {"state": "COMPUTING"})
    p = lane_history_plans(db, "auto-v1", SYM, "LH/LL", "SELL")
    assert p["state"] == "COMPUTING" and p["n"] == 0 and "not loaded yet" in plans_sentence(p)


# ── 3. where it is shown, and what did not change ───────────────────────

def test_the_board_carries_the_plan_reading_beside_the_bar_reading(db):
    from app.services.desk import verdict_board
    from app.templating import templates

    _plans(db, "scalp-v1", SYM, 30, 30, lambda i: 1.5 if i % 3 else -1.0)
    board = verdict_board(db, SYM)
    row = next(r for r in board["rows"] if r["engine"] == "scalp-v1" and r["key"] == "LH/LL-SELL")
    assert row["n"] == 90, "n, the interval and V1 / V2 on the row are still the bar count"
    assert row["plans"]["n"] == 30 and row["plans"]["days"] == 30 and row["plans"]["bars_n"] == 90
    assert board["rule"] == "verdict-board-v1"
    assert board["plans"]["cells_rule"] == "lane-cells-v2" and board["plans"]["days_floor"] == 20
    assert "UPPER BOUND" in board["plans"]["note"] and "Read that column" in board["plans"]["note"]
    assert sum(board["plans"][k] for k in ("positive", "negative", "cannot_separate", "unknown")) == len(board["rows"])

    src = (ROOT / "app/templates/dash/desk.html").read_text()
    frag = templates.env.from_string(src[src.index("{% if vboard %}"):src.index("{# 🧠 DAILY MARKET BRIEF")])
    html = frag.render(vboard=board)
    assert 'id="verdict-board-plans"' in html and "In plain words" in html
    assert 'data-vboard-plans="scalp-v1:LH/LL-SELL"' in html and "30 plans · 30 days" in html
    assert "By plans" in html and "V2 by bars" in html


def test_the_why_row_says_the_bar_count_is_an_upper_bound_and_keeps_its_tick(db):
    from app.services.desk import lane_history, lane_history_plans, validity

    _plans(db, "session-v1", SYM, 30, 3, 1.5)
    cand = {"decision": "SELL", "engine": "session-v1", "structure": "LH/LL", "entry": 100.0, "sl": 101.0,
            "tp1": 98.0, "atr": 1.0, "freshness": "LIVE", "reasons": []}
    own = lane_history(db, "session-v1", SYM, "LH/LL", "SELL")
    plans = lane_history_plans(db, "session-v1", SYM, "LH/LL", "SELL")
    before = next(c for c in validity(cand, news="LOW", bias="bearish", history=own)["checks"]
                  if c["label"] == "Measured history")
    after = next(c for c in validity(cand, news="LOW", bias="bearish", history=own, plans=plans)["checks"]
                 if c["label"] == "Measured history")
    assert after["ok"] == before["ok"] and after["verdict_v2"] == before["verdict_v2"], "the row's own tick is unchanged"
    assert after["verdict_plans"]["verdict"] == "UNKNOWN" and before["verdict_plans"] is None
    assert "THIS COUNT IS PER BAR, an upper bound" in after["detail"] and "by plans (lane-cells-v2)" in after["detail"]
    assert "PER BAR" not in before["detail"]


def test_v2_is_a_second_snapshot_and_nothing_that_decides_reads_it():
    from app.services import lane_cells, snapshots

    assert snapshots.get("lane-cells") is lane_cells.CELLS, "v1 is still registered, untouched"
    snap = snapshots.get("lane-cells-v2")
    assert snap is lane_cells.PLANS and snap.warm_in_sweep is True and snap in snapshots.registered()
    assert lane_cells.RULE == "lane-cells-v1" and lane_cells.RULE_V2 == "lane-cells-v2" and lane_cells.DAYS_FLOOR == 20
    for rel in ("app/services/autonomous.py", "app/services/collector.py", "app/routers/planner.py"):
        text = (ROOT / rel).read_text()
        assert "lane_history_plans" not in text and "read_plans" not in text and "lane_cells" not in text, rel
    desk = (ROOT / "app/services/desk.py").read_text()
    body = desk.split("def lane_history(")[1].split("\ndef ")[0]
    assert "read_plans" not in body and "plan_stats" not in body, "the bar-counted reading does not read the plan cells"


def test_every_market_response_says_whether_the_market_is_open(monkeypatch):
    """Shyam, Saturday 2026-11-21: US100, US30, VIX and DXY shown as live in the Terminal. The platform's
    clock knew they were shut; no read route said so."""
    from app.routers import api_v1
    from app.services import market_time

    saturday = datetime(2026, 11, 21, 15, 0, tzinfo=U)
    real = market_time.market_status
    monkeypatch.setattr(market_time, "market_status", lambda symbol, now=None: real(symbol, saturday))
    for sym in ("US100", "US30", "VIX", "DXY", "GOLD", "AAPL"):
        m = api_v1._market_meta(sym)["market_status"]
        assert m["open"] is False and "weekend" in m["why"] and m["next_open_utc"].startswith("2026-11-22T22:00"), sym
    assert api_v1._market_meta("BTC")["market_status"]["open"] is True

