"""v5.206 — the desk's history cells come from a shared snapshot, never from the table on a page load.

Why: `page_timing --profile "/desk?symbol=BTC"` on the box, 2026-11-20 — `lane_history` 8 calls, 22.7 s.
Pinned: the summed cell gives the same n, mean and sample deviation as the rows themselves; a loaded
snapshot answers every cell without one read of `lane_observations`; a cell that is not loaded yet says
COMPUTING and is never read as n=0 or as a verdict; the board and the WHY row print that state; the
recorder's own symbol list is not cached; no engine or recorder reads the snapshot.
"""
from __future__ import annotations

import inspect
import pathlib
import random
import time
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import event

ROOT = pathlib.Path(__file__).resolve().parents[1]
SYM = "LC5206"


def _fills(db, engine, symbol, rs, structure="LH/LL", decision="SELL"):
    from app.models.trading import LaneObservation

    now = datetime.now(timezone.utc)
    off = abs(hash((engine, symbol, structure))) % 40
    for i, r in enumerate(rs):
        db.add(LaneObservation(symbol=symbol, engine=engine, tf="1h", lookback=24,
                               bar_ts=now - timedelta(days=70) + timedelta(hours=i, minutes=off),
                               decision=decision, order_type=f"{decision} LIMIT", entry=100.0, sl=101.0, tp1=98.0,
                               structure=structure, atr=1.0, last_close=99.0,
                               outcome="TP1" if r > 0 else ("SL" if r < 0 else "TIMEOUT"), outcome_r=r,
                               evaluated_at=now))


@pytest.fixture()
def rows(client):
    from app.database import SessionLocal
    from app.models.trading import LaneObservation

    db = SessionLocal()
    db.query(LaneObservation).filter(LaneObservation.symbol.in_((SYM, SYM + "X"))).delete(synchronize_session=False)
    rng = random.Random(5206)
    own = [round(rng.choice([2.0, 1.3, -1.0, -1.0, 0.0, 0.4]) + rng.random() / 7, 4) for _ in range(57)]
    other = [round(rng.choice([1.0, -1.0]) + rng.random() / 9, 4) for _ in range(31)]
    _fills(db, "session-v1", SYM, own)
    _fills(db, "session-v1", SYM + "X", other)
    _fills(db, "swing-v1", SYM, [1.0] * 4, structure="HH/HL", decision="BUY")
    _fills(db, "swing-v1", SYM + "X", [1.0] * 20 + [-1.0] * 9, structure="HH/HL", decision="BUY")
    # rows that are NOT fills must never enter a cell
    db.add(LaneObservation(symbol=SYM, engine="session-v1", tf="1h", lookback=24,
                           bar_ts=datetime.now(timezone.utc) - timedelta(days=71), decision="SELL",
                           order_type="SELL LIMIT", entry=100.0, sl=101.0, tp1=98.0, structure="LH/LL",
                           outcome="NO-FILL", outcome_r=None, evaluated_at=datetime.now(timezone.utc)))
    db.commit()
    yield db, own, other
    db.query(LaneObservation).filter(LaneObservation.symbol.in_((SYM, SYM + "X"))).delete(synchronize_session=False)
    db.commit()
    db.close()


def test_the_summed_cell_equals_the_rows_themselves(rows):
    from app.services import lane_cells
    from app.services.desk import lane_history
    from app.services.verdict import spread_of

    db, own, other = rows
    snap = lane_cells.compute(db)
    assert snap["rule"] == "lane-cells-v1"
    part = snap["cells"]["session-v1|LH/LL|SELL"][SYM]
    sp = spread_of(own)
    st = lane_cells.stats([part])
    assert st["n"] == sp["n"] == 57
    assert st["mean"] == pytest.approx(sp["mean"], abs=1e-9) and st["sd"] == pytest.approx(sp["sd"], abs=1e-9)
    assert st["wins"] == sum(1 for x in own if x > 0) and st["losses"] == sum(1 for x in own if x < 0)
    # the all-symbols cell is the sum of the parts — the same figures as the pooled rows
    pooled = lane_cells.stats(list(snap["cells"]["session-v1|LH/LL|SELL"].values()))
    sp_all = spread_of(own + other)
    assert pooled["n"] >= 88 and SYM in snap["cells"]["session-v1|LH/LL|SELL"]
    both = lane_cells.stats([snap["cells"]["session-v1|LH/LL|SELL"][SYM], snap["cells"]["session-v1|LH/LL|SELL"][SYM + "X"]])
    assert both["mean"] == pytest.approx(sp_all["mean"], abs=1e-9) and both["sd"] == pytest.approx(sp_all["sd"], abs=1e-9)
    # and the cell the page prints is those figures, rounded as before
    h = lane_history(db, "session-v1", SYM, "LH/LL", "SELL")
    assert h["n"] == 57 and h["expectancy_r"] == round(sp["mean"], 3) and h["sd"] == round(sp["sd"], 3)
    assert h["state"] == "FRESH" and h["backed_off"] is False and h["level"] == f"session-v1 × {SYM} × LH/LL-SELL"
    thin = lane_history(db, "swing-v1", SYM, "HH/HL", "BUY")
    assert thin["backed_off"] is True and thin["symbol_n"] == 4 and thin["n"] >= 33 and "under 20" in thin["level"]
    assert lane_cells.stats([]) == {"n": 0, "mean": None, "sd": None, "wins": 0, "losses": 0}
    assert lane_cells.stats([[1, 0.7, 0.49, 1, 0]])["sd"] is None, "one result has no spread"


def test_a_loaded_snapshot_answers_every_cell_without_reading_the_table(rows, monkeypatch):
    """The property the release exists for: on the request path, with a snapshot in memory, the eight
    cells of the board and a lane's own cell cost zero reads of lane_observations."""
    from app.database import engine
    from app.services import lane_cells, snapshots
    from app.services.desk import lane_history, verdict_board

    db, own, _ = rows
    value = snapshots.one_shape(lane_cells.compute(db))
    plans = snapshots.one_shape(lane_cells.compute_plans(db))      # v5.214: the board reads a second snapshot
    monkeypatch.setattr(snapshots, "_under_pytest", lambda: False)        # the production read path
    lane_cells.CELLS.reset()
    lane_cells.PLANS.reset()
    with lane_cells.CELLS.lock:
        lane_cells.CELLS.state.update({"value": value, "at": time.time() - 120})
    with lane_cells.PLANS.lock:                                    # …and the same property holds for it
        lane_cells.PLANS.state.update({"value": plans, "at": time.time() - 120})
    seen = []

    def _watch(conn, cursor, statement, parameters, context, executemany):
        if "lane_observations" in statement:
            seen.append(statement[:80])

    event.listen(engine, "before_cursor_execute", _watch)
    try:
        h = lane_history(db, "session-v1", SYM, "LH/LL", "SELL")
        board = verdict_board(db, SYM)
    finally:
        event.remove(engine, "before_cursor_execute", _watch)
        lane_cells.CELLS.reset()
        lane_cells.PLANS.reset()
    assert seen == [], seen
    assert all(r["plans"]["state"] == "FRESH" for r in board["rows"]), "the plan cells came from memory too"
    assert h["n"] == 57 and h["state"] == "FRESH" and 100 <= h["cells_age_s"] <= 180
    assert len(board["rows"]) == 8 and board["cells_ready"] is True and "2 min ago" in board["cells_note"]


def test_a_cell_that_is_not_loaded_says_so_and_is_never_read_as_no_history(rows, monkeypatch):
    from app.services import lane_cells
    from app.services.desk import lane_history, validity, verdict_board

    db, _, _ = rows
    monkeypatch.setattr(lane_cells, "read", lambda db: None)
    monkeypatch.setattr(lane_cells, "status", lambda: {"state": "COMPUTING", "error": ""})
    h = lane_history(db, "session-v1", SYM, "LH/LL", "SELL")
    assert h["state"] == "COMPUTING" and h["n"] == 0 and h["expectancy_r"] is None and h["sd"] is None
    assert "COMPUTING" in h["level"] and h["cells_age_s"] is None
    assert not hasattr(lane_history, "__wrapped__"), "lane_history carries no cache of its own: the snapshot is the cache"
    c = {"decision": "SELL", "structure": "LH/LL", "rr1": 2.0, "tf": "1h", "engine": "session-v1",
         "freshness": "LIVE", "distance": {"state": "NEAR", "atr_away": 0.5}}
    v = validity(c, news="LOW", bias="neutral", history=h)
    row = next(ch for ch in v["checks"] if ch["label"] == "Measured history")
    assert row["ok"] is None and "NOT LOADED YET" in row["detail"] and "HISTORICAL EDGE UNKNOWN" not in row["detail"]
    assert v["verdict"] == "UNPROVEN — conditions hold, measured history not loaded yet"
    board = verdict_board(db, SYM)
    assert board["cells_ready"] is False and "NOT LOADED YET" in board["cells_note"] and "COMPUTING" in board["cells_note"]
    assert all(r["cells_state"] == "COMPUTING" and r["change"] == "UNDER THE FLOOR" for r in board["rows"])
    # a failed compute is named with its error, never left as COMPUTING for ever
    monkeypatch.setattr(lane_cells, "status", lambda: {"state": "FAILED", "error": "OperationalError: boom"})
    f = lane_history(db, "session-v1", SYM, "LH/LL", "SELL")
    assert f["state"] == "FAILED" and "OperationalError: boom" in f["level"]


def test_the_page_prints_the_cells_state_in_both_branches(rows):
    from app.templating import templates

    src = (ROOT / "app/templates/dash/desk.html").read_text()
    frag = templates.env.from_string(src[src.index("{% if vboard %}"):src.index("{# 🧠 DAILY MARKET BRIEF")])
    from app.services.desk import verdict_board

    db, _, _ = rows
    ready = verdict_board(db, SYM)
    html = frag.render(vboard=ready)
    assert "history cells computed" in html and "lane-cells-v1" in html and "NOT LOADED YET" not in html
    cold = {**ready, "cells_ready": False, "cells_note": "HISTORY CELLS NOT LOADED YET (COMPUTING) — reload"}
    assert "HISTORY CELLS NOT LOADED YET (COMPUTING)" in frag.render(vboard=cold)


def test_the_snapshot_is_registered_for_the_sweeper_and_nothing_that_decides_reads_it():
    from app.services import lane_cells, snapshots

    snap = snapshots.get("lane-cells")
    assert snap is lane_cells.CELLS and snap.warm_in_sweep is True and snap.ttl_s == lane_cells.TTL_S == 600
    assert snap in snapshots.registered()
    for rel in ("app/services/autonomous.py", "app/services/collector.py", "app/routers/planner.py"):
        text = (ROOT / rel).read_text()
        assert "lane_cells" not in text and "lane_history" not in text, rel
    src = (ROOT / "app/services/lane_cells.py").read_text()
    for word in (".add(", ".delete(", ".commit(", "httpx", "requests"):
        assert word not in src, word


def test_the_recorders_symbol_list_is_not_cached_only_the_desk_pages_is():
    """`collector` walks `tracked_symbols` every sweep; a five-minute cache there would change WHEN a new
    symbol starts being recorded. The cache sits on the desk page's own helper."""
    from app.routers import intel
    from app.services import desk

    assert not hasattr(desk.tracked_symbols, "__wrapped__"), "tracked_symbols itself must stay uncached"
    assert hasattr(intel._desk_symbols, "__wrapped__"), "the desk page's list is the cached one"
    assert "tracked_symbols(db)" in (ROOT / "app/services/collector.py").read_text()
    assert "_desk_symbols(db)" in inspect.getsource(intel._desk_page)      # v5.255: the builder behind the three desk pages


# ═══ v5.212 — a cell's word is its AGE, not the snapshot's scheduling word ═══
@pytest.mark.parametrize("age_s,word", [(0, "FRESH"), (120, "FRESH"), (601, "FRESH"), (650, "FRESH"),
                                        (1800, "FRESH"), (1801, "STALE"), (5000, "STALE")])
def test_a_loaded_cell_is_fresh_for_three_refresh_intervals(rows, monkeypatch, age_s, word):
    """Found by the Terminal window on the box: 248 of 248 cells STALE beside "computed 10 min ago". The
    snapshot says STALE the second a refresh is due; a cell eleven minutes old is not stale data."""
    from app.services import lane_cells, snapshots
    from app.services.desk import lane_history, verdict_board

    db, _, _ = rows
    value = snapshots.one_shape(lane_cells.compute(db))
    monkeypatch.setattr(snapshots, "_under_pytest", lambda: False)
    lane_cells.CELLS.reset()
    with lane_cells.CELLS.lock:
        # `running` keeps the request path from starting a compute thread in this test
        lane_cells.CELLS.state.update({"value": value, "at": time.time() - age_s, "running": True,
                                       "db_checked": time.time()})
    try:
        snap = lane_cells.CELLS.cached(db)
        h = lane_history(db, "session-v1", SYM, "LH/LL", "SELL")
        board = verdict_board(db, SYM)
    finally:
        lane_cells.CELLS.reset()
    if age_s > lane_cells.TTL_S:
        assert snap["snap_state"] in ("STALE", "RECOMPUTING"), "the snapshot's own word is the scheduling one"
    assert h["state"] == word and h["n"] == 57, "the numbers are served either way"
    assert {r["cells_state"] for r in board["rows"]} == {word}
    assert board["cells_ready"] is True and board["cells_stale"] is (word == "STALE")
    if word == "STALE":
        assert "MIN OLD" in board["cells_note"] and "refresh is behind" in board["cells_note"]
    else:
        assert "MIN OLD" not in board["cells_note"] and "fresh for 30" in board["cells_note"]


def test_the_fresh_window_is_wider_than_the_refresh_interval_and_the_page_colours_a_stale_board():
    from app.services import lane_cells
    from app.templating import templates

    assert lane_cells.FRESH_FOR_S >= 2 * lane_cells.TTL_S, "a fresh window equal to the interval flaps every cycle"
    assert lane_cells.cell_state(None) == "STALE", "an unknown age is never called fresh"
    src = (ROOT / "app/templates/dash/desk.html").read_text()
    frag = templates.env.from_string(src[src.index("{% if vboard %}"):src.index("{# 🧠 DAILY MARKET BRIEF")])
    base = {"rule": "verdict-board-v1", "symbol": "GOLD", "rows": [], "summary": {
        "cells": 0, "measured": 0, "under_floor": 0, "backed_off": 0, "v1_positive": 0, "v1_negative": 0,
        "v2_positive": 0, "v2_negative": 0, "v2_cannot_separate": 0, "ticks_withdrawn": 0, "crosses_withdrawn": 0},
        "rules": {"cell": "x"}, "not": "n", "authority": "a", "cells_ready": True}
    stale = frag.render(vboard={**base, "cells_stale": True, "cells_note": "HISTORY CELLS ARE 41 MIN OLD — behind"})
    fresh = frag.render(vboard={**base, "cells_stale": False, "cells_note": "history cells computed 9 min ago"})
    assert "text-amber-300 font-semibold\">HISTORY CELLS ARE 41 MIN OLD" in stale
    assert "text-slate-500\">history cells computed 9 min ago" in fresh
