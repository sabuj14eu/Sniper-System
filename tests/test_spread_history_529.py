"""v5.29 — A5: regular and after-hours spreads SIDE BY SIDE.

v5.09 labelled the one stored spread with its tier and said the rest
needed a schema. `spread_samples` is that schema: append-only, one row
per (symbol, spread_at), tier/session stamped AT THE SAMPLE MOMENT.
These tests prove: the bias ingest appends a sample and dedupes a
re-post; a single stock buckets by New York tier and everything else by
session; the desk renders MEASURED and NO_HISTORY; the newest-sample
chip now carries its tier (built in v5.09, never rendered until now).
"""
from datetime import datetime, timedelta, timezone

H = {"X-Brain-Secret": "test-brain-secret"}


def _post(client, symbol, spread, at, points=None):
    r = client.post("/webhooks/brain/bias", headers=H, json=[{
        "symbol": symbol, "spread": spread, "spread_points": points,
        "spread_source": "mt5_tick_sampler", "spread_at": at.isoformat()}])
    assert r.status_code == 200, r.text
    return r.json()


def test_ingest_appends_samples_and_a_repost_is_one_row(client):
    from app.database import SessionLocal
    from app.models.trading import SpreadSample

    t0 = datetime(2026, 9, 2, 15, 0, tzinfo=timezone.utc)      # NY regular
    _post(client, "SPHUSD", 0.21, t0, 21)
    _post(client, "SPHUSD", 0.21, t0, 21)                       # re-post
    _post(client, "SPHUSD", 0.25, t0 + timedelta(minutes=10), 25)
    db = SessionLocal()
    try:
        rows = db.query(SpreadSample).filter_by(symbol="SPHUSD").order_by(SpreadSample.spread_at).all()
    finally:
        db.close()
    assert [r.spread for r in rows] == [0.21, 0.25]
    assert rows[0].session == "NEW YORK" and rows[0].tier == "NOT_APPLICABLE"


def test_a_single_stock_buckets_by_tier_at_the_sample_moment(client):
    """NVDA: 15:00 UTC on a Wednesday in September is 11:00 New York
    (REGULAR); 22:00 UTC is 18:00 New York (AFTER_MARKET); 03:00 UTC
    is OVERNIGHT. Each bucket its own measurement."""
    from app.database import SessionLocal
    from app.services.spread_history import MEASURED, spread_history

    wed = datetime(2026, 9, 2, tzinfo=timezone.utc)
    for h, sp in ((15, 0.02), (16, 0.03), (22, 0.05), (3, 0.09)):
        _post(client, "NVDA", sp, wed.replace(hour=h))
    db = SessionLocal()
    try:
        h = spread_history(db, "NVDA", now=wed + timedelta(days=1))
    finally:
        db.close()
    assert h["state"] == MEASURED and h["by"] == "tier" and h["n"] == 4
    by = {b["bucket"]: b for b in h["buckets"]}
    assert by["REGULAR"]["n"] == 2 and by["REGULAR"]["median"] == 0.025
    assert by["AFTER_MARKET"]["n"] == 1 and by["AFTER_MARKET"]["median"] == 0.05
    assert by["OVERNIGHT"]["n"] == 1 and by["OVERNIGHT"]["median"] == 0.09
    assert [b["bucket"] for b in h["buckets"]] == ["REGULAR", "AFTER_MARKET", "OVERNIGHT"]
    assert "never averaged" in h["note"]


def test_everything_else_buckets_by_session_and_the_window_is_honoured(client):
    from app.database import SessionLocal
    from app.services.spread_history import NO_HISTORY, spread_history

    wed = datetime(2026, 9, 2, tzinfo=timezone.utc)
    _post(client, "SPHGOLD", 0.30, wed.replace(hour=3))        # ASIA
    _post(client, "SPHGOLD", 0.20, wed.replace(hour=9))        # LONDON
    _post(client, "SPHGOLD", 0.22, wed.replace(hour=15))       # NEW YORK
    db = SessionLocal()
    try:
        h = spread_history(db, "SPHGOLD", now=wed + timedelta(days=1))
        assert h["by"] == "session"
        assert [b["bucket"] for b in h["buckets"]] == ["ASIA", "LONDON", "NEW YORK"]
        old = spread_history(db, "SPHGOLD", now=wed + timedelta(days=30))
        assert old["state"] == NO_HISTORY and old["buckets"] == []
        assert spread_history(db, "SPHNONE")["state"] == NO_HISTORY
    finally:
        db.close()


def test_the_desk_renders_measured_and_no_history(client, user_client):
    """Rendered, not grepped: both branches of the history line."""
    import time

    now = datetime.now(timezone.utc)
    bars = [{"ts": int((now - timedelta(minutes=15 * (40 - i))).timestamp()), "o": 100,
             "h": 100.1, "l": 99.9, "c": 100 + (i % 3) * 0.01, "v": 100} for i in range(40)]
    for sym in ("SPHUSD", "SPHEMPTY"):
        assert client.post("/webhooks/brain/candles", headers=H,
                           json={"symbol": sym, "tf": "15m", "candles": bars}).status_code == 200
    _post(client, "SPHUSD", 0.24, now - timedelta(minutes=1), 24)
    page = user_client.get("/desk?symbol=SPHUSD").text
    assert "📏 spread 7d" in page and "by session" in page
    assert "never averaged across" in page
    page = user_client.get("/desk?symbol=SPHEMPTY").text
    assert "📏 spread 7d" in page and "NO_HISTORY" in page and "UNKNOWN, not tight" in page


def test_the_newest_sample_chip_carries_its_tier_for_a_single_stock(client):
    """spread_tier_note existed since v5.09 with no caller. Now the
    newest-sample read model carries it, append-only."""
    from app.database import SessionLocal
    from app.services.collector import current_spread

    now = datetime.now(timezone.utc)
    _post(client, "NVDA", 0.02, now - timedelta(minutes=1), 2)
    db = SessionLocal()
    try:
        sp = current_spread(db, "NVDA")
        assert sp["state"] == "LIVE"
        assert sp["tier"] in ("REGULAR", "PRE_MARKET", "AFTER_MARKET", "OVERNIGHT", "WEEKEND")
        assert "sampled in" in sp["tier_note"]
        gold = current_spread(db, "SPHUSD")
        assert gold["tier"] == "NOT_APPLICABLE"
    finally:
        db.close()


def test_the_legend_documents_the_history_states(user_client):
    from app.services.legend import audit

    a = audit()
    assert a["unregistered"] == [] and a["ok"]
    page = user_client.get("/desk/legend").text
    assert 'data-legend-state="NO_HISTORY"' in page and "📏 spread 7d" in page
