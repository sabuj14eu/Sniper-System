"""v5.139 — economic-event reactions v2 and the news_evidence flow.

The laws under test:
- a row is written only after release + 240 min + settle, from closed bars;
  the base is the last bar closed at or before the release (no look-ahead);
- a 5-minute return needs 1m/5m bars; with 15m bars it is MISSING, never
  approximated;
- one row per (event, asset, ruleset), never re-measured;
- overlapping releases are stored with overlap_n and excluded from statistics;
- an unverified actual never enters a surprise bucket;
- the ladder word carries its n: RECORDED → PRELIMINARY → VALIDATED → TRADING-USEFUL;
- the conventions are asserted per family and asset;
- v7's news_evidence flows writer → mirror → reader when present, and the
  reader names the gate order when the organ's siblings are present without it.
"""
from datetime import datetime, timedelta, timezone

from app.database import SessionLocal
from app.models.user import utcnow

H = {"X-Brain-Secret": "test-brain-secret"}
UTC = timezone.utc
T0 = datetime(2026, 3, 11, 12, 30, tzinfo=UTC)        # a CPI-like release, far from other tests' rows


def _bars(db, symbol, tf, start, minutes, price_fn, spread=0.2):
    from app.models.trading import Candle

    step = {"1m": 1, "5m": 5, "15m": 15}[tf]
    rows = []
    t = start
    i = 0
    while t < start + timedelta(minutes=minutes):
        p = price_fn(i)
        rows.append(Candle(symbol=symbol, tf=tf, ts=t, open=p, high=p * 1.001, low=p * 0.999, close=p,
                           volume=1.0, spread=spread))
        t += timedelta(minutes=step)
        i += step
    db.add_all(rows)
    db.commit()


def _event(db, title, when, actual="", previous="", forecast="", currency="USD"):
    from app.models.trading import EconomicEvent

    e = EconomicEvent(title=title, impact="high", currency=currency, affected_symbols=["GOLD"],
                      expected=forecast, previous=previous, actual=actual, event_time=when)
    db.add(e)
    db.commit()
    return e


def _clean(db, symbols, titles):
    from app.models.trading import Candle, EconomicEvent, MacroReaction

    for s in symbols:
        db.query(Candle).filter(Candle.symbol == s).delete()
    for t in titles:
        ids = [e.id for e in db.query(EconomicEvent).filter(EconomicEvent.title == t).all()]
        if ids:
            db.query(MacroReaction).filter(MacroReaction.event_id.in_(ids)).delete(synchronize_session=False)
        db.query(EconomicEvent).filter(EconomicEvent.title == t).delete()
    db.commit()


def test_families_and_conventions_are_asserted():
    from app.services.macro_reactions import expected_direction, family_of

    assert family_of("Core CPI m/m") == "CORE_CPI" and family_of("CPI y/y") == "CPI"
    assert family_of("ADP Non-Farm Employment Change") == "ADP" and family_of("Non-Farm Employment Change") == "NFP"
    assert family_of("Unemployment Claims") == "CLAIMS" and family_of("FOMC Statement") == "FOMC"
    assert family_of("ISM Manufacturing PMI") == "PMI" and family_of("Visitor Arrivals m/m") is None
    assert expected_direction("CPI", "HIGHER", "GOLD") == -1 and expected_direction("CPI", "HIGHER", "DXY") == +1
    assert expected_direction("CLAIMS", "HIGHER", "GOLD") == +1          # weaker labour → gold up by convention
    assert expected_direction("FOMC", "HIGHER", "GOLD") == 0 and expected_direction("CPI", "INLINE", "GOLD") == 0


def test_a_window_is_measured_from_closed_bars_only_after_it_closes(client):
    from app.services.macro_reactions import measure

    db = SessionLocal()
    sym = "ZRGOLD"
    try:
        _clean(db, [sym], ["CPI m/m ZR1"])
        # 1m bars from T0-60m to T0+245m: 100 before, then a 0.1 % jump up at the release and a drift down
        def px(i):
            m = i - 60
            if m < 0:
                return 100.0
            return 100.1 - 0.0005 * m
        _bars(db, sym, "1m", T0 - timedelta(minutes=60), 305, px)
        e = _event(db, "CPI m/m ZR1", T0, previous="0.2%", forecast="0.3%")
        facts = {"actual": 0.5, "consensus": 0.3, "previous": 0.2, "validated": True, "surprise_z": 1.2,
                 "measure": "cpi m/m", "period_kind": "m/m", "actual_source": "FRED:CPIAUCSL"}
        assert measure(db, e, sym, facts, now=T0 + timedelta(minutes=100)) is None     # window open
        r = measure(db, e, sym, facts, now=T0 + timedelta(minutes=260))
        assert r is not None and r.tf_used == "1m" and r.base_price == 100.0
        assert r.base_at == T0 - timedelta(minutes=1)                                   # last bar CLOSED at T0
        assert r.ret_5 is not None and abs(r.ret_5 - ((100.1 - 0.0005 * 4) / 100 - 1) * 100) < 1e-6
        assert r.ret_240 is not None and r.ret_240 < r.ret_5                            # drifted down
        assert r.max_up_240 is not None and r.max_up_240 > 0 and r.max_down_240 is not None
        assert r.coverage == "FULL" and r.missing == [] and r.bars_in_window == 240
        assert r.surprise == 0.2 and r.surprise_sign == "HIGHER" and r.validated is True
        assert r.family == "CPI" and r.session and r.atr_pre_pct is not None and r.spread_pre == 0.2
    finally:
        _clean(db, [sym], ["CPI m/m ZR1"])
        db.close()


def test_fifteen_minute_bars_leave_the_five_minute_return_missing(client):
    from app.services.macro_reactions import measure

    db = SessionLocal()
    sym = "ZRSILV"
    try:
        _clean(db, [sym], ["Core PCE Price Index m/m ZR2"])
        _bars(db, sym, "15m", T0 - timedelta(minutes=120), 390, lambda i: 50.0 + (0.01 if i >= 120 else 0))
        e = _event(db, "Core PCE Price Index m/m ZR2", T0)
        r = measure(db, e, sym, {"actual": None, "consensus": None, "previous": None, "validated": False},
                    now=T0 + timedelta(minutes=300))
        assert r.tf_used == "15m" and r.ret_5 is None and r.ret_15 is not None and r.ret_240 is not None
        assert r.coverage == "PARTIAL" and any("ret_5" in m for m in r.missing)
        assert r.surprise is None and r.surprise_sign == "UNKNOWN" and r.validated is False
    finally:
        _clean(db, [sym], ["Core PCE Price Index m/m ZR2"])
        db.close()


def test_record_all_is_idempotent_marks_overlap_and_the_analysis_excludes_it(client, monkeypatch):
    from app.models.trading import MacroReaction
    from app.services import macro_reactions as mr

    db = SessionLocal()
    syms = ["GOLD", "DXY"]
    titles = ["CPI m/m ZR3", "Unemployment Claims ZR3", "Retail Sales m/m ZR4"]
    try:
        _clean(db, syms, titles)
        now = T0 + timedelta(days=30)
        for s in syms:
            _bars(db, s, "5m", T0 - timedelta(hours=2), 24 * 60 * 9, lambda i: 100.0 + 0.001 * i)
        e1 = _event(db, "CPI m/m ZR3", T0, actual="0.5%", previous="0.2%", forecast="0.3%")
        e2 = _event(db, "Unemployment Claims ZR3", T0, actual="210K", previous="205K", forecast="200K")  # same minute: overlap
        e3 = _event(db, "Retail Sales m/m ZR4", T0 + timedelta(days=7), actual="0.4%", previous="0.1%", forecast="0.2%")
        # facts from the feed's own actual (validated) — bypass FRED lookups for determinism
        monkeypatch.setattr(mr, "_facts_for", lambda db_, e, now_: {
            "actual": float(e.actual.rstrip("%K")), "consensus": float(e.expected.rstrip("%K")),
            "previous": float(e.previous.rstrip("%K")), "validated": True, "surprise_z": None,
            "measure": e.title.lower(), "period_kind": "m/m", "actual_source": "calendar feed"})
        res = mr.record_all(db, now=now, lookback_days=60, assets=("GOLD", "DXY"))
        mine = db.query(MacroReaction).filter(MacroReaction.event_id.in_([e1.id, e2.id, e3.id])).all()
        assert len(mine) == 6 and res["written"] >= 6
        by = {(r.event_id, r.asset): r for r in mine}
        assert by[(e1.id, "GOLD")].overlap_n == 1 and e2.id in by[(e1.id, "GOLD")].overlap_ids
        assert by[(e3.id, "GOLD")].overlap_n == 0
        again = mr.record_all(db, now=now, lookback_days=60, assets=("GOLD", "DXY"))
        assert db.query(MacroReaction).filter(MacroReaction.event_id.in_([e1.id, e2.id, e3.id])).count() == 6
        assert again["written"] == 0 or all(k not in ("CPI", "CLAIMS", "RETAIL") for k in again["by_family"])
        a = mr.analysis(db, "GOLD", now=now)
        fams = {f["family"]: f for f in a["families"]}
        assert "RETAIL" in fams and "CPI" not in fams                      # the overlapping afternoon is excluded
        assert a["excluded_overlap"] >= 2
        retail = {b["sign"]: b for b in fams["RETAIL"]["buckets"]}["HIGHER"]
        assert retail["all"]["n"] == 1 and retail["status"] == "RECORDED"
        assert retail["expected"] == -1 and retail["all"]["hit_60_pct"] == 0          # it rose: against convention
        assert retail["confirmation"]["DXY"]["n"] == 1 and retail["confirmation"]["DXY"]["pct"] == 100
        s = mr.summary(db)
        assert s["by_asset"].get("GOLD", 0) >= 3 and s["overlapping"] >= 4
    finally:
        _clean(db, syms, titles)
        db.close()


def test_the_ladder_needs_a_holdout_and_an_unverified_actual_is_never_bucketed():
    from types import SimpleNamespace

    from app.services.macro_reactions import HOLDOUT_N, _bucket_stats, _ladder

    def row(ret60, ret240, up=0.3, down=-0.3, atr=0.1):
        return SimpleNamespace(ret_5=ret60 / 4, ret_15=None, ret_30=None, ret_60=ret60, ret_240=ret240,
                               max_up_240=up, max_down_240=down, atr_pre_pct=atr, spread_pre=0.1, base_price=100.0)
    good = [row(-0.3, -0.5) for _ in range(30)]
    s_all = _bucket_stats(good, -1)
    assert s_all["hit_60_pct"] == 100 and s_all["continuation_pct"] == 100 and s_all["adverse_first_pct"] == 100
    assert s_all["mfe_240_mean"] == 0.3 and s_all["mae_240_mean"] == 0.3
    assert _ladder({"n": 2, "hit_60_pct": 100}, {"n": 0}, 0.1)[0] == "RECORDED"
    assert _ladder({"n": 10, "hit_60_pct": 70}, {"n": 3, "hit_60_wilson_low": 29.0, "hit_60_pct": 100}, 0.1)[0] == "PRELIMINARY"
    hold = _bucket_stats([row(-0.3, -0.5) for _ in range(HOLDOUT_N)], -1)
    status, why = _ladder({"n": 80, "hit_60_pct": 70}, hold, 0.05)
    assert status == "TRADING-USEFUL" and "twice the spread cost" in why
    status, why = _ladder({"n": 80, "hit_60_pct": 70}, hold, 0.2)
    assert status == "VALIDATED"
    status, _ = _ladder({"n": 80, "hit_60_pct": 40}, hold, 0.05)        # search disagrees with holdout
    assert status == "PRELIMINARY"


def test_feed_page_and_safety(client, user_client):
    from app.main import app

    page = user_client.get("/macro").text
    assert "Historical evidence" in page and "RECORDED → PRELIMINARY → VALIDATED → TRADING-USEFUL" in page
    assert client.get("/api/v1/macro/reactions").status_code == 401
    r = client.get("/api/v1/macro/reactions?asset=GOLD", headers=H)
    assert r.status_code == 200 and r.json()["analysis"]["asset"] == "GOLD" and "summary" in r.json()
    assert client.get("/api/v1/macro/reactions?asset=NOPE", headers=H).status_code == 404
    import inspect

    from app.services import macro_reactions

    text = inspect.getsource(macro_reactions)
    for banned in ("bridge", "dispatch(", "place_order", "executor_client", "mt5.", "planner"):
        assert banned not in text, banned
    for route in app.routes:
        if getattr(route, "path", "").startswith("/api/v1/macro"):
            assert (getattr(route, "methods", set()) or set()) <= {"GET", "HEAD"}


# ── the v7 news_evidence flow ──────────────────────────────────────────

def test_news_evidence_flows_from_a_v7_shaped_record_to_the_reader(client):
    """The record v7's core/v7_status.record_decision builds (read from the
    v7 repo on 2026-10-14) carries `news_evidence` only when the decision
    reached the evidence line; the platform stores the payload verbatim and
    the reader counts it when fresh and counts_for_alignment is true."""
    from app.models.trading import DecisionEvent
    from app.services.alignment import _news_evidence_scan

    db = SessionLocal()
    sym = "ZNEWSEV"
    try:
        db.query(DecisionEvent).filter(DecisionEvent.symbol == sym).delete()
        db.commit()
        now = utcnow()
        early = {"kind": "v7_decision", "ts": now.isoformat(), "symbol": sym, "direction": "SELL",
                 "status": "rejected", "reason": "grade C below floor", "route": "pine_mirror",
                 "sensor_system": "BSv18", "bot_version": "v7"}                       # rejected before the line
        r = client.post("/webhooks/brain/decision", headers=H, json=[early, early | {"ts": (now - timedelta(minutes=5)).isoformat(), "reason": "v4_rr below floor"}])
        assert r.status_code == 200 and r.json()["stored"] == 2
        scan = _news_evidence_scan(db, sym)
        assert scan["row"] is None and scan["scanned"] == 2 and scan["siblings"] == 2
        from app.services.alignment import evidence_alignment

        al = evidence_alignment(db, sym, now=now)
        src_ = next(s for s in al["sources"] if s["name"].startswith("macro pressure"))
        assert "rejected BEFORE the news-evidence line" in src_["why_not"]
        late = early | {"status": "ok", "reason": "", "ts": now.isoformat(),
                        "news_evidence": {"engine": "news-evidence-v1", "symbol": sym, "direction": "BEARISH",
                                          "counts_for_alignment": True, "as_of": now.isoformat(),
                                          "gate": {"mode": "observe"},
                                          "macro": {"event": "CPI", "event_class": "inflation", "surprise": "HOT",
                                                    "stance": "hawkish", "symbol_pressure": "down"}}}
        r = client.post("/webhooks/brain/decision", headers=H, json=late)
        assert r.status_code == 200 and r.json()["stored"] == 1
        scan = _news_evidence_scan(db, sym)
        assert scan["row"] is not None and scan["row"]["direction"] == "BEARISH"
        al = evidence_alignment(db, sym, now=now)
        src_ = next(s for s in al["sources"] if s["name"].startswith("macro pressure"))
        assert src_["direction"] == "BEARISH" and src_["counted"] is True
    finally:
        db.query(DecisionEvent).filter(DecisionEvent.symbol == sym).delete()
        db.commit()
        db.close()
