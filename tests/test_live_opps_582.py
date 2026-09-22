"""v5.82 — ⚡ LIVE OPPORTUNITIES (live-opps-v1): a proximity layer over the
three sources. Valid setups measured with the desk's own distance rule;
levels update or disappear; Telegram only on APPROACHING→NEAR and
NEAR→AT ZONE, once per setup+state, one INVALIDATED message when an
alerted setup dies; a page render never sends."""
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from app.services import live_opps as lo

NOW = datetime(2026, 9, 22, 14, 30, tzinfo=timezone.utc)


def _ds(sym, last, atr=1.0, structure="HH/HL", r_high=None, r_low=None, decision=None,
        candles="LIVE", news="LOW", bias=None, fp="feedfacefeedface"):
    return {
        "meta": {"symbol": sym, "ts": NOW.isoformat(), "session": "LONDON"},
        "freshness": {"candles": {"state": candles, "age_min": 3.0, "limit_min": 30.0, "detail": ""},
                      "bias": {"state": "LIVE"}, "news": {"state": "LIVE"}, "plan": {"state": "LIVE"}},
        "market": {"last_close": last, "atr": atr, "last_bar_ts": "2026-09-22T14:15:00+00:00",
                   "structure": structure, "validated_bias": bias, "tradeability": 60,
                   "levels": {"atr": atr, "recent_high": r_high, "recent_low": r_low, "last": last}},
        "news": {"risk": news, "events_next_12h": []},
        "decision": decision or {"status": "WAIT", "reason": "no confirmed brain entry"},
        "fingerprint": fp,
    }


def _bot(sym, last, r_low=98.0, r_high=103.0, **kw):
    return _ds(sym, last, r_low=r_low, r_high=r_high, **kw)


def test_board_states_levels_update_or_disappear_and_pine_is_separate():
    # 🟩 BOT: HH/HL → BUY LIMIT at the swing low 98; price 100 → 2 ATR → APPROACHING
    b = lo.board({"LOPP1": _bot("LOPP1", 100.0)}, {}, NOW)
    assert b["count"] == 1 and b["live"][0]["state"] == "APPROACHING"
    s = b["live"][0]
    assert s["source"] == "BOT" and s["order_type"] == "BUY LIMIT" and s["entry"] == 98.0
    assert s["sl"] == 97.0 and s["tp1"] == 103.0 and s["tp2"] == 104.0 and s["atr_away"] == 2.0
    assert s["snapshot"] == "feedface" and s["market_data"] == "LIVE" and s["age_min"] == 3.0
    # the SAME rule as the desk: NEAR ≤ 1 ATR, AT ZONE ≤ 0.25 ATR
    assert lo.board({"LOPP1": _bot("LOPP1", 98.5)}, {}, NOW)["live"][0]["state"] == "NEAR"
    assert lo.board({"LOPP1": _bot("LOPP1", 98.2)}, {}, NOW)["live"][0]["state"] == "AT ZONE"
    # price traded THROUGH the limit → not a valid pending setup: gone, with the reason
    b = lo.board({"LOPP1": _bot("LOPP1", 97.0)}, {}, NOW)
    assert b["count"] == 0 and not b["live"]
    assert any(i["source"] == "BOT" and "traded through" in i["why"] for i in b["invalid"])
    # structure MIXED → the engine has no candidate → nothing manufactured
    b = lo.board({"LOPP1": _bot("LOPP1", 100.0, structure="MIXED")}, {}, NOW)
    assert b["count"] == 0 and any(i["source"] == "BOT" and "WAIT" in i["why"] for i in b["invalid"])
    # stale candles → STALE — NO LIVE OPPORTUNITY, never an old setup shown as live
    b = lo.board({"LOPP1": _bot("LOPP1", 98.5, candles="STALE")}, {}, NOW)
    assert b["count"] == 0 and b["stale"][0]["symbol"] == "LOPP1" and not b["invalid"]
    # 🟦 PINE READY plan is its own row, never substituted: SELL LIMIT 5 ATR away → FAR, not live
    pine = {"status": "READY", "order_type": "SELL LIMIT", "entry": 105.0, "sl": 106.0,
            "tp1": 100.0, "tp2": 98.0, "lifecycle": "READY — not yet placed", "reason": "confirmed"}
    b = lo.board({"LOPP1": _ds("LOPP1", 100.0, decision=pine, r_low=98.0, r_high=103.0)}, {}, NOW)
    srcs = {s["source"]: s for s in b["setups"]}
    assert srcs["PINE"]["state"] == "FAR" and srcs["PINE"]["source_label"] == "🟦 PRODUCTION PLAN"
    assert srcs["BOT"]["state"] == "APPROACHING" and b["count"] == 1 and b["far"][0]["source"] == "PINE"
    # a Pine plan the planner does not call READY is quoted in the planner's words
    b = lo.board({"LOPP1": _ds("LOPP1", 100.0, decision={"status": "WAIT", "reason": "last approved plan is 14h old — EXPIRED"})}, {}, NOW)
    assert any(i["source"] == "PINE" and "EXPIRED" in i["why"] for i in b["invalid"])


def test_ai_round_is_valid_only_while_fresh_and_its_structure_holds():
    rec = SimpleNamespace(symbol="LOPP1", created_at=NOW - timedelta(hours=2),
                          ai_call={"decision": "BUY", "entry": 99.0, "sl": 98.0, "tp1": 101.0, "tp2": 102.0},
                          context={"structure": "HH/HL"})
    b = lo.board({"LOPP1": _ds("LOPP1", 100.0)}, {"LOPP1": rec}, NOW)
    ai = next(s for s in b["setups"] if s["source"] == "AI")
    assert ai["order_type"] == "BUY LIMIT" and ai["state"] == "NEAR" and ai["source_label"] == "🟨 RESEARCH"
    # structure changed since the round → invalid, said in words
    b = lo.board({"LOPP1": _ds("LOPP1", 100.0, structure="LH/LL")}, {"LOPP1": rec}, NOW)
    assert not [s for s in b["setups"] if s["source"] == "AI"]
    assert any(i["source"] == "AI" and "structure changed" in i["why"] for i in b["invalid"])
    # older than the 12h signal lifecycle → EXPIRED
    old = SimpleNamespace(**{**rec.__dict__, "created_at": NOW - timedelta(hours=13)})
    b = lo.board({"LOPP1": _ds("LOPP1", 100.0)}, {"LOPP1": old}, NOW)
    assert any(i["source"] == "AI" and i["why"].startswith("EXPIRED") for i in b["invalid"])


def test_reconcile_transition_rule_cooldown_and_invalidation(client, monkeypatch):
    from app.database import SessionLocal
    from app.models.platform import LiveOppState

    sent = []
    monkeypatch.setattr(lo, "notify_user",
                        lambda db, uid, typ, title, body, telegram_event=None, commit=True:
                        sent.append((uid, typ, title, body, telegram_event)))
    db = SessionLocal()
    try:
        db.query(LiveOppState).filter(LiveOppState.symbol == "LOPP2").delete()
        db.commit()
        t = NOW

        def step(last, minutes, **kw):
            nonlocal t
            t = t + timedelta(minutes=minutes)
            b = lo.board({"LOPP2": _bot("LOPP2", last, **kw)}, {}, t)
            return lo.reconcile(db, b, t)

        r = step(100.0, 0)                       # APPROACHING — no alert
        assert r["new"] == 1 and r["alerts"] == 0 and not sent
        r = step(98.5, 1)                        # APPROACHING → NEAR — one alert
        assert r["alerts"] == 1 and len({m[0] for m in sent}) >= 1
        uid, typ, title, body, ev = sent[0]
        assert typ == "live_opportunity" and ev == "live_opportunity"
        assert title == "⚡ SIGNALMESH — CHECK MT5" and "LOPP2 · BUY LIMIT" in body
        assert "🟩 PAPER" in body and "Source: Bot PAPER" in body and "State: NEAR" in body
        assert "Entry: 98" in body and "SL: 97" in body and "TP1: 103" in body and "TP2: 104" in body
        assert "Distance: 0.5 ATR" in body and "Structure: HH/HL" in body and "News: LOW" in body
        assert "Snapshot: feedface" in body and "NOT an automatic order" in body
        n_users = len(sent)
        r = step(98.6, 1)                        # NEAR → NEAR — nothing
        assert r["alerts"] == 0 and len(sent) == n_users
        r = step(98.2, 1)                        # NEAR → AT ZONE — one alert
        assert r["alerts"] == 1 and "State: AT ZONE" in sent[-1][3]
        r = step(98.1, 1)                        # AT ZONE → AT ZONE — nothing
        assert r["alerts"] == 0
        r = step(98.7, 1)                        # AT ZONE → NEAR (moving away) — nothing
        assert r["alerts"] == 0
        r = step(99.5, 1)                        # NEAR → APPROACHING — nothing
        assert r["alerts"] == 0
        r = step(98.7, 1)                        # APPROACHING → NEAR again within the hour — cooled down
        assert r["alerts"] == 0
        r = step(99.5, 30)                       # out to APPROACHING
        assert r["alerts"] == 0
        r = step(98.7, 31)                       # ...and back in after the cooldown: once more
        assert r["alerts"] == 1
        row = db.query(LiveOppState).filter_by(symbol="LOPP2").one()
        assert row.alive and row.state == "NEAR" and row.last_alert_state == "NEAR"
        # the setup dies (structure MIXED) → one INVALIDATED message, then silence
        before = len(sent)
        r = step(98.7, 1, structure="MIXED")
        assert r["deaths"] == 1 and r["death_alerts"] == 1
        title, body = sent[-1][2], sent[-1][3]
        assert title == "⚠️ SIGNALMESH — SETUP INVALIDATED" and "LOPP2 · BUY LIMIT" in body
        assert "Entry 98" in body and "Reason: WAIT: STRUCTURE_MIXED" in body and "No action" in body
        r = step(98.7, 1, structure="MIXED")
        assert r["deaths"] == 0 and r["death_alerts"] == 0 and len(sent) == before + n_users
        db.expire_all()
        row = db.query(LiveOppState).filter_by(symbol="LOPP2").one()
        assert not row.alive and "STRUCTURE_MIXED" in row.invalid_reason and row.death_alerted_at is not None
        # a new valid setup after the death: a fresh life, alerted again at NEAR
        r = step(98.7, 1)
        assert r["new"] == 1 and r["alerts"] == 1
        # stale candles kill it with the STALE reason
        r = step(98.7, 1, candles="STALE")
        assert r["deaths"] == 1 and "STALE" in sent[-1][3]
    finally:
        db.query(LiveOppState).filter(LiveOppState.symbol == "LOPP2").delete()
        db.commit()
        db.close()


def test_pages_render_the_board_and_never_send(user_client, monkeypatch):
    def _boom(*a, **k):
        raise AssertionError("a page render must never send")
    monkeypatch.setattr(lo, "notify_user", _boom)
    monkeypatch.setattr(lo, "_fan_out", _boom)
    for _ in range(2):
        r = user_client.get("/live")
        assert r.status_code == 200 and "LIVE OPPORTUNITIES:" in r.text and "Setup journal" in r.text
        r = user_client.get("/three-lane")
        assert r.status_code == 200 and "LIVE OPPORTUNITIES:" in r.text
    r = user_client.get("/hits")
    assert r.status_code == 200
    assert 'href="/live"' in r.text and 'href="/hits"' in r.text   # both reachable from the nav


def test_sweeper_stage_builds_the_real_board_without_a_fault(client, monkeypatch):
    """The stage the sweeper calls every minute, over the seeded universe:
    it must return a dict without a fault (a fault is logged, never raised)."""
    from app.database import SessionLocal

    monkeypatch.setattr(lo, "_fan_out", lambda db, title, body: 0)
    db = SessionLocal()
    try:
        r = lo.sweep(db)
        assert "fault" not in r, r
        assert {"new", "alerts", "deaths", "death_alerts", "seen", "count"} <= set(r)
    finally:
        db.close()
