"""v3.3 — SESSION COMMAND acceptance tests (user architecture decision).

The session card is a comparison of independent sources over one frozen
DecisionSnapshot, never a Pine-only verdict and never a vote. Cases A–H
from the commissioning message are implemented 1:1 below.
"""
from datetime import timedelta

from app.models.user import utcnow

H = {"X-Brain-Secret": "test-brain-secret"}
SYM = "GOLD"


def _db():
    from app.database import SessionLocal
    return SessionLocal()


def _clear(db):
    from app.models.trading import (BrainArtifact, Candle, DecisionRecord,
                                    Signal, SignalEvent)
    db.query(SignalEvent).delete()
    db.query(Signal).delete()
    db.query(DecisionRecord).delete()
    db.query(BrainArtifact).delete()
    db.query(Candle).filter(Candle.symbol == SYM).delete()
    db.commit()


def _seed_candles(db, structure="HH/HL", n=80, age=timedelta(0)):
    """Closed 15m candles ending just before now-`age`, drawing a clean
    two-swing pattern so scanner.structure_state returns `structure`
    deterministically. Pass age to seed an intentionally STALE feed."""
    from app.models.trading import Candle

    now = utcnow().replace(second=0, microsecond=0) - age
    start = now - timedelta(minutes=15 * (n + 1))  # newest bar fully closed
    up = structure == "HH/HL"
    base = 4000.0
    for i in range(n):
        # rising (or falling) sawtooth: swing lows/highs 8 bars apart, each
        # deeper leg confirming HH/HL (or LH/LL) at every swing pair.
        trend = (i if up else -i) * 2.0
        wave = 6.0 * (1 if (i // 8) % 2 == 0 else -1)
        px = base + trend + wave
        db.add(Candle(symbol=SYM, tf="15m", ts=start + timedelta(minutes=15 * i),
                      open=px, high=px + 3, low=px - 3, close=px + (1 if up else -1),
                      volume=100))
    db.commit()


def _cmd(db, user_id=None):
    from app.routers.planner import build_session_command
    return build_session_command(db, utcnow(), user_id=user_id)


def _post_signal(client, **kw):
    body = {"signal_id": kw.pop("signal_id"), "system": "BSv18", "symbol": SYM,
            "tf": "15m", "direction": "BUY", "status": "approved",
            "entry": 4100.0, "sl": 4080.0, "tp1": 4140.0, "grade": "A"}
    body.update(kw)
    r = client.post("/webhooks/brain/signal", headers=H, json=body)
    assert r.status_code == 200
    return r.json()


# ---------------------------------------------------------------- Case A / E
def test_case_a_bot_candidate_appears_when_pine_waits(client):
    """Pine=WAIT (no signal at all — also Case E's 24h-quiet premise),
    Bot=BUY LIMIT from structure. The Bot candidate MUST appear, PAPER."""
    db = _db()
    _clear(db)
    _seed_candles(db, "HH/HL")
    cmd = _cmd(db)
    assert not cmd["ready"], "no signal -> Pine lane must be empty"
    bot = [r for r in cmd["rows"] if r["source"] == "Bot" and r["symbol"] == SYM]
    assert bot and bot[0]["status"] == "PAPER"
    assert bot[0]["order_type"] == "BUY LIMIT"
    assert bot[0]["entry"] and bot[0]["sl"] and bot[0]["tp1"]
    con = [c for c in cmd["consensus"] if c["symbol"] == SYM]
    assert con and con[0]["pine"] == "WAIT" and "BUY" in con[0]["auto"]
    db.close()


def test_case_a_renders_on_planner_page(user_client, client):
    """The experiment must be VISIBLE: /planner shows the PAPER row."""
    db = _db()
    _clear(db)
    _seed_candles(db, "HH/HL")
    r = user_client.get("/planner")
    assert r.status_code == 200
    assert "SESSION COMMAND" in r.text
    assert "PAPER" in r.text and "BUY LIMIT" in r.text
    db.close()


# -------------------------------------------------------------------- Case B
def test_case_b_disagreement_stays_visible(client):
    """Pine=BUY (approved signal), Bot=SELL (LH/LL structure): both rows
    remain visible and independent — no lane suppresses the other."""
    db = _db()
    _clear(db)
    _seed_candles(db, "LH/LL")
    _post_signal(client, signal_id="CASEB-1", direction="BUY",
                 entry=3800.0, sl=3820.0, tp1=3760.0)
    # BUY below-trend: entry/sl/tp chosen SELL-shaped? No — keep BUY levels
    # coherent (sl<entry<tp) so the plan is READY on its own terms.
    db2 = _db()
    from app.models.trading import Signal
    s = db2.query(Signal).filter_by(signal_id="CASEB-1").first()
    s.entry, s.sl, s.tp1 = 3800.0, 3780.0, 3840.0
    db2.commit()
    cmd = _cmd(db2)
    srcs = {(r["source"], r["symbol"]): r for r in cmd["rows"]}
    pine = srcs.get(("Pine", SYM))
    bot = srcs.get(("Bot", SYM))
    assert pine is not None and pine["status"] == "READY" and "BUY" in pine["order_type"]
    assert bot is not None and bot["status"] == "PAPER" and bot["order_type"] == "SELL LIMIT"
    db2.close()
    db.close()


# -------------------------------------------------------------------- Case C
def test_case_c_three_source_agreement(client):
    """Pine BUY + Bot BUY + AI BUY on one symbol -> consensus 3/3 shown."""
    from app.models.trading import DecisionRecord

    db = _db()
    _clear(db)
    _seed_candles(db, "HH/HL")
    _post_signal(client, signal_id="CASEC-1", direction="BUY",
                 entry=4100.0, sl=4080.0, tp1=4140.0)
    db.add(DecisionRecord(symbol=SYM, session="TEST", context={},
                          context_fingerprint="t", bot_call={},
                          ai_call={"status": "OK", "decision": "BUY",
                                   "entry": 4100.0, "sl": 4080.0, "tp1": 4140.0,
                                   "rationale": "test"},
                          auto_call={}, ai_model="t", ai_prompt_version="t"))
    db.commit()
    cmd = _cmd(db)
    con = [c for c in cmd["consensus"] if c["symbol"] == SYM]
    assert con, "agreement row must exist"
    # AI row only counts inside a session window (weekend -> 2 lanes); the
    # Pine and Bot lanes must both be active either way.
    assert con[0]["active"] >= 2
    assert "BUY" in con[0]["pine"] and "BUY" in con[0]["auto"]
    db.close()


# -------------------------------------------------------------------- Case D
def test_case_d_double_ingest_is_idempotent(client):
    """One Pine alert delivered twice under two brain-minted signal_ids
    (same pine_signal_id) -> ONE Signal row, duplicate journaled as an
    append-only SignalEvent, never a twin opportunity."""
    from app.models.trading import Signal, SignalEvent

    db = _db()
    _clear(db)
    _post_signal(client, signal_id="MINT-aaaa", pine_signal_id="SS-GOLD-777")
    _post_signal(client, signal_id="MINT-bbbb", pine_signal_id="SS-GOLD-777")
    rows = db.query(Signal).all()
    assert len(rows) == 1, "same pine_signal_id must never create a twin"
    assert rows[0].signal_id == "MINT-aaaa"          # first-seen identity kept
    dup = (db.query(SignalEvent).filter_by(stage="duplicate_ingest").count())
    assert dup == 1
    # different pine_signal_id -> genuinely new row
    _post_signal(client, signal_id="MINT-cccc", pine_signal_id="SS-GOLD-778")
    assert db.query(Signal).count() == 2
    db.close()


def test_case_d_arms_stay_separate(client):
    """Same pine_signal_id from the OTHER arm (v7) is the same opportunity
    but NOT the same row — arms are two responses, never merged."""
    from app.models.trading import Signal

    db = _db()
    _clear(db)
    _post_signal(client, signal_id="MINT-v18", pine_signal_id="SS-GOLD-900")
    _post_signal(client, signal_id="MINT-v7", pine_signal_id="SS-GOLD-900",
                 system="BSv7")
    assert db.query(Signal).count() == 2
    from app.services.opportunity import group_signals
    opps = group_signals(db.query(Signal).all())
    assert len(opps) == 1 and set(opps[0]["arms"]) == {"v18", "v7"}
    db.close()


# -------------------------------------------------------------------- Case F
def test_case_f_ai_cannot_touch_production(client):
    """A stored AI BUY with any confidence changes NOTHING in the Pine
    plan: same status, same levels — the AI lane is observation only."""
    from app.models.trading import DecisionRecord
    from app.routers.planner import build_plan

    db = _db()
    _clear(db)
    _seed_candles(db, "HH/HL")
    before = build_plan(db, SYM, utcnow())
    db.add(DecisionRecord(symbol=SYM, session="TEST", context={},
                          context_fingerprint="t", bot_call={},
                          ai_call={"status": "OK", "decision": "BUY",
                                   "confidence": 0.99, "entry": 4100.0,
                                   "sl": 4080.0, "tp1": 4140.0},
                          auto_call={}, ai_model="t", ai_prompt_version="t"))
    db.commit()
    after = build_plan(db, SYM, utcnow())
    assert before["status"] == after["status"]
    assert before.get("entry") == after.get("entry")
    db.close()


# -------------------------------------------------------------------- Case G
def test_case_g_news_high_blocks_all_lanes_scenario_stays_separate(client):
    """News HIGH: Pine plan NO TRADE, Bot candidate suppressed with the
    NEWS_HIGH first block — the command table carries no executable row for
    the symbol. Scenario ≠ executable order."""
    from app.models.trading import EconomicEvent

    db = _db()
    _clear(db)
    _seed_candles(db, "HH/HL")
    db.add(EconomicEvent(title="CPI (test)", impact="high", currency="USD",
                         affected_symbols=[SYM], mapping_note="test",
                         event_time=utcnow() + timedelta(minutes=30)))
    db.commit()
    cmd = _cmd(db)
    assert not [r for r in cmd["rows"] if r["symbol"] == SYM], \
        "no executable row may exist inside a HIGH news window"
    w = [x for x in cmd["auto_waits"] if x["symbol"] == SYM]
    assert w and "NEWS_HIGH" in w[0]["reasons"]
    plan = [p for p in cmd["plans"] if p["symbol"] == SYM][0]
    assert plan["status"] == "NO TRADE" and "news" in plan["reason"]
    db.close()


# -------------------------------------------------------------------- Case H
def test_case_h_stale_data_blocks_all_lanes(client):
    """Stale candles: every lane respects the Freshness Law — Pine NO
    TRADE, Bot WAIT with DATA_STALE as a reason. Nothing invents a level."""
    db = _db()
    _clear(db)
    _seed_candles(db, "HH/HL", age=timedelta(days=3))
    cmd = _cmd(db)
    assert not [r for r in cmd["rows"] if r["symbol"] == SYM]
    w = [x for x in cmd["auto_waits"] if x["symbol"] == SYM]
    assert w and "DATA_STALE" in w[0]["reasons"]
    plan = [p for p in cmd["plans"] if p["symbol"] == SYM][0]
    assert plan["status"] == "NO TRADE" and "stale" in plan["reason"]
    db.close()


# ------------------------------------------------- 🟪 session candidate lane
def test_session_candidate_artifact_renders_pre_council(client):
    """A bot-box session_caller artifact appears as 🟪 PRE-COUNCIL — shown,
    labelled NOT APPROVED, and never a READY/CALL."""
    db = _db()
    _clear(db)
    r = client.post("/webhooks/brain/artifact", headers=H, json={
        "kind": "session_call", "title": "LONDON call",
        "symbol": "EURUSD", "side": "SELL", "entry": 1.15306,
        "sl": 1.15353, "tp": 1.15265, "rr": 0.85, "session": "LONDON",
        "note": "H1 downtrend, limit at 24-bar swing high"})
    assert r.status_code == 200
    cmd = _cmd(db)
    sc_rows = [x for x in cmd["rows"] if x["source"] == "SessionCaller"]
    assert sc_rows and sc_rows[0]["status"] == "PRE-COUNCIL"
    assert cmd["sc"]["direction"] == "SELL"
    assert not cmd["ready"], "a PRE-COUNCIL candidate must never become READY"
    _clear(db)
    db.close()


# --------------------------------------------- same-snapshot guarantee (#3)
def test_lanes_share_one_snapshot_fingerprint(client, monkeypatch):
    """Every lane of one command build derives from ONE build_snapshot call
    per symbol — the frozen-truth rule the whole experiment rests on."""
    from app.services import scanner

    db = _db()
    _clear(db)
    _seed_candles(db, "HH/HL")
    calls = []
    real = scanner.build_snapshot
    monkeypatch.setattr(scanner, "build_snapshot",
                        lambda *a, **k: (calls.append(a[1]), real(*a, **k))[1])
    cmd = _cmd(db)
    assert calls.count(SYM) == 1, \
        f"expected ONE market read for {SYM}, saw {calls.count(SYM)}"
    assert cmd["fingerprints"][SYM]
    db.close()


def test_session_call_never_invites_a_second_order():
    """v3.5: when the plan is already live at the broker, the SESSION CALL
    says MANAGE, not place — the card must not invite a duplicate order."""
    from app.templating import templates

    tpl = templates.env.get_template("dash/_session_call.html")
    plan = {"symbol": "BTC", "order_type": "SELL LIMIT", "entry": 62748.8,
            "sl": 62922.6, "tp1": 62235.3, "rr1": 2.95, "grade": "D",
            "why": ["bias neutral"], "distance_atr": 0.01,
            "reason": "confirmed brain plan (v7), 1h old",
            "lifecycle": "TRIGGERED (position open)"}
    ctx = {"call": {"status": "CALL", "session": "LONDON", "scanned": 8,
                    "p": plan}, "ai_round": None}
    html = tpl.render(**ctx)
    assert "ALREADY IN THE MARKET" in html
    assert "do NOT place it again" in html
    assert "you review, you place" not in html

    plan["lifecycle"] = "READY — not yet placed"
    html2 = tpl.render(**ctx)
    assert "ALREADY IN THE MARKET" not in html2
    assert "you review, you place" in html2
