"""JOB 4 review finding: v2-lane rows (BB_LANES_V2_RECORD on) must change NOTHING any v1 read model prints.

Build v1 rows, snapshot the output of every v1 reader of `lane_observations`, then add v2-engine rows of every
kind a v2 lane can leave (WAIT, PENDING_V2 trade, a trade already read by lane-resolve-v2) on the same symbol
and bars, and require every output to be identical. A reader that fails here pools v2 into a v1 number."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

import pytest

SYM = "FENCETEST"
V1 = ("auto-v1", "scalp-v1", "session-v1", "swing-v1")
V2 = ("auto-v2", "scalp-v2", "session-v2", "swing-v2")
T0 = datetime(2026, 6, 1, tzinfo=timezone.utc)


def _clean(db):
    from app.models.trading import LaneObservation

    db.rollback()
    db.query(LaneObservation).filter_by(symbol=SYM).delete()
    db.commit()


@pytest.fixture()
def db(client):
    from app.database import SessionLocal

    s = SessionLocal()
    _clean(s)
    yield s
    _clean(s)
    s.close()


def _rows(db, engines, v2=False):
    from app.models.trading import LaneObservation as L

    outs = ["TP1", "SL", "TIMEOUT", "NO-FILL", "TP1", "SL"]
    for ei, engine in enumerate(engines):
        for k in range(36):
            ts = T0 + timedelta(hours=k * 4 + ei)
            kind = k % 6
            side = "BUY" if k % 2 == 0 else "SELL"
            base = dict(symbol=SYM, engine=engine, tf="4h", bar_ts=ts, created_at=ts, session="LONDON",
                        structure="HH/HL" if side == "BUY" else "LH/LL", bias="bullish", news="LOW", regime="TREND",
                        atr=1.0, last_close=10.0, context={"behaviour": "TRENDING", "session_rule": "x"},
                        spread=0.1, vol_ratio=1.1)
            if kind == 5:                                         # a WAIT, complete at birth
                db.add(L(**base, decision="WAIT", outcome="WAIT", evaluated_at=ts + timedelta(minutes=1),
                         entry_dist_atr=None))
                continue
            row = dict(base, decision=side, order_type=f"{side} LIMIT", entry=10.0, sl=9.0, tp1=13.0, tp2=14.0,
                       rr1=3.0, entry_dist_atr=0.4 + (k % 7) * 0.5)
            if not v2:
                o = outs[kind]
                r = {"TP1": 3.0, "SL": -1.0, "TIMEOUT": 0.4, "NO-FILL": None}[o]
                db.add(L(**row, ruleset="lane-resolve-v1", outcome=o, outcome_r=r, mae_r=-0.3, mfe_r=1.2,
                         time_to_fill_min=30, evaluated_at=ts + timedelta(days=6)))
            elif k % 3 == 0:                                      # recorded, not read yet
                db.add(L(**row, ruleset="lane-resolve-v2", outcome="PENDING_V2"))
            else:                                                 # already read by lane-resolve-v2 only
                db.add(L(**row, ruleset="lane-resolve-v2", outcome="PENDING_V2", outcome_v2="TP1",
                         outcome_r_v2=3.0, fill_bar_v2="NO_TP_CONFLICT", v2_detail={"ruleset": "lane-resolve-v2"},
                         evaluated_v2_at=ts + timedelta(days=6)))
    db.commit()


def _plain(x):
    return json.dumps(x, sort_keys=True, default=str)


def _readers(db):
    """name -> zero-argument callable returning a JSON-able value. Every v1 reader of lane_observations."""
    from app.routers.api_evidence import evidence_lanes_feed
    from app.routers.workspace import radar_rows
    from app.services import adaptive_profile, collector, collector_v2, desk, evidence_integrity as ei
    from app.services import lane_cells, market_behaviour, source_cards

    sc = source_cards
    return {
        "desk.distance_confounders": lambda: desk.distance_confounders(db),
        "desk.fill_rate_by_distance": lambda: desk.fill_rate_by_distance(db),
        "ei.distance_funnel": lambda: ei.distance_funnel(db),
        "ei.contamination_report": lambda: ei.contamination_report(db),
        "ei.distance_consistency": lambda: ei.distance_consistency(db),
        "ei._far_rows": lambda: sorted(r.id for r in ei._far_rows(db)),
        "ei.news_cut": lambda: ei.news_cut(db),
        "ei.mfe_mae_report": lambda: ei.mfe_mae_report(db),
        "ei.birth_provenance": lambda: ei.birth_provenance(db),
        "ei.far_bucket_arithmetic": lambda: ei.far_bucket_arithmetic(db),
        "ei.far_bucket_cuts": lambda: ei.far_bucket_cuts(db),
        "market_behaviour.evidence": lambda: market_behaviour.evidence(db, SYM, "TRENDING"),
        "lane_cells.compute": lambda: lane_cells.compute(db),
        "lane_cells.compute_plans": lambda: lane_cells.compute_plans(db),
        "source_cards._plan_rows": lambda: sorted(map(str, sc._plan_rows(db))),
        "source_cards._plans_proposed": lambda: sc._plans_proposed(db),
        "adaptive_profile.symbol_card": lambda: adaptive_profile.symbol_card(db, SYM),
        "workspace.radar_rows": lambda: radar_rows(db, [SYM]),
        "collector.coverage": lambda: collector.coverage(db),
        "collector_v2.compare": lambda: collector_v2.compare(db),
        "api_evidence.feed": lambda: {k: v for k, v in evidence_lanes_feed(symbol=SYM, db=db, who="t", limit=1000).items()
                                      if k != "as_of"},
    }


def test_v2_rows_change_no_v1_read_model(db):
    from app.services import source_cards

    _rows(db, V1)
    readers = _readers(db)
    before, volatile = {}, set()
    for name, fn in readers.items():
        a, b = _plain(fn()), _plain(fn())
        before[name] = a
        if a != b:
            volatile.add(name)
    assert not volatile, f"readers that differ between two identical calls (strip the clock): {sorted(volatile)}"
    assert any(len(v) > 30 for v in before.values())             # the readers are not all reading nothing
    _rows(db, V2, v2=True)
    leaks = []
    for name, fn in readers.items():
        if _plain(fn()) != before[name]:
            leaks.append(name)
    # the compute() of source_cards' last-written map is a second reader of the same table
    del source_cards
    assert not leaks, f"v2 rows leaked into: {leaks}"
