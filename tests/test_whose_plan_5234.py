"""v5.234 — WHOSE PLAN IS IT.

Shyam, 25 Nov 2026: "Live brain trading it is not generate signalmash brain. it is come from EA." He was right:
`brain_view._plan` took the newest signal of ANY sender and the page called it "Latest brain plan"; the NRTR EAs
post several hundred plans a day, so the brain's plan was the EA's nearly always. One sender's fact printed under
another sender's name — the fault this platform keeps finding. The laws under test:

- the brain's plan is a row the brain mirrored (system v18), however new another sender's row is;
- another sender's newest plan is shown BESIDE it under its own name, never in its place;
- a symbol only the EA has posted for has NO brain plan (NEVER_POSTED), not the EA's;
- the session caller's call, mirrored under v18, is named as the caller's and claims nothing about paper;
- `/api/v1/signals?system=` narrows to one sender; without it nothing changes.
"""
from datetime import timedelta

import pytest

from app.database import SessionLocal
from app.models.trading import Signal
from app.models.user import utcnow
from app.services import brain_view as BV

SYM, SYM2 = "WPLANA", "WPLANB"       # synthetic: never GOLD/SILVER


@pytest.fixture(autouse=True)
def _schema(client):
    """The session's database is built by the `client` fixture; these tests write rows before any request."""


def _seed():
    db = SessionLocal()
    db.query(Signal).filter(Signal.symbol.in_((SYM, SYM2))).delete(synchronize_session=False)
    now = utcnow()
    rows = [
        ("PB-WP-1", "v18", SYM, "BUY", 100.0, 98.0, 103.0, "approved", now - timedelta(hours=3)),
        ("NQEA-WP-1", "NQ-EA", SYM, "SELL", 100.0, 100.6, 99.6, "pending", now - timedelta(minutes=5)),
        ("NQEA-WP-0", "NQ-EA", SYM, "SELL", 101.0, 101.6, 100.6, "pending", now - timedelta(hours=1)),
        ("MT5-WP-1", "mt5", SYM, "BUY", 100.0, 99.0, 101.5, "executed", now - timedelta(hours=20)),
        ("NQEA-WP-2", "NQ-EA", SYM2, "BUY", 50.0, 49.5, 50.5, "pending", now - timedelta(minutes=2)),
    ]
    for sid, system, sym, side, entry, sl, tp1, status, at in rows:
        db.add(Signal(signal_id=sid, system=system, symbol=sym, direction=side, entry=entry, sl=sl, tp1=tp1,
                      status=status, created_at=at, raw_payload={}))
    db.commit()
    return db


def _clean(db):
    db.query(Signal).filter(Signal.symbol.in_((SYM, SYM2))).delete(synchronize_session=False)
    db.commit()
    db.close()


def test_the_brain_plan_is_the_brains_row_even_when_the_ea_posted_later():
    db = _seed()
    try:
        plan = BV._plan(db, SYM)
        assert plan["signal_id"] == "PB-WP-1" and plan["system"] == "v18" and plan["state"] == "LIVE"
        assert plan["sender"].startswith("Pine v18 alert") and "council" not in plan["sender"]   # no claim of who judged
    finally:
        _clean(db)


def test_a_symbol_only_the_ea_posted_for_has_no_brain_plan():
    db = _seed()
    try:
        plan = BV._plan(db, SYM2)
        assert plan["state"] == "NEVER_POSTED" and "signal_id" not in plan
    finally:
        _clean(db)


def test_other_senders_are_listed_under_their_own_names_one_row_each():
    db = _seed()
    try:
        other = BV._other_plans(db, SYM)
        by = {r["system"]: r for r in other["rows"]}
        assert set(by) == {"NQ-EA", "mt5"}                       # never v18, and one row a sender
        assert by["NQ-EA"]["signal_id"] == "NQEA-WP-1" and by["NQ-EA"]["state"] == "LIVE"
        assert "not judged by the council" in by["NQ-EA"]["sender"] and "NRTR" in by["NQ-EA"]["sender"]
        assert by["NQ-EA"]["rr_tp1"] == 0.67                     # 0.4 of reward over 0.6 of risk, from the prices
        assert by["mt5"]["state"] == "STALE"                     # 20h against a 12h lifecycle: STALE stays STALE
        assert "NOT the brain" in other["note"]
    finally:
        _clean(db)


def test_the_session_callers_row_is_named_and_claims_nothing_about_paper():
    """U2b, 25 Nov: 24 SC- signals carry the executor's own closed-trade reports — the word PAPER was a document's."""
    name = BV.sender_name("v18", "SC-20261125-1")
    assert "session caller" in name and "not a Pine alert" in name
    assert "paper" not in name.lower()
    assert "session caller" not in BV.sender_name("v18", "PB-1")
    assert "not the brain" in BV.sender_name("somebody-new")


def test_the_view_carries_both_and_the_page_prints_the_senders(user_client, monkeypatch):
    db = _seed()
    try:
        view = BV.brain_view(db, SYM)
        assert view["plan"]["signal_id"] == "PB-WP-1" and len(view["other_plans"]["rows"]) == 2
        # the page is rendered for a tracked symbol with THESE two sections (no GOLD row is written by a test)
        plan, other = view["plan"], view["other_plans"]
        monkeypatch.setattr(BV, "_plan", lambda db, symbol: plan)
        monkeypatch.setattr(BV, "_other_plans", lambda db, symbol: other)
        html = user_client.get("/brain-view?symbol=GOLD").text
        assert "Other senders&#39; newest plan" in html or "Other senders' newest plan" in html
        assert "NRTR EA (NQ-EA)" in html and "sender: Pine v18 alert — decided by the brain" in html
        assert html.index("PB-WP-1") < html.index("NQEA-WP-1")   # the brain's plan first, the EA's beside it
    finally:
        _clean(db)


def test_the_signals_route_narrows_by_sender_and_is_unchanged_without_it(user_client):
    r = user_client.post("/api-access/keys/new", data={"label": "whose-plan-5234", "permissions": ""}, follow_redirects=False)
    api = {"Authorization": f"Bearer {r.text.split('data-new-key>')[1].split('<')[0]}"}
    db = _seed()
    try:
        only = user_client.get("/api/v1/signals?limit=200&system=NQ-EA", headers=api).json()
        assert only and {s["system"] for s in only} == {"NQ-EA"}
        every = user_client.get("/api/v1/signals?limit=200", headers=api).json()
        assert {"v18", "NQ-EA"} <= {s["system"] for s in every}
    finally:
        _clean(db)
