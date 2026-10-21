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


# ── 5.173: what the first real after-hours scan with survivors taught ──

def test_every_candidate_string_fits_its_column_and_the_basis_label_is_short(client):
    """Postgres refuses a String(24) value of 38 chars; sqlite does not. The box's first
    after-hours scan with survivors died INCOMPLETE on rvol_basis (5.173). The synthetic
    market has regular-session bars only, so the after-hours metrics are built directly."""
    import inspect
    import re

    from sqlalchemy import String

    from stockhunter import families
    from stockhunter.config import load_thresholds
    from stockhunter.families import compute_metrics
    from stockhunter.models import ShCandidate, ShUniverse
    from stockhunter.provider.base import Bar, Snapshot
    from stockhunter.scanner import _row, fit_strings
    from stockhunter.models import ShScanRun

    # every literal basis label in the module fits the column
    labels = re.findall(r'rvol_basis = "([^"]+)"', inspect.getsource(families))
    assert labels and all(len(x) <= 24 for x in labels), labels
    from stockhunter.clock import ET

    now = _now(16, hour_et=17, minute=5)
    d = now.astimezone(ET).date()
    t0 = datetime(d.year, d.month, d.day, 16, 5, tzinfo=ET).astimezone(timezone.utc)
    today = [Bar("X", "5m", t0 + timedelta(minutes=5 * i), 10 + i * .01, 10.1 + i * .01, 9.9, 10.05 + i * .01, 1000, None, None)
             for i in range(10)]
    daily = [Bar("X", "1d", t0 - timedelta(days=k + 1), 10, 11, 9, 10, 5e6, None, None) for k in range(60)][::-1]
    sn = Snapshot("X", 10.1, None, 10.0, 10.2, 9.9, 10000, 10.0, 5e6)
    m = compute_metrics("X", "X " * 100, "AFTER_MARKET", daily, today, [], sn, None, load_thresholds(), now, 15, d)
    assert m.rvol_basis == "ext-hours/20d-avg-daily"
    run = ShScanRun(run_id="scan-test-5173", job="scan", started_at=now, config_version="c", rule="r", provider={})
    u = ShUniverse(session_date=d, symbol="X", name="X " * 100, exchange="XNYS", type="CS", admitted=True, reason="admitted", rule="t")
    c = _row(run, u, "BREAKOUT_RVOL", "BUY", "CANDIDATE", "failed: " + "y" * 300, "AFTER_MARKET", {}, m)
    for col in ShCandidate.__table__.columns:
        if isinstance(col.type, String) and col.type.length:
            v = getattr(c, col.name)
            assert v is None or len(v) <= col.type.length, (col.name, len(v))
    assert "name clipped to 160" in (c.evidence or {}).get("clipped", [])
    c2 = ShCandidate(run_id="x", symbol="X", family="F", direction="BUY", status="QUALIFIED", rvol_basis="x" * 38)
    assert fit_strings(c2) == ["rvol_basis clipped to 24"] and len(c2.rvol_basis) == 24


def test_the_window_fill_check_counts_every_day_and_a_forced_rebuild_replaces(client):
    """5.170 fetched only symbols lacking the LAST day's bar; a symbol stored with 19 of 20
    (the 5.169 off-by-one) was never fetched again. Now every day counts."""
    from stockhunter.bars import upsert_bars
    from stockhunter.clock import session_bounds, trading_days_back
    from stockhunter.config import load_universe_rule
    from stockhunter.models import ShUniverse
    from stockhunter.provider.base import Bar, TickerRef
    from stockhunter.universe import build_universe

    d = _now(17).date()
    days = trading_days_back(d, 20)
    requested: list[list[str]] = []

    class P:
        name = "fake-many"
        prefers_many = True
        delay_min = 15

        def tickers(self):
            return [TickerRef("ONE", "One Corp Common Stock", "CS", "XNYS", True),
                    TickerRef("TWO", "Two Corp Common Stock", "CS", "XNAS", True)]

        def aggregates_many(self, syms, tf, lo, hi):
            requested.append(list(syms))
            return {s: [Bar(s, "1d", session_bounds(x)[0], 50, 52, 49, 51, 2e6, None, None) for x in days] for s in syms}

        def aggregates(self, sym, tf, lo, hi):
            return self.aggregates_many([sym], tf, lo, hi)[sym]

    db = _db()
    # ONE already holds 19 of 20 (the first day missing); TWO holds all 20
    upsert_bars(db, [Bar("ONE", "1d", session_bounds(x)[0], 50, 52, 49, 51, 2e6, None, None) for x in days[1:]], "fake-many")
    upsert_bars(db, [Bar("TWO", "1d", session_bounds(x)[0], 50, 52, 49, 51, 2e6, None, None) for x in days], "fake-many")
    db.commit()
    rule = load_universe_rule()
    info = build_universe(db, P(), d, rule)
    assert requested and requested[0] == ["ONE"]           # TWO is complete; ONE is fetched for the whole window
    uni = {u.symbol: u for u in db.query(ShUniverse).filter_by(session_date=d).all()}
    assert uni["ONE"].n_days == 20 and uni["ONE"].admitted and uni["TWO"].admitted
    assert build_universe(db, P(), d, rule)["existing"] is True
    info = build_universe(db, P(), d, rule, force=True)
    assert info["existing"] is False and info["forced"] is True and info["admitted"] == 2
    assert db.query(ShUniverse).filter_by(session_date=d).count() == 2
    db.close()


def test_a_403_carries_the_hosts_own_sentence():
    import httpx
    import pytest

    from stockhunter.provider.alpaca import AlpacaProvider
    from stockhunter.provider.base import ProviderError

    p = AlpacaProvider("k", "s", client=httpx.Client(transport=httpx.MockTransport(
        lambda r: httpx.Response(403, json={"message": "subscription does not permit querying recent SIP data"}))),
        sleep=lambda s_: None)
    with pytest.raises(ProviderError) as exc:
        p.aggregates(["SPY"][0], "5m", datetime.now(timezone.utc) - timedelta(hours=1), datetime.now(timezone.utc))
    assert exc.value.kind == "AUTH" and "recent SIP data" in exc.value.detail and "refused (403)" in exc.value.detail


# ── 5.174: the coarse filter says why; the stage row reads it ──

def test_the_coarse_filter_counts_why_and_the_stage_row_names_the_empty_cause(client):
    from scripts.stock_hunter_verify import FAIL, PASS, UNK, stages
    from stockhunter.models import ShScanRun
    from stockhunter.provider.synthetic import SyntheticProvider
    from stockhunter.scanner import run_scan

    db = _db()
    now = _now(18)
    run = run_scan(db, SyntheticProvider(now=now), now, _settings(alert_on_synthetic=False))
    assert run.status == "COMPLETE", run.reason
    cc = run.counts["coarse"]
    assert set(cc) >= {"no_snapshot", "no_price", "no_prev_close", "no_volume", "below_both", "max_abs_pct", "max_rvol",
                       "min_abs_pct_change", "min_rvol"}
    assert run.counts["coarse_pass"] > 0 and cc["max_abs_pct"] is not None
    assert db.query(ShScanRun).filter_by(run_id=run.run_id).one().counts["coarse"]["min_rvol"] == cc["min_rvol"]
    # no symbol priced → FAIL, says so; priced but quiet → UNKNOWN with the extremes
    v, line = stages("COMPLETE", {"universe": 1761, "snapshot": 1763, "coarse_pass": 0,
                                  "coarse": {"no_snapshot": 2, "no_price": 1759, "no_prev_close": 0, "no_volume": 0,
                                             "below_both": 0, "max_abs_pct": None, "max_rvol": None,
                                             "min_abs_pct_change": 2.0, "min_rvol": 1.5}})
    assert v == FAIL and "no symbol had a PRICE" in line and "1759 without a daily bar" in line
    v, line = stages("COMPLETE", {"universe": 1761, "snapshot": 1763, "coarse_pass": 0,
                                  "coarse": {"no_snapshot": 0, "no_price": 0, "no_prev_close": 0, "no_volume": 0,
                                             "below_both": 1761, "max_abs_pct": 1.4, "max_rvol": 0.9,
                                             "min_abs_pct_change": 2.0, "min_rvol": 1.5}})
    assert v == UNK and "1761 symbols priced" in line and "largest move was 1.4%" in line
    assert stages("COMPLETE", {"universe": 10, "snapshot": 10, "coarse_pass": 3, "survivors": 3, "evaluated": 3})[0] == PASS
    db.close()
