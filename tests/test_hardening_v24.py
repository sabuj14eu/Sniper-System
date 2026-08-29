"""v2.4 'Extend and harden' pass — P0 items.

P0.3 symbol-aware display precision (levels must never collapse),
P0.1 deterministic news→asset mapping with an auditable reason,
P0.2 no UI-side recalculation, 📌 SESSION CALL card (BIG RULE),
P0.4 DST-transition + holiday session tests.
"""
import time
from datetime import timedelta

H = {"X-Brain-Secret": "test-brain-secret"}


# ---------------------------------------------------------------- P0.3

def test_px_precision_never_collapses_levels():
    """Distinct tradable levels must never display as the same string.
    The old bug: magnitude rounding gave EURUSD 2 decimals, so 1.1043
    and 1.1028 both showed '1.10'."""
    from app.services.precision import px, px_round

    # EURUSD: 5 decimals — pipette levels stay distinct.
    a, b = px(1.1043, "EURUSD"), px(1.1028, "EURUSD")
    assert a == "1.10430" and b == "1.10280" and a != b
    assert round(1.1043, 2) == round(1.1028, 2)  # the collapse px prevents

    assert px(4328.68, "GOLD") == "4328.68"      # XAUUSD 2dp
    assert px(52.1234, "SILVER") == "52.123"     # XAGUSD 3dp
    assert px(155.402, "USDJPY") == "155.402"    # JPY 3dp
    assert px(23412.3, "US100") == "23412.3"     # index 1dp
    assert px(118234.4, "BTC") == "118234.4"
    # No thousands separators — must paste cleanly into an MT5 ticket.
    assert "," not in px(118234.4, "BTC")
    # Unknown symbol: magnitude fallback errs toward MORE digits.
    assert px(0.5512, "SOMEFX") == "0.55120"
    assert px(None, "GOLD") == "—"
    # px_round (writing layer) uses the same table — never coarser.
    assert px_round(1.10432, "EURUSD") == 1.10432
    assert px_round(4328.6789, "GOLD") == 4328.68


def test_session_center_levels_keep_fx_precision(client):
    """Session Command levels for an FX-priced market must not collapse
    high/low into the same number (presentation-only fix, raw untouched)."""
    from app.database import SessionLocal
    from app.routers.session_center import build_session_view

    now = int(time.time())
    candles, price = [], 1.1000
    for i in range(200):
        target = 1.1000 + (i % 20) * 0.0004   # 8-pip oscillation
        candles.append({"ts": now - (201 - i) * 900, "o": price,
                        "h": max(price, target) + 0.0002,
                        "l": min(price, target) - 0.0002,
                        "c": target, "v": 900})
        price = target
    assert client.post("/webhooks/brain/candles", headers=H,
                       json={"symbol": "FXTEST", "tf": "15m", "candles": candles}).status_code == 200

    db = SessionLocal()
    view = build_session_view(db, "FXTEST")
    db.close()
    lv = view["levels"]
    assert lv["recent_high"] != lv["recent_low"]      # would both be 1.10 pre-fix
    assert abs(lv["recent_high"] - lv["recent_low"]) >= 0.0004


# ---------------------------------------------------------------- P0.1

def test_news_mapping_deterministic():
    """Fixed rules, recorded reason, same input → same output forever."""
    from app.services.news_map import map_event

    syms, reason = map_event("USD", "Non-Farm Payrolls")
    assert set(syms) == {"GOLD", "SILVER", "US100", "US30", "EURUSD",
                         "USDJPY", "BTC", "ETH"}
    assert "currency USD" in reason
    assert map_event("USD", "Non-Farm Payrolls") == (syms, reason)  # deterministic

    syms, reason = map_event("EUR", "ECB Press Conference")
    assert syms == ["EURUSD"] and "currency EUR" in reason

    syms, reason = map_event("USD", "Crude Oil Inventories")
    assert "OIL" in syms and "'oil'" in reason.lower() or "oil" in reason

    syms, reason = map_event("PLN", "Local Holiday")
    assert syms == [] and "no rule matched" in reason


def test_news_ingest_derives_mapping_and_accepts_envelope(client):
    """Feed events without affected_symbols get deterministic mapping with
    a stored reason; feed-provided lists are marked 'from feed'; and the
    {"events": [...]} envelope is not silently dropped."""
    from app.database import SessionLocal
    from app.models.trading import EconomicEvent
    from app.models.user import utcnow

    t1 = (utcnow() + timedelta(hours=30)).isoformat()
    t2 = (utcnow() + timedelta(hours=31)).isoformat()
    t3 = (utcnow() + timedelta(hours=32)).isoformat()
    r = client.post("/webhooks/brain/news", headers=H, json={"events": [
        {"title": "ECB Rate Decision V24", "impact": "medium",
         "currency": "EUR", "event_time": t1},
        {"title": "Riksbank Minutes V24", "impact": "low",
         "currency": "SEK", "event_time": t2},
        {"title": "Feed-Mapped Event V24", "impact": "low", "currency": "USD",
         "affected_symbols": ["GOLD"], "event_time": t3},
    ]})
    assert r.status_code == 200 and r.json()["stored"] == 3

    db = SessionLocal()
    ecb = db.query(EconomicEvent).filter_by(title="ECB Rate Decision V24").first()
    assert ecb.affected_symbols == ["EURUSD"]
    assert "currency EUR" in ecb.mapping_note
    sek = db.query(EconomicEvent).filter_by(title="Riksbank Minutes V24").first()
    assert sek.affected_symbols == [] and "no rule matched" in sek.mapping_note
    feed = db.query(EconomicEvent).filter_by(title="Feed-Mapped Event V24").first()
    assert feed.affected_symbols == ["GOLD"] and feed.mapping_note == "from feed"
    db.close()


# ------------------------------------------------------- 📌 SESSION CALL

def test_session_call_card_big_rule(admin_client, client):
    """The card renders ONLY from the #1 READY plan (confirmed brain
    entry); with no READY plan the call is WAIT — never invented."""
    from app.database import SessionLocal
    from app.models.trading import MarketBias, Signal
    from app.models.user import utcnow
    from app.routers.planner import build_session_call

    # Unit: BIG RULE — empty ready list can never produce a CALL.
    call = build_session_call([{}] * 8, [], "LONDON")
    assert call["status"] == "WAIT" and call["scanned"] == 8

    # Page: seed a genuine READY plan on USDJPY (fresh candles, fresh
    # aligned bias, fresh approved brain signal with its own levels).
    now_i = int(time.time())
    candles, price = [], 155.0
    for i in range(200):
        target = 155.0 + i * 0.005
        candles.append({"ts": now_i - (201 - i) * 900, "o": price,
                        "h": max(price, target) + 0.02,
                        "l": min(price, target) - 0.02,
                        "c": target, "v": 800})
        price = target
    assert client.post("/webhooks/brain/candles", headers=H,
                       json={"symbol": "USDJPY", "tf": "15m", "candles": candles}).status_code == 200

    db = SessionLocal()
    bias = db.query(MarketBias).filter_by(symbol="USDJPY").first()
    if bias is None:
        bias = MarketBias(symbol="USDJPY")
        db.add(bias)
    bias.trend, bias.confidence, bias.updated_at = "bullish", 75, utcnow()
    if db.query(Signal).filter_by(signal_id="V24-CALL-1").first() is None:
        db.add(Signal(signal_id="V24-CALL-1", system="v18", symbol="USDJPY",
                      tf="15m", direction="BUY", entry=155.402, sl=155.102,
                      tp1=155.852, grade="A", status="approved",
                      raw_payload={"test": "v2.4"}))
    db.commit()
    db.close()

    page = admin_client.get("/planner")
    assert page.status_code == 200
    assert "SESSION CALL" in page.text
    if "best of" in page.text:  # READY path (market-clock permitting)
        assert "155.402" in page.text          # JPY 3dp, exact level
        assert "assets scanned" in page.text
        assert "you review, you place" in page.text
    else:  # honest WAIT path (e.g. weekend run) — never an invented entry
        assert "WAIT" in page.text and "never" in page.text

    # The same card rides on AI Trading Command.
    page = admin_client.get("/ai-trading")
    assert page.status_code == 200 and "SESSION CALL" in page.text

    # Cleanup: remove the seeded plan so later tests see the honest
    # empty state again (test isolation).
    db = SessionLocal()
    sig = db.query(Signal).filter_by(signal_id="V24-CALL-1").first()
    if sig is not None:
        db.delete(sig)
    db.commit()
    db.close()


# ------------------------------------------- v2.4.1 stale display gates

def test_stale_bias_never_renders_as_zone(admin_client, client):
    """FRESHNESS LAW on the display layer: a 16-day-old BULLISH bias must
    render as STALE on radar rows and the asset page — never as BUY ZONE,
    a score, or a trend badge."""
    from app.database import SessionLocal
    from app.models.trading import MarketBias
    from app.models.user import utcnow
    from app.routers.workspace import radar_rows

    db = SessionLocal()
    b = db.query(MarketBias).filter_by(symbol="STALEX").first()
    if b is None:
        b = MarketBias(symbol="STALEX")
        db.add(b)
    b.trend, b.confidence = "bullish", 81
    b.updated_at = utcnow() - timedelta(days=16)
    db.commit()

    rows = radar_rows(db, ["STALEX"])
    r = rows[0]
    assert r["zone"] == "STALE" and r["score"] is None and r["regime"] == "STALE"
    assert r["bias"] is None and r["stale_h"] > 300     # invalid, not neutral

    page = admin_client.get("/asset/STALEX")
    assert page.status_code == 200
    assert "Bias INVALID" in page.text and "STALE" in page.text
    # Strip the volatile clock first: `data-server-ms` is a 13-digit epoch
    # that contains "81" about one render in ten, which made this
    # assertion a coin-flip rather than a check on the bias score.
    from tests.conftest import page_content

    # v4.81 postscript to the comment above: the VERSION CHIP is the
    # other volatile "81" — the day the app version became 4.81 this
    # assertion failed on its own footer. Strip the version too; the
    # check is about the bias score, not about strings that happen to
    # contain the digits.
    from app.version import VERSION

    content = page_content(page.text).split("Recent")[0].replace(VERSION, "")
    assert "81" not in content  # score hidden

    db.delete(db.query(MarketBias).filter_by(symbol="STALEX").first())
    db.commit()
    db.close()


def test_news_mapping_backfill_idempotent(client):
    """Pre-v2.4 events stored with an empty affected_symbols list get the
    deterministic mapping at startup — 'Nothing scheduled' must never hide
    a real USD event from the GOLD page."""
    from app.database import SessionLocal
    from app.models.trading import EconomicEvent
    from app.models.user import utcnow
    from app.services.news_map import backfill_mappings

    db = SessionLocal()
    db.add(EconomicEvent(title="Legacy CPI V241", impact="high", currency="USD",
                         affected_symbols=[], mapping_note=None,
                         event_time=utcnow() + timedelta(hours=8)))
    db.commit()
    assert backfill_mappings(db) >= 1
    e = db.query(EconomicEvent).filter_by(title="Legacy CPI V241").first()
    assert "GOLD" in e.affected_symbols and e.mapping_note.startswith("backfilled:")
    assert backfill_mappings(db) == 0      # second run touches nothing
    db.delete(e)
    db.commit()
    db.close()


# ---------------------------------------------------------------- P0.4

def test_exchange_clock_dst_transition_weekend():
    """UK DST starts Sun 2026-03-29: Friday before, London opens 08:00 UTC;
    Monday after, 07:00 UTC. The clock must follow the wall clock."""
    from datetime import datetime, timezone as tz

    from app.services.exchange_clock import market_state

    lon = ("LONDON", "Europe/London", (8, 0), (16, 30))
    fri = datetime(2026, 3, 27, 7, 30, tzinfo=tz.utc)   # GMT: pre-open
    mon = datetime(2026, 3, 30, 7, 30, tzinfo=tz.utc)   # BST: already open
    f = market_state(*lon, fri)
    assert f["state"] == "PRE-OPEN" and 25 <= f["next_open_min"] <= 35
    assert market_state(*lon, mon)["state"] == "ACTIVE"
    # Transition Sunday itself is CLOSED (weekend), never PRE-OPEN.
    sun = datetime(2026, 3, 29, 7, 30, tzinfo=tz.utc)
    assert market_state(*lon, sun)["state"] == "CLOSED"
    # Tokyo has no DST: 00:30 UTC (09:30 JST) is ACTIVE all year.
    tko = ("TOKYO", "Asia/Tokyo", (9, 0), (15, 0))
    assert market_state(*tko, datetime(2026, 1, 14, 0, 30, tzinfo=tz.utc))["state"] == "ACTIVE"
    assert market_state(*tko, datetime(2026, 8, 12, 0, 30, tzinfo=tz.utc))["state"] == "ACTIVE"


def test_holiday_note_is_not_stale_closed(client):
    """A holiday event marks thin liquidity on an OPEN market — a note,
    not a fake CLOSED state and not stale data."""
    from datetime import datetime, timezone as tz

    from app.database import SessionLocal
    from app.models.trading import EconomicEvent
    from app.services.exchange_clock import exchange_states

    probe = datetime(2026, 8, 12, 15, 0, tzinfo=tz.utc)  # Wed: NY cash ACTIVE
    db = SessionLocal()
    ev = EconomicEvent(title="USD Bank Holiday Watch V24", impact="holiday",
                       currency="USD", affected_symbols=[],
                       event_time=probe.replace(hour=12))
    db.add(ev)
    db.commit()
    states = exchange_states(db, probe)
    ny = next(s for s in states if s["name"] == "NEW YORK")
    assert ny["state"] == "ACTIVE"                        # open, not faked closed
    assert "holiday" in ny.get("holiday_note", "")        # but honestly flagged
    db.delete(ev)
    db.commit()
    db.close()


def test_news_symbols_canonicalized(client):
    """v2.7.1: feed-provided affected_symbols arrive as raw broker names
    (XAUUSD, BTCUSD, USTEC) — they must store canonically, or the planner
    news gate would miss a HIGH event for the very symbol it affects."""
    from app.database import SessionLocal
    from app.models.trading import EconomicEvent
    from app.models.user import utcnow
    from app.services.news_map import backfill_mappings

    t = (utcnow() + timedelta(hours=40)).isoformat()
    r = client.post("/webhooks/brain/news", headers=H, json={"events": [
        {"title": "Core CPI Canonical V271", "impact": "high", "currency": "USD",
         "affected_symbols": ["XAUUSD", "XAGUSD", "USTEC", "BTCUSD", "USDJPY"],
         "event_time": t}]})
    assert r.status_code == 200 and r.json()["stored"] == 1

    db = SessionLocal()
    e = db.query(EconomicEvent).filter_by(title="Core CPI Canonical V271").first()
    assert e.affected_symbols == ["GOLD", "SILVER", "US100", "BTC", "USDJPY"]

    # Backfill normalizes rows stored BEFORE this fix (raw names in prod).
    legacy = EconomicEvent(title="Legacy Raw Names V271", impact="high",
                           currency="USD", affected_symbols=["BTCUSD", "XAUUSD"],
                           mapping_note="from feed",
                           event_time=utcnow() + timedelta(hours=41))
    db.add(legacy)
    db.commit()
    assert backfill_mappings(db) >= 1
    db.expire_all()
    legacy = db.query(EconomicEvent).filter_by(title="Legacy Raw Names V271").first()
    assert legacy.affected_symbols == ["BTC", "GOLD"]
    assert "canonicalized" in legacy.mapping_note
    assert backfill_mappings(db) == 0          # idempotent after repair
    for title in ("Core CPI Canonical V271", "Legacy Raw Names V271"):
        row = db.query(EconomicEvent).filter_by(title=title).first()
        db.delete(row)
    db.commit()
    db.close()


def test_rescheduled_event_never_stores_twin(client):
    """v2.8.2: the feed nudging an event by minutes between fetches must
    UPDATE the stored time, not create a duplicate row; the startup sweep
    removes twins already stored. USOIL aliases to OIL."""
    from app.database import SessionLocal
    from app.models.trading import EconomicEvent
    from app.models.user import utcnow
    from app.routers.webhooks import canonical_symbol
    from app.services.news_map import backfill_mappings

    assert canonical_symbol("USOIL") == "OIL"

    base = utcnow() + timedelta(hours=50)
    for minute_shift in (0, 1):     # 09:33 then 09:34 — same auction
        r = client.post("/webhooks/brain/news", headers=H, json=[{
            "title": "Bond Auction Twin V282", "impact": "low", "currency": "EUR",
            "event_time": (base + timedelta(minutes=minute_shift)).isoformat()}])
        assert r.status_code == 200
    db = SessionLocal()
    rows = db.query(EconomicEvent).filter_by(title="Bond Auction Twin V282").all()
    assert len(rows) == 1                            # updated, not twinned
    assert abs((rows[0].event_time - (base + timedelta(minutes=1))
                .replace(tzinfo=None)).total_seconds()) < 61

    # Legacy twins (stored pre-fix) are swept at startup, newest kept.
    db.add(EconomicEvent(title="Bond Auction Twin V282", impact="low",
                         currency="EUR", affected_symbols=["EURUSD"],
                         mapping_note="from feed",
                         event_time=base - timedelta(minutes=2)))
    db.commit()
    assert backfill_mappings(db) >= 1
    rows = db.query(EconomicEvent).filter_by(title="Bond Auction Twin V282").all()
    assert len(rows) == 1
    db.delete(rows[0])
    db.commit()
    db.close()


def test_bias_as_of_drives_staleness(client):
    """v2.9.2 relay: the bias push re-posts old decisions with the true
    decision timestamp in as_of — staleness must derive from as_of, never
    from post time, or a 5-day-old bias would dress as fresh."""
    from datetime import timedelta as _tdx

    from app.database import SessionLocal
    from app.models.trading import MarketBias
    from app.models.user import utcnow
    from app.services.scanner import bias_freshness

    old = (utcnow() - _tdx(days=5)).isoformat()
    r = client.post("/webhooks/brain/bias", headers=H, json=[
        {"symbol": "ASOFX", "trend": "bullish", "confidence": 70, "as_of": old},
        {"symbol": "ASOFY", "trend": "bearish", "confidence": 60},   # no as_of
    ])
    assert r.status_code == 200

    db = SessionLocal()
    stale_b = db.query(MarketBias).filter_by(symbol="ASOFX").first()
    fresh_b = db.query(MarketBias).filter_by(symbol="ASOFY").first()
    valid, stale_h = bias_freshness(stale_b, "ASOFX")
    # v4.86: the market clock freezes over the weekend (v4.82), so a
    # wall-clock "5 days" reads fewer market-hours on Sat/Sun (as low as
    # ~72h late Sunday). INVALID + multi-day is the law under test.
    assert valid is None and stale_h and stale_h > 48     # 5d old = INVALID
    valid, stale_h = bias_freshness(fresh_b, "ASOFY")
    assert valid is not None and stale_h is None          # post-time fallback
    db.delete(stale_b)
    db.delete(fresh_b)
    db.commit()
    db.close()


def test_news_actual_updates_after_release(client):
    """v2.9 relay confirmation: a pre-release row must not block the
    actual — the post-release re-post updates it in place (no twin)."""
    from app.database import SessionLocal
    from app.models.trading import EconomicEvent
    from app.models.user import utcnow

    ev_iso = (utcnow() + timedelta(hours=60)).isoformat()
    pre = {"title": "Actual Flow V292", "impact": "high", "currency": "USD",
           "affected_symbols": ["GOLD"], "expected": "0.2%",
           "previous": "0.3%", "event_time": ev_iso}
    assert client.post("/webhooks/brain/news", headers=H,
                       json=[pre]).status_code == 200
    post = dict(pre, actual="0.5%")
    assert client.post("/webhooks/brain/news", headers=H,
                       json=[post]).status_code == 200

    db = SessionLocal()
    rows = db.query(EconomicEvent).filter_by(title="Actual Flow V292").all()
    assert len(rows) == 1                      # updated in place, no twin
    assert rows[0].actual == "0.5%" and rows[0].expected == "0.2%"
    db.delete(rows[0])
    db.commit()
    db.close()
