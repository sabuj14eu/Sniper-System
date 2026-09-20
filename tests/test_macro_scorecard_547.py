"""v5.47 — the macro scorecard: stored USD releases, latest vs previous vs
expected, a FIXED disclosed direction rule, UNKNOWN when not released.
Display and read-only feed; nothing gates on it.
"""
from datetime import datetime, timedelta, timezone

H = {"X-Brain-Secret": "test-brain-secret"}


def test_direction_rule_is_fixed_and_unknown_when_unreleased():
    from app.services.macro_scorecard import BEARISH, BULLISH, NEUTRAL, UNKNOWN, direction, parse_number

    assert parse_number("1.2%") == 1.2 and parse_number("162K") == 162 and parse_number("-88.58B") == -88.58
    assert parse_number("") is None and parse_number(None) is None
    assert direction("1.2%", "0.2%", True) == BULLISH          # retail sales up
    assert direction("4.1%", "4.2%", False) == BULLISH         # unemployment down
    assert direction("47.8", "54.4", True) == BEARISH          # sentiment down
    assert direction("0.3%", "0.3%", True) == NEUTRAL
    assert direction(None, "0.3%", True) == UNKNOWN


def test_board_groups_the_newest_release_per_indicator_and_counts_the_verdict(client):
    from app.database import SessionLocal
    from app.services.macro_scorecard import BEARISH, BULLISH, UNKNOWN, board

    now = datetime.now(timezone.utc)
    ev = lambda title, dt, actual, prev, exp: {                       # noqa: E731
        "title": title, "impact": "high", "currency": "USD", "affected_symbols": ["NSMACRO"],
        "event_time": (now - timedelta(days=dt)).isoformat(), "actual": actual, "previous": prev, "forecast": exp}
    r = client.post("/webhooks/brain/news", headers=H, json={"events": [
        ev("Retail Sales m/m MS547", 3, "1.2%", "0.2%", "0.5%"),
        ev("Retail Sales m/m MS547 older", 33, "0.2%", "0.1%", "0.1%"),   # older release, must lose
        ev("Unemployment Rate MS547", 10, "4.1%", "4.2%", "4.2%"),
        ev("Non-Farm Employment Change MS547", 10, "162K", "57K", "75K"),
        ev("Average Hourly Earnings m/m MS547", 10, "0.3%", "0.3%", "0.3%"),
        ev("ISM Manufacturing PMI MS547", 12, "", "53.3", "53.0"),      # not released
    ]})
    assert r.status_code == 200
    db = SessionLocal()
    try:
        b = board(db, now=now)
        cats = {c["name"]: c for c in b["categories"]}
        cons = cats["Health of the consumer"]
        rs = next(x for x in cons["rows"] if x["label"] == "Retail Sales MoM")
        assert rs["actual"] == "1.2%" and rs["vs_previous"] == BULLISH and rs["vs_expected"] == BULLISH
        lab = cats["Labor market"]
        assert lab["verdict"] == BULLISH and lab["bullish"] == 2 and lab["bearish"] == 0 and lab["n"] == 2
        ism = next(x for x in cats["Manufacturing & services"]["rows"] if x["label"] == "ISM Manufacturing")
        assert ism["released"] is False and ism["vs_previous"] == UNKNOWN
        assert "gates nothing" in b["authority"] and b["calendar"]["rows_total"] > 0
    finally:
        db.close()


def test_page_and_feed_render_with_provenance(client, user_client):
    page = user_client.get("/desk/macro")
    assert page.status_code == 200
    assert "source → timestamp → freshness" in page.text and "Health of the consumer" in page.text
    assert "do not consult this page" in page.text
    assert client.get("/api/v1/macro/scorecard").status_code == 401
    r = client.get("/api/v1/macro/scorecard", headers=H)
    assert r.status_code == 200 and [c["name"] for c in r.json()["categories"]][0] == "Health of the consumer"


# ── v5.51 — THE FORECAST ROW ────────────────────────────────────────────
# Shyam's board read "Coverage 0% — 0 released · 27 no figure" while every
# one of those 27 rows carried a `previous` and an `expected`. A board that
# holds 27 forecasts and prints nothing is not being careful, it is being
# silent about something it knows. So the forward direction is computed
# from `expected` vs `previous` — which needs no `actual` at all — and is
# kept in its own fields, because the day the actuals start arriving the
# two must not be readable as one number.


# Every board below is anchored well in the past so that rows posted by the
# other tests in this file — which land near the real "now" and in these very
# categories — fall outside the window. A shared database makes a category
# total a cross-test number otherwise, and the pollution reads as a bug in
# the thing under test.
# LOOKBACK_DAYS is 45, so anchors 200 days apart cannot see each other's rows.
FAR = timedelta(days=400)
FARTHER = timedelta(days=600)
FARTHEST = timedelta(days=800)


def test_forecast_direction_is_computed_without_any_actual(client):
    from app.database import SessionLocal
    from app.services.macro_scorecard import BEARISH, BULLISH, UNKNOWN, board

    now = datetime.now(timezone.utc) - FAR
    ev = lambda title, dt, prev, exp: {                               # noqa: E731
        "title": title, "impact": "high", "currency": "USD", "affected_symbols": ["NSMACRO"],
        "event_time": (now - timedelta(days=dt)).isoformat(),
        "actual": "", "previous": prev, "forecast": exp}
    # Exactly Shyam's box: every row NO_FIGURE, every row carrying a forecast.
    r = client.post("/webhooks/brain/news", headers=H, json={"events": [
        ev("Unemployment Rate MS551", 2, "4.2%", "4.1%"),         # down -> USD bullish
        ev("Non-Farm Employment Change MS551", 2, "57K", "162K"),  # up   -> USD bullish
        ev("Retail Sales m/m MS551", 2, "0.2%", "-0.2%"),          # down -> USD bearish
    ]})
    assert r.status_code == 200
    db = SessionLocal()
    try:
        cats = {c["name"]: c for c in board(db, now=now)["categories"]}
        lab = cats["Labor market"]
        rows = {x["label"]: x for x in lab["rows"]}

        # Nothing was released, so the RESULT columns stay UNKNOWN...
        assert rows["Unemployment Rate"]["actual"] in (None, "")
        assert rows["Unemployment Rate"]["vs_previous"] == UNKNOWN
        assert lab["verdict"] == UNKNOWN and lab["n"] == 0

        # ...and the FORECAST column still says something true.
        assert rows["Unemployment Rate"]["expected_implies"] == BULLISH
        assert rows["Non-Farm Payrolls"]["expected_implies"] == BULLISH
        assert lab["forecast"] == BULLISH and lab["forecast_n"] == 2
        assert lab["forecast_bullish"] == 2 and lab["forecast_bearish"] == 0

        cons = {x["label"]: x for x in cats["Health of the consumer"]["rows"]}
        assert cons["Retail Sales MoM"]["expected_implies"] == BEARISH
    finally:
        db.close()


def test_a_row_with_no_expected_forecasts_nothing(client):
    from app.database import SessionLocal
    from app.services.macro_scorecard import UNKNOWN, board

    now = datetime.now(timezone.utc) - FARTHER
    r = client.post("/webhooks/brain/news", headers=H, json={"events": [{
        "title": "ISM Manufacturing PMI MS551B", "impact": "high", "currency": "USD",
        "affected_symbols": ["NSMACRO"],
        "event_time": (now - timedelta(days=1)).isoformat(),
        "actual": "", "previous": "53.3", "forecast": ""}]})
    assert r.status_code == 200
    db = SessionLocal()
    try:
        cats = {c["name"]: c for c in board(db, now=now)["categories"]}
        ism = next(x for x in cats["Manufacturing & services"]["rows"]
                   if x["label"] == "ISM Manufacturing")
        # An absent forecast is UNKNOWN, never a direction and never NEUTRAL:
        # "no consensus published" and "consensus equals previous" are
        # different facts and must not print the same word.
        assert ism["expected_implies"] == UNKNOWN
    finally:
        db.close()


def test_the_forecast_never_leaks_into_the_results_verdict(client):
    """The two verdicts answer different questions and share no field."""
    from app.database import SessionLocal
    from app.services.macro_scorecard import BEARISH, BULLISH, board

    now = datetime.now(timezone.utc) - FARTHEST
    # A released BEARISH figure, and a forecast pointing the other way.
    r = client.post("/webhooks/brain/news", headers=H, json={"events": [
        {"title": "Unemployment Rate MS551C", "impact": "high", "currency": "USD",
         "affected_symbols": ["NSMACRO"],
         "event_time": (now - timedelta(days=4)).isoformat(),
         "actual": "4.4%", "previous": "4.2%", "forecast": "4.0%"}]})
    assert r.status_code == 200
    db = SessionLocal()
    try:
        lab = next(c for c in board(db, now=now)["categories"] if c["name"] == "Labor market")
        row = next(x for x in lab["rows"] if x["label"] == "Unemployment Rate")
        assert row["vs_previous"] == BEARISH        # it rose: USD bearish
        assert row["expected_implies"] == BULLISH   # it was forecast to fall
        assert lab["verdict"] == BEARISH            # the verdict reads the RESULT
        assert lab["forecast"] == BULLISH           # the forecast reads the FORECAST
        assert lab["n"] == 1 and lab["forecast_n"] == 1
    finally:
        db.close()


def test_forecast_row_spans_the_table_exactly(user_client):
    """The forecast verdict must land under its own column.

    A summary row is positioned by arithmetic nobody re-checks, so the
    first version put the verdict under `vs expected` and shipped looking
    plausible. Count the header cells and count what the summary row
    occupies; they have to agree.
    """
    import re
    page = user_client.get("/macro")
    assert page.status_code == 200
    assert "If the forecasts hold" in page.text

    head = next(h for h in re.findall(r"<thead.*?</thead>", page.text, re.S)
                if "indicator" in h and "vs expected" in h)
    n_cols = len(re.findall(r"<th[\s>]", head))

    row = re.search(r'<tr[^>]*>\s*<td[^>]*colspan="(\d+)"[^>]*>\s*🔮.*?</tr>',
                    page.text, re.S).group(0)
    span = int(re.search(r'colspan="(\d+)"', row).group(1))
    occupied = span + len(re.findall(r"<td[\s>]", row)) - 1
    assert occupied == n_cols, f"forecast row occupies {occupied} of {n_cols} columns"
