"""v4.38 Trend context — EMA200 + MTF trend, measurement only.

Proofs, in the order the risks were named:
- under 200 closed bars NOTHING is computed (the bot box catch: an
  EMA200 from 100 bars is a different number wearing the same label);
- a forming bar can never shift the EMA (repaint firewall, again);
- a stale feed keeps its numbers but LOSES its label (Freshness Law:
  a stale slope must never be consumed as a live trend);
- the module writes nothing and no engine imports it (context can
  never quietly become a gate);
- the desk strip renders in every state — OK, UNKNOWN, FAULT — because
  a block that vanishes reads as "nothing to report" when it means
  "I broke" (the v4.33/v4.34 lesson, asserted once more on purpose).
"""
import time
from pathlib import Path

H = {"X-Brain-Secret": "test-brain-secret"}
APP = Path(__file__).resolve().parents[1] / "app"


def _seed(client, symbol, tf, bars, base=100.0, drift=0.001, stale_days=0):
    """Post `bars` CLOSED candles via the same webhook the reporter uses.
    drift>0 rises, <0 falls, 0 is flat."""
    step = {"15m": 900, "1h": 3600, "4h": 14400, "1d": 86400}[tf]
    end = int(time.time()) - stale_days * 86400
    candles, price = [], base
    for i in range(bars):
        nxt = base * (1 + drift) ** (i + 1) if drift else base
        candles.append({"ts": end - (bars + 1 - i) * step, "o": price,
                        "h": max(price, nxt) * 1.0005,
                        "l": min(price, nxt) * 0.9995, "c": nxt, "v": 100})
        price = nxt
    for j in range(0, len(candles), 450):
        assert client.post("/webhooks/brain/candles", headers=H,
                           json={"symbol": symbol, "tf": tf,
                                 "candles": candles[j:j + 450]}).status_code == 200


def test_insufficient_history_is_unknown_and_computes_nothing(client):
    """120 bars < 200: state UNKNOWN with the exact n/200 arithmetic, and
    no value sneaks out for a consumer to mistake for an EMA200."""
    from app.database import SessionLocal
    from app.services.trend_context import ema200_context

    _seed(client, "TCYOUNG", "1h", 120)
    db = SessionLocal()
    try:
        ctx = ema200_context(db, "TCYOUNG", "1h")
    finally:
        db.close()
    assert ctx["state"] == "UNKNOWN"
    assert "insufficient history (120/200 bars)" in ctx["reason"]
    assert ctx["ema200"] is None and ctx["dist_pct"] is None
    assert ctx["slope"] == "unknown" and ctx["label"] == "UNKNOWN"


def test_rising_trend_reads_up_and_falling_reads_down(client):
    from app.database import SessionLocal
    from app.services.trend_context import ema200_context

    _seed(client, "TCUP", "1h", 620, drift=0.001)
    _seed(client, "TCDOWN", "1h", 620, drift=-0.001)
    db = SessionLocal()
    try:
        up = ema200_context(db, "TCUP", "1h")
        down = ema200_context(db, "TCDOWN", "1h")
    finally:
        db.close()
    assert up["state"] == "OK" and up["bars"] >= 200
    assert up["slope"] == "rising" and up["dist_pct"] > 0 and up["label"] == "UP"
    assert down["slope"] == "falling" and down["dist_pct"] < 0
    assert down["label"] == "DOWN"


def test_flat_series_reads_flat_never_a_direction(client):
    from app.database import SessionLocal
    from app.services.trend_context import ema200_context

    _seed(client, "TCFLAT", "1h", 300, drift=0)
    db = SessionLocal()
    try:
        ctx = ema200_context(db, "TCFLAT", "1h")
    finally:
        db.close()
    assert ctx["state"] == "OK" and ctx["slope"] == "flat"
    assert ctx["label"] in ("MIXED", "UNKNOWN")  # flat is never UP or DOWN


def test_stale_feed_keeps_numbers_but_loses_the_label(client):
    """Freshness Law: numbers with their age, label withheld."""
    from app.database import SessionLocal
    from app.services.trend_context import ema200_context

    _seed(client, "TCSTALE", "1h", 300, drift=0.001, stale_days=10)
    db = SessionLocal()
    try:
        ctx = ema200_context(db, "TCSTALE", "1h")
    finally:
        db.close()
    assert ctx["state"] == "STALE" and ctx["ema200"] is not None
    assert ctx["label"] == "UNKNOWN"
    assert "not now" in ctx["reason"]


def test_forming_bar_never_shifts_the_ema(client):
    """Exactly 200 closed bars + one forming bar planted straight into the
    table (the webhook would refuse it): the count stays 200 and the price
    read is the last CLOSED close, not the forming one."""
    from app.database import SessionLocal
    from app.models.trading import Candle
    from app.services.trend_context import ema200_context

    _seed(client, "TCFORM", "1h", 200, drift=0.001)
    db = SessionLocal()
    try:
        last_closed = (db.query(Candle)
                       .filter(Candle.symbol == "TCFORM", Candle.tf == "1h")
                       .order_by(Candle.ts.desc()).first())
        from datetime import datetime, timezone
        db.add(Candle(symbol="TCFORM", tf="1h",
                      ts=datetime.now(timezone.utc), open=999.0, high=999.0,
                      low=999.0, close=999.0, volume=1))
        db.commit()
        ctx = ema200_context(db, "TCFORM", "1h")
    finally:
        db.close()
    assert ctx["bars"] == 200
    assert abs(ctx["price"] - float(last_closed.close)) < 1e-9
    assert ctx["price"] != 999.0


def test_no_write_path_in_the_module():
    """Structural: the context reader SELECTs and returns dicts. Any write
    verb appearing here is a repaint/journal hazard, whatever the intent."""
    src = (APP / "services" / "trend_context.py").read_text()
    for forbidden in (".add(", ".commit(", ".delete(", ".bulk_",
                      ".merge(", "flush("):
        assert forbidden not in src, f"write path {forbidden!r} in trend_context"


def test_no_engine_may_import_context():
    """Context can never quietly become a gate: nothing under
    app/services or app/models imports trend_context — routers (display)
    are the only consumers.

    v5.25: checks IMPORTS with `ast`, not the word. The legend registry
    (services/legend.py) NAMES the module in a display string — the
    source column of the specimen sheet — without importing it, and a
    word-grep called that an engine import. The property protected is
    unchanged: no import, anywhere engine-side."""
    import ast

    importers = []
    for folder in ("services", "models"):
        for py in (APP / folder).glob("*.py"):
            if py.name == "trend_context.py":
                continue
            tree = ast.parse(py.read_text())
            for node in ast.walk(tree):
                if isinstance(node, ast.ImportFrom) and node.module and "trend_context" in node.module:
                    importers.append(f"{folder}/{py.name}")
                elif isinstance(node, ast.Import) and any("trend_context" in a.name for a in node.names):
                    importers.append(f"{folder}/{py.name}")
    assert not importers, f"engine-side import of trend_context: {importers}"


def test_desk_strip_renders_in_every_state(client, user_client):
    """OK, UNKNOWN (young feed), and FAULT (broken read model) all render
    with their reason. The strip must exist even for a symbol with zero
    candles — 'insufficient history' IS the finding."""
    page = user_client.get("/desk/context").text
    assert "Trend context" in page
    assert "CONTEXT ONLY" in page and "never a gate" in page
    assert "trend-ctx-v1" in page

    import app.services.trend_context as tc

    def boom(db, symbol):                        # noqa: ARG001
        raise RuntimeError("context table on fire")
    original = tc.mtf_context
    tc.mtf_context = boom
    try:
        page = user_client.get("/desk/context").text
        assert "FAULT" in page and "could not read trend context" in page
        assert "context table on fire" in page
    finally:
        tc.mtf_context = original
    # And back to life after the fault — no sticky state.
    assert "could not read trend context" not in user_client.get("/desk/context").text


def test_desk_shows_unknown_for_young_feed(client, user_client):
    """A tracked symbol with under-200 history shows the n/200 arithmetic
    on the page, never a computed EMA wearing the label. (Own symbol on
    purpose — mutating GOLD's history would leak into other tests.)"""
    _seed(client, "TCPAGE", "1h", 60, base=4000.0)
    page = user_client.get("/desk/context?symbol=TCPAGE").text
    assert "insufficient history (60/200 bars)" in page
