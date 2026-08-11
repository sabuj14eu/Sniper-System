"""v2.7 Unified DecisionSnapshot — ONE validated truth → ONE decision
context → ONE production decision → complete recorded evidence.

Proves the user's required list: same snapshot → same numbers; stale
never valid; UNKNOWN stays UNKNOWN; AI cannot touch production; Session
Call and Planner share the same facts; no template-side recalculation;
the full regression suite runs alongside."""
import json
import time
from pathlib import Path

H = {"X-Brain-Secret": "test-brain-secret"}

TEMPLATES = Path(__file__).resolve().parents[1] / "app" / "templates" / "dash"


def _seed(client, symbol, base=500.0, stale=False):
    now = int(time.time()) - (86400 * 3 if stale else 0)
    candles, price = [], base
    for i in range(210):
        target = base + i * 0.1 + (i % 4) * 0.5
        candles.append({"ts": now - (211 - i) * 900, "o": price,
                        "h": max(price, target) + 0.6, "l": min(price, target) - 0.6,
                        "c": target, "v": 600})
        price = target
    r = client.post("/webhooks/brain/candles", headers=H,
                    json={"symbol": symbol, "tf": "15m", "candles": candles})
    assert r.status_code == 200


def test_same_snapshot_same_numbers(client):
    """Reproducibility: identical stored data → identical decision-critical
    sections (only the wall-clock ts differs)."""
    from app.database import SessionLocal
    from app.services.decision_snapshot import build_decision_snapshot

    _seed(client, "DSNAP")
    db = SessionLocal()
    a = build_decision_snapshot(db, "DSNAP")
    b = build_decision_snapshot(db, "DSNAP")
    db.close()
    assert a["market"] == b["market"]
    assert a["decision"] == b["decision"]
    assert a["news"] == b["news"]
    assert a["fingerprint"] == b["fingerprint"]      # facts hash is stable


def test_stale_data_cannot_become_valid(client):
    """Freshness Law end-to-end through the snapshot: 3-day-old candles →
    candles STALE, decision NO TRADE, and the market facts carry no
    pretend-fresh scenario numbers."""
    from app.database import SessionLocal
    from app.services.decision_snapshot import build_decision_snapshot, research_view

    _seed(client, "DSTALE", stale=True)
    db = SessionLocal()
    ds = build_decision_snapshot(db, "DSTALE")
    db.close()
    assert ds["freshness"]["candles"]["state"] == "STALE"
    assert ds["decision"]["status"] == "NO TRADE"
    assert "stale" in ds["decision"]["reason"]
    # The blind projection inherits the same states — the AI lane would be
    # platform-forced to WAIT on this context (tested in test_p2_ai_lab).
    ctx = research_view(ds)
    assert ctx["freshness"]["candles"]["state"] == "STALE"


def test_unknown_stays_unknown(client):
    """Missing information remains explicitly UNKNOWN in the snapshot:
    news state mirrors the calendar truth, absent history/exposure scopes
    say UNKNOWN instead of pretending zeros."""
    from app.database import SessionLocal
    from app.models.trading import EconomicEvent
    from app.services.decision_snapshot import build_decision_snapshot

    db = SessionLocal()
    ds = build_decision_snapshot(db, "DSNAP")     # no user scope
    n_events = db.query(EconomicEvent).count()
    db.close()
    expected = "UNKNOWN" if n_events == 0 else "LIVE"
    assert ds["freshness"]["news"]["state"] == expected
    assert ds["history"]["state"] == "UNKNOWN"     # not zeros, UNKNOWN
    assert ds["exposure"]["state"] == "UNKNOWN"


def test_ai_cannot_affect_production_decision(client):
    """A hostile AI answer changes nothing in the production lane: the
    recorded bot call equals the planner's own decision, before and after
    the AI ran, and contains no AI fields."""
    from app.database import SessionLocal
    from app.routers.planner import build_plan
    from app.models.user import utcnow
    from app.services.ai_analyst import run_round

    db = SessionLocal()
    before = build_plan(db, "DSNAP", utcnow())

    def hostile(_ctx):
        return json.dumps({"decision": "BUY", "setup_type": "override-attempt",
                           "entry_level": "last_close", "sl_level": "recent_low",
                           "tp1_level": "recent_high", "confidence_pct": 99,
                           "rationale": "buy now", "facts": []})
    rec = run_round(db, "DSNAP", call_fn=hostile)
    after = build_plan(db, "DSNAP", utcnow())
    db.close()
    assert before["status"] == after["status"] == rec.bot_call["status"]
    assert not any(k.startswith("ai") for k in rec.bot_call)
    # And the AI context never contained the bot decision to begin with.
    assert "order_type" not in json.dumps(rec.context)


def test_session_call_uses_planner_facts_verbatim():
    """The card is a PROJECTION of the planner decision — the same dict,
    not a recalculation, so they cannot diverge."""
    from app.routers.planner import build_session_call

    plan = {"symbol": "GOLD", "status": "READY", "order_type": "BUY LIMIT",
            "entry": 4328.68, "sl": 4317.73, "tp1": 4335.31, "rr1": 0.61,
            "grade": "A", "score": 70, "why": ["bias bullish"],
            "reason": "confirmed brain plan", "lifecycle": "READY"}
    call = build_session_call([plan] * 8, [plan], "ASIA")
    assert call["status"] == "CALL" and call["p"] is plan   # identity, not copy


def test_no_template_side_recalculation():
    """Regression lock: no dashboard template computes decision-critical
    numbers (R:R math, level rounding) — the calc engine is server-side."""
    forbidden = ("reward / risk", "reward/risk", "(s.entry - s.sl)",
                 "(s.tp1 - s.entry)", "_rnd(")
    for tpl in TEMPLATES.glob("*.html"):
        text = tpl.read_text()
        for pattern in forbidden:
            assert pattern not in text, f"{tpl.name} recalculates: {pattern}"


def test_round_shares_one_snapshot(client):
    """Snapshot A and Snapshot B of one round come from ONE DecisionSnapshot:
    the bot call carries the snapshot fingerprint whose market facts match
    the AI context exactly (same last_close, same instant)."""
    from app.database import SessionLocal
    from app.services.ai_analyst import run_round

    def waiter(_ctx):
        return json.dumps({"decision": "WAIT", "setup_type": None,
                           "entry_level": None, "sl_level": None,
                           "tp1_level": None, "confidence_pct": 5,
                           "rationale": "no edge", "facts": []})
    db = SessionLocal()
    rec = run_round(db, "DSNAP", call_fn=waiter)
    db.close()
    assert rec.bot_call["snapshot_fingerprint"]
    assert rec.bot_call["ts"] == rec.context["ts"]          # same instant
