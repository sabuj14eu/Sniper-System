"""v5.255 — the Trade Desk is three pages over ONE builder, and three reads answer the same with fewer rows read.

Why: Shyam, 6 Dec 2026 — "this website super slow so may be trade desk can splite some data to other page."
Measured on the box that morning with `scripts.page_timing`: /desk 23 s, /desk?symbol=GOLD 14 s,
/desk?symbol=BTC 62 s (a 504 at the gateway). The profile named no single culprit — about twenty-five read
models per load, most of them feeding cards he does not act on.

What these tests hold:
  * the first page builds only the plan state and the lanes — the heavy readers are NOT CALLED there (a reader
    that raises would turn the page into a 500, so "not called" is checked by making them raise);
  * nothing was removed: every section of the old page is on one of the three, and `?view=full` is the old page;
  * the three read fixes return what the old reads returned (the old reads are kept in this file as witnesses).
"""
import time
from datetime import datetime, timedelta, timezone

import pytest

from app.database import SessionLocal

H = {"X-Brain-Secret": "test-brain-secret"}
SYM = "SPLITX"

# one marker per section, taken from the rendered page (render the branch, do not grep for the words)
NAV = 'id="desk-pages"'
CONTEXT_ONLY = ('id="outlook-row"', "Trend context")
EVIDENCE_ONLY = ('id="verdict-board"',)
HEAVY = ("_desk_trend", "_desk_facts", "_desk_combined", "_desk_panel", "_attach_lane_chains",
         "_desk_verdict_board", "_desk_alignment", "_desk_market_state", "_desk_news_now", "_position_card",
         "_desk_outlook_score", "_desk_ctx_counts", "_system_monthly", "_desk_ai_budget")


@pytest.fixture(scope="module")
def seeded(client):
    end = int(time.time())
    candles, price = [], 500.0
    for i in range(260):
        target = 500.0 + i * 0.5
        candles.append({"ts": end - (261 - i) * 900, "o": price, "h": max(price, target) * 1.001,
                        "l": min(price, target) * 0.999, "c": target, "v": 200})
        price = target
    r = client.post("/webhooks/brain/candles", headers=H, json={"symbol": SYM, "tf": "15m", "candles": candles})
    assert r.status_code == 200
    return SYM


@pytest.mark.parametrize("path,name", [("/desk", "first"), ("/desk/context", "context"),
                                       ("/desk/evidence", "evidence"), ("/desk?view=full", "full")])
def test_every_desk_page_renders_for_a_standard_user_with_and_without_a_symbol(user_client, seeded, path, name):
    sep = "&" if "?" in path else "?"
    for url in (path, f"{path}{sep}symbol={seeded}", f"{path}{sep}symbol=NOSUCHSYMBOL"):
        r = user_client.get(url)
        assert r.status_code == 200, f"{url} -> {r.status_code}"
        assert NAV in r.text and 'href="/desk/context?symbol=' in r.text and 'href="/desk/evidence?symbol=' in r.text
    page = user_client.get(f"{path}{sep}symbol={seeded}").text
    has_ctx = all(m in page for m in CONTEXT_ONLY)
    has_ev = all(m in page for m in EVIDENCE_ONLY)
    assert has_ctx == (name in ("context", "full")), f"{name}: context cards {'shown' if has_ctx else 'missing'}"
    assert has_ev == (name in ("evidence", "full")), f"{name}: verdict board {'shown' if has_ev else 'missing'}"


def test_the_first_page_never_calls_the_heavy_readers(user_client, seeded, monkeypatch):
    """The gain is that these are not BUILT, not that they are hidden. Each one raises here; the first page must
    still answer 200 with the lanes on it."""
    from app.routers import intel

    called = []

    def bomb(name):
        def _f(*a, **k):
            called.append(name)
            raise AssertionError(f"{name} was built on the first page")
        return _f

    for name in HEAVY:
        assert hasattr(intel, name), f"{name} is no longer in intel — this test would pass for nothing"
        monkeypatch.setattr(intel, name, bomb(name))
    r = user_client.get(f"/desk?symbol={seeded}")
    assert r.status_code == 200 and called == []
    assert "Decision chain for this lane" in r.text          # each lane points at the Evidence page for its chain
    assert f'href="/desk/evidence?symbol={seeded}"' in r.text


def test_the_other_pages_do_build_them(user_client, seeded, monkeypatch):
    """The other half, or the test above proves only that the names are unused: Context builds the context
    readers, Evidence builds the chains and the board, and the old page builds all of them."""
    from app.routers import intel

    seen: list = []

    def spy(name):
        real = getattr(intel, name)

        def _f(*a, **k):
            seen.append(name)
            return real(*a, **k)
        return _f

    for name in HEAVY:
        monkeypatch.setattr(intel, name, spy(name))
    for path, must, must_not in (
            (f"/desk/context?symbol={seeded}", {"_desk_trend", "_desk_facts", "_desk_alignment", "_position_card"},
             {"_attach_lane_chains", "_desk_verdict_board"}),
            (f"/desk/evidence?symbol={seeded}", {"_desk_facts", "_desk_combined", "_attach_lane_chains",
                                                 "_desk_verdict_board"}, {"_desk_alignment", "_position_card"}),
            (f"/desk?view=full&symbol={seeded}", set(HEAVY), set())):
        seen.clear()
        assert user_client.get(path).status_code == 200
        assert must <= set(seen), f"{path}: not built: {sorted(must - set(seen))}"
        assert not (must_not & set(seen)), f"{path}: built for nothing: {sorted(must_not & set(seen))}"


def test_the_symbol_picker_stays_on_the_page_it_is_on(user_client, seeded):
    for path, action in (("/desk", 'action="/desk"'), ("/desk/context", 'action="/desk/context"'),
                         ("/desk/evidence", 'action="/desk/evidence"')):
        assert action in user_client.get(f"{path}?symbol={seeded}").text
    full = user_client.get(f"/desk?view=full&symbol={seeded}").text
    assert 'name="view" value="full"' in full and "All on one page (slow)" in full


def test_the_brief_button_returns_to_the_page_the_brief_is_on(user_client, seeded, monkeypatch):
    from app.services import brief as brief_svc

    def boom(*a, **k):
        raise RuntimeError("brief store on fire")

    monkeypatch.setattr(brief_svc, "store_brief", boom)
    r = user_client.post("/desk/brief", data={"symbol": seeded}, follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"].startswith("/desk/context?symbol=")
    assert "brief store on fire" in user_client.get(r.headers["location"]).text


# ── the three reads: same answer, fewer rows ──────────────────────────────────────────────────────────────────

def test_the_symbol_walk_names_exactly_the_symbols_the_distinct_read_names(client, seeded):
    from app.services.desk import _tracked_symbols_distinct, tracked_symbols

    db = SessionLocal()
    try:
        walked = tracked_symbols(db)
        assert walked == _tracked_symbols_distinct(db) and seeded in walked
        assert walked == sorted(set(walked))
    finally:
        db.close()


def test_the_symbol_walk_on_an_empty_table_and_past_its_cap():
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    from app.models.trading import Candle
    from app.services import desk

    eng = create_engine("sqlite://")
    Candle.__table__.create(eng)
    db = sessionmaker(bind=eng)()
    try:
        assert desk.tracked_symbols(db) == [] == desk._tracked_symbols_distinct(db)
        now = datetime.now(timezone.utc).replace(microsecond=0)
        for i, s in enumerate(("ZED", "ALPHA", "MID", "ALPHA", "alpha", "A B")):
            db.add(Candle(symbol=s, tf="15m", ts=now - timedelta(minutes=15 * i), open=1, high=1, low=1, close=1,
                          volume=1))
        db.commit()
        assert desk.tracked_symbols(db) == desk._tracked_symbols_distinct(db) == sorted({"ZED", "ALPHA", "MID",
                                                                                         "alpha", "A B"})
        # a walk that does not end inside its cap hands over to the plain read: the list is still whole
        old = desk._SYMBOL_WALK_CAP
        desk._SYMBOL_WALK_CAP = 2
        try:
            assert desk.tracked_symbols(db) == desk._tracked_symbols_distinct(db)
        finally:
            desk._SYMBOL_WALK_CAP = old
    finally:
        db.close()
        eng.dispose()


def test_coverage_per_symbol_equals_the_grouped_read(client, seeded):
    from sqlalchemy import func

    from app.models.trading import Candle
    from app.services.feed_diag import _coverage
    from app.services.market_time import aware

    db = SessionLocal()
    try:
        for tf in ("15m", "1h", "1d", "no-such-tf"):
            rows = db.query(Candle.symbol, func.max(Candle.ts)).filter(Candle.tf == tf).group_by(Candle.symbol).all()
            witness = {s: aware(ts) for s, ts in rows if ts is not None}          # the read used until 5.254
            assert _coverage(db, tf) == witness, tf
        assert seeded in _coverage(db, "15m")
    finally:
        db.close()


def test_setup_class_history_is_the_same_numbers_from_one_read(client):
    from app.models.trading import DecisionRecord
    from app.models.user import utcnow
    from app.services.desk import setup_class_history

    def witness(db, structure, direction):                                        # the read used until 5.254
        rows = db.query(DecisionRecord).filter(DecisionRecord.evaluated_at.isnot(None)).all()
        rs = [r.auto_r for r in rows if (r.auto_call or {}).get("decision") == direction
              and (r.auto_call or {}).get("structure") == structure and r.auto_r is not None]
        return len(rs), (round(sum(rs) / len(rs), 2) if rs else None)

    db = SessionLocal()
    made = []
    try:
        for structure, side, r, done in (("SPLIT-HH", "BUY", 1.5, True), ("SPLIT-HH", "BUY", -1.0, True),
                                         ("SPLIT-HH", "BUY", 0.25, True), ("SPLIT-HH", "SELL", -1.0, True),
                                         ("SPLIT-HH", "BUY", None, True),          # evaluated, no R: left out
                                         ("SPLIT-HH", "BUY", 9.0, False),          # not evaluated: left out
                                         (None, "BUY", 0.5, True)):                # no structure word
            rec = DecisionRecord(symbol=SYM, session="ASIA", context={}, context_fingerprint="s" * 8, bot_call={},
                                 auto_call={"structure": structure, "decision": side}, ai_call={}, grounding={},
                                 auto_r=r, evaluated_at=utcnow() if done else None)
            db.add(rec)
            made.append(rec)
        made.append(DecisionRecord(symbol=SYM, session="ASIA", context={}, context_fingerprint="s" * 8, bot_call={},
                                   auto_call=None, ai_call={}, grounding={}, auto_r=2.0, evaluated_at=utcnow()))
        db.add(made[-1])
        db.commit()
        for structure, side in (("SPLIT-HH", "BUY"), ("SPLIT-HH", "SELL"), ("SPLIT-NONE", "BUY"), (None, "BUY"),
                                (None, None)):
            got = setup_class_history(db, structure, side)
            assert (got["n"], got["expectancy"]) == witness(db, structure, side), (structure, side)
        assert setup_class_history(db, "SPLIT-HH", "BUY")["n"] == 3
        assert setup_class_history(db, "SPLIT-HH", "BUY")["expectancy"] == 0.25
    finally:
        for rec in made:
            db.delete(rec)
        db.commit()
        db.close()


def test_the_timing_script_measures_the_new_pages():
    """The gain is owed as a number from the box; the script must time the pages that now exist."""
    from scripts import page_timing

    for p in ("/desk?symbol=GOLD", "/desk/context?symbol=GOLD", "/desk/evidence?symbol=GOLD",
              "/desk?view=full&symbol=GOLD", "/desk?symbol=BTC", "/desk/context?symbol=BTC",
              "/desk/evidence?symbol=BTC", "/desk?view=full&symbol=BTC"):
        assert p in page_timing.EXTRA, p
