"""v5.197 — EVIDENCE BOARD: two evidence types kept apart; a cautious summary word from released figures only;
the news card rendered once for both pages; read-only; nothing reads it."""
from __future__ import annotations

import ast
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]


def _cat(name, verdict, n):
    return {"name": name, "verdict": verdict, "n": n, "rows": []}


def test_summary_word_is_cautious_and_from_released_figures_only():
    from app.services.evidence_board import BEARISH, BULLISH, INSUFFICIENT, MIXED, summarize

    assert summarize([], 90)["word"] == INSUFFICIENT
    two = [_cat("Inflation", "USD Bullish", 7), _cat("Labor market", "USD Bullish", 6)]
    assert summarize(two, 90)["word"] == INSUFFICIENT and "3 must vote" in summarize(two, 90)["why"]
    three_bull = two + [_cat("Housing market", "USD Bullish", 4)]
    assert summarize(three_bull, 90)["word"] == BULLISH
    assert summarize(three_bull, 40)["word"] == INSUFFICIENT                  # thin coverage
    split = two + [_cat("Housing market", "USD Bearish", 4), _cat("Health of the consumer", "USD Bearish", 2)]
    assert summarize(split, 90)["word"] == MIXED
    lean = [_cat("a", "USD Bearish", 3), _cat("b", "USD Bearish", 3), _cat("c", "USD Bullish", 3), _cat("d", "USD Neutral", 2)]
    assert summarize(lean, 90)["word"] == BEARISH                              # 2:1 lean; neutral votes but does not lean
    s = summarize(three_bull, 90)
    assert "probab" not in s["why"].lower() and "geopolitical headlines never enter" in s["scope"]


def test_geopolitical_evidence_cannot_move_the_summary_word(client, monkeypatch):
    """Separation is mandatory: a hundred CONFLICT headlines leave the word exactly as the figures left it."""
    from app.database import SessionLocal
    from app.services import evidence_board as eb

    db = SessionLocal()
    try:
        base = eb.panel(db)
        loud = {"counts": {"events": 100, "current": 100, "recent": 0, "stale": 0, "withheld": 0}, "events": [],
                "withheld": [], "feed": {"state": "LIVE", "age_min": 1}, "authority": "", "severity_is_not_direction": "",
                "direction_policy": "", "assets": [], "symbol": "", "coverage": "COVERED"}
        monkeypatch.setattr("app.services.news_facts.board", lambda db_, sym, now=None, **kw: loud)
        again = eb.panel(db)
        assert again["summary"]["word"] == base["summary"]["word"] and again["summary"]["why"] == base["summary"]["why"]
        assert again["news"]["counts"]["events"] == 100
        assert any(u["area"] == "geopolitical" and "UNKNOWN" in u["what"] for u in again["unknowns"])
    finally:
        db.close()


def test_page_renders_the_five_questions_and_both_evidence_types(user_client):
    r = user_client.get("/evidence-board")
    assert r.status_code == 200
    t = r.text
    for s in ("Evidence Board", "A · Economic / macro evidence", "B · Geopolitical news evidence",
              "C · Where the evidence conflicts", "D · What remains UNKNOWN", "PREVIEW CHECKLIST",
              "two evidence types", "no engine reads this page"):
        assert s in t, s
    assert any(w in t for w in ("BULLISH CONTEXT", "BEARISH CONTEXT", "MIXED EVIDENCE", "INSUFFICIENT EVIDENCE"))
    assert "probability" not in t.split("D · What remains UNKNOWN")[0].lower().replace("not a probability", "")


def test_news_page_still_renders_and_shares_the_card(user_client):
    r = user_client.get("/news")
    assert r.status_code == 200 and "News" in r.text
    src = (ROOT / "app/templates/dash/news.html").read_text()
    assert 'from "dash/_news_event_card.html" import event_card with context' in src and "{% macro event_card(" not in src
    card = (ROOT / "app/templates/dash/_news_event_card.html").read_text()
    assert "{% macro event_card(" in card and card.split("{% macro")[1].count("news.") == 2   # the filtered-asset highlight only


def test_read_only_and_nothing_reads_it():
    from app.routers import evidence_board as r

    assert [rt.path for rt in r.router.routes] == ["/evidence-board"]
    assert all(rt.methods == {"GET"} for rt in r.router.routes)
    forbidden = ("bridge", "executor", "dispatch", "lane", "mt5", "order", "notify", "telegram")
    for f in (ROOT / "app/services/evidence_board.py", ROOT / "app/routers/evidence_board.py"):
        for node in ast.walk(ast.parse(f.read_text())):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else \
                    [node.module or ""] if isinstance(node, ast.ImportFrom) else []
            for n in names:
                assert not any(x in n.lower() for x in forbidden), f"{f.name} imports {n}"
    svc = (ROOT / "app/services/evidence_board.py").read_text()
    assert "db.add(" not in svc and "db.commit(" not in svc and "db.delete(" not in svc
    for f in ROOT.glob("app/services/*.py"):
        if f.name not in ("evidence_board.py",):
            assert "evidence_board" not in f.read_text(), f"{f.name} must not read the board"
    for f in (ROOT / "app/services/desk.py", ROOT / "app/services/macro_engine.py", ROOT / "app/services/news_facts.py"):
        assert "evidence_board" not in f.read_text()
