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
