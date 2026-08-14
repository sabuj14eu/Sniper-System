"""v3.2 — fixes for the combined forensic audit's platform findings.

PLAT-P0-1 arm labels · PLAT-P0-2 one snapshot read · PLAT-P0-3 lifecycle
user scoping · PLAT-P1-1 fingerprint inputs · PLAT-P1-2 fallback join ·
PLAT-P2-1 NO_DATA give-up. Read-model + ingest-normalization only; no
production gate changed."""
import hashlib
import json
import time
from datetime import timedelta
from types import SimpleNamespace

H = {"X-Brain-Secret": "test-brain-secret"}


def test_arm_and_lane_survive_pine_self_labels():
    """PLAT-P0-1: 'BSv18'/'BSv18ULTIMATE' rows belong to the v18 arm —
    exact-match labelling made every row v7 and killed disagreement."""
    from app.services.fingerprint import lane
    from app.services.opportunity import _arm

    cases = [("BSv18", "v18", "BSv18"), ("BSv18ULTIMATE", "v18", "BSv18"),
             ("v18", "v18", "BSv18"), ("BSv7", "v7", "BSv7"),
             ("v7", "v7", "BSv7"), ("", "v7", "BSv7"), (None, "v7", "BSv7")]
    for raw, want_arm, want_lane in cases:
        s = SimpleNamespace(system=raw)
        assert _arm(s) == want_arm, raw
        assert lane(s) == want_lane, raw


def test_ingest_normalizes_system_label(client):
    """PLAT-P0-1: a BSv18 payload lands as Signal.system == 'v18'; the
    verbatim label survives in raw_payload (append-only)."""
    from app.database import SessionLocal
    from app.models.trading import Signal

    r = client.post("/webhooks/brain/signal", headers=H, json={
        "signal_id": "NORM-1", "system": "BSv18ULTIMATE", "symbol": "GOLD",
        "tf": "15m", "direction": "BUY", "entry": 4000.0, "sl": 3990.0,
        "tp1": 4020.0, "status": "approved", "grade": "A"})
    assert r.status_code == 200
    db = SessionLocal()
    sig = db.query(Signal).filter_by(signal_id="NORM-1").first()
    assert sig.system == "v18"
    assert sig.raw_payload["system"] == "BSv18ULTIMATE"
    db.query(Signal).filter_by(signal_id="NORM-1").delete()
    db.commit()
    db.close()


def test_decision_snapshot_single_market_read(client, monkeypatch):
    """PLAT-P0-2: one build = ONE build_snapshot call, shared by the
    session view and the plan — two reads at two instants was the bug."""
    from app.database import SessionLocal
    from app.services import scanner
    from app.services.decision_snapshot import build_decision_snapshot

    calls = []
    real = scanner.build_snapshot

    def counting(db, symbol, tf="15m", user_id=None):
        calls.append(symbol)
        return real(db, symbol, tf, user_id)

    monkeypatch.setattr(scanner, "build_snapshot", counting)
    db = SessionLocal()
    ds = build_decision_snapshot(db, "GOLD")
    db.close()
    assert calls == ["GOLD"]
    # The plan's gate and the snapshot's freshness come from the same read.
    assert ds["freshness"]["candles"]["state"] in ("LIVE", "STALE", "UNKNOWN")


def test_plan_lifecycle_scoped_to_user(client):
    """PLAT-P0-3: another user's matching trade must NOT mark this user's
    plan as placed; unscoped calls never claim broker state."""
    from app.database import SessionLocal
    from app.models.trading import MT5Account, Signal, Trade
    from app.models.user import User, utcnow
    from app.routers.planner import build_plan

    end = int(time.time())
    candles, price = [], 900.0
    for i in range(200):
        target = 900.0 + i * 0.4
        candles.append({"ts": end - (201 - i) * 900, "o": price,
                        "h": max(price, target) + 1, "l": min(price, target) - 1,
                        "c": target, "v": 300})
        price = target
    assert client.post("/webhooks/brain/candles", headers=H,
                       json={"symbol": "LIFESYM", "tf": "15m",
                             "candles": candles}).status_code == 200

    db = SessionLocal()
    ua = User(email="lifec-a@t.io", password_hash="x", referral_code="LIFEA1")
    ub = User(email="lifec-b@t.io", password_hash="x", referral_code="LIFEB1")
    db.add_all([ua, ub])
    db.flush()
    acc_b = MT5Account(user_id=ub.id, broker="t", server="t", login="1")
    db.add(acc_b)
    db.flush()
    entry = price - 5
    sig = Signal(signal_id="LIFE-1", system="v18", symbol="LIFESYM", tf="15m",
                 direction="BUY", entry=entry, sl=entry - 10, tp1=entry + 20,
                 grade="A", status="approved", raw_payload={})
    trade_b = Trade(user_id=ub.id, account_id=acc_b.id, symbol="LIFESYM",
                    direction="BUY", entry_price=entry, status="pending",
                    open_time=utcnow())
    db.add_all([sig, trade_b])
    db.commit()

    now = utcnow()
    plan_a = build_plan(db, "LIFESYM", now, user_id=ua.id)
    plan_b = build_plan(db, "LIFESYM", now, user_id=ub.id)
    plan_none = build_plan(db, "LIFESYM", now)
    assert plan_a["status"] == "READY"
    assert plan_a["lifecycle"] == "READY — not yet placed"          # not B's trade
    assert plan_b["lifecycle"] == "PENDING in MT5 ✓"                # B's own trade
    assert "unknown" in plan_none["lifecycle"].lower()              # never claims

    db.delete(trade_b)
    db.query(Signal).filter_by(signal_id="LIFE-1").delete()
    db.delete(acc_b)
    db.delete(ua)
    db.delete(ub)
    db.commit()
    db.close()


def test_fingerprint_covers_macro_and_session(client):
    """PLAT-P1-1: the fingerprint's input set is market+news+freshness+
    macro+session — pinned by recomputing the hash from the snapshot."""
    from app.database import SessionLocal
    from app.services.decision_snapshot import build_decision_snapshot

    db = SessionLocal()
    ds = build_decision_snapshot(db, "GOLD")
    db.close()
    want = hashlib.sha256(
        json.dumps({"market": ds["market"], "news": ds["news"],
                    "freshness": ds["freshness"], "macro": ds["macro"],
                    "session": ds["meta"]["session"]},
                   sort_keys=True, default=str).encode()).hexdigest()[:16]
    assert ds["fingerprint"] == want


def test_fallback_join_requires_real_levels():
    """PLAT-P1-2: without pine_signal_id, a levels-less signal may NOT be
    absorbed into a nearby same-direction opportunity; via pine_signal_id
    the twin join still works."""
    from app.services.opportunity import group_signals

    def sig(i, entry, pine=None, minutes_ago=60):
        return SimpleNamespace(
            id=i, system="v18", symbol="GOLD", direction="BUY", entry=entry,
            sl=None, tp1=None, status="approved", grade="A", outcome="",
            tf="15m",
            created_at=__import__("app.models.user", fromlist=["utcnow"]).utcnow()
            - timedelta(minutes=minutes_ago),
            raw_payload={"pine_signal_id": pine} if pine else {})

    # No ids, one entry missing, 20min apart -> two opportunities (honest).
    opps = group_signals([sig(1, 4000.0, minutes_ago=70),
                          sig(2, None, minutes_ago=50)])
    assert len(opps) == 2

    # Same pine id -> still ONE opportunity, levels-less twin attached.
    opps = group_signals([sig(3, 4000.0, pine="PS-9", minutes_ago=70),
                          sig(4, None, pine="PS-9", minutes_ago=50)])
    assert len(opps) == 1 and opps[0]["id_kind"] == "PINE_ID"


def test_no_data_give_up_after_five_days(client):
    """PLAT-P2-1: a record whose symbol never got candles becomes NO_DATA
    after GIVE_UP_AFTER instead of silent eternal PENDING; young records
    still wait honestly."""
    from app.database import SessionLocal
    from app.models.trading import DecisionRecord
    from app.models.user import utcnow
    from app.services.ai_analyst import _lane_stats, evaluate_records

    db = SessionLocal()
    old = DecisionRecord(symbol="DEADFEED", session="TEST",
                         context={}, bot_call={}, ai_call={}, auto_call={},
                         created_at=utcnow() - timedelta(days=6))
    young = DecisionRecord(symbol="DEADFEED2", session="TEST",
                           context={}, bot_call={}, ai_call={}, auto_call={},
                           created_at=utcnow() - timedelta(hours=30))
    db.add_all([old, young])
    db.commit()
    evaluate_records(db)
    db.refresh(old)
    db.refresh(young)
    assert old.bot_outcome == old.ai_outcome == old.auto_outcome == "NO_DATA"
    assert old.evaluated_at is not None
    assert young.bot_outcome == "PENDING" and young.evaluated_at is None
    # Censoring is visible in lane stats, not folded into trades or waits.
    stats = _lane_stats([old], "bot_outcome", "bot_r")
    assert stats["no_data"] == 1 and stats["traded"] == 0
    for r in (old, young):
        db.delete(db.get(DecisionRecord, r.id))
    db.commit()
    db.close()


def test_third_source_keeps_its_own_arm():
    """v3.4: session_caller is a THIRD source, not the v7 arm. Counting it
    as v7 would corrupt the two-arm comparison the same way PLAT-P0-1 did."""
    from app.services.fingerprint import arm_of, lane
    from app.services.opportunity import _arm, group_signals
    from app.models.user import utcnow

    sc = SimpleNamespace(system="session_caller")
    assert arm_of(sc) == "session_caller" and _arm(sc) == "session_caller"
    assert lane(sc) == "SESSION_CALLER"
    # The two Pine arms and the legacy-empty default are unchanged.
    for raw, want in (("BSv18", "v18"), ("v7", "v7"), ("", "v7"), (None, "v7")):
        assert arm_of(SimpleNamespace(system=raw)) == want

    # A third-source-only opportunity still gets a canonical representative.
    row = SimpleNamespace(id=1, system="session_caller", symbol="GOLD",
                          direction="BUY", entry=4000.0, sl=3990.0, tp1=4020.0,
                          status="approved", grade="A", outcome="", tf="15m",
                          created_at=utcnow(), raw_payload={})
    o = group_signals([row])[0]
    assert o["canonical"] is row
    assert o["arms"] == {"session_caller": "approved"}
    assert o["disagreement"] is False          # one source is not a disagreement


def test_radar_separates_brain_bias_from_live_candles(client, admin_client):
    """v3.10: a STALE brain bias must not make a row look dead when the
    platform's own candles are live — two sources, two columns, and the
    live ones rank first."""
    import time as _t

    from app.database import SessionLocal
    from app.models.trading import MarketBias
    from app.models.user import utcnow
    from app.routers.workspace import radar_rows

    end = int(_t.time())
    price, candles = 500.0, []
    for i in range(200):
        target = 500.0 + i * 0.5
        candles.append({"ts": end - (201 - i) * 900, "o": price,
                        "h": max(price, target) + 1, "l": min(price, target) - 1,
                        "c": target, "v": 200})
        price = target
    client.post("/webhooks/brain/candles", headers=H,
                json={"symbol": "RADARLIVE", "tf": "15m", "candles": candles})

    db = SessionLocal()
    for sym, age_h in (("RADARLIVE", 200), ("RADARDEAD", 200)):
        b = db.query(MarketBias).filter_by(symbol=sym).first() or MarketBias(symbol=sym)
        b.trend, b.confidence = "bullish", 80
        b.updated_at = utcnow() - timedelta(hours=age_h)   # both biases STALE
        db.add(b)
    db.commit()

    rows = {r["symbol"]: r for r in radar_rows(db, ["RADARLIVE", "RADARDEAD"])}
    live, dead = rows["RADARLIVE"], rows["RADARDEAD"]
    # Bias stays STALE for both — the Freshness Law is untouched.
    assert live["stale_h"] and dead["stale_h"]
    assert live["regime"] == "STALE" and live["zone"] == "STALE"
    # But the candle-derived state is separate and honest.
    assert live["market"]["fresh"] is True
    assert dead["market"]["fresh"] is False
    # Live-candle markets rank above dead feeds.
    ordered = [r["symbol"] for r in radar_rows(db, ["RADARDEAD", "RADARLIVE"])]
    assert ordered[0] == "RADARLIVE"

    page = admin_client.get("/radar")
    assert page.status_code == 200
    assert "Brain bias" in page.text and "Live market" in page.text
    assert "Two sources, never merged" in page.text

    for sym in ("RADARLIVE", "RADARDEAD"):
        db.query(MarketBias).filter_by(symbol=sym).delete()
    db.commit()
    db.close()


def test_bias_market_engine_fields(client):
    """v3.11: trend_strength/source/council_as_of are ingested; the council
    verdict keeps its OWN age and never inherits the trend's `now`; a
    legacy confidence is not re-displayed as if freshly computed."""
    from app.database import SessionLocal
    from app.models.trading import MarketBias
    from app.models.user import utcnow
    from app.routers.workspace import radar_rows

    db = SessionLocal()
    db.query(MarketBias).filter_by(symbol="ENGSYM").delete()
    db.commit()
    old_veto = (utcnow() - timedelta(days=6)).replace(microsecond=0)
    r = client.post("/webhooks/brain/bias", headers=H, json=[{
        "symbol": "ENGSYM", "trend": "bullish", "trend_strength": 72,
        "risk_level": "medium", "source": "market_engine",
        "as_of": utcnow().isoformat(),
        "council_decision": "veto: RiskManager",
        "council_as_of": old_veto.isoformat()}])
    assert r.status_code == 200

    b = db.query(MarketBias).filter_by(symbol="ENGSYM").one()
    assert b.trend_strength == 72 and b.source == "market_engine"
    # The trend is fresh...
    assert (utcnow() - b.updated_at.replace(tzinfo=b.updated_at.tzinfo
                                            or __import__("datetime").timezone.utc)
            ).total_seconds() < 300
    # ...while the veto keeps its true 6-day age.
    assert abs((b.council_as_of.replace(tzinfo=old_veto.tzinfo) - old_veto)
               .total_seconds()) < 2

    row = radar_rows(db, ["ENGSYM"])[0]
    assert row["score"] == 72 and row["score_src"] == "trend_strength"
    assert row["source"] == "market_engine"
    assert row["council"]["decision"] == "veto: RiskManager"

    db.query(MarketBias).filter_by(symbol="ENGSYM").delete()
    db.commit()
    db.close()


def test_macro_ticker_aliases_land_on_the_panel_symbols(client):
    """v3.13: the macro panel reads exactly DXY/US10Y/OIL/VIX. A bias
    pushed under a TradingView/broker alias must canonicalize onto those
    names instead of creating an invisible row."""
    from app.database import SessionLocal
    from app.models.trading import MarketBias
    from app.routers.webhooks import canonical_symbol

    for raw, want in (("TVC:TNX", "US10Y"), ("TNX", "US10Y"),
                      ("US10YR", "US10Y"), ("DX1!", "DXY"), ("USDX", "DXY"),
                      ("TVC:DXY", "DXY"), ("VIX1!", "VIX"), ("VIX", "VIX"),
                      ("WTI", "OIL"), ("CL1!", "OIL"), ("USOIL", "OIL")):
        assert canonical_symbol(raw) == want, raw

    db = SessionLocal()
    db.query(MarketBias).filter(MarketBias.symbol.in_(["US10Y", "VIX"])).delete()
    db.commit()
    r = client.post("/webhooks/brain/bias", headers=H, json=[
        {"symbol": "TVC:TNX", "trend": "bullish", "trend_strength": 55,
         "source": "market_engine"},
        {"symbol": "VIX1!", "trend": "neutral", "trend_strength": 20,
         "source": "market_engine"}])
    assert r.status_code == 200
    got = {b.symbol for b in db.query(MarketBias)
           .filter(MarketBias.symbol.in_(["US10Y", "VIX"])).all()}
    assert got == {"US10Y", "VIX"}
    db.query(MarketBias).filter(MarketBias.symbol.in_(["US10Y", "VIX"])).delete()
    db.commit()
    db.close()


def test_futures_contract_roll_keeps_one_macro_row(client):
    """v3.14: DXY_U6 rolls to DXY_Z6. Both must land on DXY — otherwise
    the macro panel goes dark at every contract roll, silently."""
    from app.database import SessionLocal
    from app.models.trading import MarketBias
    from app.routers.webhooks import canonical_symbol

    for raw, want in (("DXY_U6", "DXY"), ("DXY_Z6", "DXY"), ("DXY_H7", "DXY"),
                      ("US30_U6", "US30"), ("USOIL_Z6", "OIL"),
                      ("XAUUSD_M6", "GOLD"), ("DXY", "DXY")):
        assert canonical_symbol(raw) == want, raw
    # Real symbols that merely contain an underscore are untouched.
    assert canonical_symbol("SOME_PAIR") == "SOME_PAIR"

    db = SessionLocal()
    db.query(MarketBias).filter_by(symbol="DXY").delete()
    db.commit()
    for name, strength in (("DXY_U6", 60), ("DXY_Z6", 65)):     # the roll
        client.post("/webhooks/brain/bias", headers=H, json=[
            {"symbol": name, "trend": "bullish", "trend_strength": strength,
             "source": "market_engine"}])
    rows = db.query(MarketBias).filter(MarketBias.symbol.like("DXY%")).all()
    assert [r.symbol for r in rows] == ["DXY"]        # ONE row, not three
    assert rows[0].trend_strength == 65               # newest wins
    db.query(MarketBias).filter_by(symbol="DXY").delete()
    db.commit()
    db.close()


def test_future_timestamps_are_clock_skew_not_freshness(client, admin_client):
    """v3.16 (Iron Rule 5): a heartbeat dated in the future rendered as
    '-1m ago' and scored GREEN — so a dead reporter with a fast clock would
    look alive for the length of the skew. It must read as skew instead."""
    from datetime import datetime, timezone

    from app.database import SessionLocal
    from app.models.trading import MT5Account
    from app.models.user import User, utcnow
    from app.templating import fmt_age

    # The filter never renders a negative "ago".
    future = datetime.now(timezone.utc) + timedelta(minutes=9, seconds=30)
    assert fmt_age(future) == "+9m ahead"      # floor of 570s, not "-9m ago"
    assert fmt_age(datetime.now(timezone.utc) + timedelta(seconds=20)) == "0s"
    assert fmt_age(datetime.now(timezone.utc) - timedelta(minutes=3)) == "3m"

    db = SessionLocal()
    u = User(email="skew@t.io", password_hash="x", referral_code="SKEW01")
    db.add(u)
    db.flush()
    acc = MT5Account(user_id=u.id, broker="t", server="t", login="99999999",
                     status="active",
                     last_heartbeat_at=utcnow() + timedelta(minutes=9))
    db.add(acc)
    db.commit()

    page = admin_client.get("/admin/data")
    assert page.status_code == 200
    assert "CLOCK SKEW" in page.text
    assert "AHEAD" in page.text
    assert "-9m ago" not in page.text          # never a negative age

    db.delete(acc)
    db.delete(u)
    db.commit()
    db.close()


def test_clock_health_uses_candles_as_an_external_witness(client, admin_client):
    """v3.17: the server clock is checked against the newest stored bar —
    a bar can never legitimately sit in OUR future. If it does, every age
    and session boundary on the platform is shifted."""
    import time as _t

    from app.database import SessionLocal
    from app.models.trading import Candle
    from app.models.user import utcnow

    end = int(_t.time())
    client.post("/webhooks/brain/candles", headers=H, json={
        "symbol": "CLOCKSYM", "tf": "15m", "candles": [
            {"ts": end - 1800, "o": 10, "h": 11, "l": 9, "c": 10.5, "v": 5}]})

    page = admin_client.get("/admin/data")
    assert page.status_code == 200
    assert "Server clock" in page.text
    assert "UTC" in page.text
    assert "Poland local = UTC+2" in page.text     # the offset stated once

    # A bar stamped in our future (only possible via a wrong server clock)
    # must flip the verdict to BEHIND, loudly.
    db = SessionLocal()
    db.add(Candle(symbol="CLOCKFUT", tf="15m",
                  ts=utcnow() + timedelta(minutes=90),
                  open=1, high=1, low=1, close=1, volume=1, source="test"))
    db.commit()
    page2 = admin_client.get("/admin/data")
    assert "BEHIND" in page2.text
    assert "clock looks BEHIND real UTC" in page2.text
    db.query(Candle).filter(Candle.symbol.in_(["CLOCKFUT", "CLOCKSYM"])).delete()
    db.commit()
    db.close()
