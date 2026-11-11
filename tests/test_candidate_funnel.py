"""v3.6 PRE-COUNCIL candidate lane — CANDIDATE → COUNCIL → CALL → OUTCOME.

Locked user decisions proved here: the two cards are separate events and
BOTH render together; a candidate is never a production order; the funnel
counts generated/approved/rejected/conversion; a REJECTED candidate is
still scored so "would it have worked?" is answerable; the ALREADY IN THE
MARKET protection stays."""
import time
from datetime import timedelta

H = {"X-Brain-Secret": "test-brain-secret"}


def _post_candidate(client, symbol="US100", side="BUY", entry=30026.9,
                    sl=29996.8, tp=30052.5, rr=0.85):
    r = client.post("/webhooks/brain/artifact", headers=H, json={
        "kind": "session_call", "system": "session_caller", "symbol": symbol,
        "side": side, "entry": entry, "sl": sl, "tp": tp, "rr": rr,
        "session": "LONDON", "note": "H1 uptrend, limit at 24-bar swing low"})
    assert r.status_code == 200
    return r


def _cleanup(db, symbols):
    from app.models.trading import BrainArtifact, SessionCandidate, Signal

    for sym in symbols:
        db.query(SessionCandidate).filter_by(symbol=sym).delete()
        db.query(Signal).filter(Signal.symbol == sym).delete()
    db.query(BrainArtifact).filter(BrainArtifact.kind == "session_call").delete()
    db.commit()


def test_candidate_captured_once_and_never_a_production_order(client):
    """Capture is idempotent, and the candidate is recorded in its OWN
    table — it never becomes a Signal (production row)."""
    from app.database import SessionLocal
    from app.models.trading import SessionCandidate, Signal
    from app.services.candidates import materialize

    db = SessionLocal()
    _cleanup(db, ["CANDA"])
    _post_candidate(client, symbol="CANDA")
    assert materialize(db) == 1
    assert materialize(db) == 0                    # idempotent re-capture
    c = db.query(SessionCandidate).filter_by(symbol="CANDA").one()
    assert c.direction == "BUY" and c.council_status == "PENDING"
    assert c.outcome == "PENDING" and c.source == "session_caller"
    # The candidate is NOT a production signal.
    assert db.query(Signal).filter_by(symbol="CANDA").count() == 0
    _cleanup(db, ["CANDA"])
    db.close()


def test_council_verdict_links_and_rejected_is_still_scored(client):
    """APPROVED/REJECTED come from the matching brain decision; a rejected
    candidate is still resolved on its own levels so 'would it have
    worked?' has an answer. The veto itself is never overridden."""
    from app.database import SessionLocal
    from app.models.trading import Signal, SessionCandidate
    from app.models.user import utcnow
    from app.services.candidates import evaluate, link_council, materialize

    db = SessionLocal()
    _cleanup(db, ["CANDB", "CANDC"])
    # Candidate B -> council REJECTED, but price would have hit TP1 (+2R).
    past = utcnow().replace(second=0, microsecond=0) - timedelta(hours=26)
    _post_candidate(client, symbol="CANDB", entry=100.0, sl=95.0, tp=110.0)
    materialize(db)
    cb = db.query(SessionCandidate).filter_by(symbol="CANDB").one()
    cb.created_at = past
    db.add(Signal(signal_id="CAND-REJ-1", system="v18", symbol="CANDB",
                  tf="15m", direction="BUY", entry=100.0, sl=95.0, tp1=110.0,
                  status="rejected", reason="council veto: Scout",
                  created_at=past + timedelta(minutes=3), raw_payload={}))
    db.commit()
    assert link_council(db) >= 1
    db.refresh(cb)
    assert cb.council_status == "REJECTED" and "Scout" in cb.council_reason

    epoch = int(past.timestamp())
    client.post("/webhooks/brain/candles", headers=H, json={
        "symbol": "CANDB", "tf": "15m", "candles": [
            {"ts": epoch + 900, "o": 101, "h": 102, "l": 99.5, "c": 101, "v": 100},
            {"ts": epoch + 1800, "o": 101, "h": 111, "l": 100.5, "c": 110.5, "v": 100}]})
    evaluate(db)
    db.refresh(cb)
    assert cb.outcome == "TP1" and cb.outcome_r == 2.0   # would have worked

    # Candidate C -> council APPROVED (entry within tolerance).
    _post_candidate(client, symbol="CANDC", entry=200.0, sl=195.0, tp=210.0)
    materialize(db)
    cc = db.query(SessionCandidate).filter_by(symbol="CANDC").one()
    db.add(Signal(signal_id="CAND-APP-1", system="v18", symbol="CANDC",
                  tf="15m", direction="BUY", entry=200.2, sl=195.0, tp1=210.0,
                  status="approved", created_at=utcnow(), raw_payload={}))
    db.commit()
    link_council(db)
    db.refresh(cc)
    assert cc.council_status == "APPROVED" and cc.council_signal_id is not None
    _cleanup(db, ["CANDB", "CANDC"])
    db.close()


def test_funnel_counts_conversion_with_sample_labels(client):
    """generated / approved / rejected / conversion — the numbers the two
    cards exist to produce, with Evidence-Law honesty on small n."""
    from app.database import SessionLocal
    from app.models.trading import SessionCandidate
    from app.services.candidates import funnel_stats

    db = SessionLocal()
    _cleanup(db, ["CANDD"])
    for i, status in enumerate(("APPROVED", "REJECTED", "REJECTED", "PENDING")):
        db.add(SessionCandidate(symbol="CANDD", direction="BUY", entry=10.0 + i,
                                sl=9.0, tp1=12.0, council_status=status))
    db.commit()
    f = funnel_stats(db)
    assert f["generated"] >= 4 and f["approved"] >= 1 and f["rejected"] >= 2
    assert f["awaiting"] >= 1
    assert f["conversion_pct"] is not None and f["decided"] >= 3
    assert f["verdict"] in ("LOW SAMPLE", "MODERATE SAMPLE", "INSUFFICIENT DATA", "")
    _cleanup(db, ["CANDD"])
    db.close()


def test_no_council_response_is_said_out_loud():
    """Silence is a state, not an approval — after the window a candidate
    the council never answered reads NO_RESPONSE."""
    from app.database import SessionLocal
    from app.models.trading import SessionCandidate
    from app.models.user import utcnow
    from app.services.candidates import COUNCIL_WINDOW_H, link_council

    db = SessionLocal()
    _cleanup(db, ["CANDE"])
    old = SessionCandidate(symbol="CANDE", direction="SELL", entry=50.0,
                           sl=51.0, tp1=48.0,
                           created_at=utcnow() - timedelta(hours=COUNCIL_WINDOW_H + 1))
    db.add(old)
    db.commit()
    link_council(db)
    db.refresh(old)
    assert old.council_status == "NO_RESPONSE"
    _cleanup(db, ["CANDE"])
    db.close()


def test_both_cards_render_together_and_candidate_never_replaces_call():
    """THE locked requirement: when a production call exists AND a
    candidate exists, BOTH cards render — the candidate is never hidden,
    never merged, and never described as a call."""
    from app.templating import templates

    tpl = templates.env.get_template("dash/_session_call.html")
    call_plan = {"symbol": "BTC", "order_type": "SELL LIMIT", "entry": 62748.8,
                 "sl": 62922.6, "tp1": 62235.3, "rr1": 2.95, "grade": "D",
                 "why": ["bias neutral"], "distance_atr": 0.01,
                 "reason": "confirmed brain plan (v7), 1h old",
                 "lifecycle": "TRIGGERED (position open)"}
    cand = {"symbol": "US100", "direction": "BUY", "entry": 30026.9,
            "sl": 29996.8, "tp1": 30052.5, "rr": 0.85, "note": "H1 uptrend",
            "session": "LONDON", "source": "session_caller",
            "council": "PENDING", "council_reason": "", "outcome": "PENDING",
            "outcome_r": None, "age_min": 12}
    funnel = {"days": 30, "generated": 9, "approved": 3, "rejected": 5,
              "no_response": 1, "awaiting": 0, "conversion_pct": 37.5,
              "conversion_ci": (13.7, 69.4), "decided": 8,
              "verdict": "LOW SAMPLE",
              "rejected_stats": {"n_scored": 4, "wr": 50.0, "expectancy_r": 0.25}}
    html = tpl.render(call={"status": "CALL", "session": "LONDON",
                            "scanned": 8, "p": call_plan},
                      candidate=cand, cand_funnel=funnel, ai_round=None)

    # Both cards present, both events readable.
    assert "SESSION CANDIDATE" in html and "PRE-COUNCIL — NOT A CALL" in html
    assert "SESSION CALL" in html
    assert "US100" in html and "BTC" in html
    # The candidate is framed as research, never as a production order.
    assert "never a production order" in html
    assert "never replaces the Session Call" in html
    # The funnel measurement the cards exist for.
    assert "9</b> generated" in html and "conversion" in html
    assert "would they have worked?" in html
    # v3.5 protection survives.
    assert "ALREADY IN THE MARKET" in html and "do NOT place it again" in html

    # A candidate with NO production call still shows, beside the WAIT box.
    html2 = tpl.render(call={"status": "WAIT", "session": "LONDON", "scanned": 8},
                       candidate=cand, cand_funnel=funnel, ai_round=None)
    assert "SESSION CANDIDATE" in html2 and "WAIT" in html2
    # And no candidate ⇒ no invented card.
    html3 = tpl.render(call={"status": "WAIT", "session": "LONDON", "scanned": 8},
                       candidate=None, cand_funnel=None, ai_round=None)
    assert "SESSION CANDIDATE" not in html3


def test_planner_page_shows_candidate_card(admin_client, client):
    """End to end: an artifact posted by the bot box surfaces as the
    PRE-COUNCIL card on the live planner page."""
    from app.database import SessionLocal

    db = SessionLocal()
    _cleanup(db, ["CANDF"])
    db.close()
    _post_candidate(client, symbol="CANDF", side="SELL", entry=1.2345,
                    sl=1.2400, tp=1.2200)
    page = admin_client.get("/planner")
    assert page.status_code == 200
    assert "SESSION CANDIDATE" in page.text
    assert "PRE-COUNCIL" in page.text
    assert "CANDF" in page.text
    db = SessionLocal()
    _cleanup(db, ["CANDF"])
    db.close()


def test_exact_id_join_beats_price_guessing(client):
    """v3.7: the bot mints one id (SC-...) used as the artifact's
    pine_signal_id AND the council payload's signal_id — the join is exact,
    never a price heuristic, and a wrong-price decision no longer steals
    the candidate."""
    from app.database import SessionLocal
    from app.models.trading import SessionCandidate, Signal
    from app.models.user import utcnow
    from app.services.candidates import link_council, materialize

    db = SessionLocal()
    _cleanup(db, ["CANDG", "CANDH"])
    sc_id = "SC-BUY-20260814131138"
    client.post("/webhooks/brain/artifact", headers=H, json={
        "kind": "session_call", "system": "session_caller", "symbol": "CANDG",
        "side": "BUY", "entry": 100.0, "sl": 95.0, "tp": 110.0,
        "session": "NEW YORK", "pine_signal_id": sc_id})
    materialize(db)
    c = db.query(SessionCandidate).filter_by(symbol="CANDG").one()

    # A same-symbol/direction decision at a DIFFERENT price must not match.
    db.add(Signal(signal_id="OTHER-1", system="v18", symbol="CANDG", tf="15m",
                  direction="BUY", entry=140.0, sl=130.0, tp1=160.0,
                  status="approved", created_at=utcnow(), raw_payload={}))
    db.commit()
    link_council(db)
    db.refresh(c)
    assert c.council_status == "PENDING"          # id join: no false positive

    # The real council decision carries the same id -> exact match.
    db.add(Signal(signal_id=sc_id, system="v18", symbol="CANDG", tf="15m",
                  direction="BUY", entry=100.0, sl=95.0, tp1=110.0,
                  status="rejected", reason="council veto: Quant",
                  created_at=utcnow(), raw_payload={"pine_signal_id": sc_id}))
    db.commit()
    link_council(db)
    db.refresh(c)
    assert c.council_status == "REJECTED"
    assert sc_id[:8] in c.council_reason and "Quant" in c.council_reason

    # Mirrored-only id (signal_id differs, raw_payload carries it) also joins.
    client.post("/webhooks/brain/artifact", headers=H, json={
        "kind": "session_call", "system": "session_caller", "symbol": "CANDH",
        "side": "SELL", "entry": 50.0, "sl": 52.0, "tp": 46.0,
        "pine_signal_id": "SC-SELL-2026081413"})
    materialize(db)
    ch = db.query(SessionCandidate).filter_by(symbol="CANDH").one()
    db.add(Signal(signal_id="MINTED-XYZ", system="v18", symbol="CANDH", tf="15m",
                  direction="SELL", entry=50.0, sl=52.0, tp1=46.0,
                  status="approved", created_at=utcnow(),
                  raw_payload={"pine_signal_id": "SC-SELL-2026081413"}))
    db.commit()
    link_council(db)
    db.refresh(ch)
    assert ch.council_status == "APPROVED"
    _cleanup(db, ["CANDG", "CANDH"])
    db.query(Signal).filter_by(signal_id="OTHER-1").delete()
    db.commit()
    db.close()


def test_wait_box_explains_where_every_market_stopped():
    """v3.15: a WAIT SESSION CALL must say WHY — the first blocking gate
    per market, counted. Without it the box looked like a dead page."""
    from app.routers.planner import build_session_call
    from app.templating import templates

    plans = [
        {"symbol": "GOLD", "status": "NO TRADE",
         "gates": [{"gate": "DATA", "ok": True, "first_block": False},
                   {"gate": "APPROVED", "ok": False, "first_block": True}]},
        {"symbol": "BTC", "status": "NO TRADE",
         "gates": [{"gate": "APPROVED", "ok": False, "first_block": True}]},
        {"symbol": "ETH", "status": "WAIT",
         "gates": [{"gate": "PLAN_FRESH", "ok": False, "first_block": True}]},
    ]
    call = build_session_call(plans, [], "NEW YORK")
    assert call["status"] == "WAIT" and call["scanned"] == 3
    blocks = dict(call["blocks"])
    assert blocks["council rejected"] == 2 and blocks["plan expired"] == 1

    html = templates.env.get_template("dash/_session_call.html").render(
        call=call, candidate=None, cand_funnel=None, ai_round=None)
    assert "Where they stopped" in html
    assert "council rejected" in html and "plan expired" in html

    # A real CALL keeps its own shape — no block summary needed.
    ready = [{"symbol": "GOLD", "order_type": "BUY LIMIT", "entry": 4000.0,
              "sl": 3990.0, "tp1": 4020.0, "why": [], "reason": "x",
              "lifecycle": "READY — not yet placed"}]
    assert build_session_call(plans, ready, "NEW YORK")["status"] == "CALL"


def test_times_are_stated_in_utc_and_local_without_ambiguity():
    """v3.18: a frozen AI rationale ("UoM in 59min") read as a claim about
    NOW when only a relative age was shown, and UTC cards read as "late"
    against a local wall clock. Both are stated explicitly now."""
    from datetime import timezone as _tz
    from types import SimpleNamespace

    from app.models.user import utcnow
    from app.templating import in_tz, templates

    # The filter adds the local reading; it never guesses an unknown zone.
    from zoneinfo import ZoneInfo

    t = utcnow().replace(hour=13, minute=5, tzinfo=_tz.utc)
    local = t.astimezone(ZoneInfo("Europe/Warsaw")).strftime("%H:%M")   # 15:05 in summer, 14:05 in winter — the zone decides, not the test
    assert in_tz(t, "Europe/Warsaw") == local
    assert in_tz(t, "UTC") == "" and in_tz(t, None) == ""
    assert in_tz(t, "Not/AZone") == ""                 # unknown -> silent

    tpl = templates.env.get_template("dash/_session_call.html")
    ai = {"status": "OK", "symbol": "SILVER", "decision": "WAIT",
          "rationale": "UoM releases in 59min", "grounding": "GROUNDED",
          "age_min": 60, "ts": t, "entry": None, "sl": None, "tp1": None}
    html = tpl.render(call={"status": "WAIT", "session": "NEW YORK", "scanned": 8},
                      candidate=None, cand_funnel=None, ai_round=ai,
                      user=SimpleNamespace(timezone="Europe/Warsaw"))
    assert "UTC" in html and "your local (Europe/Warsaw)" in html
    assert "13:05 UTC" in html and f"{local} local" in html   # the round's stamp
    assert "was true THEN" in html                         # frozen, not now

    # No timezone set -> says so, never invents an offset.
    html2 = tpl.render(call={"status": "WAIT", "session": "NEW YORK", "scanned": 8},
                       candidate=None, cand_funnel=None, ai_round=ai,
                       user=SimpleNamespace(timezone="UTC"))
    assert "set your timezone in Settings" in html2
