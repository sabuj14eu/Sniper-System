"""Item 3 (FIVE_CHECKS 2026-12-02): the four lanes do not share gates, and the verdict board compares them.

auto-v1 waits on NEWS_HIGH and BIAS_CONFLICT; the three timeframe lanes have neither, and every lane reads a
different bar window. Display only: the board now SAYS which gates each lane has. The table is checked against the
engines' own source, so a gate added to or removed from an engine fails this file until the disclosure follows."""
from __future__ import annotations

import inspect
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CODE = re.compile(r'"([A-Z][A-Z_]{3,})"')


def _codes(fn) -> set:
    src = inspect.getsource(fn)
    return {c for c in CODE.findall(src) if c not in ("WAIT", "BUY", "SELL", "LIVE", "STALE", "HIGH", "BUY LIMIT")}


def test_the_declared_gates_are_the_reason_codes_the_engines_emit():
    from app.services import autonomous, desk, structure

    g = desk.lane_gates()
    by = {r["engine"]: r for r in g["lanes"]}
    assert list(by) == [e for e, _, _ in desk.BOARD_ENGINES]
    structure_codes = {structure.REASON_MIXED, structure.REASON_UNKNOWN}       # emitted through reason_for()
    auto_src = _codes(autonomous.autonomous_candidate) | structure_codes
    tf_src = _codes(desk.tf_candidate) | structure_codes
    assert set(by["auto-v1"]["gates"]) == auto_src - {"STRUCTURE_PULLBACK", "WITH_TREND"}
    for e in ("scalp-v1", "session-v1", "swing-v1"):
        assert set(by[e]["gates"]) == tf_src
    # the finding itself, from the table
    assert set(g["only_auto"]) == {"NEWS_HIGH", "BIAS_CONFLICT", "NO_LEVELS"}
    assert set(g["only_tf"]) == {"NO_HISTORY", "NO_ATR", "INSTRUMENT_RETIRED"}
    assert "NEWS_HIGH" not in tf_src and "BIAS_CONFLICT" not in tf_src


def test_the_windows_come_from_the_code_constants():
    from app.services import desk
    from app.services.lane_words import AUTO_TF, AUTO_WINDOW

    by = {r["engine"]: r for r in desk.lane_gates()["lanes"]}
    for h in desk.HORIZONS:
        assert (by[h["engine"]]["tf"], by[h["engine"]]["window_bars"]) == (h["tf"], h["lookback"])
    assert (by["auto-v1"]["tf"], by["auto-v1"]["window_bars"]) == (AUTO_TF, AUTO_WINDOW)
    assert len({(r["tf"], r["window_bars"]) for r in by.values()}) == 4          # four lanes, four windows


def test_the_board_carries_the_disclosure_and_the_page_prints_it(client):
    """Render the branch: the verdict board block of the desk page, with a real board."""
    from app.database import SessionLocal
    from app.services.desk import verdict_board
    from app.templating import templates

    with SessionLocal() as db:
        board = verdict_board(db, "GOLD")
    assert board["lane_gates"]["lanes"] and board["rule"] == "verdict-board-v1"
    src = (ROOT / "app/templates/dash/desk.html").read_text()
    frag = templates.env.from_string(src[src.index("{% if vboard %}"):src.index("{# 🧠 DAILY MARKET BRIEF")])
    html = frag.render(vboard=board)
    assert 'id="verdict-board-gates"' in html
    box = html[html.index('id="verdict-board-gates"'):]
    box = box[:box.index("</div>")]
    assert "do not share gates" in box and "unequal populations" in box
    for word in ("NEWS_HIGH", "BIAS_CONFLICT", "NO_HISTORY", "NO_ATR", "40 × 15m", "12 × 15m", "24 × 1h", "40 × 4h"):
        assert word in box, word
    # a board built before this key existed (or a faulted one) still renders, without the box
    old = {k: v for k, v in board.items() if k != "lane_gates"}
    assert 'id="verdict-board-gates"' not in frag.render(vboard=old)
