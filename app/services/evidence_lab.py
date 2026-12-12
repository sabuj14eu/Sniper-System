"""🧪 EVIDENCE LAB (v5.11) — the historical read model, moved off /desk.

WHY THIS FILE EXISTS. The Trade Desk ran THIRTEEN historical
aggregations on every request — contamination counts, the distance
funnel, the >3 ATR microscope, MAE/MFE, sensor populations, Phase-1
coverage — whether or not a reader ever scrolled to them. A page read
while a market is moving must not summarise 47,000 observations before
it can print the price.

WHAT DID NOT CHANGE, and this is the whole point: not one number.
Every section calls the SAME function it always called, so denominators,
sample floors, UNKNOWN handling, contamination accounting, the
resolved/filled definition, no-fill and pending censoring, birth
provenance and Pine-version separation are untouched. This is a data
PATH change. Moving evidence must never quietly re-derive it.

AND IT IS STILL NOT A GATE. No planner, engine, council, risk path or
executor reads this module. These numbers describe the market; they
never approve, reject or colour a signal.
"""
from __future__ import annotations

import logging
import time

from sqlalchemy.orm import Session

from app.services.read_cache import ttl_cache

log = logging.getLogger("brotherbot.evidence_lab")


def _section(name: str, fn, *a, **kw):
    """One dead section must not blank the lab (the v4.33 lesson), and
    each one carries its own cost so a slow panel can be named."""
    t = time.perf_counter()
    try:
        out = fn(*a, **kw)
    except Exception as exc:                     # noqa: BLE001
        log.exception("evidence section %s failed", name)
        out = {"state": "FAULT", "fault": f"{type(exc).__name__}: {str(exc)[:160]}"}
    return out, int((time.perf_counter() - t) * 1000)


def _dist_rows(db: Session) -> tuple[list, dict]:
    """The fill-rate-by-distance rows and a word on where they came from.

    v5.130 — page_timing --profile on the box attributed 17 of the desk's
    29 s to this one aggregation, recomputed by EVERY worker every ten
    minutes on its cold miss (the ttl cache is per process; the sweeper
    warms one of four). The lab snapshot already holds the identical rows
    (section `dist_stats`), so the desk reads them from the shared
    snapshot and computes nothing. Under pytest the lab is inline; the
    rows come from the same function the lab section calls."""
    import os

    if "PYTEST_CURRENT_TEST" in os.environ:
        from app.services.desk import fill_rate_by_distance

        return fill_rate_by_distance(db), {"from": "inline", "age_s": 0}
    snap = LAB.cached(db)
    if snap is None:
        st = LAB.status()
        return [], {"from": "none", "age_s": None, "lab_state": st["state"], "error": st.get("error", "")}
    stats = snap.get("dist_stats")
    if isinstance(stats, dict) and stats.get("state") == "FAULT":
        raise RuntimeError(stats.get("fault") or "dist_stats FAULT in the lab snapshot")
    rows = stats if isinstance(stats, list) else ((stats or {}).get("rows") or [])
    return rows, {"from": "snapshot", "age_s": snap.get("snap_age_s"), "lab_state": snap.get("snap_state")}


@ttl_cache(60)
def desk_summary(db: Session) -> dict:
    """The COMPACT line the Trade Desk keeps: state, n, expectancy.

    v5.12 cached this for 10 minutes after it measured 2,180 ms on the
    box; v5.130 measured it again at 16–17 s and moved it onto the lab
    SNAPSHOT (see _dist_rows): the desk now reads a shared, already
    computed table and this cache only spares the JSON parse. Before a
    snapshot exists the line says COMPUTING — never blocks, never guesses.

    Deliberately built from the funnel alone — one read model, not
    thirteen — because the desk needs to know THAT evidence exists and
    how much, not what it says. The Evidence Law labels ride along: a
    number under the floor still says so on the desk, so a thin sample
    can never look authoritative just because it is short.
    """
    try:
        rows, src = _dist_rows(db)
    except Exception as exc:                     # noqa: BLE001
        log.exception("desk evidence summary failed")
        return {"state": "FAULT", "n": 0, "expectancy_r": None,
                "note": f"{type(exc).__name__}: {str(exc)[:120]}"}
    if src["from"] == "none":
        word = "FAULT" if src.get("lab_state") == "FAILED" else "COMPUTING"
        return {"state": word, "n": 0, "filled": 0, "resolved": 0, "expectancy_r": None,
                "rule": "fill-rate-by-distance", "source": src,
                "note": (f"the evidence snapshot's last compute failed: {src.get('error', '')[:120]}"
                         if word == "FAULT" else
                         "the evidence snapshot is being computed off the request path; "
                         "this line fills within minutes and the Lab page shows its age")}
    # fill_rate_by_distance returns a LIST of distance buckets, each with
    # n / filled / expectancy. Expectancy is per FILLED candidate, so the
    # pooled figure weights by fills — never by n, which would let
    # thousands of never-filled limits dilute a real result toward zero.
    n = sum(int(r.get("n") or 0) for r in rows)
    filled = sum(int(r.get("filled") or 0) for r in rows)
    tot_r, weighted = 0.0, 0
    for r in rows:
        exp, fn = r.get("expectancy"), int(r.get("filled") or 0)
        if exp is not None and fn:
            tot_r += float(exp) * fn
            weighted += fn
    expectancy = round(tot_r / weighted, 3) if weighted else None
    state = "MEASURED" if weighted >= 20 else "LOW SAMPLE"
    # v5.25 — the sample-size word (MEASURED) and the sign verdict
    # (POSITIVE/NEGATIVE) are two facts; both ride, neither colours the
    # other (services/verdict is the only producer of the second).
    from app.services.verdict import evidence_verdict

    age = src.get("age_s")
    age_words = (f" · snapshot {int(age) // 60} min old" if isinstance(age, (int, float)) and src["from"] == "snapshot" else "")
    return {"state": state, "n": n, "filled": filled,
            "resolved": weighted, "expectancy_r": expectancy,
            "verdict": evidence_verdict(expectancy, weighted),
            "population": {"name": "all platform lanes, fill-rate buckets",
                           "dimensions": ["pooled over every symbol and lane"],
                           "period": "all stored resolved rows",
                           "n": weighted, "expectancy_r": expectancy},
            "rule": "fill-rate-by-distance", "source": src,
            "note": (f"pooled over {weighted} filled candidate(s); the full "
                     f"cuts, floors and contamination accounting live in the "
                     f"Evidence Lab — this line is a pointer, not a verdict{age_words}"
                     if weighted >= 20 else
                     f"only {weighted} filled — under the Evidence Law floor "
                     f"of 20, this is luck, not a measurement{age_words}")}


# v5.125 — THE LAB IS A SNAPSHOT, NOT A REQUEST. On 2026-10-10 /evidence
# answered 504 at the gateway: thirteen full-scan aggregations over 78 570
# lane observations no longer fit in nginx's 60 s. The numbers change at
# most once per sweep, so the lab is computed OFF the request path (the
# sweeper warms it; a cold read starts the computation in a thread and the
# page says COMPUTING with the previous snapshot's age) and served from a
# 10-minute snapshot stamped with when it was computed. Freshness Law: the
# age is printed, never hidden. Under pytest the lab computes inline.
LAB_TTL_S = 600
LAB_DB_CHECK_S = 15
KEY_LAB_SNAPSHOT = "evidence_lab_snapshot"

from app.services import snapshots as _S      # noqa: E402 — v5.128: the generic store

LAB = _S.register(_S.Snapshot("evidence-lab", lambda db: lab(db), ttl_s=LAB_TTL_S,
                              key=KEY_LAB_SNAPSHOT, warm_in_sweep=True))
_LAB = LAB.state                      # test hooks (v5.125–5.127 tests poke these)
_LAB_LOCK = LAB.lock
_one_shape = _S.one_shape


def _store_snapshot(db: Session, value: dict, at: float) -> None:
    LAB.store(db, value, at)


def _load_snapshot(db: Session) -> tuple[float, dict] | None:
    return LAB.load(db)


def _compute_lab_in_thread() -> None:
    LAB._compute_in_thread()


def lab_status() -> dict:
    return LAB.status()


def _lab_words(snap: dict | None) -> dict | None:
    """The lab's own vocabulary (lab_as_of / lab_age_s / lab_state) over the
    generic one, kept so the evidence template and its tests read as before."""
    if snap is None:
        return None
    return {**snap, "lab_as_of": snap["snap_as_of"], "lab_age_s": snap["snap_age_s"], "lab_state": snap["snap_state"]}


def lab_cached(db: Session, max_age_s: int = LAB_TTL_S) -> dict | None:
    """The snapshot if fresh enough; else the previous snapshot while a
    recompute runs; None when there has never been one anywhere. See
    app/services/snapshots.py for who computes and when."""
    return _lab_words(LAB.cached(db, max_age_s))


def warm_lab(db: Session | None = None) -> str:
    """Sweeper entry (kept for callers and tests); warm_all covers it."""
    return LAB.warm(db)


def lab(db: Session) -> dict:
    """Every heavy section, each timed, none of them on the desk path."""
    from app.services.collector import coverage as phase1_coverage
    from app.services.collector_v2 import compare as phase1_v2_compare
    from app.services.desk import distance_confounders, fill_rate_by_distance
    from app.services.evidence_integrity import (POPULATIONS, POPULATIONS_NOTE,
                                                 birth_provenance,
                                                 contamination_report,
                                                 distance_consistency,
                                                 distance_funnel,
                                                 far_bucket_arithmetic,
                                                 far_bucket_cuts,
                                                 mfe_mae_report, news_cut,
                                                 sensor_versions)
    from app.services.lanes_v2 import lane_board as v2_lane_board
    from app.services.market_memory import memory_stats

    t0 = time.perf_counter()
    timings: dict[str, int] = {}
    out: dict = {}
    for key, fn in (("dist_stats", fill_rate_by_distance),
                    ("funnel", distance_funnel),
                    ("contamination", contamination_report),
                    ("consistency", distance_consistency),
                    ("far_math", far_bucket_arithmetic),
                    ("far_cuts", far_bucket_cuts),
                    ("news_cut", news_cut),
                    ("mgmt_evidence", mfe_mae_report),
                    ("births", birth_provenance),
                    ("sensors", sensor_versions),
                    ("dist_cuts", distance_confounders),
                    ("phase1", phase1_coverage),
                    ("phase1_v2", phase1_v2_compare),
                    ("lane_v2", v2_lane_board),
                    ("memory", memory_stats)):
        out[key], timings[key] = _section(key, fn, db)
    out["populations"] = POPULATIONS
    out["populations_note"] = POPULATIONS_NOTE
    out["timings"] = timings
    out["total_ms"] = int((time.perf_counter() - t0) * 1000)
    out["slowest"] = sorted(timings.items(), key=lambda kv: -kv[1])[:5]
    return out
