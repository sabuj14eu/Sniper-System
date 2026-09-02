"""v4.52 — the 12-item evidence-integrity order, pinned by test.

Scope of the order (and of this file): evidence transparency, NOT
strategy. Nothing here asserts a trading rule; every test proves that a
displayed number reproduces from stored data, that denominators are
explicit, that censored rows cannot leak into expectancy, and that the
contamination from the timestamp incident is COUNTED before anything is
concluded from the affected buckets.
"""
import time
from datetime import datetime, timedelta, timezone

H = {"X-Brain-Secret": "test-brain-secret"}
SYM = "EVIDSYM"


def _obs(symbol=SYM, engine="auto-v1", dist=4.0, outcome="TP1", r=1.5,
         decision="BUY", bias="bullish", created_at=None, entry=100.0,
         last_close=None, atr=None, evaluated_at="auto", tf="15m"):
    from app.models.trading import LaneObservation
    from app.models.user import utcnow

    now = utcnow()
    if evaluated_at == "auto":
        evaluated_at = None if outcome == "PENDING" else now
    if last_close is None or atr is None:
        # arithmetic-consistent defaults: |entry − ref| / ATR == dist
        atr = atr or 10.0
        last_close = entry + dist * atr
    return LaneObservation(
        symbol=symbol, engine=engine, tf=tf, lookback=40,
        bar_ts=now, created_at=created_at or now, decision=decision,
        entry=entry, sl=entry - 10, tp1=entry + 15, bias=bias,
        last_close=last_close, atr=atr, entry_dist_atr=dist,
        outcome=outcome, outcome_r=r, evaluated_at=evaluated_at)


def _cleanup(db, symbol=SYM):
    from app.models.trading import LaneObservation
    db.query(LaneObservation).filter_by(symbol=symbol).delete()
    db.commit()


# ---------------------------------------------------------------- item 5

def test_bucket_labels_carry_units_and_bounds():
    """The far bucket is '>3 ATR', never a bare '3 ATR' that reads as a
    value; every middle bucket names both bounds and the unit."""
    from app.services.desk import DIST_BUCKETS

    labels = [label for _, _, label in DIST_BUCKETS]
    assert labels == ["≤0.5 ATR", "0.5–1 ATR", "1–1.5 ATR",
                      "1.5–3 ATR", ">3 ATR"]


def test_bucket_assignment_boundaries():
    """Half-open [lo, hi): 0.5 belongs to '0.5–1 ATR', 3.0 to '>3 ATR'."""
    from app.services.evidence_integrity import _bucket_label

    assert _bucket_label(0.0) == "≤0.5 ATR"
    assert _bucket_label(0.49) == "≤0.5 ATR"
    assert _bucket_label(0.5) == "0.5–1 ATR"
    assert _bucket_label(1.0) == "1–1.5 ATR"
    assert _bucket_label(1.5) == "1.5–3 ATR"
    assert _bucket_label(3.0) == ">3 ATR"
    assert _bucket_label(7.2) == ">3 ATR"


# ---------------------------------------------------------------- item 6

def test_sample_strength_labels_are_informational():
    from app.services.evidence_integrity import sample_strength

    assert sample_strength(0) == "SMALL SAMPLE"
    assert sample_strength(49) == "SMALL SAMPLE"
    assert sample_strength(50) == "DEVELOPING SAMPLE"
    assert sample_strength(199) == "DEVELOPING SAMPLE"
    assert sample_strength(200) == "MEASURED SAMPLE"
    # and the Evidence-Law verdicts keep their own thresholds unchanged
    from app.services.stats import JUDGE_N, LOW_SAMPLE_N
    assert (LOW_SAMPLE_N, JUDGE_N) == (20, 100)


# ---------------------------------------------------------------- item 2

def test_funnel_separates_candidates_filled_nofill_resolved_pending(client):
    """The denominator, exactly: expectancy = Σ R over RESOLVED FILLED
    trades ÷ their count. A NO-FILL or PENDING row must change neither
    the numerator nor the denominator."""
    from app.database import SessionLocal
    from app.services.evidence_integrity import distance_funnel

    db = SessionLocal()
    _cleanup(db)
    db.add_all([
        _obs(dist=4.0, outcome="TP1", r=1.5),
        _obs(dist=4.1, outcome="SL", r=-1.0),
        _obs(dist=4.2, outcome="TIMEOUT", r=0.25),
        _obs(dist=4.3, outcome="NO-FILL", r=None),
        _obs(dist=4.4, outcome="PENDING", r=None),
    ])
    db.commit()
    far = next(b for b in distance_funnel(db)["buckets"]
               if b["label"] == ">3 ATR")
    # our five rows are guaranteed present; other tests may add more, so
    # isolate by engine-free assertions on the deltas being >= our seed
    assert far["candidates"] >= 5
    assert far["pending"] >= 1 and far["no_fill"] >= 1
    assert far["resolved"] >= 3

    # exact arithmetic on an isolated engine
    db.add_all([_obs(engine="swing-v1", dist=4.0, outcome="TP1", r=2.0),
                _obs(engine="swing-v1", dist=4.0, outcome="SL", r=-1.0),
                _obs(engine="swing-v1", dist=4.0, outcome="NO-FILL", r=None),
                _obs(engine="swing-v1", dist=4.0, outcome="PENDING", r=None)])
    db.commit()
    only = distance_funnel(db, engine="swing-v1")
    far = next(b for b in only["buckets"] if b["label"] == ">3 ATR")
    assert far["candidates"] == 4 and far["filled"] == 2
    assert far["no_fill"] == 1 and far["pending"] == 1
    assert far["resolved"] == 2 and far["wins"] == 1 and far["losses"] == 1
    # Σ(2.0, −1.0) / 2 — the NO-FILL and PENDING rows are in NEITHER side
    assert far["expectancy_r"] == 0.5
    assert far["fill_pct"] == round(2 / 3 * 100, 1)   # decided rows only
    assert "RESOLVED FILLED" in only["formula"]
    _cleanup(db)
    db.close()


def test_funnel_expectancy_immune_to_nofill_flood(client):
    """Regression lock on the exact failure the order names: flooding a
    bucket with no-fill candidates must not move its expectancy."""
    from app.database import SessionLocal
    from app.services.evidence_integrity import distance_funnel

    db = SessionLocal()
    _cleanup(db)
    db.add_all([_obs(engine="session-v1", dist=3.5, outcome="TP1", r=1.0),
                _obs(engine="session-v1", dist=3.5, outcome="SL", r=-1.0)])
    db.commit()
    before = next(b for b in distance_funnel(db, engine="session-v1")["buckets"]
                  if b["label"] == ">3 ATR")["expectancy_r"]
    db.add_all([_obs(engine="session-v1", dist=3.5, outcome="NO-FILL", r=None)
                for _ in range(10)])
    db.commit()
    after = next(b for b in distance_funnel(db, engine="session-v1")["buckets"]
                 if b["label"] == ">3 ATR")["expectancy_r"]
    assert before == after == 0.0
    _cleanup(db)
    db.close()


# ---------------------------------------------------------------- item 1

def test_contamination_counted_per_bucket_and_per_trend_split(client):
    from app.database import SessionLocal
    from app.services.evidence_integrity import (CONTAMINATION_START,
                                                 contamination_report)

    db = SessionLocal()
    _cleanup(db, "GOLD")
    _cleanup(db)
    inside = CONTAMINATION_START + timedelta(hours=2)
    outside = CONTAMINATION_START - timedelta(days=2)
    db.add_all([
        # contaminated: affected symbol, born inside the window
        _obs(symbol="GOLD", dist=4.0, bias="bullish", decision="BUY",
             created_at=inside),
        _obs(symbol="GOLD", dist=4.0, bias="bearish", decision="BUY",
             created_at=inside),                       # against-bias, dirty
        # clean: same symbol, born before the incident
        _obs(symbol="GOLD", dist=4.0, bias="bullish", decision="BUY",
             created_at=outside),
        # unaffected symbol born inside the window is NOT contaminated
        _obs(symbol=SYM, dist=4.0, bias="bullish", decision="BUY",
             created_at=inside),
    ])
    db.commit()
    rep = contamination_report(db)
    far = next(r for r in rep["table"] if r["bucket"] == ">3 ATR")
    wt = far["cells"]["WITH-TREND"]
    ab = far["cells"]["AGAINST-BIAS"]
    assert wt["contaminated"] >= 1 and wt["clean"] >= 2   # GOLD-clean + EVIDSYM
    assert ab["contaminated"] >= 1
    assert far["cells"]["ALL"]["total"] == (far["cells"]["ALL"]["contaminated"]
                                            + far["cells"]["ALL"]["clean"])
    _cleanup(db, "GOLD")
    _cleanup(db)
    db.close()


def test_contamination_verdict_cannot_separate_below_floor(client):
    """If the load-bearing cell (>3 ATR WITH-TREND) has fewer than the
    Evidence-Law floor of CLEAN rows, the verdict is CANNOT SEPARATE —
    and no expectancy is re-derived from the survivors (the report
    carries counts only)."""
    from app.database import SessionLocal
    from app.services.desk import SPLIT_FLOOR
    from app.services.evidence_integrity import (CONTAMINATION_END,
                                                 CONTAMINATION_START,
                                                 contamination_report)

    db = SessionLocal()
    for s in ("GOLD", SYM):
        _cleanup(db, s)
    inside = CONTAMINATION_START + timedelta(hours=1)
    after = CONTAMINATION_END + timedelta(hours=2)
    # 25 with-trend far rows, 20 of them dirty -> only 5 clean (< floor)
    db.add_all([_obs(symbol="GOLD", dist=4.0, bias="bullish", decision="BUY",
                     created_at=inside) for _ in range(20)])
    db.add_all([_obs(symbol="GOLD", dist=4.0, bias="bullish", decision="BUY",
                     created_at=after) for _ in range(5)])
    db.commit()
    rep = contamination_report(db)
    cell = rep["load_bearing_cell"]
    assert cell["clean"] < SPLIT_FLOOR
    assert rep["verdict"] == "CANNOT SEPARATE"
    # counts only — the report must not re-derive an R from survivors
    assert "expectancy" not in str(rep.get("load_bearing_cell"))

    # and with >= floor clean rows the verdict flips, still imposing nothing
    db.add_all([_obs(symbol="GOLD", dist=4.0, bias="bullish", decision="BUY",
                     created_at=after) for _ in range(20)])
    db.commit()
    rep2 = contamination_report(db)
    assert rep2["verdict"] == "CLEAN SAMPLE SUFFICIENT"
    for s in ("GOLD", SYM):
        _cleanup(db, s)
    db.close()


# ----------------------------------------------------------- items 3 + 11

def test_stored_distance_reproduces_from_its_own_row(client):
    """displayed_distance_ATR == |entry − reference_price| / stored_ATR
    within tolerance, for every row — and a row whose numerator and ATR
    came from different snapshots is flagged loudly, never averaged."""
    from app.database import SessionLocal
    from app.services.evidence_integrity import distance_consistency

    db = SessionLocal()
    _cleanup(db)
    db.add(_obs(dist=4.0, entry=100.0, last_close=140.0, atr=10.0))
    db.commit()
    ok = distance_consistency(db)
    assert ok["ok"] and not ok["mismatches"]

    # numerator from one snapshot, ATR from another: 40/10 stored as 4.0
    # but the row carries ATR 25 -> recomputes 1.6 -> must be flagged
    db.add(_obs(engine="scalp-v1", dist=4.0, entry=100.0,
                last_close=140.0, atr=25.0))
    db.commit()
    bad = distance_consistency(db)
    assert not bad["ok"]
    flagged = bad["mismatches"][0]
    assert flagged["stored"] == 4.0 and flagged["recomputed"] == 1.6
    _cleanup(db)
    db.close()


def test_unverifiable_rows_are_counted_not_hidden(client):
    from app.database import SessionLocal
    from app.services.evidence_integrity import distance_consistency

    db = SessionLocal()
    _cleanup(db)
    o = _obs(dist=4.0)
    o.atr = None                      # factor missing -> cannot verify
    db.add(o)
    db.commit()
    out = distance_consistency(db)
    assert out["unverifiable"] >= 1 and out["ok"]
    _cleanup(db)
    db.close()


def test_observation_stores_full_distance_provenance(client):
    """Order item 3: every distance observation stores snapshot id, ts,
    symbol, tf, entry, reference price, ATR tf/value/bar, distance in
    price and in ATR — all from ONE candidate dict, so numerator and ATR
    cannot come from different snapshots. The tf lanes now stamp
    entry_dist_atr too (auto-v1 has since v3.21)."""
    from app.database import SessionLocal
    from app.models.trading import LaneObservation
    from app.services.collector import observe

    from tests.test_desk import _trend

    _trend(client, "PROVSYM", "1h", 500.0, up=True)
    db = SessionLocal()
    _cleanup(db, "PROVSYM")
    wrote = observe(db, "PROVSYM",
                    {"tf": "1h", "lookback": 24, "engine": "session-v1"})
    db.commit()
    assert wrote == 1
    row = db.query(LaneObservation).filter_by(symbol="PROVSYM").one()
    if row.decision in ("BUY", "SELL"):
        p = (row.context or {}).get("distance_provenance")
        assert p is not None
        for key in ("snapshot_id", "snapshot_ts", "symbol", "tf", "entry",
                    "reference_price", "atr_tf", "atr_value", "atr_bar_ts",
                    "distance_price", "distance_atr", "formula"):
            assert key in p, f"provenance missing {key}"
        # timeframe/ATR matching: the ATR is the lane's own timeframe's
        assert p["atr_tf"] == row.tf == "1h"
        # and the stored arithmetic reproduces exactly from the row
        assert p["distance_atr"] == row.entry_dist_atr
        assert abs(abs(p["entry"] - p["reference_price"])
                   / p["atr_value"] - p["distance_atr"]) <= 0.05
    _cleanup(db, "PROVSYM")
    db.close()


def test_tf_candidate_distance_matches_formula(client):
    from app.database import SessionLocal
    from app.services.desk import tf_candidate

    from tests.test_desk import _trend

    _trend(client, "TFDISTSYM", "1h", 300.0, up=True)
    db = SessionLocal()
    c = tf_candidate(db, "TFDISTSYM", "1h", 24, "session-v1")
    if c.get("entry"):
        assert c.get("entry_dist_atr") is not None
        expect = round(abs(c["last_close"] - c["entry"]) / c["atr"], 2)
        assert abs(c["entry_dist_atr"] - expect) <= 0.05
    db.close()


# ---------------------------------------------------------------- item 8

def test_round_snapshot_proof_verifies_one_frozen_snapshot(client):
    """Pine, Bot and the AI context of one recorded round must all carry
    ONE round snapshot id — verified from stored write-once JSON."""
    from app.database import SessionLocal
    from app.models.trading import DecisionRecord
    from app.services.ai_analyst import run_round
    from app.services.evidence_integrity import round_snapshot_proof

    from tests.test_desk import _trend

    _trend(client, "ROUNDSYM", "15m", 200.0, up=True)
    db = SessionLocal()
    rec = run_round(db, "ROUNDSYM",
                    call_fn=lambda ctx: '{"decision": "WAIT"}')
    proof = round_snapshot_proof([rec])
    p = proof["rounds"][0]
    assert p["verdict"] == "MATCH", p
    assert p["pine"] == p["bot"] == p["ai_context"] == p["round_snapshot_id"]
    assert p["ai_answered_recorded_context"]

    # legacy round (pre-v4.52): no snapshot id inside the context ->
    # reported as partially recorded, never assumed to match
    legacy = DecisionRecord(
        symbol="ROUNDSYM", context={"symbol": "ROUNDSYM"},
        context_fingerprint="abc",
        bot_call={"snapshot_fingerprint": "f1"},
        auto_call={"snapshot_fingerprint": "f1"}, ai_call={})
    lp = round_snapshot_proof([legacy])["rounds"][0]
    assert lp["verdict"] == "MATCH (2 of 3 recorded)"

    # a genuinely mixed round is a MISMATCH, loudly
    mixed = DecisionRecord(
        symbol="ROUNDSYM", context={"snapshot_fingerprint": "f2"},
        context_fingerprint="abc",
        bot_call={"snapshot_fingerprint": "f1"},
        auto_call={"snapshot_fingerprint": "f1"}, ai_call={})
    mp = round_snapshot_proof([mixed])
    assert mp["rounds"][0]["verdict"] == "MISMATCH" and not mp["ok"]

    db.query(DecisionRecord).filter_by(symbol="ROUNDSYM").delete()
    db.commit()
    db.close()


# --------------------------------------------------------------- item 10

def test_forming_candle_never_enters_lane_statistics(client):
    """The closed-candle rule, proven at the collector: a forming bar may
    exist in storage (a misbehaving agent), but the lane records against
    the last CLOSED bar and its statistics never read the forming one."""
    from app.database import SessionLocal
    from app.models.trading import Candle
    from app.models.user import utcnow
    from app.services.collector import observe
    from app.services.market_time import aware

    from tests.test_desk import _trend

    _trend(client, "FORMSYM", "15m", 100.0, up=True)
    db = SessionLocal()
    _cleanup(db, "FORMSYM")
    # plant a forming 15m bar directly in storage (ingest would refuse it)
    now = int(time.time())
    forming_ts = datetime.fromtimestamp(now - 60, tz=timezone.utc)
    db.add(Candle(symbol="FORMSYM", tf="15m", ts=forming_ts,
                  open=1, high=999999, low=0.000001, close=1, volume=1))
    db.commit()
    observe(db, "FORMSYM", {"tf": "15m", "lookback": 40, "engine": "scalp-v1"})
    db.commit()
    from app.models.trading import LaneObservation
    row = (db.query(LaneObservation).filter_by(symbol="FORMSYM")
           .order_by(LaneObservation.id.desc()).first())
    assert row is not None
    # the recorded bar is a CLOSED one, never the forming bar
    assert aware(row.bar_ts) + timedelta(minutes=15) <= utcnow()
    assert aware(row.bar_ts) != forming_ts
    db.query(Candle).filter_by(symbol="FORMSYM").delete()
    _cleanup(db, "FORMSYM")
    db.commit()
    db.close()


# ------------------------------------------------- the page fails loudly

def test_desk_page_renders_integrity_sections(user_client):
    # v5.11 — the split is now part of what this test guards: the
    # research renders on /evidence, the live identity chips stay on
    # /desk, and BOTH must still be there. A section that vanished in a
    # refactor is indistinguishable from one that was never built.
    r = user_client.get("/evidence")
    assert r.status_code == 200
    text = r.text
    assert "Evidence only — no distance threshold has been imposed" in text
    assert "EVIDENCE SELF-CHECK" in text
    assert "RESOLVED FILLED" in text          # the denominator, verbatim
    assert "CURRENT LIVE MARKET" in user_client.get("/desk").text
    assert "&gt;3 ATR" in text or ">3 ATR" in text


def test_three_lane_page_renders_round_proof(user_client):
    r = user_client.get("/three-lane")
    assert r.status_code == 200
    assert "Round snapshot proof" in r.text
    assert "round_snapshot_id" in r.text


def test_read_models_fault_instead_of_raising():
    """RENDER THE REASON, NEVER THE ABSENCE: a broken read model returns
    a named FAULT state, never a 500 through the page."""
    from app.services.evidence_integrity import distance_funnel

    class ExplodingDB:
        def query(self, *a, **k):
            raise RuntimeError("boom")

    out = distance_funnel(ExplodingDB())
    assert out.get("state") == "FAULT" and "boom" in out.get("error", "")


def test_tolerance_knows_the_symbols_tick(client):
    """v4.61 — the 17-DXY-row lesson. Stored prices are px-rounded; on a
    symbol whose ATR is a few ticks (DXY: tick 0.01, ATR ~0.03), one
    tick of rounding is ~0.3 ATR — six times the fixed ±0.05. A row
    inside its symbol's one-tick bound is counted and named, never
    listed as a contradiction; a row beyond even that bound still
    fails loudly. The bot side proved the candle feed clean — the
    CHECK's arithmetic was the bug, and this pins the fix."""
    from app.database import SessionLocal
    from app.models.trading import LaneObservation
    from app.models.user import utcnow
    from app.services.evidence_integrity import distance_consistency
    from datetime import timedelta

    db = SessionLocal()
    try:
        db.query(LaneObservation).filter_by(lookback=79).delete()
        now = utcnow()
        # the real row 14628's shape: stored 0.77 from unrounded prices,
        # recomputed 0.62 from the rounded ones — inside one tick (0.31 ATR)
        db.add(LaneObservation(
            symbol="DXY", engine="scalp-v1", tf="15m", lookback=79,
            bar_ts=now, created_at=now, decision="BUY",
            entry=98.80, sl=98.7, tp1=99.0, last_close=98.78,
            atr=0.03236, entry_dist_atr=0.77, outcome="PENDING"))
        # a TRUE contradiction: stored 3.0 vs recomputed 0.62 on the
        # same prices — far beyond any rounding bound
        db.add(LaneObservation(
            symbol="DXY", engine="scalp-v1", tf="15m", lookback=79,
            bar_ts=now - timedelta(minutes=15), created_at=now,
            decision="BUY", entry=98.80, sl=98.7, tp1=99.0,
            last_close=98.78, atr=0.03236, entry_dist_atr=3.0,
            outcome="PENDING"))
        db.commit()
        out = distance_consistency(db)
    finally:
        db.close()
    ids = {m["id"] for m in out["mismatches"]}
    dxy_rows = [m for m in out["mismatches"]
                if m["symbol"] == "DXY" and m["stored"] == 3.0]
    assert dxy_rows, "the true contradiction must still fail loudly"
    assert not any(m["symbol"] == "DXY" and m["stored"] == 0.77
                   for m in out["mismatches"]), \
        "a within-one-tick row must not be listed as a contradiction"
    assert out["within_rounding"] >= 1           # counted and named
    assert "tick" in out["tolerance_note"]
