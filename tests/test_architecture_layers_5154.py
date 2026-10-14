"""v5.154 — Shyam's architecture order (2026-10-14): Layer B grade rules,
the Pine↔EA parity audit, the five explicit evidence-source states, and
the session-scoped quick-look card. Everything here is read-only."""
from datetime import datetime, timedelta, timezone

from app.database import SessionLocal

UTC = timezone.utc
H = {"X-Brain-Secret": "test-brain-secret"}


# ── Layer B: the grade is a pure function with testable rules ────────────
def _ev(**over):
    base = {"direction": "BUY", "fresh": True, "structure": "HH/HL", "entry_atr_away": 0.6, "sl_atr": 1.2,
            "spread_r": 0.05, "rr_tp1_net": 1.2, "rr_tp2_net": 2.0, "session": "LONDON", "volatility": "NORMAL",
            "news_risk": "LOW", "event_in_h": None, "calendar_known": True,
            "sources": {"pine": {"direction": "BUY", "fresh": True, "version": "18.13"},
                        "ea18": {"direction": "BUY", "fresh": True, "version": "18.12"}},
            "evidence": {"n": 120, "expectancy": 0.3, "wilson_low": 55.0, "status": "DEVELOPING"},
            "account": {"risk_ok": True, "duplicate": False, "opposite": False}}
    base.update(over)
    return base


def test_grade_vocabulary_has_explicit_testable_definitions():
    from app.services.setup_grade import grade

    g = grade(_ev())
    assert g["grade"] == "A+" and g["rule"] == "setup-grade-v1" and not g["failed"] and not g["unknown"]
    # agreement alone never makes an A+: the evidence cell must be at Evidence Law size
    g = grade(_ev(evidence={"n": 40, "expectancy": 0.2, "wilson_low": 48.0}))
    assert g["grade"] == "A" and "Evidence Law size" in g["why"]
    # n < 20 → not even A (B: observation)
    g = grade(_ev(evidence={"n": 12, "expectancy": 0.9}))
    assert g["grade"] == "B" and "evidence cell" in g["why"]
    # a mandatory fail is REJECT, named
    g = grade(_ev(rr_tp1_net=0.8))
    assert g["grade"] == "REJECT" and g["failed"] == ["net R:R to TP1"]
    assert grade(_ev(structure="LH/LL"))["grade"] == "REJECT"          # against structure
    assert grade(_ev(entry_atr_away=-0.3))["grade"] == "REJECT"        # stranded beyond the entry
    assert grade(_ev(entry_atr_away=3.5))["grade"] == "REJECT"         # not today's
    assert grade(_ev(sl_atr=0.4))["grade"] == "REJECT"                 # stop too tight
    assert grade(_ev(spread_r=0.3))["grade"] == "REJECT"               # spread eats the risk
    assert grade(_ev(news_risk="HIGH"))["grade"] == "REJECT"
    assert grade(_ev(event_in_h=0.5))["grade"] == "REJECT"
    assert grade(_ev(account={"risk_ok": True, "duplicate": True, "opposite": False}))["grade"] == "REJECT"
    # UNKNOWN is insufficient, stale or contradictory — never converted into a grade or a REJECT
    assert grade(_ev(fresh=None))["grade"] == "UNKNOWN"
    assert grade(_ev(structure="UNKNOWN"))["grade"] == "UNKNOWN"
    assert grade(_ev(news_risk="UNKNOWN"))["grade"] == "UNKNOWN"
    assert grade(_ev(spread_r=None))["grade"] == "UNKNOWN"
    assert grade(_ev(calendar_known=False))["grade"] == "UNKNOWN"
    g = grade(_ev(sources={"pine": {"direction": "BUY", "fresh": True}, "ea18": {"direction": "SELL", "fresh": True}}))
    assert g["grade"] == "UNKNOWN" and g["sources"]["contradictory"] is True
    # a disagreeing source that is STALE does not contradict; it is silent
    g = grade(_ev(sources={"pine": {"direction": "BUY", "fresh": True}, "ea18": {"direction": "SELL", "fresh": False}}))
    assert g["grade"] == "A" and g["sources"]["silent"] == ["ea18"]
    # UNKNOWN wins over a mandatory fail: nothing is graded on evidence that cannot be read
    assert grade(_ev(fresh=None, rr_tp1_net=0.5))["grade"] == "UNKNOWN"
    # every result shows its thresholds, invalidation conditions and authority
    assert g["thresholds"]["a_plus_cell_n"] == 100 and len(g["invalidation"]) >= 5 and "not a decision" in g["authority"]
    assert any(c["name"] == "session allowed" for c in g["a_conditions"])


# ── Layer A audit: Pine ↔ MT5 EA parity over stored rows ────────────────
def _post(client, **p):
    r = client.post("/webhooks/brain/signal", json=p, headers=H)
    assert r.status_code == 200, r.text
    return r


def test_parity_pairs_bars_classifies_mismatches_and_never_manufactures_a_pine_alert(client):
    from app.models.trading import Signal
    from app.services.source_parity import audit, unexplained

    db = SessionLocal()
    bar = datetime(2011, 3, 7, 13, 0, tzinfo=UTC)                     # a year no other test uses
    ids = []
    try:
        def pine(sid, **o):
            p = {"signal_id": sid, "system": "BSv18", "type": "SMART_SCALP", "signal": "BUY", "direction": "BUY",
                 "symbol": "OANDA:XAUUSD", "tf": "15", "entry": 2000.0, "sl": 1995.0, "tp1": 2010.0, "tp2": 2020.0,
                 "rr": 2.0, "grade": "A", "score": 8, "pine_ver": "18.13", "fired_at": int((bar + timedelta(minutes=15)).timestamp() * 1000),
                 "status": "pending", "pine_signal_id": sid}
            p.update(o); ids.append(p["signal_id"]); _post(client, **p)
        def ea(sid, **o):
            p = {"signal_id": sid, "system": "BS-MT5", "kind": "event", "event": "fired", "pine_ver": "18.12",
                 "signal": "SMART_SCALP", "direction": "BUY", "symbol": "XAUUSD", "tf": "15", "entry": 2000.2, "sl": 1995.0,
                 "tp": 2010.0, "grade": "A", "fired_at": int((bar + timedelta(hours=3, minutes=15)).timestamp() * 1000), "status": "pending"}
            p.update(o); ids.append(p["signal_id"]); _post(client, **p)
        # bar 1: both fired; EA clock +3h (class B), version differs (D), entry differs 1 bp (inside tolerance), tp2 absent (E)
        pine(f"SS-BUY-{bar:%Y%m%d%H%M%S}")
        ea("BSMT5-PAR-1")
        # bar 2: both fired, EA says SELL with the same levels → F (unexplained) on a different-feed pair → A/D
        b2 = bar + timedelta(hours=1)
        pine(f"SS-BUY-{b2:%Y%m%d%H%M%S}")
        ea("BSMT5-PAR-2", direction="SELL", fired_at=int((b2 + timedelta(hours=3, minutes=15)).timestamp() * 1000))
        # bar 3: Pine only (EA silent) · bar 4: EA only (Pine alert missing)
        b3, b4 = bar + timedelta(hours=2), bar + timedelta(hours=4)
        pine(f"SS-BUY-{b3:%Y%m%d%H%M%S}")
        ea("BSMT5-PAR-4", fired_at=int((b4 + timedelta(hours=3, minutes=15)).timestamp() * 1000))
        # the EA's placed/closed echoes update the same signal_id (ingest dedupe) — one witness per bar
        ea("BSMT5-PAR-4", event="placed", fired_at=int((b4 + timedelta(hours=3, minutes=15)).timestamp() * 1000))
        # the same Pine alert mirrored by the v7 arm is ONE alert, not two (v5.155)
        p3 = {"signal_id": f"v7-SS-BUY-{b3:%Y%m%d%H%M%S}", "system": "BSv7", "type": "SMART_SCALP", "signal": "BUY", "direction": "BUY",
              "symbol": "GOLD", "tf": "15", "entry": 2000.0, "sl": 1995.0, "tp1": 2010.0, "tp2": 2020.0, "rr": 2.0, "grade": "A",
              "pine_ver": "18.13", "fired_at": int((b3 + timedelta(minutes=15)).timestamp() * 1000), "status": "pending",
              "pine_signal_id": f"SS-BUY-{b3:%Y%m%d%H%M%S}"}
        ids.append(p3["signal_id"]); _post(client, **p3)
        rep = audit(db, symbols=("GOLD",), since=bar - timedelta(days=1), now=bar + timedelta(days=1))
        v = rep["verdicts"]["GOLD"]
        assert v["paired"] == 2 and v["pine_only"] == 1 and v["mt5_only"] == 1 and v["word"] == "DIVERGENT"
        assert v["pine"] == 3 and v["mt5"] == 3 and v["mt5_events"] == {"fired": 2, "placed": 1}   # the placed echo updated its row
        p1 = next(x for x in rep["pairs"] if x["bar"] == bar.isoformat())
        assert p1["skew_h"] == 3 and p1["classes"].get("B") == 1 and p1["classes"].get("D") == 1 and p1["classes"].get("E") == 2   # tp2 and score: one-sided
        assert p1["agree"] is True                                     # B/D/E only: the levels agree
        p2 = next(x for x in rep["pairs"] if x["bar"] == b2.isoformat())
        assert p2["agree"] is False and any(x["field"] == "direction" for x in rep["log"] if x["bar"] == b2.isoformat())
        un = unexplained(rep)
        assert un and all(x["class"] in ("A", "C", "F") for x in un)
        assert rep["unpaired_mt5"][0]["why"].startswith("no Pine alert on this bar")
        assert "never manufactured" in rep["note"]
        assert db.query(Signal).filter(Signal.signal_id.like("SS-BUY-2011%")).count() == 3   # nothing was invented
    finally:
        db.query(Signal).filter(Signal.signal_id.in_(ids)).delete(synchronize_session=False)
        db.commit(); db.close()


def test_parity_verdict_words_follow_the_evidence_law():
    from app.services.source_parity import VERIFIED_N, compare_pair

    p = {"symbol": "GOLD", "tf": 15, "bar": datetime(2011, 1, 1, tzinfo=UTC), "signal_id": "SS-BUY-1", "version": "18.13",
         "feed_symbol": "XAUUSD", "feed_prefix": "", "direction": "BUY", "family": "SMART_SCALP", "entry": 2000.0, "sl": 1995.0,
         "tp1": 2010.0, "tp2": 2020.0, "rr": 2.0, "grade": "A", "score": 8.0}
    m = {**p, "signal_id": "MT5-1", "sl": 1990.0}                      # same feed, same version, SL differs → C
    log = compare_pair(p, m, 0)
    assert [x["class"] for x in log] == ["C"] and log[0]["field"] == "sl"
    assert VERIFIED_N == 20


# ── the five explicit source states ──────────────────────────────────────
def test_evidence_sources_say_missing_never_relabel_and_the_page_shows_them(client, user_client):
    from app.models.trading import Signal
    from app.services.evidence_sources import report

    db = SessionLocal()
    now = datetime(2010, 6, 1, 12, tzinfo=UTC)
    ids = ["BSMT5-EV-5154-1"]
    try:
        _post(client, signal_id=ids[0], system="BS-MT5", kind="event", event="fired", pine_ver="18.12", signal="SMART_SCALP",
              direction="BUY", symbol="XAGUSD", tf="15", entry=30.0, sl=29.8, tp=30.4, grade="A",
              fired_at=int(now.timestamp() * 1000), status="pending")
        row = db.query(Signal).filter_by(signal_id=ids[0]).one()
        row.created_at = now - timedelta(hours=1)
        db.commit()
        rep = report(db, symbols=("SILVER",), now=now)
        e = rep["symbols"]["SILVER"]
        assert e["ea18"]["state"] == "AVAILABLE" and e["pine_alert"]["state"] == "MISSING"
        assert e["primary"].startswith("EA18 (labelled EA18, parity")       # never "PINE"
        assert e["parity"]["word"] in ("NOT COMPARABLE", "NO DATA", "UNVERIFIED", "DIVERGENT")
        assert "never manufactured" in rep["law"]
    finally:
        db.query(Signal).filter(Signal.signal_id.in_(ids)).delete(synchronize_session=False)
        db.commit(); db.close()
    page = user_client.get("/v7").text
    assert 'id="evidence-sources"' in page and "primary evidence" in page and "scripts.source_parity" in page
    r = client.get("/api/v1/sources/evidence", headers=H)
    assert r.status_code == 200 and "symbols" in r.json()
    r = client.get("/api/v1/sources/parity?days=5", headers=H)
    assert r.status_code == 200 and r.json()["rule"] == "source-parity-v1"
    assert client.get("/api/v1/sources/parity").status_code == 401


# ── the session-scoped quick-look card ───────────────────────────────────
def test_the_card_is_the_open_sessions_and_the_next_session_brings_a_new_one(client, user_client, monkeypatch):
    from app.models.platform import SystemSetting
    from app.services import session_cards as sc

    db = SessionLocal()
    day = datetime(2026, 9, 24, tzinfo=UTC)                           # a Thursday
    try:
        db.query(SystemSetting).filter(SystemSetting.key.like("session_cards:%")).delete(synchronize_session=False); db.commit()
        # London card written at 07:31; at 09:00 UTC London is open → it is THE card
        sc.sweep_cards(db, day.replace(hour=7, minute=31), builder=lambda d, n: [
            {"symbol": "GOLD", "ok": True, "behaviour": {"state": "TRENDING", "model": "pullback", "evidence": {"n": 0, "status": "INSUFFICIENT"}},
             "sides": {"SELL": {"word": "ALLOWED", "text": "t"}, "BUY": {"word": "AGAINST", "text": "t"}},
             "sell": {"order_type": "SELL LIMIT", "entry_txt": "100.00", "sl_txt": "101.00", "tp1_txt": "99.00", "tp2_txt": "98.00",
                      "gate": "VALID", "warn": "", "atr_away": 0.5, "lots_real": 0.1},
             "buy": {"order_type": "BUY LIMIT", "gate": "WATCH", "warn": ""}, "stops": {}}])
        cur = sc.current(db, day.replace(hour=9))
        assert cur["active"] == "LONDON" and cur["card"] and cur["card"]["cards"][0]["symbol"] == "GOLD" and cur["earlier"] == []
        # at 12:40 UTC New York is open, its card is not written yet → due note, London folds into "earlier"
        cur = sc.current(db, day.replace(hour=12, minute=40))
        assert cur["active"] == "NEW YORK" and cur["card"] is None and "12:30" in cur["due_note"] and "not been written" in cur["due_note"]
        assert [e["session"] for e in cur["earlier"]] == ["LONDON"]
        # the New York card arrives → it replaces the block; London stays folded
        sc.sweep_cards(db, day.replace(hour=12, minute=31), builder=lambda d, n: [])
        cur = sc.current(db, day.replace(hour=13))
        assert cur["active"] == "NEW YORK" and cur["card"] and cur["card"]["cards"] == [] and cur["earlier"][0]["session"] == "LONDON"
        # a weekend has no open session and says so
        assert sc.current(db, datetime(2026, 9, 26, 12, tzinfo=UTC))["active"] is None
        # the page renders ONE block from `current`
        monkeypatch.setattr(sc, "current", lambda db_, now_=None: {"rule": sc.RULE, "active": "LONDON", "card": None,
                                                                   "due_at": "x", "due_note": "LONDON card is written at 07:30 UTC",
                                                                   "session_open": day.replace(hour=7).isoformat(),
                                                                   "session_close": day.replace(hour=16).isoformat(), "earlier": []})
        page = user_client.get("/live").text
        assert "LONDON QUICK-LOOK CARD" in page and "valid this session only" in page and "written at 07:30" in page
    finally:
        db.query(SystemSetting).filter(SystemSetting.key.like("session_cards:%")).delete(synchronize_session=False)
        db.commit(); db.close()


def test_nothing_in_the_new_layers_can_reach_an_executor():
    import inspect

    from app.main import app
    from app.services import evidence_sources, setup_grade, source_parity

    for mod in (setup_grade, source_parity, evidence_sources):
        text = inspect.getsource(mod)
        for banned in ("dispatch(", "place_order", "executor_client", "mt5.", "FeatureFlag", "requests.post", "httpx"):
            assert banned not in text, (mod.__name__, banned)
    for route in app.routes:
        path = getattr(route, "path", "")
        if path.startswith("/api/v1/sources"):
            assert (getattr(route, "methods", set()) or set()) <= {"GET", "HEAD"}, path
