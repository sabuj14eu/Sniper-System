"""v3.1 Three-Lane refinements — evidence ladder, TRIPLE-CHECK shortlist,
'decision generated' vs 'outcome status', per-round head-to-head chips.
All read-models: production planner and lanes untouched."""
from types import SimpleNamespace


def _rec(bot=None, ai=None, auto=None, bo="WAIT", br=None, ao="WAIT", ar=None,
         auo="WAIT", aur=None, evaluated=True):
    from app.models.user import utcnow
    return SimpleNamespace(
        bot_call=bot or {}, ai_call=ai or {}, auto_call=auto or {},
        bot_outcome=bo, bot_r=br, ai_outcome=ao, ai_r=ar,
        auto_outcome=auo, auto_r=aur,
        evaluated_at=utcnow() if evaluated else None,
        symbol="GOLD", created_at=utcnow(), id=1)


def test_evidence_status_ladder():
    """The locked ladder: no rung skipped, no winner declared early."""
    from app.services.stats import evidence_status

    assert evidence_status(4, 2.0, (40.0, 90.0), 2.0).startswith("EARLY EVIDENCE")
    assert evidence_status(99, 2.0, (55.0, 65.0), 2.0).startswith("EARLY EVIDENCE")
    assert evidence_status(150, -0.2, (40.0, 55.0), 0.9) == "NO EDGE DEMONSTRATED"
    assert evidence_status(150, None, (40.0, 55.0), 0.9) == "NO EDGE DEMONSTRATED"
    assert evidence_status(120, 0.4, (35.0, 70.0), 1.5).startswith("REQUIRES CONFIRMATION")
    assert evidence_status(150, 0.4, (50.0, 62.0), 1.3).startswith("ROBUST EDGE")
    assert evidence_status(150, 0.4, (50.0, 62.0), 1.05).startswith("PROMISING")
    # inf PF never fakes robustness; missing CI counts as wide.
    assert evidence_status(150, 0.4, (50.0, 62.0), float("inf")).startswith("PROMISING")
    assert evidence_status(150, 0.4, None, 1.5).startswith("REQUIRES CONFIRMATION")


def test_triple_check_rows_agreement_and_conflict():
    """READY-only inclusion; N/3 label counts Pine plus agreeing lanes;
    conflict flags an actively opposing lane; 3/3 sorts first."""
    from app.routers.intel import triple_check_rows

    pine = [
        {"symbol": "GOLD", "status": "READY", "order_type": "BUY LIMIT"},
        {"symbol": "SILVER", "status": "READY", "order_type": "SELL LIMIT"},
        {"symbol": "US100", "status": "WAIT", "order_type": "BUY LIMIT"},
        {"symbol": "EURUSD", "status": "READY", "order_type": None},
    ]
    auto = [
        {"symbol": "GOLD", "decision": "BUY"},
        {"symbol": "SILVER", "decision": "BUY"},   # actively opposes SELL
    ]
    ai_by_sym = {"GOLD": "BUY", "SILVER": "WAIT"}

    rows = triple_check_rows(pine, auto, ai_by_sym)
    by_sym = {r["p"]["symbol"]: r for r in rows}
    # WAIT plan and direction-less plan are never shortlisted.
    assert "US100" not in by_sym and "EURUSD" not in by_sym
    g = by_sym["GOLD"]
    assert g["agree"] == 3 and g["label"] == "3/3" and g["conflict"] is False
    s = by_sym["SILVER"]
    assert s["agree"] == 1 and s["label"] == "1/3" and s["conflict"] is True
    # Full agreement always ranks above conflict.
    assert rows[0]["p"]["symbol"] == "GOLD"


def test_head_to_head_generated_vs_outcome_counts():
    """'Decision generated' covers ALL rounds (pending included);
    outcome stats cover only evaluated ones — the v3.1 separation."""
    from app.services.ai_analyst import head_to_head

    records = [
        _rec(bot={"direction": "BUY"}, ai={"decision": "WAIT"},
             auto={"decision": "BUY"}, bo="TP1", br=2.0, auo="SL", aur=-1.0),
        _rec(bot={"direction": "WAIT"}, ai={"decision": "SELL"},
             auto={"decision": "WAIT"}, ao="SL", ar=-1.0),
        _rec(bot={"direction": "SELL"}, ai={"decision": "BUY"},
             auto={"decision": "WAIT"}, evaluated=False),   # still pending
    ]
    h = head_to_head(records)
    assert h["n_evaluated"] == 2 and h["n_pending"] == 1
    for lane in ("bot", "ai", "auto"):
        assert h[lane]["rounds"] == 3            # generated: all rounds
        assert "evidence" in h[lane]
    assert h["bot"]["trade_calls"] == 2 and h["bot"]["wait_calls"] == 1
    assert h["ai"]["trade_calls"] == 2 and h["ai"]["wait_calls"] == 1
    assert h["auto"]["trade_calls"] == 1 and h["auto"]["wait_calls"] == 2
    # Outcome side stays evaluated-only.
    assert h["bot"]["traded"] == 1 and h["bot"]["wins"] == 1
    # Tiny sample -> the ladder forbids a winner.
    assert h["bot"]["evidence"].startswith("EARLY EVIDENCE")


def test_head_to_head_rounds_chips_and_correctly_avoided():
    """Per-round chips: right/wrong on scored lanes; a WAIT lane upgrades
    to 'correctly avoided' only when another lane lost that round."""
    from app.routers.intel import head_to_head_rounds

    # Round A: bot wins, auto loses, ai waited -> ai correctly avoided? No —
    # 'correctly avoided' requires a loser, which exists (auto), so yes.
    a = _rec(bot={"direction": "BUY"}, ai={"decision": "WAIT"},
             auto={"decision": "SELL"}, bo="TP1", br=2.0, auo="SL", aur=-1.0)
    # Round B: bot wins, others waited, nobody lost -> plain 'waited'.
    b = _rec(bot={"direction": "BUY"}, ai={"decision": "WAIT"},
             auto={"decision": "WAIT"}, bo="TP1", br=2.0)
    # Pending round never appears.
    c = _rec(evaluated=False)

    rounds = head_to_head_rounds([a, b, c])
    assert len(rounds) == 2
    ra, rb = rounds[0]["lanes"], rounds[1]["lanes"]
    assert ra["pine"]["chip"] == "🟢 right"
    assert ra["auto"]["chip"] == "🔴 wrong"
    assert ra["ai"]["chip"] == "✅ correctly avoided"
    assert rb["ai"]["chip"] == "⚪ waited"
    assert rb["auto"]["chip"] == "⚪ waited"


def test_auto_setup_history_evidence_law(client):
    """Setup-class history carries n + verdict; empty DB -> honest {} so
    the page shows 'HISTORICAL EDGE: UNKNOWN — n=0'."""
    from app.database import SessionLocal
    from app.models.trading import DecisionRecord
    from app.models.user import utcnow
    from app.routers.intel import auto_setup_history

    db = SessionLocal()
    base = auto_setup_history(db)
    rec = DecisionRecord(
        symbol="HISTSYM", session="TEST", context_fingerprint="f",
        context={}, bot_call={}, ai_call={},
        auto_call={"decision": "BUY", "structure": "HH/HL"},
        bot_outcome="WAIT", ai_outcome="WAIT", auto_outcome="TP1",
        auto_r=1.5, evaluated_at=utcnow())
    db.add(rec)
    db.commit()
    hist = auto_setup_history(db)
    h = hist["HH/HL-BUY"]
    prev = base.get("HH/HL-BUY", {"n": 0, "scored": 0})
    assert h["n"] == prev["n"] + 1 and h["scored"] == prev["scored"] + 1
    assert h["expectancy"] is not None
    assert h["verdict"] in ("LOW SAMPLE", "MODERATE SAMPLE", "")
    db.delete(db.get(DecisionRecord, rec.id))
    db.commit()
    db.close()


def test_three_lane_page_v31_sections(admin_client):
    """The reworked page: by-asset opportunities, honest ranking, split
    generated/outcome metrics, evidence ladder, TRIPLE-CHECK shortlist
    with the locked never-a-gate rules."""
    page = admin_client.get("/three-lane")
    assert page.status_code == 200
    for token in ("Three-Lane Trade Command", "by asset", "not independent",
                  "Head-to-head rounds", "Decisions generated",
                  "Evidence status", "TRIPLE-CHECK", "never a gate",
                  "Prove it on demo", "R:R alone"):
        assert token in page.text
    # The ladder guards the comparison at any sample size.
    assert ("EARLY EVIDENCE" in page.text or "PROMISING" in page.text
            or "REQUIRES CONFIRMATION" in page.text
            or "ROBUST EDGE" in page.text or "NO EDGE" in page.text)


def test_ai_protocol_versions_are_disclosed_never_pooled():
    """v3.8: the AI lane's prompt is versioned; rounds from two versions
    are a MIXED sample and the page must say so, never pool them."""
    from app.services.ai_analyst import head_to_head

    a = _rec(bot={"direction": "WAIT"}, ai={"decision": "WAIT"}, auto={})
    a.ai_prompt_version = "sessioncall-v1"
    b = _rec(bot={"direction": "WAIT"}, ai={"decision": "BUY"}, auto={})
    b.ai_prompt_version = "sessioncall-v2"
    h = head_to_head([a, b])
    assert h["ai_prompt_versions"] == {"sessioncall-v1": 1, "sessioncall-v2": 1}
    assert h["ai_protocol_mixed"] is True

    one = head_to_head([b])
    assert one["ai_protocol_mixed"] is False


def test_blocked_brain_signals_are_shown_with_their_gate(admin_client, client):
    """v3.9: a signal the brain really sent must never vanish silently
    from the Pine lane — it appears with the gate that stopped it, and is
    still NOT a placeable plan."""
    import time

    from app.database import SessionLocal
    from app.models.trading import Signal
    from app.models.user import utcnow

    H = {"X-Brain-Secret": "test-brain-secret"}
    end = int(time.time())
    price, candles = 60000.0, []
    for i in range(200):
        target = 60000.0 + (i % 7) * 30
        candles.append({"ts": end - (201 - i) * 900, "o": price,
                        "h": max(price, target) + 40, "l": min(price, target) - 40,
                        "c": target, "v": 500})
        price = target
    client.post("/webhooks/brain/candles", headers=H,
                json={"symbol": "BTC", "tf": "15m", "candles": candles})

    db = SessionLocal()
    db.query(Signal).filter_by(signal_id="BLOCKED-1").delete()
    db.add(Signal(signal_id="BLOCKED-1", system="v18", symbol="BTC", tf="15m",
                  direction="SELL", entry=62629.19, sl=62751.25, tp1=62235.53,
                  grade="D", status="rejected", reason="council veto: Scout",
                  created_at=utcnow(), raw_payload={"rejected_by": "Scout"}))
    db.commit()

    page = admin_client.get("/three-lane")
    assert page.status_code == 200
    assert "Brain signals received but NOT a candidate" in page.text
    assert "blocked at APPROVED" in page.text        # the gate is named
    assert "62629" in page.text                      # the levels are visible
    assert "never placeable" in page.text            # still not a plan

    db.query(Signal).filter_by(signal_id="BLOCKED-1").delete()
    db.commit()
    db.close()
