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
