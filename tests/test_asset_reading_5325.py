"""v5.325 — the quick view's four more boxes, ONE reading per asset, and its test record.

Shyam, 2 Jan 2027: "all come to Quick view — six boxes to maybe 10 box and signalmash should understand trade with
this so maybe you can make another test engine". And a fault found on the way, proven by a run before it was fixed:
the dollar call's scorer judged the macro engine's calls too, against the wrong instrument.

What these tests hold:
  1. the reading is two printed rules and their sum; UNKNOWN is not 0; context never adds a point;
  2. the record is written once per closed daily bar and scored once, by bars that opened after it;
  3. the scoreboard puts hits beside COINCIDENCE, refuses a verdict under 20, and counts overlapping windows once;
  4. nothing that can plan, gate or send an order reads the reading;
  5. the page shows ten boxes and eleven readings, and still answers when the new part faults;
  6. each scorer of `macro_predictions` judges its own rule only, and a row the wrong one judged is counted nowhere.
"""
import ast
from datetime import datetime, timedelta, timezone
from pathlib import Path

from app.database import SessionLocal

UTC = timezone.utc
ROOT = Path(__file__).resolve().parents[1]
H = {"X-Brain-Secret": "test-brain-secret"}
# Years away from every other test's candles. A Wednesday: the bars before it are plain weekdays on any clock.
CLOSE = datetime(2011, 6, 15, 22, 0, tzinfo=UTC)          # the moment the newest daily bar closes


def _engine(usd="SUPPORTIVE", gold="HEADWIND", **kw):
    def a(word, score, preliminary=False):
        return {"word": word, "score": score, "preliminary": preliminary, "completeness": 0.8, "why": "t"}
    return {"snap_ready": True, "snap_age_s": 12,
            "assets": {"USD": a(usd, 40.0, kw.get("usd_prelim", False)), "GOLD": a(gold, -30.0),
                       "SILVER": a("BALANCED", 1.0), "US100": a("UNKNOWN", None)}}


def _bars(db, symbol, last_close_at, closes):
    """Daily bars whose LAST one closes at `last_close_at`; `closes` oldest first. High/low one percent around."""
    from app.models.trading import Candle

    n = len(closes)
    first = last_close_at - timedelta(days=n)
    db.query(Candle).filter(Candle.symbol == symbol, Candle.tf == "1d", Candle.ts >= first - timedelta(days=400),
                            Candle.ts <= last_close_at + timedelta(days=40)).delete(synchronize_session=False)
    for i, c in enumerate(closes):
        db.add(Candle(symbol=symbol, tf="1d", ts=first + timedelta(days=i), open=c, high=c * 1.01, low=c * 0.99, close=c))
    db.commit()


def _more(db, symbol, after_close_at, closes):
    from app.models.trading import Candle

    for i, c in enumerate(closes):
        db.add(Candle(symbol=symbol, tf="1d", ts=after_close_at + timedelta(days=i), open=c, high=c * 1.01,
                      low=c * 0.99, close=c))
    db.commit()


def _wipe(db):
    from app.models.trading import AssetReading

    db.query(AssetReading).delete(synchronize_session=False)
    db.commit()


# ── 1. the reading ────────────────────────────────────────────────────────────────────────────
def test_the_score_is_the_sum_of_two_witnesses_and_unknown_is_not_zero():
    from app.services.asset_reading import combine, score_text

    assert combine(1, 1)["score"] == 2 and combine(1, 1)["word"] == "BULLISH · both witnesses"
    assert combine(-1, -1)["score"] == -2 and combine(-1, -1)["tone"] == "bear"
    assert combine(1, 0)["score"] == 1 and combine(1, 0)["word"] == "BULLISH · macro only"
    assert combine(None, -1)["score"] == -1 and "price only" in combine(None, -1)["word"]
    assert "is not measured" in combine(None, -1)["text"] and combine(None, -1)["witnesses"] == 1
    c = combine(1, -1)
    assert c["score"] == 0 and c["word"] == "CONFLICT" and "macro bullish, price bearish" in c["text"]
    assert combine(0, 0)["word"] == "NO LEAN" and combine(0, None)["word"] == "NO LEAN"
    u = combine(None, None)
    assert u["score"] is None and u["word"] == "UNKNOWN" and "not 0" in u["text"]
    assert score_text(None) == "UNKNOWN" and score_text(0) == "0" and score_text(2) == "+2" and score_text(-1) == "-1"


def test_the_macro_witness_is_the_engines_word_or_nothing():
    from app.services.asset_reading import ASSETS, macro_witness

    spec = {s["asset"]: s for s in ASSETS}
    e = _engine()
    assert macro_witness(spec["USD"], e)["value"] == 1
    assert macro_witness(spec["GOLD"], e)["value"] == -1
    assert macro_witness(spec["SILVER"], e)["value"] == 0
    # a dollar pair: the DOLLAR's word turned to the pair's side, and it says so
    eur, jpy = macro_witness(spec["EURUSD"], e), macro_witness(spec["USDJPY"], e)
    assert eur["value"] == -1 and jpy["value"] == 1 and eur["one_sided"] and "DOLLAR leg only" in eur["why"]
    assert eur["word"] == "USD SUPPORTIVE"                       # the word is printed with its owner
    # no weights printed for the asset: NOT MEASURED, never borrowed from a neighbour
    for name in ("OIL", "US500", "BTC", "ETH"):
        w = macro_witness(spec[name], e)
        assert w["value"] is None and w["word"] == "NOT MEASURED" and "none is invented" in w["why"]
    # UNKNOWN, PRELIMINARY, and an engine that has not computed are no witness
    assert macro_witness(spec["US100"], e)["value"] is None
    p = macro_witness(spec["USD"], _engine(usd_prelim=True))
    assert p["value"] is None and "PRELIMINARY" in p["word"]
    assert macro_witness(spec["USD"], {"snap_ready": False})["value"] is None
    # Freshness Law: a snapshot older than an hour is STALE, and a stale word is not a witness
    old = macro_witness(spec["USD"], {**e, "snap_age_s": 3601})
    assert old["value"] is None and old["word"] == "STALE" and "60 min old" in old["why"]
    assert macro_witness(spec["USD"], {**e, "snap_age_s": 3600})["value"] == 1
    assert macro_witness(spec["USD"], None)["value"] is None


def test_the_price_witness_keeps_the_read_models_own_reason_for_unknown():
    from app.services.asset_reading import price_witness

    assert price_witness({"state": "UP", "bar_day": "d"})["value"] == 1
    assert price_witness({"state": "DOWN"})["value"] == -1
    assert price_witness({"state": "NO CLEAR TREND"})["value"] == 0
    stale = price_witness({"state": "UNKNOWN", "reason": "the newest closed daily bar is 9.0 days old"})
    assert stale["value"] is None and "9.0 days old" in stale["why"]
    twin = price_witness({"state": "UNKNOWN", "series_fault": "2 date(s) carry TWO daily bars", "reason": "withheld"})
    assert twin["value"] is None and "TWO daily bars" in twin["why"]
    assert price_witness(None)["value"] is None


def test_every_area_he_named_is_listed_and_an_area_without_a_source_says_so():
    from app.services.asset_reading import ASSETS, COVERAGE

    assert len(COVERAGE) == 17 and {s for _, s, _ in COVERAGE} == {"MEASURED", "PARTLY", "NO SOURCE"}
    by = {a: s for a, s, _ in COVERAGE}
    for area in ("Gold and Silver ETF flows", "Bitcoin and Ethereum ETF flows", "Crypto liquidations and derivatives",
                 "Global central banks"):
        assert by[area] == "NO SOURCE"
    assert [s["asset"] for s in ASSETS] == ["USD", "EURUSD", "GBPUSD", "USDJPY", "GOLD", "SILVER", "OIL", "US100",
                                            "US500", "BTC", "ETH"]


# ── 2. the record ─────────────────────────────────────────────────────────────────────────────
def test_outcome_flat_first_then_no_call_then_hit_or_miss():
    from app.services.asset_reading import FLAT, HIT, MISS, NO_CALL, outcome_of

    assert outcome_of(2, 0.10, 1.0) == FLAT and outcome_of(0, -0.20, 1.0) == FLAT      # inside a quarter of the ATR
    assert outcome_of(0, 0.60, 1.0) == NO_CALL and outcome_of(None, -0.60, 1.0) == NO_CALL
    assert outcome_of(1, 0.60, 1.0) == HIT and outcome_of(-2, -0.60, 1.0) == HIT
    assert outcome_of(1, -0.60, 1.0) == MISS and outcome_of(-1, 0.60, 1.0) == MISS


def test_one_row_per_closed_daily_bar_written_once_and_scored_once(client):
    from app.models.trading import AssetReading
    from app.services import asset_reading as ar

    up = [100 + i for i in range(80)]                       # rising closes: a clean daily series
    with SessionLocal() as db:
        _wipe(db)
        _bars(db, "GOLD", CLOSE, [1000 + 5 * i for i in range(80)])
        _bars(db, "DXY", CLOSE, up)
        # ten minutes after the close the newest bar is not read yet (its last push may still be on the way)
        early = ar.record_due(db, CLOSE + timedelta(minutes=10), engine=_engine())
        rows = db.query(AssetReading).all()
        assert early["written"] == len(rows) and all(r.bar_ts.replace(tzinfo=UTC) == CLOSE - timedelta(days=2) for r in rows)
        _wipe(db)
        now = CLOSE + timedelta(minutes=45)
        res = ar.record_due(db, now, engine=_engine())
        rows = {r.asset: r for r in db.query(AssetReading).all()}
        # only the two series that exist were written; every other asset says why it was not
        assert res["written"] == 2 and set(rows) == {"GOLD", "USD"}
        assert "closed daily bars stored" in res["skipped"]["EURUSD"] and "BTC" in res["skipped"]
        g, u = rows["GOLD"], rows["USD"]
        assert g.bar_ts.replace(tzinfo=UTC) == CLOSE - timedelta(days=1) and g.late is False
        assert g.ref_close == 1395.0 and g.symbol == "GOLD" and u.symbol == "DXY" and g.atr_pct > 0
        assert g.macro == -1 and u.macro == 1                               # the engine's words, as handed in
        assert g.score == (g.macro or 0) + (g.price or 0) if g.price is not None else g.score == g.macro
        assert g.inputs["model_version"].startswith("asset-reading-v1@") and "scoring_rule" in g.inputs
        assert [c["area"] for c in g.inputs["context"]] == ["Positioning (COT)", "Market pressure", "News", "Calendar"]
        assert g.h1_outcome is None and g.h5_outcome is None
        # the same bar is never written twice
        assert ar.record_due(db, now + timedelta(minutes=20), engine=_engine())["written"] == 0
        assert db.query(AssetReading).count() == 2
        # nothing is scored before a later bar has closed
        assert ar.score_due(db, now + timedelta(hours=5)) == 0
        _more(db, "GOLD", CLOSE, [1390.0, 1391, 1392, 1393, 1300.0])        # bar 1: -0.36 %; bar 5: -6.8 %
        _more(db, "DXY", CLOSE, [179.5, 180, 181, 182, 190.0])              # bar 1: +0.28 %; bar 5: +6.1 %
        assert ar.score_due(db, CLOSE + timedelta(days=1, hours=1)) == 2    # the next bar, for both
        db.expire_all()
        g = db.query(AssetReading).filter_by(asset="GOLD").one()
        assert g.h1_close == 1390.0 and round(g.h1_move_pct, 2) == -0.36 and g.h5_outcome is None
        assert g.h1_bar_ts.replace(tzinfo=UTC) == CLOSE
        assert ar.score_due(db, CLOSE + timedelta(days=1, hours=2)) == 0    # filled once
        assert ar.score_due(db, CLOSE + timedelta(days=5, hours=1)) == 2    # the fifth bar
        db.expire_all()
        g = db.query(AssetReading).filter_by(asset="GOLD").one()
        u = db.query(AssetReading).filter_by(asset="USD").one()
        assert g.h5_close == 1300.0 and u.h5_close == 190.0
        for r in (g, u):
            want = ar.outcome_of(r.score, r.h5_move_pct, r.atr_pct)
            assert r.h5_outcome == want and r.h5_outcome in (ar.HIT, ar.MISS, ar.NO_CALL)
        # gold fell 6.8 % over five bars: a bearish gold reading was right, a bullish one wrong
        if g.score:
            assert g.h5_outcome == (ar.HIT if g.score < 0 else ar.MISS)
        _wipe(db)


def test_a_reading_written_long_after_the_close_is_late_and_counted_nowhere(client):
    from app.models.trading import AssetReading
    from app.services import asset_reading as ar

    with SessionLocal() as db:
        _wipe(db)
        _bars(db, "GOLD", CLOSE, [1000 + 5 * i for i in range(80)])
        ar.record_due(db, CLOSE + timedelta(hours=5), engine=_engine())
        g = db.query(AssetReading).filter_by(asset="GOLD").one()
        assert g.late is True
        _more(db, "GOLD", CLOSE, [1500.0])
        ar.score_due(db, CLOSE + timedelta(days=1, hours=1))
        s = ar.summary(db)["GOLD"]
        assert s["rows"] == 1 and s["late"] == 1 and s["h1"]["n"] == 0 and s["h1"]["verdict"] == "NO RECORD"
        _wipe(db)


# ── 3. the scoreboard ─────────────────────────────────────────────────────────────────────────
def _row(i, score, move, late=False, h5=None):
    from app.services.asset_reading import outcome_of

    ts = datetime(2011, 1, 3, tzinfo=UTC) + timedelta(days=i)
    return {"bar_ts": ts, "late": late, "score": score,
            "h1_outcome": outcome_of(score, move, 1.0), "h1_move_pct": move, "h1_bar_ts": ts + timedelta(days=1),
            "h5_outcome": outcome_of(score, h5 if h5 is not None else move, 1.0),
            "h5_move_pct": h5 if h5 is not None else move, "h5_bar_ts": ts + timedelta(days=5)}


def test_hits_stand_beside_what_coincidence_would_have_given():
    from app.services.asset_reading import judge

    # an asset that rose on 8 of 10 bars; the reading was bullish every time: 8 of 10 "hits" and ZERO skill
    rows = [_row(i, 1, 0.8 if i < 8 else -0.8) for i in range(10)]
    j = judge(rows, "h1")
    assert j["n"] == 10 and j["hits"] == 8 and j["coincidence_hits"] == 8.0 and j["coincidence_pct"] == 80.0
    assert j["verdict"].startswith("UNPROVEN") and "under 20 is luck" in j["verdict"]
    # bearish on the two bars it fell and silent on the rest: 2 of 2, coincidence would have given 0.4
    rows = [_row(i, 0, 0.8) for i in range(8)] + [_row(8, -1, -0.8), _row(9, -1, -0.8)]
    j = judge(rows, "h1")
    assert j["n"] == 2 and j["hits"] == 2 and j["coincidence_hits"] == 0.4 and j["no_call"] == 8
    assert j["cells"]["bearish"] == {"n": 2, "hits": 2} and j["cells"]["bullish"] == {"n": 0, "hits": 0}


def test_twenty_calls_get_a_verdict_and_it_is_against_coincidence_not_against_fifty_percent():
    from app.services.asset_reading import judge

    # 24 bullish calls on an asset that rose on 18 of 24 bars: 75 % hits, 75 % by coincidence
    j = judge([_row(i, 1, 0.8 if i % 4 else -0.8) for i in range(24)], "h1")
    assert j["n"] == 24 and j["hit_pct"] == 75.0 and j["coincidence_pct"] == 75.0
    assert j["verdict"].startswith("CANNOT SEPARATE from coincidence") and "preliminary" in j["verdict"]
    # the reading turned with the asset: 40 calls, all right, while the asset went up on half the bars
    j = judge([_row(i, 1 if i % 2 else -1, 0.8 if i % 2 else -0.8) for i in range(40)], "h1")
    assert j["n"] == 40 and j["hits"] == 40 and j["coincidence_pct"] == 50.0
    assert j["verdict"].startswith("ABOVE COINCIDENCE") and j["wilson"][0] > 50.0
    # ... and always wrong reads BELOW
    j = judge([_row(i, -1 if i % 2 else 1, 0.8 if i % 2 else -0.8) for i in range(40)], "h1")
    assert j["verdict"].startswith("BELOW COINCIDENCE")
    # a hundred calls drop the word "preliminary"
    j = judge([_row(i, 1 if i % 2 else -1, 0.8 if i % 2 else -0.8) for i in range(120)], "h1")
    assert j["verdict"] == "ABOVE COINCIDENCE"


def test_flat_late_and_overlapping_windows_are_not_counted():
    from app.services.asset_reading import judge

    rows = [_row(0, 1, 0.1), _row(1, 1, 0.9, late=True), _row(2, 1, 0.9)]
    j = judge(rows, "h1")
    assert j["n"] == 1 and j["flat"] == 1 and j["hits"] == 1
    # ten daily rows, five-bar windows: bars 0 and 5 are the only two that do not overlap
    j5 = judge([_row(i, 1, 0.9) for i in range(10)], "h5")
    assert j5["n"] == 2
    assert judge([], "h1")["verdict"] == "NO RECORD" and judge([], "h1")["wilson"] is None


# ── 4. nothing that can plan, gate or send reads it ───────────────────────────────────────────
def _imports(path: Path) -> set[str]:
    names = set()
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module)
            names.update(f"{node.module}.{a.name}" for a in node.names)
        elif isinstance(node, ast.Import):
            names.update(a.name for a in node.names)
    return names


def test_the_reading_has_two_readers_and_imports_nothing_that_decides():
    readers = set()
    for top in ("app", "agents", "investplan", "cryptohunter", "stockhunter", "turning_point", "scripts"):
        for path in (ROOT / top).rglob("*.py"):
            rel = str(path.relative_to(ROOT))
            text = path.read_text()
            if rel != "app/services/asset_reading.py" and ("services.asset_reading" in text
                                                           or "import asset_reading" in text):
                readers.add(rel)
    assert readers == {"app/routers/evidence_board.py", "app/services/sweeper.py"}, readers
    for path in (ROOT / "app/templates").rglob("*.html"):
        if "asset_reading" in path.read_text() or "asset-reading" in path.read_text():
            assert path.name in ("_asset_reading.html", "_market_intel.html"), path
    mine = _imports(ROOT / "app/services/asset_reading.py")
    # a part of an imported name may not BE one of these, nor CONTAIN one of those
    whole = {"planner", "risk", "desk", "autonomous", "algo", "tt", "notify", "telegram", "anthropic", "openai"}
    inside = ("decision", "bridge", "executor", "dispatch", "lane", "mt5", "order", "ai_")
    for name in mine:
        for part in name.split("."):
            assert part not in whole and not any(b in part for b in inside), name
    src = (ROOT / "app/services/asset_reading.py").read_text()
    assert "db.delete(" not in src and "requests" not in mine and "httpx" not in mine
    # the row has nothing to execute with
    from app.models.trading import AssetReading

    cols = set(AssetReading.__table__.columns.keys())
    assert not cols & {"lot", "lots", "volume", "ticket", "order_id", "account_id", "user_id", "sl", "tp", "entry"}
    assert not AssetReading.__table__.foreign_keys


def test_the_sweeper_runs_the_record_on_its_own_session_and_a_fault_costs_that_step_only():
    src = (ROOT / "app/services/sweeper.py").read_text()
    i = src.index("from app.services.asset_reading import maybe_run")
    block = src[i - 400:i + 500]
    assert "SessionLocal" in block and "adb.close()" in block and "except Exception" in block
    assert 'log.exception("asset reading record failed")' in block


def test_the_record_pass_is_paced_and_swallows_its_own_fault(client, monkeypatch):
    from app.services import asset_reading as ar

    with SessionLocal() as db:
        monkeypatch.setattr(ar, "_last_run", {"at": -1e12})
        first = ar.maybe_run(db, now=datetime(2009, 1, 7, 12, tzinfo=UTC))
        assert first is not None and first["written"] == 0            # 2009: no bars at all, nothing written
        assert ar.maybe_run(db, now=datetime(2009, 1, 7, 12, tzinfo=UTC)) is None      # inside the ten minutes

        def boom(*a, **k):
            raise RuntimeError("store offline")

        monkeypatch.setattr(ar, "score_due", boom)
        out = ar.maybe_run(db, force=True)
        assert out["fault"] is True and out["written"] == 0


# ── 5. the page ───────────────────────────────────────────────────────────────────────────────
def test_the_page_shows_ten_boxes_and_eleven_readings_and_the_feed_is_unchanged(client, user_client):
    r = user_client.get("/evidence-board")
    assert r.status_code == 200
    html = r.text
    assert html.count('class="intel-box') == 6 and html.count('class="reading-box') == 4
    assert "Quick view — 10 boxes" in html
    for key in ("positioning", "pressure", "structure", "tested"):
        assert f'data-box="{key}"' in html
    assert html.count('class="asset-reading') == 11 and "One reading per asset" in html
    assert "UNTESTED until its record says otherwise" in html and "gives no point" in html
    assert "not a signal" in html and "coincidence" in html
    assert "NO SOURCE" in html and "Gold and Silver ETF flows" in html
    # what is the same for every asset (news, calendar) is said ONCE, above the table, not eleven times
    assert html.count("the same for every asset") == 1 and html.count("silence is not calm") <= 2
    # the word rule of the page (5.197) still holds for the new part
    new_part = html[html.index('id="reading"'):html.index('id="intel"')]
    assert "probability" not in new_part
    # the panel handed to the bot side's research layer carries none of it
    body = client.get("/api/v1/evidence/board", headers=H).json()
    assert len(body["intel"]["boxes"]) == 6 and "reading" not in body and "asset_reading" not in str(body)


def test_a_fault_in_the_new_part_is_said_and_the_board_still_answers(client, user_client, monkeypatch):
    from app.services import asset_reading

    def boom(*a, **k):
        raise RuntimeError("daily bars offline")

    monkeypatch.setattr(asset_reading, "readings", boom)
    r = user_client.get("/evidence-board")
    assert r.status_code == 200 and "daily bars offline" in r.text
    assert r.text.count('class="intel-box') == 6 and 'class="reading-box' not in r.text
    assert "Quick view — 6 boxes" in r.text


def test_a_context_area_that_faults_is_unknown_and_the_witnesses_still_stand(client, monkeypatch):
    from app.services import asset_reading as ar

    def boom(*a, **k):
        raise RuntimeError("cftc table offline")

    monkeypatch.setattr(ar, "_cot_context", boom)
    with SessionLocal() as db:
        out = ar.readings(db, CLOSE, engine=_engine(), news=None)
    assert any("positioning unavailable" in f and "cftc table offline" in f for f in out["faults"])
    gold = {x["asset"]: x for x in out["rows"]}["GOLD"]
    assert gold["macro"]["value"] == -1                                  # the witness is untouched
    assert {c["area"]: c for c in gold["context"]}["Positioning (COT)"]["state"] == "NOT TRACKED"


def test_context_never_adds_a_point(client, monkeypatch):
    from app.services import asset_reading as ar

    loud = {"GOLD": {"state": "FRESH", "text": "NET LONG · BUILDING · EXTREME HIGH", "age_days": 3,
                     "caution": "positioning is at an extreme of its own record"}}
    quiet = {"GOLD": {"state": "FRESH", "text": "NET LONG · STEADY · MID-RANGE", "age_days": 3, "caution": ""}}
    with SessionLocal() as db:
        monkeypatch.setattr(ar, "_cot_context", lambda db, now: loud)
        a = {x["asset"]: x for x in ar.readings(db, CLOSE, engine=_engine(), with_record=False)["rows"]}["GOLD"]
        monkeypatch.setattr(ar, "_cot_context", lambda db, now: quiet)
        b = {x["asset"]: x for x in ar.readings(db, CLOSE, engine=_engine(), with_record=False)["rows"]}["GOLD"]
    assert a["score"] == b["score"] and a["word"] == b["word"]
    assert any("extreme" in c for c in a["cautions"]) and not any("extreme" in c for c in b["cautions"])


# ── 6. each scorer judges its own rule ────────────────────────────────────────────────────────
def _engine_calls(db, now):
    from app.models.trading import Candle, MacroPrediction
    from app.services import macro_engine as me

    db.query(MacroPrediction).filter(MacroPrediction.made_at == now).delete(synchronize_session=False)
    for sym, px, k in (("DXY", 100.0, 1.02), ("GOLD", 2000.0, 1.03)):
        db.query(Candle).filter(Candle.symbol == sym, Candle.tf == "1d", Candle.ts >= now - timedelta(days=2),
                                Candle.ts <= now + timedelta(days=9)).delete(synchronize_session=False)
        db.add(Candle(symbol=sym, tf="1d", ts=now - timedelta(days=1), open=px, high=px, low=px, close=px))
        db.add(Candle(symbol=sym, tf="1d", ts=now + timedelta(days=7), open=px, high=px, low=px, close=px * k))
    db.commit()
    fake = {"assets": {"USD": {"word": "SUPPORTIVE", "score": 40.0, "completeness": 0.8, "why": "t"},
                       "GOLD": {"word": "HEADWIND", "score": -30.0, "completeness": 0.6, "why": "t"},
                       "SILVER": {"word": "BALANCED", "score": 2.0, "completeness": 0.6, "why": "t"},
                       "US100": {"word": "UNKNOWN", "score": None, "completeness": 0.0, "why": "t"}},
            "layers": {"economic_assessment": {}, "data_completeness": {"pct": 50}}}
    assert me.record_calls(db, fake, now=now) == 4


def test_the_dollar_calls_scorer_leaves_the_engines_calls_alone(client):
    from app.models.trading import MacroPrediction
    from app.services import macro_engine as me
    from app.services import macro_scorecard as ms

    now = datetime(2012, 3, 6, tzinfo=UTC)
    with SessionLocal() as db:
        _engine_calls(db, now)
        later = now + timedelta(days=7, hours=1)
        ms.score_due(db, later)                 # the macro page calls THIS one first
        rows = db.query(MacroPrediction).filter(MacroPrediction.made_at == now).all()
        assert len(rows) == 4 and all(r.outcome == "PENDING" for r in rows), "the dollar call's scorer took them"
        assert me.score_due(db, later) >= 4
        by = {r.rule.split(":")[1]: r for r in db.query(MacroPrediction).filter(MacroPrediction.made_at == now).all()}
        # DXY +2 % on an UP call is a HIT; gold +3 % on a DOWN call is a MISS — each against its own instrument
        assert by["USD"].outcome == "HIT" and by["USD"].outcome_note.startswith("DXY moved +2.00% over 7 days")
        assert by["GOLD"].outcome == "MISS" and by["GOLD"].outcome_note.startswith("GOLD moved +3.00% over 7 days")
        assert not any(me.misjudged(r) for r in by.values())
        db.query(MacroPrediction).filter(MacroPrediction.made_at == now).delete(synchronize_session=False)
        db.commit()


def test_a_row_the_wrong_scorer_judged_is_counted_nowhere_until_it_is_scored_again(client):
    from app.models.trading import MacroPrediction
    from app.services import macro_engine as me

    now = datetime(2012, 5, 8, tzinfo=UTC)
    with SessionLocal() as db:
        _engine_calls(db, now)
        rows = {r.rule.split(":")[1]: r for r in db.query(MacroPrediction).filter(MacroPrediction.made_at == now).all()}
        # what the box holds from before 5.325, word for word as the run of 2 Jan 2027 printed it
        rows["USD"].outcome, rows["USD"].outcome_note = "MISS", "DXY moved +2.00% over the horizon · DXY 1d close of 15 May 2012"
        rows["GOLD"].outcome, rows["GOLD"].outcome_note = "HIT", "DXY moved -94.90% over the horizon · DXY 1d close of 15 May 2012"
        rows["SILVER"].outcome = "UNSCORABLE"
        rows["SILVER"].outcome_note = "the call was NEUTRAL; a non-directional call has nothing to be right or wrong about"
        rows["US100"].outcome, rows["US100"].outcome_note = "FLAT", "DXY moved +0.05%, inside the ±0.15% noise band — neither hit nor miss"
        db.commit()
        assert all(me.misjudged(r) for r in rows.values())
        before = me.track_record(db)
        assert before["USD"]["misjudged"] >= 1 and before["GOLD"]["misjudged"] >= 1
        dry = me.rescore_misjudged(db)
        mine = {c["rule"].split(":")[1]: c for c in dry["changes"] if c["made_at"].startswith("2012-05-08")}
        assert dry["applied"] is False and mine["USD"]["was"] == "MISS" and mine["USD"]["now"] == "HIT"
        assert mine["GOLD"]["was"] == "HIT" and mine["GOLD"]["now"] == "MISS"
        assert mine["SILVER"]["now"] == "UNSCORABLE" and mine["US100"]["now"] == "UNSCORABLE"
        db.expire_all()
        assert db.query(MacroPrediction).filter(MacroPrediction.made_at == now,
                                                MacroPrediction.rule == "macro-engine-v1:USD").one().outcome == "MISS"
        done = me.rescore_misjudged(db, apply=True)
        assert done["applied"] is True
        db.expire_all()
        after = {r.rule.split(":")[1]: r for r in db.query(MacroPrediction).filter(MacroPrediction.made_at == now).all()}
        assert after["USD"].outcome == "HIT" and after["GOLD"].outcome == "MISS"
        assert "re-scored 5.325" in after["USD"].outcome_note and not any(me.misjudged(r) for r in after.values())
        assert me.rescore_misjudged(db)["rows"] == 0                      # nothing left to judge again
        db.query(MacroPrediction).filter(MacroPrediction.made_at == now).delete(synchronize_session=False)
        db.commit()


def test_the_macro_page_scores_each_call_by_its_own_rule():
    src = (ROOT / "app/services/macro_scorecard.py").read_text()
    body = src[src.index("def score_due("):src.index("def accuracy(")]
    assert "MacroPrediction.rule == PREDICTION_RULE" in body


# ── the release ───────────────────────────────────────────────────────────────────────────────
def test_the_new_table_ships_with_its_migration_note():
    from app.database import Base

    assert "asset_readings" in Base.metadata.tables
    log = (ROOT / "docs/CHANGELOG.md").read_text()
    entry = log[log.index("## 5.325"):log.index("## 5.324")]
    assert "asset_readings" in entry and "create_all" in entry and "ALTER" in entry
    assert "What it is NOT" in entry and "macro_scorecard.score_due" in entry
