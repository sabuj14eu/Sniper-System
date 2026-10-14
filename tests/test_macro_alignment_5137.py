"""v5.137 — the engine calculates from VALIDATED data.

The laws under test:
- one pattern, one measure: CPI m/m and CPI y/y are two indicators; ADP is
  not payrolls; the GDP Price Index is not GDP; the Goods balance is not
  the Trade balance;
- a successor row stands in for a release only when its MEASURE matches,
  and what it says is UNVERIFIED: shown, never counted, never calculated;
- the sources pipeline retries, reads incrementally, breaks the circuit,
  falls back to the publisher (BLS) and the Treasury, and reports health
  apart from economics;
- an asset read on fewer than three components is PRELIMINARY —
  UNVALIDATED and is never recorded as a call;
- the quarter a GDP release describes is the right one for every estimate.
"""
from datetime import date, datetime, timedelta, timezone

from app.database import SessionLocal
from app.models.user import utcnow

H = {"X-Brain-Secret": "test-brain-secret"}
UTC = timezone.utc
FAR = timedelta(days=1400)                        # its own anchor, far from every other macro test


# ── 1. one pattern, one measure ────────────────────────────────────────

def test_patterns_name_their_measure_and_exclude_look_alikes():
    from app.services.macro_scorecard import CATEGORIES, _match, measure_key, period_kind

    pats = {c: p for c, p in CATEGORIES}
    def label(title):
        hits = [_match(title, p)[0] for p in pats.values() if _match(title, p)]
        return hits[0] if hits else None
    assert label("Core CPI m/m") == "CPI Core" and label("CPI y/y") == "CPI YoY" and label("CPI m/m") == "CPI"
    assert label("ADP Non-Farm Employment Change") == "ADP Employment"
    assert label("Non-Farm Employment Change") == "Non-Farm Payrolls"
    assert label("Advance GDP q/q") == "GDP" and label("GDP Price Index q/q") is None
    assert label("Trade Balance") == "Trade Balance" and label("Goods Trade Balance") is None
    assert label("Core Durable Goods Orders m/m") is None and label("Durable Goods Orders m/m") == "Durable Goods"
    assert label("ISM Services PMI") == "ISM Services" and label("ISM Services Prices") is None
    assert measure_key("Final GDP q/q") == measure_key("Advance GDP q/q") == "gdp q/q"
    assert measure_key("Core CPI m/m") != measure_key("Core CPI y/y")
    assert period_kind("CPI y/y") == "y/y" and period_kind("Unemployment Rate") == "level"


def test_a_successor_of_another_measure_never_fills_a_row(client):
    """Core CPI m/m (no figure) followed by Core CPI y/y (previous 2.5%):
    the y/y row must not name the m/m release's result."""
    from app.services.macro_scorecard import NO_FIGURE, board

    now = datetime(2026, 10, 14, tzinfo=UTC) - FAR
    ev = lambda title, dt, prev, exp: {                               # noqa: E731
        "title": title, "impact": "high", "currency": "USD", "affected_symbols": ["NSMACRO"],
        "event_time": (now - timedelta(days=dt)).isoformat(), "actual": "", "previous": prev, "forecast": exp}
    r = client.post("/webhooks/brain/news", headers=H, json={"events": [
        ev("Core CPI m/m MA5137", 30, "0.2%", "0.2%"),
        ev("Core CPI y/y MA5137", 29, "2.5%", "2.4%"),
    ]})
    assert r.status_code == 200
    db = SessionLocal()
    try:
        cats = {c["name"]: c for c in board(db, now=now)["categories"]}
        rows = {x["label"]: x for x in cats["Inflation"]["rows"]}
        mm, yy = rows["CPI Core"], rows["CPI Core YoY"]
        assert mm["period_kind"] == "m/m" and yy["period_kind"] == "y/y"
        assert mm["actual"] is None and mm["state"] == NO_FIGURE       # the y/y row is not its successor
        assert yy["actual"] is None and yy["previous"] == "2.5%"
    finally:
        db.close()


def test_a_lagged_figure_is_unverified_shown_and_never_counted(client):
    from app.services.macro_scorecard import RELEASED, board

    now = datetime(2026, 10, 14, tzinfo=UTC) - FAR - timedelta(days=120)
    ev = lambda title, dt, prev, exp: {                               # noqa: E731
        "title": title, "impact": "medium", "currency": "USD", "affected_symbols": ["NSMACRO"],
        "event_time": (now - timedelta(days=dt)).isoformat(), "actual": "", "previous": prev, "forecast": exp}
    r = client.post("/webhooks/brain/news", headers=H, json={"events": [
        ev("ISM Manufacturing PMI MA5137B", 35, "48.0", "48.5"),
        ev("ISM Manufacturing PMI MA5137B", 5, "49.2", "49.0"),
    ]})
    assert r.status_code == 200
    db = SessionLocal()
    try:
        cat = next(c for c in board(db, now=now)["categories"] if c["name"] == "Manufacturing & services")
        ism = next(x for x in cat["rows"] if x["label"] == "ISM Manufacturing")
        assert ism["state"] == RELEASED and ism["actual"] == "49.2" and ism["validated"] is False
        assert "UNVERIFIED" in ism["actual_source"] and "same measure" in ism["actual_source"]
        assert ism["vs_previous"] == "USD Bullish"                      # shown …
        assert cat["n"] == 0 and cat["unverified"] >= 1                 # … never counted
        assert cat["verdict"] == "UNKNOWN"
    finally:
        db.close()


def test_the_engine_retains_an_unverified_figure_for_inspection_and_excludes_it(client):
    from app.services.macro_engine import indicator_facts

    db = SessionLocal()
    try:
        f = indicator_facts(db, "ISM Manufacturing",
                            {"title": "ISM Manufacturing PMI", "period": datetime(2026, 9, 1, tzinfo=UTC),
                             "state": "RELEASED", "previous": "48.0", "expected": "48.5",
                             "actual": "49.2", "validated": False, "actual_source": "next release's previous",
                             "measure": "ism manufacturing pmi", "period_kind": "level"},
                            now=datetime(2026, 9, 3, tzinfo=UTC))
        assert f["actual"] is None and f["unverified_actual"] == 49.2
        assert f["state"] == "UNVERIFIED" and f["contribution"] is None and f["validated"] is False
        assert "excluded from every calculation" in f["interpretation"]
    finally:
        db.close()


def test_a_quarterly_release_reads_the_right_quarter_for_every_estimate():
    from app.services.macro_engine import reference_period

    q2 = date(2026, 4, 1)
    q3 = date(2026, 7, 1)
    for release in (date(2026, 7, 30), date(2026, 8, 28), date(2026, 9, 25)):   # advance · prelim · final
        ref = reference_period("Q", release)
        assert q2 <= ref < q3, (release, ref)


# ── 2. the pipeline ────────────────────────────────────────────────────

def test_fetch_retries_transport_errors_with_backoff_and_not_4xx():
    from app.services.macro_sources import SOURCE_UNAVAILABLE, fetch_series

    calls, naps = [], []
    def flaky(url, params):
        calls.append(params)
        if len(calls) < 3:
            raise TimeoutError("read timed out")
        return 200, "observation_date,UNRATE\n2026-09-01,4.3\n"
    rows, state, note = fetch_series("UNRATE", get=flaky, since=date(2025, 8, 1), sleep=naps.append)
    assert state == "OK" and rows == [(date(2026, 9, 1), 4.3)]
    assert naps == [3, 9] and calls[0]["cosd"] == "2025-08-01"          # backoff; incremental range
    calls.clear()
    rows, state, note = fetch_series("UNRATE", get=lambda u, p: (calls.append(p) or (404, "")), sleep=naps.append)
    assert state == SOURCE_UNAVAILABLE and "404" in note and len(calls) == 1    # a 4xx is not retried


def test_pull_is_incremental_chunked_and_breaks_the_circuit(client):
    from app.models.trading import MacroObservation
    from app.services.macro_sources import CIRCUIT_FAILS, SERIES, pull_all, source_health

    seen = []
    def dead(url, params):
        seen.append((url, params))
        raise TimeoutError("read timed out")
    db = SessionLocal()
    try:
        db.query(MacroObservation).filter_by(series="UNRATE").delete()
        db.add(MacroObservation(series="UNRATE", period=date(2026, 8, 1), value=4.2, source="FRED",
                                first_seen_at=utcnow(), last_seen_at=utcnow()))
        db.commit()
        res = pull_all(db, get=dead, only=["UNRATE", "PAYEMS", "HOUST", "INDPRO", "DGS10"], sleep=lambda s: None)
        rc = res["receipt"]
        assert rc["ok"] == 0 and rc["series"] == 5
        fred_calls = [p for u, p in seen if "fred" in u]
        # each FRED series is tried 3 times (retries) until the circuit opens after CIRCUIT_FAILS series
        assert len({p["id"] for p in fred_calls}) == CIRCUIT_FAILS
        assert any(p.get("cosd") for p in fred_calls if p["id"] == "UNRATE")   # incremental: cosd sent
        assert "circuit open" in rc["failed"]["INDPRO"] or "circuit open" in rc["failed"]["DGS10"]
        # the fallbacks were asked where one exists (BLS for UNRATE/PAYEMS, Treasury for DGS10)
        assert any("bls.gov" in u for u, _ in seen) and any("treasury.gov" in u for u, _ in seen)
        h = source_health(db)
        assert h["word"] in ("SOURCE_UNAVAILABLE", "PARTIAL", "NEVER PULLED")
        row = next(r for r in h["rows"] if r["series"] == "UNRATE")
        assert "TimeoutError" in row["error"] or "circuit" in row["error"] or "BLS" in row["error"]
    finally:
        db.query(MacroObservation).filter_by(series="UNRATE").delete()
        db.commit()
        db.close()


def test_bls_and_treasury_fallbacks_parse_and_are_used_when_fred_fails(client):
    from app.models.trading import MacroObservation
    from app.services.macro_sources import (parse_bls_json, parse_treasury_csv, pull_all,
                                            series_history)

    bls = ('{"status":"REQUEST_SUCCEEDED","Results":{"series":[{"seriesID":"LNS14000000","data":['
           '{"year":"2026","period":"M09","value":"4.3"},{"year":"2026","period":"M08","value":"4.2"},'
           '{"year":"2025","period":"M13","value":"4.1"}]}]}}')
    rows, err = parse_bls_json(bls)
    assert err == "" and rows == [(date(2026, 8, 1), 4.2), (date(2026, 9, 1), 4.3)]   # M13 (annual) skipped
    # v5.138: BLS prints "-" for a month not yet available (seen on the box: UNRATE, CPI, core CPI)
    dash = bls.replace('{"year":"2026","period":"M09","value":"4.3"}', '{"year":"2026","period":"M10","value":"-"},{"year":"2026","period":"M09","value":"4.3"}')
    rows, err = parse_bls_json(dash)
    assert err == "" and rows == [(date(2026, 8, 1), 4.2), (date(2026, 9, 1), 4.3)]
    tsy = "Date,1 Mo,2 Mo,10 Yr,30 Yr\n10/10/2026,4.10,4.12,4.05,4.60\n10/13/2026,4.11,4.13,4.08,4.62\n"
    rows, err = parse_treasury_csv(tsy, "10 yr")
    assert err == "" and rows == [(date(2026, 10, 10), 4.05), (date(2026, 10, 13), 4.08)]
    _, err = parse_treasury_csv(tsy, "10 YR REAL")
    assert "column" in err

    def get(url, params):
        if "fred" in url:
            return 503, ""
        if "bls.gov" in url:
            return 200, bls
        return 200, tsy
    db = SessionLocal()
    try:
        for sid in ("UNRATE", "DGS10"):
            db.query(MacroObservation).filter_by(series=sid).delete()
        db.commit()
        res = pull_all(db, get=get, only=["UNRATE", "DGS10"], sleep=lambda s: None)
        rc = res["receipt"]
        assert rc["ok"] == 2 and rc["fallbacks"] == {"UNRATE": "BLS", "DGS10": "TREASURY"}
        assert [o.source for o in series_history(db, "UNRATE")] == ["BLS", "BLS"]
        assert series_history(db, "DGS10")[-1].value == 4.08
    finally:
        for sid in ("UNRATE", "DGS10"):
            db.query(MacroObservation).filter_by(series=sid).delete()
        db.commit()
        db.close()


def test_source_health_is_reported_apart_from_economics(client):
    from app.services.macro_engine import board
    from app.services.macro_sources import source_health

    db = SessionLocal()
    try:
        from app.services.macro_sources import all_fred_ids

        n_ids = len(all_fred_ids())
        h = source_health(db)
        assert h["total"] == n_ids >= 31 and set(h["rows"][0]) >= {"series", "label", "state", "ok_at", "source", "error"}
        b = board(db, now=datetime(2026, 10, 14, tzinfo=UTC) - FAR)
        assert "health" in b["sources"] and b["sources"]["health"]["total"] == n_ids
    finally:
        db.close()


# ── 3–5. preliminary labels, never a call ──────────────────────────────

def test_an_asset_on_two_components_is_preliminary_unvalidated_and_never_a_call(client):
    from app.models.trading import MacroPrediction
    from app.services.macro_engine import ASSET_WEIGHTS, RULE, asset_assessment, record_calls

    comps = {"usd": {"score": 48.0, "n_validated": 0, "stale": []},
             "energy": {"score": -61.0, "n_validated": 0, "stale": ["WTI"]},
             "yields": {"score": None}, "fed": {"score": None}, "inflation": {"score": None},
             "financial": {"score": None}, "growth": {"score": None}}
    a = asset_assessment("GOLD", comps, ASSET_WEIGHTS, {})
    assert a["word"] == "HEADWIND" and a["preliminary"] is True
    assert a["label"] == "HEADWIND · PRELIMINARY — UNVALIDATED"
    assert a["n_available"] == 2 and a["n_components"] == 7 and a["raw_weighted_sum"] == -15.1
    assert "TREASURY & REAL YIELDS" in a["missing"] and a["stale_inputs"] == ["WTI"]
    full = {k: {"score": 20.0, "n_validated": 2, "stale": []} for k in ASSET_WEIGHTS["GOLD"]}
    assert asset_assessment("GOLD", full, ASSET_WEIGHTS, {})["preliminary"] is False
    now = datetime(2026, 10, 14, tzinfo=UTC) - FAR
    fake = {"assets": {"USD": {"word": "UNKNOWN", "score": None, "preliminary": True, "completeness": 0.0, "why": "t"},
                       "GOLD": {**a, "why": "t"},
                       "SILVER": {"word": "SUPPORTIVE", "score": 30.0, "preliminary": False, "completeness": 0.8, "why": "t"},
                       "US100": {"word": "BALANCED", "score": 3.0, "preliminary": True, "completeness": 0.2, "why": "t"}},
            "layers": {"economic_assessment": {}, "data_completeness": {"pct": 50}}}
    db = SessionLocal()
    try:
        # every engine call, not only this anchor's: a page visit elsewhere in the
        # suite records calls at the real now, which is "recent" from any anchor
        db.query(MacroPrediction).filter(MacroPrediction.rule.like(f"{RULE}:%")).delete(synchronize_session=False)
        db.commit()
        n = record_calls(db, fake, now=now)
        rows = {r.rule.split(":")[1]: r for r in db.query(MacroPrediction)
                .filter(MacroPrediction.rule.like(f"{RULE}:%"), MacroPrediction.made_at == now).all()}
        assert set(rows) == {"USD", "SILVER"} and n == 2          # GOLD and US100: preliminary, no call
        assert rows["USD"].direction == "UNKNOWN" and rows["SILVER"].direction == "UP"
    finally:
        db.query(MacroPrediction).filter(MacroPrediction.rule.like(f"{RULE}:%"),
                                         MacroPrediction.made_at == now).delete(synchronize_session=False)
        db.commit()
        db.close()


def test_the_page_says_preliminary_and_source_health(user_client):
    page = user_client.get("/macro").text
    assert "SOURCE HEALTH" in page and "apart from economic conditions" in page
    assert "components" in page and "VALIDATED actual" in page


def test_fred_is_asked_with_the_stock_client_identity_and_other_hosts_with_the_browser_one():
    """v5.138, measured in the container: FRED's edge stalls any custom
    user agent (ReadTimeout at 45 s) and answers the stock client in 0.1 s."""
    from app.services.macro_sources import BLS_API, FRED_CSV, TREASURY_CSV, request_headers

    assert request_headers(FRED_CSV) == {}
    assert "user-agent" in request_headers(BLS_API + "LNS14000000")
    assert "user-agent" in request_headers(TREASURY_CSV.format(year=2026))
