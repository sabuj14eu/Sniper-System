"""v5.63 — KOG as an external reference. UI and data model only.

THE BRIEF: prepare the system to show KOG as an EXTERNAL TECHNICAL
REFERENCE, not a trading signal. No integration, no change to the
trading decision path.

THE ONE IDEA WORTH THE FILE: **freshness is judged against the report's
own horizon.** A single 24-hour window would call a three-day-old weekly
view dead and a six-hour-old scalp alive, and both of those are wrong.

    FRESH · AGING · STALE_FOR_INTRADAY · STRUCTURAL · EXPIRED

**STALE_FOR_INTRADAY is not EXPIRED.** A two-day-old 4H call is not
worthless — it is worthless *for an intraday entry*, and saying which is
the difference between information and a binary nobody trusts.

AND THE RULE THAT OUTRANKS EVERYTHING ELSE HERE: the bias in a KOG report
is the AUTHOR'S. It is never this system's bias, never evidence, never
summed with anything, and it can never become an order. That is the same
rule that keeps geo_news's stated conventions out of CURRENT BIAS,
applied to a human author instead of a keyword table.
"""
from datetime import datetime, timedelta, timezone

import pytest

MARK = "kog563"


@pytest.fixture
def db(client):
    from app.database import SessionLocal
    from app.models.trading import ExternalReport

    def purge():
        s = SessionLocal()
        try:
            s.query(ExternalReport).filter(
                ExternalReport.ingest_note.contains(MARK)).delete(
                synchronize_session=False)
            s.commit()
        finally:
            s.close()

    purge()
    s = SessionLocal()
    yield s
    s.close()
    purge()


def _report(db, symbol="GOLD", horizon="4H", bias="BULLISH", days_ago=0.1,
            levels=None, title="KOG technical update", now=None):
    from app.services.external import store

    now = now or datetime.now(timezone.utc)
    return store(db, [{
        "symbol": symbol, "horizon": horizon, "stated_bias": bias,
        "title": title, "summary": "author's view",
        "levels": levels if levels is not None else [
            {"price": 4200, "kind": "resistance", "note": "author's number"}],
        "published_at": (now - timedelta(days=days_ago)).isoformat(),
        "ingest_note": f"{MARK} manual entry",
    }], now=now)


# ── FRESHNESS AGAINST THE REPORT'S OWN HORIZON ─────────────────────────

@pytest.mark.parametrize("horizon,days,expected", [
    ("4H", 0.2, "FRESH"),
    ("4H", 0.8, "AGING"),
    ("4H", 2.1, "STALE_FOR_INTRADAY"),   # the case from the brief
    ("4H", 9.0, "EXPIRED"),
    ("SCALP", 0.05, "FRESH"),
    ("SCALP", 0.4, "STALE_FOR_INTRADAY"),
    ("SCALP", 3.0, "EXPIRED"),
    ("WEEKLY", 2.5, "FRESH"),            # a 2-3 day weekly is NOT stale
    ("WEEKLY", 12.0, "STRUCTURAL"),
    ("MONTHLY", 3.0, "FRESH"),
    ("MONTHLY", 40.0, "STRUCTURAL"),
    ("DAILY", 3.0, "AGING"),
])
def test_freshness_is_relative_to_the_horizon(horizon, days, expected):
    from app.services.external import freshness

    now = datetime.now(timezone.utc)
    f = freshness(horizon, now - timedelta(days=days), now)
    assert f["state"] == expected, f"{horizon} at {days}d → {f['state']}"


def test_stale_for_intraday_is_not_expired():
    """The distinction this whole module exists for, stated as a test."""
    from app.services.external import EXPIRED, STALE_FOR_INTRADAY, freshness

    now = datetime.now(timezone.utc)
    f = freshness("4H", now - timedelta(days=2.1), now)
    assert f["state"] == STALE_FOR_INTRADAY
    assert f["state"] != EXPIRED
    assert "NOT expired" in f["note"]
    assert "still readable as context" in f["note"]


def test_a_long_horizon_view_is_not_judged_by_an_intraday_clock():
    """A three-day-old weekly call must never read STALE FOR INTRADAY —
    it was never an intraday view, so that answers a question nobody
    asked of it."""
    from app.services.external import HORIZONS, STALE_FOR_INTRADAY, freshness

    now = datetime.now(timezone.utc)
    for horizon, spec in HORIZONS.items():
        if spec["intraday"]:
            continue
        for days in (2, 3, 5, 20):
            f = freshness(horizon, now - timedelta(days=days), now)
            assert f["state"] != STALE_FOR_INTRADAY, (horizon, days)


def test_an_unrecorded_horizon_is_unknown_never_guessed():
    """Defaulting to intraday would hide a structural view; defaulting to
    structural would keep a dead scalp. The guess decides whether the
    report is shown at all, so no guess is made."""
    from app.services.external import freshness

    now = datetime.now(timezone.utc)
    f = freshness("UNKNOWN", now - timedelta(days=1), now)
    assert f["state"] == "UNKNOWN"
    assert "cannot be judged" in f["note"]


def test_a_future_timestamp_is_unknown_not_fresh():
    from app.services.external import freshness

    now = datetime.now(timezone.utc)
    assert freshness("4H", now + timedelta(hours=3), now)["state"] == "UNKNOWN"


def test_publisher_timeframe_names_are_normalised():
    from app.services.external import normalise_horizon

    assert normalise_horizon("H4") == "4H"
    assert normalise_horizon("m15") == "SCALP"
    assert normalise_horizon(" weekly ") == "WEEKLY"
    assert normalise_horizon("D1") == "DAILY"
    assert normalise_horizon("nonsense") == "UNKNOWN"
    assert normalise_horizon("") == "UNKNOWN"


# ── WHAT IT CAPTURES ───────────────────────────────────────────────────

def test_every_field_the_brief_asked_for_is_captured(db):
    from app.services.external import for_symbol

    _report(db, symbol="GOLD", horizon="4H", bias="BEARISH",
            levels=[{"price": 4180, "kind": "support", "note": "author's"}])
    v = for_symbol(db, "GOLD")["latest"]
    for key in ("source", "published_at", "symbol", "horizon", "stated_bias",
                "levels", "freshness", "summary", "url", "ingested_at"):
        assert key in v, key
    assert v["source"] == "KOG"
    assert v["stated_bias"] == "BEARISH"
    assert v["freshness"]["age_h"] >= 0
    assert v["levels"][0]["price"] == 4180


def test_the_same_report_twice_is_one_row(db):
    """Two copies of one view would read as two authors agreeing.

    The id rounds `published_at` to the MINUTE: this test first ingested
    the same report twice seconds apart and got two rows, because the
    basis carried microseconds. A publisher's timestamp is minute-
    granular at best.
    """
    # SECOND PINNED TO ZERO. With a real `now` this test passed or failed
    # depending on WHERE IN THE MINUTE it ran: at :50, adding 20 seconds
    # crosses into the next minute and the rounded stamps no longer
    # match. It passed alone and failed in the suite, which is the
    # signature of a clock-dependent test rather than a broken one.
    now = datetime.now(timezone.utc).replace(second=0, microsecond=0)
    first = _report(db, now=now)
    again = _report(db, now=now + timedelta(seconds=20))
    assert first["stored"] == 1
    assert again["duplicate"] == 1 and again["stored"] == 0


def test_a_report_about_gold_is_never_extrapolated(db):
    from app.services.external import for_symbol

    _report(db, symbol="GOLD", bias="BULLISH")
    assert for_symbol(db, "GOLD")["coverage"] == "COVERED"
    for other in ("SILVER", "BTC", "OIL", "US100"):
        out = for_symbol(db, other)
        assert out["coverage"] == "NO_COVERAGE", other
        assert out["latest"] is None
        assert "not a neutral view and it is not a bias" in out["note"]


def test_expired_reports_are_withheld_from_the_desk_and_counted(db):
    from app.services.external import for_symbol

    _report(db, symbol="GOLD", horizon="4H", days_ago=9.0)
    out = for_symbol(db, "GOLD")
    assert out["coverage"] == "NO_COVERAGE"
    assert out["expired_suppressed"] == 1, "withheld, and COUNTED"


# ── THE CRITICAL RULE ──────────────────────────────────────────────────

def test_the_stated_bias_is_labelled_as_the_authors(db):
    from app.services.external import for_symbol

    _report(db, symbol="GOLD", bias="BULLISH")
    v = for_symbol(db, "GOLD")["latest"]
    assert "NOT this system's bias" in v["stated_bias_means"]
    assert v["executable"] is False


def test_kog_cannot_reach_the_current_bias(db):
    """A KOG BULLISH must not move CURRENT BIAS off UNKNOWN. The desk's
    bias is set by validated out-of-sample evidence and by nothing else —
    an author's opinion is not evidence however well written."""
    from app.services.bias_card import UNKNOWN, current_bias

    _report(db, symbol="GOLD", bias="BULLISH")
    b = current_bias(db, "GOLD")
    assert b["state"] == UNKNOWN
    assert b["validated"] is False
    assert "KOG" not in str(b)


def test_the_bias_card_does_not_import_the_external_module():
    import ast
    import pathlib

    tree = ast.parse(pathlib.Path("app/services/bias_card.py").read_text())
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            assert node.module != "app.services.external"


def test_the_decision_path_cannot_see_external_views():
    """Council, planner, risk and desk engines import nothing from here."""
    import ast
    import pathlib

    for name in ("autonomous.py", "risk.py", "desk.py", "backtest.py"):
        path = pathlib.Path("app/services", name)
        if not path.exists():
            continue
        tree = ast.parse(path.read_text())
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module:
                assert node.module != "app.services.external", name
            if isinstance(node, ast.Import):
                assert "app.services.external" not in {a.name for a in node.names}


def test_the_external_module_reaches_no_executor():
    import ast
    import pathlib

    banned_modules = {"requests", "httpx", "urllib", "socket", "subprocess", "os"}
    banned_calls = {"post", "put", "patch", "system", "popen", "run", "connect"}
    tree = ast.parse(pathlib.Path("app/services/external.py").read_text())
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            assert node.func.attr not in banned_calls, node.func.attr
    assert not (imported & banned_modules), imported & banned_modules


def test_no_ingest_path_is_built_yet():
    """The brief said preparation only. `store` writes rows it is handed;
    there is no fetcher, and a half-built one is the kind of thing that
    quietly becomes the design.

    ASSERTED ON THE PARSED MODULE, not on its text. The first version
    grepped for "get(" and matched `aliases.get(text, text)` — the same
    prose-grep fault this repo has caught three times now. What makes a
    fetcher is a network import and a URL, so look for those.
    """
    import ast
    import pathlib

    src = pathlib.Path("app/services/external.py").read_text()
    tree = ast.parse(src)
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
    assert not (imported & {"requests", "httpx", "urllib", "feedparser",
                            "aiohttp", "http"}), imported

    # No literal URL anywhere: a fetcher needs somewhere to fetch from.
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            assert not node.value.startswith(("http://", "https://")), node.value


# ── THE UI ─────────────────────────────────────────────────────────────

def _track(s, symbol, source):
    from app.models.trading import Candle

    now = datetime.now(timezone.utc).replace(second=0, microsecond=0)
    for i in range(3):
        s.add(Candle(symbol=symbol, tf="1h", ts=now - timedelta(hours=i + 1),
                     open=4200.0, high=4210.0, low=4190.0, close=4201.0,
                     volume=1, source=source))
    s.commit()


def test_the_desk_card_shows_the_view_and_says_it_is_not_a_signal(db, user_client):
    from app.database import SessionLocal
    from app.models.trading import Candle

    _report(db, symbol="GOLD", horizon="4H", bias="BULLISH", days_ago=2.1)
    s = SessionLocal()
    try:
        _track(s, "GOLD", "t563")
        page = user_client.get("/desk?symbol=GOLD").text
        # v5.110 — retired by decision: a stored report no longer reaches the desk at all
        assert "KOG EXTERNAL VIEW" not in page and "stated by KOG" not in page
        # the record survives on /external, in the archive, labelled retired
        arch = user_client.get("/external?symbol=GOLD").text
        assert "RETIRED from the desk and the alignment" in arch and "stated by KOG" in arch
    finally:
        s.query(Candle).filter(Candle.source == "t563").delete(
            synchronize_session=False)
        s.commit()
        s.close()


def test_the_desk_card_says_no_coverage_rather_than_nothing(db, user_client):
    from app.database import SessionLocal
    from app.models.trading import Candle

    s = SessionLocal()
    try:
        _track(s, "BTC", "t563b")
        page = user_client.get("/desk?symbol=BTC").text
        assert "KOG — NO COVERAGE" not in page and "KOG EXTERNAL VIEW" not in page, "v5.110: no card, not even an empty one"
    finally:
        s.query(Candle).filter(Candle.source == "t563b").delete(
            synchronize_session=False)
        s.commit()
        s.close()


def test_the_external_page_renders_every_variant(db, user_client):
    from app.services.external import ASSET_FILTER

    _report(db, symbol="GOLD", horizon="WEEKLY", bias="BEARISH", days_ago=12)
    assert user_client.get("/external").status_code == 200
    for sym in ASSET_FILTER[:6] + ["USDJPY", "NOTASYMBOL"]:
        assert user_client.get(f"/external?symbol={sym}").status_code == 200

    page = user_client.get("/external?symbol=GOLD").text
    assert "STRUCTURAL" in page
    assert "STALE FOR INTRADAY is not EXPIRED" in page
    assert "Author's levels" in page


def test_the_external_page_contains_no_executable_instruction(db, user_client):
    _report(db, symbol="GOLD", bias="BULLISH")
    page = user_client.get("/external?symbol=GOLD").text
    for forbidden in (">BUY<", ">SELL<", "Entry:", "SL:", "TP:", "lot size"):
        assert forbidden not in page, forbidden
    assert "NOT A SIGNAL" in page


def test_an_expired_report_is_listed_on_the_page_not_dropped(db, user_client):
    _report(db, symbol="GOLD", horizon="SCALP", days_ago=5)
    page = user_client.get("/external?symbol=GOLD").text
    assert "EXPIRED" in page
    assert "never shown on the Trade Desk" in page or "never on the Trade Desk" in page
