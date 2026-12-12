"""v5.203 — the verdict board under the desk lanes: evidence-verdict-v1 beside v2 for every engine and
both setup classes of the asset, whether or not a lane holds a setup now.

Pinned: eight cells in the lanes' own order; each cell is `lane_history` and the two words are
`history_verdicts` — the same pair the lane's WHY row prints; a tick v1 gave to noise reads TICK
WITHDRAWN and a cross it gave to noise reads CROSS WITHDRAWN; a cell under the floor says so and never
borrows a word; an empty table is eight honest UNKNOWNs; the box renders on /desk with every row, and
says it is not a performance comparison; nothing that decides imports it.
"""
from __future__ import annotations

import pathlib
import re
from datetime import datetime, timedelta, timezone

import pytest

from tests.test_evidence_routes_5202 import _bars
from tests.test_routes_5115 import H

ROOT = pathlib.Path(__file__).resolve().parents[1]
SYM = "VB5203"


def _fills(db, engine, symbol, rs, structure, decision, tf="1h"):
    from app.models.trading import LaneObservation

    now = datetime.now(timezone.utc)
    off = abs(hash((engine, symbol, structure))) % 40
    for i, r in enumerate(rs):
        db.add(LaneObservation(symbol=symbol, engine=engine, tf=tf, lookback=24,
                               bar_ts=now - timedelta(days=60) + timedelta(hours=i, minutes=off),
                               decision=decision, order_type=f"{decision} LIMIT", entry=100.0, sl=101.0, tp1=98.0,
                               structure=structure, atr=1.0, last_close=99.0,
                               outcome="TP1" if r > 0 else "SL", outcome_r=r, evaluated_at=now))


@pytest.fixture()
def cells(client):
    from app.database import SessionLocal
    from app.models.trading import LaneObservation

    db = SessionLocal()
    db.query(LaneObservation).filter(LaneObservation.symbol.in_((SYM, SYM + "X"))).delete(synchronize_session=False)
    # session-v1 LH/LL-SELL: the reported shape — a mean just above zero over ~100 scattered results
    _fills(db, "session-v1", SYM, [1.0] * 50 + [-1.0] * 48 + [0.5], "LH/LL", "SELL")
    # session-v1 HH/HL-BUY: a mean just BELOW zero — v1's cross is on noise too
    _fills(db, "session-v1", SYM, [1.0] * 48 + [-1.0] * 50 + [-0.5], "HH/HL", "BUY")
    # swing-v1 HH/HL-BUY: a real edge — both rules agree
    _fills(db, "swing-v1", SYM, [2.0] * 45 + [-1.0] * 15, "HH/HL", "BUY", tf="4h")
    # swing-v1 LH/LL-SELL: a real loss — both rules agree
    _fills(db, "swing-v1", SYM, [-1.0] * 45 + [2.0] * 5, "LH/LL", "SELL", tf="4h")
    # scalp-v1 LH/LL-SELL: 6 fills on this symbol, none elsewhere — under the floor, nothing to back off to
    _fills(db, "scalp-v1", SYM, [1.0] * 6, "LH/LL", "SELL", tf="15m")
    # auto-v1 HH/HL-BUY: 4 on this symbol, 30 on another — backs off to all symbols and says so
    _fills(db, "auto-v1", SYM, [1.0] * 4, "HH/HL", "BUY", tf="15m")
    _fills(db, "auto-v1", SYM + "X", [1.0] * 20 + [-1.0] * 10, "HH/HL", "BUY", tf="15m")
    db.commit()
    yield db
    db.query(LaneObservation).filter(LaneObservation.symbol.in_((SYM, SYM + "X"))).delete(synchronize_session=False)
    db.commit()
    db.close()


def _row(board, engine, key):
    return next(r for r in board["rows"] if r["engine"] == engine and r["key"] == key)


def test_eight_cells_in_the_lanes_order_each_with_both_words(cells):
    from app.services.desk import VERDICT_BOARD_RULE, verdict_board

    b = verdict_board(cells, SYM)
    assert b["rule"] == VERDICT_BOARD_RULE == "verdict-board-v1" and b["symbol"] == SYM
    assert [(r["engine"], r["key"]) for r in b["rows"]] == [
        ("scalp-v1", "HH/HL-BUY"), ("scalp-v1", "LH/LL-SELL"), ("auto-v1", "HH/HL-BUY"), ("auto-v1", "LH/LL-SELL"),
        ("session-v1", "HH/HL-BUY"), ("session-v1", "LH/LL-SELL"), ("swing-v1", "HH/HL-BUY"), ("swing-v1", "LH/LL-SELL")]
    for r in b["rows"]:
        assert r["v1"]["rule"] == "evidence-verdict-v1" and r["v2"]["rule"] == "evidence-verdict-v2"
        assert r["current"] is False, "no lane was handed in, so no row claims to be a live setup"
        assert set(r) >= {"n", "expectancy_r", "lo_r", "hi_r", "change", "change_why", "level", "backed_off"}
    assert "not of which rule performs better" in b["not"] and "never a gate authority" in b["authority"]


def test_v2_withdraws_the_tick_and_the_cross_that_v1_gave_to_noise(cells):
    from app.services.desk import verdict_board

    b = verdict_board(cells, SYM)
    tick = _row(b, "session-v1", "LH/LL-SELL")
    assert tick["n"] == 99 and 0 < tick["expectancy_r"] < 0.05
    assert tick["v1"]["verdict"] == "POSITIVE" and tick["v2"]["verdict"] == "CANNOT SEPARATE"
    assert tick["lo_r"] < 0 < tick["hi_r"] and tick["change"] == "TICK WITHDRAWN"
    cross = _row(b, "session-v1", "HH/HL-BUY")
    assert cross["v1"]["verdict"] == "NEGATIVE" and cross["v2"]["verdict"] == "CANNOT SEPARATE"
    assert cross["change"] == "CROSS WITHDRAWN"
    edge = _row(b, "swing-v1", "HH/HL-BUY")
    assert edge["v1"]["verdict"] == edge["v2"]["verdict"] == "POSITIVE" and edge["change"] == "SAME WORD"
    assert edge["lo_r"] > 0
    loss = _row(b, "swing-v1", "LH/LL-SELL")
    assert loss["v1"]["verdict"] == loss["v2"]["verdict"] == "NEGATIVE" and loss["change"] == "SAME WORD"
    assert loss["hi_r"] < 0
    s = b["summary"]
    assert s["cells"] == 8 and s["ticks_withdrawn"] == 1 and s["crosses_withdrawn"] == 1
    assert s["v1_positive"] == s["v2_positive"] + s["ticks_withdrawn"]
    assert s["v1_negative"] == s["v2_negative"] + s["crosses_withdrawn"]


def test_a_thin_cell_says_so_and_a_backed_off_cell_names_its_level(cells):
    from app.services.desk import verdict_board

    b = verdict_board(cells, SYM)
    thin = _row(b, "scalp-v1", "LH/LL-SELL")
    assert thin["n"] == 6 and thin["backed_off"] is False
    assert thin["v1"]["verdict"] == thin["v2"]["verdict"] == "UNKNOWN" and thin["change"] == "UNDER THE FLOOR"
    assert thin["lo_r"] is None and thin["hi_r"] is None, "no interval is drawn under the floor"
    backed = _row(b, "auto-v1", "HH/HL-BUY")
    assert backed["backed_off"] is True and backed["symbol_n"] == 4 and backed["n"] == 34
    assert "all symbols" in backed["level"] and "under 20" in backed["level"]
    empty = _row(b, "scalp-v1", "HH/HL-BUY")
    assert empty["n"] == 0 and empty["expectancy_r"] is None and empty["change"] == "UNDER THE FLOOR"
    assert b["summary"]["backed_off"] >= 1 and b["summary"]["under_floor"] >= 3


def test_an_empty_table_is_eight_unknowns_never_an_error(client):
    from app.database import SessionLocal
    from app.services.desk import verdict_board

    db = SessionLocal()
    try:
        b = verdict_board(db, "NOROWS5203")
    finally:
        db.close()
    assert len(b["rows"]) == 8 and b["summary"]["v1_positive"] == b["summary"]["v2_positive"] == 0
    assert all(r["v2"]["verdict"] == "UNKNOWN" for r in b["rows"] if not r["backed_off"])


def test_the_board_row_for_a_lanes_live_setup_is_that_lanes_own_why_row(cells):
    """Rendered == computed, by construction: the board is handed the very cell the lane printed."""
    from app.services.desk import history_verdicts, lane_history, validity, verdict_board

    own = lane_history(cells, "session-v1", SYM, "LH/LL", "SELL")
    c = {"decision": "SELL", "structure": "LH/LL", "rr1": 2.0, "tf": "1h", "engine": "session-v1",
         "freshness": "LIVE", "distance": {"state": "NEAR", "atr_away": 0.5}}
    lane = {"label": "🕐 Session", "c": c, "own_history": own,
            "validity": validity(c, news="LOW", bias="neutral", history=own)}
    b = verdict_board(cells, SYM, [lane])
    live = [r for r in b["rows"] if r["current"]]
    assert [(r["engine"], r["key"]) for r in live] == [("session-v1", "LH/LL-SELL")]
    why = next(ch for ch in lane["validity"]["checks"] if ch["label"] == "Measured history")
    assert live[0]["v1"] == why["verdict"] and live[0]["v2"] == why["verdict_v2"]
    assert (live[0]["v1"], live[0]["v2"]) == history_verdicts(own)
    assert live[0]["n"] == own["n"] and live[0]["level"] == own["level"]


def test_the_desk_page_shows_the_box_under_the_lanes_with_every_row(user_client, client, cells):
    for tf in ("15m", "1h", "4h"):
        _bars(client, SYM, tf, 700.0)
    r = user_client.get(f"/desk?view=full&symbol={SYM}")
    assert r.status_code == 200
    page = r.text
    assert 'id="verdict-board"' in page
    lanes_at, box_at, brief_at = page.index("FROZEN RESEARCH SNAPSHOT"), page.index('id="verdict-board"'), \
        page.index("Daily Market Brief")
    assert lanes_at < box_at < brief_at, "the box sits under the lane cards and above the brief"
    box = page[box_at:brief_at]
    assert f"Evidence verdict — V1 beside V2 · {SYM}" in box and "PAPER" in box
    assert len(re.findall(r'data-vboard-cell="', box)) == 8
    for token in ("⚡ Scalp", "🟩 Intraday", "🕐 Session", "🟪 Swing", "HH/HL-BUY", "LH/LL-SELL",
                  "CANNOT SEPARATE ?", "TICK WITHDRAWN", "CROSS WITHDRAWN", "SAME WORD", "UNDER THE FLOOR",
                  "tick(s) and", "not of which rule performs better", "never a gate authority"):
        assert token in box, token
    # the session cell's numbers are on the page, signed, with the interval
    assert re.search(r"\+0\.0\d\dR", box) and " to " in box


def test_a_lane_holding_a_setup_is_marked_on_the_board(user_client, client, cells):
    """Enters the `current` branch through the real page: at least one lane of this trending fixture holds
    a setup, and the board marks exactly the cells the lanes hold."""
    j = client.get(f"/api/v1/market/desk?symbol={SYM}", headers=H).json()
    held = {(ln["c"]["engine"], f'{ln["c"]["structure"]}-{ln["c"]["decision"]}')
            for ln in j["desk"]["lanes"] if ln["c"]["decision"] in ("BUY", "SELL")}
    assert held, "the fixture must hold at least one setup, or this proves nothing"
    page = user_client.get(f"/desk?view=full&symbol={SYM}").text
    box = page[page.index('id="verdict-board"'):page.index("Daily Market Brief")]
    assert box.count("◀ this lane's setup now") == len(held)
    for engine, key in held:
        cell = box[box.index(f'data-vboard-cell="{engine}:{key}"'):]
        assert "◀ this lane's setup now" in cell[:cell.index("</tr>")]


def test_a_board_that_cannot_be_built_is_a_named_fault_on_the_page(monkeypatch):
    """Render the reason, never the absence — and never take the desk down with it."""
    from app.templating import templates

    src = (ROOT / "app/templates/dash/desk.html").read_text()
    start = src.index("{% if vboard %}")
    end = src.index("{# 🧠 DAILY MARKET BRIEF")
    html = templates.env.from_string(src[start:end]).render(
        vboard={"rule": "verdict-board-v1", "symbol": "GOLD", "rows": [], "fault": "OperationalError: boom"})
    assert "FAULT — the board could not be built: OperationalError: boom" in html and "<table" not in html
    assert templates.env.from_string(src[start:end]).render(vboard=None).strip() == ""


def test_nothing_that_decides_reads_the_board():
    for rel in ("app/services/autonomous.py", "app/services/collector.py", "app/routers/planner.py",
                "app/services/decision_chain.py", "app/services/market_facts.py"):
        text = (ROOT / rel).read_text()
        assert "verdict_board" not in text and "history_verdicts" not in text, rel
    import inspect

    from app.services import desk

    for fn in (desk.tf_candidate, desk._rules, desk.desk_view):
        assert "verdict_board" not in inspect.getsource(fn), fn.__name__


def test_the_api_hands_out_the_same_board_the_page_shows(user_client, client, cells):
    """The Terminal recalculates nothing, so the box must come from the platform: `market/desk` carries
    `verdict_board`, and its cells are the cells on the page."""
    for tf in ("15m", "1h", "4h"):
        _bars(client, SYM, tf, 700.0)
    j = client.get(f"/api/v1/market/desk?view=full&symbol={SYM}", headers=H).json()
    b = j["verdict_board"]
    assert b["rule"] == "verdict-board-v1" and b["symbol"] == SYM and len(b["rows"]) == 8
    assert "fault" not in b and b["summary"]["cells"] == 8
    tick = _row(b, "session-v1", "LH/LL-SELL")
    assert tick["v2"]["verdict"] == "CANNOT SEPARATE" and tick["v1"]["verdict"] == "POSITIVE"
    assert tick["change"] == "TICK WITHDRAWN" and isinstance(tick["lo_r"], float)
    # the lanes' own keys are untouched beside it (append-only)
    assert {"lanes", "plan", "snapshot", "freshness"} <= set(j["desk"]) and "verdict_board" not in j["desk"]
    page = user_client.get(f"/desk?view=full&symbol={SYM}").text
    box = page[page.index('id="verdict-board"'):page.index("Daily Market Brief")]
    for r in b["rows"]:
        cell = box[box.index(f'data-vboard-cell="{r["engine"]}:{r["key"]}"'):]
        cell = cell[:cell.index("</tr>")]
        assert f'>{r["n"]}<' in cell and r["change"] in cell and f'{r["v2"]["verdict"]} {r["v2"]["icon"]}' in cell
