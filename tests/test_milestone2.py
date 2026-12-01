"""Milestone 2: decision stream ingest + Decision Lab, artifacts, candles,
data health, scoped API keys."""

H = {"X-Brain-Secret": "test-brain-secret"}


def test_v7_decision_ingest_and_lab(client, user_client):
    batch = [
        {"system": "v7", "symbol": "XAUUSD", "direction": "BUY", "status": "rejected",
         "reason": "Location too far from VWAP", "session": "london", "regime": "TREND",
         "score": 38, "gates": {"trend": "BUY", "structure": "BUY", "location": "FAIL"},
         "signal_id": "V7-D1", "custom_future_field": "kept"},
        {"system": "v7", "symbol": "XAGUSD", "status": "blocked", "reason": "news window"},
        {"system": "v7", "symbol": "NAS100", "direction": "SELL", "status": "executed", "score": 82},
        {"symbol": "", "status": "rejected"},  # invalid -> skipped
    ]
    r = client.post("/webhooks/brain/decision", json=batch, headers=H)
    assert r.status_code == 200 and r.json()["stored"] == 3
    # secret required
    assert client.post("/webhooks/brain/decision", json=batch).status_code == 401

    from app.database import SessionLocal
    from app.models.trading import DecisionEvent

    db = SessionLocal()
    d = db.query(DecisionEvent).filter_by(signal_ref="V7-D1").first()
    assert d.symbol == "GOLD"  # alias normalized
    assert d.raw_payload["custom_future_field"] == "kept"  # verbatim
    db.close()

    page = user_client.get("/decision-lab")
    assert "Location too far from VWAP" in page.text
    page = user_client.get("/decision-lab?system=v7&status=rejected&symbol=GOLD")
    assert page.status_code == 200 and "GOLD" in page.text


def test_v18_signals_join_decision_stream(client):
    client.post("/webhooks/brain/signal", headers=H, json={
        "signal_id": "DL-V18-1", "symbol": "US100", "direction": "SELL",
        "status": "approved", "council": {"approve": 6, "total": 6}})
    from app.database import SessionLocal
    from app.models.trading import DecisionEvent

    db = SessionLocal()
    assert db.query(DecisionEvent).filter_by(signal_ref="DL-V18-1", system="v18").count() == 1
    db.close()


def test_artifact_ingest_and_research_page(client, user_client):
    r = client.post("/webhooks/brain/artifact", headers=H, json={
        "kind": "edge_report", "title": "Nightly edge", "system": "v7",
        "clusters": [{"key": "GOLD_london_TREND", "ev": 0.31}]})
    assert r.status_code == 200
    page = user_client.get("/research")
    assert "Nightly edge" in page.text
    from app.database import SessionLocal
    from app.models.trading import BrainArtifact

    db = SessionLocal()
    # Fetch THIS test's artifact, not "whatever row comes back first".
    # An unordered .first() only ever passed by luck: once another module
    # (v4.20's kind="doc" pushes) stored an artifact, it won the race and
    # this assertion failed for a reason that had nothing to do with the
    # feature under test.
    aid = (db.query(BrainArtifact).filter_by(kind="edge_report")
           .order_by(BrainArtifact.created_at.desc()).first().id)
    db.close()
    detail = user_client.get(f"/research/{aid}")
    assert "GOLD_london_TREND" in detail.text


def test_candle_ingest_chart_and_health(client, user_client, admin_client):
    candles = [{"ts": 1754500000 + i * 900, "o": 4100 + i, "h": 4105 + i,
                "l": 4095 + i, "c": 4102 + i, "v": 1000} for i in range(20)]
    r = client.post("/webhooks/brain/candles", headers=H,
                    json={"symbol": "XAUUSD", "tf": "15m", "candles": candles})
    assert r.status_code == 200 and r.json()["stored"] == 20
    # idempotent upsert
    r = client.post("/webhooks/brain/candles", headers=H,
                    json={"symbol": "XAUUSD", "tf": "15m", "candles": candles})
    from app.database import SessionLocal
    from app.models.trading import Candle

    db = SessionLocal()
    assert db.query(Candle).filter_by(symbol="GOLD", tf="15m").count() == 20
    db.close()

    data = user_client.get("/asset/GOLD/candles.json?tf=15m").json()
    assert len(data["candles"]) == 20 and data["candles"][0]["o"] == 4100

    health = admin_client.get("/admin/data")
    assert health.status_code == 200 and "GOLD" in health.text


def test_readonly_api_key_cannot_write(user_client):
    r = user_client.post("/api-access/keys/new", data={"label": "ro", "permissions": "read"},
                         follow_redirects=False)
    key = r.text.split("data-new-key>")[1].split("<")[0]
    h = {"Authorization": f"Bearer {key}"}
    assert user_client.get("/api/v1/me", headers=h).status_code == 200
    r = user_client.post("/api/v1/heartbeat/vps", headers=h, json={"cpu_pct": 1})
    assert r.status_code == 403  # read-only key -> heartbeat denied
    r = user_client.post("/api/v1/heartbeat/candles", headers=h,
                         json={"symbol": "XAUUSD", "tf": "15m", "candles": []})
    assert r.status_code == 403


def test_reporter_download_served_by_platform(client):
    r = client.get("/downloads/mt5-reporter.py")
    assert r.status_code == 200
    assert "def report_account" in r.text  # the real agent script, not a page


def test_api_404_preserves_detail(user_client):
    r = user_client.post("/api-access/keys/new", data={"label": "d", "permissions": "write"},
                         follow_redirects=False)
    key = r.text.split("data-new-key>")[1].split("<")[0]
    r = user_client.post("/api/v1/heartbeat/account", headers={"Authorization": f"Bearer {key}"},
                         json={"account_login": "00000000", "balance": 1})
    assert r.status_code == 404
    assert "No such MT5 account" in r.json()["detail"]


def test_admin_bypasses_mt5_plan_cap(admin_client):
    # Admin (free plan, cap 1) can register multiple accounts.
    for login in ("77700001", "77700002"):
        r = admin_client.post("/mt5/add", data={
            "broker": "IC Markets", "server": "ICMarkets-Demo", "login": login,
            "password": "investor-x", "password_kind": "investor"}, follow_redirects=False)
        assert r.status_code == 302 and "error" not in r.headers["location"]


def test_v7_backfill_replay_repairs_missing_decision_events(client, admin_client):
    """The bounced-backfill bug: v7 mirror rows posted to /brain/signal on an
    old build stored Signals but no DecisionEvents, so Data Health said the
    v7 stream was 'never' seen. A replay of the same payload must (a) create
    the missing DecisionEvent instead of deduping it away, (b) normalize
    system 'BSv7' -> 'v7' so tiles/filters match, (c) keep the historical
    date, and (d) stay idempotent on a second replay."""
    from app.database import SessionLocal
    from app.models.trading import DecisionEvent

    body = {"signal_id": "v7-backfill-77", "system": "BSv7", "symbol": "XAUUSD",
            "direction": "SELL", "status": "rejected", "reject_reason": "spread too wide",
            "council": {"approve": 0, "total": 0}, "backfill": True,
            "ts": "2026-06-01T09:30:00+00:00"}
    assert client.post("/webhooks/brain/signal", headers=H, json=body).status_code == 200

    db = SessionLocal()
    ev = db.query(DecisionEvent).filter_by(signal_ref="v7-backfill-77").one()
    assert ev.system == "v7"                       # BSv7 normalized
    assert ev.created_at.year == 2026 and ev.created_at.month == 6  # historical date kept
    # Simulate the old-build state: Signal exists, DecisionEvent never written.
    db.delete(ev)
    db.commit()
    db.close()

    # Replay (same payload, unchanged status) -> repaired, not deduped away.
    assert client.post("/webhooks/brain/signal", headers=H, json=body).status_code == 200
    # Second replay -> still exactly one event (idempotent).
    assert client.post("/webhooks/brain/signal", headers=H, json=body).status_code == 200

    db = SessionLocal()
    n = db.query(DecisionEvent).filter_by(signal_ref="v7-backfill-77").count()
    db.close()
    assert n == 1

    # Data Health tile now knows the v7 stream exists.
    page = admin_client.get("/admin/data")
    assert page.status_code == 200
    assert "v7 decision stream" in page.text
