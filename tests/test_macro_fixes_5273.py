"""v5.273 — two faults read in the scorecard Shyam pasted on 2026-12-10, both confirmed on the box.

1. `Non-Farm Payrolls · 08 Dec 13:30 · latest -6.0K · previous 3.6% · expected 4.5%`. Block R2 printed the
   calendar row behind it: "Revised Nonfarm Productivity q/q". The matcher took any title with "nonfarm";
   the row then compared thousands of jobs with a percentage and voted. The reaction table had the same
   matcher (12 of 32 NFP rows on the box were productivity releases), and so had the direction ledger.
2. "🔮 If the forecasts hold" counted the forecasts of releases that had ALREADY printed (Inflation read
   1↑ 4↓ on the afternoon of the CPI it was "forecasting"). The line now counts releases still ahead;
   the old keys are untouched and shown as what they are: settled.
"""
from datetime import datetime, timedelta, timezone

from app.database import SessionLocal

UTC = timezone.utc
H = {"X-Brain-Secret": "test-brain-secret"}

NOW = datetime(2036, 6, 12, 16, 0, tzinfo=UTC)          # years away from every other test's rows
NFP_AT = datetime(2036, 6, 6, 12, 30, tzinfo=UTC)
PROD_AT = datetime(2036, 6, 10, 12, 30, tzinfo=UTC)


def _ev(title, when, prev, exp, actual=""):
    return {"title": title, "impact": "high", "currency": "USD", "affected_symbols": ["GOLD"],
            "event_time": when.isoformat(), "actual": actual, "previous": prev, "forecast": exp}


def _cat(db, name, now=NOW):
    from app.services.macro_scorecard import board

    cat = next(c for c in board(db, now=now)["categories"] if c["name"] == name)
    return cat, {r["label"]: r for r in cat["rows"]}


def test_a_productivity_release_is_not_payrolls_on_the_scorecard(client):
    from app.services.macro_scorecard import CATEGORIES, RULE, _match

    labor = dict(CATEGORIES)["Labor market"]
    assert _match("Revised Nonfarm Productivity q/q", labor) is None
    assert _match("Prelim Nonfarm Productivity q/q", labor) is None
    assert _match("Non-Farm Employment Change", labor)[0] == "Non-Farm Payrolls"
    assert _match("Nonfarm Payrolls", labor)[0] == "Non-Farm Payrolls"
    assert _match("ADP Non-Farm Employment Change", labor)[0] == "ADP Employment"
    assert RULE == "macro-scorecard-v6"

    r = client.post("/webhooks/brain/news", headers=H, json={"events": [
        _ev("Non-Farm Employment Change", NFP_AT, "165K", "92K"),
        _ev("Revised Nonfarm Productivity q/q", PROD_AT, "3.6%", "4.5%")]})
    assert r.status_code == 200, r.text
    with SessionLocal() as db:
        _cat_, rows = _cat(db, "Labor market")
    nfp = rows["Non-Farm Payrolls"]
    # the row is the payrolls release, with ITS previous and forecast — never the productivity row's
    assert nfp["title"] == "Non-Farm Employment Change" and nfp["period"] == NFP_AT
    assert (nfp["previous"], nfp["expected"]) == ("165K", "92K")


def test_a_productivity_release_is_no_reaction_family_and_its_stored_rows_are_pruned(client):
    from app.models.trading import EconomicEvent, MacroReaction
    from app.services import macro_reactions as mr

    assert mr.family_of("Revised Nonfarm Productivity q/q") is None
    assert mr.family_of("Prelim Nonfarm Productivity q/q") is None
    assert mr.family_of("Non-Farm Employment Change") == "NFP" and mr.family_of("Nonfarm Payrolls") == "NFP"
    assert mr.family_of("ADP Non-Farm Employment Change") == "ADP"

    with SessionLocal() as db:
        ids = {}
        for title, at in (("Revised Nonfarm Productivity q/q", PROD_AT - timedelta(days=90)),
                          ("Non-Farm Employment Change", NFP_AT - timedelta(days=90))):
            e = EconomicEvent(title=title, impact="high", currency="USD", affected_symbols=["GOLD"],
                              expected="1", previous="1", actual="2", event_time=at)
            db.add(e)
            db.commit()
            row = MacroReaction(ruleset=mr.RULE, event_id=e.id, event_title=title, family="NFP", release_at=at,
                                asset="GOLD", tf_used="1m", base_price=4000.0, validated=True, surprise=0.1,
                                surprise_sign="HIGHER", ret_5=0.1, ret_15=0.1, ret_30=0.1, ret_60=0.1, ret_240=0.1,
                                max_up_240=0.2, max_down_240=-0.1, atr_pre_pct=0.1, spread_pre=20.0,
                                bars_in_window=250, coverage="FULL", overlap_n=0)
            db.add(row)
            db.commit()
            ids[title] = row.id
        assert mr.prune_non_releases(db) >= 1
        left = {r.id for r in db.query(MacroReaction).filter(MacroReaction.id.in_(ids.values())).all()}
    assert left == {ids["Non-Farm Employment Change"]}


def test_the_direction_ledger_does_not_file_productivity_under_payrolls():
    from app.services.direction_evidence import family_of

    assert family_of("Revised Nonfarm Productivity q/q") == "OTHER"
    assert family_of("Non-Farm Employment Change") == "NFP" and family_of("Nonfarm Payrolls") == "NFP"


def test_if_the_forecasts_hold_counts_only_releases_still_ahead(client, user_client):
    from app.services.macro_scorecard import BEARISH, BULLISH, UNKNOWN

    past, ahead = NOW - timedelta(days=20), NOW + timedelta(days=3)
    r = client.post("/webhooks/brain/news", headers=H, json={"events": [
        _ev("Housing Starts", past, "1.22M", "1.25M", actual="1.31M"),        # printed: its forecast is settled
        _ev("Housing Starts", ahead, "1.31M", "1.20M"),                       # ahead: forecast below previous
        _ev("Building Permits", past, "1.40M", "1.38M", actual="1.30M"),      # printed, nothing ahead
        _ev("New Home Sales", ahead, "701K", "650K")]})                       # only ahead
    assert r.status_code == 200, r.text
    with SessionLocal() as db:
        cat, rows = _cat(db, "Housing market")
    # the old keys are what they were: every stored forecast, printed or not
    assert cat["forecast_n"] == 3 and cat["forecast_bullish"] == 1 and cat["forecast_bearish"] == 2
    # the new ones count the releases that have not printed
    assert (cat["ahead"], cat["ahead_n"], cat["ahead_bullish"], cat["ahead_bearish"]) == (BEARISH, 2, 0, 2)
    assert rows["Housing Starts"]["expected_implies"] == BULLISH and rows["Housing Starts"]["next_implies"] == BEARISH
    assert rows["Building Permits"]["next_implies"] == UNKNOWN

    # rendered at NOW, not grepped: the line counts what is ahead and names the rest as settled
    from app.services.macro_scorecard import board
    from app.templating import templates

    with SessionLocal() as db:
        html = templates.get_template("dash/_macro_scorecard.html").render(b=board(db, now=NOW))
        empty, _ = _cat(db, "Housing market", now=NOW + timedelta(days=5))     # both ahead rows have passed
    housing = html[html.index("Housing market"):]
    line = housing[housing.index("If the forecasts hold"):]
    line = " ".join(line[:line.index("</tr>")].split())
    assert "releases still ahead only" in line and "0↑ 2↓ n=2" in line
    assert "1↑ 2↓ n=3 — settled, not ahead" in line
    assert (empty["ahead"], empty["ahead_n"]) == (UNKNOWN, 0)
    assert user_client.get("/macro").status_code == 200
