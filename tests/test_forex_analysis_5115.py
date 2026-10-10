"""v5.115 — 💱 FOREX ANALYSIS: the NRTR forex EA (any currency pair) as a
DEMO data witness, on the metal page's read model. The forex door stores
verbatim under the canonical six-letter pair and refuses a metal and a
coin; the metal and crypto doors refuse a pair; the page shows one tab
per pair with the EA's PAIR PROFILE and CURRENCY STRENGTH; and ALL THREE
boards now carry the EA's asset layer — its clock, H4 / H1 with BOS /
CHoCH, the witnesses, the vote, the MT5 calendar news guard, the session
and week state, the smart exit and the portfolio — every row the EA's
own word, UNKNOWN on an older EA; the new module sits inside the same
import-graph boundary as the metal one.
"""
import ast
import inspect
import pathlib
from datetime import datetime, timezone

from tests.conftest import page_content
from tests.test_crypto_analysis_5107 import _crypto
from tests.test_metal_analysis_5105 import DECIDERS, H, _imports_of, _snapshot

ROOT = pathlib.Path(__file__).resolve().parent.parent


def _layer(ts: int) -> dict:
    """The asset layer as metal 1.9.3 / crypto 1.3.3 / forex 1.0.4 send it
    (the forex keys are a superset: home sessions, tilt, exposure)."""
    return {
        "clock": "AUTO", "clock_offset_min": 180, "ny_dst": True, "eu_dst": True, "ny_open_min": 990, "ny_close_min": 1380,
        "london_open_min": 600, "asia_open_min": 120, "rollover_min": 1440,
        "htf": {"h4": {"ok": True, "context": "BULLISH", "structure": "HL -> HH", "last_break": "BOS UP @ 1.0902 (3 bars ago)", "bars": 300},
                "h1": {"ok": True, "context": "BEARISH", "structure": "LH -> LL", "last_break": "CHoCH DOWN @ 1.0860 (7 bars ago)", "bars": 500},
                "m5_last_break": "BOS UP @ 1.0855 (2 bars ago)"},
        "witnesses": {"oil": {"symbol": "", "dir": ""}, "gold": {"symbol": "XAUUSD", "dir": "BULLISH"},
                      "bond": {"symbol": "US10Y", "kind": "yield", "dir": "BEARISH"}, "dxy": {"symbol": "USDX", "dir": "BEARISH"}},
        "macro": {"buy_vote": 3, "sell_vote": -3, "buy_voters": "strength+2 dxy+1 news+0 h4+1 h1-1", "sell_voters": "strength-2 dxy-1 h4-1 h1+1",
                  "gate": True, "block_level": 2},
        "news": {"state": "GUARD", "text": "FOMC Statement USD in 25 min - HIGH TOP TIER", "block": True, "unknown": False, "events_cached": 9,
                 "read_at_server": ts + 10800 - 30, "before_min": 30, "after_min": 30,
                 "events": [{"ccy": "USD", "name": "FOMC Statement", "time_server": ts + 10800 + 1500, "importance": 3, "top_tier": True, "impact": 0},
                            {"ccy": "EUR", "name": "Factory Orders", "time_server": ts + 10800 - 3600, "importance": 2, "top_tier": False, "impact": 1}]},
        "session": {"now": "NEW YORK", "home": "LONDON+NY", "home_open": True, "home_gated": True, "tilt": -1, "tilt_gated": True,
                    "rollover": False, "week_edge": False, "week_text": "", "dow": 3, "clock": "NY 16:30-23:00 srv (+3h, DST)"},
        "portfolio": {"positions": 1, "max": 3, "exposure": "USD short x1", "max_ccy_exposure": 2},
        "smart_exit": {"on": True, "flip_profit_r": 0.1, "flip_cut_loss": True, "m1_profit_r": 0.5, "lock_at_r": 0.7, "lock_r": 0.1,
                       "last": "BANKED #4411 +0.32R on M5 flip"},
    }


def _forex(symbol="EURUSD", base="EUR", quote="USD", pair_class="MAJOR", **over):
    """The forex EA's snapshot: the metal body minus `metal`, plus the
    forex identity, the class profile, the strength block and the layer."""
    body = _snapshot(symbol=symbol)
    body.pop("metal", None)
    ts = int(body["ts_gmt"])
    body.update({"source": "NRTR_QML_ForexScalper", "ea_version": "1.0.4", "magic": 180917, "engine": "NQ-FOREX",
                 "asset_class": "forex", "pair_class": pair_class, "base": base, "quote": quote, "pip": 0.0001,
                 "specialist": True, "prof_risk": 1.0, "prof_buf": 1.0, "prof_imp": 1.0, "prof_spread_atr": 0.15, "prof_radar": True, "prof_scalp": True,
                 "vol_regime": "NORMAL", "vol_ratio": 0.9, "spike_dir": 0, "spike_atr": 0.0, "spike_x": 0.0, "spike_retrace": 0.0,
                 "strength": {"ok": True, "base": 1.35, "quote": -0.8, "diff": 2.15, "grade": 2, "pairs": 7, "bars": 24,
                              "basket": {"EUR": 1.35, "USD": -0.8, "GBP": 0.4, "JPY": -1.1, "AUD": 0.2, "CAD": -0.3, "CHF": 0.25}}})
    body.update(_layer(ts))
    body.update(over)
    return body


PAIRS = ("EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "USDCAD", "USDCHF", "NZDUSD", "GBPJPY", "USDTRY", "EURGBP")


def _clean():
    from app.database import SessionLocal
    from app.models.trading import MetalTelemetry

    with SessionLocal() as db:
        db.query(MetalTelemetry).filter(MetalTelemetry.rule == "forex-analysis-v1").delete(synchronize_session=False)
        db.query(MetalTelemetry).filter(MetalTelemetry.symbol.in_(PAIRS)).delete(synchronize_session=False)
        db.commit()


def test_the_forex_door_stores_under_the_pair_and_the_three_doors_refuse_each_other(client):
    from app.database import SessionLocal
    from app.models.trading import MetalTelemetry, Signal

    _clean()
    with SessionLocal() as db:
        signals_before = db.query(Signal).count()
    # the EA's own base / quote first, whatever the broker spelling; then the symbol when the words are missing
    for sym, base, quote, cls, want in (("EURUSD", "EUR", "USD", "MAJOR", "EURUSD"), ("#GBPJPY.m", "GBP", "JPY", "CROSS", "GBPJPY"),
                                        ("mUSDTRY", "USD", "TRY", "EXOTIC", "USDTRY"), ("EUR/GBP", "", "", "CROSS", "EURGBP"),
                                        ("#USDJPY.c", "", "", "MAJOR", "USDJPY")):
        r = client.post("/webhooks/forex/telemetry", headers=H, json=_forex(symbol=sym, base=base, quote=quote, pair_class=cls))
        assert r.status_code == 200, r.text
        j = r.json()
        assert j["ok"] and j["stored"] == 1 and j["symbol"] == want and j["rule"] == "forex-analysis-v1", j
    # the other asset classes are refused, never reinterpreted — every way round
    assert client.post("/webhooks/forex/telemetry", headers=H, json=_snapshot()).status_code == 400          # GOLD at the forex door
    assert client.post("/webhooks/forex/telemetry", headers=H, json=_crypto()).status_code == 400            # BTC at the forex door
    r = client.post("/webhooks/metal/telemetry", headers=H, json=_forex())                                   # EURUSD at the metal door
    assert r.status_code == 400 and "metal" in r.text
    r = client.post("/webhooks/crypto/telemetry", headers=H, json=_forex())                                  # EURUSD at the crypto door
    assert r.status_code == 400 and "crypto" in r.text
    # a metal or a coin labelled forex, a body without the asset class, a non-telemetry body, no secret
    assert client.post("/webhooks/forex/telemetry", headers=H, json=_forex(symbol="XAUUSD", base="XAU", quote="USD")).status_code == 400
    assert client.post("/webhooks/forex/telemetry", headers=H, json=_forex(symbol="BTCUSD", base="BTC", quote="USD")).status_code == 400
    assert client.post("/webhooks/forex/telemetry", headers=H, json=_forex(symbol="EUREUR", base="", quote="")).status_code == 400
    assert client.post("/webhooks/forex/telemetry", headers=H, json=_forex(asset_class="")).status_code == 400
    assert client.post("/webhooks/forex/telemetry", headers=H, json=_forex(kind="signal")).status_code == 400
    assert client.post("/webhooks/forex/telemetry", headers=H, json=_forex(mode="LIVE")).status_code == 400
    assert client.post("/webhooks/forex/telemetry", json=_forex()).status_code == 401
    with SessionLocal() as db:
        rows = db.query(MetalTelemetry).filter(MetalTelemetry.rule == "forex-analysis-v1").all()
        assert {r.symbol for r in rows} == {"EURUSD", "GBPJPY", "USDTRY", "EURGBP", "USDJPY"}
        eu = [r for r in rows if r.symbol == "EURUSD"][-1]
        assert eu.payload["future_key_the_platform_does_not_know"] == {"passes": "through"}, "verbatim, append-only"
        assert eu.payload["strength"]["basket"]["JPY"] == -1.1 and eu.payload["news"]["events"][0]["name"] == "FOMC Statement"
        assert eu.broker_symbol == "EURUSD" and eu.source == "NRTR_QML_ForexScalper" and eu.account_mode == "demo"
        assert db.query(Signal).count() == signals_before, "the door touches no Signal"
        assert db.query(MetalTelemetry).filter(MetalTelemetry.symbol.in_(("GOLD", "SILVER", "BTC")),
                                               MetalTelemetry.rule == "forex-analysis-v1").count() == 0
    _clean()


def test_the_page_shows_one_tab_per_pair_with_the_eas_layer_and_unknown_for_a_silent_pair(client, user_client):
    _clean()
    assert client.post("/webhooks/forex/telemetry", headers=H, json=_forex()).status_code == 200
    assert client.post("/webhooks/forex/telemetry", headers=H, json=_forex(symbol="#GBPJPY.m", base="GBP", quote="JPY", pair_class="CROSS",
                                                                           pip=0.01, prof_risk=0.75)).status_code == 200
    r = user_client.get("/forex?symbol=EURUSD")
    assert r.status_code == 200
    t = page_content(r.text)
    assert "FOREX ANALYSIS" in t and "ANALYSIS ONLY — DEMO — NOT A TRADE SIGNAL" in t and "forex-analysis-v1" in t
    for tab in ("[EURUSD · EURUSD]", "[GBPUSD · GBPUSD]", "[USDJPY · USDJPY]", "[AUDUSD · AUDUSD]", "[USDCAD · USDCAD]",
                "[USDCHF · USDCHF]", "[NZDUSD · NZDUSD]", "[#GBPJPY.m · GBPJPY]"):
        assert tab in t, tab
    assert "/forex?symbol=GBPJPY" in r.text and "/metal?symbol=" not in r.text and "/crypto?symbol=" not in r.text
    # the forex-only sections, the EA's words
    assert "PAIR PROFILE (forex EA)" in t and "MAJOR" in t and "EUR / USD" in t and "0.15 x ATR(M5)" in t
    assert "CURRENCY STRENGTH (forex EA)" in t and "2 - strong (votes 2)" in t and "2.15" in t and "-1.1" in t and "7 / 24" in t
    # the layer every board carries, as the EA said it
    assert "CLOCK (EA 1.9+ / 1.3+ / forex)" in t and "AUTO" in t and "180 min" in t and "16:30 server / 23:00 server" in t and "10:00 server" in t
    assert "H4 / H1 CONTEXT + STRUCTURE (BOS / CHoCH)" in t and "BOS UP @ 1.0902 (3 bars ago)" in t and "CHoCH DOWN @ 1.0860 (7 bars ago)" in t
    assert "WITNESSES (EA reads)" in t and "US10Y (yield) · M15 NRTR BEARISH" in t and "USDX · M15 NRTR BEARISH" in t
    assert "none - the broker serves no such symbol (votes nothing on the EA)" in t, "oil NO DATA is repeated, never filled"
    assert "MACRO VOTE (EA)" in t and "+3" in t and "-3" in t and "strength+2 dxy+1 news+0 h4+1 h1-1" in t
    assert "NEWS GUARD (MT5 calendar, EA)" in t and "GUARD" in t and "FOMC Statement USD in 25 min - HIGH TOP TIER" in t
    assert "HIGH · TOP TIER · impact n/a or not released" in t and "MEDIUM · impact positive" in t and "30 / 30 min" in t
    assert "SESSION / WEEK (EA clock)" in t and "NEW YORK" in t and "LONDON+NY" in t and "SELL lean" in t and "NY 16:30-23:00 srv (+3h, DST)" in t
    assert "SMART EXIT (EA management)" in t and "BANKED #4411 +0.32R on M5 flip" in t and "0.7 / 0.1" in t
    assert "PORTFOLIO (EA, across its charts)" in t and "1 / 3" in t and "USD short x1" in t
    assert "OBSERVED FROM DEMO EA" in t and "EA SWING CARDS" in t
    # a major on the tab row that has never reported: UNKNOWN everywhere, never a value
    r = user_client.get("/forex?symbol=USDJPY")
    t = page_content(r.text)
    assert "NO TELEMETRY RECEIVED for USDJPY" in t and "DATA: <b>UNKNOWN</b>" in r.text
    own = t.split("PAIR PROFILE", 1)[1].split("RAW TELEMETRY")[0]
    assert own.count("UNKNOWN") > 60 and "BOS UP" not in own and "SELL lean" not in own and "FOMC" not in own and "USDX" not in own
    # an unknown symbol in the query is not echoed back: the board falls back to EURUSD
    r = user_client.get("/forex?symbol=DOGEUSD")
    assert r.status_code == 200 and "DOGE" not in page_content(r.text) and "[EURUSD · EURUSD]" in page_content(r.text)
    _clean()


def test_the_metal_and_crypto_boards_carry_the_layer_and_an_old_ea_reads_unknown(client, user_client):
    """metal 1.9 / crypto 1.3 send the same layer (no home session, no
    tilt, no exposure); the rows they do not send are absent, the rest
    is their word. An EA before the layer reads UNKNOWN, never a value."""
    from app.database import SessionLocal
    from app.models.trading import MetalTelemetry
    from app.services.metal_analysis import UNKNOWN, view

    ts = int(datetime.now(timezone.utc).timestamp())
    layer = _layer(ts)
    layer["witnesses"] = {"dxy": {"symbol": "USDX", "dir": "BEARISH"}, "bond": {"symbol": "ZN", "kind": "price", "dir": "BULLISH"}}
    layer["session"] = {"now": "LONDON", "rollover": False, "week_edge": True, "week_text": "FRIDAY CLOSE - orders pulled", "dow": 5, "clock": "AUTO +3h"}
    layer["portfolio"] = {"positions": 0, "max": 2}
    with SessionLocal() as db:
        db.query(MetalTelemetry).filter(MetalTelemetry.symbol.in_(("GOLD", "BTC"))).delete(synchronize_session=False)
        db.commit()
    try:
        assert client.post("/webhooks/metal/telemetry", headers=H, json=_snapshot(ea_version="1.9.3", **layer)).status_code == 200
        r = user_client.get("/metal?symbol=GOLD")
        t = page_content(r.text)
        for s in ("CLOCK (EA 1.9+ / 1.3+ / forex)", "H4 / H1 CONTEXT + STRUCTURE (BOS / CHoCH)", "WITNESSES (EA reads)",
                  "MACRO VOTE (EA)", "NEWS GUARD (MT5 calendar, EA)", "SESSION / WEEK (EA clock)", "SMART EXIT (EA management)",
                  "PORTFOLIO (EA, across its charts)"):
            assert s in t, s
        assert "ZN (price) · M15 NRTR BULLISH" in t and "FRIDAY CLOSE - orders pulled" in t and "0 / 2" in t
        assert "home session" not in t and "session tilt" not in t and "same-currency exposure" not in t, "a metal has no home session, no tilt, no currency exposure"
        assert "PAIR PROFILE" not in t and "CURRENCY STRENGTH" not in t and "COIN PROFILE" not in t
        # the crypto board: the BTC lead in the witness slot
        crypto_layer = dict(layer)
        crypto_layer["witnesses"] = {"lead": {"symbol": "BTCUSD", "dir": "BULLISH"}, "bond": {"symbol": "", "dir": ""}}
        assert client.post("/webhooks/crypto/telemetry", headers=H, json=_crypto(ea_version="1.3.3", **crypto_layer)).status_code == 200
        t = page_content(user_client.get("/crypto?symbol=BTC").text)
        assert "BTC lead" in t and "BTCUSD · M15 NRTR BULLISH" in t and "COIN PROFILE" in t and "WITNESSES (EA reads)" in t
        # an EA before the layer: UNKNOWN in every layer row, on the read model directly
        with SessionLocal() as db:
            db.query(MetalTelemetry).filter(MetalTelemetry.symbol == "GOLD").delete(synchronize_session=False)
            db.commit()
        assert client.post("/webhooks/metal/telemetry", headers=H, json=_snapshot(ea_version="1.6.0")).status_code == 200
        with SessionLocal() as db:
            from app.services.metal_analysis import latest_row

            v = view(latest_row(db, "GOLD"), "GOLD", datetime.now(timezone.utc))
        for key in ("clock", "htf", "witnesses", "vote", "news", "session", "smart_exit", "portfolio"):
            sec = next(s for s in v["sections"] if s["key"] == key)
            for row in sec["rows"]:
                assert row["v"] == UNKNOWN or all(part.strip() == UNKNOWN for part in row["v"].replace(" min", "").split("/")), (key, row)
    finally:
        with SessionLocal() as db:
            db.query(MetalTelemetry).filter(MetalTelemetry.symbol.in_(("GOLD", "BTC"))).delete(synchronize_session=False)
            db.commit()


def test_swing_cards_carry_a_pair_with_its_board_link(client, user_client):
    from app.services.metal_analysis import swing_cards

    _clean()
    swing = [{"slot": "QML M15", "kind": "QML", "tf": "M15", "side": "BUY", "order": "LIMIT", "status": "WAITING FOR FILL",
              "entry": 1.08412, "sl": 1.08102, "tp1": 1.08722, "tp2": 1.09032, "level": 1.0835, "level2": 1.0812,
              "made_at_server": 1788221000, "signal_id": "NQ:EURUSD:NQ-K1788221000", "placed": True}]
    assert client.post("/webhooks/forex/telemetry", headers=H, json=_forex(plans=swing)).status_code == 200
    from app.database import SessionLocal

    try:
        with SessionLocal() as db:
            cards = {c["symbol"]: c for c in swing_cards(db, datetime.now(timezone.utc))}
        assert cards["EURUSD"]["asset_class"] == "forex" and cards["EURUSD"]["plans"][0]["entry"] == "1.08412"
        for path in ("/forex", "/metal", "/crypto"):
            r = user_client.get(path)
            assert "1.08412" in page_content(r.text) and '/forex?symbol=EURUSD' in r.text, path
    finally:
        _clean()


def test_the_forex_module_sits_inside_the_same_boundary_and_names_no_decider():
    for rel in DECIDERS:
        imps = _imports_of(ROOT / rel)
        assert not any("forex_analysis" in i for i in imps), rel
    readers = set()
    for path in (ROOT / "app").rglob("*.py"):
        rel = str(path.relative_to(ROOT))
        if "forex_analysis" in path.read_text():
            readers.add(rel)
    assert readers <= {"app/routers/webhooks.py", "app/routers/intel.py", "app/services/forex_analysis.py"}, readers
    imps = _imports_of(ROOT / "app/services/forex_analysis.py")
    assert not (imps & {"requests", "httpx", "urllib", "socket", "subprocess", "os"}), imps
    assert {i for i in imps if i.startswith("app.") and i.count(".") == 2} <= {
        "app.models.trading", "app.services.market_time", "app.services.metal_analysis"}, imps
    for rel in ("app/services/forex_analysis.py", "app/services/metal_analysis.py"):
        tree = ast.parse((ROOT / rel).read_text())
        names = {n.id.lower() for n in ast.walk(tree) if isinstance(n, ast.Name)} | \
                {n.attr.lower() for n in ast.walk(tree) if isinstance(n, ast.Attribute)}
        for word in ("dxy", "oil", "macro", "relationship", "effect", "bias", "threshold", "gate", "lane", "verdict",
                     "council", "planner", "slot", "executor", "post", "put", "patch", "system", "popen", "run", "connect"):
            assert word not in names, (rel, word)
    from app.routers import intel, webhooks

    for fn in (webhooks.forex_telemetry, intel.forex_page):
        src = inspect.getsource(fn)
        for word in ("OrderSend", "Signal(", "dispatch", "execute", "Trade(", "MT5Account", "order_send", "build_plan"):
            assert word not in src, (fn.__name__, word)


def test_the_nav_the_changelog_and_the_version_carry_the_forex_page():
    from app.version import VERSION

    base = (ROOT / "app/templates/dash/_base.html").read_text()
    assert "('forex','/forex','💱','Forex Analysis')" in base
    log = (ROOT / "docs/CHANGELOG.md").read_text()
    assert "## 5.115" in log and "/webhooks/forex/telemetry" in log and "No schema change" in log.split("## 5.114")[0]
    # 5.115 was the newest release when this was written; the marker test ties VERSION to the
    # newest CHANGELOG heading, so here only "not older than 5.115" is a fact that survives a release
    assert tuple(int(x) for x in VERSION.split(".")) >= (5, 115)
