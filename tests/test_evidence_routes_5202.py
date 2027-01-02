"""v5.202 — the evidence read routes, and three findings the bot side raised on 2026-11-18.

Pinned here:
- `market/desk` and `market/snapshot` open to the read secret; the payload SAYS exposure and history
  are UNKNOWN for that caller, and the builder's private handle is not handed to it;
- the snapshot builds for VIX and US500 with the four keys the layer reads (addendum, 2026-11-19);
- four GET routes hand out builders verbatim with `as_of` and `rule`; a GET starts no fetch;
- the lane tape pages in RESOLUTION order with a two-part cursor, never repeats or skips a row inside
  one sweep's shared stamp, and never hands out a PENDING row;
- reading is not deciding: the new router declares GET only, imports no decider, and no decider
  imports the Evidence Board or the COT board;
- a lane's "Measured history" is its OWN engine's cell, never another engine's;
- the word beside DATA_STALE comes from the learned clock and the frozen engine does not read it;
- evidence-verdict-v2 sits BESIDE v1: +0.02R over n=99 is CANNOT SEPARATE, and v1 still says what it said.
"""
from __future__ import annotations

import ast
import inspect
import pathlib
import time
from datetime import datetime, timedelta, timezone

import pytest

from tests.test_routes_5115 import H

ROOT = pathlib.Path(__file__).resolve().parents[1]
NEW_ROUTES = ["/api/v1/evidence/board", "/api/v1/positioning/cot?symbol=GOLD",
              "/api/v1/evidence/context?symbol=GOLD", "/api/v1/evidence/lanes?limit=1"]
OPENED = ["/api/v1/market/desk?symbol=GOLD", "/api/v1/market/snapshot?symbol=GOLD"]


def _bars(client, symbol, tf, base, bars=200, up=True):
    """Closed bars ending now, on the same door the reporter's twin uses: a trend with a 16-bar
    zigzag on it, so the closed-bar classifier finds real swing highs and lows (a bare ramp has
    none, and reads UNKNOWN — correctly)."""
    step = {"15m": 900, "1h": 3600, "4h": 14400}[tf]
    end = int(time.time())
    sign = 1 if up else -1
    candles = []
    for i in range(bars):
        wave = (i % 16) if (i % 16) <= 8 else 16 - (i % 16)            # 0..8..0
        target = base * (1 + sign * 0.0015 * i + 0.004 * wave)
        # open = close: a bar's high is then its own, so a peak is ONE bar and never ties its neighbour
        candles.append({"ts": end - (bars + 1 - i) * step, "o": target, "h": target * 1.0005,
                        "l": target * 0.9995, "c": target, "v": 400})
    r = client.post("/webhooks/brain/candles", headers=H, json={"symbol": symbol, "tf": tf, "candles": candles})
    assert r.status_code == 200, r.text


@pytest.fixture(scope="module")
def read_key(user_client):
    r = user_client.post("/api-access/keys/new", data={"label": "evidence-5202", "permissions": ""},
                         follow_redirects=False)
    return {"Authorization": f"Bearer {r.text.split('data-new-key>')[1].split('<')[0]}"}


# ═══════════════════════════ 1 — who may read ═══════════════════════════
@pytest.mark.parametrize("path", NEW_ROUTES + OPENED)
def test_no_credential_is_denied_and_a_wrong_secret_is_denied(client, path):
    assert client.get(path).status_code == 401
    assert client.get(path, headers={"X-Brain-Secret": "not-the-secret"}).status_code == 401


@pytest.mark.parametrize("path", NEW_ROUTES + OPENED)
def test_the_read_secret_the_bots_already_hold_opens_every_route(client, path):
    r = client.get(path, headers=H)
    assert r.status_code == 200, r.text[:300]
    assert isinstance(r.json(), dict)


@pytest.mark.parametrize("path", NEW_ROUTES + OPENED)
def test_a_read_only_api_key_still_opens_every_route(client, read_key, path):
    assert client.get(path, headers=read_key).status_code == 200


def test_a_brain_caller_is_told_exposure_is_unknown_and_gets_no_private_handle(client, read_key):
    for path in OPENED:
        j = client.get(path, headers=H).json()
        sc = j["caller_scope"]
        assert sc["caller"] == "brain" and sc["user_scope"] is False
        assert sc["exposure"] == "UNKNOWN" and sc["history"] == "UNKNOWN" and "not flat" in sc["note"]
        snap = j["snapshot"] if "snapshot" in j else j["desk"]["snapshot"]
        assert snap["exposure"]["state"] == "UNKNOWN" and snap["history"]["state"] == "UNKNOWN"
        assert not [k for k in snap if k.startswith("_")], "the builder's private handle stays in the process"
        k = client.get(path, headers=read_key).json()
        assert k["caller_scope"]["caller"] == "api_key" and k["caller_scope"]["user_scope"] is True
        ksnap = k["snapshot"] if "snapshot" in k else k["desk"]["snapshot"]
        assert ksnap["exposure"]["state"] == "OK", "a user's key still reads that user's own exposure"


# ═════════════════ 2 — the snapshot builds for VIX and US500 ═════════════
@pytest.mark.parametrize("symbol,base", [("VIX", 18.0), ("US500", 6800.0)])
def test_the_snapshot_builds_for_the_two_risk_context_symbols(client, symbol, base):
    _bars(client, symbol, "15m", base)
    r = client.get(f"/api/v1/market/snapshot?symbol={symbol}", headers=H)
    assert r.status_code == 200, r.text[:300]
    j = r.json()
    m, fr = j["snapshot"]["market"], j["snapshot"]["freshness"]
    assert j["symbol"] == symbol
    assert m["structure"] in ("HH/HL", "LH/LL", "MIXED"), m["structure"]
    assert isinstance(m["last_close"], (int, float)) and m["last_close"] > 0
    ts = datetime.fromisoformat(m["last_bar_ts"])
    assert ts.tzinfo is not None, "every stamp leaves with its offset"
    assert abs((datetime.now(timezone.utc) - ts).total_seconds()) < 3 * 86400
    assert fr["candles"]["state"] in ("LIVE", "STALE"), fr["candles"]
    assert j["caller_scope"]["caller"] == "brain"


def test_a_symbol_with_no_bars_says_so_instead_of_inventing_a_market(client):
    j = client.get("/api/v1/market/snapshot?symbol=NOBARS5202", headers=H).json()
    m = j["snapshot"]["market"]
    assert m["last_close"] is None and m["last_bar_ts"] is None
    assert j["snapshot"]["freshness"]["candles"]["state"] != "LIVE"


# ═══════════════════ 3 — the four routes, verbatim ══════════════════════
def _stamp(v):
    t = datetime.fromisoformat(v)
    assert t.tzinfo is not None, v
    return t


def test_the_board_route_is_the_page_panel_with_its_rule_and_stamp(client):
    from app.services.evidence_board import BEARISH, BULLISH, INSUFFICIENT, MIXED, RULE

    j = client.get("/api/v1/evidence/board", headers=H).json()
    assert j["rule"] == RULE == "evidence-board-v1"
    _stamp(j["as_of"])
    assert j["summary"]["word"] in (BULLISH, BEARISH, MIXED, INSUFFICIENT)
    for key in ("scorecard", "engine", "series", "news", "upcoming", "conflicts", "unknowns", "quality",
                "separation", "authority"):
        assert key in j, key
    assert "DOLLAR" in j["summary"]["scope"]
    assert "nothing that can reach an executor reads this page" in j["authority"]
    assert j["read_only"] is True and "research layer records it" in j["reader_contract"]


def test_the_cot_route_reads_stored_weeks_and_never_asks_the_cftc(client, monkeypatch):
    from app.database import SessionLocal
    from app.models.trading import CotReport
    from app.services import cot

    def _no_network(*a, **k):
        raise AssertionError("a GET must never start a CFTC fetch")

    for name in ("_http_get", "fetch_dataset", "pull_all", "maybe_pull", "_run_in_thread"):
        monkeypatch.setattr(cot, name, _no_network)
    db = SessionLocal()
    try:
        now = datetime.now(timezone.utc)
        if not db.query(CotReport).filter(CotReport.instrument == "SILVER").count():
            for k in range(3):
                db.add(CotReport(dataset="disagg", instrument="SILVER", market_name="SILVER - COMMODITY EXCHANGE INC.",
                                 contract_code="084691", report_date=now - timedelta(days=3 + 7 * k),
                                 open_interest=150000 + k, spec_long=60000 + 500 * (3 - k), spec_short=20000,
                                 comm_long=30000, comm_short=70000, spec_class="managed money",
                                 comm_class="producer/merchant", source_url="https://t5202.example/x.json",
                                 raw={}, ingest="test", fetched_at=now, rule=cot.RULE))
            db.commit()
    finally:
        db.close()

    j = client.get("/api/v1/positioning/cot?symbol=SILVER", headers=H).json()
    assert j["rule"] == "cot-v1" and j["tracked"] is True and j["symbol"] == "SILVER"
    _stamp(j["as_of"])
    assert [i["instrument"] for i in j["instruments"]] == ["SILVER"]
    inst = j["instruments"][0]
    assert inst["freshness"]["state"] in ("FRESH", "STALE")
    assert set(inst["quick"]["bands"]) >= {"position", "trend", "context"}       # what the layer reads
    assert inst["quick"]["signal_status"] == "NONE" and j["alignment_contribution"] == 0
    assert "nothing that can reach an executor reads them" in j["authority"]

    # the broker's name folds onto the stored instrument, as everywhere else
    assert client.get("/api/v1/positioning/cot?symbol=XAGUSD", headers=H).json()["symbol"] == "SILVER"

    # a market the CFTC set here does not hold: the absence is SAID, and nothing stands in for it
    u = client.get("/api/v1/positioning/cot?symbol=US100", headers=H).json()
    assert u["tracked"] is False and "UNKNOWN" in u["tracked_note"]
    assert "US100" not in [i["instrument"] for i in u["instruments"]]
    assert set(u["tracked_instruments"]) == set(cot.INSTRUMENTS)


def test_the_context_route_quotes_alignment_and_combined_context_for_the_asked_lane(client):
    _bars(client, "CTX5202", "15m", 300.0)
    _bars(client, "CTX5202", "1h", 300.0)
    _bars(client, "CTX5202", "4h", 300.0)
    j = client.get("/api/v1/evidence/context?symbol=CTX5202&lane=swing", headers=H).json()
    assert j["symbol"] == "CTX5202" and j["lane"] == "swing"
    assert j["rule"] == "alignment-v1 + combined-context-v1"
    _stamp(j["as_of"])
    al, cc = j["alignment"], j["combined"]
    assert al["rule"] == "alignment-v1" and al["lane"] == "swing" and al["tf"] == "4h"
    assert al["state"] in ("ALIGNED", "MIXED", "UNKNOWN")
    names = [s["name"] for s in al["sources"]]
    assert "structure 4h" in names and "EMA200 4h" in names and "validated plan" in names
    assert all("counted" in s and "why_not" in s for s in al["sources"]), "every source appears, counted or not"
    assert cc["rule"] == "combined-context-v1" and cc["state"] in ("ALIGNED", "MIXED", "UNKNOWN", "CONFLICT")
    assert {"structure", "bias", "ema", "macro", "news", "war", "plan", "mt5"} <= set(cc)
    assert j["combined_inputs"] and all(i["layer"] in ("FACT", "CONTEXT", "VALIDATED", "RESPONSE")
                                        for i in j["combined_inputs"])
    assert j["fact_pack"]["state"] == "OK", j["fact_pack"]
    assert j["caller_scope"]["caller"] == "brain"
    # the default lane is the page's own
    d = client.get("/api/v1/evidence/context?symbol=CTX5202", headers=H).json()
    assert d["lane"] == "intraday" and d["alignment"]["tf"] == "1h"


def test_the_context_route_matches_the_builder_it_quotes(client):
    """Parity, not shape: the route's alignment is the builder's own answer over the same fact pack."""
    from app.database import SessionLocal
    from app.routers.intel import _desk_facts, _desk_trend
    from app.services.alignment import evidence_alignment
    from app.services.desk import desk_view

    j = client.get("/api/v1/evidence/context?symbol=CTX5202&lane=session", headers=H).json()
    db = SessionLocal()
    try:
        view = desk_view(db, "CTX5202", user_id=None)
        fp = _desk_facts(db, "CTX5202", view, None, _desk_trend(db, "CTX5202"))
        al = evidence_alignment(db, "CTX5202", lane="session", fp=fp)
    finally:
        db.close()
    assert j["alignment"]["state"] == al["state"] and j["alignment"]["direction"] == al["direction"]
    assert [(s["name"], s["direction"], s["counted"]) for s in j["alignment"]["sources"]] == \
           [(s["name"], s["direction"], s["counted"]) for s in al["sources"]]


def test_an_unknown_lane_or_engine_is_named_never_silently_replaced(client):
    r = client.get("/api/v1/evidence/context?symbol=GOLD&lane=weekly", headers=H)
    assert r.status_code == 400 and "unknown lane" in r.text
    assert client.get("/api/v1/evidence/context?symbol=", headers=H).status_code == 400
    r = client.get("/api/v1/evidence/lanes?engine=ny-v1", headers=H)
    assert r.status_code == 400 and "unknown engine" in r.text
    assert client.get("/api/v1/evidence/lanes?since=yesterday", headers=H).status_code == 400
    assert client.get("/api/v1/evidence/lanes?decision=HOLD", headers=H).status_code == 400


# ═══════════════════════ 4 — the lane tape ══════════════════════════════
SYM = "LANE5202"


@pytest.fixture()
def tape(client):
    from app.database import SessionLocal
    from app.models.trading import LaneObservation

    db = SessionLocal()
    db.query(LaneObservation).filter(LaneObservation.symbol.in_((SYM, SYM + "B"))).delete(synchronize_session=False)
    now = datetime.now(timezone.utc).replace(microsecond=0)
    sweep_1, sweep_2 = now - timedelta(hours=6), now - timedelta(hours=2)

    def obs(i, engine="session-v1", symbol=SYM, decision="SELL", outcome="SL", r=-1.0, at=sweep_1, tf="1h",
            structure="LH/LL"):
        db.add(LaneObservation(symbol=symbol, engine=engine, tf=tf, lookback=24,
                               bar_ts=now - timedelta(days=30) + timedelta(hours=i), decision=decision,
                               order_type="SELL LIMIT" if decision == "SELL" else "",
                               entry=100.0 if decision != "WAIT" else None, sl=101.0, tp1=98.0,
                               structure=structure, atr=1.0, last_close=99.0, bias="bearish", news="LOW",
                               wait_reasons=["STRUCTURE_MIXED"] if decision == "WAIT" else [],
                               outcome=outcome, outcome_r=r, evaluated_at=at))

    # A swing candidate born FIRST resolves LAST: bar order and resolution order differ on purpose.
    obs(0, engine="swing-v1", tf="4h", outcome="TP1", r=2.0, at=sweep_2)
    for i in range(1, 6):                       # five rows stamped by ONE sweep: the tie the cursor must survive
        obs(i, outcome="SL" if i % 2 else "TP1", r=-1.0 if i % 2 else 2.0, at=sweep_1)
    obs(6, decision="WAIT", outcome="WAIT", r=None, at=sweep_1)
    obs(7, outcome="NO-FILL", r=None, at=sweep_2)
    obs(8, outcome="PENDING", r=None, at=None)                      # never handed out
    db.commit()
    ids = {r.bar_ts: r.id for r in db.query(LaneObservation).filter(LaneObservation.symbol == SYM).all()}
    db.close()
    yield {"sweep_1": sweep_1, "sweep_2": sweep_2, "n_rows": len(ids)}
    db = SessionLocal()
    db.query(LaneObservation).filter(LaneObservation.symbol.in_((SYM, SYM + "B"))).delete(synchronize_session=False)
    db.commit()
    db.close()


def _walk(client, limit=2, **filters):
    """Read every page the way a consumer does: send `next` back exactly as given."""
    out, since, after, pages = [], "", 0, 0
    while True:
        j = client.get("/api/v1/evidence/lanes", headers=H,
                       params={**filters, "limit": limit, "since": since, "after_id": after}).json()
        assert j["count"] == len(j["rows"]) <= limit
        out += j["rows"]
        pages += 1
        assert pages < 50, "the cursor must advance"
        if not j["has_more"]:
            return out, j, pages
        since, after = j["next"]["since"], j["next"]["after_id"]


def test_the_tape_pages_in_resolution_order_across_a_shared_stamp_without_repeat_or_skip(client, tape):
    rows, last, pages = _walk(client, limit=2, symbol=SYM)
    assert pages == 4, "four pages of two: the walk really paged"
    assert len(rows) == 8, "eight resolved rows; the PENDING one is never handed out"
    assert len({r["id"] for r in rows}) == 8, "no row twice"
    assert all(r["outcome"] != "PENDING" and r["evaluated_at"] for r in rows)
    keys = [(datetime.fromisoformat(r["evaluated_at"]), r["id"]) for r in rows]
    assert keys == sorted(keys), "oldest resolution first, id breaks the tie"
    # the swing row has the OLDEST bar and the NEWEST resolution: it comes after the first sweep
    swing = next(i for i, r in enumerate(rows) if r["engine"] == "swing-v1")
    assert swing >= 6 and min(rows, key=lambda r: r["bar_ts"])["engine"] == "swing-v1"
    assert last["rule"] == "lane-resolve-v1" and "HYPOTHESIS GENERATOR" in last["authority"]
    _stamp(last["as_of"])
    for r in rows:                                  # stamps leave with their offset
        _stamp(r["bar_ts"]), _stamp(r["evaluated_at"])


def test_the_tape_filters_by_engine_decision_and_since_and_carries_every_column(client, tape):
    from app.models.trading import LaneObservation
    from app.routers.api_evidence import LANE_COLUMNS, LANE_COLUMNS_NOT_PUBLISHED

    # every model column is either on the tape or named as withheld; the two lists never overlap
    assert not set(LANE_COLUMNS) & set(LANE_COLUMNS_NOT_PUBLISHED)
    assert set(LANE_COLUMNS) | set(LANE_COLUMNS_NOT_PUBLISHED) == {c.name for c in LaneObservation.__table__.columns}, \
        "a column added to the model is a decision to publish it — update LANE_COLUMNS on purpose"
    rows, _, _ = _walk(client, limit=50, symbol=SYM, engine="session-v1")
    assert len(rows) == 7 and {r["engine"] for r in rows} == {"session-v1"}
    assert set(rows[0]) == set(LANE_COLUMNS)
    setups, _, _ = _walk(client, limit=3, symbol=SYM, decision="SETUP")
    assert len(setups) == 7 and "WAIT" not in {r["decision"] for r in setups}
    waits, _, _ = _walk(client, limit=50, symbol=SYM, decision="WAIT")
    assert len(waits) == 1 and waits[0]["wait_reasons"] == ["STRUCTURE_MIXED"] and waits[0]["outcome_r"] is None
    # `since` is exclusive on the resolution stamp: asking from the first sweep leaves only the second
    j = client.get("/api/v1/evidence/lanes", params={"symbol": SYM, "since": tape["sweep_1"].isoformat(),
                                                     "after_id": 10 ** 9}, headers=H).json()
    assert j["count"] == 2 and all(datetime.fromisoformat(r["evaluated_at"]) == tape["sweep_2"] for r in j["rows"])
    # an empty page hands the reader's own cursor back, so "nothing new" cannot rewind it
    e = client.get("/api/v1/evidence/lanes", params={"symbol": SYM, "since": tape["sweep_2"].isoformat(),
                                                     "after_id": 10 ** 9}, headers=H).json()
    assert e["count"] == 0 and e["has_more"] is False and e["next"]["after_id"] == 10 ** 9
    assert datetime.fromisoformat(e["next"]["since"]) == tape["sweep_2"]


# ═════════════════ 5 — reading is not deciding ══════════════════════════
DECIDERS = ("planner", "collector", "autonomous", "sweeper", "notify", "telegram", "executor", "dispatch",
            "council", "slot", "lane_recorder", "webhooks.brain")


def test_the_new_router_declares_get_only_and_imports_no_decider_and_no_network():
    from app.routers import api_evidence

    routes = [r for r in api_evidence.router.routes]
    assert len(routes) == 4
    for r in routes:
        assert r.methods == {"GET"}, (r.path, r.methods)
    src = (ROOT / "app/routers/api_evidence.py").read_text()
    tree = ast.parse(src)
    mods = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module} | \
           {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    allowed = {"__future__", "datetime", "math", "fastapi", "sqlalchemy", "sqlalchemy.orm", "app.database",
               "app.models.user", "app.models.trading", "app.routers.api_v1", "app.routers.intel",
               "app.routers.webhooks", "app.services.market_time", "app.services.evidence_board",
               "app.services.cot", "app.services.alignment", "app.services.combined_context", "app.services.desk"}
    assert mods <= allowed, mods - allowed
    names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)} | \
            {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)}
    for word in ("add", "commit", "delete", "merge", "flush", "execute", "post", "put", "patch",
                 "httpx", "requests", "urlopen", "maybe_pull", "pull_all"):
        assert word not in names, f"a read route must not name `{word}`"


def test_no_decider_reads_the_evidence_board_or_the_cot_board():
    """The sentence the pages now carry, as a property of the import graph: nothing that can reach an
    executor reads either builder. Their readers are their own pages, the alignment card's background
    line, the sweeper that PULLS the CFTC weeks, and the one GET router the research layer reads."""
    board_readers, cot_readers = set(), set()
    for path in (ROOT / "app").rglob("*.py"):
        rel, text = str(path.relative_to(ROOT)), path.read_text()
        if "services.evidence_board import" in text or "services import evidence_board" in text:
            board_readers.add(rel)
        if "services.cot import" in text or "services import cot" in text:
            cot_readers.add(rel)
    assert board_readers == {"app/routers/evidence_board.py", "app/routers/api_evidence.py"}, board_readers
    # v5.325 — ONE more reader, by name: `asset_reading`, the quick view's boxes 7 to 10 and the per-asset
    # reading. Shyam, 2 Jan 2027, naming this page among ten: "all come to Quick view". It prints the word as
    # CONTEXT that gives no point, and what IT may import and who may read IT is pinned in
    # tests/test_asset_reading_5325.py (no plan, gate, lane, engine or order code).
    assert cot_readers <= {"app/routers/intel.py", "app/services/alignment.py", "app/services/sweeper.py",
                           "app/routers/api_evidence.py", "app/services/asset_reading.py"}, cot_readers
    for rel in ("app/routers/planner.py", "app/services/autonomous.py", "app/services/collector.py"):
        text = (ROOT / rel).read_text()
        assert "evidence_board" not in text and "api_evidence" not in text and "services.cot" not in text, rel


# ═══════════ 6 — a lane's history is its own engine's history ════════════
def _fills(db, engine, symbol, rs, structure="LH/LL", decision="SELL"):
    from app.models.trading import LaneObservation

    now = datetime.now(timezone.utc)
    for i, r in enumerate(rs):
        db.add(LaneObservation(symbol=symbol, engine=engine, tf="1h", lookback=24,
                               bar_ts=now - timedelta(days=40) + timedelta(hours=i, minutes=hash((engine, symbol)) % 50),
                               decision=decision, order_type=f"{decision} LIMIT", entry=100.0, sl=101.0, tp1=98.0,
                               structure=structure, atr=1.0, last_close=99.0,
                               outcome="TP1" if r > 0 else "SL", outcome_r=r, evaluated_at=now))


def test_lane_history_is_per_engine_and_backs_off_by_symbol_never_across_engines(client, tape):
    from app.database import SessionLocal
    from app.services.desk import LANE_HISTORY_RULE, lane_history

    db = SessionLocal()
    try:
        _fills(db, "session-v1", SYM + "B", [1.0] * 12 + [-1.0] * 12)          # 24 fills on B
        _fills(db, "swing-v1", SYM + "B", [3.0] * 30)                           # another engine: must never leak in
        db.commit()
        own = lane_history(db, "session-v1", SYM + "B", "LH/LL", "SELL")
        assert own["rule"] == LANE_HISTORY_RULE and own["n"] == 24 and own["backed_off"] is False
        assert own["expectancy"] == 0.0 and own["level"] == f"session-v1 × {SYM}B × LH/LL-SELL"
        assert own["sd"] and "session-v1" in own["population"] and "hypothesis generator" in own["authority"]
        # LANE5202 itself holds 5 session fills: under the floor, so the cell backs off to all symbols — and says so
        thin = lane_history(db, "session-v1", SYM, "LH/LL", "SELL")
        assert thin["backed_off"] is True and thin["symbol_n"] == 5 and thin["n"] >= 29
        assert "all symbols" in thin["level"] and "under 20" in thin["level"]
        # nothing measured for this engine and class: UNKNOWN at n=0, never another engine's number
        none = lane_history(db, "scalp-v1", SYM + "B", "LH/LL", "SELL")
        assert none["n"] == 0 and none["expectancy"] is None and none["sd"] is None
        swing = lane_history(db, "swing-v1", SYM + "B", "LH/LL", "SELL")
        assert swing["n"] == 30 and swing["expectancy"] == 3.0
    finally:
        db.close()


def test_the_desk_gives_each_lane_its_own_cell_and_names_the_lab_number(client):
    """Renders the branch: a trending symbol, every lane, through the route a reader uses."""
    for tf in ("15m", "1h", "4h"):
        _bars(client, "OWN5202", tf, 500.0)
    j = client.get("/api/v1/market/desk?symbol=OWN5202", headers=H).json()
    lanes = j["desk"]["lanes"]
    assert [ln["c"]["engine"] for ln in lanes] == ["scalp-v1", "auto-v1", "session-v1", "swing-v1"]
    with_setup = [ln for ln in lanes if ln["c"]["decision"] in ("BUY", "SELL")]
    assert with_setup, "the fixture must produce at least one candidate, or this test proves nothing"
    for ln in lanes:
        assert "own_history" in ln and "history" in ln
    for ln in with_setup:
        eng = ln["c"]["engine"]
        assert ln["own_history"]["engine"] == eng and eng in ln["own_history"]["population"]
        assert ln["history"]["engine"] == "auto-v1" and "all symbols pooled" in ln["history"]["population"]
        assert ln["history"]["applies_to_lane"] is (eng == "auto-v1")
        row = next(c for c in ln["validity"]["checks"] if c["label"] == "Measured history")
        assert eng in row["detail"], "the row names the engine whose cell it prints"
        if eng != "auto-v1":
            assert "auto-v1" not in row["detail"], "another engine's rounds are never this lane's history"
        labels = [c["label"] for c in ln["validity"]["checks"]]
        assert ("AI-lab rounds (another table)" in labels) <= (eng == "auto-v1")
    page = client.get("/api/v1/market/desk?symbol=OWN5202", headers=H).text
    assert "decision_records.auto_r" in page


def test_unproven_or_plausible_is_read_from_the_lanes_own_sample():
    from app.services.desk import validity

    c = {"decision": "SELL", "structure": "LH/LL", "rr1": 2.0, "tf": "1h", "engine": "session-v1",
         "freshness": "LIVE", "distance": {"state": "NEAR", "atr_away": 0.5}}
    own_thin = {"rule": "lane-history-v2", "key": "LH/LL-SELL", "level": "session-v1 × GOLD × LH/LL-SELL", "n": 7,
                "expectancy": 0.4, "expectancy_r": 0.4, "sd": 1.1, "verdict": "LOW SAMPLE",
                "population": "this lane's own engine: session-v1"}
    assert validity(c, news="LOW", bias="neutral", history=own_thin)["verdict"].startswith("UNPROVEN")
    own_ok = {**own_thin, "n": 40}
    assert validity(c, news="LOW", bias="neutral", history=own_ok)["verdict"].startswith("PLAUSIBLE")
    empty = {**own_thin, "n": 0, "expectancy": None, "expectancy_r": None, "sd": None}
    row = next(ch for ch in validity(c, news="LOW", bias="neutral", history=empty)["checks"]
               if ch["label"] == "Measured history")
    assert row["ok"] is None and "n=0" in row["detail"] and "this engine has no resolved fill" in row["detail"]


# ═════════════ 7 — evidence-verdict-v2, beside v1 ═══════════════════════
def test_v2_refuses_the_tick_that_v1_gave_to_noise_and_v1_still_says_what_it_said():
    from app.services.verdict import (CANNOT_SEPARATE, NEGATIVE, POSITIVE, RULE, RULE_V2, UNKNOWN,
                                      evidence_verdict, evidence_verdict_v2, spread_of)

    # the reported case: +0.02R over n=99 with results scattered about 1R
    vals = [1.0] * 50 + [-1.0] * 48 + [0.0]
    sp = spread_of(vals)
    assert sp["n"] == 99 and round(sp["mean"], 3) == 0.02
    v1, v2 = evidence_verdict(sp["mean"], sp["n"]), evidence_verdict_v2(sp["mean"], sp["sd"], sp["n"])
    assert v1["rule"] == RULE == "evidence-verdict-v1" and v1["verdict"] == POSITIVE and v1["ok"] is True
    assert v2["rule"] == RULE_V2 == "evidence-verdict-v2" and v2["verdict"] == CANNOT_SEPARATE
    assert v2["ok"] is None and v2["icon"] == "?" and v2["lo_r"] < 0 < v2["hi_r"]
    # the same arithmetic as the bot side's history.cell: mean ± 1.645·sd/√n, sample sd
    half = 1.645 * sp["sd"] / 99 ** 0.5
    assert v2["lo_r"] == round(sp["mean"] - half, 3) and v2["hi_r"] == round(sp["mean"] + half, 3)

    strong = spread_of([1.0] * 70 + [-1.0] * 30)
    assert evidence_verdict_v2(strong["mean"], strong["sd"], strong["n"])["verdict"] == POSITIVE
    weak = spread_of([-1.0] * 70 + [1.0] * 30)
    neg = evidence_verdict_v2(weak["mean"], weak["sd"], weak["n"])
    assert neg["verdict"] == NEGATIVE and neg["ok"] is False and neg["hi_r"] < 0
    # under the floor, and with no spread: UNKNOWN — never v1's word under v2's name
    assert evidence_verdict_v2(0.9, 0.1, 19)["verdict"] == UNKNOWN
    assert evidence_verdict_v2(0.9, None, 60)["verdict"] == UNKNOWN
    assert spread_of([1.0])["sd"] is None and spread_of([])["n"] == 0
    # every branch returns the same keys
    assert set(v2) == set(neg) == set(evidence_verdict_v2(None, None, 0))
    # v1's boundary is untouched
    assert evidence_verdict(0.001, 20)["verdict"] == POSITIVE and evidence_verdict(0.0, 20)["verdict"] == NEGATIVE


def test_the_measured_history_row_follows_the_interval_and_prints_v1_beside_it():
    from app.services.desk import validity

    c = {"decision": "SELL", "structure": "LH/LL", "rr1": 2.0, "tf": "1h", "engine": "session-v1",
         "freshness": "LIVE", "distance": {"state": "NEAR", "atr_away": 0.5}}
    h = {"rule": "lane-history-v2", "key": "LH/LL-SELL", "level": "session-v1 × GOLD × LH/LL-SELL", "n": 99,
         "expectancy": 0.02, "expectancy_r": 0.02, "sd": 0.995, "verdict": "MODERATE SAMPLE",
         "population": "this lane's own engine: session-v1"}
    row = next(ch for ch in validity(c, news="LOW", bias="neutral", history=h)["checks"]
               if ch["label"] == "Measured history")
    assert row["ok"] is None, "no tick on a mean that cannot be told apart from zero"
    assert row["verdict"]["verdict"] == "POSITIVE" and row["verdict"]["rule"] == "evidence-verdict-v1"
    assert row["verdict_v2"]["verdict"] == "CANNOT SEPARATE"
    assert "CANNOT SEPARATE ?" in row["detail"] and "v1 beside it: POSITIVE ✓" in row["detail"]
    # a history with no spread has no interval: the row is v1's, exactly as before 5.202
    old = {"key": "LH/LL-SELL", "n": 23, "expectancy": -0.47, "verdict": "MODERATE SAMPLE"}
    row = next(ch for ch in validity(c, news="LOW", bias="neutral", history=old)["checks"]
               if ch["label"] == "Measured history")
    assert row["ok"] is False and row["verdict_v2"] is None and "NEGATIVE ✗" in row["detail"]
    assert "v1 beside it" not in row["detail"]


# ══════════ 8 — a word beside DATA_STALE, never a change to the gate ═════
BRK = "BRK5202"


@pytest.fixture()
def metal_week(client):
    """Three weeks of 15m bars for a symbol that never prints between 22:00 and 23:00 UTC."""
    from app.database import SessionLocal
    from app.models.trading import Candle
    from app.services import feed_clock

    anchor = (datetime.now(timezone.utc) - timedelta(days=2)).replace(hour=0, minute=0, second=0, microsecond=0)
    db = SessionLocal()
    db.query(Candle).filter(Candle.symbol == BRK).delete(synchronize_session=False)
    for d in range(21):
        day = anchor - timedelta(days=d)
        for hour in range(24):
            if hour == 22:
                continue
            for minute in (0, 30):
                db.add(Candle(symbol=BRK, tf="15m", ts=day + timedelta(hours=hour, minutes=minute),
                              open=10, high=11, low=9, close=10, source="test"))
    db.commit()
    db.close()
    feed_clock.forget(BRK)
    yield anchor
    feed_clock.forget(BRK)
    db = SessionLocal()
    db.query(Candle).filter(Candle.symbol == BRK).delete(synchronize_session=False)
    db.commit()
    db.close()


def test_the_break_word_is_measured_on_open_minutes_and_a_dead_feed_cannot_claim_it(client, metal_week):
    from app.database import SessionLocal
    from app.services import feed_clock
    from app.services.desk import BREAK_UNKNOWN, NOT_A_BREAK, SCHEDULED_BREAK, stale_context

    day = metal_week
    bar = day + timedelta(hours=21, minutes=30)                    # the newest stored 15m bar, as on 2026-11-18
    db = SessionLocal()
    try:
        # 22:42 UTC, inside the break: 72 wall-clock minutes old, 30 open-market minutes old (limit 45)
        inside = stale_context(db, BRK, bar, "15m", now=day + timedelta(hours=22, minutes=42))
        assert inside["word"] == SCHEDULED_BREAK and inside["clock"] == "learned"
        assert inside["open_age_min"] == 30 and inside["limit_min"] == 45 and inside["in_break_now"] is True
        assert "unchanged" in inside["gate"]
        # an ISO string is the same bar (the snapshot hands the stamp over as text)
        assert stale_context(db, BRK, bar.isoformat(), "15m",
                             now=day + timedelta(hours=22, minutes=42))["word"] == SCHEDULED_BREAK
        # 23:20, the market reopened 20 minutes ago and STILL no bar: 50 open minutes — the feed, not the break
        feed_clock.forget(BRK)
        after = stale_context(db, BRK, bar, "15m", now=day + timedelta(hours=23, minutes=20))
        assert after["word"] == NOT_A_BREAK and after["open_age_min"] > 45
        # the 1h lane's bar (20:00) at 22:42 with a 180-minute limit: explained by the break
        feed_clock.forget(BRK)
        hour = stale_context(db, BRK, day + timedelta(hours=18), "1h", now=day + timedelta(hours=22, minutes=42))
        assert hour["word"] == NOT_A_BREAK, "four open hours of silence on a 1h bar is not the one-hour break"
        # a symbol with no history learns nothing: never inferred from silence
        feed_clock.forget("NOHIST5202")
        unknown = stale_context(db, "NOHIST5202", bar, "15m", now=day + timedelta(hours=22, minutes=42))
        assert unknown["word"] == BREAK_UNKNOWN and unknown["clock"] == "calendar" and unknown["open_age_min"] is None
        assert stale_context(db, BRK, None, "15m") is None
    finally:
        db.close()


def test_the_frozen_engines_and_the_recorder_never_read_the_break_word():
    """Keep the decision where it is: the word lives in the view. The engines that DECIDE DATA_STALE and
    the recorder that writes it into lane_observations must not know the learned clock exists."""
    from app.services import autonomous, collector, desk

    for fn in (desk.tf_candidate, desk._rules, autonomous.autonomous_candidate):
        src = inspect.getsource(fn)
        assert "feed_clock" not in src and "stale_context" not in src, fn.__name__
    csrc = (ROOT / "app/services/collector.py").read_text()
    assert "feed_clock" not in csrc and "stale_context" not in csrc and "lane_history" not in csrc
    gate = inspect.getsource(desk.tf_candidate)
    assert "market_reference_time(symbol, now)" in gate and "TF_MINUTES[tf] * STALE_BARS" in gate


def test_a_stale_lane_renders_the_word_beside_the_gate_and_stays_wait():
    from app.templating import templates

    macro = templates.env.get_template("dash/_desk_macros.html").module.lane_wait
    c = {"reasons": ["DATA_STALE"], "stale_context": {"word": "SCHEDULED BREAK", "note": "30 open-market minutes"}}
    html = str(macro(c))
    assert "blocked by: DATA_STALE" in html and "DATA_STALE · SCHEDULED BREAK" in html
    assert "The gate is unchanged: the lane stays WAIT" in html and ">WAIT<" in html
    plain = str(macro({"reasons": ["DATA_STALE"]}))
    assert "SCHEDULED BREAK" not in plain and "blocked by: DATA_STALE" in plain
