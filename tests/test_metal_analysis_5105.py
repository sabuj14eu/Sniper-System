"""v5.105 — 🥇 METAL ANALYSIS: the NRTR Gold/Silver EA as a DEMO data
witness. The door stores its snapshot verbatim and says what it kept; the
page shows every field as OBSERVED EA STATE under the fixed label
ANALYSIS ONLY — DEMO — NOT A TRADE SIGNAL; a missing or stale snapshot is
UNKNOWN / STALE and never a direction; and NOTHING that decides — lane,
council, planner, slot, alignment, bias, structural panel, executor — can
reach this data (import graph), nor can this data reach a threshold.
"""
import ast
import inspect
import pathlib
import time
from datetime import datetime, timedelta, timezone

from tests.conftest import page_content

H = {"X-Brain-Secret": "test-brain-secret"}
ROOT = pathlib.Path(__file__).resolve().parent.parent


def _snapshot(symbol="XAUUSD", metal="GOLD", now=None, **over):
    """A snapshot shaped exactly like NRTR_QML_MetalScalper 1.6.0 sends it,
    with every reading as strongly one-sided as the EA can say."""
    now = now or datetime.now(timezone.utc)
    ts = int(now.timestamp())
    body = {
        "system": "NQ-EA", "kind": "telemetry", "mode": "ANALYSIS_ONLY",
        "label": "ANALYSIS ONLY - DEMO - NOT A TRADE SIGNAL", "source": "NRTR_QML_MetalScalper", "ea_version": "1.6.0",
        "symbol": symbol, "metal": metal, "account_mode": "demo", "magic": 180915,
        "ts_server": ts + 10800, "ts_gmt": ts, "server_offset_sec": 10800, "heartbeat_sec": 60,
        "ready": True, "fresh": True, "data_reason": "",
        "candles": {"state": "CLOSED FRESH", "m1_closed_server": ts + 10800 - 75, "m1_age_sec": 15,
                    "m5_closed_server": ts + 10800 - 400, "m5_age_sec": 100, "m15_closed_server": ts + 10800 - 1000, "m15_age_sec": 100,
                    "atr5": 3.5, "atr1": 0.9, "atr15": 7.1, "atr_period": 14, "bid": 4154.1, "ask": 4154.4, "spread_pts": 30},
        "m15": {"context": "BULLISH", "nrtr_dir": "BULLISH", "nrtr_level": 4140.0, "ema_slow": 4120.5, "ema_slow_period": 200,
                "close": 4154.0, "closed_server": ts + 10800 - 1000},
        "m5": {"regime": "BULLISH", "nrtr_dir": "BULLISH", "nrtr_level": 4147.2, "structure": "HL -> HH", "structure_state": "BULL",
               "lookback": 3, "reasons": [], "close": 4154.2, "closed_server": ts + 10800 - 400, "res_above": 4160.0, "sup_below": 4141.0},
        "m1": {"nrtr_dir": "BULLISH", "nrtr_level": 4152.0, "trigger": "BUY", "reasons": [], "forecast_next": "UP", "forecast_score": 4,
               "forecast_resolved": 118, "forecast_hits": 61, "forecast_evidence": "n>=100", "ema_fast": 4153.3, "ema_fast_period": 20,
               "close": 4154.3, "closed_server": ts + 10800 - 75},
        "observed": {"label": "OBSERVED EA STATE - not a SignalMesh recommendation", "verdict": "SCALP BUY NOW  entry 4154.40  SL 4149.15  TP 4157.90  (auto)",
                     "near": "", "final": "BUY", "final_reason": "", "gate": [], "algo_trading": True, "auto_scalp": True, "pending_auto": True, "allow_real": False},
        "scalp_row": {"side": "BUY MKT", "entry": 4154.4, "sl": 4149.15, "tp": 4157.9, "lot": 0.09, "loss_at_sl": 47.25, "sl_atr": 1.5, "tp_atr": 1.0,
                      "time_stop_bars": 45, "state": "TRIGGER NOW - auto"},
        "radar": {"up": {"state": "NEAR", "score": 6, "pressure": "MEDIUM", "level": 4160.0, "dist_atr": 0.8},
                  "down": {"state": "FAR", "score": 1, "pressure": "LOW", "level": 4141.0, "dist_atr": 3.7}},
        "ny": {"high_side": "OPEN", "low_side": "OPEN", "in_session": False, "pre_range_ok": True, "pre_hi": 4162.0, "pre_lo": 4131.0},
        "plans": [{"slot": "QML M5", "kind": "QML", "tf": "M5", "side": "BUY", "order": "LIMIT", "status": "WAITING FOR FILL",
                   "entry": 4147.5, "sl": 4143.1, "tp1": 4151.9, "tp2": 4156.3, "level": 4149.0, "level2": 4142.9,
                   "made_at_server": ts + 10800 - 900, "signal_id": "NQ:XAUUSD:NQ-Q1788221100", "placed": True},
                  {"slot": "SCALP M1", "kind": "SCALP", "tf": "M1", "side": "BUY", "order": "MARKET", "status": "active",
                   "entry": 4154.4, "sl": 4149.15, "tp1": 4157.9, "tp2": 4157.9, "level": 0, "level2": 0,
                   "made_at_server": ts + 10800 - 15, "signal_id": "NQ:XAUUSD:NQ-S1788221800", "placed": False}],
        "account": {"balance": 10000.0, "floating": 0.0, "day_pnl": 12.5, "open_positions": 0, "pending_orders": 1, "manual_positions": 0,
                    "manual_orders": 0, "trades_today": 2, "risk_pct": 0.5, "risk_money": 50.0, "last_trade": "SCALP BUY +3.47"},
        "record": {"scalp": {"done": 94, "won": 60, "lost": 34, "evidence": "n<100 = early"},
                   "qml": {"done": 7, "won": 4, "lost": 3, "evidence": "n<20 = luck"},
                   "pullback": {"done": 46, "won": 30, "lost": 16, "evidence": "n<100 = early"},
                   "ny_trap": {"done": 0, "won": 0, "lost": 0, "evidence": "n<20 = luck"},
                   "radar": {"done": 12, "won": 6, "lost": 6, "evidence": "n<20 = luck"}},
        "future_key_the_platform_does_not_know": {"passes": "through"},
    }
    body.update(over)
    return body


def _wipe(db, *symbols):
    from app.models.trading import MetalTelemetry

    q = db.query(MetalTelemetry)
    if symbols:
        q = q.filter(MetalTelemetry.symbol.in_(symbols))
    q.delete(synchronize_session=False)
    db.commit()


# ── 1. the door ─────────────────────────────────────────────────────────
def test_the_door_stores_verbatim_refuses_anything_else_and_says_what_it_kept(client):
    from app.database import SessionLocal
    from app.models.trading import MetalTelemetry, Signal
    from app.services.metal_analysis import latest_row, view

    db = SessionLocal()
    try:
        _wipe(db, "GOLD", "SILVER")
        signals_before = db.query(Signal).count()
        body = _snapshot()
        assert client.post("/webhooks/metal/telemetry", json=body).status_code == 401
        r = client.post("/webhooks/metal/telemetry", headers=H, json=body)
        assert r.status_code == 200, r.text
        j = r.json()
        assert j["ok"] is True and j["stored"] == 1 and j["symbol"] == "GOLD" and j["mode"] == "ANALYSIS_ONLY"
        assert j["label"] == "ANALYSIS ONLY — DEMO — NOT A TRADE SIGNAL" and j["account_mode"] == "demo"
        assert isinstance(j["skew_sec"], int) and abs(j["skew_sec"]) < 30, "two clocks compared, not one assumed"
        db.expire_all()
        row = latest_row(db, "GOLD")
        assert row.payload == body, "stored VERBATIM — unknown keys pass through, nothing renamed"
        assert row.broker_symbol == "XAUUSD" and row.ea_fresh is True and row.ts_gmt == body["ts_gmt"] and row.mode == "ANALYSIS_ONLY"
        assert db.query(Signal).count() == signals_before, "a snapshot never becomes a Signal"
        # refusals: not telemetry, not analysis-only, not a metal — refused, never reinterpreted
        for bad, word in (({**body, "kind": "signal"}, "kind"), ({**body, "mode": "LIVE"}, "mode"),
                          ({**body, "symbol": "US100", "metal": ""}, "metal"), ([body], "object")):
            r = client.post("/webhooks/metal/telemetry", headers=H, json=bad)
            assert r.status_code == 400 and word in r.text.lower(), (word, r.text)
        assert db.query(MetalTelemetry).count() == 1
        # a REAL account's snapshot is kept (truth is never dropped) and flagged on the view
        r = client.post("/webhooks/metal/telemetry", headers=H, json=_snapshot(symbol="XAGUSD.m", metal="", account_mode="real"))
        assert r.status_code == 200 and r.json()["symbol"] == "SILVER" and r.json()["account_mode"] == "real"
        db.expire_all()
        v = view(latest_row(db, "SILVER"), "SILVER", datetime.now(timezone.utc))
        assert any("REAL ACCOUNT IS REPORTING" in n for n in v["quality"]["notes"])
        assert v["quality"]["state"] == "FRESH"
    finally:
        _wipe(db, "GOLD", "SILVER")
        db.close()


# ── 2 & 10. the page with telemetry absent ──────────────────────────────
def test_the_page_renders_with_telemetry_absent_and_says_unknown_not_a_value(client, user_client):
    from app.database import SessionLocal
    from app.services.metal_analysis import view

    db = SessionLocal()
    try:
        _wipe(db, "GOLD", "SILVER")
    finally:
        db.close()
    for sym in ("GOLD", "SILVER"):
        page = user_client.get(f"/metal?symbol={sym}")
        assert page.status_code == 200
        text = page_content(page.text)
        # 5.264: with no snapshot the account is NOT KNOWN — the page no longer says DEMO on nobody's word
        assert "ANALYSIS ONLY — ACCOUNT NOT KNOWN — NOT A TRADE SIGNAL" in text and "NOT A TRADE SIGNAL" in text
        assert "DATA: <b>UNKNOWN</b>" in text and f"NO TELEMETRY RECEIVED for {sym}" in text
        assert "OBSERVED FROM EA (ACCOUNT NOT KNOWN)" in text and "DEMO EA" not in text
    v = view(None, "GOLD", datetime.now(timezone.utc))
    assert v["quality"]["state"] == "UNKNOWN" and v["has_data"] is False and v["plans"] == [] and v["raw_json"] == ""
    by_title = {s["title"]: {r["k"]: r["v"] for r in s["rows"]} for s in v["sections"]}
    assert by_title["M5 REGIME / STRUCTURE"]["regime"] == "UNKNOWN"
    assert by_title["M15 CONTEXT"]["context"] == "UNKNOWN"
    assert by_title["M1 TRIGGER / FORECAST"]["trigger"] == "UNKNOWN"
    assert by_title["OBSERVED EA STATE"]["EA final state"] == "UNKNOWN"
    every_value = " ".join(r["v"] for s in v["sections"] for r in s["rows"])
    for word in ("BULL", "BEAR", "BUY", "SELL", "UP", "DOWN"):
        assert word not in every_value.replace("UNKNOWN", ""), word
    # /metal with no symbol and with a non-metal symbol both land on GOLD, never on an invented asset
    assert user_client.get("/metal").status_code == 200
    assert "[XAUUSD · GOLD]" in user_client.get("/metal?symbol=US100").text


# ── 3, 4, 5. stale, unknown and missing sections never become a reading ─
def test_stale_or_missing_telemetry_stays_stale_or_unknown_never_a_direction(client):
    from app.database import SessionLocal
    from app.services.metal_analysis import latest_row, quality, store, view

    db = SessionLocal()
    try:
        _wipe(db, "GOLD")
        now = datetime.now(timezone.utc)
        # a snapshot received an hour ago, however bullish, is STALE
        store(db, _snapshot(now=now - timedelta(hours=1)), now - timedelta(hours=1))
        db.commit()
        q = quality(latest_row(db, "GOLD"), now)
        assert q["state"] == "STALE" and q["age_sec"] >= 3600 and "past the 180s limit" in q["reason"]
        v = view(latest_row(db, "GOLD"), "GOLD", now)
        assert v["quality"]["state"] == "STALE"
        # the EA itself saying its candles are stale wins even when the snapshot is seconds old
        _wipe(db, "GOLD")
        store(db, _snapshot(now=now, fresh=False, data_reason="DATA STALE / MARKET CLOSED"), now)
        db.commit()
        q = quality(latest_row(db, "GOLD"), now)
        assert q["state"] == "STALE" and "DATA STALE / MARKET CLOSED" in q["reason"]
        # no `fresh` word at all: noted, never assumed fresh
        _wipe(db, "GOLD")
        body = _snapshot(now=now)
        del body["fresh"]
        store(db, body, now)
        db.commit()
        q = quality(latest_row(db, "GOLD"), now)
        assert q["ea_fresh"] is None and any("did not say" in n for n in q["notes"])
        # missing sections are UNKNOWN in every row — never BULLISH, never NEUTRAL
        _wipe(db, "GOLD")
        body = _snapshot(now=now)
        for k in ("m5", "m15", "m1", "plans", "observed"):
            del body[k]
        store(db, body, now)
        db.commit()
        v = view(latest_row(db, "GOLD"), "GOLD", now)
        by_title = {s["title"]: {r["k"]: r["v"] for r in s["rows"]} for s in v["sections"]}
        assert by_title["M5 REGIME / STRUCTURE"]["regime"] == "UNKNOWN" and by_title["M5 REGIME / STRUCTURE"]["structure"] == "UNKNOWN"
        assert by_title["M15 CONTEXT"]["context"] == "UNKNOWN" and by_title["M1 TRIGGER / FORECAST"]["trigger"] == "UNKNOWN"
        assert by_title["OBSERVED EA STATE"]["EA banner"] == "UNKNOWN" and v["plans"] == []
        assert v["quality"]["state"] == "FRESH", "the snapshot arrived; its content is what is unknown"
        # a clock skew between the two witnesses is said, never corrected
        _wipe(db, "GOLD")
        store(db, _snapshot(now=now, ts_gmt=int(now.timestamp()) - 3600), now)
        db.commit()
        q = quality(latest_row(db, "GOLD"), now)
        assert q["skew_sec"] == 3600 and any("CLOCK SKEW" in n for n in q["notes"])
    finally:
        _wipe(db, "GOLD")
        db.close()


def test_a_fresh_snapshot_is_shown_as_the_eas_words_with_provenance(client, user_client):
    from app.database import SessionLocal
    from app.services.metal_analysis import latest_row, view

    db = SessionLocal()
    try:
        _wipe(db, "GOLD")
        r = client.post("/webhooks/metal/telemetry", headers=H, json=_snapshot())
        assert r.status_code == 200
        v = view(latest_row(db, "GOLD"), "GOLD", datetime.now(timezone.utc))
        by_title = {s["title"]: {r["k"]: r["v"] for r in s["rows"]} for s in v["sections"]}
        assert v["quality"]["state"] == "FRESH"
        assert by_title["M5 REGIME / STRUCTURE"]["regime"] == "BULLISH" and by_title["M5 REGIME / STRUCTURE"]["structure"] == "HL -> HH"
        assert by_title["M5 REGIME / STRUCTURE"]["lookback"] == "3 bars each side"
        assert by_title["M15 CONTEXT"]["context"] == "BULLISH" and by_title["M1 TRIGGER / FORECAST"]["trigger"] == "BUY"
        assert by_title["M1 TRIGGER / FORECAST"]["forecast resolved / hits"] == "118 / 61"
        assert by_title["ATR / CANDLE STATE"]["candle state"] == "CLOSED FRESH" and by_title["ATR / CANDLE STATE"]["EA says fresh"] == "yes"
        assert by_title["M1 TRIGGER / FORECAST"]["age (EA clock)"] == "15s", "ages are the EA's own, never re-derived across clocks"
        assert "server" in by_title["M1 TRIGGER / FORECAST"]["closed bar"], "bar stamps stay in server time, labelled"
        assert by_title["OBSERVED EA STATE"]["EA banner"].startswith("SCALP BUY NOW")
        assert by_title["M5 REGIME / STRUCTURE"]["reasons"] == "none", "an explicitly empty reason list is a fact, not silence"
        assert by_title["OBSERVED EA STATE"]["EA final reason"] == "none"
        assert by_title["EA / MT5 STATUS"]["account mode"] == "DEMO" and by_title["EA / MT5 STATUS"]["EA version"] == "1.6.0"
        assert by_title["EA RECORD (its loaded history)"]["scalp"] == "94 done · 60 won · 34 lost · n<100 = early"
        assert len(v["plans"]) == 2 and all(p["provenance"] == "OBSERVED FROM DEMO EA" for p in v["plans"])
        assert v["plans"][0]["slot"] == "QML M5" and v["plans"][0]["entry"] == "4147.5" and v["plans"][0]["placed"] == "yes"
        assert "future_key_the_platform_does_not_know" in v["raw_json"]
        page = user_client.get("/metal?symbol=GOLD")
        text = page_content(page.text)
        assert page.status_code == 200 and "DATA: <b>FRESH</b>" in text and "HL -&gt; HH" in text and "4147.5" in text
        assert "OBSERVED FROM DEMO EA" in text and "ANALYSIS ONLY — DEMO — NOT A TRADE SIGNAL" in text
        assert "SCALP BUY NOW" in text and "RAW TELEMETRY" in text
    finally:
        _wipe(db, "GOLD")
        db.close()


# ── 1, 2, 3, 9 of the brief: the hard boundary, over the import graph ───
DECIDERS = [
    "app/services/desk.py", "app/services/verdict.py", "app/services/structural_panel.py", "app/services/live_opps.py",
    "app/services/decision_chain.py", "app/services/alignment.py", "app/services/bias_card.py", "app/services/combined_context.py",
    "app/services/session_cards.py", "app/services/market_behaviour.py", "app/services/scalp_watch.py", "app/services/sweeper.py",
    "app/services/collector.py", "app/services/bridge.py", "app/services/opportunity.py", "app/services/candidates.py",
    "app/services/readiness.py", "app/services/autonomous.py", "app/services/research_engine.py", "app/services/modellab.py",
    "app/routers/planner.py", "app/routers/api_v1.py", "app/routers/trading.py", "app/routers/session_center.py",
    "app/routers/scanner_page.py", "app/routers/strategy_lab.py", "app/routers/factory_page.py",
]
ALLOWED_READERS = {"app/routers/webhooks.py", "app/routers/intel.py", "app/models/__init__.py", "app/services/metal_analysis.py",
                   "app/services/crypto_analysis.py",   # v5.107: the crypto twin of the read model, same boundary (its own tests)
                   "app/services/forex_analysis.py"}    # v5.115: the forex twin, same boundary (its own tests)


def _imports_of(path: pathlib.Path) -> set[str]:
    tree = ast.parse(path.read_text())
    out = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            out |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module:
            out.add(node.module)
            out |= {f"{node.module}.{a.name}" for a in node.names}
    return out


def test_no_decider_reads_the_telemetry_and_the_telemetry_reads_no_decider():
    """Planner, executor path, lanes, gates, alignment, bias, council-side
    read models: none imports the module or the table. The whole app tree
    is swept, and the readers are an explicit allow-list — a new reader is
    a test change, on purpose."""
    for rel in DECIDERS:
        imps = _imports_of(ROOT / rel)
        assert not any("metal_analysis" in i or "MetalTelemetry" in i for i in imps), rel
    readers = set()
    for path in (ROOT / "app").rglob("*.py"):
        rel = str(path.relative_to(ROOT))
        if rel == "app/models/trading.py":
            continue
        src = path.read_text()
        if "metal_analysis" in src or "MetalTelemetry" in src:
            readers.add(rel)
    assert readers <= ALLOWED_READERS, readers - ALLOWED_READERS
    # and the module itself: no network, no shell, no decider, no macro source
    imps = _imports_of(ROOT / "app/services/metal_analysis.py")
    assert not (imps & {"requests", "httpx", "urllib", "socket", "subprocess", "os"}), imps
    app_imports = {i for i in imps if i.startswith("app.")}
    assert app_imports <= {"app.models.trading", "app.models.trading.MetalTelemetry", "app.services.market_time",
                           "app.services.market_time.aware"}, app_imports
    tree = ast.parse((ROOT / "app/services/metal_analysis.py").read_text())
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            assert node.func.attr not in {"post", "put", "patch", "system", "popen", "run", "connect"}, node.func.attr


def test_the_door_and_the_page_never_reach_an_order():
    from app.routers import intel, webhooks

    for fn in (webhooks.metal_telemetry, intel.metal_page):
        src = inspect.getsource(fn)
        for word in ("order_send", "dispatch", "build_plan", "Trade(", "Signal(", "notify", "bridge"):
            assert word not in src, (fn.__name__, word)


def test_the_module_holds_no_threshold_of_the_platform_and_infers_no_relationship():
    """Its module-level constants are display hygiene (staleness, skew,
    retention, size) — an explicit list, so a new number here is a test
    change. No identifier in its code names a macro input; the view takes
    no macro argument at all, so an opposite context cannot reach it."""
    from app.services import metal_analysis as m

    consts = {k for k, v in vars(m).items() if k.isupper() and not k.startswith("_")}
    assert consts == {"RULE", "SOURCE", "LABEL", "OBSERVED", "SYMBOLS", "FRESH", "STALE", "UNKNOWN",
                      "STALE_FACTOR", "STALE_FLOOR_SEC", "SKEW_WARN_SEC", "RETENTION_DAYS", "MAX_PAYLOAD_BYTES",
                      "SWING_SLOTS"}, consts   # v5.107: the two M15 swing slot names the swing cards pick (display, not a threshold)
    assert list(inspect.signature(m.view).parameters) == ["row", "symbol", "now"]
    assert list(inspect.signature(m.quality).parameters) == ["row", "now"]
    tree = ast.parse((ROOT / "app/services/metal_analysis.py").read_text())
    names = {n.id.lower() for n in ast.walk(tree) if isinstance(n, ast.Name)} | \
            {n.attr.lower() for n in ast.walk(tree) if isinstance(n, ast.Attribute)}
    for word in ("dxy", "oil", "us10y", "us02y", "war", "geo", "headline", "macro", "relationship", "effect", "bias",
                 "threshold", "gate", "lane", "verdict", "council", "planner", "slot", "executor"):
        assert word not in names, word


def test_a_strongly_directional_snapshot_changes_no_lane_bias_or_alignment(client):
    """The strongest BULLISH snapshot the EA can send is stored, and then
    CURRENT BIAS, the alignment's source list and the lane chain are what
    they were. The lane chain is called with opposite macro context on
    both sides of the ingest and is identical either way."""
    from app.database import SessionLocal
    from app.services.alignment import evidence_alignment
    from app.services.bias_card import current_bias
    from app.services.decision_chain import lane_chain

    db = SessionLocal()
    try:
        _wipe(db, "GOLD")
        now = datetime.now(timezone.utc)
        lane = {"label": "⚡ Scalp", "c": {"decision": "SELL", "reasons": [], "structure": "LH/LL", "tf": "15m", "lookback": 12,
                                          "last_close": 4280.0, "atr": 9.2, "freshness": "LIVE", "engine": "scalp-v1"},
                "validity": {"verdict": "UNPROVEN", "checks": [{"ok": True}]}}
        view_ = {"symbol": "GOLD", "bias": None, "news": "LOW", "snapshot": {}}
        cc_a = {"dxy": "BULLISH", "oil": "BEARISH", "war": "ACTIVE", "macro": "PENDING", "macro_effect": "UNKNOWN"}
        cc_b = {"dxy": "BEARISH", "oil": "BULLISH", "war": "CALM", "macro": "NONE", "macro_effect": "UNKNOWN"}
        bias_before = {k: v for k, v in current_bias(db, "GOLD", now).items() if k not in ("as_of",)}
        align_before = [(s["name"], s["counted"]) for s in evidence_alignment(db, "GOLD", now=now, lane="scalp")["sources"]]
        chain_before = lane_chain(dict(lane), view_, None, None, None, cc_a)["counted"]

        assert client.post("/webhooks/metal/telemetry", headers=H, json=_snapshot(now=now)).status_code == 200
        db.expire_all()
        bias_after = {k: v for k, v in current_bias(db, "GOLD", now).items() if k not in ("as_of",)}
        align_after = [(s["name"], s["counted"]) for s in evidence_alignment(db, "GOLD", now=now, lane="scalp")["sources"]]
        assert bias_after == bias_before and bias_after["state"] == "UNKNOWN" or bias_after == bias_before
        assert align_after == align_before
        assert not any("NRTR" in n or "metal" in n.lower() for n, _ in align_after)
        assert lane_chain(dict(lane), view_, None, None, None, cc_b)["counted"] == chain_before
        assert lane["c"]["decision"] == "SELL" and lane["validity"]["verdict"] == "UNPROVEN"
    finally:
        _wipe(db, "GOLD")
        db.close()


def test_retention_prunes_only_old_rows_of_the_same_metal(client):
    from app.database import SessionLocal
    from app.models.trading import MetalTelemetry
    from app.services.metal_analysis import RETENTION_DAYS, count_rows, store

    db = SessionLocal()
    try:
        _wipe(db, "GOLD", "SILVER")
        now = datetime.now(timezone.utc)
        old = now - timedelta(days=RETENTION_DAYS + 1)
        store(db, _snapshot(now=old), old)
        store(db, _snapshot(now=old, symbol="XAGUSD", metal="SILVER"), old)
        db.commit()
        assert count_rows(db, "GOLD") == 1 and count_rows(db, "SILVER") == 1
        r = store(db, _snapshot(now=now), now)
        db.commit()
        assert r["pruned"] == 1 and count_rows(db, "GOLD") == 1 and count_rows(db, "SILVER") == 1, "SILVER's old row is not GOLD's to prune"
    finally:
        _wipe(db, "GOLD", "SILVER")
        db.close()


def test_the_nav_and_the_changelog_carry_the_page():
    base = (ROOT / "app/templates/dash/_base.html").read_text()
    assert "('metal','/metal','🥇','Metal Analysis')" in base
    log = (ROOT / "docs/CHANGELOG.md").read_text()
    assert "## 5.105" in log and "metal_telemetry" in log, "a new table ships with its migration note"
