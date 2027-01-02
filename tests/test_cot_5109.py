"""v5.109 — 📊 CFTC Commitments of Traders on the external page and on the
alignment card's CURRENT EVIDENCE line: positioning as DATA, never a view
or a direction. The parser reads the CFTC's documented field names and
names the ones it cannot find; the store is append-only per week; the
pull records failures; freshness is weekly; an admin can paste rows; no
decider imports the module; and the macro-pressure row's ABSENT wording
reads v7 rows only and says when a stamp is in the future.
"""
import ast
import pathlib
from datetime import datetime, timedelta, timezone

from tests.conftest import page_content

H = {"X-Brain-Secret": "test-brain-secret"}
ROOT = pathlib.Path(__file__).resolve().parent.parent


def _disagg(market, date, oi, mml, mms, pml, pms, code="088691"):
    return {"market_and_exchange_names": market, "report_date_as_yyyy_mm_dd": f"{date}T00:00:00.000",
            "cftc_contract_market_code": code, "open_interest_all": str(oi),
            "m_money_positions_long_all": str(mml), "m_money_positions_short_all": str(mms),
            "prod_merc_positions_long": str(pml), "prod_merc_positions_short": str(pms),
            "swap_positions_long_all": "1", "swap__positions_short_all": "2", "change_in_open_interest_all": "0"}


def _tff(market, date, oi, lml, lms, aml, ams, code="133741"):
    return {"market_and_exchange_names": market, "report_date_as_yyyy_mm_dd": f"{date}T00:00:00.000",
            "cftc_contract_market_code": code, "open_interest_all": str(oi),
            "lev_money_positions_long_all": str(lml), "lev_money_positions_short_all": str(lms),
            "asset_mgr_positions_long_all": str(aml), "asset_mgr_positions_short_all": str(ams)}


def _wipe(db):
    from app.models.trading import CotReport

    db.query(CotReport).delete(synchronize_session=False)
    db.commit()


def test_parse_reads_the_documented_fields_filters_the_contracts_and_names_what_it_cannot_find():
    from app.services.cot import instrument_of, parse_rows

    assert instrument_of("disagg", "GOLD - COMMODITY EXCHANGE INC.") == "GOLD"
    assert instrument_of("disagg", "SILVER - COMMODITY EXCHANGE INC.") == "SILVER"
    assert instrument_of("tff", "BITCOIN - CHICAGO MERCANTILE EXCHANGE") == "BTC"
    assert instrument_of("tff", "MICRO BITCOIN - CHICAGO MERCANTILE EXCHANGE") == "", "the micro contract is not the one"
    assert instrument_of("disagg", "COPPER- #1 - COMMODITY EXCHANGE INC.") == ""
    rows, notes = parse_rows("disagg", [
        _disagg("GOLD - COMMODITY EXCHANGE INC.", "2026-09-30", 450000, 180000, 40000, 30000, 190000),
        _disagg("COPPER- #1 - COMMODITY EXCHANGE INC.", "2026-09-30", 1, 1, 1, 1, 1, code="085692"),
        {"market_and_exchange_names": "SILVER - COMMODITY EXCHANGE INC.", "report_date_as_yyyy_mm_dd": "2026-09-30T00:00:00.000",
         "cftc_contract_market_code": "084691", "open_interest_all": "150000"},         # the speculative keys missing
    ])
    assert [r["instrument"] for r in rows] == ["GOLD", "SILVER"]
    g = rows[0]
    assert g["open_interest"] == 450000 and g["spec_long"] == 180000 and g["spec_short"] == 40000 and g["comm_long"] == 30000
    assert g["spec_class"] == "managed money" and g["comm_class"] == "producer/merchant" and g["raw"]["swap_positions_long_all"] == "1"
    s = rows[1]
    assert s["spec_long"] is None and s["spec_short"] is None, "a figure not found is None, never 0"
    assert notes and "m_money_positions_long_all" in notes[0] and "UNKNOWN" in notes[0], notes
    rows, notes = parse_rows("tff", [_tff("BITCOIN - CHICAGO MERCANTILE EXCHANGE", "2026-09-30", 30000, 9000, 12000, 7000, 2000)])
    assert rows[0]["instrument"] == "BTC" and rows[0]["spec_class"] == "leveraged funds" and rows[0]["spec_short"] == 12000 and notes == []


def test_the_pull_stores_append_only_computes_week_on_week_from_our_rows_and_records_failures(client):
    from app.database import SessionLocal
    from app.models.platform import WebhookLog
    from app.services.cot import board, freshness, history, line, pull_all

    now = datetime(2026, 10, 3, 20, 0, tzinfo=timezone.utc)

    def fake_fetch(ds):
        if ds == "disagg":
            return [_disagg("GOLD - COMMODITY EXCHANGE INC.", "2026-09-30", 450000, 180000, 40000, 30000, 190000),
                    _disagg("GOLD - COMMODITY EXCHANGE INC.", "2026-09-23", 440000, 170000, 42000, 31000, 185000),
                    _disagg("SILVER - COMMODITY EXCHANGE INC.", "2026-09-30", 150000, 60000, 20000, 10000, 70000, code="084691")], ""
        return [], "HTTP 503"

    db = SessionLocal()
    try:
        _wipe(db)
        out = pull_all(db, now, fetch=fake_fetch)
        assert out["rows"] == 3 and out["stored"] == 3 and out["failed"] == ["tff: HTTP 503"] and "fault" not in out
        out = pull_all(db, now, fetch=fake_fetch)
        assert out["stored"] == 0 and out["duplicate"] == 3, "a known week is a duplicate, never rewritten"
        lg = db.query(WebhookLog).filter_by(source="app", endpoint="/cot/pull").order_by(WebhookLog.id.desc()).first()
        assert lg is not None and lg.payload["rule"] == "cot-v1" and lg.payload["duplicate"] == 3
        h = history(db, "GOLD")
        assert [r["report_date"].date().isoformat() for r in h] == ["2026-09-30", "2026-09-23"]
        assert h[0]["spec_net"] == 140000 and h[0]["spec_net_change"] == 12000 and h[0]["oi_change"] == 10000 and h[0]["comm_net"] == -160000
        assert h[1]["spec_net_change"] is None, "the oldest stored week has no earlier witness"
        assert freshness(h[0]["report_date"], now)["state"] == "FRESH"
        assert freshness(h[0]["report_date"], now + timedelta(days=12))["state"] == "STALE"
        assert freshness(None, now)["state"] == "UNKNOWN"
        ln = line(db, "GOLD", now)
        assert ln.startswith("COT GOLD as of 2026-09-30 · DATA STATUS FRESH REPORT · MARKET AGE ") and "SIGNAL STATUS NONE · alignment contribution 0" in ln
        assert "managed money net +140,000 (w/w +12,000, 100th percentile of 2 weeks — too few weeks to lean on)" in ln
        assert "producer/merchant NET SHORT -160,000" in ln and "OI 450,000" in ln and "descriptive only, never a direction" in ln
        # every CFTC category of the report, as named, from the verbatim row; absent ones UNKNOWN, never invented
        cats = {c["name"]: c for c in h[0]["categories"]}
        assert list(cats) == ["producer/merchant", "swap dealers", "managed money", "other reportables", "nonreportable"]
        assert cats["producer/merchant"]["net"] == -160000 and cats["producer/merchant"]["net_change"] == -6000, "read from prod_merc_positions_long (no _all)"
        assert cats["swap dealers"]["long"] == 1 and cats["swap dealers"]["short"] == 2 and cats["swap dealers"]["net"] == -1
        assert cats["other reportables"]["long"] is None and cats["nonreportable"]["present"] is False
        assert h[0]["published_at"].isoformat().startswith("2026-10-02T19:30") and h[0]["fetched_at"] is not None and h[0]["report_age_days"] >= 0
        assert h[0]["dataset_id"] == "kh3c-gbw2" and h[1]["spec_pct"]["label"] == "100th percentile of 1 weeks — too few weeks to lean on"
        assert "never a direction" in ln and "BULLISH" not in ln and "BEARISH" not in ln
        assert "UNKNOWN — no report stored" in line(db, "BTC", now) and "no CFTC contract tracked" in line(db, "EURUSD", now)
        b = board(db, "", now)
        assert [i["instrument"] for i in b["instruments"]] == ["GOLD", "SILVER", "BTC", "ETH"]
        assert b["instruments"][2]["freshness"]["state"] == "UNKNOWN" and b["instruments"][0]["rows"][0]["spec_net"] == 140000
    finally:
        _wipe(db)
        db.close()


def test_the_external_page_and_the_alignment_card_show_positioning_as_numbers_only(client, user_client, admin_client):
    from app.database import SessionLocal
    from app.services.alignment import evidence_alignment
    from app.services.cot import store, parse_rows

    now = datetime.now(timezone.utc)
    wk = (now - timedelta(days=3)).date().isoformat()
    db = SessionLocal()
    try:
        _wipe(db)
        rows, _ = parse_rows("tff", [_tff("BITCOIN - CHICAGO MERCANTILE EXCHANGE", wk, 30000, 9000, 12000, 7000, 2000)])
        store(db, rows, now=now)
        a = evidence_alignment(db, "BTC", now=now, lane="swing")
        assert a["current"]["cot"]["line"].startswith(f"COT BTC as of {wk} · DATA STATUS FRESH REPORT") and "leveraged funds net -3,000" in a["current"]["cot"]["line"]
        assert "alignment contribution 0" in a["current"]["cot"]["line"]
        assert all(s["kind"] != "cot" for s in a["sources"]), "positioning is never a counted source"
        for lane in ("scalp", "intraday", "session"):
            a = evidence_alignment(db, "BTC", now=now, lane=lane)
            assert "weekly background evidence" in a["current"]["cot"]["line"] and "-3,000" not in a["current"]["cot"]["line"], \
                "weekly positioning never reaches the entry-timing lanes"
        a = evidence_alignment(db, "EURUSD", now=now, lane="swing")
        assert a["current"]["cot"] is None, "no CFTC contract tracked: no line, no guess"
    finally:
        db.close()
    page = user_client.get("/external?symbol=BTC").text
    t = page_content(page)
    assert "CFTC COMMITMENTS OF TRADERS" in t and "POSITIONING DATA — NOT A VIEW, NOT A DIRECTION" in t
    assert "leveraged funds" in t and "-3,000" in t and "asset manager/institutional" in t and "percentile" in t and "Paste CFTC API rows" not in t
    assert "trader category (CFTC's)" in t and "w/w net change" in t and "DATA STATUS" in t and "SIGNAL STATUS" in t and "NONE" in t
    assert "ALIGNMENT CONTRIBUTION" in t and "published (scheduled)" in t and "ingested" in t and "dealer/intermediary" in t
    # an admin pastes the API rows by hand (the build box cannot reach cftc.gov; the server may not either)
    body = {"dataset": "disagg", "rows_json": '[' + __import__("json").dumps(
        _disagg("SILVER - COMMODITY EXCHANGE INC.", wk, 150000, 60000, 20000, 10000, 70000, code="084691")) + ']'}
    assert user_client.post("/external/cot", data=body, follow_redirects=False).status_code == 403
    r = admin_client.post("/external/cot", data=body, follow_redirects=False)
    assert r.status_code == 303 and "parsed%201" in r.headers["location"] and "stored%201" in r.headers["location"]
    page = admin_client.get("/external?symbol=SILVER").text
    assert "typed by user" in page and "Paste CFTC API rows" in page and "+40,000" in page
    db = SessionLocal()
    try:
        _wipe(db)
    finally:
        db.close()


def test_the_pull_cadence_is_twelve_hours_never_overlapping_and_has_an_off_switch(monkeypatch):
    from app.config import get_settings
    from app.services import cot

    cot._state.update({"last_started": None, "running": False})
    t0 = datetime(2026, 10, 3, 0, 0, tzinfo=timezone.utc)
    assert cot.maybe_pull(t0, run=False) == "disabled", "the test environment keeps the thread off (conftest)"
    monkeypatch.setattr(get_settings(), "cot_pull_in_app", True, raising=False)
    assert cot.maybe_pull(t0, run=False) == "started"
    assert cot.maybe_pull(t0 + timedelta(hours=6), run=False) == "skipped"
    assert cot.maybe_pull(t0 + timedelta(hours=13), run=False) == "started"
    cot._state["running"] = True
    assert cot.maybe_pull(t0 + timedelta(hours=30), run=False) == "running"
    cot._state["running"] = False
    monkeypatch.setattr(get_settings(), "cot_pull_in_app", False, raising=False)
    assert cot.maybe_pull(t0 + timedelta(hours=48), run=False) == "disabled"


def test_the_macro_pressure_row_reads_v7_rows_only_and_says_when_a_stamp_is_in_the_future(client):
    from app.database import SessionLocal
    from app.models.user import utcnow
    from app.services.alignment import evidence_alignment

    now = utcnow()
    # a v18 row for the symbol is not a v7 row: it must not be counted as "scanned"
    assert client.post("/webhooks/brain/decision", headers=H, json={
        "kind": "decision", "signal_id": "CLK-18", "system": "v18", "symbol": "CLOCKX", "direction": "BUY",
        "status": "approved", "reason": "fixture", "ts": now.isoformat()}).status_code == 200
    db = SessionLocal()
    try:
        by = {s["name"]: s for s in evidence_alignment(db, "CLOCKX", now=now)["sources"]}
        assert "no v7 decision rows for CLOCKX at all" in by["macro pressure (v7 news-evidence-v1)"]["why_not"]
        # a v7 row stamped three hours ahead of the platform clock: said, never corrected
        assert client.post("/webhooks/brain/decision", headers=H, json={
            "kind": "v7_decision", "signal_id": "CLK-7", "system": "v7", "symbol": "CLOCKX", "direction": "SELL",
            "status": "rejected", "reason": "fixture", "ts": (now + timedelta(hours=3)).isoformat()}).status_code == 200
        by = {s["name"]: s for s in evidence_alignment(db, "CLOCKX", now=now)["sources"]}
        w = by["macro pressure (v7 news-evidence-v1)"]["why_not"]
        assert "1 v7 rows scanned" in w and "3.0h IN THE FUTURE" in w and "clock fault" in w and "-3.0h" not in w
    finally:
        db.close()


def test_the_cot_module_names_no_decider_and_no_decider_imports_it():
    src = (ROOT / "app/services/cot.py").read_text()
    tree = ast.parse(src)
    imps = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
    assert {i for i in imps if i.startswith("app.")} <= {"app.models.trading", "app.services.market_time", "app.models.platform",
                                                        "app.database", "app.config"}, imps
    names = {n.id.lower() for n in ast.walk(tree) if isinstance(n, ast.Name)} | \
            {n.attr.lower() for n in ast.walk(tree) if isinstance(n, ast.Attribute)}
    for word in ("bullish", "bearish", "signal", "lane", "planner", "council", "slot", "executor", "dispatch", "order_send"):
        assert word not in names, word
    readers = set()
    for path in (ROOT / "app").rglob("*.py"):
        rel = str(path.relative_to(ROOT))
        if "services.cot import" in path.read_text() or "services import cot" in path.read_text():
            readers.add(rel)
    # v5.202 — the pinned sentence is now "nothing that can reach an executor reads it; the research
    # layer records it" (Shyam's delegation, 2026-11-18). `api_evidence` is the one new reader: a GET
    # router that hands the board out verbatim. What it may import and declare is pinned in
    # tests/test_evidence_routes_5202.py, so the set below can grow by that name and no other.
    # v5.325 — ONE more reader, by name: `asset_reading`, the quick view's boxes 7 to 10 and the per-asset
    # reading. Shyam, 2 Jan 2027, naming this page among ten: "all come to Quick view". It prints the word as
    # CONTEXT that gives no point, and what IT may import and who may read IT is pinned in
    # tests/test_asset_reading_5325.py (no plan, gate, lane, engine or order code).
    assert readers <= {"app/routers/intel.py", "app/services/alignment.py", "app/services/sweeper.py",
                       "app/routers/api_evidence.py", "app/services/asset_reading.py"}, readers
    log = (ROOT / "docs/CHANGELOG.md").read_text()
    assert "## 5.109" in log and "cot_reports" in log, "a new table ships with its migration note"


def test_the_fetch_tries_the_given_dataset_ids_then_the_twins_and_records_every_attempt():
    """v5.111 — Shyam's dataset ids first, the futures-only twins second;
    starts_with → like → unfiltered with the names seen; a page that is
    empty can then say exactly why."""
    from app.services.cot import DATASET_IDS, fetch_dataset

    calls = []

    def fake_get(url, params):
        calls.append((url, params.get("$where", "")))
        if "kh3c-gbw2" in url:
            return 404, "dataset not found"                       # the first id does not answer
        if "72hh-3qpy" in url:
            where = params.get("$where", "")
            if "starts_with" in where:
                return 400, "no such function starts_with"         # older SoQL
            if "like" in where and "GOLD" in where:
                return 200, [_disagg("GOLD - COMMODITY EXCHANGE INC.", "2026-09-30", 450000, 180000, 40000, 30000, 190000)]
            if "like" in where and "SILVER" in where:
                return 200, []                                     # a 200 with nothing: fall through to unfiltered
            if not where:
                return 200, [_disagg("SILVER - COMMODITY EXCHANGE INC.", "2026-09-30", 150000, 60000, 20000, 10000, 70000, code="084691"),
                             _disagg("COPPER- #1 - COMMODITY EXCHANGE INC.", "2026-09-30", 1, 1, 1, 1, 1, code="085692")]
        return 500, "unexpected"

    rows, err, diags = fetch_dataset("disagg", get=fake_get)
    assert DATASET_IDS["disagg"] == ("kh3c-gbw2", "72hh-3qpy")
    assert [r["market_and_exchange_names"][:6] for r in rows] == ["GOLD -", "SILVER"] and err == ""
    attempts = [(d["id"], d["instrument"], d["attempt"], d.get("http")) for d in diags]
    assert ("kh3c-gbw2", "GOLD", "starts_with", 404) in attempts, "the first id's refusal is on record"
    assert ("72hh-3qpy", "GOLD", "starts_with", 400) in attempts and ("72hh-3qpy", "GOLD", "like", 200) in attempts
    unf = next(d for d in diags if d["id"] == "72hh-3qpy" and d["instrument"] == "SILVER" and d["attempt"] == "unfiltered")
    assert unf["matched"] == 1 and unf["names_seen"] == ["SILVER - COMMODITY EXCHANGE INC."]
    # a dead host: every attempt an error word, no exception, no rows
    rows, err, diags = fetch_dataset("tff", get=lambda u, p: (_ for _ in ()).throw(ConnectionError()))
    assert rows == [] and "BTC: ConnectionError" in err and all("error" in d for d in diags)


def test_the_pull_state_is_always_on_the_page_and_an_admin_can_pull_now(client, user_client, admin_client, monkeypatch):
    from app.services import cot

    cot._state.update({"last_started": None, "last_finished": None, "running": False, "last_result": None})
    from app.database import SessionLocal
    from app.models.platform import WebhookLog

    with SessionLocal() as db:                   # the state is read from the pull RECORD, not this worker's memory
        db.query(WebhookLog).filter(WebhookLog.endpoint == "/cot/pull").delete(synchronize_session=False)
        db.commit()
    page = user_client.get("/external").text
    assert "PULL STATE: no pull recorded yet" in page and "dataset ids tried in order: disagg kh3c-gbw2 → 72hh-3qpy" in page
    assert "Pull from the CFTC now" not in page
    monkeypatch.setattr(cot, "fetch_dataset", lambda ds, **k: ([], f"{ds}: ConnectionError", [
        {"dataset": ds, "id": "kh3c-gbw2", "instrument": "GOLD", "attempt": "starts_with", "error": "ConnectionError"}]))
    r = admin_client.post("/external/cot/pull", follow_redirects=False)
    assert r.status_code == 303 and "fetched%200" in r.headers["location"] and "ConnectionError" in r.headers["location"]
    page = admin_client.get("/external").text
    assert "Pull from the CFTC now" in page and "failed: disagg: disagg: ConnectionError" in page and "every attempt of the last pull" in page
    assert cot._state["last_result"]["trigger"].startswith("admin")
    cot._state.update({"last_started": None, "last_finished": None, "running": False, "last_result": None})
    assert "(admin" in user_client.get("/external").text, "another worker (fresh memory) still reads the same pull record from the database"
    assert user_client.post("/external/cot/pull", follow_redirects=False).status_code == 403
    cot._state.update({"last_started": None, "last_finished": None, "running": False, "last_result": None})


def test_the_quick_read_says_the_numbers_in_descriptive_words_and_never_a_direction(client, user_client):
    """v5.113 — Shyam's quick-review card: POSITION / TREND / CONTEXT / HEDGERS
    as sentences with their numbers; band words are arithmetic on the stored
    distribution; no bullish / bearish / risk-on / buy / sell anywhere."""
    from app.database import SessionLocal
    from app.services.cot import BAND_EXTREME, BAND_UPPER, N_BELIEVE, _band, _streak, board, parse_rows, quick_read, store

    assert _band(95, 156) == "EXTREME HIGH" and _band(BAND_EXTREME, 156) == "EXTREME HIGH" and _band(100 - BAND_EXTREME, 156) == "EXTREME LOW"
    assert _band(80, 156) == "UPPER" and _band(BAND_UPPER, 156) == "UPPER" and _band(20, 156) == "LOWER" and _band(38, 156) == "MID-RANGE"
    assert _band(38, N_BELIEVE - 1).startswith("band not stated") and _band(None, 156) == "UNKNOWN"
    rows = [{"spec_net_change": -7071}, {"spec_net_change": -5727}, {"spec_net_change": -1856}, {"spec_net_change": -1799},
            {"spec_net_change": -7976}, {"spec_net_change": 3099}]
    st = _streak(rows)
    assert st == {"word": "REDUCING", "weeks": 5, "total": -24429}
    assert _streak([{"spec_net_change": 3099}, {"spec_net_change": -10}])["word"] == "ADDED THIS WEEK"
    assert _streak([{"spec_net_change": None}])["word"] == "UNKNOWN" and _streak([{"spec_net_change": 0}])["word"] == "STEADY"

    now = datetime.now(timezone.utc)
    db = SessionLocal()
    try:
        _wipe(db)
        weeks = []
        for k in range(24):          # 24 weeks: managed money net falls each week; the newest is the lowest
            d = (now - timedelta(days=4 + 7 * k)).date().isoformat()
            weeks.append(_disagg("GOLD - COMMODITY EXCHANGE INC.", d, 400000 + 100 * k, 120000 + 1000 * k, 10000, 18000, 39000))
        parsed, _ = parse_rows("disagg", weeks)
        store(db, parsed, now=now)
        b = board(db, "GOLD", now)
        q = b["instruments"][0]["quick"]
        assert q["bands"] == {"position": "NET LONG", "trend": "REDUCING", "context": "EXTREME LOW"}, q["bands"]
        assert q["lines"][0].startswith("POSITION: managed money is NET LONG +110,000 contracts (120,000 long vs 10,000 short).")
        assert "more longs than shorts" not in " ".join(q["lines"]), "v5.114: the ratio left the card — true, but louder than the net and the percentile"
        assert "TREND: REDUCING for 8 weeks (-8,000 over the streak)" in q["lines"][1]
        assert "CONTEXT: EXTREME LOW — the net is at the 4th percentile of 24 stored weeks" in q["lines"][2]
        assert "HEDGERS: producer/merchant NET SHORT -21,000 · open interest 400,000 (-100 w/w)" in q["lines"][3]
        assert q["signal_status"] == "NONE" and q["alignment_contribution"] == 0
        blob = " ".join(q["lines"] + list(q["bands"].values()) + [q["not"]]).lower()
        for word in ("bullish", "bearish", "risk-on", "risk on", " buy", " sell", "crowded"):
            assert word not in blob.replace("none of them is bullish, bearish, risk-on, a buy or a sell", ""), word
        assert "QUICK READ NET LONG · REDUCING · EXTREME LOW" in b["instruments"][0]["line"]
        assert quick_read([], "UNKNOWN")["lines"] == ["UNKNOWN — no report stored"]
        page = page_content(user_client.get("/external?symbol=GOLD").text)
        assert "QUICK READ" in page and "the one-line form" in page and "EXTREME LOW" in page
    finally:
        _wipe(db)
        db.close()


def test_the_quick_read_and_the_table_read_the_same_producer_merchant_figure(client):
    """v5.114 — the live page after 5.112 showed `producer/merchant UNKNOWN`
    on the quick read and the one-line card while the table two inches below
    read -21,263 for the same week. The first pull (5.111) stored the
    producer/merchant columns as NULL (key spelling), the store is
    append-only, so the 5.112 re-pull filled nothing — and the table read
    the verbatim raw row while the sentences read the column. One figure,
    one reader: every figure now comes through the raw row first, with the
    column as the fallback for a row that has no raw."""
    from app.database import SessionLocal
    from app.models.trading import CotReport
    from app.services.cot import DATASETS, RULE, _figure, board, history, line

    now = datetime.now(timezone.utc)
    db = SessionLocal()
    try:
        _wipe(db)
        for k in range(3):       # stored by 5.111: comm columns NULL, the raw row carries the no-`_all` spelling
            d = now - timedelta(days=4 + 7 * k)
            raw = _disagg("GOLD - COMMODITY EXCHANGE INC.", d.date().isoformat(), 406456 + 100 * k, 131711, 11393, 18200 - 481 * k, 39463)
            db.add(CotReport(dataset="disagg", instrument="GOLD", market_name="GOLD - COMMODITY EXCHANGE INC.", contract_code="088691",
                             report_date=d, open_interest=406456 + 100 * k, spec_long=131711, spec_short=11393,
                             comm_long=None, comm_short=None, spec_class="managed money", comm_class="producer/merchant",
                             source_url=DATASETS["disagg"]["url"], raw=raw, ingest="app pull", fetched_at=now, rule=RULE))
        db.commit()
        h = history(db, "GOLD")
        assert h[0]["comm_long"] == 18200 and h[0]["comm_short"] == 39463 and h[0]["comm_net"] == -21263
        table = {c["name"]: c["net"] for c in h[0]["categories"]}
        assert table["producer/merchant"] == h[0]["comm_net"], "the sentence and the table are one reader now"
        q = board(db, "GOLD", now)["instruments"][0]["quick"]
        assert "HEDGERS: producer/merchant NET SHORT -21,263 · open interest 406,456 (-100 w/w)." in q["lines"][3], q["lines"][3]
        assert "UNKNOWN" not in " ".join(q["lines"]), q["lines"]
        assert "producer/merchant NET SHORT -21,263" in line(db, "GOLD", now)
        assert "net UNKNOWN" not in line(db, "GOLD", now)
        # the column is still the fallback for a row with no raw at all
        r = db.query(CotReport).order_by(CotReport.report_date.desc()).first()
        r.raw, r.comm_long, r.comm_short = {}, 100, 40
        db.commit()
        assert history(db, "GOLD")[0]["comm_net"] == 60
        assert _figure(r, "comm_long", DATASETS["disagg"]["comm_long"]) == 100
        # a NET SHORT hedger is a measured position, not a word about direction
        blob = " ".join(q["lines"] + list(q["bands"].values())).lower()
        for word in ("bullish", "bearish", "risk-on", " buy", " sell"):
            assert word not in blob, word
    finally:
        _wipe(db)
        db.close()
