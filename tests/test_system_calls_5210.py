"""v5.210 — THE SYSTEM RECORDS ITS OWN READING (rule `system-daily-call-v1`), and Turning Point says which prices.

Shyam, 2026-11-20, on the ledger's form: "I do not want to enter what other people tell, so this is not helpful
for me. This system should do alone." And on Turning Point: "I do not understand what price they are talking
about." Pinned here: when the daily structure reads UP or DOWN the sweeper writes ONE call for the asset — one
daily ATR with the structure against one daily ATR the other way, so a coin is right half the time; nothing is
written for a mixed, withheld or unknown reading; one call per asset at a time and at most one per daily bar; the
rows are every user's and nobody can void them; Market Outlook shows the counted record; Turning Point shows the
actual prices of its question from the stored row.
"""
from __future__ import annotations

import pathlib
from datetime import datetime, timedelta, timezone

import pytest

from tests.test_market_outlook_5209 import _seed as _seed_daily, _zigzag

ROOT = pathlib.Path(__file__).resolve().parents[1]
DOWN, UP, MIX, TWIN = "SYSDOWN", "SYSUP", "SYSMIX", "SYSTWIN"
ALL = (DOWN, UP, MIX, TWIN)


def _seed_1h(db, symbol, price, now, hours=30):
    from app.models.trading import Candle

    db.query(Candle).filter(Candle.symbol == symbol, Candle.tf == "1h").delete(synchronize_session=False)
    top = now.replace(minute=0, second=0, microsecond=0)
    for k in range(hours, 0, -1):
        db.add(Candle(symbol=symbol, tf="1h", ts=top - timedelta(hours=k), open=price, high=price + 0.5,
                      low=price - 0.5, close=price, volume=1.0, source="test"))
    db.commit()


def _clean(db):
    from app.models.trading import AnalystCall, Candle

    db.query(Candle).filter(Candle.symbol.in_(ALL)).delete(synchronize_session=False)
    db.query(AnalystCall).filter(AnalystCall.symbol.in_(ALL)).delete(synchronize_session=False)
    db.commit()


def _widening(n=120):
    out, c = [], 1000.0
    for i in range(n):
        amp = 3.0 + (i // 10) * 0.9
        c += amp if (i // 10) % 2 == 0 else -amp
        out.append(c)
    return out


def test_the_system_writes_one_symmetric_call_per_directional_reading_and_none_otherwise(client):
    from app.database import SessionLocal
    from app.models.trading import AnalystCall
    from app.models.user import User
    from app.services import analyst_ledger as L
    from app.services import market_scenarios as ms

    db = SessionLocal()
    now = datetime.now(timezone.utc)
    try:
        _clean(db)
        _seed_daily(db, DOWN, _zigzag(120, 5000.0, -1.5), now); _seed_1h(db, DOWN, 4300.0, now)
        _seed_daily(db, UP, _zigzag(120, 1000.0, +1.5), now); _seed_1h(db, UP, 1200.0, now)
        _seed_daily(db, MIX, _widening(), now); _seed_1h(db, MIX, 1000.0, now)
        _seed_daily(db, TWIN, _zigzag(120, 5000.0, -1.5), now, twin_every=3); _seed_1h(db, TWIN, 4300.0, now)
        assert L.record_system_calls(db, now, symbols=list(ALL), force=True) == 2          # DOWN and UP only
        rows = {r.symbol: r for r in db.query(AnalystCall).filter(AnalystCall.symbol.in_(ALL)).all()}
        assert set(rows) == {DOWN, UP}                                                    # mixed and withheld: no call
        d, u = rows[DOWN], rows[UP]
        atr_d = ms.daily_read(db, DOWN, now)["atr"]
        assert d.rule == "system-daily-call-v1" and d.analyst == "SignalMesh daily" and d.direction == "BEARISH"
        assert d.ref_price == 4300.0 and d.target == pytest.approx(4300.0 - atr_d, abs=0.01)
        assert d.invalidation == pytest.approx(4300.0 + atr_d, abs=0.01)                  # the SAME distance both ways
        assert u.direction == "BULLISH" and u.target > u.ref_price > u.invalidation
        assert L.risk_reward(d.direction, d.ref_price, d.target, d.invalidation)["p_no_skill"] == pytest.approx(0.5, abs=0.01)
        owner = db.query(User).filter(User.role == "superadmin").order_by(User.id.asc()).first()
        assert d.user_id == owner.id and "LH/LL" in d.quote and d.source_url == f"/market-outlook?symbol={DOWN}"
        # one at a time, and at most one per daily bar
        assert L.record_system_calls(db, now, symbols=list(ALL), force=True) == 0
        # the throttle: the sweeper calls every minute; the job looks every ten
        assert L.record_system_calls(db, now, symbols=list(ALL)) == 0
    finally:
        _clean(db)
        db.close()


def test_after_its_call_resolves_the_next_call_waits_for_a_new_daily_bar(client):
    from app.database import SessionLocal
    from app.models.trading import AnalystCall, Candle
    from app.services import analyst_ledger as L

    db = SessionLocal()
    now = datetime.now(timezone.utc)
    try:
        _clean(db)
        closes = _zigzag(120, 5000.0, -1.5)
        _seed_daily(db, DOWN, closes, now); _seed_1h(db, DOWN, 4300.0, now)
        assert L.record_system_calls(db, now, symbols=[DOWN], force=True) == 1
        (row,) = db.query(AnalystCall).filter(AnalystCall.symbol == DOWN).all()
        # an hour bar that opens after the stamp and trades down through the target
        nxt = now.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
        db.add(Candle(symbol=DOWN, tf="1h", ts=nxt, open=4300, high=4300.5, low=row.target - 1, close=row.target,
                      volume=1.0, source="test"))
        db.commit()
        later = nxt + timedelta(hours=1, minutes=5)
        assert L.resolve_pending(db, later) >= 1
        db.refresh(row)
        assert row.outcome == "TARGET HIT" and row.outcome_r == pytest.approx(1.0, abs=0.01)
        # same daily bar: it already made its call
        assert L.record_system_calls(db, later, symbols=[DOWN], force=True) == 0
        # a new daily bar closes: the asset is free and the structure still reads DOWN → one new call
        tomorrow = now + timedelta(days=1)
        _seed_daily(db, DOWN, closes + [closes[-1] - 4.5], tomorrow); _seed_1h(db, DOWN, 4290.0, tomorrow)
        assert L.record_system_calls(db, tomorrow, symbols=[DOWN], force=True) == 1
        assert db.query(AnalystCall).filter(AnalystCall.symbol == DOWN).count() == 2
    finally:
        _clean(db)
        db.close()


def test_system_rows_are_everyones_come_first_and_cannot_be_voided(user_client, admin_client):
    from app.database import SessionLocal
    from app.models.trading import AnalystCall
    from app.services import analyst_ledger as L
    from tests.conftest import page_content

    db = SessionLocal()
    now = datetime.now(timezone.utc)
    try:
        _clean(db)
        _seed_daily(db, DOWN, _zigzag(120, 5000.0, -1.5), now); _seed_1h(db, DOWN, 4300.0, now)
        assert L.record_system_calls(db, now, symbols=[DOWN], force=True) == 1
        (row,) = db.query(AnalystCall).filter(AnalystCall.symbol == DOWN).all()
        t = page_content(user_client.get("/analyst-ledger").text)        # the demo user does not own the row
        assert 'data-analyst="SignalMesh daily"' in t and f'data-call="{row.id}"' in t
        assert "The system writes its own calls here. Nobody types them." in t and "THE SYSTEM'S OWN" in t
        assert t.index('data-analyst="SignalMesh daily"') < t.index("Every call (")           # its board is on the page
        cell = t.split(f'data-call="{row.id}"')[1].split("</tr>")[0]
        assert "PENDING" in cell and "mistyped?" not in cell and "LATE ENTRY" not in cell
        form_tag = t.split('<details id="ledger-form"')[1].split(">")[0]
        assert " open" not in form_tag and "optional" in t                      # the manual form is folded away
        # nobody voids a system call — not another user, not its owning superadmin
        assert "no+such+call" in user_client.post(f"/analyst-ledger/{row.id}/void", data={"reason": "x"},
                                                  follow_redirects=False).headers["location"]
        assert "cannot+be+voided" in admin_client.post(f"/analyst-ledger/{row.id}/void", data={"reason": "x"},
                                                       follow_redirects=False).headers["location"]
        db.refresh(row)
        assert row.voided_at is None
    finally:
        _clean(db)
        db.close()


def test_market_outlook_shows_the_counted_record_and_turning_point_shows_its_prices(user_client):
    from app.database import SessionLocal
    from app.services import analyst_ledger as L
    from tests.conftest import page_content
    from tests.test_turning_point_record_5204 import LOSER, _cleanup, _seed_cell

    db = SessionLocal()
    now = datetime.now(timezone.utc)
    try:
        _clean(db)
        _seed_daily(db, DOWN, _zigzag(120, 5000.0, -1.5), now); _seed_1h(db, DOWN, 4300.0, now)
        L.record_system_calls(db, now, symbols=[DOWN], force=True)
        t = page_content(user_client.get(f"/market-outlook?symbol={DOWN}").text)
        box = t.split('id="q4"')[1].split("every level, both sides")[0] if "every level, both sides" in t else t.split('id="q4"')[1][:2500]
        assert "HOW OFTEN HAS THE DAILY TREND CONTINUED?" in box and "A coin is right half the time" in box
        assert "NO RESOLVED CALL YET" in box and f"open on {DOWN} now: BEARISH from 4300" in box
        s = L.system_summary(db, DOWN, now)
        assert s["here"]["calls"] == 1 and s["open"]["direction"] == "BEARISH" and s["board"]["calls"] >= 1
        # Turning Point: the plain words, and the question's actual prices from the stored row (atr 1.0 at 100.0)
        _seed_cell(db, "TPPLAIN", LOSER)
        tp = page_content(user_client.get("/turning-points").text)
        assert 'id="tp-plain"' in tp and "not about today's price" in tp and "score of an old exam" in tp
        cell = tp.split('data-cell="TPPLAIN|1h|rev-a"')[1].split('class="tp-cell')[0]
        assert "Which prices?" in cell and "price was" in cell and "99" in cell and "101" in cell
    finally:
        _clean(db)
        from tests.test_turning_point_record_5204 import _cleanup as _c
        _c(db, "TPPLAIN")
        db.close()


def test_three_read_routes_hand_the_terminal_what_the_pages_show(client):
    from app.database import SessionLocal
    from app.routers import api_outlook as r
    from app.services import analyst_ledger as L
    from tests.test_routes_5115 import H
    from tests.test_turning_point_record_5204 import LOSER, _cleanup, _seed_cell

    assert sorted((rt.path, tuple(rt.methods)) for rt in r.router.routes) == [
        ("/api/v1/ledger/system", ("GET",)), ("/api/v1/market/outlook", ("GET",)), ("/api/v1/turning-points", ("GET",))]
    for path in ("/api/v1/market/outlook?symbol=GOLD", "/api/v1/ledger/system", "/api/v1/turning-points"):
        assert client.get(path).status_code == 401                               # no credential, no door
        assert client.get(path, headers={"X-Brain-Secret": "not-the-secret"}).status_code == 401
    db = SessionLocal()
    now = datetime.now(timezone.utc)
    try:
        _clean(db)
        _seed_daily(db, DOWN, _zigzag(120, 5000.0, -1.5), now); _seed_1h(db, DOWN, 4300.0, now)
        _seed_daily(db, TWIN, _zigzag(120, 5000.0, -1.5), now, twin_every=3)
        L.record_system_calls(db, now, symbols=[DOWN], force=True)
        o = client.get(f"/api/v1/market/outlook?symbol={DOWN}", headers=H).json()
        assert o["rule"] == "market-scenarios-v1" and o["symbol"] == DOWN and o["read_only"] is True
        assert o["read"]["state"] == "DOWN" and o["read"]["wrong"]["side"] == "above" and o["read"]["above"]
        assert o["read"]["heading"]["word"] == "DOWN so far" and o["plain"].startswith("Three questions")
        assert o["track"]["open"]["direction"] == "BEARISH" and "as_of" in o
        assert any(x["symbol"] == DOWN for x in o["overview"]) and any(x["symbol"] == "GOLD" for x in o["overview"])
        f = client.get(f"/api/v1/market/outlook?symbol={TWIN}", headers=H)        # a fault is an answer, not an error
        assert f.status_code == 200 and f.json()["read"]["state"] == "UNKNOWN" and "TWO daily bars" in f.json()["read"]["series_fault"]
        s = client.get("/api/v1/ledger/system", headers=H).json()
        assert s["rule"] == "system-daily-call-v1" and s["analyst"] == "SignalMesh daily" and "coin" in s["definition"]
        mine = [x for x in s["rows"] if x["symbol"] == DOWN]
        assert len(mine) == 1 and mine[0]["outcome"] == "PENDING" and mine[0]["p_no_skill"] == pytest.approx(0.5, abs=0.01)
        assert s["board"]["verdict"] and "verdict" in s["board"]
        _seed_cell(db, "TPAPI", LOSER)
        t = client.get("/api/v1/turning-points", headers=H).json()
        (cell,) = [c for c in t["cells"] if c["symbol"] == "TPAPI"]
        assert cell["word"] == "NO ROBUST EDGE" and "rows" not in cell["search"] and cell["search"]["example"]["atr"] == 1.0
        assert t["overall"]["word"] and t["gate"]["open"] is False and "old exam" in t["plain"]
        full = client.get("/api/v1/turning-points?rows=1", headers=H).json()
        assert len([c for c in full["cells"] if c["symbol"] == "TPAPI"][0]["search"]["rows"]) == 58
    finally:
        _clean(db)
        _cleanup(db, "TPAPI")
        db.close()


def test_the_sweeper_resolves_first_then_records_and_the_release_is_documented():
    from app.version import VERSION

    sw = (ROOT / "app/services/sweeper.py").read_text()
    assert sw.index("resolve_pending(db)") < sw.index("record_system_calls(db)")
    assert 'log.exception("system daily call failed")' in sw                  # its own try-block: it cannot stop the sweep
    text = (ROOT / "docs" / "CHANGELOG.md").read_text()
    # v5.211 moved the version on; this pins what the 5.210 ENTRY says, wherever it now sits in the log.
    # The newest-version pin lives in tests/test_version_marker_552.py.
    assert VERSION >= "5.210" and "## 5.210 — " in text
    head = "## 5.210 — " + text.split("## 5.210 — ")[1].split("## 5.209")[0]
    assert "No schema change" in head and "system-daily-call-v1" in head and "Nobody types" in head
    oi = (ROOT / "docs" / "OPEN_ITEMS.md").read_text()
    # the 5.210 entry is found by its own heading, not by being the top one: a later entry sits above it
    entry = "## 2026-11-20 (night) — THE SYSTEM RECORDS ITS OWN" + oi.split("## 2026-11-20 (night) — THE SYSTEM RECORDS ITS OWN")[1].split("\n---\n")[0]
    assert "US30" in entry
