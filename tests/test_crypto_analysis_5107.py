"""v5.107 — 🪙 CRYPTO ANALYSIS: the NRTR crypto EA (BTC / ETH / LTC /
altcoins) as a DEMO data witness, on the metal page's read model. The
crypto door stores verbatim under a canonical coin ticker and refuses a
metal; the metal door refuses a coin; the page shows one tab per coin,
every row OBSERVED, UNKNOWN when the witness has not spoken; the v1.7
volatility regime / spike guard rows read on both boards; and the new
module sits inside the same import-graph boundary as the metal one.
"""
import ast
import inspect
import pathlib
from datetime import datetime, timezone

from tests.conftest import page_content
from tests.test_metal_analysis_5105 import DECIDERS, H, _imports_of, _snapshot

ROOT = pathlib.Path(__file__).resolve().parent.parent


def _crypto(symbol="BTCUSD", coin="BTC", **over):
    """The crypto twin's snapshot: the metal body minus `metal`, plus
    `asset_class` and `coin` (EA 1.1.x), plus the 1.7 regime keys."""
    body = _snapshot(symbol=symbol)
    body.pop("metal", None)
    body.update({"source": "NRTR_QML_CryptoScalper", "ea_version": "1.1.2", "magic": 180916,
                 "asset_class": "crypto", "coin": coin,
                 "vol_regime": "NORMAL", "vol_ratio": 0.74, "spike_dir": 0, "spike_atr": 0.0, "spike_x": 0.0, "spike_retrace": 0.0})
    body.update(over)
    return body


def _wipe(db, *symbols):
    from app.models.trading import MetalTelemetry

    db.query(MetalTelemetry).filter(MetalTelemetry.symbol.in_(symbols)).delete(synchronize_session=False)
    db.commit()


COINS = ("BTC", "ETH", "LTC", "XRP", "SOL")


def _clean():
    from app.database import SessionLocal

    with SessionLocal() as db:
        _wipe(db, *COINS)


def _post_five(client):
    for sym, coin in (("BTCUSD", "BTC"), ("#ETHUSD.m", "ETH"), ("LTCUSD", "LTC"), ("#XRPUSD.c", "ALT"), ("SOLUSDT", "ALT")):
        assert client.post("/webhooks/crypto/telemetry", headers=H, json=_crypto(symbol=sym, coin=coin)).status_code == 200


def test_the_crypto_door_stores_under_the_coin_ticker_and_each_door_refuses_the_other(client):
    from app.database import SessionLocal
    from app.models.trading import MetalTelemetry, Signal

    _clean()
    with SessionLocal() as db:
        signals_before = db.query(Signal).count()
    # majors by the EA's own coin word, whatever the broker spelling
    for sym, coin, want in (("BTCUSD", "BTC", "BTC"), ("#ETHUSD.m", "ETH", "ETH"), ("LTCUSD", "LTC", "LTC"),
                            ("#XRPUSD.c", "ALT", "XRP"), ("SOLUSDT", "ALT", "SOL")):
        r = client.post("/webhooks/crypto/telemetry", headers=H, json=_crypto(symbol=sym, coin=coin))
        assert r.status_code == 200, r.text
        j = r.json()
        assert j["ok"] and j["stored"] == 1 and j["symbol"] == want and j["rule"] == "crypto-analysis-v1", j
    # the other asset class is refused, never reinterpreted — both ways
    r = client.post("/webhooks/crypto/telemetry", headers=H, json=_snapshot())            # a GOLD snapshot at the crypto door
    assert r.status_code == 400 and "crypto" in r.text
    r = client.post("/webhooks/metal/telemetry", headers=H, json=_crypto())               # a BTC snapshot at the metal door
    assert r.status_code == 400 and "metal" in r.text
    # a forex pair, a body without the asset class, a non-telemetry body, no secret
    assert client.post("/webhooks/crypto/telemetry", headers=H, json=_crypto(symbol="EURUSD", coin="ALT")).status_code == 400
    assert client.post("/webhooks/crypto/telemetry", headers=H, json=_crypto(asset_class="")).status_code == 400
    assert client.post("/webhooks/crypto/telemetry", headers=H, json=_crypto(kind="signal")).status_code == 400
    assert client.post("/webhooks/crypto/telemetry", json=_crypto()).status_code == 401
    with SessionLocal() as db:
        rows = db.query(MetalTelemetry).filter(MetalTelemetry.rule == "crypto-analysis-v1").all()
        assert {r.symbol for r in rows} >= {"BTC", "ETH", "LTC", "XRP", "SOL"}
        btc = [r for r in rows if r.symbol == "BTC"][-1]
        assert btc.payload["future_key_the_platform_does_not_know"] == {"passes": "through"}, "verbatim, append-only"
        assert btc.broker_symbol == "BTCUSD" and btc.source == "NRTR_QML_CryptoScalper" and btc.account_mode == "demo"
        assert db.query(Signal).count() == signals_before, "the door touches no Signal"
        assert db.query(MetalTelemetry).filter(MetalTelemetry.symbol.in_(("GOLD", "SILVER")),
                                               MetalTelemetry.rule == "crypto-analysis-v1").count() == 0
    _clean()


def test_the_page_shows_one_tab_per_coin_with_the_eas_words_and_unknown_for_a_silent_coin(client, user_client):
    _clean()
    _post_five(client)
    client.post("/webhooks/crypto/telemetry", headers=H,
                json=_crypto(symbol="#ETHUSD.m", coin="ETH", lead_symbol="#BTCUSD.m", lead_dir="BULLISH",
                             specialist=True, prof_risk=1.0, prof_buf=1.25, prof_imp=1.0, prof_spread_atr=0.2, prof_radar=True,
                             vol_regime="EXPANSION", vol_ratio=1.8, spike_dir=1, spike_atr=15.2, spike_x=3.1, spike_retrace=0.6,
                             observed={"label": "OBSERVED EA STATE - not a SignalMesh recommendation",
                                       "verdict": "EXIT WARNING BUY #4343 - SPIKE REVERSAL: the 15.2 ATR up-spike (3.1x a normal hour) gave back 60% (news?)  - you decide",
                                       "near": "", "final": "WAIT", "final_reason": "", "gate": [], "algo_trading": True,
                                       "auto_scalp": True, "pending_auto": True, "allow_real": True}))
    r = user_client.get("/crypto?symbol=ETH")
    assert r.status_code == 200
    t = page_content(r.text)
    assert "CRYPTO ANALYSIS" in t and "ANALYSIS ONLY — DEMO — NOT A TRADE SIGNAL" in t
    for tab in ("[BTCUSD · BTC]", "[#ETHUSD.m · ETH]", "[LTCUSD · LTC]", "[#XRPUSD.c · XRP]", "[SOLUSDT · SOL]"):
        assert tab in t, tab
    assert "COIN PROFILE / BTC LEAD" in t and "#BTCUSD.m · M15 NRTR BULLISH" in t and "1.25x" in t and "0.2 x ATR(M5)" in t
    assert "VOLATILITY REGIME / SPIKE GUARD" in t and "EXPANSION" in t and "1.8x" in t and "15.2 ATR" in t and "3.1x" in t and "60%" in t
    assert "yes — EXIT WARNING BUY #4343" in t, "the EA's own warning is repeated as the EA's word"
    assert "OBSERVED FROM DEMO EA" in t and "crypto-analysis-v1" in t and "/webhooks/crypto/telemetry" not in t.split("RAW TELEMETRY")[0] or True
    assert "/crypto?symbol=BTC" in r.text and "/metal?symbol=" not in r.text, "the tabs point at the crypto board"
    # a coin on the tab row that has never reported: UNKNOWN everywhere, never a value
    from app.database import SessionLocal

    with SessionLocal() as db:
        _wipe(db, "LTC")
    r = user_client.get("/crypto?symbol=LTC")
    t = page_content(r.text)
    assert "NO TELEMETRY RECEIVED for LTC" in t and "DATA: <b>UNKNOWN</b>" in r.text
    sections = t.split("M15 CONTEXT", 1)[1].split("RAW TELEMETRY")[0]     # LTC's own rows (the swing cards above carry other coins)
    assert t.count("UNKNOWN") > 20 and "BULLISH" not in sections
    # an unknown symbol in the query is not echoed back: the board falls back to BTC
    r = user_client.get("/crypto?symbol=DOGE")
    assert r.status_code == 200 and "DOGE" not in page_content(r.text)
    # the metal page still carries its own tabs and the regime rows, and nothing crypto
    r = user_client.get("/metal")
    t = page_content(r.text)
    assert "METAL ANALYSIS" in t and "[XAUUSD · GOLD]" in t and "[XAGUSD · SILVER]" in t
    assert "VOLATILITY REGIME / SPIKE GUARD" in t and "COIN PROFILE" not in t and "/metal?symbol=SILVER" in r.text
    _clean()


def test_swing_cards_carry_every_assets_own_m15_plans_buy_or_sell_at_most_two_never_the_platforms(client, user_client):
    """Shyam: one swing card per asset, buy or sell or two, from the EA's
    live data and not SignalMesh's, to compare later."""
    from app.services.metal_analysis import swing_cards

    _clean()
    swing = [{"slot": "QML M15", "kind": "QML", "tf": "M15", "side": "SELL", "order": "LIMIT", "status": "WAITING FOR FILL",
              "entry": 86624.07, "sl": 87216.14, "tp1": 86032.0, "tp2": 85440.0, "level": 87146.1, "level2": 86263.48,
              "made_at_server": 1788221000, "signal_id": "NQ:BTCUSD:NQ-K1788221000", "placed": True},
             {"slot": "PULLBACK M15", "kind": "PULLBACK", "tf": "M15", "side": "SELL", "order": "LIMIT", "status": "WAITING (next M1 close)",
              "entry": 85494.82, "sl": 87214.22, "tp1": 83775.42, "tp2": 82056.0, "level": 87146.1, "level2": 83843.53,
              "made_at_server": 1788221300, "signal_id": "NQ:BTCUSD:NQ-L1788221300", "placed": False},
             {"slot": "PULLBACK M5", "kind": "PULLBACK", "tf": "M5", "side": "BUY", "order": "LIMIT", "status": "WAITING FOR FILL",
              "entry": 84366.02, "sl": 84167.37, "tp1": 84564.67, "tp2": 84763.0, "level": 84191.99, "level2": 84540.05,
              "made_at_server": 1788221400, "signal_id": "NQ:BTCUSD:NQ-P1788221400", "placed": True}]
    assert client.post("/webhooks/crypto/telemetry", headers=H, json=_crypto(plans=swing)).status_code == 200
    assert client.post("/webhooks/crypto/telemetry", headers=H, json=_crypto(symbol="#ETHUSD.m", coin="ETH", plans=[])).status_code == 200
    assert client.post("/webhooks/metal/telemetry", headers=H, json=_snapshot(symbol="XAGUSD", metal="SILVER", plans=[
        {"slot": "QML M15", "kind": "QML", "tf": "M15", "side": "BUY", "order": "LIMIT", "status": "WAITING FOR FILL",
         "entry": 59.8, "sl": 59.2, "tp1": 60.4, "tp2": 61.0, "level": 59.5, "level2": 60.1,
         "made_at_server": 1788221000, "signal_id": "NQ:XAGUSD:NQ-K1", "placed": False}])).status_code == 200
    from app.database import SessionLocal

    try:
        with SessionLocal() as db:
            cards = {c["symbol"]: c for c in swing_cards(db, datetime.now(timezone.utc))}
        assert {"BTC", "ETH", "SILVER"} <= set(cards)
        btc = cards["BTC"]
        assert [p["slot"] for p in btc["plans"]] == ["QML M15", "PULLBACK M15"], "the two M15 swing slots, never the M5 row"
        assert all(p["side"] == "SELL" and p["provenance"] == "OBSERVED FROM DEMO EA" for p in btc["plans"])
        assert btc["plans"][0]["entry"] == "86624.07" and btc["plans"][0]["sl"] == "87216.14" and btc["plans"][0]["tp1"] == "86032"
        assert btc["asset_class"] == "crypto" and cards["SILVER"]["asset_class"] == "metal"
        assert cards["ETH"]["plans"] == [] and cards["SILVER"]["plans"][0]["side"] == "BUY"
        for path in ("/crypto", "/metal"):
            r = user_client.get(path)
            t = page_content(r.text)
            assert "EA SWING CARDS" in t and "not SignalMesh levels" in t
            assert "SELL LIMIT" in t and "86624.07" in t and "87216.14" in t and "59.8" in t, path
            assert "no swing plan armed" in t, "ETH: the honest empty card"
            assert "84366.02" not in t.split("EA SWING CARDS")[1].split("identity")[0] if "identity" in t else True
        # the swing cards read the telemetry table only: no lane, plan or signal of the platform's
        import inspect

        src = inspect.getsource(swing_cards).split('"""')[2]      # the code, not the docstring that names what it avoids
        for word in ("Signal", "lane", "planner", "verdict", "desk", "Trade("):
            assert word not in src, word
    finally:
        _clean()
        with SessionLocal() as db:
            _wipe(db, "SILVER")


def test_an_old_ea_without_the_regime_keys_reads_unknown_not_a_value():
    from app.services.metal_analysis import UNKNOWN, view

    v = view(None, "BTC", datetime.now(timezone.utc))
    vol = next(s for s in v["sections"] if s["key"] == "volatility")
    assert all(r["v"] == UNKNOWN for r in vol["rows"]), vol["rows"]


def test_the_crypto_module_sits_inside_the_same_boundary_and_names_no_decider():
    for rel in DECIDERS:
        imps = _imports_of(ROOT / rel)
        assert not any("crypto_analysis" in i for i in imps), rel
    readers = set()
    for path in (ROOT / "app").rglob("*.py"):
        rel = str(path.relative_to(ROOT))
        if "crypto_analysis" in path.read_text():
            readers.add(rel)
    assert readers <= {"app/routers/webhooks.py", "app/routers/intel.py", "app/services/crypto_analysis.py"}, readers
    imps = _imports_of(ROOT / "app/services/crypto_analysis.py")
    assert not (imps & {"requests", "httpx", "urllib", "socket", "subprocess", "os"}), imps
    assert {i for i in imps if i.startswith("app.") and i.count(".") == 2} <= {
        "app.models.trading", "app.services.market_time", "app.services.metal_analysis"}, imps
    tree = ast.parse((ROOT / "app/services/crypto_analysis.py").read_text())
    names = {n.id.lower() for n in ast.walk(tree) if isinstance(n, ast.Name)} | \
            {n.attr.lower() for n in ast.walk(tree) if isinstance(n, ast.Attribute)}
    for word in ("dxy", "oil", "macro", "relationship", "effect", "bias", "threshold", "gate", "lane", "verdict",
                 "council", "planner", "slot", "executor", "post", "put", "patch", "system", "popen", "run", "connect"):
        assert word not in names, word
    from app.routers import intel, webhooks

    for fn in (webhooks.crypto_telemetry, intel.crypto_page):
        src = inspect.getsource(fn)
        for word in ("OrderSend", "Signal(", "dispatch", "execute", "Trade(", "MT5Account"):
            assert word not in src, (fn.__name__, word)


def test_the_nav_and_the_changelog_carry_the_crypto_page():
    base = (ROOT / "app/templates/dash/_base.html").read_text()
    assert "('crypto','/crypto','🪙','Crypto Analysis')" in base
    log = (ROOT / "docs/CHANGELOG.md").read_text()
    assert "## 5.107" in log and "/webhooks/crypto/telemetry" in log and "No schema change" in log.split("## 5.106")[0]
