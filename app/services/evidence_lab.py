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


@ttl_cache(600)
def desk_summary(db: Session) -> dict:
    """The COMPACT line the Trade Desk keeps: state, n, expectancy.

    CACHED FOR 10 MINUTES, and measured before it was: v5.11 called this
    "the one cheap read model" and shipped it uncached. On the box it
    took **2,180 ms** — it calls fill_rate_by_distance, which is the same
    aggregation that costs 2,457 ms in the Lab. Thirteen aggregations
    came off the live path and one stayed, so /desk still paid 2.3 s.
    "Cheap" was an assumption, and the measurement refuted it.

    A pooled evidence figure over thousands of historical rows does not
    change between two page loads a minute apart, so recomputing it per
    request buys nothing. The sweeper warms this cache every cycle, so a
    reader should never pay for the cold miss either.

    Deliberately built from the funnel alone — one read model, not
    thirteen — because the desk needs to know THAT evidence exists and
    how much, not what it says. The Evidence Law labels ride along: a
    number under the floor still says so on the desk, so a thin sample
    can never look authoritative just because it is short.
    """
    from app.services.desk import fill_rate_by_distance

    try:
        stats = fill_rate_by_distance(db)
    except Exception as exc:                     # noqa: BLE001
        log.exception("desk evidence summary failed")
        return {"state": "FAULT", "n": 0, "expectancy_r": None,
                "note": f"{type(exc).__name__}: {str(exc)[:120]}"}
    # fill_rate_by_distance returns a LIST of distance buckets, each with
    # n / filled / expectancy. Expectancy is per FILLED candidate, so the
    # pooled figure weights by fills — never by n, which would let
    # thousands of never-filled limits dilute a real result toward zero.
    rows = stats if isinstance(stats, list) else (stats.get("rows") or [])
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

    return {"state": state, "n": n, "filled": filled,
            "resolved": weighted, "expectancy_r": expectancy,
            "verdict": evidence_verdict(expectancy, weighted),
            "population": {"name": "all platform lanes, fill-rate buckets",
                           "dimensions": ["pooled over every symbol and lane"],
                           "period": "all stored resolved rows",
                           "n": weighted, "expectancy_r": expectancy},
            "rule": "fill-rate-by-distance",
            "note": (f"pooled over {weighted} filled candidate(s); the full "
                     f"cuts, floors and contamination accounting live in the "
                     f"Evidence Lab — this line is a pointer, not a verdict"
                     if weighted >= 20 else
                     f"only {weighted} filled — under the Evidence Law floor "
                     f"of 20, this is luck, not a measurement")}


# v5.125 — THE LAB IS A SNAPSHOT, NOT A REQUEST. On 2026-10-10 /evidence
# answered 504 at the gateway: thirteen full-scan aggregations over 78 570
# lane observations no longer fit in nginx's 60 s. The numbers change at
# most once per sweep, so the lab is computed OFF the request path (the
# sweeper warms it; a cold read starts the computation in a thread and the
# page says COMPUTING with the previous snapshot's age) and served from a
# 10-minute snapshot stamped with when it was computed. Freshness Law: the
# age is printed, never hidden. Under pytest the lab computes inline.
LAB_TTL_S = 600
_LAB: dict = {"at": None, "value": None, "running": False, "error": ""}
_LAB_LOCK = __import__("threading").Lock()


def _compute_lab_in_thread() -> None:
    from app.database import SessionLocal

    db = SessionLocal()
    t0 = time.perf_counter()
    try:
        value = lab(db)
        with _LAB_LOCK:
            _LAB["value"], _LAB["at"], _LAB["error"] = value, time.time(), ""
        log.info("evidence lab snapshot computed in %.1fs", time.perf_counter() - t0)
    except Exception as exc:                     # noqa: BLE001
        with _LAB_LOCK:
            _LAB["error"] = f"{type(exc).__name__}: {str(exc)[:160]}"
            _LAB["failed_at"] = time.time()
        log.exception("evidence lab background compute failed after %.1fs", time.perf_counter() - t0)
    finally:
        db.close()
        with _LAB_LOCK:
            _LAB["running"] = False


def lab_status() -> dict:
    """What this worker's snapshot is doing, for the page that has none to
    show: COMPUTING while a thread runs, FAILED with the error when the
    last compute threw (never COMPUTING forever), COLD before either."""
    with _LAB_LOCK:
        running, error, at = _LAB["running"], _LAB["error"], _LAB["at"]
        failed_at = _LAB.get("failed_at")
    if at is not None:
        return {"state": "FRESH", "error": ""}
    if error and not running:
        return {"state": "FAILED", "error": error,
                "failed_ago_s": int(time.time() - failed_at) if failed_at else None}
    return {"state": "COMPUTING" if running else "COLD", "error": ""}


def lab_cached(db: Session, max_age_s: int = LAB_TTL_S) -> dict | None:
    """The snapshot if fresh enough; else the previous snapshot while a
    recompute runs in the background; None when there has never been one
    (the page then says COMPUTING). Never blocks a request on the scans."""
    import os
    import threading

    if "PYTEST_CURRENT_TEST" in os.environ:
        value = lab(db)
        return {**value, "lab_as_of": time.time(), "lab_age_s": 0, "lab_state": "FRESH"}
    with _LAB_LOCK:
        at, value, running = _LAB["at"], _LAB["value"], _LAB["running"]
        age = (time.time() - at) if at else None
        stale = age is None or age > max_age_s
        if stale and not running:
            _LAB["running"] = True
            threading.Thread(target=_compute_lab_in_thread, name="evidence-lab", daemon=True).start()
            running = True
    if value is None:
        return None
    return {**value, "lab_as_of": at, "lab_age_s": int(age),
            "lab_state": ("RECOMPUTING" if (stale and running) else "FRESH")}


def warm_lab() -> str:
    """Sweeper entry: kick a recompute when the snapshot is older than its
    TTL. Returns a word for the sweep record; never blocks the sweep.
    Under pytest no thread is started: the lab computes inline on read
    (lab_cached), and a scanning thread on the shared sqlite test file
    locks it against the next test's INSERT."""
    import os

    if "PYTEST_CURRENT_TEST" in os.environ:
        return "inline"
    with _LAB_LOCK:
        at, running = _LAB["at"], _LAB["running"]
        if running:
            return "running"
        if at and time.time() - at < LAB_TTL_S:
            return "fresh"
        _LAB["running"] = True
    import threading

    threading.Thread(target=_compute_lab_in_thread, name="evidence-lab", daemon=True).start()
    return "started"


def lab(db: Session) -> dict:
    """Every heavy section, each timed, none of them on the desk path."""
    from app.services.collector import coverage as phase1_coverage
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
                    ("memory", memory_stats)):
        out[key], timings[key] = _section(key, fn, db)
    out["populations"] = POPULATIONS
    out["populations_note"] = POPULATIONS_NOTE
    out["timings"] = timings
    out["total_ms"] = int((time.perf_counter() - t0) * 1000)
    out["slowest"] = sorted(timings.items(), key=lambda kv: -kv[1])[:5]
    return out
