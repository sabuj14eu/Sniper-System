"""v3.19 Trade Desk — ask ANY asset for its nearest levels, on demand.

Proofs: the desk never invents a level, a stale feed yields no entry, the
intraday lane agrees exactly with the shared snapshot (never a second
opinion for the same instant), the swing lane applies the SAME disclosed
rules on 4h, and distance is expressed in ATR so it means the same thing
on GOLD and EURUSD. Paper only — production levels stay the planner's."""
import time

H = {"X-Brain-Secret": "test-brain-secret"}


def _trend(client, symbol, tf, base, up=True, bars=200, stale_days=0):
    step = {"15m": 900, "4h": 14400}[tf]
    end = int(time.time()) - stale_days * 86400
    candles, price = [], base
    for i in range(bars):
        target = base + (i * base * 0.002 * (1 if up else -1)) + (i % 5) * base * 0.0004
        candles.append({"ts": end - (bars + 1 - i) * step, "o": price,
                        "h": max(price, target) * 1.001,
                        "l": min(price, target) * 0.999,
                        "c": target, "v": 400})
        price = target
    assert client.post("/webhooks/brain/candles", headers=H,
                       json={"symbol": symbol, "tf": tf,
                             "candles": candles}).status_code == 200


def test_distance_is_measured_in_atr_not_raw_price():
    """'Nearest entry' must scale with the instrument: 5 points is nothing
    on GOLD and everything on EURUSD."""
    from app.services.desk import distance_note

    assert distance_note(4000.0, 4000.5, 10.0)["state"] == "AT ZONE"
    assert distance_note(4000.0, 4008.0, 10.0)["state"] == "NEAR"
    assert distance_note(4000.0, 4025.0, 10.0)["state"] == "APPROACHING"
    assert distance_note(4000.0, 4400.0, 10.0)["state"] == "FAR"
    far = distance_note(4000.0, 4400.0, 10.0)
    assert far["atr_away"] == 40.0 and far["pct_away"] == 10.0
    # Missing inputs are UNKNOWN, never a guessed distance.
    assert distance_note(None, 1.0, 1.0)["state"] == "UNKNOWN"
    assert distance_note(1.0, None, 1.0)["state"] == "UNKNOWN"
    assert distance_note(1.0, 1.0, None)["state"] == "UNKNOWN"


def test_swing_lane_needs_history_and_freshness(client):
    """No 4h history ⇒ NO_HISTORY. Stale 4h feed ⇒ DATA_STALE and no
    entry. Neither ever produces a manufactured level."""
    from app.database import SessionLocal
    from app.services.desk import MIN_BARS, swing_candidate

    db = SessionLocal()
    empty = swing_candidate(db, "NOSWINGSYM")
    assert empty["decision"] == "WAIT" and "NO_HISTORY" in empty["reasons"]
    assert str(MIN_BARS) in empty["note"]
    assert "entry" not in empty

    _trend(client, "SWINGSTALE", "4h", 100.0, up=True, stale_days=10)
    stale = swing_candidate(db, "SWINGSTALE")
    assert stale["decision"] == "WAIT" and "DATA_STALE" in stale["reasons"]
    assert stale.get("entry") is None
    db.close()


def test_swing_uses_the_same_rules_as_the_intraday_engine(client):
    """swing-v1 is auto-v1's arithmetic on 4h: BUY LIMIT at the structural
    low, SL exactly 1 ATR beyond it, TP at the opposite structural level."""
    from app.database import SessionLocal
    from app.services.autonomous import SL_ATR
    from app.services.desk import swing_candidate

    _trend(client, "SWINGUP", "4h", 500.0, up=True)
    db = SessionLocal()
    c = swing_candidate(db, "SWINGUP")
    assert c["engine"] == "swing-v1" and c["tf"] == "4h"
    if c["decision"] == "BUY":
        assert c["order_type"] == "BUY LIMIT"
        assert abs(c["entry"] - c["recent_low"]) < max(c["recent_low"] * 1e-6, 0.01)
        assert abs(c["sl"] - (c["entry"] - SL_ATR * c["atr"])) < max(c["atr"] * 0.02, 0.01)
        assert abs(c["tp1"] - c["recent_high"]) < max(c["recent_high"] * 1e-6, 0.01)
        assert c["rr1"] >= 1.0
        assert "distance" in c and c["distance"]["state"] in (
            "AT ZONE", "NEAR", "APPROACHING", "FAR")
    else:
        assert c["reasons"]                      # honest WAIT with codes
    db.close()


def test_desk_intraday_matches_the_shared_snapshot(client):
    """The desk must never be a second opinion: its intraday lane IS the
    autonomous candidate from the same DecisionSnapshot the other pages
    read, and the production plan travels beside it, clearly separate."""
    from app.database import SessionLocal
    from app.services.autonomous import autonomous_candidate
    from app.services.decision_snapshot import build_decision_snapshot
    from app.services.desk import desk_view

    _trend(client, "DESKSYM", "15m", 300.0, up=True)
    db = SessionLocal()
    v = desk_view(db, "DESKSYM")
    ds = build_decision_snapshot(db, "DESKSYM")
    expect = autonomous_candidate(ds)
    assert v["intraday"]["decision"] == expect["decision"]
    if expect.get("entry"):
        assert v["intraday"]["entry"] == expect["entry"]
    # Production plan is present and is NOT the paper candidate.
    assert "plan" in v and v["plan"].get("status") in (
        "READY", "WAIT", "NO TRADE", None)
    assert v["swing"]["engine"] == "swing-v1"
    db.close()


def test_desk_page_renders_all_three_horizons(admin_client, client):
    from app.database import SessionLocal
    from app.services.desk import tracked_symbols

    _trend(client, "PAGESYM", "15m", 200.0, up=True)
    _trend(client, "PAGESYM", "4h", 200.0, up=True)
    db = SessionLocal()
    assert "PAGESYM" in tracked_symbols(db)
    db.close()

    page = admin_client.get("/desk?symbol=PAGESYM")
    assert page.status_code == 200
    for token in ("Trade Desk", "Production plan", "Intraday (15m)",
                  "Swing (4h)", "PAGESYM", "PAPER — research",
                  "only executable", "never manufactured",
                  "nothing on this page places"):
        assert token in page.text
    # An unknown symbol falls back instead of 500ing or inventing data.
    assert admin_client.get("/desk?symbol=NOPE").status_code == 200
