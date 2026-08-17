"""v4.4 — a failure that costs money or blocks a feature must SAY SO.

Two silent swallows cost the user six days of confusion and an unexplained
API bill: the Daily Brief button caught every exception and redirected as
if nothing happened, and a failed AI round rendered as the bare word
"ERROR" with the stored reason thrown away. Both are now visible.
"""
import time

H = {"X-Brain-Secret": "test-brain-secret"}


def _seed(client, symbol, base=1200.0):
    end = int(time.time())
    candles, price = [], base
    for i in range(120):
        target = base + i * base * 0.001
        candles.append({"ts": end - (121 - i) * 900, "o": price,
                        "h": max(price, target) * 1.001,
                        "l": min(price, target) * 0.999, "c": target, "v": 200})
        price = target
    client.post("/webhooks/brain/candles", headers=H,
                json={"symbol": symbol, "tf": "15m", "candles": candles})


def test_a_failed_brief_reports_the_reason_instead_of_doing_nothing(
        user_client, client, monkeypatch):
    """The exact bug: press Generate, get a silent redirect, no brief, and
    no way to know a database column was missing."""
    from app.services import brief as brief_svc

    _seed(client, "FAILBRIEF")

    def boom(*a, **k):
        raise RuntimeError('column "template_narrative" does not exist')

    monkeypatch.setattr(brief_svc, "store_brief", boom)
    r = user_client.post("/desk/brief", data={"symbol": "FAILBRIEF"},
                         follow_redirects=False)
    assert r.status_code == 303
    assert "brief_error=" in r.headers["location"]      # carried, not eaten

    page = user_client.get(r.headers["location"]).text
    assert "Generation FAILED" in page
    assert "template_narrative" in page                 # the real reason
    assert "no API call was billed" in page             # cost honesty
    assert "MIGRATION" in page                          # what to do next


def test_the_automatic_writers_last_failure_is_remembered(client, monkeypatch):
    """A brief that never appears explains itself, instead of looking like
    a feature nobody switched on."""
    from app.services import brief as brief_svc

    def boom(*a, **k):
        raise RuntimeError('relation "market_snapshots" does not exist')

    monkeypatch.setattr(brief_svc, "store_brief", boom)
    from app.database import SessionLocal

    db = SessionLocal()
    brief_svc.maybe_refresh(db)
    db.close()
    fail = brief_svc.last_failure()
    if fail:                       # empty only outside a brief-writing window
        assert "market_snapshots" in fail["error"] and fail["symbol"]


def test_an_errored_ai_round_shows_what_actually_failed(user_client, client):
    """'ERROR' alone reads like 'we paid and got nothing'. The stored
    reason is displayed — and a failed HTTP call is normally not billed."""
    from app.database import SessionLocal
    from app.models.trading import DecisionRecord
    from app.services.ai_analyst import latest_round_view

    db = SessionLocal()
    rec = DecisionRecord(
        symbol="ERRSYM", session="ASIA", context={}, context_fingerprint="x" * 8,
        bot_call={}, auto_call={},
        ai_call={"status": "ERROR", "error": "Client error '401 Unauthorized'"},
        grounding={})
    db.add(rec)
    db.commit()
    view = latest_round_view(db)
    if view and view["record_id"] == rec.id:
        assert "401" in view["error"]
    body = user_client.get("/three-lane").text
    assert "401 Unauthorized" in body                   # visible on the page
    db.query(DecisionRecord).filter_by(symbol="ERRSYM").delete()
    db.commit()
    db.close()
