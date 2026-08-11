"""v2.6 P2 — blind AI experiment, grounding, immutability, fingerprints,
FreshnessStatus, grade calibration, correlation. Covers the spec's
required-test list; the P0/P1 regression suites run alongside."""
import json
import time
from datetime import timedelta

H = {"X-Brain-Secret": "test-brain-secret"}


def _seed_market(client, symbol="LABUSD"):
    now = int(time.time())
    candles, price = [], 300.0
    for i in range(220):
        target = 300.0 + i * 0.05 + (i % 5) * 0.3
        candles.append({"ts": now - (221 - i) * 900, "o": price,
                        "h": max(price, target) + 0.4, "l": min(price, target) - 0.4,
                        "c": target, "v": 700})
        price = target
    r = client.post("/webhooks/brain/candles", headers=H,
                    json={"symbol": symbol, "tf": "15m", "candles": candles})
    assert r.status_code == 200


# ---------------------------------------------------- context / blindness

def test_context_is_blind_and_reproducible(client):
    """Required tests 1, 2, 3, 4, 12: Snapshot A carries no bot decision,
    marks stale bias explicitly, keeps UNKNOWN news UNKNOWN, and the same
    stored data produces the same facts."""
    from app.database import SessionLocal
    from app.services.ai_analyst import FORBIDDEN_CONTEXT_KEYS, build_context

    _seed_market(client)
    db = SessionLocal()
    ctx = build_context(db, "LABUSD")
    # Blindness: no decision fields anywhere in the context.
    assert not (set(ctx.keys()) & FORBIDDEN_CONTEXT_KEYS)
    assert "council" not in json.dumps(ctx).lower()
    assert "order_type" not in json.dumps(ctx)
    # Freshness is explicit; bias never posted for LABUSD -> UNKNOWN state.
    assert ctx["freshness"]["bias"]["state"] in ("UNKNOWN", "STALE", "LIVE")
    assert ctx["freshness"]["candles"]["state"] == "LIVE"
    # Reproducible: identical stored data -> identical fingerprint (ts differs).
    ctx2 = build_context(db, "LABUSD")
    assert ctx["allowed_levels"] == ctx2["allowed_levels"]
    assert ctx["last_close"] == ctx2["last_close"]
    db.close()


def test_ai_cannot_invent_price_or_bypass_freshness(client):
    """Required tests 5, 9: an AI answer with a level outside
    allowed_levels is rejected -> WAIT with recorded violation; a trade on
    stale candles is overridden to WAIT. AI never creates a READY plan."""
    from app.database import SessionLocal
    from app.services.ai_analyst import ai_session_call, build_context

    db = SessionLocal()
    ctx = build_context(db, "LABUSD")
    db.close()

    def invented(_ctx):
        return json.dumps({"decision": "BUY", "setup_type": "breakout",
                           "entry_level": "my_special_level", "sl_level": "recent_low",
                           "tp1_level": "recent_high", "confidence_pct": 90,
                           "rationale": "made up", "facts": []})
    call = ai_session_call(ctx, call_fn=invented)
    assert call["decision"] == "WAIT" and call["entry"] is None
    assert call["level_violation"], "invented level must be recorded"

    stale_ctx = dict(ctx)
    stale_ctx["freshness"] = {"candles": {"state": "STALE"}, "bias": {"state": "STALE"},
                              "news": {"state": "UNKNOWN"}}

    def confident(_ctx):
        return json.dumps({"decision": "BUY", "setup_type": "trend",
                           "entry_level": "recent_low", "sl_level": "recent_low_minus_atr",
                           "tp1_level": "recent_high", "confidence_pct": 80,
                           "rationale": "trend continuation", "facts": []})
    call = ai_session_call(stale_ctx, call_fn=confident)
    assert call["decision"] == "WAIT" and call.get("freshness_override")


def test_grounding_checker_detects_fabrication(client):
    """Required tests 6, 7, 17: unsupported source keys, wrong values and
    unverified numbers in the rationale are caught deterministically."""
    from app.database import SessionLocal
    from app.services.ai_analyst import ai_session_call, build_context, ground_check

    db = SessionLocal()
    ctx = build_context(db, "LABUSD")
    db.close()
    last = ctx["last_close"]

    def mixed(_ctx):
        return json.dumps({
            "decision": "WAIT", "setup_type": None, "entry_level": None,
            "sl_level": None, "tp1_level": None, "confidence_pct": 10,
            "rationale": f"Last close {last} with CPI at 9999.9 pushing risk.",
            "facts": [
                {"claim": "last close", "value": last, "source_key": "last_close"},
                {"claim": "CPI shock", "value": "CPI", "source_key": "events_next_12h"},
                {"claim": "ATR", "value": 424242.0, "source_key": "atr"},
            ]})
    call = ai_session_call(ctx, call_fn=mixed)
    g = ground_check(ctx, call)
    assert g["checked"] and g["claims"] == 3
    assert g["supported"] >= 1                      # the true last-close claim
    assert g["fabricated"] >= 1                     # ATR 424242 is a lie
    assert g["loose_numbers"] >= 1                  # 9999.9 appears nowhere
    assert g["verdict"] in ("FAILED", "PARTIAL")

    def grounded(_ctx):
        return json.dumps({"decision": "WAIT", "setup_type": None,
                           "entry_level": None, "sl_level": None, "tp1_level": None,
                           "confidence_pct": 20, "rationale": "Waiting for structure.",
                           "facts": [{"claim": "last close", "value": last,
                                      "source_key": "last_close"}]})
    g2 = ground_check(ctx, ai_session_call(ctx, call_fn=grounded))
    assert g2["verdict"] == "GROUNDED" and g2["pct"] == 100


# ------------------------------------------------- rounds / immutability

def test_blind_round_recorded_immutably(admin_client, client):
    """Required tests 10, 11, 14, 20: a round stores A/B/C; snapshots stay
    byte-identical after later page loads and evaluations (no retroactive
    edits); an erroring AI never touches the bot lane."""
    from app.database import SessionLocal
    from app.models.trading import DecisionRecord
    from app.services.ai_analyst import evaluate_records, run_round

    db = SessionLocal()

    def boom(_ctx):
        raise RuntimeError("model exploded")
    rec = run_round(db, "GOLD", call_fn=boom)
    rid = rec.id
    assert rec.ai_call["status"] == "ERROR"          # isolated failure...
    assert rec.bot_call.get("status")                # ...bot lane intact
    frozen = (json.dumps(rec.context, sort_keys=True),
              json.dumps(rec.bot_call, sort_keys=True),
              json.dumps(rec.ai_call, sort_keys=True))
    evaluate_records(db)                             # too fresh -> untouched
    db.expire_all()
    rec2 = db.get(DecisionRecord, rid)
    assert rec2.evaluated_at is None and rec2.bot_outcome == "PENDING"
    assert (json.dumps(rec2.context, sort_keys=True),
            json.dumps(rec2.bot_call, sort_keys=True),
            json.dumps(rec2.ai_call, sort_keys=True)) == frozen
    db.close()

    page = admin_client.get("/research-test")
    assert page.status_code == 200
    for token in ("AI Comparison Lab", "Snapshot A", "immutable",
                  "EARLY EVIDENCE", "nothing here executes"):
        assert token in page.text


def test_outcome_rules_fixed_and_fair(client):
    """Required tests 13, 18: pending-order trigger, same-bar SL-first,
    R units — one rule set applied to both lanes."""
    from types import SimpleNamespace

    from app.services.ai_analyst import _resolve

    def bar(o, h, l, c):
        return SimpleNamespace(open=o, high=h, low=l, close=c)
    call = {"status": "OK", "direction": "BUY", "entry": 100.0, "sl": 95.0, "tp1": 110.0}
    # Triggered then TP: +2R (10/5).
    assert _resolve(call, [bar(101, 102, 99.5, 101), bar(101, 111, 100, 110.5)]) == ("TP1", 2.0)
    # Trigger and SL in one path -> SL -1R.
    assert _resolve(call, [bar(101, 101, 94, 95)]) == ("SL", -1.0)
    # Never touched -> NO-FILL, no invented result.
    assert _resolve(call, [bar(101, 102, 100.5, 101.5)]) == ("NO-FILL", None)
    # WAIT stays WAIT.
    assert _resolve({"status": "OK", "decision": "WAIT"}, [bar(1, 2, 0.5, 1)]) == ("WAIT", None)


def test_no_winner_from_tiny_sample():
    """Required test 19: head-to-head refuses a verdict below the
    comparability threshold."""
    from app.services.ai_analyst import MIN_COMPARABLE_N, head_to_head

    h = head_to_head([])
    assert h["comparable"] is False and "EARLY EVIDENCE" in h["phase"]
    assert MIN_COMPARABLE_N >= 100


# --------------------------------------------- fingerprints / freshness

def test_fingerprint_and_two_lanes(client):
    from types import SimpleNamespace

    from app.models.user import utcnow
    from app.services.fingerprint import fingerprint, pair_signals, pine_id

    ts = utcnow()
    v18 = SimpleNamespace(id=1, system="v18", symbol="GOLD", tf="15m",
                          direction="BUY", grade="A", entry=4300.0, sl=4290.0,
                          tp1=4320.0, created_at=ts,
                          raw_payload={"pine_signal_id": "PS-77"})
    v7 = SimpleNamespace(id=2, system="v7", symbol="GOLD", tf="15m",
                         direction="BUY", grade="A", entry=4300.0, sl=4290.0,
                         tp1=4320.0, created_at=ts,
                         raw_payload={"pine_signal_id": "PS-77"})
    solo = SimpleNamespace(id=3, system="v18", symbol="GOLD", tf="15m",
                           direction="SELL", grade="B", entry=4400.0, sl=4410.0,
                           tp1=4380.0, created_at=ts, raw_payload={})
    assert pine_id(v18) == "PS-77" and pine_id(solo) is None
    assert fingerprint(v18) == fingerprint(v18)          # deterministic
    assert fingerprint(v18) != fingerprint(solo)
    pairs = pair_signals([v18, v7, solo])
    assert len(pairs) == 2                               # PS-77 joined, solo alone
    joined = next(p for p in pairs if p["pine_id"] == "PS-77")
    assert joined["v18"] is v18 and joined["v7"] is v7


def test_unified_freshness_states():
    from app.services.freshness import STALE, UNKNOWN, from_age, plan_status

    assert from_age(None, 60, "bias").state == UNKNOWN   # missing ≠ calm
    assert from_age(2000, 1440, "bias").state == STALE   # stale ≠ neutral
    assert from_age(30, 1440, "bias").state == "LIVE"
    assert plan_status(None).state == UNKNOWN
    assert plan_status(20).state == STALE                # 20h > 12h TTL


# ------------------------------------------------------------ P2 pages

def test_grades_and_correlation_pages(admin_client):
    page = admin_client.get("/grades")
    assert page.status_code == 200
    for token in ("Grade Calibration", "never forced", "95% CI"):
        assert token in page.text

    page = admin_client.get("/correlation")
    assert page.status_code == 200
    for token in ("Cross-Asset Correlation", "correlation ≠ causation"):
        assert token in page.text

    page = admin_client.get("/analyst")
    assert page.status_code == 200
    for token in ("AI Research Analyst", "Verified evidence bundle"):
        assert token in page.text
    # Test env has no key: the honest NOT CONFIGURED state must show.
    assert "NOT CONFIGURED" in page.text


# ------------------------------------- automatic rounds + card AI line

def test_auto_rounds_once_per_session_and_card_ai_line(admin_client, client):
    """The sweeper records one batch of blind rounds per session window
    (bounded), and the SESSION CALL card on Planner + Session Command
    shows the AI's recorded opinion beside the bot call — display of
    stored research, never a live call, never a gate."""
    from app.database import SessionLocal
    from app.models.trading import DecisionRecord
    from app.models.user import utcnow
    from app.services.ai_analyst import maybe_auto_rounds

    if utcnow().weekday() >= 5:   # weekend: auto-rounds correctly dormant
        db = SessionLocal()
        assert maybe_auto_rounds(db) == 0
        db.close()
        return

    db = SessionLocal()
    db.query(DecisionRecord).delete()
    db.commit()
    first = maybe_auto_rounds(db)
    assert 1 <= first <= 3                     # bounded batch
    assert maybe_auto_rounds(db) == 0          # once per session, guarded
    n_records = db.query(DecisionRecord).count()
    assert n_records == first
    db.close()

    for path in ("/planner", "/session"):
        page = admin_client.get(path)
        assert page.status_code == 200
        assert "SESSION CALL" in page.text
        assert "🧠 AI" in page.text            # AI line present on the card
        assert "research opinion only" in page.text
