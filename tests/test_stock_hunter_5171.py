"""v5.171 — STOCK HUNTER: the universe audit (Shyam's five tasks of
2026-10-20 night). A duplicate bar written by another process is a
no-op, never a fault; the fund filter names its evidence and no longer
refuses a company for its issuer-like name; warrants, units, rights,
preferreds and notes are recognised as what they are; the window has no
tolerance again; the feed is classified by what the plan refuses, and
the strip never says "consolidated tape" without DELAYED beside it.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from tests.test_stock_hunter_5162 import _db, _now, _settings


def test_a_bar_another_writer_inserted_first_is_skipped_not_a_fault(client):
    """The box fault of 5.170: `uq_sh_bar` on BRZE 5m — the service's
    backfill and a verification scan wrote the same bar; the cycle died
    INCOMPLETE. Here a second session plays the other process."""
    from stockhunter.bars import load_bars, upsert_bars
    from stockhunter.models import ShBar
    from stockhunter.provider.base import Bar

    ts = _now(0, hour_et=10, minute=0)
    other = _db()
    other.add(ShBar(symbol="RACE", tf="5m", ts=ts, open=10, high=11, low=9, close=10.5, volume=100, session_tier="REGULAR",
                    source="other-process"))
    other.commit()
    db = _db()
    bars = [Bar("RACE", "5m", ts, 10, 11, 9, 10.4, 200, None, None),                       # already there
            Bar("RACE", "5m", ts + timedelta(minutes=5), 10.5, 11, 10, 10.8, 300, None, None),  # new
            Bar("RACE", "5m", ts + timedelta(minutes=5), 10.5, 11, 10, 10.8, 300, None, None)]  # a duplicate in the batch
    # simulate the race: the pre-check does not see the other writer's row, the database does
    orig = db.query
    inserted, problems = upsert_bars(db, bars, "synthetic")
    db.commit()
    assert problems == [] and inserted == 1
    rows = load_bars(db, "RACE", "5m", ts, ts + timedelta(minutes=10))
    assert [r.close for r in rows] == [10.5, 10.8]          # the first writer's bar stands, never updated
    assert rows[0].source == "other-process"
    # and the exact race: a row that appears AFTER the pre-check, before the insert
    ts2 = ts + timedelta(minutes=10)
    real_query = db.query

    def query_then_sneak(*a, **k):
        q = real_query(*a, **k)
        if not getattr(db, "_snuck", False):
            db._snuck = True
            other.add(ShBar(symbol="RACE", tf="5m", ts=ts2, open=1, high=2, low=1, close=1.5, volume=5, session_tier="REGULAR",
                            source="other-process"))
            other.commit()
        return q
    db.query = query_then_sneak
    inserted, problems = upsert_bars(db, [Bar("RACE", "5m", ts2, 1, 2, 1, 1.7, 9, None, None)], "synthetic")
    db.query = real_query
    db.commit()
    assert inserted == 0 and problems == []
    assert load_bars(db, "RACE", "5m", ts2, ts2)[0].close == 1.5
    other.close()
    db.close()


def test_the_name_classifier_keeps_companies_and_names_the_evidence():
    from stockhunter.provider.alpaca import classify_name

    cs = ["NVIDIA Corporation Common Stock", "Invesco Ltd Common Stock", "WisdomTree, Inc. Common Stock",
          "Ark Restaurants Corp. Common Stock", "Unit Corporation Common Stock", "Preferred Bank Common Stock",
          "Build-A-Bear Workshop Inc Common Stock", "Energy Transfer LP Common Units", "Alphabet Inc. Class C Capital Stock",
          "Taiwan Semiconductor Manufacturing Company Ltd. American Depositary Shares", "Berkshire Hathaway Inc. Class B"]
    for name in cs:
        assert classify_name("X", name) == ("CS", ""), name
    funds = {"ARK Innovation ETF": "ETF", "SPDR S&P 500 ETF Trust": "ETF", "Invesco QQQ Trust, Series 1": "Trust, Series",
             "Nuveen Municipal Credit Income Fund": "Fund", "Grayscale Ethereum Mini Trust ETF": "Ethereum Mini Trust",
             "iShares Bitcoin Trust ETF": "Bitcoin Trust", "Grayscale Bitcoin Mini Trust": "Bitcoin Mini Trust",
             "Direxion Daily Semiconductor Bull 3X Shares": "Direxion", "ProShares UltraPro QQQ": "ProShares",
             "SPDR Gold Trust": "Gold Trust", "iShares Core S&P 500": "iShares"}
    for name, word in funds.items():
        kind, note = classify_name("Y", name)
        assert kind == "ETF?" and word.lower() in note.lower(), (name, kind, note)
    assert classify_name("ABCD.WS", "ABCD Acquisition Corp Warrants")[0] == "WARRANT?"
    assert classify_name("ABCDW", "ABCD Corp Warrant to purchase one share of Common Stock")[0] == "WARRANT?"
    assert classify_name("ABCD.U", "ABCD Acquisition Corp Units")[0] == "UNIT?"
    assert classify_name("ABCDU", "ABCD Acquisition Corp Unit, each consisting of one share and one-half Warrant")[0] == "WARRANT?"
    assert classify_name("ABCDR", "ABCD Corp Rights")[0] == "RIGHT?"
    assert classify_name("BAC.PRB", "Bank of America Corp Depositary Shares each representing 1/1000th interest in a share of Preferred Stock")[0] == "PFD?"
    assert classify_name("XYZ", "XYZ Capital Inc 7.5% Notes due 2029")[0] == "NOTE?"
    assert classify_name("PBT", "Permian Basin Royalty Trust")[0] == "TRUST?"
    assert classify_name("NEW.U", "Something New")[0] == "UNIT?"          # symbol suffix, when the name says nothing


def test_the_window_has_no_tolerance_and_reasons_carry_numbers(client):
    from stockhunter.config import load_universe_rule
    from stockhunter.models import ShUniverse
    from stockhunter.provider.base import TickerRef
    from stockhunter.provider.synthetic import SyntheticProvider
    from stockhunter.universe import _money, build_universe

    rule = load_universe_rule()
    assert int(rule["min_bars_in_window"]) == int(rule["min_days"]) == 20
    assert _money(18_300) == "$18.3K" and _money(20_000_000) == "$20.0M" and _money(2.5e9) == "$2.50B"
    db = _db()
    d = _now(15).date()      # a day no other test builds: the builder returns an existing same-provider list as-is
    p = SyntheticProvider(now=_now(15))
    real_tickers = p.tickers
    p.tickers = lambda: real_tickers() + [TickerRef("FAKEW", "Fake Corp Warrants", "WARRANT?", "XNYS", True, "name says 'Warrants'"),
                                          TickerRef("FAKEF", "Fake Fund", "ETF?", "XNYS", True, "name says 'Fund'")]
    build_universe(db, p, d, rule)
    uni = {u.symbol: u for u in db.query(ShUniverse).filter_by(session_date=d).all()}
    assert uni["FAKEW"].admitted is False and "WARRANT? (name says 'Warrants')" in uni["FAKEW"].reason
    assert uni["FAKEF"].admitted is False and "name says 'Fund'" in uni["FAKEF"].reason
    assert uni["THINN"].admitted is False and "$" in uni["THINN"].reason and "($20.0M)" in uni["THINN"].reason
    db.close()


def test_the_entitlement_probe_classifies_from_the_refusal():
    import httpx

    from stockhunter.provider.alpaca import AlpacaProvider

    def refusing(req: httpx.Request) -> httpx.Response:
        q = dict(req.url.params)
        end = datetime.fromisoformat(q["end"].replace("Z", "+00:00"))
        if end > datetime.now(timezone.utc) - timedelta(minutes=15):
            return httpx.Response(403, json={"message": "subscription does not permit querying recent SIP data"})
        return httpx.Response(200, json={"bars": {"SPY": []}, "next_page_token": None})

    p = AlpacaProvider("k", "s", client=httpx.Client(transport=httpx.MockTransport(refusing)), sleep=lambda s_: None)
    out = p.entitlement_probe()
    assert out["http_status"] == 403 and out["classification"].startswith("DELAYED ≥15 min")
    assert "not real time" in p.feed_note and "DELAYED" in p.feed_note

    def serving(req: httpx.Request) -> httpx.Response:
        t = (datetime.now(timezone.utc) - timedelta(minutes=3)).strftime("%Y-%m-%dT%H:%M:00Z")
        return httpx.Response(200, json={"bars": {"SPY": [{"t": t, "o": 1, "h": 1, "l": 1, "c": 1, "v": 1}]}, "next_page_token": None})

    q = AlpacaProvider("k", "s", feed="iex", client=httpx.Client(transport=httpx.MockTransport(serving)), sleep=lambda s_: None)
    assert q.entitlement_probe()["classification"].startswith("REAL-TIME IEX-only")

    def nothing(req: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"bars": {}, "next_page_token": None})

    r = AlpacaProvider("k", "s", client=httpx.Client(transport=httpx.MockTransport(nothing)), sleep=lambda s_: None)
    assert r.entitlement_probe()["classification"].startswith("UNPROVEN")


def test_the_strip_says_delayed_and_the_run_records_its_feed(user_client, client):
    from stockhunter.health import service_health
    from stockhunter.models import ShScanRun
    from stockhunter.provider.synthetic import SyntheticProvider
    from stockhunter.scanner import run_scan

    db = _db()
    now = _now(14)          # a day no other test scans: deterministic signal ids must not be shared across files
    # never alert-eligible: a later test's day must not inherit this run's signals as alerts
    run = run_scan(db, SyntheticProvider(now=now), now, _settings(alert_on_synthetic=False))
    assert "feed" in run.provider and "feed_note" in run.provider      # the row says what it read, even when None
    r = db.query(ShScanRun).filter_by(run_id=run.run_id).one()
    r.provider = {**r.provider, "name": "alpaca", "feed": "sip",
                  "feed_note": "consolidated SIP tape, DELAYED — the Basic plan withholds the last 15 min; not real time"}
    db.commit()
    h = service_health(db, now + timedelta(minutes=1), _settings())
    assert h["provider"]["feed"] == "sip" and "DELAYED" in h["provider"]["feed_note"]
    page = user_client.get("/stocks").text
    assert "DELAYED ≥ 15 min" in page and "feed=sip" in page and "not real time" in page
    assert "consolidated tape</span>" not in page
    db.close()


def test_verify_stages_name_the_empty_stage():
    from scripts.stock_hunter_verify import FAIL, PASS, UNK, stages

    assert stages("COMPLETE", {"universe": 0})[0] == FAIL and "universe" in stages("COMPLETE", {"universe": 0})[1]
    v, line = stages("COMPLETE", {"universe": 1771, "snapshot": 1773, "coarse_pass": 0, "survivors": 0, "evaluated": 0})
    assert v == UNK and "coarse filter" in line
    v, line = stages("COMPLETE", {"universe": 1771, "snapshot": 1773, "coarse_pass": 90, "survivors": 90, "evaluated": 90,
                                  "qualified": 2, "rejected_by": {"history": 3}})
    assert v == PASS and "evaluated=90" in line and "'history': 3" in line
    assert stages("INCOMPLETE", {})[0] == FAIL


def test_the_catalyst_probe_measures_and_never_infers_earnings():
    """docs/STOCK_HUNTER_CATALYSTS_AUDIT.md §6 — two read-only GETs; earnings is UNAVAILABLE in words."""
    import httpx

    from stockhunter.provider.alpaca import AlpacaProvider

    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/v1beta1/news":
            assert req.url.params["symbols"] == "SPY,AAPL"
            return httpx.Response(200, json={"news": [{"id": 1, "headline": "h", "summary": "s", "source": "benzinga", "url": "u",
                                                        "symbols": ["AAPL"], "created_at": "2026-10-20T14:02:00Z",
                                                        "updated_at": "2026-10-20T14:02:00Z", "author": "a"}],
                                             "next_page_token": None})
        if req.url.path == "/v1/corporate-actions":
            return httpx.Response(403, json={"message": "forbidden"})
        return httpx.Response(404)

    p = AlpacaProvider("k", "s", client=httpx.Client(transport=httpx.MockTransport(handler)), sleep=lambda s_: None)
    out = p.catalyst_probe()
    assert out["news"]["articles"] == 1 and out["news"]["sources"] == ["benzinga"] and "created_at" in out["news"]["fields"]
    assert out["news"]["verdict"].startswith("AVAILABLE")
    assert out["corporate_actions"]["http_status"] == 403 and out["corporate_actions"]["verdict"].startswith("NOT on this plan")
    assert out["earnings"].startswith("EARNINGS DATA UNAVAILABLE")
