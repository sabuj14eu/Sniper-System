"""v5.272 — the Inflation board Shyam pasted on 2026-12-10 ("do you believe this"):

    CPI Core   10 Nov 13:30   0.296256%   0.3%   0.2%   USD Bearish   USD Bullish   RELEASED FRED:CPILFESL
    CPI YoY    10 Dec 13:30   ·           3.7%   3.7%   UNKNOWN       UNKNOWN       NO_FIGURE NO ACTUAL
    Verdict: USD Bearish · 0↑ 5↓ of n=5 validated

Three faults, each pinned here:

1. A figure computed from the official index (0.296256 %) was compared, digit for digit, with the
   calendar's published one-decimal figure (0.3 %). The release PRINTED 0.3 %; "0.296 < 0.3" is
   arithmetic about rounding, not about inflation. The comparison is made at the calendar's own
   precision; the computed figure stays on the row, untouched, for every reader that calculates.
2. On the day of the December CPI the m/m rows still showed the November release as "latest" and
   voted with it: the newest release had no figure yet, so the scan fell back one month and said
   nothing. A superseded release is shown, named as superseded, and does not vote.
3. The Evidence Board's preview gave an UPCOMING release the consensus and previous of the release
   BEFORE it (the row's own), because the scorecard row carried only one pair.
"""
from datetime import date, datetime, timedelta, timezone

from app.database import SessionLocal
from app.models.user import utcnow

UTC = timezone.utc
H = {"X-Brain-Secret": "test-brain-secret"}

# Anchored years away from every other test's rows (the board window is −45 d … +9 d of `now`).
NOW = datetime(2031, 12, 10, 15, 0, tzinfo=UTC)
NOV_RELEASE = datetime(2031, 11, 10, 13, 30, tzinfo=UTC)
DEC_RELEASE = datetime(2031, 12, 10, 13, 30, tzinfo=UTC)
PPI_NOV = datetime(2031, 11, 13, 13, 30, tzinfo=UTC)
PPI_DEC = datetime(2031, 12, 15, 13, 30, tzinfo=UTC)      # ahead of NOW: scheduled


def _ev(title, when, prev, exp):
    return {"title": title, "impact": "high", "currency": "USD", "affected_symbols": ["NSMACRO"],
            "event_time": when.isoformat(), "actual": "", "previous": prev, "forecast": exp}


def _index(db, series, upto: date, last_pct: float, start=date(2030, 1, 1)):
    """A monthly index from `start` to `upto` growing 0.25 % a month, whose LAST step is `last_pct` %."""
    from app.models.trading import MacroObservation

    db.query(MacroObservation).filter_by(series=series).delete()
    months, d = [], start
    while d <= upto:
        months.append(d)
        d = (d.replace(day=28) + timedelta(days=4)).replace(day=1)
    v = 300.0
    for i, m in enumerate(months):
        if i:
            v *= 1 + (last_pct if m == upto else 0.25) / 100.0
        db.add(MacroObservation(series=series, period=m, value=v, source="FRED",
                                first_seen_at=utcnow(), last_seen_at=utcnow()))
    db.commit()


def _extend(db, series, period: date, pct: float):
    from app.models.trading import MacroObservation

    last = (db.query(MacroObservation).filter_by(series=series)
            .order_by(MacroObservation.period.desc()).first())
    db.add(MacroObservation(series=series, period=period, value=last.value * (1 + pct / 100.0), source="FRED",
                            first_seen_at=utcnow(), last_seen_at=utcnow()))
    db.commit()


def _inflation(db, now=NOW):
    from app.services.macro_scorecard import board

    cat = next(c for c in board(db, now=now)["categories"] if c["name"] == "Inflation")
    return cat, {r["label"]: r for r in cat["rows"]}


def test_published_precision_is_the_calendars_own():
    from app.services.macro_scorecard import published_text

    assert published_text(0.296256, "%", ["0.3%", "0.2%"]) == "0.3%"
    assert published_text(0.350285, "%", ["0.6%", "0.3%"]) == "0.4%"
    assert published_text(0.25, "%", ["0.3%"]) == "0.3%"                  # a half goes up, as the release prints it
    assert published_text(0.2499, "%", ["0.3%"]) == "0.2%"
    assert published_text(0.35000000000000003, "%", ["0.3%"]) == "0.4%"   # float noise is not a digit
    assert published_text(-0.04, "%", ["0.1%"]) == "0.0%"                 # never "-0.0"
    assert published_text(161.7, "K", ["57K", "75K"]) == "162K"
    assert published_text(1.3071, "M", ["1.31M", "1.3M"]) == "1.31M"      # the finer of the two references
    assert published_text(-88.58, "B", ["-88.6B"]) == "-88.6B"
    assert published_text(0.296256, "%", [None, ""]) is None              # no reference: no precision is invented


def test_the_pasted_board_at_published_precision_and_who_may_vote(client):
    from app.services import macro_sources as src
    from app.services.macro_scorecard import BEARISH, BULLISH, NEUTRAL, RELEASED, RULE

    r = client.post("/webhooks/brain/news", headers=H, json={"events": [
        _ev("Core CPI m/m", NOV_RELEASE, "0.3%", "0.2%"),
        _ev("CPI m/m", NOV_RELEASE, "0.6%", "0.3%"),
        _ev("Core PPI m/m", PPI_NOV, "0.7%", "0.3%"),
        _ev("PPI m/m", PPI_NOV, "1.3%", "0.4%"),
        _ev("PPI m/m", PPI_DEC, "0.3%", "0.2%"),                           # the NEXT release, scheduled
        _ev("Core CPI m/m", DEC_RELEASE, "0.3%", "0.3%"),                  # printed 90 min ago; FRED not there yet
        _ev("CPI m/m", DEC_RELEASE, "0.4%", "0.3%"),
    ]})
    assert r.status_code == 200
    db = SessionLocal()
    try:
        october = date(2031, 10, 1)
        _index(db, src.SERIES["CPI Core"]["fred"], october, 0.296256)
        _index(db, src.SERIES["CPI"]["fred"], october, 0.350285)
        _index(db, src.SERIES["PPI Core"]["fred"], october, 0.326442)
        _index(db, src.SERIES["PPI"]["fred"], october, 0.347529)
        cat, rows = _inflation(db)
        assert RULE == "macro-scorecard-v6"     # v5.273: the payrolls matcher and the ahead count

        # 1 — published precision decides the direction; the computed figure is kept as it was
        core = rows["CPI Core"]
        assert core["state"] == RELEASED and core["actual"].startswith("0.29625")
        assert core["actual_published"] == "0.3%"
        assert core["vs_previous"] == NEUTRAL                              # 0.3 vs 0.3 — it was "USD Bearish"
        assert core["vs_expected"] == BULLISH                              # 0.3 vs 0.2
        ppi_core = rows["PPI Core"]
        assert ppi_core["actual_published"] == "0.3%"
        assert ppi_core["vs_previous"] == BEARISH and ppi_core["vs_expected"] == NEUTRAL   # was "USD Bullish"

        # 2 — the November CPI rows are superseded by a December release with no figure: shown, named, no vote
        for label in ("CPI Core", "CPI"):
            row = rows[label]
            assert row["period"] == NOV_RELEASE and row["superseded"] is True
            assert row["newer_release_at"] == DEC_RELEASE
            assert "FRED:" in row["newer_release_why"] and "2031-11" in row["newer_release_why"]
        assert rows["PPI"]["superseded"] is False and rows["PPI Core"]["superseded"] is False
        assert (cat["n"], cat["bullish"], cat["bearish"]) == (2, 0, 2)     # PPI and PPI Core only — it was n=4
        assert cat["superseded"] == 2

        # 3 — the upcoming release carries ITS OWN consensus and previous
        ppi = rows["PPI"]
        assert ppi["next_at"] == PPI_DEC
        assert (ppi["expected"], ppi["previous"]) == ("0.4%", "1.3%")      # the printed release, unchanged
        assert (ppi["next_expected"], ppi["next_previous"]) == ("0.2%", "0.3%")
        assert ppi["next_implies"] == BEARISH

        # the official series arrives: the December release is the row, and it votes
        november = date(2031, 11, 1)
        _extend(db, src.SERIES["CPI Core"]["fred"], november, 0.21)
        _extend(db, src.SERIES["CPI"]["fred"], november, 0.31)
        cat, rows = _inflation(db)
        core = rows["CPI Core"]
        assert core["period"] == DEC_RELEASE and core["superseded"] is False and core["newer_release_at"] is None
        assert core["actual_published"] == "0.2%" and core["vs_previous"] == BEARISH and core["vs_expected"] == BEARISH
        assert rows["CPI"]["actual_published"] == "0.3%" and rows["CPI"]["vs_expected"] == NEUTRAL
        assert cat["n"] == 4 and cat["superseded"] == 0
    finally:
        db.close()


def test_a_feed_actual_is_never_rounded_and_never_superseded_by_a_future_row(client):
    """The feed's own actual is already what was published; a release that is only SCHEDULED supersedes nothing."""
    from app.services.macro_scorecard import BULLISH, board

    now = datetime(2033, 3, 20, 15, 0, tzinfo=UTC)
    r = client.post("/webhooks/brain/news", headers=H, json={"events": [
        {**_ev("Unemployment Rate", now - timedelta(days=14), "4.2%", "4.2%"), "actual": "4.15%"},
        _ev("Unemployment Rate", now + timedelta(days=5), "4.1%", "4.0%"),
    ]})
    assert r.status_code == 200
    db = SessionLocal()
    try:
        lab = next(c for c in board(db, now=now)["categories"] if c["name"] == "Labor market")
        row = next(x for x in lab["rows"] if x["label"] == "Unemployment Rate")
        assert row["actual"] == "4.15%" and row["actual_published"] == "4.15%"
        assert row["superseded"] is False and row["vs_previous"] == BULLISH and lab["n"] == 1
        assert (row["next_expected"], row["next_previous"]) == ("4.0%", "4.1%")
    finally:
        db.close()


def test_the_evidence_board_previews_the_upcoming_release_with_its_own_numbers_and_lists_the_superseded():
    from app.services.evidence_board import unknowns, upcoming

    now = datetime(2031, 12, 10, 15, 0, tzinfo=UTC)
    db = SessionLocal()
    try:
        sc = {"categories": [{"name": "Inflation", "rows": [
            {"label": "PPI", "next_at": PPI_DEC, "expected": "0.4%", "previous": "1.3%", "expected_implies": "USD Bearish",
             "next_expected": "0.2%", "next_previous": "0.3%", "next_implies": "USD Bearish",
             "released": True, "validated": True, "superseded": False, "state": "RELEASED"},
            {"label": "CPI", "next_at": None, "released": True, "validated": True, "superseded": True, "state": "RELEASED",
             "newer_release_at": DEC_RELEASE, "newer_release_why": "FRED:CPIAUCSL newest 2031-10-01 is before this release's period 2031-11-30 (source lag)"},
        ]}]}
        up = upcoming(db, sc, now)
        assert len(up) == 1 and (up[0]["consensus"], up[0]["previous"]) == ("0.2%", "0.3%")
        un = unknowns(sc, {}, {"counts": {"events": 0}}, up)
        cpi = next(u for u in un if u["what"].startswith("CPI:"))
        assert "10 Dec 13:30" in cpi["what"] and "no figure" in cpi["what"] and "FRED:CPIAUCSL" in cpi["what"]
    finally:
        db.close()


def test_the_page_says_superseded_and_shows_the_published_figure(client, user_client):
    """Rendered, not grepped: the row a reader sees on the day the next release has no figure yet."""
    from app.services import macro_sources as src
    from app.services.macro_scorecard import board
    from app.templating import templates

    now = datetime(2035, 12, 10, 15, 0, tzinfo=UTC)
    client.post("/webhooks/brain/news", headers=H, json={"events": [
        _ev("Core PCE Price Index m/m", now - timedelta(days=30), "0.3%", "0.3%"),
        _ev("Core PCE Price Index m/m", now - timedelta(hours=2), "0.3%", "0.2%"),
    ]})
    db = SessionLocal()
    try:
        _index(db, src.SERIES["Core PCE"]["fred"], date(2035, 10, 1), 0.292525, start=date(2034, 1, 1))
        b = board(db, now=now)
        html = templates.get_template("dash/_macro_scorecard.html").render(b=b)
        row = html[html.index("Core PCE"):]
        row = row[:row.index("</tr>")]
        assert ">0.3%<" in row.replace(" ", "").replace("\n", "") and "0.292525%" in row     # published shown, computed in the title
        assert "NOT THE LATEST" in row and "no figure yet" in row
        assert "USD Neutral" in row and "USD Bearish" not in row
    finally:
        db.close()


def test_macro_pull_by_hand_can_take_every_series_and_says_what_is_stored(client, capsys, monkeypatch):
    """`python -m scripts.macro_pull` took 10 of the 31 series a run; `--all` takes them all, `--only` the
    named ones, and each line ends with the newest period the STORE holds — the receiver's word."""
    import scripts.macro_pull as mp
    from app.services import macro_sources as src

    asked = []

    def fake_get(url, params):
        asked.append(params.get("id") or url)
        return 200, "observation_date,X\n2036-10-01,310.5\n2036-11-01,311.2\n"

    monkeypatch.setattr(src, "_http_get", fake_get)
    assert mp.main(["--only", "CPIAUCSL,CPILFESL"]) == 0
    out = capsys.readouterr().out
    assert sorted(asked) == ["CPIAUCSL", "CPILFESL"]
    assert "2/2 series OK" in out and "newest stored 2036-11-01" in out
    asked.clear()
    assert mp.main(["--all"]) == 0
    assert len(set(asked)) == len(src.all_fred_ids())
    db = SessionLocal()
    try:                                   # leave no 2036 rows behind for the tests that read these series
        from app.models.trading import MacroObservation

        db.query(MacroObservation).filter(MacroObservation.period >= date(2036, 1, 1)).delete()
        db.commit()
    finally:
        db.close()


# ── the Terminal's card, 10 Dec 2026: "Federal Funds Rate · Actual — (not sent by this calendar feed)" ──────
def test_the_rate_decision_gets_the_official_target_only_with_two_witnesses(client):
    """The decision's actual is the target's upper bound EFFECTIVE the day after (FRED:DFEDTARU). It is given
    only when the series holds that day AND its value on the decision day equals the calendar's `previous` —
    the second witness that both speak of the same bound. Anything less is no figure, never a guess."""
    from app.models.trading import MacroObservation
    from app.services.news_official import policy_rate_actual

    decision = datetime(2037, 12, 9, 19, 0, tzinfo=UTC)
    db = SessionLocal()

    def obs(day, v):
        db.add(MacroObservation(series="DFEDTARU", period=day, value=v, source="FRED",
                                first_seen_at=utcnow(), last_seen_at=utcnow()))
        db.commit()

    try:
        db.query(MacroObservation).filter(MacroObservation.series == "DFEDTARU",
                                          MacroObservation.period >= date(2037, 1, 1)).delete()
        db.commit()
        ask = lambda title="Federal Funds Rate", cur="USD", prev="4.00%": policy_rate_actual(db, title, cur, decision, prev)  # noqa: E731
        obs(date(2037, 12, 9), 4.0)
        assert ask() is None                                   # the effective day is not stored yet: no figure
        obs(date(2037, 12, 10), 4.25)
        hit = ask()
        assert hit == {"value": 4.25, "unit": "%", "source": "FRED:DFEDTARU period 2037-12-10", "period": "2037-12-10",
                       "indicator": "Fed funds target range, upper bound, effective the day after the decision"}
        assert ask(prev="3.75%") is None                       # the witnesses disagree: not the same bound
        assert ask(prev=None) is None and ask(prev="") is None
        assert ask(title="FOMC Statement") is None and ask(title="Federal Funds Rate Projection") is None
        assert ask(cur="CAD") is None
    finally:
        db.query(MacroObservation).filter(MacroObservation.series == "DFEDTARU",
                                          MacroObservation.period >= date(2037, 1, 1)).delete()
        db.commit()
        db.close()


def test_the_calendar_route_carries_it_beside_the_feeds_untouched_actual(client):
    from app.models.trading import EconomicEvent, MacroObservation

    now = utcnow().replace(microsecond=0)
    when = now - timedelta(days=2)
    db = SessionLocal()
    try:
        db.add(EconomicEvent(title="Federal Funds Rate", impact="high", currency="USD", affected_symbols=[],
                             expected="4.25%", previous="4.00%", actual=None, event_time=when))
        for day, v in ((when.date(), 4.0), (when.date() + timedelta(days=1), 4.25)):
            db.query(MacroObservation).filter_by(series="DFEDTARU", period=day).delete()
            db.add(MacroObservation(series="DFEDTARU", period=day, value=v, source="FRED",
                                    first_seen_at=utcnow(), last_seen_at=utcnow()))
        db.commit()
        body = client.get("/api/v1/news/calendar?hours_back=72&hours_ahead=1", headers=H).json()
        ev = next(e for e in body["events"] if e["title"] == "Federal Funds Rate" and e["epoch"] == int(when.timestamp()))
        assert ev["actual"] is None and ev["official_actual"]["value"] == 4.25
        assert ev["official_actual"]["source"].startswith("FRED:DFEDTARU period ")
    finally:
        db.query(EconomicEvent).filter(EconomicEvent.title == "Federal Funds Rate", EconomicEvent.event_time == when).delete()
        db.query(MacroObservation).filter(MacroObservation.series == "DFEDTARU",
                                          MacroObservation.period >= when.date()).delete()
        db.commit()
        db.close()
