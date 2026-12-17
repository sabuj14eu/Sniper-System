"""v5.290 — the Asset Radar strip can be read. Shyam, 17 Dec 2026, looking at it on the box:
"this slider text very hard to read" and "sir all show red color".

Three things are held: the changes stand still (no sliding line comes back), a colour says ONE thing (the frame is
the stage and MOVING is not red; green and red belong to the direction only), and the rows that are BEFORE a move
are read first — without the alert ladder moving.
"""
from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path

from app.services import early_move as em

ROOT = Path(__file__).resolve().parents[1]
NOW = datetime(2026, 12, 17, 20, 0, tzinfo=timezone.utc)


def _strip() -> str:
    s = (ROOT / "app/templates/dash/_base.html").read_text()
    a = s.index('<div id="bb-radar"')
    return s[a:s.index("setInterval(load, 60000);", a)]


def _decided(symbol, state, n_on=2, change=0.5):
    return {"symbol": symbol, "state": state, "rank": em.RANK[state], "n_on": n_on, "change_pct": change,
            "reason": "", "bar_ts": NOW.isoformat()}


def test_what_is_before_a_move_is_read_first_and_the_alert_ladder_did_not_move(monkeypatch):
    monkeypatch.setattr(em, "decide", lambda a, movers: dict(a))
    monkeypatch.setattr(em, "related", lambda sym, universe: [])
    b = em.board({"AAA": _decided("AAA", em.MOVING, change=9.0), "BBB": _decided("BBB", em.EARLY, n_on=1),
                  "CCC": _decided("CCC", em.QUIET), "DDD": _decided("DDD", em.BREAKOUT, n_on=3),
                  "EEE": _decided("EEE", em.PREPARING), "FFF": _decided("FFF", em.MOVING, change=-12.0),
                  "GGG": _decided("GGG", em.UNKNOWN)}, NOW)
    assert [a["symbol"] for a in b["assets"]] == ["DDD", "EEE", "BBB", "FFF", "AAA", "CCC"]
    assert b["attention"] == ["DDD", "EEE", "BBB", "FFF", "AAA"], "QUIET is never attention; the early stages lead"
    assert [u["symbol"] for u in b["unknown"]] == ["GGG"], "not measured is still not QUIET"
    # the ladder Telegram and the feed are decided on is the one 5.289 shipped
    assert em.RANK == {em.UNKNOWN: -1, em.QUIET: 0, em.EARLY: 1, em.PREPARING: 2, em.BREAKOUT: 3, em.MOVING: 4}
    assert (em.ATTENTION_RANK, em.ALERT_RANK, em.COOLDOWN_MIN, em.MAX_ALERTS_PER_DAY) == (1, 2, 180, 30)
    assert set(em.SHOW_ORDER) == set(em.RANK) - {em.UNKNOWN}


def test_the_changes_stand_still():
    s = _strip()
    for gone in ("@keyframes", "animation", "sliding", "◆", "marquee", "translateX"):
        assert gone not in s, f"the strip moves or runs together again: {gone}"
    assert 'id="bb-radar-feed"' in s and "Last changes" in s and 'id="bb-radar-more"' in s
    assert "getBoundingClientRect().right > edge" in s and "' earlier →'" in s, "a change is drawn whole or not at all"
    assert "f.summary" in s and "it.title" in s, "the evidence words of a change are on hover, not in the line"


def test_a_colour_says_one_thing():
    s = _strip()
    frame = re.search(r"var FRAME = \{(.*?)\};", s, re.S).group(1)
    rows = dict(re.findall(r"'([A-Z ]+)': '([^']+)'", frame))
    assert set(rows) == {"MOVING", "BREAKOUT WATCH", "PREPARING", "EARLY WATCH"}
    assert "slate" in rows["MOVING"] and "orange" in rows["BREAKOUT WATCH"] and "yellow" in rows["PREPARING"] and "sky" in rows["EARLY WATCH"]
    assert not any(c in v for v in rows.values() for c in ("rose", "red", "emerald", "green")), "a stage wears a direction's colour"
    assert len({re.search(r"border-(\w+)-", v).group(1) for v in rows.values()}) == 4, "two stages share one colour"
    assert "var UP = 'text-emerald-400', DOWN = 'text-rose-400', FLAT = 'text-slate-400';" in s
    assert "a.change_pct > 0 ? UP : a.change_pct < 0 ? DOWN : FLAT" in s, "the number is coloured by its own sign"
    assert "dir === 'UP' ? el('span', UP, ' ▲') : dir === 'DOWN' ? el('span', DOWN, ' ▼') : null" in s, "no arrow without a measured direction"
    assert "already underway — not an early warning" in s and "' before a move · '" in s


def test_the_strip_and_the_page_use_the_same_colours(user_client):
    text = user_client.get("/dashboard").text
    assert 'id="bb-radar"' in text and "/early-move.json" in text and "bb-radar-slide" not in text
    assert "blue EARLY WATCH · yellow PREPARING · orange BREAKOUT WATCH · grey MOVING" in text
    page = (ROOT / "app/templates/dash/early_move.html").read_text()
    tone = re.search(r"\{% set tone = \{(.*?)\} %\}", page, re.S).group(1)
    moving = re.search(r"'MOVING':'([^']+)'", tone).group(1)
    assert "slate" in moving and "rose" not in moving and "red" not in moving
    assert "orange" in re.search(r"'BREAKOUT WATCH':'([^']+)'", tone).group(1)
    assert user_client.get("/early-move").status_code == 200
