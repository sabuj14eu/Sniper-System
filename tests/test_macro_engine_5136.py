"""v5.136 — MACRO ENGINE V1: actuals have a source, every indicator is a
distribution, four asset contexts explain themselves, and nothing here
can reach an executor.

The laws under test:
- the ForexFactory feed carries no actual: the platform SAYS so (CARRIES
  NONE) instead of blaming a parser;
- an actual is recovered from FRED (the official series, transformed to
  the calendar's unit) or from the NEXT release's `previous` — never from
  the same row's previous or forecast — and its source is printed;
- a changed value for a period is a new row (REVISED), never an edit;
- a source that fails is SOURCE_UNAVAILABLE / PARSE_ERROR, by name;
- partial is a result: a missing input lowers completeness, never blanks
  a sibling; UNKNOWN is not contagious;
- correlated indicators are one vote; weights are printed defaults;
- the engine's own calls are recorded once per horizon and scored
  against the asset's own stored close; n<20 is PRELIMINARY;
- the page and the feed render; no POST exists; no executor is reachable.
"""
from datetime import date, datetime, timedelta, timezone

from app.database import SessionLocal
from app.models.user import utcnow

H = {"X-Brain-Secret": "test-brain-secret"}
UTC = timezone.utc
FAR = timedelta(days=1000)                       # far from every other macro test's anchor


# ── sources ───────────────────────────────────────────────────────────

def test_fred_csv_parses_both_headers_and_skips_missing():
    from app.services.macro_sources import parse_fred_csv

    rows, err = parse_fred_csv("observation_date,UNRATE\n2026-07-01,4.2\n2026-08-01,.\n2026-09-01,4.3\n")
    assert err == "" and rows == [(date(2026, 7, 1), 4.2), (date(2026, 9, 1), 4.3)]
    rows, err = parse_fred_csv("DATE,UNRATE\n2026-07-01,4.2\n")
    assert err == "" and rows == [(date(2026, 7, 1), 4.2)]
    rows, err = parse_fred_csv("<html>blocked</html>")
    assert rows == [] and "header" in err
    rows, err = parse_fred_csv("observation_date,X\nnot-a-date,1\n")
    assert rows == [] and "unparseable" in err


def test_fetch_names_source_unavailable_and_parse_error_apart():
    from app.services.macro_sources import PARSE_ERROR, SOURCE_UNAVAILABLE, fetch_series

    rows, state, note = fetch_series("UNRATE", get=lambda u, p: (503, ""))
    assert state == SOURCE_UNAVAILABLE and "503" in note and rows == []
    rows, state, note = fetch_series("UNRATE", get=lambda u, p: (200, "garbage"))
    assert state == PARSE_ERROR
    def boom(u, p):
        raise ConnectionError("proxy refused")
    rows, state, note = fetch_series("UNRATE", get=boom)
    assert state == SOURCE_UNAVAILABLE and "ConnectionError" in note
    rows, state, note = fetch_series("UNRATE", get=lambda u, p: (200, "observation_date,UNRATE\n2026-09-01,4.3\n"))
    assert state == "OK" and rows == [(date(2026, 9, 1), 4.3)]


def test_store_is_append_only_and_a_changed_value_is_a_revision(client):
    from app.models.trading import MacroObservation
    from app.services.macro_sources import revisions, series_history, store_series

    sid = "ZTEST_REV"
    db = SessionLocal()
    try:
        db.query(MacroObservation).filter_by(series=sid).delete()
        t0 = datetime(2026, 10, 1, tzinfo=UTC)
        r = store_series(db, sid, [(date(2026, 8, 1), 100.0), (date(2026, 9, 1), 101.0)], now=t0)
        db.commit()
        assert (r["new"], r["revised"], r["confirmed"]) == (2, 0, 0)
        r = store_series(db, sid, [(date(2026, 8, 1), 100.0), (date(2026, 9, 1), 101.5)],
                         now=t0 + timedelta(days=30))
        db.commit()
        assert (r["new"], r["revised"], r["confirmed"]) == (0, 1, 1)
        hist = revisions(db, sid, date(2026, 9, 1))
        assert [o.value for o in hist] == [101.0, 101.5]           # the old row survives
        assert hist[1].revision_of == hist[0].id
        latest = series_history(db, sid)
        assert [(o.period, o.value) for o in latest] == [(date(2026, 8, 1), 100.0), (date(2026, 9, 1), 101.5)]
        aug = revisions(db, sid, date(2026, 8, 1))[0]
        assert aug.last_seen_at > aug.first_seen_at               # confirmed, not rewritten
    finally:
        db.query(MacroObservation).filter_by(series=sid).delete()
        db.commit()
        db.close()


def test_pull_all_writes_a_receipt_naming_every_failed_series(client):
    from app.models.platform import WebhookLog
    from app.services.macro_sources import RECEIPT_ENDPOINT, last_receipt, pull_all

    def get(url, params):
        if params["id"] == "UNRATE":
            return 200, "observation_date,UNRATE\n2026-09-01,4.3\n"
        return 429, ""
    db = SessionLocal()
    try:
        res = pull_all(db, get=get, only=["UNRATE", "PAYEMS"])
        rc = res["receipt"]
        assert rc["ok"] == 1 and rc["series"] == 2 and "PAYEMS" in rc["failed"]
        assert "429" in rc["failed"]["PAYEMS"]
        row = db.query(WebhookLog).filter_by(endpoint=RECEIPT_ENDPOINT).order_by(WebhookLog.id.desc()).first()
        assert row.payload["ok"] == 1 and row.source == "app"
        lr = last_receipt(db)
        assert lr["state"] == "PARTIAL" and "PAYEMS" in lr["note"]
    finally:
        db.close()


def test_the_feed_is_measured_to_carry_no_actuals(client):
    from app.services.macro_sources import feed_carries_actuals

    db = SessionLocal()
    try:
        f = feed_carries_actuals(db)
        assert f["state"] in ("CARRIES NONE", "CARRIES SOME") and f["total"] > 0
        assert "ForexFactory" in f["note"] or "carry an actual" in f["note"]
    finally:
        db.close()


# ── the calculation engine ─────────────────────────────────────────────

def test_derived_series_transforms_and_reference_periods():
    from app.services.macro_engine import derived_series, reference_period
    from app.services.macro_sources import SERIES, transform_for

    raw = [(date(2025, m, 1), 100.0 + m) for m in range(1, 13)] + [(date(2026, 1, 1), 113.0)]
    diff = derived_series(raw, "diff", 1.0)
    assert diff[0] == (date(2025, 2, 1), 1.0) and len(diff) == 12
    pct = derived_series(raw, "pct", 1.0)
    assert abs(pct[-1][1] - (113 / 112 - 1) * 100) < 1e-9
    yy = derived_series(raw, "pct12", 1.0)
    assert len(yy) == 1 and abs(yy[0][1] - (113 / 101 - 1) * 100) < 1e-9
    lvl = derived_series(raw, "level", 0.001)
    assert lvl[0] == (date(2025, 1, 1), 0.101)
    assert reference_period("M", date(2026, 9, 11)) == date(2026, 8, 31)   # August's figure
    assert reference_period("W", date(2026, 9, 10)) == date(2026, 9, 9)
    assert transform_for("Core CPI y/y", SERIES["CPI Core"]) == "pct12"
    assert transform_for("CPI m/m", SERIES["CPI"]) == "pct"
    assert transform_for("Unemployment Rate", SERIES["Unemployment Rate"]) == "level"


def _seed_index(db, sid: str, start: date, n: int, base: float, step: float, last_jump: float = 0.0):
    """n monthly observations of an index rising `step` per month, with the
    last one jumping extra — a surprise the z-score must see."""
    from app.models.trading import MacroObservation

    db.query(MacroObservation).filter_by(series=sid).delete()
    d = start
    v = base
    rows = []
    for i in range(n):
        v = v * (1 + step / 100) if step else v
        if i == n - 1:
            v = v * (1 + last_jump / 100)
        rows.append(MacroObservation(series=sid, period=d, value=round(v, 4), source="FRED",
                                     first_seen_at=utcnow(), last_seen_at=utcnow()))
        d = (d.replace(day=1) + timedelta(days=32)).replace(day=1)
    db.add_all(rows)
    db.commit()
    return rows


def test_indicator_facts_reads_fred_in_the_calendars_unit_with_a_z_score(client):
    """CPI m/m: 40 months of 0.2%/month, then a 0.6% print. The engine must
    recover 0.6% as the actual (source FRED), score it well above its own
    norm, and call inflation pressure rising."""
    from app.models.trading import MacroObservation
    from app.services.macro_engine import indicator_facts

    sid = "CPIAUCSL"
    now = datetime(2026, 10, 13, tzinfo=UTC) - FAR
    start = date(now.year - 4, 1, 1)
    db = SessionLocal()
    try:
        rows = _seed_index(db, sid, start, 40, 300.0, 0.2, last_jump=0.4)
        last_period = rows[-1].period
        release = datetime(last_period.year, last_period.month, 1, 12, 30, tzinfo=UTC) + timedelta(days=40)
        f = indicator_facts(db, "CPI", {"title": "CPI m/m", "period": release, "state": "NO_FIGURE",
                                        "previous": "0.2%", "expected": "0.3%", "actual": None},
                            now=release + timedelta(days=2))
        assert f["actual_source"] == "FRED:CPIAUCSL" and f["actual_period"] == last_period
        assert abs(f["actual"] - 0.6) < 0.01
        assert f["state"] == "RELEASED_WITH_ACTUAL"
        assert f["z"] is not None and f["z"] > 2 and f["contribution"] > 0
        assert f["consensus"] == 0.3 and abs(f["surprise"] - 0.3) < 0.01
        assert f["surprise_z"] is not None and "series' own changes" in f["surprise_scale"]
        assert "inflation pressure rising" in f["interpretation"]
        assert "USD+" in f["implication"]
        assert f["freshness"] == "FRESH" and f["quality"] >= 0.8
    finally:
        db.query(MacroObservation).filter_by(series=sid).delete()
        db.commit()
        db.close()


def test_a_stock_series_is_scored_on_its_change_and_lower_unemployment_is_strength(client):
    from app.models.trading import MacroObservation
    from app.services.macro_engine import indicator_facts

    sid = "UNRATE"
    now = datetime(2026, 10, 13, tzinfo=UTC) - FAR
    db = SessionLocal()
    try:
        db.query(MacroObservation).filter_by(series=sid).delete()
        d = date(now.year - 3, 1, 1)
        vals = [4.0 + 0.02 * ((i % 5) - 2) for i in range(30)] + [3.7, 3.6, 3.5]   # then a fall
        for v in vals:
            db.add(MacroObservation(series=sid, period=d, value=v, source="FRED",
                                    first_seen_at=utcnow(), last_seen_at=utcnow()))
            d = (d + timedelta(days=32)).replace(day=1)
        db.commit()
        last = d - timedelta(days=1)
        release = datetime(last.year, last.month, 1, tzinfo=UTC) + timedelta(days=35)
        f = indicator_facts(db, "Unemployment Rate", {"title": "Unemployment Rate", "period": release,
                                                       "state": "NO_FIGURE", "previous": "3.6%",
                                                       "expected": "3.6%", "actual": None},
                            now=release + timedelta(days=1))
        assert f["kind"] == "stock" and f["actual"] == 3.5 and f["change"] is not None
        assert f["z"] is not None and f["z"] < -1              # fell faster than its history
        assert f["contribution"] > 0                           # sign −1: lower = stronger labour
        assert "labour market strengthening" in f["interpretation"]
    finally:
        db.query(MacroObservation).filter_by(series=sid).delete()
        db.commit()
        db.close()


def test_a_stale_series_and_a_proprietary_series_say_so_and_do_not_block(client):
    from app.models.trading import MacroObservation
    from app.services.macro_engine import indicator_facts

    sid = "HOUST"
    now = datetime(2026, 10, 13, tzinfo=UTC)
    db = SessionLocal()
    try:
        _seed_index(db, sid, date(2022, 1, 1), 20, 1500.0, 0.1)   # ends mid-2023: stale by 2026
        f = indicator_facts(db, "Housing Starts", {"title": "Housing Starts", "period": now - timedelta(days=3),
                                                   "state": "NO_FIGURE", "previous": None, "expected": None,
                                                   "actual": None}, now=now)
        assert f["freshness"] == "STALE" and f["state"] == "STALE"
        # v5.143 — a stale print is shown as `lagged_actual` with its period, never as this release's actual
        assert f["actual"] is None and f["lagged_actual"] is not None and f["contribution"] is None
        g = indicator_facts(db, "ISM Manufacturing", {"title": "ISM Manufacturing PMI", "period": now - timedelta(days=3),
                                                      "state": "NO_FIGURE", "previous": "52.1", "expected": "52.5",
                                                      "actual": None}, now=now)
        assert g["state"] == "SOURCE_UNAVAILABLE" and g["actual"] is None
        assert "proprietary" in g["interpretation"]
        assert g["contribution"] is None                       # UNKNOWN, not a zero
    finally:
        db.query(MacroObservation).filter_by(series=sid).delete()
        db.commit()
        db.close()


def test_correlated_indicators_are_one_vote_and_a_component_is_partial_not_blank():
    from app.services.macro_engine import component_score

    def fact(label, group, z, w=2, comp="inflation"):
        return {"label": label, "component": comp, "group": group, "weight": w,
                "contribution": z, "z": z, "state": "RELEASED_WITH_ACTUAL"}
    facts = [fact("CPI", "cpi", 2.0), fact("CPI Core", "cpi", 2.0, w=3),
             fact("Core PCE", "pce", -1.0, w=3),
             {"label": "PPI", "component": "inflation", "group": "ppi", "weight": 1,
              "contribution": None, "z": None, "state": "SOURCE_UNAVAILABLE"}]
    c = component_score(facts, "inflation")
    assert c["n_groups"] == 2 and c["n_total"] == 3
    assert c["completeness"] == round(6 / 7, 2)                # ppi (w1) missing of 3+3+1
    # cpi group counts ONCE at its max weight 3 → (3·2 + 3·−1)/6 = +0.5 z → +16.7
    assert abs(c["score"] - 16.7) < 0.2
    assert [k["group"] for k in c["conflicts"]] == ["pce"]
    assert c["missing"][0]["group"] == "ppi" and "SOURCE_UNAVAILABLE" in c["missing"][0]["why"]
    assert any("count once" in k["note"] for k in c["contributions"])
    empty = component_score([facts[3]], "inflation")
    assert empty["score"] is None and empty["state"] == "UNKNOWN" and empty["completeness"] == 0.0


def test_asset_assessment_renormalises_over_what_is_available_and_prints_conflicts():
    from app.services.macro_engine import ASSET_WEIGHTS, asset_assessment, context_weights

    comps = {"yields": {"score": 60.0}, "usd": {"score": 30.0}, "fed": {"score": None},
             "inflation": {"score": 80.0}, "financial": {"score": None}, "energy": {"score": None},
             "growth": {"score": None}}
    a = asset_assessment("GOLD", comps, ASSET_WEIGHTS, {})
    assert a["word"] == "HEADWIND" and a["score"] < -15
    assert a["completeness"] == 0.7                            # 0.35+0.25+0.10 of 1.00
    assert [d["component"] for d in a["conflicts"]] == ["inflation"]
    assert [d["component"] for d in a["drivers"]][0] == "yields"
    assert any(r["effect"] is None for r in a["rows"])        # the missing ones are listed, not hidden
    none = asset_assessment("US100", {k: {"score": None} for k in comps}, ASSET_WEIGHTS, {})
    assert none["word"] == "UNKNOWN" and none["score"] is None
    boost = context_weights({"inflation": {"score": 80.0}, "labour": {"score": -10.0}})
    assert boost == {"inflation": 1.5}
    boost = context_weights({"inflation": {"score": 10.0}, "labour": {"score": -60.0}})
    assert boost == {"labour": 1.5}


def test_the_board_runs_on_an_empty_store_and_unknown_is_not_contagious(client):
    from app.services.macro_engine import board

    db = SessionLocal()
    try:
        b = board(db, now=datetime(2026, 10, 13, tzinfo=UTC) - FAR)
        assert set(b["components"]) >= {"inflation", "labour", "fed", "usd", "yields", "financial", "energy"}
        assert all(c["score"] is None or -100 <= c["score"] <= 100 for c in b["components"].values())
        assert set(b["assets"]) == {"USD", "GOLD", "SILVER", "US100"}
        assert b["layers"]["data_completeness"]["pct"] >= 0
        assert b["confidence"]["word"] in ("UNKNOWN", "LOW", "MODERATE", "HIGHER")
        assert "never a probability" in b["confidence"]["why"] or b["confidence"]["word"] == "UNKNOWN"
        assert b["sources"]["feed_actuals"]["state"] in ("CARRIES NONE", "CARRIES SOME", "UNKNOWN")
        assert b["weights_source"].startswith("defaults")
    finally:
        db.close()


def test_a_fault_in_one_series_names_itself_and_the_rest_still_scores(client, monkeypatch):
    from app.services import macro_engine as me

    real = me.indicator_facts

    def broken(db, label, row, now, hist=None, alignment=None):
        if label == "CPI":
            raise RuntimeError("synthetic")
        return real(db, label, row, now, hist, alignment)
    monkeypatch.setattr(me, "indicator_facts", broken)
    db = SessionLocal()
    try:
        b = me.board(db, now=datetime(2026, 10, 13, tzinfo=UTC) - FAR)
        cpi = next(f for f in b["indicators"] if f["label"] == "CPI")
        assert cpi["state"] == "FAULT" and "synthetic" in cpi["interpretation"]
        assert len(b["indicators"]) == len(me.INDICATORS)
    finally:
        db.close()


# ── the scorecard recovers, labelled ───────────────────────────────────

def test_scorecard_recovers_an_actual_from_fred_and_from_the_next_release_only(client):
    """Two past releases without a figure: housing starts (FRED covers it)
    and ISM manufacturing (proprietary). Housing reads FRED's value; ISM
    reads the NEXT release's `previous` — and a release with no later row
    stays RELEASED_NO_ACTUAL / SOURCE_UNAVAILABLE: the same row's previous
    and forecast are never promoted."""
    from app.models.trading import MacroObservation
    from app.services.macro_scorecard import RELEASED, NO_FIGURE, board

    now = datetime(2026, 10, 13, tzinfo=UTC) - FAR
    db = SessionLocal()
    try:
        # FRED: HOUST monthly in thousands → calendar quotes M
        _seed_index(db, "HOUST", date(now.year - 2, 1, 1), 24, 1300.0, 0.0)
        ev = lambda title, dt, prev, exp: {                               # noqa: E731
            "title": title, "impact": "medium", "currency": "USD", "affected_symbols": ["NSMACRO"],
            "event_time": (now - timedelta(days=dt)).isoformat(),
            "actual": "", "previous": prev, "forecast": exp}
        r = client.post("/webhooks/brain/news", headers=H, json={"events": [
            ev("Housing Starts ME5136", 20, "1.28M", "1.31M"),
            ev("ISM Manufacturing PMI ME5136", 35, "48.0", "48.5"),       # older ISM release
            ev("ISM Manufacturing PMI ME5136", 5, "49.2", "49.0"),        # its successor names 49.2
            ev("Pending Home Sales m/m ME5136", 10, "-1.0%", "0.5%"),     # proprietary, no successor
        ]})
        assert r.status_code == 200
        cats = {c["name"]: c for c in board(db, now=now)["categories"]}
        housing = {x["label"]: x for x in cats["Housing market"]["rows"]}["Housing Starts"]
        assert housing["state"] == RELEASED and housing["actual_source"].startswith("FRED:HOUST")
        assert housing["actual"].endswith("M") and housing["release_status"] == "RELEASED_WITH_ACTUAL"
        assert housing["vs_previous"] in ("USD Bullish", "USD Bearish", "USD Neutral")
        ism = {x["label"]: x for x in cats["Manufacturing & services"]["rows"]}["ISM Manufacturing"]
        # the newest ISM row (5 days ago) has no successor and no series, so it is
        # NOT promoted from its own previous; the row before it IS known — from
        # the successor's `previous` — and that is the latest released figure
        assert ism["period"] == now - timedelta(days=35)
        assert ism["actual"] == "49.2" and ism["state"] == RELEASED
        assert "next release's 'previous'" in ism["actual_source"]
        assert ism["release_status"] == "RELEASED_WITH_ACTUAL"
        pend = {x["label"]: x for x in cats["Housing market"]["rows"]}["Pending Home Sales"]
        assert pend["actual"] is None and pend["release_status"] == "SOURCE_UNAVAILABLE"
        b = board(db, now=now)
        assert b["rule"].startswith("macro-scorecard-v") and "feed_actuals" in b and "fred" in b
    finally:
        db.query(MacroObservation).filter_by(series="HOUST").delete()
        db.commit()
        db.close()


def test_the_next_releases_previous_fills_the_older_release(client):
    from app.services.macro_scorecard import RELEASED, board

    now = datetime(2026, 10, 13, tzinfo=UTC) - FAR - timedelta(days=200)
    db = SessionLocal()
    try:
        ev = lambda title, dt, prev, exp: {                               # noqa: E731
            "title": title, "impact": "medium", "currency": "USD", "affected_symbols": ["NSMACRO"],
            "event_time": (now - timedelta(days=dt)).isoformat(),
            "actual": "", "previous": prev, "forecast": exp}
        r = client.post("/webhooks/brain/news", headers=H, json={"events": [
            ev("ISM Services PMI ME5136B", 40, "51.0", "51.5"),
            ev("ISM Services PMI ME5136B", 9, "52.3", "51.8"),
        ]})
        assert r.status_code == 200
        # look at the window where ONLY the older row is the newest past row
        cats = {c["name"]: c for c in board(db, now=now - timedelta(days=10))["categories"]}
        ism = {x["label"]: x for x in cats["Manufacturing & services"]["rows"]}["ISM Services"]
        assert ism["period"] == now - timedelta(days=40)
        assert ism["actual"] is None                           # no successor inside this window yet
        assert ism["next_at"] == now - timedelta(days=9)   # the successor is the scheduled one
        cats = {c["name"]: c for c in board(db, now=now)["categories"]}
        ism = {x["label"]: x for x in cats["Manufacturing & services"]["rows"]}["ISM Services"]
        assert ism["period"] == now - timedelta(days=40) and ism["actual"] == "52.3"
        assert ism["state"] == RELEASED and "lagged one cycle" in ism["actual_source"]
    finally:
        db.close()


# ── validation: recorded calls, scored against the asset's own close ───

def test_engine_calls_are_recorded_once_per_horizon_and_scored_from_stored_closes(client):
    from app.models.trading import Candle, MacroPrediction
    from app.services.macro_engine import RULE, record_calls, score_due, track_record

    now = datetime(2026, 10, 13, tzinfo=UTC) - FAR
    db = SessionLocal()
    try:
        db.query(MacroPrediction).filter(MacroPrediction.rule.like(f"{RULE}:%")).delete(synchronize_session=False)
        for sym, px in (("DXY", 100.0), ("GOLD", 2000.0)):
            db.query(Candle).filter(Candle.symbol == sym, Candle.tf == "1d",
                                    Candle.ts >= now - timedelta(days=2), Candle.ts <= now + timedelta(days=9)).delete()
            db.add(Candle(symbol=sym, tf="1d", ts=now - timedelta(days=1), open=px, high=px, low=px, close=px))
            db.add(Candle(symbol=sym, tf="1d", ts=now + timedelta(days=7), open=px, high=px, low=px,
                          close=px * (1.02 if sym == "DXY" else 0.98)))
        db.commit()
        fake = {"assets": {"USD": {"word": "SUPPORTIVE", "score": 40.0, "completeness": 0.8, "why": "t"},
                           "GOLD": {"word": "SUPPORTIVE", "score": 30.0, "completeness": 0.6, "why": "t"},
                           "SILVER": {"word": "BALANCED", "score": 2.0, "completeness": 0.6, "why": "t"},
                           "US100": {"word": "UNKNOWN", "score": None, "completeness": 0.0, "why": "t"}},
                "layers": {"economic_assessment": {}, "data_completeness": {"pct": 50}}}
        assert record_calls(db, fake, now=now) == 4
        assert record_calls(db, fake, now=now + timedelta(days=1)) == 0        # inside the horizon
        assert score_due(db, now=now + timedelta(days=7, hours=1)) == 4
        rows = {r.rule.split(":")[1]: r for r in db.query(MacroPrediction)
                .filter(MacroPrediction.rule.like(f"{RULE}:%"), MacroPrediction.made_at == now).all()}
        assert rows["USD"].outcome == "HIT" and rows["GOLD"].outcome == "MISS"
        assert rows["SILVER"].outcome == "UNSCORABLE" and "NEUTRAL" in rows["SILVER"].outcome_note
        assert rows["US100"].outcome == "UNSCORABLE"
        tr = track_record(db)
        assert tr["USD"]["n"] >= 1 and tr["USD"]["status"].startswith("PRELIMINARY")
        assert tr["USD"]["wilson"]["low"] <= tr["USD"]["hit_rate"] <= tr["USD"]["wilson"]["high"]
    finally:
        db.query(MacroPrediction).filter(MacroPrediction.rule.like(f"{RULE}:%"),
                                         MacroPrediction.made_at == now).delete(synchronize_session=False)
        for sym in ("DXY", "GOLD"):                        # never leave a settle price behind
            db.query(Candle).filter(Candle.symbol == sym, Candle.tf == "1d",
                                    Candle.ts >= now - timedelta(days=2), Candle.ts <= now + timedelta(days=9)).delete()
        db.commit()
        db.close()


# ── page, feed, safety ─────────────────────────────────────────────────

def test_the_page_and_the_feed_render_the_engine_and_the_feed_needs_a_key(client, user_client):
    page = user_client.get("/macro")
    assert page.status_code == 200
    for token in ("Macro Engine V1", "DATA COMPLETENESS", "PREDICTIVE VALIDATION", "VALIDATION LADDER",   # v5.152: no CONFIDENCE row
                  "GOLD MACRO CONTEXT", "probability", "reaches no executor"):
        assert token in page.text, token
    assert client.get("/api/v1/macro/engine").status_code == 401
    r = client.get("/api/v1/macro/engine", headers=H)
    assert r.status_code == 200
    j = r.json()
    assert j["snap_ready"] is True and set(j["assets"]) == {"USD", "GOLD", "SILVER", "US100"}
    assert "layers" in j and "indicators" in j and j["rule"] == "macro-engine-v1"


def test_nothing_in_the_engine_can_reach_an_executor():
    import inspect

    from app.main import app
    from app.services import macro_engine, macro_sources

    for mod in (macro_engine, macro_sources):
        text = inspect.getsource(mod)
        for banned in ("bridge", "dispatch(", "place_order", "executor_client", "mt5."):
            assert banned not in text, (mod.__name__, banned)
    for route in app.routes:
        path = getattr(route, "path", "")
        if path.startswith("/api/v1/macro"):
            assert (getattr(route, "methods", set()) or set()) <= {"GET", "HEAD"}, path
